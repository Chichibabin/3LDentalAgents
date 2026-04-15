from __future__ import annotations

import re
from typing import Any


CONTINUATION_PATTERNS = [r"还是上次", r"还是之前", r"继续问", r"接着上次", r"之前那位", r"那位"]
SWITCH_PATTERNS = [r"另外一个", r"另一个", r"帮别人", r"不是我", r"不是他", r"不是她", r"换个人", r"顺便问"]
CONFIDENCE_ORDER = {"low": 0, "medium": 1, "high": 2}


def _merge_unique(existing: list[str], additions: list[str], *, limit: int = 6) -> list[str]:
    merged: list[str] = []
    for item in [*existing, *additions]:
        item = (item or "").strip()
        if item and item not in merged:
            merged.append(item)
    return merged[:limit]


def normalize_subject_label(label: str) -> str:
    return re.sub(r"\s+", "", (label or "").strip()).lower()


def _max_confidence(left: str, right: str) -> str:
    return left if CONFIDENCE_ORDER.get(left, 0) >= CONFIDENCE_ORDER.get(right, 0) else right


def infer_subject_from_text(user_input: str) -> dict[str, str]:
    text = (user_input or "").strip()
    if not text:
        return {"label": "临时咨询对象", "kind": "temporary", "confidence": "low"}

    exact_patterns = [
        ("父亲", "father", [r"父亲", r"爸爸", r"我爸", r"家父"]),
        ("母亲", "mother", [r"母亲", r"妈妈", r"我妈", r"家母"]),
        ("爷爷", "grandfather", [r"爷爷", r"外公"]),
        ("奶奶", "grandmother", [r"奶奶", r"外婆"]),
        ("孩子", "child", [r"孩子", r"小孩", r"儿童", r"儿子", r"女儿", r"宝宝"]),
        ("朋友", "friend", [r"朋友", r"同事", r"同学"]),
        ("本人", "self", [r"我自己", r"本人", r"我这", r"我最近", r"我牙", r"我口腔", r"我嘴里"]),
    ]
    for label, kind, patterns in exact_patterns:
        if any(re.search(pattern, text) for pattern in patterns):
            return {"label": label, "kind": kind, "confidence": "high"}

    if re.search(r"\b我\b", text) or text.startswith("我"):
        return {"label": "本人", "kind": "self", "confidence": "medium"}
    if any(re.search(pattern, text) for pattern in [r"\d{2,3}\s*周?岁", r"高龄", r"老人", r"老年人"]):
        return {"label": "老人", "kind": "elder", "confidence": "medium"}
    if any(re.search(pattern, text) for pattern in [r"别人", r"他", r"她"]):
        return {"label": "其他人", "kind": "other", "confidence": "low"}
    return {"label": "临时咨询对象", "kind": "temporary", "confidence": "low"}


def build_subject_followup_prompt(
    user_input: str,
    current_subject: dict[str, Any] | None,
    candidate_subjects: list[dict[str, Any]],
) -> str:
    current_subject = current_subject or {}
    if not candidate_subjects:
        return ""
    if current_subject.get("confidence") == "high":
        return ""
    if any(re.search(pattern, user_input) for pattern in CONTINUATION_PATTERNS):
        labels = "、".join(subject.get("label", "既往对象") for subject in candidate_subjects[:2])
        return f"如果这是在继续之前的情况，也可以补充说明当前咨询对象是{labels}中的哪一位。"
    if any(re.search(pattern, user_input) for pattern in SWITCH_PATTERNS):
        return "如果这次是在咨询另一位患者，也可以顺便说明是您本人、孩子、老人，还是其他人。"
    return ""


def resolve_subject_binding(
    user_input: str,
    current_subject: dict[str, Any] | None,
    subjects: list[dict[str, Any]] | None,
) -> dict[str, Any]:
    current_subject = current_subject or {}
    subjects = subjects or []
    inferred = infer_subject_from_text(user_input)
    inferred_key = normalize_subject_label(inferred["label"])

    current_key = normalize_subject_label(current_subject.get("label", ""))
    if current_key and current_subject.get("confidence") == "high" and inferred_key and inferred_key != current_key:
        return {
            "action": "keep_current",
            "label": current_subject.get("label", "临时咨询对象"),
            "kind": current_subject.get("kind", "temporary"),
            "confidence": current_subject.get("confidence", "high"),
            "subject_followup_prompt": build_subject_followup_prompt(user_input, current_subject, subjects),
        }
    if current_key and inferred_key == current_key and inferred["label"] != "临时咨询对象":
        return {
            "action": "update_current",
            "label": current_subject.get("label", inferred["label"]),
            "kind": inferred["kind"],
            "confidence": _max_confidence(current_subject.get("confidence", "low"), inferred["confidence"]),
            "subject_followup_prompt": "",
        }

    existing_matches = [
        subject
        for subject in subjects
        if subject.get("subject_id") != current_subject.get("subject_id")
        and normalize_subject_label(subject.get("label", "")) == inferred_key
        and inferred["label"] not in {"临时咨询对象", "其他人"}
    ]

    if inferred["confidence"] == "high" and len(existing_matches) == 1 and any(
        re.search(pattern, user_input) for pattern in CONTINUATION_PATTERNS
    ):
        match = existing_matches[0]
        return {
            "action": "bind_existing",
            "subject_id": match["subject_id"],
            "label": match["label"],
            "kind": match.get("kind", inferred["kind"]),
            "confidence": "high",
            "subject_followup_prompt": "",
        }

    if inferred["label"] != "临时咨询对象":
        return {
            "action": "update_current",
            "label": inferred["label"],
            "kind": inferred["kind"],
            "confidence": inferred["confidence"],
            "subject_followup_prompt": build_subject_followup_prompt(user_input, current_subject, existing_matches),
        }

    return {
        "action": "keep_current",
        "label": current_subject.get("label", "临时咨询对象"),
        "kind": current_subject.get("kind", "temporary"),
        "confidence": current_subject.get("confidence", "low"),
        "subject_followup_prompt": "",
    }


def update_long_term_memory(
    existing: dict[str, Any] | None,
    last_state: dict[str, Any] | None,
    *,
    subject_label: str = "",
) -> dict[str, Any]:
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
        "subject_label": subject_label or existing.get("subject_label", ""),
    }
    memory["summary"] = summarize_long_term_memory(memory)
    return memory


def summarize_long_term_memory(memory: dict[str, Any] | None) -> str:
    memory = memory or {}
    parts: list[str] = []
    if memory.get("subject_label") and memory.get("subject_label") not in {"临时咨询对象", "其他人"}:
        parts.append(f"咨询对象：{memory['subject_label']}")
    if memory.get("patient_profile"):
        parts.append(f"患者背景：{memory['patient_profile']}")
    if memory.get("oral_devices"):
        parts.append(f"口内装置/修复背景：{'；'.join(memory['oral_devices'][:2])}")
    if memory.get("treatment_backgrounds"):
        parts.append(f"既往治疗背景：{'；'.join(memory['treatment_backgrounds'][:2])}")
    if memory.get("recurring_concerns"):
        parts.append(f"反复出现的问题：{'；'.join(memory['recurring_concerns'][:2])}")
    return "；".join(parts[:4])
