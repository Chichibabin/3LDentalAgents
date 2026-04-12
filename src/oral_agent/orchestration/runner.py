from __future__ import annotations

from oral_agent.agents import build_agents
from oral_agent.agents.base import EventCallback
from oral_agent.config import Settings
from oral_agent.llm import DashScopeClient
from oral_agent.orchestration.graph import build_graph
from oral_agent.state import ConversationState, ImageResource
from oral_agent.tools import DentalImageTool


def run_turn(
    user_input: str,
    conversation_history: list[dict[str, str]] | None = None,
    slots: dict[str, str] | None = None,
    current_images: list[ImageResource] | None = None,
    prior_visual_observations: list[dict] | None = None,
    settings: Settings | None = None,
    event_callback: EventCallback | None = None,
) -> ConversationState:
    """Run one turn of the multi-agent workflow with an optional streaming event callback."""
    client = DashScopeClient(settings) if settings is not None else None
    visual_tool = DentalImageTool(settings) if settings is not None and settings.visual_tool.enabled else None
    agents = build_agents(client, visual_tool)
    graph = build_graph(agents, event_callback)
    graph_input: ConversationState = {
        "user_input": user_input,
        "conversation_history": conversation_history or [],
        "slots": slots or {},
        "current_images": current_images or [],
        "visual_observations": prior_visual_observations or [],
        "trace": [],
    }
    return graph.invoke(graph_input)
