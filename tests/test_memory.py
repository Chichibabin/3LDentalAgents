from __future__ import annotations

import unittest

from oral_agent.memory import summarize_long_term_memory, update_long_term_memory


class LongTermMemoryTestCase(unittest.TestCase):
    def test_update_long_term_memory_merges_stable_profile_and_concerns(self) -> None:
        memory = update_long_term_memory(
            {
                "patient_profile": "高龄老人",
                "oral_devices": ["固定义齿"],
                "treatment_backgrounds": [],
                "recurring_concerns": ["右下后牙疼痛"],
                "risk_notes": ["面部肿胀明显"],
            },
            {
                "slots": {
                    "oral_device": "固定义齿",
                    "treatment_history": "补牙后",
                    "symptom": "异味、炎症",
                    "tooth_position": "右下后牙",
                },
                "clinical_summary": "目前更像局部炎症问题。",
                "warning_signs": ["持续出血", "张口受限"],
            },
        )
        self.assertEqual(memory["patient_profile"], "高龄老人")
        self.assertIn("固定义齿", memory["oral_devices"])
        self.assertIn("补牙后", memory["treatment_backgrounds"])
        self.assertIn("右下后牙：异味、炎症", memory["recurring_concerns"])
        self.assertTrue(memory["summary"])

    def test_summarize_long_term_memory_returns_human_readable_text(self) -> None:
        text = summarize_long_term_memory(
            {
                "patient_profile": "儿童",
                "oral_devices": ["正畸装置"],
                "treatment_backgrounds": ["补牙后"],
                "recurring_concerns": ["门牙牙龈增生"],
            }
        )
        self.assertIn("患者背景：儿童", text)
        self.assertIn("口内装置/修复背景", text)

