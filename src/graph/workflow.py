from __future__ import annotations

import sqlite3

from langgraph.graph import END, StateGraph
from langgraph.checkpoint.memory import MemorySaver
from langgraph.checkpoint.sqlite import SqliteSaver

from .state import ContentCreationState
from .nodes import build_nodes, should_continue_to_write, should_revise_or_finish
from .subgraphs import build_planning_subgraph, build_writing_subgraph
from .checkpointer import HybridSaver, AsyncCompatSaver


def create_content_creation_graph(
    llm,
    checkpoint_path: str | None = None,
    checkpoint_mode: str = "memory",
    summary_trigger_count: int = 6,
    summary_keep_last: int = 2,
    dynamic_breakpoint_enabled: bool = False,
    dynamic_breakpoint_request_max_len: int = 120,
    use_subgraph: bool = False,
):
    graph = StateGraph(ContentCreationState)
    nodes = build_nodes(
        llm,
        summary_trigger_count=summary_trigger_count,
        summary_keep_last=summary_keep_last,
        dynamic_breakpoint_enabled=dynamic_breakpoint_enabled,
        dynamic_breakpoint_request_max_len=dynamic_breakpoint_request_max_len,
    )

    if use_subgraph:
        graph.add_node("router", nodes["router"])
        planning = build_planning_subgraph(nodes).compile(
            interrupt_before=["human_feedback"]
        )
        writing = build_writing_subgraph(nodes).compile(
            interrupt_before=["review_feedback"]
        )
        graph.add_node("planning_flow", planning)
        graph.add_node("writing_flow", writing)

        graph.set_entry_point("router")
        graph.add_edge("router", "planning_flow")
        graph.add_edge("planning_flow", "writing_flow")
        graph.add_edge("writing_flow", END)
    else:
        graph.add_node("router", nodes["router"])
        graph.add_node("planner", nodes["planner"])
        graph.add_node("human_feedback", nodes["human_feedback"])
        graph.add_node("writer", nodes["writer"])
        graph.add_node("reviewer", nodes["reviewer"])
        graph.add_node("review_feedback", nodes["review_feedback"])

        graph.set_entry_point("router")
        graph.add_edge("router", "planner")
        graph.add_edge("planner", "human_feedback")

        graph.add_conditional_edges(
            "human_feedback",
            should_continue_to_write,
            {
                "continue": "writer",
                "revise_topic": "planner",
            },
        )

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

    checkpoint_mode = (checkpoint_mode or "memory").lower()
    if checkpoint_mode == "sqlite" and checkpoint_path:
        conn = sqlite3.connect(checkpoint_path, check_same_thread=False)
        saver = SqliteSaver(conn)
    elif checkpoint_mode == "hybrid" and checkpoint_path:
        conn = sqlite3.connect(checkpoint_path, check_same_thread=False)
        saver = HybridSaver(MemorySaver(), SqliteSaver(conn))
    else:
        saver = MemorySaver()

    interrupt_before = [] if use_subgraph else ["human_feedback", "review_feedback"]
    saver = AsyncCompatSaver(saver)

    app = graph.compile(
        interrupt_before=interrupt_before,
        checkpointer=saver,
    )
    # 便于 CLI 结束后释放内存（仅对 Hybrid 有意义）
    app._checkpointer = saver
    return app
