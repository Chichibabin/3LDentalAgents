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
    error_message: str
    latency_ms: int


class ToolExecutionResult(TypedDict, total=False):
    tool_name: str
    tool_version: str
    status: str
    result: dict[str, Any]
    raw_response: str
    error_code: str
    error_message: str
    latency_ms: int


class KnowledgeEntity(TypedDict, total=False):
    name: str
    label: str
    score: float
    match_type: str


class KnowledgeRelation(TypedDict, total=False):
    head: str
    relation: str
    tail: str


class KnowledgeToolResult(TypedDict, total=False):
    tool_name: str
    tool_version: str
    status: str
    knowledge_summary: str
    resolved_entities: list[KnowledgeEntity]
    resolved_relations: list[KnowledgeRelation]
    evidence_nodes: list[dict[str, Any]]
    evidence_paths: list[dict[str, Any]]
    limitations: list[str]
    confidence: str
    raw_response: str
    error_code: str
    error_message: str
    latency_ms: int


class TurnRecord(TypedDict, total=False):
    turn_id: str
    user_message: str
    assistant_message: str
    status: str
    events: list[TraceEvent]
    images: list[ImageResource]


class LongTermMemory(TypedDict, total=False):
    subject_label: str
    patient_profile: str
    oral_devices: list[str]
    treatment_backgrounds: list[str]
    recurring_concerns: list[str]
    risk_notes: list[str]
    summary: str


class SubjectRecord(TypedDict, total=False):
    subject_id: str
    label: str
    kind: str
    confidence: str
    is_temporary: bool
    summary: str


class ConversationState(TypedDict, total=False):
    user_input: str
    conversation_history: list[dict[str, str]]
    intent: IntentType
    intent_reason: str
    knowledge_requested: bool
    knowledge_reason: str
    decision: DecisionType
    slots: dict[str, str]
    current_images: list[ImageResource]
    image_references: list[ImageResource]
    visual_observations: list[VisualToolResult]
    knowledge_observations: list[KnowledgeToolResult]
    knowledge_summary: str
    knowledge_evidence: dict[str, Any]
    long_term_memory: LongTermMemory
    subject_id: str
    subject_label: str
    subject_confidence: str
    subject_followup_prompt: str
    subjects: list[SubjectRecord]
    tool_results: list[ToolExecutionResult]
    evidence_checklist: list[EvidenceItem]
    missing_evidence: list[str]
    high_impact_followup: list[str]
    selected_followup_dimensions: list[str]
    followup_history: list[str]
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
