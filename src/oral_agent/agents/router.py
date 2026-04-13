from __future__ import annotations

from oral_agent.agents.base import BaseAgent, EventCallback
from oral_agent.agents.prompts import build_router_prompts
from oral_agent.agents.utils import clean_slots, conversation_text, intent_from_text, parse_slots_from_text, should_trigger_knowledge_tool
from oral_agent.llm import JSONModelClient
from oral_agent.state import ConversationState


class RouterAgent(BaseAgent):
    name = "Router Agent"

    def __init__(self, client: JSONModelClient | None = None):
        self.client = client

    def run(self, state: ConversationState, callback: EventCallback | None = None) -> ConversationState:
        self.emit("start", "正在解析当前问题属于哪种问诊路径。", None, callback, title="意图解析", next_action="提取关键症状与风险信息")
        conversation = conversation_text(state)
        result = (
            self.use_fallback_on_error(
                callback,
                lambda: self._llm_result(conversation, state["user_input"]),
                lambda: self._heuristic_result(state["user_input"]),
            )
            if self.client
            else self._heuristic_result(state["user_input"])
        )
        slots = {**state.get("slots", {}), **clean_slots(result.get("slots", {}))}
        suggested_path = result.get("suggested_path", "should_followup")
        decision = "provide_guidance" if suggested_path == "can_synthesize" else "ask_followup"
        payload = {
            "intent": result.get("intent", "unclear_or_non_oral"),
            "decision": decision,
            "chief_concern": result.get("chief_concern", ""),
            "confidence": result.get("confidence", 0.0),
            "knowledge_requested": bool(result.get("knowledge_requested", False)),
            "knowledge_reason": result.get("knowledge_reason", ""),
            "suspected_risk_flags": result.get("suspected_risk_flags", []),
            "conflict_notes": result.get("conflict_notes", []),
            "slots": slots,
        }
        return {
            "intent": result.get("intent", "unclear_or_non_oral"),
            "intent_reason": result.get("intent_reason", "已完成意图路由。"),
            "knowledge_requested": bool(result.get("knowledge_requested", False)),
            "knowledge_reason": result.get("knowledge_reason", ""),
            "decision": decision,
            "slots": slots,
            "trace": self.append_event(
                state,
                "complete",
                f"已识别本轮主要诉求为“{payload['intent']}”，并整理出关键病史线索。",
                payload,
                callback,
                title="意图解析完成",
                next_action="评估当前证据是否足够",
            ),
        }

    def _llm_result(self, conversation: str, user_input: str) -> dict:
        system_prompt, user_prompt = build_router_prompts(conversation, user_input)
        return self.client.complete_json(system_prompt, user_prompt)

    def _heuristic_result(self, user_input: str) -> dict:
        parsed_slots = parse_slots_from_text(user_input)
        intent, reason = intent_from_text(user_input, parsed_slots)
        confidence = 0.72 if intent != "unclear_or_non_oral" else 0.4
        context_count = sum(
            1
            for value in [
                parsed_slots.get("duration"),
                parsed_slots.get("pain_trigger"),
                parsed_slots.get("post_op_context"),
                parsed_slots.get("tooth_position"),
                parsed_slots.get("severity"),
                parsed_slots.get("swelling"),
                parsed_slots.get("fever"),
                parsed_slots.get("bleeding"),
            ]
            if value
        )
        suggested_path = "can_synthesize" if parsed_slots.get("symptom") and context_count >= 1 else "should_followup"
        if intent == "treatment_decision" and (parsed_slots.get("symptom") or parsed_slots.get("treatment_history")):
            suggested_path = "can_synthesize"
        if intent == "unclear_or_non_oral":
            suggested_path = "should_followup"
        knowledge_requested, knowledge_reason = should_trigger_knowledge_tool(user_input, intent)
        return {
            "intent": intent,
            "confidence": confidence,
            "chief_concern": user_input.strip()[:50],
            "intent_reason": reason,
            "suggested_path": suggested_path,
            "knowledge_requested": knowledge_requested,
            "knowledge_reason": knowledge_reason,
            "suspected_risk_flags": [flag for flag in [parsed_slots.get("fever"), parsed_slots.get("swelling")] if flag],
            "conflict_notes": [note for note in parsed_slots.get("negatives", []) if note in {"目前不疼"}],
            "slots": parsed_slots,
        }
