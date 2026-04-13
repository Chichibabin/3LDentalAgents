from __future__ import annotations

import base64
import mimetypes
import re
from pathlib import Path
from typing import Any

from openai import OpenAI

from oral_agent.config import Settings
from oral_agent.llm import extract_json_object
from oral_agent.state import ImageResource, VisualToolResult
from oral_agent.tools.base import ToolExecutionResult, build_tool_result


class VisionToolError(RuntimeError):
    pass


class DentalImageTool:
    """Stateless visual perception tool wrapped behind a stable protocol."""

    TOOL_NAME = "analyze_dental_image"
    TOOL_VERSION = "1.0"

    def __init__(self, settings: Settings):
        self.settings = settings
        self.client = OpenAI(
            api_key=settings.visual_tool.api_key,
            base_url=settings.visual_tool.base_url,
            timeout=float(settings.visual_tool.timeout_seconds),
        )

    def analyze_dental_image(self, image: ImageResource) -> VisualToolResult:
        image_path = Path(image["file_path"])
        if not image_path.exists():
            raise VisionToolError(f"image_not_found:{image_path}")
        data_url = self._as_data_url(image_path, image.get("mime_type") or "image/jpeg")
        raw_content = self._complete(data_url)
        content = self._strip_think_blocks(raw_content)
        try:
            parsed = extract_json_object(content)
            return {
                "tool_name": self.TOOL_NAME,
                "tool_version": self.TOOL_VERSION,
                "status": "ok",
                "image_id": image["image_id"],
                "image_url": image.get("url", ""),
                "image_conclusion": parsed.get("image_conclusion", parsed.get("visual_summary", "已完成图像观察。")),
                "visible_signs": parsed.get("visible_signs", parsed.get("findings", [])),
                "limitations": parsed.get("limitations", []),
                "visual_summary": parsed.get("visual_summary", "已完成图像观察。"),
                "findings": parsed.get("findings", []),
                "likely_conditions": parsed.get("likely_conditions", []),
                "recommended_followup": parsed.get("recommended_followup", []),
                "confidence": parsed.get("confidence", "medium"),
                "raw_response": content,
            }
        except Exception:
            cleaned = content.strip()
            return {
                "tool_name": self.TOOL_NAME,
                "tool_version": self.TOOL_VERSION,
                "status": "ok",
                "image_id": image["image_id"],
                "image_url": image.get("url", ""),
                "image_conclusion": cleaned[:120] or "视觉工具已返回结果，但未成功结构化。",
                "visible_signs": [cleaned[:240]] if cleaned else [],
                "limitations": ["本次图片结果未能完全结构化，建议结合原图和线下检查判断。"],
                "visual_summary": cleaned[:180] or "视觉工具已返回结果，但未成功结构化。",
                "findings": [cleaned[:240]] if cleaned else [],
                "likely_conditions": [],
                "recommended_followup": [],
                "confidence": "medium",
                "raw_response": cleaned,
            }

    def to_tool_result(self, result: VisualToolResult) -> ToolExecutionResult:
        return build_tool_result(
            tool_name=self.TOOL_NAME,
            tool_version=self.TOOL_VERSION,
            status=result.get("status", "ok"),
            result=result,
            raw_response=result.get("raw_response", ""),
            error_code=result.get("error_code", ""),
            error_message=result.get("error_message", ""),
            latency_ms=int(result.get("latency_ms", 0) or 0),
        )

    def _complete(self, data_url: str) -> str:
        response = self.client.chat.completions.create(
            model=self.settings.visual_tool.model,
            temperature=0,
            max_tokens=700,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "你是口腔影像视觉感知工具，只负责输出结构化视觉观察结果。"
                        "不要与用户闲聊，不要输出思维链，不要输出 markdown。"
                        "只输出 JSON。"
                    ),
                },
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": (
                                "请分析这张口腔影像，聚焦可见病灶、术区状态、牙体缺损、肿胀或异常表现。"
                                "只输出 JSON，格式为："
                                '{"image_conclusion":"","visible_signs":[""],"limitations":[""],'
                                '"visual_summary":"","findings":[""],"likely_conditions":[""],'
                                '"recommended_followup":[""],"confidence":"low|medium|high"}'
                            ),
                        },
                        {"type": "image_url", "image_url": {"url": data_url}},
                    ],
                },
            ],
            extra_body={"enable_thinking": False},
        )
        return response.choices[0].message.content or ""

    def _as_data_url(self, image_path: Path, mime_type: str) -> str:
        guessed_mime = mime_type or mimetypes.guess_type(str(image_path))[0] or "image/jpeg"
        encoded = base64.b64encode(image_path.read_bytes()).decode("utf-8")
        return f"data:{guessed_mime};base64,{encoded}"

    @staticmethod
    def _strip_think_blocks(content: str) -> str:
        """Remove reasoning blocks that some tool models still emit."""
        return re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL).strip()
