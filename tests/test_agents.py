from __future__ import annotations

import unittest

from oral_agent.agents.evidence_planner import EvidencePlannerAgent
from oral_agent.agents.inquiry import InquiryAgent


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
