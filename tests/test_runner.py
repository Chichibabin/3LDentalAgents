from __future__ import annotations

import unittest

from oral_agent.orchestration.runner import run_turn


class RunTurnTestCase(unittest.TestCase):
    def test_followup_path_emits_events(self) -> None:
        events = []
        result = run_turn("牙疼，怎么办？", event_callback=events.append)
        self.assertEqual(result["stop_reason"], "awaiting_more_information")
        self.assertTrue(events)
        self.assertEqual(events[0]["agent"], "Router Agent")
        self.assertIn("title", events[0])
        self.assertIn("follow_up_question", result)
        self.assertFalse(any(event["agent"] == "Clinical Synthesis Agent" for event in events))

    def test_synthesis_path_completes_without_followup(self) -> None:
        events = []
        result = run_turn("右下后槽牙这几天喝冷水就疼，昨晚也疼，以前补过。", event_callback=events.append)
        self.assertEqual(result["stop_reason"], "completed")
        self.assertIn("final_answer", result)
        self.assertFalse(any(event["agent"] == "Inquiry Agent" for event in events))

    def test_sensitivity_case_is_not_mechanically_blocked(self) -> None:
        result = run_turn("喝酸汽水牙就会疼，持续4-5秒，没有明显龋坏。")
        self.assertIn(result["intent"], {"prevention_or_sensitivity", "symptom_assessment"})
        self.assertEqual(result.get("sufficiency_status"), "sufficient")
        self.assertIsInstance(result.get("optional_gaps"), list)
        self.assertNotEqual(result.get("missing_evidence"), ["请说明症状持续了多久", "请说明大致牙位"])

    def test_post_op_case_uses_post_op_guidance(self) -> None:
        result = run_turn("拔牙后第三天伤口发白，有点疼。")
        self.assertEqual(result["intent"], "post_op_guidance")

    def test_high_risk_overrides_answer(self) -> None:
        result = run_turn("拔牙后脸肿了还发热，张口受限。")
        self.assertEqual(result["risk_level"], "high")
        self.assertIn("尽快到正规口腔急诊", result["final_answer"])
