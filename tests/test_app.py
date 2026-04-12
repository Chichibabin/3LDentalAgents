from __future__ import annotations

import unittest

from oral_agent.config import AppSettings, LLMSettings, Settings
from oral_agent.services.conversations import ConversationService


class ConversationServiceTestCase(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        settings = Settings(llm=LLMSettings(api_key="sk-test-key"), app=AppSettings())
        self.service = ConversationService(settings)
        self.session = self.service.create_conversation()

    async def test_subscriber_receives_events(self) -> None:
        queue = await self.service.add_subscriber(self.session.id)
        self.service.broadcast(self.session.id, {"agent": "System", "phase": "update", "message": "hello", "payload": {}, "timestamp": ""})
        event = await queue.get()
        self.assertEqual(event["message"], "hello")
