from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from .state import ContentCreationState
from .nodes import should_continue_to_write, should_revise_or_finish


def build_planning_subgraph(nodes: dict) -> StateGraph:
    graph = StateGraph(ContentCreationState)
    graph.add_node("planner", nodes["planner"])
    graph.add_node("human_feedback", nodes["human_feedback"])

    graph.add_edge(START, "planner")
    graph.add_edge("planner", "human_feedback")
    graph.add_conditional_edges(
        "human_feedback",
        should_continue_to_write,
        {
            "continue": END,
            "revise_topic": "planner",
        },
    )
    return graph


def build_writing_subgraph(nodes: dict) -> StateGraph:
    graph = StateGraph(ContentCreationState)
    graph.add_node("writer", nodes["writer"])
    graph.add_node("reviewer", nodes["reviewer"])
    graph.add_node("review_feedback", nodes["review_feedback"])

    graph.add_edge(START, "writer")
    graph.add_edge("writer", "reviewer")
    graph.add_edge("reviewer", "review_feedback")
    graph.add_conditional_edges(
        "review_feedback",
        should_revise_or_finish,
        {
            "pass": END,
            "revise": "writer",
        },
    )
    return graph
