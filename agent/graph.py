from __future__ import annotations

from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver

from agent.state import AgentState
from agent.nodes import search_filter, message_drafter, human_approval


def _has_candidates(state: AgentState) -> str:
    """Route after human_approval: keep going if more candidates remain."""
    if state.get("current_candidate"):
        return "message_drafter"
    return END


def build_graph():
    graph = StateGraph(AgentState)

    graph.add_node("search_filter", search_filter)
    graph.add_node("message_drafter", message_drafter)
    graph.add_node("human_approval", human_approval)

    graph.set_entry_point("search_filter")
    graph.add_edge("search_filter", "message_drafter")
    graph.add_edge("message_drafter", "human_approval")
    graph.add_conditional_edges("human_approval", _has_candidates)

    checkpointer = MemorySaver()
    return graph.compile(checkpointer=checkpointer)


# Module-level graph instance
graph = build_graph()
