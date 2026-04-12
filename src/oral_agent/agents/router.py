from __future__ import annotations

import json
from textwrap import dedent

from oral_agent.agents.base import BaseAgent, EventCallback
from oral_agent.agents.utils import clean_slots, conversation_text, pick_duration, pick_first
from oral_agent.llm import JSONModelClient
from oral_agent.state import ConversationState


class RouterAgent(BaseAgent):
    name = "Router Agent"

    def __init__(self, client: JSONModelClient | None = None):
        self.client = client

    def run(self, state: ConversationState, callback: EventCallback | None = None) -> ConversationState:
        self.emit("start", "正在解析当前问题属于哪种问诊路径。", None, callback, title="意图解析", next_action="提取关键症状与牙位")
        conversation = conversation_text(state)
        result = self._llm_result(conversation, state["user_input"]) if self.client else self._heuristic_result(state["user_input"])
        slots = {**state.get("slots", {}), **clean_slots(result.get("slots", {}))}
        payload = {"intent": result.get("intent", "unclear"), "decision": result.get("decision", "ask_followup"), "slots": slots}
        return {
            "intent": result.get("intent", "unclear"),
            "intent_reason": result.get("intent_reason", "已完成意图路由。"),
            "decision": result.get("decision", "ask_followup"),
            "slots": slots,
            "trace": self.append_event(
                state,
                "complete",
                f"已识别本轮问题主要属于“{payload['intent']}”路径，并提取了首批病情信息。",
                payload,
                callback,
                title="意图解析完成",
                next_action="评估是否缺少关键证据",
            ),
        }

    def _llm_result(self, conversation: str, user_input: str) -> dict:
        system_prompt = dedent(
            """
            你是口腔医疗智能体系统中的路由智能体。
            你的任务是识别用户意图、提取关键实体，并判断下一步是追问还是总结建议。
            只输出 JSON，不要输出任何额外说明。
            """
        ).strip()
        user_prompt = dedent(
            f"""
            当前对话上下文：
            {conversation}

            当前用户输入：
            {user_input}

            请输出 JSON：
            {{
              "intent": "diagnosis|treatment|post_op|unclear",
              "intent_reason": "简短说明",
              "decision": "ask_followup|provide_guidance",
              "slots": {{
                "tooth_position": "",
                "symptom": "",
                "duration": "",
                "pain_trigger": "",
                "treatment_history": "",
                "post_op_status": ""
              }}
            }}
            """
        ).strip()
        return self.client.complete_json(system_prompt, user_prompt)

    def _heuristic_result(self, user_input: str) -> dict:
        text = user_input.lower()
        intent = "diagnosis"
        if any(keyword in text for keyword in ["拔牙", "根管", "种牙", "治疗", "费用"]):
            intent = "treatment"
        elif any(keyword in text for keyword in ["术后", "拔牙后", "种植后", "补牙后", "恢复"]):
            intent = "post_op"
        elif not any(keyword in user_input for keyword in ["牙", "口腔", "牙龈", "疼", "肿", "出血", "冷热", "拔牙", "种植"]):
            intent = "unclear"
        slots = {
            "tooth_position": pick_first(user_input, ["左上", "右上", "左下", "右下", "门牙", "智齿", "后槽牙", "大牙"]),
            "symptom": pick_first(user_input, ["疼", "肿", "出血", "敏感", "发炎", "松动", "发白"]),
            "duration": pick_duration(user_input),
            "pain_trigger": pick_first(user_input, ["冷", "热", "咬", "夜间", "自发", "喝水"]),
            "treatment_history": pick_first(user_input, ["补过", "根管", "拔牙", "种植", "洗牙"]),
            "post_op_status": pick_first(user_input, ["术后", "拔牙后", "种植后", "补牙后"]),
        }
        decision = "provide_guidance" if slots["symptom"] and slots["duration"] else "ask_followup"
        intent_reason = "根据症状和诉求归入对应问诊路径。" if intent != "unclear" else "当前输入缺少明确的口腔医疗问题。"
        return {"intent": intent, "intent_reason": intent_reason, "decision": decision, "slots": json.loads(json.dumps(slots, ensure_ascii=False))}
