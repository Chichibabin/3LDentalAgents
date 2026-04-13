from __future__ import annotations

from oral_agent.agents.base import BaseAgent, EventCallback
from oral_agent.agents.prompts import build_safety_guard_prompts
from oral_agent.agents.utils import conversation_text, sanitize_text_list, sanitize_user_facing_text, unique_list
from oral_agent.llm import JSONModelClient
from oral_agent.state import ConversationState


class SafetyGuardAgent(BaseAgent):
    name = "Safety Guard Agent"

    def __init__(self, client: JSONModelClient | None = None):
        self.client = client

    def run(self, state: ConversationState, callback: EventCallback | None = None) -> ConversationState:
        self.emit("start", "正在做最后一步风险校验，确认是否存在需要警惕的危险信号。", None, callback, title="安全校验", next_action="必要时升级最终建议")
        conversation = conversation_text(state)
        result = (
            self.use_fallback_on_error(
                callback,
                lambda: self._llm_result(conversation, state.get("final_answer", ""), state.get("slots", {}), state.get("intent", "unclear_or_non_oral")),
                lambda: self._heuristic_result(state),
            )
            if self.client
            else self._heuristic_result(state)
        )
        override = result.get("override_answer", "")
        override = sanitize_user_facing_text(override)
        red_flags = sanitize_text_list(result.get("red_flags", []), limit=5)
        payload = {
            "risk_level": result.get("risk_level", "low"),
            "red_flags": red_flags,
            "override_answer": override,
            "safety_reason": sanitize_user_facing_text(result.get("safety_reason", "")),
            "turn_outcome": "followup" if state.get("stop_reason") == "awaiting_more_information" else "final_guidance",
        }
        final_message = "已完成最终安全校验。" if not override else "检测到较高风险，已提升最终建议优先级。"
        return {
            "risk_level": result.get("risk_level", "low"),
            "warning_signs": unique_list(state.get("warning_signs", []) + red_flags),
            "final_answer": override or sanitize_user_facing_text(state.get("final_answer", "")),
            "stop_reason": "completed" if override else state.get("stop_reason", "completed"),
            "trace": self.append_event(
                state,
                "complete",
                final_message,
                payload,
                callback,
                title="安全校验完成",
                next_action="输出最终回复",
            ),
        }

    def _llm_result(self, conversation: str, draft_answer: str, slots: dict[str, str], intent: str) -> dict:
        system_prompt, user_prompt = build_safety_guard_prompts(conversation, draft_answer, slots, intent)
        return self.client.complete_json(system_prompt, user_prompt)

    def _heuristic_result(self, state: ConversationState) -> dict:
        text = conversation_text(state) + "\n" + str(state.get("slots", {}))
        red_flags = []
        for keyword, label in [("发热", "伴随发热"), ("肿", "局部或面部肿胀"), ("张口受限", "张口受限"), ("吞咽", "吞咽困难"), ("出血不止", "持续出血")]:
            if keyword in text:
                red_flags.append(label)
        risk_level = "high" if red_flags else "low"
        override_answer = ""
        safety_reason = "暂未识别到必须覆盖前面建议的急症信号。"
        if red_flags:
            override_answer = "你描述中出现了需要警惕的危险信号，建议尽快到正规口腔急诊或医院口腔科面诊。在未面诊前，这个系统不能替代专业诊疗。"
            safety_reason = "出现了高风险急症征象，需要把最终建议升级为尽快面诊。"
        return {"risk_level": risk_level, "red_flags": red_flags, "override_answer": override_answer, "safety_reason": safety_reason}
