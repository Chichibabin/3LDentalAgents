from __future__ import annotations

from oral_agent.agents.base import BaseAgent, EventCallback
from oral_agent.agents.prompts import build_inquiry_prompts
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
        blocking_gaps = state.get("missing_evidence", [])
        high_impact_followup = state.get("high_impact_followup", []) if isinstance(state.get("high_impact_followup"), list) else []
        optional_gaps = state.get("optional_gaps", []) if isinstance(state.get("optional_gaps"), list) else []
        result = (
            self.use_fallback_on_error(
                callback,
                lambda: self._llm_result(
                    conversation,
                    state.get("intent", "unclear_or_non_oral"),
                    blocking_gaps,
                    high_impact_followup,
                    optional_gaps,
                    state.get("slots", {}),
                ),
                lambda: self._heuristic_result(blocking_gaps, high_impact_followup),
            )
            if self.client
            else self._heuristic_result(blocking_gaps, high_impact_followup)
        )
        answer = self._normalize_follow_up_question(
            result.get("follow_up_question", "请补充更具体的口腔症状、持续时间和牙位信息。")
        )
        payload = {
            "follow_up_question": answer,
            "rationale": result.get("rationale", []),
            "branch_taken": "inquiry",
            "asked_dimensions": result.get("asked_dimensions", []),
            "followup_type": result.get("followup_type", "blocking"),
        }
        return {
            "follow_up_question": answer,
            "rationale": result.get("rationale", []),
            "final_answer": answer,
            "stop_reason": "awaiting_more_information",
            "followup_history": list(dict.fromkeys([*state.get("followup_history", []), *result.get("asked_dimensions", [])])),
            "trace": self.append_event(
                state,
                "complete",
                "已生成一轮更聚焦的追问，用于补足当前最关键的信息缺口。",
                payload,
                callback,
                title="追问已生成",
                next_action="等待用户补充信息",
            ),
        }

    def _llm_result(
        self,
        conversation: str,
        intent: str,
        blocking_gaps: list[str],
        high_impact_followup: list[str],
        optional_gaps: list[str],
        slots: dict[str, str],
    ) -> dict:
        system_prompt, user_prompt = build_inquiry_prompts(
            conversation,
            intent,
            blocking_gaps,
            high_impact_followup,
            optional_gaps,
            slots,
        )
        return self.client.complete_json(system_prompt, user_prompt)

    def _heuristic_result(self, blocking_gaps: list[str], high_impact_followup: list[str]) -> dict:
        if blocking_gaps:
            targets = blocking_gaps[:2]
            rationale = ["先补齐会直接阻断初步判断的关键信息，避免建议失真。"]
            followup_type = "blocking"
        elif high_impact_followup:
            targets = high_impact_followup[:2]
            rationale = ["当前虽然能给出泛化建议，但这些信息会明显影响个体化护理和诊疗重点。"]
            followup_type = "high_impact"
        else:
            question = "如果方便，请再补充最主要的不适表现和持续时间。"
            asked_dimensions = ["主要不适", "持续时间"]
            return {
                "follow_up_question": question,
                "rationale": ["只补最影响判断的信息，避免无效追问。"],
                "asked_dimensions": asked_dimensions,
                "followup_type": "generic",
            }
        question = "；".join(targets) + "。这些信息会直接影响下一步建议。"
        return {
            "follow_up_question": question,
            "rationale": rationale,
            "asked_dimensions": targets,
            "followup_type": followup_type,
        }

    def _normalize_follow_up_question(self, question: str) -> str:
        normalized = question.strip()
        normalized = self._deanchor_visual_assertions(normalized)
        replacements = {
            "用手指一下": "尽量描述一下",
            "用手指指一下": "尽量描述一下",
            "指给我看": "描述给我听",
            "拍张照片": "描述一下外观变化",
            "上传照片": "描述一下外观变化",
        }
        for source, target in replacements.items():
            normalized = normalized.replace(source, target)
        return normalized

    def _deanchor_visual_assertions(self, question: str) -> str:
        normalized = question.strip()
        normalized = normalized.replace("图片显示", "结合目前图片线索")
        normalized = normalized.replace("图像显示", "结合目前图片线索")
        normalized = normalized.replace("照片显示", "结合目前图片线索")
        normalized = normalized.replace("从图片看", "结合目前图片线索")
        normalized = normalized.replace("从照片看", "结合目前图片线索")

        # 不把图片线索写成确定事实，直接删除这类定锚前缀，改成更自然的确认式问法。
        normalized = normalized.replace("结合目前图片线索增生处覆盖着“原有缺损”", "为了更准确判断")
        normalized = normalized.replace("结合目前图片线索增生处覆盖着'原有缺损'", "为了更准确判断")
        normalized = normalized.replace("结合目前图片线索增生处覆盖着原有缺损", "为了更准确判断")

        normalized = normalized.replace("另外，这颗门牙近期有没有磕碰过，或者颜色是否变暗发灰了？", "另外，近期是否有磕碰史，或者门牙外观是否出现过明显变化？")
        normalized = normalized.replace("这颗门牙近期有没有磕碰过，或者颜色是否变暗发灰了？", "近期是否有磕碰史，或者门牙外观是否出现过明显变化？")

        normalized = normalized.replace("另外，", "")
        normalized = normalized.replace("；另外，", "；")
        normalized = normalized.replace("，，", "，")
        normalized = normalized.replace("。。", "。")

        if normalized.startswith("为了更准确判断，") and len(normalized) < 14:
            normalized = "为了更准确判断，还想再确认一点目前最明显的变化和持续时间。"
        elif normalized.startswith("为了更准确判断") and "？" in normalized:
            normalized = normalized.replace("为了更准确判断", "为了更准确判断，想再确认一下")
        return normalized.strip()
