from __future__ import annotations

from oral_agent.agents.base import BaseAgent, EventCallback
from oral_agent.state import ConversationState
from oral_agent.tools import DentalImageTool, VisionToolError


class VisualToolAgent(BaseAgent):
    name = "Visual Tool"

    def __init__(self, tool: DentalImageTool | None = None):
        self.tool = tool

    def run(self, state: ConversationState, callback: EventCallback | None = None) -> ConversationState:
        images = state.get("current_images", [])
        if not images or self.tool is None:
            return state

        self.emit(
            "start",
            f"检测到本轮上传了 {len(images)} 张图片，正在调用视觉感知工具。",
            {"image_ids": [image.get("image_id", "") for image in images]},
            callback,
            title="视觉工具调用",
            next_action="分析图像并回传结构化观察结果",
        )

        observations = list(state.get("visual_observations", []))
        summaries: list[str] = []
        for image in images:
            try:
                result = self.tool.analyze_dental_image(image)
            except VisionToolError as exc:
                result = {
                    "tool_name": "analyze_dental_image",
                    "tool_version": "1.0",
                    "status": "error",
                    "image_id": image.get("image_id", ""),
                    "image_url": image.get("url", ""),
                    "visual_summary": "视觉工具未能完成本次分析。",
                    "findings": [],
                    "likely_conditions": [],
                    "recommended_followup": [],
                    "confidence": "low",
                    "raw_response": "",
                    "error_code": str(exc),
                }
            observations.append(result)
            if result.get("status") == "ok" and result.get("image_conclusion"):
                summaries.append(f"图片{image.get('image_id', '')}: {result['image_conclusion']}")

        merged_slots = dict(state.get("slots", {}))
        if summaries:
            merged_slots["visual_summary"] = "；".join(summaries)

        payload = {
            "tool_name": "analyze_dental_image",
            "image_count": len(images),
            "observations": observations[-len(images):],
        }
        return {
            "slots": merged_slots,
            "visual_observations": observations,
            "image_references": images,
            "trace": self.append_event(
                state,
                "complete",
                "视觉感知工具已返回图像观察结果，相关结论会作为本轮问诊证据继续参与判断。",
                payload,
                callback,
                title="视觉工具完成",
                next_action="进入意图解析",
            ),
        }
