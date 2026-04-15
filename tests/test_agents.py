from __future__ import annotations

import unittest

from oral_agent.agents.evidence_planner import EvidencePlannerAgent
from oral_agent.agents.inquiry import InquiryAgent
from oral_agent.agents.knowledge_tool import KnowledgeToolAgent
from oral_agent.agents.router import RouterAgent
from oral_agent.agents.utils import determine_sufficiency, prioritize_followup_gaps, sanitize_user_facing_text
from oral_agent.agents.visual_tool import VisualToolAgent


class AgentUtilitiesTestCase(unittest.TestCase):
    def test_inquiry_question_is_normalized_for_text_ui(self) -> None:
        agent = InquiryAgent()
        normalized = agent._normalize_follow_up_question(
            "您说的这颗牙能用手指一下吗？也可以指给我看。"
        )
        self.assertNotIn("用手指一下", normalized)
        self.assertNotIn("指给我看", normalized)

    def test_inquiry_question_does_not_anchor_on_uncertain_visual_assertions(self) -> None:
        agent = InquiryAgent()
        normalized = agent._normalize_follow_up_question(
            "图片显示增生处覆盖着“原有缺损”，另外，这颗门牙近期有没有磕碰过，或者颜色是否变暗发灰了？"
        )
        self.assertNotIn("图片显示", normalized)
        self.assertNotIn("原有缺损", normalized)
        self.assertIn("为了更准确判断", normalized)
        self.assertIn("近期是否有磕碰史", normalized)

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
            [],
            ["如果方便，可补充大致牙位"],
            "provide_guidance",
        )
        self.assertNotIn("已排除", summary)
        self.assertIn("不能视为已经排除", summary)

    def test_grounded_summary_explains_high_impact_followup(self) -> None:
        agent = EvidencePlannerAgent()
        summary = agent._grounded_summary(
            {
                "slots": {
                    "symptom": "炎症、异味",
                    "duration": "",
                    "pain_trigger": "",
                    "tooth_position": "",
                    "negatives": "",
                }
            },
            "sufficient",
            [],
            ["炎症具体表现", "日常清洁习惯"],
            [],
            "provide_guidance",
        )
        self.assertIn("个体化建议", summary)
        self.assertIn("并入回复", summary)

    def test_evidence_planner_allows_guidance_with_personalized_context_gaps(self) -> None:
        agent = EvidencePlannerAgent()
        result = agent.run(
            {
                "user_input": "80周岁的老人，现有固定义齿，但口腔出现炎症和异味，建议的口腔保健和诊疗重点是什么？",
                "intent": "symptom_assessment",
                "slots": {
                    "symptom": "炎症、异味",
                    "patient_profile": "高龄老人",
                    "oral_device": "固定义齿",
                    "bad_odor": "有异味",
                },
                "trace": [],
            }
        )
        self.assertEqual(result["decision"], "provide_guidance")
        self.assertTrue(result["high_impact_followup"])
        self.assertEqual(result["sufficiency_status"], "sufficient")

    def test_followup_priority_matrix_prefers_high_value_personalized_questions(self) -> None:
        blocking, high_impact, optional, _ = prioritize_followup_gaps(
            "symptom_assessment",
            {
                "symptom": "炎症、异味",
                "oral_device": "固定义齿",
                "patient_profile": "高龄老人",
                "bad_odor": "有异味",
            },
            "80周岁的老人，现有固定义齿，但口腔出现炎症和异味，建议的口腔保健和诊疗重点是什么？",
        )
        self.assertEqual(blocking, [])
        self.assertTrue(high_impact)
        self.assertIn("最明显的异常表现和变化趋势", high_impact[0])
        self.assertTrue(optional)

    def test_followup_priority_matrix_skips_already_invited_soft_followup_dimensions(self) -> None:
        blocking, high_impact, optional, _ = prioritize_followup_gaps(
            "symptom_assessment",
            {
                "symptom": "炎症、异味",
                "oral_device": "固定义齿",
                "patient_profile": "高龄老人",
                "bad_odor": "有异味",
            },
            "80周岁的老人，现有固定义齿，但口腔出现炎症和异味，建议的口腔保健和诊疗重点是什么？",
            followup_history=["表现和变化趋势", "治疗或修复背景"],
        )
        self.assertEqual(blocking, [])
        self.assertEqual(high_impact, [])

    def test_determine_sufficiency_stops_second_round_soft_followup(self) -> None:
        sufficiency_status, blocking, high_impact, optional, selected, checklist, reasoning = determine_sufficiency(
            "symptom_assessment",
            {
                "symptom": "炎症、异味",
                "patient_profile": "高龄老人",
                "oral_device": "固定义齿",
                "bad_odor": "有异味",
                "duration": "两周",
                "bleeding": "有出血",
            },
            "80周岁的老人，现有固定义齿，但口腔出现炎症和异味，建议的口腔保健和诊疗重点是什么？",
            followup_history=["表现和变化趋势"],
        )
        self.assertEqual(sufficiency_status, "sufficient")
        self.assertEqual(blocking, [])
        self.assertEqual(high_impact, [])
        self.assertIn("不再继续展开新的非阻断性追问", reasoning)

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

    def test_router_heuristic_sets_knowledge_trigger_for_treatment_decision(self) -> None:
        agent = RouterAgent()
        result = agent.run(
            {
                "user_input": "医生说这颗牙可能要根管治疗，真的必须做吗？",
                "conversation_history": [],
                "slots": {},
                "trace": [],
            }
        )
        self.assertEqual(result["intent"], "treatment_decision")
        self.assertTrue(result["knowledge_requested"])
        self.assertIn("知识", result["knowledge_reason"])

    def test_knowledge_tool_agent_adds_summary_and_evidence(self) -> None:
        class FakeKnowledgeTool:
            TOOL_NAME = "retrieve_oral_knowledge"
            TOOL_VERSION = "1.0"
            settings = type("Settings", (), {"knowledge_tool": type("Knowledge", (), {"timeout_seconds": 5})()})()

            def retrieve_oral_knowledge(self, query, *, intent="", conversation=""):
                return {
                    "tool_name": "retrieve_oral_knowledge",
                    "tool_version": "1.0",
                    "status": "ok",
                    "knowledge_summary": "知识图谱提示该问题与根管治疗适应症和牙髓炎表现相关。",
                    "resolved_entities": [{"name": "牙髓炎", "label": "口腔疾病", "score": 0.9, "match_type": "vector"}],
                    "resolved_relations": [{"head": "根管治疗", "relation": "治疗", "tail": "牙髓炎"}],
                    "evidence_nodes": [{"name": "牙髓炎", "labels": ["口腔疾病"], "properties": {"名称": "牙髓炎"}}],
                    "evidence_paths": [{"head": "根管治疗", "relation": "治疗", "tail": "牙髓炎"}],
                    "limitations": ["仅作为图谱辅助依据，仍需结合临床检查。"],
                    "confidence": "medium",
                    "raw_response": "",
                }

        agent = KnowledgeToolAgent(FakeKnowledgeTool())
        result = agent.run(
            {
                "user_input": "根管治疗真的必须做吗？",
                "intent": "treatment_decision",
                "knowledge_requested": True,
                "knowledge_reason": "需要补充治疗适应症依据",
                "slots": {},
                "knowledge_observations": [],
                "tool_results": [],
                "trace": [],
            }
        )
        self.assertEqual(result["knowledge_summary"], "知识图谱提示该问题与根管治疗适应症和牙髓炎表现相关。")
        self.assertIn("knowledge_summary", result["slots"])
        self.assertEqual(result["knowledge_evidence"]["entities"][0]["name"], "牙髓炎")

    def test_user_facing_text_sanitizes_markdown_formatting(self) -> None:
        text = "1. **关于手术大小**：属于常规治疗。\n- **注意事项**：术后要复诊。\n*温馨提示：不能替代面诊。*"
        sanitized = sanitize_user_facing_text(text)
        self.assertNotIn("**", sanitized)
        self.assertNotIn("*温馨提示", sanitized)
        self.assertIn("关于手术大小", sanitized)
        self.assertIn("• 注意事项", sanitized)

    def test_user_facing_text_does_not_directly_attribute_inferred_slots_to_user(self) -> None:
        text = "您提到增生覆盖了原有缺损处，因此需要进一步检查。"
        sanitized = sanitize_user_facing_text(text)
        self.assertNotIn("您提到", sanitized)
        self.assertIn("根据目前提供的信息", sanitized)
