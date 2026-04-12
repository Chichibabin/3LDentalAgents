from __future__ import annotations

import json
from textwrap import dedent

from oral_agent.agents.base import BaseAgent, EventCallback
from oral_agent.agents.utils import conversation_text
from oral_agent.llm import JSONModelClient
from oral_agent.state import ConversationState


class EvidencePlannerAgent(BaseAgent):
    name = "Evidence Planner Agent"

    def __init__(self, client: JSONModelClient | None = None):
        self.client = client

    def run(self, state: ConversationState, callback: EventCallback | None = None) -> ConversationState:
        self.emit("start", "正在检查当前信息是否足够支撑初步判断。", None, callback, title="证据评估", next_action="识别缺失证据")
        conversation = conversation_text(state)
        result = self._llm_result(conversation, state.get("intent", "unclear"), state.get("slots", {})) if self.client else self._heuristic_result(state)
        missing = result.get("missing_evidence", [])
        decision = "ask_followup" if missing else "provide_guidance"
        if state.get("intent") == "unclear":
            decision = "ask_followup"
            if not missing:
                missing = ["请用一句话说明具体的口腔问题，例如牙痛、肿胀、出血或术后恢复情况。"]
        payload = {"missing_evidence": missing, "decision": decision, "evidence_checklist": result.get("evidence_checklist", [])}
        readable = "目前证据仍不完整，需要继续追问。" if missing else "当前信息已接近初步判断所需证据。"
        return {
            "evidence_checklist": result.get("evidence_checklist", []),
            "missing_evidence": missing,
            "decision": decision,
            "trace": self.append_event(
                state,
                "complete",
                readable,
                payload,
                callback,
                title="证据评估完成",
                next_action="继续追问" if missing else "生成初步建议",
            ),
        }

    def _llm_result(self, conversation: str, intent: str, slots: dict[str, str]) -> dict:
        system_prompt = dedent(
            """
            你是口腔医疗智能体系统中的证据规划智能体。
            请根据当前意图和已知病史，生成最小证据清单，并指出仍然缺失的核心证据。
            只输出 JSON。
            """
        ).strip()
        user_prompt = dedent(
            f"""
            当前对话上下文：
            {conversation}

            当前意图：{intent}
            已提取槽位：{json.dumps(slots, ensure_ascii=False)}

            请输出 JSON：
            {{
              "evidence_checklist": [
                {{"dimension": "", "importance": "", "data_type": "文本"}}
              ],
              "missing_evidence": ["最多列出 2 个当前最关键的缺失证据"]
            }}
            """
        ).strip()
        return self.client.complete_json(system_prompt, user_prompt)

    def _heuristic_result(self, state: ConversationState) -> dict:
        intent = state.get("intent", "unclear")
        slots = state.get("slots", {})
        checklist = [
            {"dimension": "症状性质", "importance": "区分炎症、创伤或敏感问题", "data_type": "文本"},
            {"dimension": "发作时间/持续时间", "importance": "判断急慢性变化", "data_type": "文本"},
            {"dimension": "患牙位置", "importance": "明确病变部位", "data_type": "文本"},
        ]
        if intent == "post_op":
            checklist.append({"dimension": "术后经过", "importance": "评估是否符合常见恢复规律", "data_type": "文本"})
        missing = []
        for key, prompt in {"symptom": "请补充最主要的不适症状", "duration": "请说明症状持续了多久", "tooth_position": "请说明大致牙位"}.items():
            if not slots.get(key):
                missing.append(prompt)
        return {"evidence_checklist": checklist[:4], "missing_evidence": missing[:2]}
