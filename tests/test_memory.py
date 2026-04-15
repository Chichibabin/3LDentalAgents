from __future__ import annotations

import unittest

from oral_agent.memory import resolve_subject_binding, summarize_long_term_memory, update_long_term_memory


class LongTermMemoryTestCase(unittest.TestCase):
    def test_update_long_term_memory_merges_stable_profile_and_concerns(self) -> None:
        memory = update_long_term_memory(
            {
                "subject_label": "父亲",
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
        self.assertEqual(memory["subject_label"], "父亲")
        self.assertEqual(memory["patient_profile"], "高龄老人")
        self.assertIn("固定义齿", memory["oral_devices"])
        self.assertIn("补牙后", memory["treatment_backgrounds"])
        self.assertIn("右下后牙：异味、炎症", memory["recurring_concerns"])
        self.assertTrue(memory["summary"])

    def test_summarize_long_term_memory_returns_human_readable_text(self) -> None:
        text = summarize_long_term_memory(
            {
                "subject_label": "孩子",
                "patient_profile": "儿童",
                "oral_devices": ["正畸装置"],
                "treatment_backgrounds": ["补牙后"],
                "recurring_concerns": ["门牙牙龈增生"],
            }
        )
        self.assertIn("咨询对象：孩子", text)
        self.assertIn("患者背景：儿童", text)
        self.assertIn("口内装置/修复背景", text)

    def test_resolve_subject_binding_keeps_new_case_when_no_clear_match(self) -> None:
        resolution = resolve_subject_binding(
            "最近帮别人问一下假牙发炎的情况。",
            {"subject_id": "temp-1", "label": "临时咨询对象", "confidence": "low"},
            [{"subject_id": "s-1", "label": "父亲", "confidence": "high"}],
        )
        self.assertEqual(resolution["action"], "update_current")
        self.assertEqual(resolution["label"], "其他人")

    def test_resolve_subject_binding_can_reuse_explicit_previous_subject(self) -> None:
        resolution = resolve_subject_binding(
            "还是上次那位孩子，最近牙龈又肿了。",
            {"subject_id": "temp-1", "label": "临时咨询对象", "confidence": "low"},
            [{"subject_id": "s-1", "label": "孩子", "confidence": "high"}],
        )
        self.assertEqual(resolution["action"], "bind_existing")
        self.assertEqual(resolution["subject_id"], "s-1")
