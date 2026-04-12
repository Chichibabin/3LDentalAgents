from __future__ import annotations

from oral_agent.agents import build_agents
from oral_agent.llm import JSONModelClient
from oral_agent.orchestration.graph import build_graph as build_orchestration_graph


def build_graph(client: JSONModelClient | None = None, event_callback=None):
    agents = build_agents(client)
    return build_orchestration_graph(agents, event_callback)
