from __future__ import annotations

import re

from oral_agent.state import ConversationState


def conversation_text(state: ConversationState) -> str:
    messages = state.get("conversation_history", [])
    lines = []
    for message in messages:
        role = "用户" if message.get("role") == "user" else "系统"
        lines.append(f"{role}: {message.get('content', '')}")
    lines.append(f"用户: {state.get('user_input', '')}")
    return "\n".join(lines[-12:])


def clean_slots(slots: dict[str, str]) -> dict[str, str]:
    return {key: value for key, value in slots.items() if isinstance(value, str) and value.strip()}


def unique_list(items: list[str]) -> list[str]:
    seen: list[str] = []
    for item in items:
        if item and item not in seen:
            seen.append(item)
    return seen


def pick_first(text: str, options: list[str]) -> str:
    for option in options:
        if option in text:
            return option
    return ""


def pick_duration(text: str) -> str:
    patterns = [r"\d+天", r"\d+周", r"\d+个月", r"昨晚", r"今天", r"几天"]
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return match.group(0)
    return ""
