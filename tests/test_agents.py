from __future__ import annotations

import unittest

from oral_agent.agents.evidence_planner import EvidencePlannerAgent
from oral_agent.agents.inquiry import InquiryAgent
from oral_agent.agents.visual_tool import VisualToolAgent


class AgentUtilitiesTestCase(unittest.TestCase):
    def test_inquiry_question_is_normalized_for_text_ui(self) -> None:
        agent = InquiryAgent()
        normalized = agent._normalize_follow_up_question(
            "您说的这颗牙能用手指一下吗？也可以指给我看。"
        )
        self.assertNotIn("用手指一下", normalized)
        self.assertNotIn("指给我看", normalized)

    def test_grounded_summary_does_not_claim_unmentioned_symptoms_are_excluded(self) -> None:
        agent = EvidencePlannerAgent()
        summary = agent._grounded_summary(
            {
                "slots": {
                    "symptom": "敏感",
                    "duration": "最近",
                    "pain_trigger": "",
                    "tooth_position": "",
                    "negatives": "",
                }
            },
            "sufficient",
            [],
            ["如果方便，可补充大致牙位"],
            "provide_guidance",
        )
        self.assertNotIn("已排除", summary)
        self.assertIn("不能视为已经排除", summary)

    def test_visual_tool_agent_adds_visual_summary_to_slots(self) -> None:
        class FakeTool:
            def analyze_dental_image(self, image):
                return {
                    "tool_name": "analyze_dental_image",
                    "tool_version": "1.0",
                    "status": "ok",
                    "image_id": image["image_id"],
                    "image_conclusion": "图像更像右下后牙局部缺损影，需结合口内检查确认。",
                    "visible_signs": ["右下后牙邻面可见深色缺损影"],
                    "limitations": ["仅凭单张口腔照片无法替代口内探诊和影像检查"],
                    "visual_summary": "图中可见右下后牙邻面深色缺损影。",
                    "findings": ["右下后牙邻面可见深色缺损影"],
                    "likely_conditions": ["龋坏可能"],
                    "recommended_followup": ["建议结合口内检查"],
                    "confidence": "medium",
                    "raw_response": "",
                }

        agent = VisualToolAgent(FakeTool())
        result = agent.run(
            {
                "user_input": "帮我看看这张照片",
                "slots": {},
                "current_images": [
                    {"image_id": "img-1", "file_path": "/tmp/mock.jpg", "file_name": "mock.jpg", "mime_type": "image/jpeg"}
                ],
                "visual_observations": [],
                "trace": [],
            }
        )
        self.assertIn("visual_summary", result["slots"])
        self.assertEqual(result["visual_observations"][0]["image_id"], "img-1")
        self.assertEqual(result["visual_observations"][0]["image_conclusion"], "图像更像右下后牙局部缺损影，需结合口内检查确认。")
