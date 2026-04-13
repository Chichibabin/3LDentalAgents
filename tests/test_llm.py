from __future__ import annotations

import unittest

from oral_agent.llm import extract_json_object
from oral_agent.tools.vision import DentalImageTool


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

    def test_strip_think_blocks_before_json_parsing(self) -> None:
        raw = (
            "<think>先分析图像，再输出结果</think>"
            '{"image_conclusion":"牙面可见白垩色脱矿斑块","visible_signs":["白垩色斑块"]}'
        )
        cleaned = DentalImageTool._strip_think_blocks(raw)
        parsed = extract_json_object(cleaned)
        self.assertEqual(parsed["image_conclusion"], "牙面可见白垩色脱矿斑块")
        self.assertEqual(parsed["visible_signs"], ["白垩色斑块"])
