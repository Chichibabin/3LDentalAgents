from __future__ import annotations

from oral_agent.agents.base import BaseAgent, EventCallback
from oral_agent.agents.prompts import build_evidence_planner_prompts
from oral_agent.agents.utils import conversation_text, determine_sufficiency
from oral_agent.llm import JSONModelClient
from oral_agent.state import ConversationState


class EvidencePlannerAgent(BaseAgent):
    name = "Evidence Planner Agent"

    def __init__(self, client: JSONModelClient | None = None):
        self.client = client

    def run(self, state: ConversationState, callback: EventCallback | None = None) -> ConversationState:
        self.emit("start", "正在检查当前信息是否足够支撑初步判断。", None, callback, title="证据评估", next_action="区分阻断性缺口与可选补充信息")
        conversation = conversation_text(state)
        heuristic_baseline = self._heuristic_result(state)
        result = (
            self.use_fallback_on_error(
                callback,
                lambda: self._llm_result(conversation, state.get("intent", "unclear_or_non_oral"), state.get("slots", {})),
                lambda: heuristic_baseline,
            )
            if self.client
            else heuristic_baseline
        )
        result.setdefault("selected_followup_dimensions", heuristic_baseline.get("selected_followup_dimensions", []))
        if not result.get("blocking_gaps") and not heuristic_baseline.get("high_impact_followup"):
            result["high_impact_followup"] = []
        blocking = result.get("blocking_gaps", [])
        high_impact = result.get("high_impact_followup", [])
        optional = result.get("optional_gaps", [])
        sufficiency_status = result.get("sufficiency_status", "insufficient")
        decision = "provide_guidance" if not blocking else "ask_followup"
        if state.get("intent") == "unclear_or_non_oral":
            decision = "ask_followup"
        payload = {
            "sufficiency_status": sufficiency_status,
            "blocking_gaps": blocking,
            "high_impact_followup": high_impact,
            "optional_gaps": optional,
            "branch_taken": "synthesis" if decision == "provide_guidance" else "inquiry",
            "response_mode": "guidance_with_optional_followup" if decision == "provide_guidance" and high_impact else "direct_followup" if decision == "ask_followup" else "direct_guidance",
            "reasoning_summary": self._grounded_summary(state, sufficiency_status, blocking, high_impact, optional, decision),
        }
        readable = payload["reasoning_summary"]
        return {
            "evidence_checklist": result.get("evidence_checklist", []),
            "missing_evidence": blocking,
            "high_impact_followup": high_impact,
            "selected_followup_dimensions": result.get("selected_followup_dimensions", []),
            "optional_gaps": optional,
            "sufficiency_status": sufficiency_status,
            "decision": decision,
            "trace": self.append_event(
                state,
                "complete",
                readable,
                payload,
                callback,
                title="证据评估完成",
                next_action="继续追问" if decision == "ask_followup" else "生成初步建议",
            ),
        }

    def _llm_result(self, conversation: str, intent: str, slots: dict[str, str]) -> dict:
        system_prompt, user_prompt = build_evidence_planner_prompts(conversation, intent, slots)
        return self.client.complete_json(system_prompt, user_prompt)

    def _heuristic_result(self, state: ConversationState) -> dict:
        intent = state.get("intent", "unclear_or_non_oral")
        slots = state.get("slots", {})
        sufficiency_status, blocking, high_impact, optional, selected_dimensions, checklist, reasoning_summary = determine_sufficiency(
            intent,
            slots,
            state.get("user_input", ""),
            state.get("followup_history", []),
            state.get("subject_followup_prompt", ""),
        )
        return {
            "sufficiency_status": sufficiency_status,
            "reasoning_summary": reasoning_summary,
            "evidence_checklist": checklist,
            "blocking_gaps": blocking,
            "high_impact_followup": high_impact,
            "selected_followup_dimensions": selected_dimensions,
            "optional_gaps": optional,
            "next_action": "inquiry" if blocking or high_impact else "synthesis",
        }

    def _grounded_summary(
        self,
        state: ConversationState,
        sufficiency_status: str,
        blocking: list[str],
        high_impact: list[str],
        optional: list[str],
        decision: str,
    ) -> str:
        slots = state.get("slots", {})
        known_facts: list[str] = []
        if slots.get("symptom"):
            known_facts.append(f"目前已知主要问题是{slots['symptom']}")
        if slots.get("duration"):
            known_facts.append(f"症状已持续{slots['duration']}")
        if slots.get("pain_trigger"):
            known_facts.append(f"在{slots['pain_trigger']}时更明显")
        if slots.get("tooth_position"):
            known_facts.append(f"部位大致在{slots['tooth_position']}")
        explicit_negatives = slots.get("negatives", "")
        if explicit_negatives:
            known_facts.append(f"用户明确补充了{explicit_negatives}")

        if known_facts:
            prefix = "；".join(known_facts[:4]) + "。"
        else:
            prefix = "目前用户已提供了部分病情信息。"

        if sufficiency_status == "sufficient" and decision == "provide_guidance":
            if high_impact:
                return prefix + "当前已足以先给出保守建议；同时仍有少量会显著影响个体化建议的信息，系统会把这些补充点自然并入回复，供用户按需继续说明。"
            return prefix + "基于这些已明确的信息，当前已足以先给出保守的初步建议；对尚未提及的症状，不能视为已经排除。"
        if blocking:
            return prefix + "但目前仍有关键问题未澄清，继续追问后才能给出更稳妥的建议。"
        if decision == "ask_followup":
            return prefix + "当前已有部分线索，但还不足以支撑有针对性的个体化建议，系统会先补充追问。"
        if optional:
            return prefix + "当前可以先给出保守建议，后续如能补充更多细节会更有帮助。"
        return prefix + "当前已完成证据评估。"
