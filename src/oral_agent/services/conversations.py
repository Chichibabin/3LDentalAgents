from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import uuid4

from oral_agent.config import Settings
from oral_agent.orchestration.runner import run_turn
from oral_agent.state import ConversationState, TraceEvent, TurnRecord


@dataclass
class Turn:
    turn_id: str
    user_message: str
    assistant_message: str = ""
    status: str = "streaming"
    events: list[TraceEvent] = field(default_factory=list)


@dataclass
class ConversationSession:
    id: str
    messages: list[dict[str, str]] = field(default_factory=list)
    slots: dict[str, str] = field(default_factory=dict)
    turns: list[Turn] = field(default_factory=list)
    last_state: ConversationState = field(default_factory=dict)
    processing: bool = False
    subscribers: list[asyncio.Queue] = field(default_factory=list)


class ConversationService:
    """Store in-memory conversation state and fan out SSE events by turn."""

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
        turn_id = event.get("turn_id", "")
        if turn_id:
            turn = next((item for item in session.turns if item.turn_id == turn_id), None)
            if turn is not None:
                turn.events.append(event)
                if event.get("phase") == "error":
                    turn.status = "error"
                elif event.get("agent") == "System" and event.get("phase") == "complete":
                    turn.status = "completed"
        for queue in list(session.subscribers):
            queue.put_nowait(event)

    async def submit_message(self, conversation_id: str, message: str) -> None:
        session = self.get_session(conversation_id)
        if session.processing:
            raise RuntimeError("conversation_busy")
        session.processing = True
        turn = Turn(turn_id=str(uuid4()), user_message=message)
        session.turns.append(turn)
        self.broadcast(
            conversation_id,
            _system_event(turn.turn_id, "update", "已接收你的问题，正在启动多智能体问诊流程。", {}),
        )
        loop = asyncio.get_running_loop()
        asyncio.create_task(self._process_turn(loop, session, turn, message))

    async def _process_turn(
        self,
        loop: asyncio.AbstractEventLoop,
        session: ConversationSession,
        turn: Turn,
        message: str,
    ) -> None:
        # Attach the turn id once here so every downstream agent event can be grouped in the UI.
        def callback(event: TraceEvent) -> None:
            event["turn_id"] = turn.turn_id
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
            assistant_message = result.get("final_answer", "")
            session.messages.extend(
                [
                    {"role": "user", "content": message},
                    {"role": "assistant", "content": assistant_message},
                ]
            )
            session.slots = result.get("slots", session.slots)
            session.last_state = result
            turn.assistant_message = assistant_message
            self.broadcast(
                session.id,
                _system_event(
                    turn.turn_id,
                    "complete",
                    "本轮问诊已完成，正在展示最终回复。",
                    {"final_answer": assistant_message},
                ),
            )
        except Exception as exc:
            self.broadcast(session.id, _system_event(turn.turn_id, "error", f"问诊流程执行失败：{exc}", {}))
        finally:
            session.processing = False

    def serialize_state(self, session: ConversationSession) -> dict:
        return {
            "conversation_id": session.id,
            "messages": session.messages,
            "slots": session.slots,
            "last_state": session.last_state,
            "processing": session.processing,
            "turns": [self._serialize_turn(turn) for turn in session.turns],
        }

    def _serialize_turn(self, turn: Turn) -> TurnRecord:
        return {
            "turn_id": turn.turn_id,
            "user_message": turn.user_message,
            "assistant_message": turn.assistant_message,
            "status": turn.status,
            "events": turn.events,
        }


def _system_event(turn_id: str, phase: str, message: str, payload: dict) -> TraceEvent:
    return {
        "agent": "System",
        "phase": phase,
        "title": "系统状态",
        "message": message,
        "payload": payload,
        "turn_id": turn_id,
        "next_action": "",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
