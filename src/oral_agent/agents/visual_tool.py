from __future__ import annotations

from oral_agent.agents.base import BaseAgent, EventCallback
from oral_agent.state import ConversationState
from oral_agent.tools.base import execute_tool_call


class VisualToolAgent(BaseAgent):
    name = "Visual Tool"

    def __init__(self, tool: object | None = None):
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
        tool_results = list(state.get("tool_results", []))
        summaries: list[str] = []
        tool_name = getattr(self.tool, "TOOL_NAME", "analyze_dental_image")
        tool_version = getattr(self.tool, "TOOL_VERSION", "1.0")
        timeout_seconds = int(getattr(getattr(self.tool, "settings", None), "visual_tool", object()).timeout_seconds) if getattr(getattr(self.tool, "settings", None), "visual_tool", None) else 180
        for image in images:
            result, tool_result = execute_tool_call(
                tool_name=tool_name,
                tool_version=tool_version,
                timeout_seconds=timeout_seconds,
                operation=lambda image=image: self.tool.analyze_dental_image(image),
            )
            tool_results.append(tool_result)
            if result is None:
                result = {
                    "tool_name": tool_name,
                    "tool_version": tool_version,
                    "status": "error",
                    "image_id": image.get("image_id", ""),
                    "image_url": image.get("url", ""),
                    "visual_summary": "视觉工具未能完成本次分析。",
                    "findings": [],
                    "visible_signs": [],
                    "limitations": [tool_result.get("error_message", "视觉工具执行失败。")],
                    "likely_conditions": [],
                    "recommended_followup": [],
                    "confidence": "low",
                    "raw_response": tool_result.get("raw_response", ""),
                    "error_code": tool_result.get("error_code", ""),
                    "error_message": tool_result.get("error_message", ""),
                    "latency_ms": tool_result.get("latency_ms", 0),
                }
            observations.append(result)
            if result.get("status") == "ok" and result.get("image_conclusion"):
                confidence = (result.get("confidence") or "").lower()
                if confidence == "high":
                    summaries.append(f"图片{image.get('image_id', '')}: 图像线索提示{result['image_conclusion']}")
                elif confidence == "medium":
                    summaries.append(f"图片{image.get('image_id', '')}: 图像初步提示{result['image_conclusion']}")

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
            "tool_results": tool_results,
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
