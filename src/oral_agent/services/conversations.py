from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import uuid4

from oral_agent.config import Settings
from oral_agent.orchestration.runner import run_turn
from oral_agent.state import ConversationState, TraceEvent


@dataclass
class ConversationSession:
    id: str
    messages: list[dict[str, str]] = field(default_factory=list)
    slots: dict[str, str] = field(default_factory=dict)
    last_state: ConversationState = field(default_factory=dict)
    processing: bool = False
    subscribers: list[asyncio.Queue] = field(default_factory=list)


class ConversationService:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.sessions: dict[str, ConversationSession] = {}

    def create_conversation(self) -> ConversationSession:
        session = ConversationSession(id=str(uuid4()))
        self.sessions[session.id] = session
        return session

    def get_session(self, conversation_id: str) -> ConversationSession:
        if conversation_id not in self.sessions:
            raise KeyError(conversation_id)
        return self.sessions[conversation_id]

    async def add_subscriber(self, conversation_id: str) -> asyncio.Queue:
        session = self.get_session(conversation_id)
        queue: asyncio.Queue = asyncio.Queue()
        session.subscribers.append(queue)
        return queue

    def remove_subscriber(self, conversation_id: str, queue: asyncio.Queue) -> None:
        session = self.get_session(conversation_id)
        if queue in session.subscribers:
            session.subscribers.remove(queue)

    def broadcast(self, conversation_id: str, event: TraceEvent) -> None:
        session = self.get_session(conversation_id)
        for queue in list(session.subscribers):
            queue.put_nowait(event)

    async def submit_message(self, conversation_id: str, message: str) -> None:
        session = self.get_session(conversation_id)
        if session.processing:
            raise RuntimeError("conversation_busy")
        session.processing = True
        self.broadcast(conversation_id, _system_event("update", "已接收用户消息，准备开始问诊流程。", {"message": message}))
        loop = asyncio.get_running_loop()
        asyncio.create_task(self._process_turn(loop, session, message))

    async def _process_turn(self, loop: asyncio.AbstractEventLoop, session: ConversationSession, message: str) -> None:
        def callback(event: TraceEvent) -> None:
            loop.call_soon_threadsafe(self.broadcast, session.id, event)

        try:
            result = await asyncio.to_thread(
                run_turn,
                message,
                session.messages,
                session.slots,
                self.settings,
                callback,
            )
            session.messages.extend(
                [
                    {"role": "user", "content": message},
                    {"role": "assistant", "content": result.get("final_answer", "")},
                ]
            )
            session.slots = result.get("slots", session.slots)
            session.last_state = result
            self.broadcast(session.id, _system_event("complete", "本轮问诊已完成。", {"final_answer": result.get("final_answer", "")}))
        except Exception as exc:
            self.broadcast(session.id, _system_event("error", f"问诊流程执行失败：{exc}", {}))
        finally:
            session.processing = False


def _system_event(phase: str, message: str, payload: dict) -> TraceEvent:
    return {
        "agent": "System",
        "phase": phase,
        "message": message,
        "payload": payload,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
