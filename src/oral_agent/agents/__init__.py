from __future__ import annotations

from oral_agent.llm import JSONModelClient


def build_agents(
    client: JSONModelClient | None = None,
    visual_tool: object | None = None,
    knowledge_tool: object | None = None,
) -> dict[str, object]:
    from oral_agent.agents.clinical_synthesis import ClinicalSynthesisAgent
    from oral_agent.agents.evidence_planner import EvidencePlannerAgent
    from oral_agent.agents.inquiry import InquiryAgent
    from oral_agent.agents.knowledge_tool import KnowledgeToolAgent
    from oral_agent.agents.router import RouterAgent
    from oral_agent.agents.safety_guard import SafetyGuardAgent
    from oral_agent.agents.visual_tool import VisualToolAgent

    return {
        "visual_tool": VisualToolAgent(visual_tool),
        "router": RouterAgent(client),
        "knowledge_tool": KnowledgeToolAgent(knowledge_tool),
        "evidence_planner": EvidencePlannerAgent(client),
        "inquiry": InquiryAgent(client),
        "clinical_synthesis": ClinicalSynthesisAgent(client),
        "safety_guard": SafetyGuardAgent(client),
    }


__all__ = ["build_agents"]
