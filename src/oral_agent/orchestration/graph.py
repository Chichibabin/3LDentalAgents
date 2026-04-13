from __future__ import annotations

from typing import Callable

from langgraph.graph import END, START, StateGraph

from oral_agent.agents.base import EventCallback
from oral_agent.state import ConversationState


def build_graph(agents: dict[str, object], event_callback: EventCallback | None = None):
    graph = StateGraph(ConversationState)

    graph.add_node("visual_tool", _agent_node(agents["visual_tool"], event_callback))
    graph.add_node("router", _agent_node(agents["router"], event_callback))
    graph.add_node("knowledge_tool", _agent_node(agents["knowledge_tool"], event_callback))
    graph.add_node("evidence_planner", _agent_node(agents["evidence_planner"], event_callback))
    graph.add_node("inquiry", _agent_node(agents["inquiry"], event_callback))
    graph.add_node("clinical_synthesis", _agent_node(agents["clinical_synthesis"], event_callback))
    graph.add_node("safety_guard", _agent_node(agents["safety_guard"], event_callback))

    graph.add_edge(START, "visual_tool")
    graph.add_edge("visual_tool", "router")
    graph.add_edge("router", "knowledge_tool")
    graph.add_edge("knowledge_tool", "evidence_planner")
    graph.add_conditional_edges(
        "evidence_planner",
        _choose_after_evidence,
        {
            "inquiry": "inquiry",
            "clinical_synthesis": "clinical_synthesis",
        },
    )
    graph.add_edge("inquiry", "safety_guard")
    graph.add_edge("clinical_synthesis", "safety_guard")
    graph.add_edge("safety_guard", END)

    return graph.compile()


def _agent_node(agent: object, event_callback: EventCallback | None) -> Callable[[ConversationState], ConversationState]:
    def node(state: ConversationState) -> ConversationState:
        return agent.run(state, event_callback)

    return node


def _choose_after_evidence(state: ConversationState) -> str:
    if state.get("decision") == "ask_followup":
        return "inquiry"
    return "clinical_synthesis"
