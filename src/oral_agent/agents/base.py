from __future__ import annotations

from datetime import datetime, timezone
from typing import Callable

from oral_agent.state import TraceEvent

EventCallback = Callable[[TraceEvent], None]


class BaseAgent:
    name = "Base Agent"

    def emit(
        self,
        phase: str,
        message: str,
        payload: dict | None = None,
        callback: EventCallback | None = None,
        *,
        title: str | None = None,
        next_action: str | None = None,
    ) -> TraceEvent:
        event: TraceEvent = {
            "agent": self.name,
            "phase": phase,
            "title": title or self.name,
            "message": message,
            "payload": payload or {},
            "next_action": next_action or "",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        if callback is not None:
            callback(event)
        return event

    def append_event(self, state, phase, message, payload, callback, *, title=None, next_action=None):
        return state.get("trace", []) + [
            self.emit(phase, message, payload, callback, title=title, next_action=next_action)
        ]

    def use_fallback_on_error(self, callback: EventCallback | None, llm_call, heuristic_call):
        try:
            return llm_call()
        except Exception as exc:
            self.emit(
                "update",
                "模型结构化输出异常，已切换为规则兜底继续本轮问诊。",
                {"error": str(exc)},
                callback,
                title="兜底已启用",
                next_action="继续生成当前节点结果",
            )
            return heuristic_call()
