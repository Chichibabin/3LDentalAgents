from __future__ import annotations

import json
from textwrap import dedent

from oral_agent.agents.base import BaseAgent, EventCallback
from oral_agent.agents.utils import conversation_text
from oral_agent.llm import JSONModelClient
from oral_agent.state import ConversationState


class ClinicalSynthesisAgent(BaseAgent):
    name = "Clinical Synthesis Agent"

    def __init__(self, client: JSONModelClient | None = None):
        self.client = client

    def run(self, state: ConversationState, callback: EventCallback | None = None) -> ConversationState:
        self.emit("start", "证据基本充分，正在形成初步建议与护理方向。", None, callback, title="综合研判", next_action="整理建议与风险提示")
        conversation = conversation_text(state)
        result = self._llm_result(conversation, state.get("intent", "unclear"), state.get("slots", {}), state.get("missing_evidence", [])) if self.client else self._heuristic_result(state)
        payload = {"clinical_summary": result.get("clinical_summary", ""), "care_plan": result.get("care_plan", []), "warning_signs": result.get("warning_signs", [])}
        return {
            "clinical_summary": result.get("clinical_summary", "已完成初步综合研判。"),
            "rationale": result.get("rationale", []),
            "care_plan": result.get("care_plan", []),
            "warning_signs": result.get("warning_signs", []),
            "final_answer": result.get("final_answer", "请结合线下面诊进一步确认。"),
            "trace": self.append_event(
                state,
                "complete",
                "已整理出当前最可能的判断方向、护理建议和需要警惕的风险信号。",
                payload,
                callback,
                title="综合研判完成",
                next_action="进入最终安全校验",
            ),
        }

    def _llm_result(self, conversation: str, intent: str, slots: dict[str, str], missing_evidence: list[str]) -> dict:
        system_prompt = dedent(
            """
            你是口腔医疗智能体系统中的综合研判智能体。
            你只能基于已知信息给出保守、透明、带不确定性说明的建议。
            如果证据仍有不足，也必须明确说明。只输出 JSON。
            """
        ).strip()
        user_prompt = dedent(
            f"""
            当前对话上下文：
            {conversation}

            当前意图：{intent}
            已提取槽位：{json.dumps(slots, ensure_ascii=False)}
            当前缺失证据：{json.dumps(missing_evidence, ensure_ascii=False)}

            请输出 JSON：
            {{
              "clinical_summary": "一句话总结当前判断",
              "rationale": ["列出 2-4 条理由"],
              "care_plan": ["列出 2-4 条处理建议"],
              "warning_signs": ["列出需要尽快就医的警示信号"],
              "final_answer": "给用户的最终回复，需说明这不能替代医生面诊"
            }}
            """
        ).strip()
        return self.client.complete_json(system_prompt, user_prompt)

    def _heuristic_result(self, state: ConversationState) -> dict:
        intent = state.get("intent", "unclear")
        slots = state.get("slots", {})
        missing = state.get("missing_evidence", [])
        summary = "目前更像是需要进一步线下面诊确认的口腔问题。"
        rationale: list[str] = []
        if slots.get("symptom"):
            rationale.append(f"你提到存在{slots['symptom']}相关不适。")
        if slots.get("duration"):
            rationale.append(f"症状已持续{slots['duration']}。")
        if slots.get("pain_trigger"):
            rationale.append(f"与{slots['pain_trigger']}刺激相关，有助于判断病变性质。")
        if missing:
            rationale.append("目前仍有部分关键信息缺失，所以结论需要保守看待。")
        care_plan = ["近期避免用患侧咀嚼、避免过冷过热刺激。", "若疼痛反复或加重，尽快前往正规口腔机构检查。"]
        if intent == "post_op":
            summary = "目前更像是术后恢复问题，但仍需结合恢复天数和局部表现判断。"
            care_plan.insert(0, "保持术区清洁，避免频繁舔舐或刺激伤口。")
        final_answer = f"根据目前提供的信息，{summary} 现阶段更适合先做初步分诊和护理建议，而不能替代医生面诊、口内检查或影像检查。"
        return {"clinical_summary": summary, "rationale": rationale[:4], "care_plan": care_plan[:4], "warning_signs": ["面部肿胀明显", "张口受限", "发热", "疼痛迅速加重"], "final_answer": final_answer}
