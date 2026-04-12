from __future__ import annotations

import json
from textwrap import dedent

from oral_agent.agents.base import BaseAgent, EventCallback
from oral_agent.agents.utils import conversation_text, unique_list
from oral_agent.llm import JSONModelClient
from oral_agent.state import ConversationState


class SafetyGuardAgent(BaseAgent):
    name = "Safety Guard Agent"

    def __init__(self, client: JSONModelClient | None = None):
        self.client = client

    def run(self, state: ConversationState, callback: EventCallback | None = None) -> ConversationState:
        self.emit("start", "正在做最后一步风险校验，确认是否存在急症信号。", None, callback, title="安全校验", next_action="必要时覆盖最终建议")
        conversation = conversation_text(state)
        result = self._llm_result(conversation, state.get("final_answer", ""), state.get("slots", {}), state.get("intent", "unclear")) if self.client else self._heuristic_result(state)
        override = result.get("override_answer", "")
        payload = {"risk_level": result.get("risk_level", "low"), "red_flags": result.get("red_flags", []), "override_answer": override}
        final_message = "已完成最终安全校验。" if not override else "检测到较高风险，已提升最终建议优先级。"
        return {
            "risk_level": result.get("risk_level", "low"),
            "warning_signs": unique_list(state.get("warning_signs", []) + result.get("red_flags", [])),
            "final_answer": override or state.get("final_answer", ""),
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
        system_prompt = dedent(
            """
            你是口腔医疗智能体系统中的安全审查智能体。
            请识别是否存在急症或高风险信号，并在必要时覆盖原答复。
            只输出 JSON。
            """
        ).strip()
        user_prompt = dedent(
            f"""
            当前对话上下文：
            {conversation}

            当前意图：{intent}
            已提取槽位：{json.dumps(slots, ensure_ascii=False)}
            草拟回复：{draft_answer}

            请输出 JSON：
            {{
              "risk_level": "low|medium|high|emergency",
              "red_flags": ["列出高风险信号"],
              "override_answer": "若需覆盖则写新的最终回复，否则输出空字符串"
            }}
            """
        ).strip()
        return self.client.complete_json(system_prompt, user_prompt)

    def _heuristic_result(self, state: ConversationState) -> dict:
        text = f"{conversation_text(state)}\n{json.dumps(state.get('slots', {}), ensure_ascii=False)}"
        red_flags = []
        for keyword, label in [("发热", "伴随发热"), ("肿", "局部或面部肿胀"), ("张口受限", "张口受限"), ("吞咽", "吞咽困难"), ("出血不止", "持续出血")]:
            if keyword in text:
                red_flags.append(label)
        risk_level = "high" if red_flags else "low"
        override_answer = ""
        if red_flags:
            override_answer = "你描述中出现了较高风险信号，建议尽快到正规口腔急诊或医院口腔科面诊。在未面诊前，这个系统不能替代专业诊疗。"
        return {"risk_level": risk_level, "red_flags": red_flags, "override_answer": override_answer}
