from __future__ import annotations

from typing import Any


def _merge_unique(existing: list[str], additions: list[str], *, limit: int = 6) -> list[str]:
    merged: list[str] = []
    for item in [*existing, *additions]:
        item = (item or "").strip()
        if item and item not in merged:
            merged.append(item)
    return merged[:limit]


def update_long_term_memory(existing: dict[str, Any] | None, last_state: dict[str, Any] | None) -> dict[str, Any]:
    existing = existing or {}
    last_state = last_state or {}
    slots = last_state.get("slots", {}) or {}

    profile = existing.get("patient_profile", "")
    if slots.get("patient_profile"):
        profile = slots["patient_profile"]

    oral_devices = _merge_unique(existing.get("oral_devices", []), [slots.get("oral_device", "")], limit=4)
    treatment_backgrounds = _merge_unique(existing.get("treatment_backgrounds", []), [slots.get("treatment_history", "")], limit=5)

    recurring_concerns_seed: list[str] = []
    if slots.get("symptom"):
        concern = slots["symptom"]
        if slots.get("tooth_position"):
            concern = f"{slots['tooth_position']}：{concern}"
        recurring_concerns_seed.append(concern)
    if last_state.get("clinical_summary"):
        recurring_concerns_seed.append(last_state["clinical_summary"])
    recurring_concerns = _merge_unique(existing.get("recurring_concerns", []), recurring_concerns_seed, limit=6)

    risk_notes = _merge_unique(existing.get("risk_notes", []), (last_state.get("warning_signs") or [])[:3], limit=6)

    memory = {
        "patient_profile": profile,
        "oral_devices": oral_devices,
        "treatment_backgrounds": treatment_backgrounds,
        "recurring_concerns": recurring_concerns,
        "risk_notes": risk_notes,
    }
    memory["summary"] = summarize_long_term_memory(memory)
    return memory


def summarize_long_term_memory(memory: dict[str, Any] | None) -> str:
    memory = memory or {}
    parts: list[str] = []
    if memory.get("patient_profile"):
        parts.append(f"患者背景：{memory['patient_profile']}")
    if memory.get("oral_devices"):
        parts.append(f"口内装置/修复背景：{'；'.join(memory['oral_devices'][:2])}")
    if memory.get("treatment_backgrounds"):
        parts.append(f"既往治疗背景：{'；'.join(memory['treatment_backgrounds'][:2])}")
    if memory.get("recurring_concerns"):
        parts.append(f"反复出现的问题：{'；'.join(memory['recurring_concerns'][:2])}")
    return "；".join(parts[:4])
