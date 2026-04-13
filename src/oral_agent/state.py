from __future__ import annotations

from typing import Any, Literal, TypedDict


IntentType = Literal[
    "symptom_assessment",
    "treatment_decision",
    "post_op_guidance",
    "prevention_or_sensitivity",
    "unclear_or_non_oral",
]
DecisionType = Literal["ask_followup", "provide_guidance", "escalate"]
RiskLevel = Literal["low", "medium", "high", "emergency"]
EventPhase = Literal["start", "update", "complete", "error"]
SufficiencyStatus = Literal["sufficient", "insufficient"]


class EvidenceItem(TypedDict):
    dimension: str
    importance: str
    data_type: str


class TraceEvent(TypedDict, total=False):
    agent: str
    phase: EventPhase
    title: str
    message: str
    payload: dict[str, Any]
    turn_id: str
    next_action: str
    timestamp: str


class ImageResource(TypedDict, total=False):
    image_id: str
    file_name: str
    mime_type: str
    file_path: str
    url: str
    uploaded_at: str


class VisualToolResult(TypedDict, total=False):
    tool_name: str
    tool_version: str
    status: str
    image_id: str
    image_url: str
    image_conclusion: str
    visible_signs: list[str]
    limitations: list[str]
    visual_summary: str
    findings: list[str]
    likely_conditions: list[str]
    recommended_followup: list[str]
    confidence: str
    raw_response: str
    error_code: str


class TurnRecord(TypedDict, total=False):
    turn_id: str
    user_message: str
    assistant_message: str
    status: str
    events: list[TraceEvent]
    images: list[ImageResource]


class ConversationState(TypedDict, total=False):
    user_input: str
    conversation_history: list[dict[str, str]]
    intent: IntentType
    intent_reason: str
    decision: DecisionType
    slots: dict[str, str]
    current_images: list[ImageResource]
    image_references: list[ImageResource]
    visual_observations: list[VisualToolResult]
    evidence_checklist: list[EvidenceItem]
    missing_evidence: list[str]
    optional_gaps: list[str]
    sufficiency_status: SufficiencyStatus
    follow_up_question: str
    clinical_summary: str
    rationale: list[str]
    care_plan: list[str]
    warning_signs: list[str]
    final_answer: str
    trace: list[TraceEvent]
    risk_level: RiskLevel
    stop_reason: str
