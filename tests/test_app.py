from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from oral_agent.config import AppSettings, LLMSettings, Settings
from oral_agent.security import hash_password
from oral_agent.services.conversations import ConversationService


class ConversationServiceTestCase(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        settings = Settings(
            llm=LLMSettings(api_key="sk-test-key"),
            app=AppSettings(
                db_path=str(Path(self.temp_dir.name) / "service.sqlite3"),
                upload_dir=str(Path(self.temp_dir.name) / "uploads"),
            ),
        )
        self.service = ConversationService(settings)
        self.user_id = self.service.storage.create_user("alice", hash_password("secret123"), "2025-01-01T00:00:00+00:00")
        self.session = self.service.create_conversation(self.user_id)

    async def asyncTearDown(self) -> None:
        self.temp_dir.cleanup()

    async def test_subscriber_receives_events(self) -> None:
        queue = await self.service.add_subscriber(self.user_id, self.session["conversation_id"])
        self.service.broadcast(
            self.session["conversation_id"],
            {
                "agent": "System",
                "phase": "update",
                "title": "系统状态",
                "message": "hello",
                "payload": {"branch_taken": "inquiry"},
                "turn_id": "turn-1",
                "next_action": "",
                "timestamp": "",
            },
        )
        event = await queue.get()
        self.assertEqual(event["message"], "hello")
        self.assertEqual(event["payload"]["branch_taken"], "inquiry")

    async def test_get_state_contains_turns(self) -> None:
        payload = self.service.get_state(self.user_id, self.session["conversation_id"])
        self.assertIn("turns", payload)
        self.assertEqual(payload["turns"], [])
