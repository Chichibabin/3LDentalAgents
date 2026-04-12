from __future__ import annotations

import json
import re
from typing import Protocol

from openai import OpenAI

from .config import Settings


class JSONModelClient(Protocol):
    def complete_json(self, system_prompt: str, user_prompt: str) -> dict:
        ...


class DashScopeClient:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.client = OpenAI(
            api_key=settings.llm.api_key,
            base_url=settings.llm.base_url,
        )

    def complete_json(self, system_prompt: str, user_prompt: str) -> dict:
        response = self.client.chat.completions.create(
            model=self.settings.llm.model,
            temperature=0.2,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            extra_body={"enable_thinking": False},
        )
        content = response.choices[0].message.content or "{}"
        return extract_json_object(content)


def extract_json_object(text: str) -> dict:
    text = _strip_code_fences(text.strip())
    if not text:
        return {}
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    candidate = _extract_balanced_json_candidate(text)
    if not candidate:
        raise ValueError(f"Model did not return JSON: {text}")
    repaired = _repair_json_candidate(candidate)
    try:
        return json.loads(repaired)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Model did not return JSON: {text}") from exc


def _strip_code_fences(text: str) -> str:
    fenced = re.match(r"^```(?:json)?\s*(.*?)\s*```$", text, re.S)
    return fenced.group(1).strip() if fenced else text


def _extract_balanced_json_candidate(text: str) -> str:
    start = text.find("{")
    if start == -1:
        return ""
    depth = 0
    in_string = False
    escaped = False
    for index in range(start, len(text)):
        char = text[index]
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return text[start : index + 1]
    return text[start:]


def _repair_json_candidate(text: str) -> str:
    repaired = text.strip()
    repaired = re.sub(r",(\s*[}\]])", r"\1", repaired)
    open_braces = repaired.count("{")
    close_braces = repaired.count("}")
    open_brackets = repaired.count("[")
    close_brackets = repaired.count("]")
    if close_brackets < open_brackets:
        repaired += "]" * (open_brackets - close_brackets)
    if close_braces < open_braces:
        repaired += "}" * (open_braces - close_braces)
    return repaired
