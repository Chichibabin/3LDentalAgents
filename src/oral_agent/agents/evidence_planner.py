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
        result = self._llm_result(conversation, state.get("intent", "unclear_or_non_oral"), state.get("slots", {})) if self.client else self._heuristic_result(state)
        blocking = result.get("blocking_gaps", [])
        optional = result.get("optional_gaps", [])
        sufficiency_status = result.get("sufficiency_status", "insufficient")
        decision = "provide_guidance" if sufficiency_status == "sufficient" and not blocking else "ask_followup"
        if state.get("intent") == "unclear_or_non_oral":
            decision = "ask_followup"
        payload = {
            "sufficiency_status": sufficiency_status,
            "blocking_gaps": blocking,
            "optional_gaps": optional,
            "branch_taken": "synthesis" if decision == "provide_guidance" else "inquiry",
            "reasoning_summary": result.get("reasoning_summary", ""),
        }
        readable = result.get("reasoning_summary", "当前已完成证据评估。")
        return {
            "evidence_checklist": result.get("evidence_checklist", []),
            "missing_evidence": blocking,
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
        sufficiency_status, blocking, optional, checklist, reasoning_summary = determine_sufficiency(intent, slots)
        return {
            "sufficiency_status": sufficiency_status,
            "reasoning_summary": reasoning_summary,
            "evidence_checklist": checklist,
            "blocking_gaps": blocking,
            "optional_gaps": optional,
            "next_action": "synthesis" if sufficiency_status == "sufficient" else "inquiry",
        }
