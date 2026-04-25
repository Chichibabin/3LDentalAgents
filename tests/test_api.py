from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock

import httpx

from oral_agent.api import _resolve_image_file_path, create_app
from oral_agent.config import AppSettings, LLMSettings, Settings


class ApiTestCase(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        settings = Settings(
            llm=LLMSettings(api_key="sk-test-key"),
            app=AppSettings(
                db_path=str(Path(self.temp_dir.name) / "test.sqlite3"),
                upload_dir=str(Path(self.temp_dir.name) / "uploads"),
            ),
        )
        self.app = create_app(settings)
        self.transport = httpx.ASGITransport(app=self.app)
        self.client = httpx.AsyncClient(transport=self.transport, base_url="http://test")

    async def asyncTearDown(self) -> None:
        await self.client.aclose()
        self.temp_dir.cleanup()

    async def auth_headers(self) -> dict[str, str]:
        response = await self.client.post("/api/auth/register", json={"username": "alice", "password": "secret123"})
        token = response.json()["token"]
        return {"Authorization": f"Bearer {token}"}

    async def test_root_health(self) -> None:
        response = await self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")

    async def test_register_and_me(self) -> None:
        register = await self.client.post("/api/auth/register", json={"username": "alice", "password": "secret123"})
        self.assertEqual(register.status_code, 200)
        token = register.json()["token"]
        me = await self.client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.json()["user"]["username"], "alice")

    async def test_create_conversation_and_get_state(self) -> None:
        headers = await self.auth_headers()
        response = await self.client.post("/api/conversations", headers=headers)
        self.assertEqual(response.status_code, 200)
        conversation_id = response.json()["conversation_id"]

        state_response = await self.client.get(f"/api/conversations/{conversation_id}/state", headers=headers)
        self.assertEqual(state_response.status_code, 200)
        self.assertEqual(state_response.json()["conversation_id"], conversation_id)
        self.assertIn("turns", state_response.json())
        self.assertEqual(state_response.json()["subject_label"], "临时咨询对象")
        self.assertTrue(state_response.json()["subject_id"])

    async def test_delete_conversation(self) -> None:
        headers = await self.auth_headers()
        conversation_id = (await self.client.post("/api/conversations", headers=headers)).json()["conversation_id"]
        deleted = await self.client.delete(f"/api/conversations/{conversation_id}", headers=headers)
        self.assertEqual(deleted.status_code, 200)
        missing = await self.client.get(f"/api/conversations/{conversation_id}/state", headers=headers)
        self.assertEqual(missing.status_code, 404)

    async def test_list_conversations_requires_auth(self) -> None:
        response = await self.client.get("/api/conversations")
        self.assertEqual(response.status_code, 401)

    async def test_send_message_accepts_request(self) -> None:
        headers = await self.auth_headers()
        conversation_id = (await self.client.post("/api/conversations", headers=headers)).json()["conversation_id"]
        self.app.state.conversations.submit_message = AsyncMock(return_value=None)
        response = await self.client.post(
            f"/api/conversations/{conversation_id}/messages",
            json={"message": "右下后槽牙喝冷水会疼"},
            headers=headers,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "accepted")

    async def test_upload_image_and_fetch_state(self) -> None:
        headers = await self.auth_headers()
        conversation_id = (await self.client.post("/api/conversations", headers=headers)).json()["conversation_id"]
        upload = await self.client.post(
            f"/api/conversations/{conversation_id}/images",
            headers=headers,
            files={"file": ("tooth.png", b"fake-image-bytes", "image/png")},
        )
        self.assertEqual(upload.status_code, 200)
        image = upload.json()["image"]
        self.assertTrue(image["url"].endswith(f"/api/images/{image['image_id']}?token=" + headers["Authorization"][7:]))

        state = await self.client.get(f"/api/conversations/{conversation_id}/state", headers=headers)
        self.assertEqual(state.status_code, 200)
        self.assertEqual(len(state.json()["pending_images"]), 1)

        fetched = await self.client.get(image["url"])
        self.assertEqual(fetched.status_code, 200)
        self.assertEqual(fetched.headers["content-type"], "image/png")

    async def test_resolve_image_file_path_remaps_legacy_upload_path(self) -> None:
        legacy_path = "/home/sjqi/3LDentalAgents/data/uploads/1/conversation-id/image-id.png"
        current_path = Path(self.temp_dir.name) / "uploads" / "1" / "conversation-id" / "image-id.png"
        current_path.parent.mkdir(parents=True, exist_ok=True)
        current_path.write_bytes(b"fake-image-bytes")

        resolved = _resolve_image_file_path(legacy_path, str(Path(self.temp_dir.name) / "uploads"))
        self.assertEqual(resolved, current_path.resolve())

    async def test_state_serializes_visual_observation_cards(self) -> None:
        headers = await self.auth_headers()
        conversation_id = (await self.client.post("/api/conversations", headers=headers)).json()["conversation_id"]
        image_upload = await self.client.post(
            f"/api/conversations/{conversation_id}/images",
            headers=headers,
            files={"file": ("oral.png", b"fake-image-bytes", "image/png")},
        )
        image = image_upload.json()["image"]
        self.app.state.conversations.storage.update_image_analysis(
            image["image_id"],
            {
                "tool_name": "analyze_dental_image",
                "tool_version": "1.0",
                "status": "ok",
                "image_id": image["image_id"],
                "image_conclusion": "图像更像局部牙体缺损表现。",
                "visible_signs": ["牙体局部可见深色缺损影"],
                "limitations": ["单张照片无法替代口内探诊"],
                "visual_summary": "图像可见局部牙体缺损影。",
                "confidence": "medium",
            },
        )
        self.app.state.conversations.storage.complete_turn(
            conversation_id,
            "turn-1",
            "这是测试回复",
            {
                "visual_observations": [
                    {
                        "tool_name": "analyze_dental_image",
                        "tool_version": "1.0",
                        "status": "ok",
                        "image_id": image["image_id"],
                        "image_conclusion": "图像更像局部牙体缺损表现。",
                        "visible_signs": ["牙体局部可见深色缺损影"],
                        "limitations": ["单张照片无法替代口内探诊"],
                        "visual_summary": "图像可见局部牙体缺损影。",
                        "confidence": "medium",
                    }
                ]
            },
            "2026-01-01T00:00:00+00:00",
        )
        state = await self.client.get(f"/api/conversations/{conversation_id}/state", headers=headers)
        self.assertEqual(state.status_code, 200)
        observation = state.json()["last_state"]["visual_observations"][0]
        self.assertEqual(observation["image_conclusion"], "图像更像局部牙体缺损表现。")
        self.assertEqual(observation["visible_signs"][0], "牙体局部可见深色缺损影")
        self.assertEqual(observation["limitations"][0], "单张照片无法替代口内探诊")
        self.assertTrue(observation["image_url"].endswith(f"/api/images/{image['image_id']}?token=" + headers["Authorization"][7:]))
        self.assertEqual(state.json()["last_state"]["image_references"][0]["image_id"], image["image_id"])

    async def test_state_serializes_knowledge_observation_cards(self) -> None:
        headers = await self.auth_headers()
        conversation_id = (await self.client.post("/api/conversations", headers=headers)).json()["conversation_id"]
        self.app.state.conversations.storage.complete_turn(
            conversation_id,
            "turn-knowledge",
            "这是知识工具测试回复",
            {
                "knowledge_observations": [
                    {
                        "tool_name": "retrieve_oral_knowledge",
                        "tool_version": "1.0",
                        "status": "ok",
                        "knowledge_summary": "知识图谱提示妊娠期龈炎通常应前往牙周相关科室就诊。",
                        "resolved_entities": [{"name": "妊娠期龈炎", "label": "口腔疾病", "score": 1.0, "match_type": "exact"}],
                        "resolved_relations": [{"head": "妊娠期龈炎", "relation": "就诊", "tail": "牙周科"}],
                        "evidence_nodes": [],
                        "evidence_paths": [{"head": "妊娠期龈炎", "relation": "就诊", "tail": "牙周科"}],
                        "limitations": ["具体分诊仍需结合实际医院设置。"],
                        "confidence": "medium",
                    }
                ],
                "knowledge_summary": "知识图谱提示妊娠期龈炎通常应前往牙周相关科室就诊。",
            },
            "2026-01-01T00:00:00+00:00",
        )
        state = await self.client.get(f"/api/conversations/{conversation_id}/state", headers=headers)
        self.assertEqual(state.status_code, 200)
        observation = state.json()["last_state"]["knowledge_observations"][0]
        self.assertEqual(observation["knowledge_summary"], "知识图谱提示妊娠期龈炎通常应前往牙周相关科室就诊。")
        self.assertEqual(observation["resolved_relations"][0]["tail"], "牙周科")

    async def test_delete_uploaded_image(self) -> None:
        headers = await self.auth_headers()
        conversation_id = (await self.client.post("/api/conversations", headers=headers)).json()["conversation_id"]
        upload = await self.client.post(
            f"/api/conversations/{conversation_id}/images",
            headers=headers,
            files={"file": ("tooth.png", b"fake-image-bytes", "image/png")},
        )
        image_id = upload.json()["image"]["image_id"]
        deleted = await self.client.delete(f"/api/images/{image_id}", headers=headers)
        self.assertEqual(deleted.status_code, 200)
        missing = await self.client.get(upload.json()["image"]["url"])
        self.assertEqual(missing.status_code, 404)

    async def test_state_includes_long_term_memory(self) -> None:
        headers = await self.auth_headers()
        conversation_id = (await self.client.post("/api/conversations", headers=headers)).json()["conversation_id"]
        initial = await self.client.get(f"/api/conversations/{conversation_id}/state", headers=headers)
        subject_id = initial.json()["subject_id"]
        self.app.state.conversations.storage.upsert_subject_memory(
            subject_id,
            {
                "subject_label": "父亲",
                "patient_profile": "高龄老人",
                "oral_devices": ["固定义齿"],
                "treatment_backgrounds": ["补牙后"],
                "recurring_concerns": ["右下后牙疼痛"],
                "risk_notes": [],
                "summary": "咨询对象：父亲；患者背景：高龄老人；口内装置/修复背景：固定义齿",
            },
            "2026-01-01T00:00:00+00:00",
        )
        state = await self.client.get(f"/api/conversations/{conversation_id}/state", headers=headers)
        self.assertEqual(state.status_code, 200)
        self.assertEqual(state.json()["long_term_memory"]["patient_profile"], "高龄老人")
        self.assertIn("固定义齿", state.json()["long_term_memory"]["summary"])
        self.assertEqual(state.json()["last_state"]["long_term_memory"]["patient_profile"], "高龄老人")

    async def test_update_conversation_subject(self) -> None:
        headers = await self.auth_headers()
        conversation_id = (await self.client.post("/api/conversations", headers=headers)).json()["conversation_id"]
        created = await self.client.patch(
            f"/api/conversations/{conversation_id}/subject",
            headers=headers,
            json={"label": "父亲"},
        )
        self.assertEqual(created.status_code, 200)
        state = await self.client.get(f"/api/conversations/{conversation_id}/state", headers=headers)
        self.assertEqual(state.status_code, 200)
        self.assertEqual(state.json()["subject_label"], "父亲")
        self.assertEqual(state.json()["last_state"]["subject_label"], "父亲")

    async def test_export_conversation_markdown_contains_turns_and_events(self) -> None:
        headers = await self.auth_headers()
        conversation_id = (await self.client.post("/api/conversations", headers=headers)).json()["conversation_id"]
        storage = self.app.state.conversations.storage
        storage.create_turn(conversation_id, "turn-export", "我牙疼", "2026-01-01T00:00:00+00:00")
        storage.append_event(
            conversation_id,
            {
                "turn_id": "turn-export",
                "agent": "Router Agent",
                "phase": "complete",
                "title": "意图解析",
                "message": "已识别为症状分诊问题。",
                "payload": {"intent": "symptom_assessment"},
                "next_action": "进入证据评估",
                "timestamp": "2026-01-01T00:00:01+00:00",
            },
        )
        storage.complete_turn(
            conversation_id,
            "turn-export",
            "建议尽快线下检查。",
            {"clinical_summary": "考虑牙髓相关问题。"},
            "2026-01-01T00:00:02+00:00",
        )
        response = await self.client.get(f"/api/conversations/{conversation_id}/export", headers=headers)
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/markdown", response.headers["content-type"])
        body = response.text
        self.assertIn("# 我牙疼", body)
        self.assertIn("## 第1轮", body)
        self.assertIn("### 用户输入", body)
        self.assertIn("我牙疼", body)
        self.assertIn("#### 步骤1：意图解析", body)
        self.assertIn("```json", body)
        self.assertIn("### 最终回复", body)
        self.assertIn("建议尽快线下检查。", body)
