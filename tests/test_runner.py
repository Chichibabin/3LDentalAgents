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

    def test_synthesis_path_completes(self) -> None:
        result = run_turn("右下后槽牙这几天喝冷水就疼，昨晚也疼。")
        self.assertEqual(result["stop_reason"], "completed")
        self.assertIn("final_answer", result)

    def test_high_risk_overrides_answer(self) -> None:
        result = run_turn("拔牙后脸肿了还发热，张口受限。")
        self.assertEqual(result["risk_level"], "high")
        self.assertIn("尽快到正规口腔急诊", result["final_answer"])
