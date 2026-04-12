from __future__ import annotations

import unittest

from oral_agent.graph import build_graph


class BuildGraphTestCase(unittest.TestCase):
    def test_graph_followup_path(self) -> None:
        graph = build_graph()
        result = graph.invoke(
            {
                "user_input": "牙疼，怎么办？",
                "conversation_history": [],
                "slots": {},
                "trace": [],
            }
        )
        self.assertEqual(result["stop_reason"], "awaiting_more_information")
        self.assertIn("follow_up_question", result)

    def test_graph_synthesis_path(self) -> None:
        graph = build_graph()
        result = graph.invoke(
            {
                "user_input": "右下后槽牙这几天喝冷水就疼，昨晚也疼，以前补过。",
                "conversation_history": [],
                "slots": {},
                "trace": [],
            }
        )
        self.assertEqual(result["stop_reason"], "completed")
        self.assertIn("final_answer", result)
        self.assertEqual(result["decision"], "provide_guidance")
