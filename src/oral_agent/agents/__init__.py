from __future__ import annotations

from oral_agent.agents.clinical_synthesis import ClinicalSynthesisAgent
from oral_agent.agents.evidence_planner import EvidencePlannerAgent
from oral_agent.agents.inquiry import InquiryAgent
from oral_agent.agents.router import RouterAgent
from oral_agent.agents.safety_guard import SafetyGuardAgent
from oral_agent.llm import JSONModelClient


def build_agents(client: JSONModelClient | None = None) -> dict[str, object]:
    return {
        "router": RouterAgent(client),
        "evidence_planner": EvidencePlannerAgent(client),
        "inquiry": InquiryAgent(client),
        "clinical_synthesis": ClinicalSynthesisAgent(client),
        "safety_guard": SafetyGuardAgent(client),
    }
