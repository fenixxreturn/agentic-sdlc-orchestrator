"""LangGraph StateGraph wiring: plan -> patch -> review -> (patch | END)."""

from __future__ import annotations

from langgraph.graph import END, StateGraph

from .llm import LLMClient
from .nodes import SDLCState, after_review, make_nodes


def build_graph(client: LLMClient):
    plan, patch, review = make_nodes(client)

    g = StateGraph(SDLCState)
    g.add_node("plan", plan)
    g.add_node("patch", patch)
    g.add_node("review", review)

    g.set_entry_point("plan")
    g.add_edge("plan", "patch")
    g.add_edge("patch", "review")
    g.add_conditional_edges("review", after_review, {"patch": "patch", "end": END})

    return g.compile()
