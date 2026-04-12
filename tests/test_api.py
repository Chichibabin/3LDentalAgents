from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock

import httpx

from oral_agent.api import create_app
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
