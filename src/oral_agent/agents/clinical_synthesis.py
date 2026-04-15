from __future__ import annotations

from oral_agent.agents.base import BaseAgent, EventCallback
from oral_agent.agents.prompts import build_clinical_synthesis_prompts
from oral_agent.agents.utils import conversation_text, sanitize_text_list, sanitize_user_facing_text
from oral_agent.llm import JSONModelClient
from oral_agent.state import ConversationState


class ClinicalSynthesisAgent(BaseAgent):
    name = "Clinical Synthesis Agent"

    def __init__(self, client: JSONModelClient | None = None):
        self.client = client

    def run(self, state: ConversationState, callback: EventCallback | None = None) -> ConversationState:
        self.emit("start", "证据基本充分，正在形成初步建议与护理方向。", None, callback, title="综合研判", next_action="整理建议与风险提示")
        conversation = conversation_text(state)
        blocking_gaps = state.get("missing_evidence", [])
        high_impact_followup = state.get("high_impact_followup", []) if isinstance(state.get("high_impact_followup"), list) else []
        optional_gaps = state.get("optional_gaps", []) if isinstance(state.get("optional_gaps"), list) else []
        result = (
            self.use_fallback_on_error(
                callback,
                lambda: self._llm_result(
                    conversation,
                    state.get("intent", "unclear_or_non_oral"),
                    state.get("slots", {}),
                    blocking_gaps,
                    high_impact_followup,
                    optional_gaps,
                ),
                lambda: self._heuristic_result(state),
            )
            if self.client
            else self._heuristic_result(state)
        )
        clinical_summary = sanitize_user_facing_text(result.get("clinical_summary", ""))
        uncertainty_note = sanitize_user_facing_text(result.get("uncertainty_note", ""))
        care_plan = sanitize_text_list(result.get("care_plan", []), limit=4)
        warning_signs = sanitize_text_list(result.get("warning_signs", []), limit=5)
        rationale = sanitize_text_list(result.get("rationale", []), limit=4)
        final_answer = sanitize_user_facing_text(result.get("final_answer", "请结合线下面诊进一步确认。"))
        payload = {
            "clinical_summary": clinical_summary,
            "care_plan": care_plan,
            "warning_signs": warning_signs,
            "branch_taken": "synthesis",
            "uncertainty_note": uncertainty_note,
            "high_impact_followup": high_impact_followup,
        }
        return {
            "clinical_summary": clinical_summary or "已完成初步综合研判。",
            "rationale": rationale,
            "care_plan": care_plan,
            "warning_signs": warning_signs,
            "final_answer": final_answer,
            "followup_history": list(dict.fromkeys([*state.get("followup_history", []), *state.get("selected_followup_dimensions", [])])),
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

    def _llm_result(
        self,
        conversation: str,
        intent: str,
        slots: dict[str, str],
        blocking_gaps: list[str],
        high_impact_followup: list[str],
        optional_gaps: list[str],
    ) -> dict:
        system_prompt, user_prompt = build_clinical_synthesis_prompts(
            conversation,
            intent,
            slots,
            blocking_gaps,
            high_impact_followup,
            optional_gaps,
        )
        return self.client.complete_json(system_prompt, user_prompt)

    def _heuristic_result(self, state: ConversationState) -> dict:
        intent = state.get("intent", "unclear_or_non_oral")
        slots = state.get("slots", {})
        high_impact_followup = state.get("high_impact_followup", []) if isinstance(state.get("high_impact_followup"), list) else []
        summary = "目前更像是需要进一步线下面诊确认的口腔问题。"
        uncertainty_note = "当前建议基于文字描述给出，仍需结合线下检查确认。"
        rationale: list[str] = []
        if slots.get("symptom"):
            rationale.append(f"目前整理出的主要问题是{slots['symptom']}。")
        if slots.get("duration"):
            rationale.append(f"结合现有信息，不适已持续{slots['duration']}。")
        if slots.get("pain_trigger"):
            rationale.append(f"现有线索提示其与{slots['pain_trigger']}有关，这对判断病因很关键。")
        if slots.get("knowledge_summary"):
            rationale.append(f"专科知识检索提示：{slots['knowledge_summary']}")
        care_plan = ["近期尽量减少刺激患处的冷、热、酸、甜或咬合负担。"]
        if intent == "post_op_guidance":
            summary = "目前更像是术后恢复中的局部反应，需要结合恢复阶段继续观察。"
            care_plan.extend([
                "保持术区清洁，避免吸吮、频繁舔舐或刺激伤口。",
                "若红肿、异味、渗血或疼痛明显加重，尽快联系医生复查。",
            ])
        elif intent == "treatment_decision":
            summary = "当前更适合结合症状和检查结果评估治疗必要性，而不是只凭一句话决定是否治疗。"
            care_plan.extend([
                "整理已有检查结果或医生建议，再结合当前症状判断方案是否合理。",
                "如果已经被建议根管、拔牙或修复，建议尽量补充影像或检查依据后再决策。",
            ])
        elif intent == "prevention_or_sensitivity":
            summary = "目前更像刺激敏感或早期局部问题，需要先做保守管理并观察是否持续。"
            care_plan.extend([
                "先减少酸性饮料、过冷过热刺激，并尝试使用抗敏感牙膏。",
                "如果不适越来越频繁、持续时间变长，建议尽快线下检查。",
            ])
        else:
            care_plan.extend([
                "若疼痛反复、持续时间变长或开始夜间自发痛，尽快前往正规口腔机构检查。",
                "如果知道患牙牙位或近期做过治疗，也可以继续补充给医生。",
            ])
        final_answer = (
            f"根据目前提供的信息，{summary} {uncertainty_note}"
            " 现阶段更适合给出分诊和护理建议，不能替代医生面诊、口内检查或影像检查。"
        )
        if high_impact_followup:
            supplement = "；".join(high_impact_followup[:2])
            final_answer += f" 如果你愿意进一步细化建议，也可以再补充：{supplement}。"
        return {
            "clinical_summary": summary,
            "uncertainty_note": uncertainty_note,
            "rationale": rationale[:4],
            "care_plan": care_plan[:4],
            "warning_signs": ["面部肿胀明显", "张口受限", "发热", "疼痛迅速加重", "术后异味或持续渗血"],
            "final_answer": final_answer,
            "followup_history": list(dict.fromkeys([*state.get("followup_history", []), *state.get("selected_followup_dimensions", [])])),
        }
