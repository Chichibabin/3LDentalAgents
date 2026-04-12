from __future__ import annotations

import unittest
from unittest.mock import AsyncMock

import httpx

from oral_agent.api import create_app
from oral_agent.config import AppSettings, LLMSettings, Settings


class ApiTestCase(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.app = create_app(Settings(llm=LLMSettings(api_key="sk-test-key"), app=AppSettings()))
        self.transport = httpx.ASGITransport(app=self.app)
        self.client = httpx.AsyncClient(transport=self.transport, base_url="http://test")

    async def asyncTearDown(self) -> None:
        await self.client.aclose()

    async def test_root_health(self) -> None:
        response = await self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")

    async def test_create_conversation_and_get_state(self) -> None:
        response = await self.client.post("/api/conversations")
        self.assertEqual(response.status_code, 200)
        conversation_id = response.json()["conversation_id"]

        state_response = await self.client.get(f"/api/conversations/{conversation_id}/state")
        self.assertEqual(state_response.status_code, 200)
        self.assertEqual(state_response.json()["conversation_id"], conversation_id)
        self.assertIn("turns", state_response.json())

    async def test_send_message_accepts_request(self) -> None:
        conversation_id = (await self.client.post("/api/conversations")).json()["conversation_id"]
        self.app.state.conversations.submit_message = AsyncMock(return_value=None)
        response = await self.client.post(
            f"/api/conversations/{conversation_id}/messages",
            json={"message": "右下后槽牙喝冷水会疼"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "accepted")
