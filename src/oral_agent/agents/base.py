from __future__ import annotations

from datetime import datetime, timezone
from typing import Callable

from oral_agent.state import ConversationState, TraceEvent

EventCallback = Callable[[TraceEvent], None]


class BaseAgent:
    name = "Base Agent"

    def emit(
        self,
        phase: str,
        message: str,
        payload: dict | None = None,
        callback: EventCallback | None = None,
    ) -> TraceEvent:
        event: TraceEvent = {
            "agent": self.name,
            "phase": phase,
            "message": message,
            "payload": payload or {},
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        if callback is not None:
            callback(event)
        return event

    def append_event(
        self,
        state: ConversationState,
        phase: str,
        message: str,
        payload: dict | None,
        callback: EventCallback | None,
    ) -> list[TraceEvent]:
        return state.get("trace", []) + [self.emit(phase, message, payload, callback)]
