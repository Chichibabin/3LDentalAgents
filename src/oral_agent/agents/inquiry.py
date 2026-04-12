from __future__ import annotations

import json
from textwrap import dedent

from oral_agent.agents.base import BaseAgent, EventCallback
from oral_agent.agents.utils import conversation_text
from oral_agent.llm import JSONModelClient
from oral_agent.state import ConversationState


class InquiryAgent(BaseAgent):
    name = "Inquiry Agent"

    def __init__(self, client: JSONModelClient | None = None):
        self.client = client

    def run(self, state: ConversationState, callback: EventCallback | None = None) -> ConversationState:
        self.emit("start", "正在组织下一轮追问，补齐最关键的信息。", None, callback, title="追问生成", next_action="输出追问并等待用户补充")
        conversation = conversation_text(state)
        result = self._llm_result(conversation, state.get("intent", "unclear"), state.get("missing_evidence", []), state.get("slots", {})) if self.client else self._heuristic_result(state)
        answer = result.get("follow_up_question", "请补充更具体的口腔症状、持续时间和牙位信息。")
        payload = {"follow_up_question": answer, "rationale": result.get("rationale", [])}
        return {
            "follow_up_question": answer,
            "rationale": result.get("rationale", []),
            "final_answer": answer,
            "stop_reason": "awaiting_more_information",
            "trace": self.append_event(
                state,
                "complete",
                "已生成一轮更聚焦的追问，用于补足关键证据。",
                payload,
                callback,
                title="追问已生成",
                next_action="等待用户补充信息",
            ),
        }

    def _llm_result(self, conversation: str, intent: str, missing_evidence: list[str], slots: dict[str, str]) -> dict:
        system_prompt = dedent(
            """
            你是口腔医疗智能体系统中的追问智能体。
            在信息不完整时，你只负责生成简明、专业、容易理解的追问话术。
            禁止提前给出诊断结论。只输出 JSON。
            """
        ).strip()
        user_prompt = dedent(
            f"""
            当前对话上下文：
            {conversation}

            当前意图：{intent}
            已提取槽位：{json.dumps(slots, ensure_ascii=False)}
            缺失证据：{json.dumps(missing_evidence, ensure_ascii=False)}

            请输出 JSON：
            {{
              "follow_up_question": "不超过 100 字，最多问 2 个关键问题",
              "rationale": ["为什么要问这些问题"]
            }}
            """
        ).strip()
        return self.client.complete_json(system_prompt, user_prompt)

    def _heuristic_result(self, state: ConversationState) -> dict:
        missing = state.get("missing_evidence", [])
        if not missing:
            question = "为了更准确判断，请补充这颗牙的大致位置，以及不适持续了多久。"
        else:
            question = "；".join(missing[:2]) + "。这些信息会直接影响初步判断。"
        return {"follow_up_question": question, "rationale": ["先补足关键病史，再给建议更安全。"]}
