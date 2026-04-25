from __future__ import annotations

import logging

from oral_agent.agents import build_agents
from oral_agent.agents.base import EventCallback
from oral_agent.config import Settings
from oral_agent.llm import DashScopeClient
from oral_agent.orchestration.graph import build_graph
from oral_agent.state import ConversationState, ImageResource


logger = logging.getLogger(__name__)


def run_turn(
    user_input: str,
    conversation_history: list[dict[str, str]] | None = None,
    slots: dict[str, str] | None = None,
    current_images: list[ImageResource] | None = None,
    prior_visual_observations: list[dict] | None = None,
    prior_knowledge_observations: list[dict] | None = None,
    prior_followup_history: list[str] | None = None,
    prior_long_term_memory: dict | None = None,
    subject_context: dict | None = None,
    settings: Settings | None = None,
    event_callback: EventCallback | None = None,
) -> ConversationState:
    """Run one turn of the multi-agent workflow with an optional streaming event callback."""
    client = DashScopeClient(settings) if settings is not None else None
    visual_tool = None
    if settings is not None and settings.visual_tool.enabled:
        from oral_agent.tools.vision import DentalImageTool

        visual_tool = DentalImageTool(settings)
    knowledge_tool = None
    if settings is not None and settings.knowledge_tool.enabled:
        try:
            from oral_agent.tools.knowledge import OralKnowledgeTool

            knowledge_tool = OralKnowledgeTool(settings)
        except Exception:
            logger.exception("Failed to initialize Graph-RAG knowledge tool")
            knowledge_tool = None
    agents = build_agents(client, visual_tool, knowledge_tool)
    graph = build_graph(agents, event_callback)
    graph_input: ConversationState = {
        "user_input": user_input,
        "conversation_history": conversation_history or [],
        "slots": slots or {},
        "current_images": current_images or [],
        "visual_observations": prior_visual_observations or [],
        "knowledge_observations": prior_knowledge_observations or [],
        "followup_history": prior_followup_history or [],
        "long_term_memory": prior_long_term_memory or {},
        "subject_id": (subject_context or {}).get("subject_id", ""),
        "subject_label": (subject_context or {}).get("subject_label", ""),
        "subject_confidence": (subject_context or {}).get("subject_confidence", "low"),
        "subject_followup_prompt": (subject_context or {}).get("subject_followup_prompt", ""),
        "tool_results": [],
        "trace": [],
    }
    return graph.invoke(graph_input)
