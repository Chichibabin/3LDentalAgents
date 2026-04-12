from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import uuid4

from oral_agent.config import Settings
from oral_agent.orchestration.runner import run_turn
from oral_agent.state import TraceEvent
from oral_agent.storage import Storage


@dataclass
class RuntimeConversation:
    processing: bool = False
    subscribers: list[asyncio.Queue] = field(default_factory=list)


class ConversationService:
    """Persist conversations in SQLite while keeping live SSE subscribers in memory."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.storage = Storage(settings.app.db_path)
        self.runtime: dict[str, RuntimeConversation] = {}

    def _runtime(self, conversation_id: str) -> RuntimeConversation:
        return self.runtime.setdefault(conversation_id, RuntimeConversation())

    def create_conversation(self, user_id: int) -> dict[str, str]:
        conversation_id = str(uuid4())
        now = _now()
        self.storage.create_conversation(conversation_id, user_id, "新对话", now)
        return {"conversation_id": conversation_id}

    def delete_conversation(self, user_id: int, conversation_id: str) -> bool:
        deleted = self.storage.delete_conversation(user_id, conversation_id)
        if deleted and conversation_id in self.runtime:
            self.runtime.pop(conversation_id, None)
        return deleted

    def list_conversations(self, user_id: int) -> list[dict]:
        items = self.storage.list_conversations(user_id)
        for item in items:
            item["processing"] = self._runtime(item["id"]).processing if item["id"] in self.runtime else False
        return items

    def get_state(self, user_id: int, conversation_id: str) -> dict:
        state = self.storage.get_conversation_state(user_id, conversation_id)
        state["processing"] = self._runtime(conversation_id).processing if conversation_id in self.runtime else False
        return state

    async def add_subscriber(self, user_id: int, conversation_id: str) -> asyncio.Queue:
        if not self.storage.user_owns_conversation(user_id, conversation_id):
            raise KeyError(conversation_id)
        queue: asyncio.Queue = asyncio.Queue()
        self._runtime(conversation_id).subscribers.append(queue)
        return queue

    def remove_subscriber(self, conversation_id: str, queue: asyncio.Queue) -> None:
        runtime = self._runtime(conversation_id)
        if queue in runtime.subscribers:
            runtime.subscribers.remove(queue)

    def broadcast(self, conversation_id: str, event: TraceEvent) -> None:
        self.storage.append_event(conversation_id, event)
        runtime = self._runtime(conversation_id)
        for queue in list(runtime.subscribers):
            queue.put_nowait(event)

    async def submit_message(self, user_id: int, conversation_id: str, message: str) -> None:
        if not self.storage.user_owns_conversation(user_id, conversation_id):
            raise KeyError(conversation_id)
        runtime = self._runtime(conversation_id)
        if runtime.processing:
            raise RuntimeError("conversation_busy")
        runtime.processing = True
        turn_id = str(uuid4())
        now = _now()
        self.storage.create_turn(conversation_id, turn_id, message, now)
        self.broadcast(conversation_id, _system_event(turn_id, "update", "已接收你的问题，正在启动多智能体问诊流程。", {}))
        loop = asyncio.get_running_loop()
        asyncio.create_task(self._process_turn(loop, user_id, conversation_id, turn_id, message))

    async def _process_turn(self, loop: asyncio.AbstractEventLoop, user_id: int, conversation_id: str, turn_id: str, message: str) -> None:
        def callback(event: TraceEvent) -> None:
            event["turn_id"] = turn_id
            loop.call_soon_threadsafe(self.broadcast, conversation_id, event)

        try:
            state = self.storage.get_conversation_state(user_id, conversation_id)
            history = state.get("messages", [])
            if history and history[-1].get("role") == "user" and history[-1].get("content") == message:
                history = history[:-1]
            result = await asyncio.to_thread(
                run_turn,
                message,
                history,
                state.get("slots", {}),
                self.settings,
                callback,
            )
            assistant_message = result.get("final_answer", "")
            self.storage.complete_turn(conversation_id, turn_id, assistant_message, result, _now())
            branch_taken = "inquiry" if result.get("stop_reason") == "awaiting_more_information" else "synthesis"
            outcome = "followup" if branch_taken == "inquiry" else "final_guidance"
            self.broadcast(
                conversation_id,
                _system_event(
                    turn_id,
                    "complete",
                    "本轮问诊已完成，正在展示最终回复。",
                    {"final_answer": assistant_message, "turn_outcome": outcome, "branch_taken": branch_taken},
                ),
            )
        except Exception as exc:
            now = _now()
            self.storage.mark_turn_error(conversation_id, turn_id, now)
            self.broadcast(conversation_id, _system_event(turn_id, "error", f"问诊流程执行失败：{exc}", {}))
        finally:
            self._runtime(conversation_id).processing = False


def _system_event(turn_id: str, phase: str, message: str, payload: dict) -> TraceEvent:
    return {
        "agent": "System",
        "phase": phase,
        "title": "系统状态",
        "message": message,
        "payload": payload,
        "turn_id": turn_id,
        "next_action": "",
        "timestamp": _now(),
    }


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()
