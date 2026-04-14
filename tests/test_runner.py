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

    def test_prevention_case_is_not_mechanically_blocked(self) -> None:
        result = run_turn("最近刷牙和喝冷水时牙有点敏感，想知道平时该怎么护理。")
        self.assertEqual(result["intent"], "prevention_or_sensitivity")
        self.assertEqual(result.get("sufficiency_status"), "sufficient")
        self.assertIsInstance(result.get("optional_gaps"), list)
        self.assertEqual(result.get("stop_reason"), "completed")

    def test_generic_symptom_case_can_synthesize_with_context(self) -> None:
        result = run_turn("左下大牙这两天咬东西会痛，越来越明显。")
        self.assertEqual(result["intent"], "symptom_assessment")
        self.assertEqual(result.get("sufficiency_status"), "sufficient")
        self.assertEqual(result.get("stop_reason"), "completed")

    def test_post_op_case_uses_post_op_guidance(self) -> None:
        result = run_turn("拔牙后第三天伤口发白，有点疼。")
        self.assertEqual(result["intent"], "post_op_guidance")

    def test_personalized_elderly_denture_case_gives_guidance_with_embedded_followup(self) -> None:
        events = []
        result = run_turn(
            "80周岁的老人，现有固定义齿，但口腔出现炎症和异味，建议的口腔保健和诊疗重点是什么？",
            event_callback=events.append,
        )
        self.assertEqual(result["intent"], "symptom_assessment")
        self.assertEqual(result["stop_reason"], "completed")
        self.assertTrue(result.get("high_impact_followup"))
        self.assertIn("如果你愿意进一步细化建议", result["final_answer"])
        self.assertFalse(any(event["agent"] == "Inquiry Agent" for event in events))
        self.assertTrue(any(event["agent"] == "Clinical Synthesis Agent" for event in events))

    def test_high_risk_overrides_answer(self) -> None:
        result = run_turn("拔牙后脸肿了还发热，张口受限。")
        self.assertEqual(result["risk_level"], "high")
        self.assertIn("尽快到正规口腔急诊", result["final_answer"])
