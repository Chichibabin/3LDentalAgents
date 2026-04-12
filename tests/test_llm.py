from __future__ import annotations

import unittest

from oral_agent.llm import extract_json_object


class LLMParsingTestCase(unittest.TestCase):
    def test_extract_json_object_repairs_missing_trailing_brace(self) -> None:
        raw = '{"clinical_summary":"术后轻度肿胀","care_plan":["冷敷","观察"]'
        parsed = extract_json_object(raw)
        self.assertEqual(parsed["clinical_summary"], "术后轻度肿胀")
        self.assertEqual(parsed["care_plan"][0], "冷敷")

    def test_extract_json_object_handles_markdown_fence(self) -> None:
        raw = '```json\n{"risk_level":"low","red_flags":[]}\n```'
        parsed = extract_json_object(raw)
        self.assertEqual(parsed["risk_level"], "low")
        self.assertEqual(parsed["red_flags"], [])
