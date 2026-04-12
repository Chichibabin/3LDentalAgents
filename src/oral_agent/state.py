from __future__ import annotations

from typing import Any, Literal, TypedDict


IntentType = Literal["diagnosis", "treatment", "post_op", "unclear"]
DecisionType = Literal["ask_followup", "provide_guidance", "escalate"]
RiskLevel = Literal["low", "medium", "high", "emergency"]
EventPhase = Literal["start", "update", "complete", "error"]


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


class AgentResult(TypedDict, total=False):
    intent: IntentType
    intent_reason: str
    decision: DecisionType
    slots: dict[str, str]
    evidence_checklist: list[EvidenceItem]
    missing_evidence: list[str]
    follow_up_question: str
    clinical_summary: str
    rationale: list[str]
    care_plan: list[str]
    warning_signs: list[str]
    final_answer: str
    risk_level: RiskLevel
    stop_reason: str


class TurnRecord(TypedDict, total=False):
    turn_id: str
    user_message: str
    assistant_message: str
    status: str
    events: list[TraceEvent]


class ConversationState(TypedDict, total=False):
    user_input: str
    conversation_history: list[dict[str, str]]
    intent: IntentType
    intent_reason: str
    slots: dict[str, str]
    evidence_checklist: list[EvidenceItem]
    missing_evidence: list[str]
    follow_up_question: str
    decision: DecisionType
    clinical_summary: str
    rationale: list[str]
    care_plan: list[str]
    warning_signs: list[str]
    final_answer: str
    trace: list[TraceEvent]
    risk_level: RiskLevel
    stop_reason: str
