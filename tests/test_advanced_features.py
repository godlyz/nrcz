import pytest

from src.graph.workflow import create_content_creation_graph
import src.graph.nodes as nodes_module


class DummyLLM:
    async def ainvoke(self, messages):
        class Resp:
            content = "ok"

        return Resp()


def _initial_state(user_request: str):
    return {
        "user_request": user_request,
        "messages": [],
        "summary": "",
        "long_request_approved": False,
        "topic_candidates": [],
        "selected_topic": None,
        "human_feedback": "",
        "outline": [],
        "draft_content_wechat": "",
        "draft_content_xhs": "",
        "reference_sources": [],
        "review_result": None,
        "revision_count": 0,
        "review_feedback": "",
        "final_article_wechat": None,
        "final_article_xhs": None,
        "current_agent": "router",
        "should_continue": True,
    }


@pytest.mark.asyncio
async def test_dynamic_breakpoint_triggers():
    dummy_llm = DummyLLM()
    app = create_content_creation_graph(
        dummy_llm,
        checkpoint_mode="memory",
        summary_trigger_count=999,
        summary_keep_last=2,
        dynamic_breakpoint_enabled=True,
        dynamic_breakpoint_request_max_len=5,
    )
    config = {"configurable": {"thread_id": "bp-thread"}}
    result = await app.ainvoke(_initial_state("123456"), config)
    interrupts = result.get("__interrupt__")
    assert interrupts
    value = interrupts[0].value
    assert value["type"] == "long_request"
    assert value["actual_len"] == 6
    assert value["max_len"] == 5


@pytest.mark.asyncio
async def test_dynamic_breakpoint_skipped_when_approved(monkeypatch):
    async def fake_run_planner(llm, user_request, human_feedback, summary=""):
        return [
            {
                "title": "t1",
                "description": "",
                "trend_score": 1,
                "outline": [],
            }
        ]

    monkeypatch.setattr(nodes_module, "run_planner", fake_run_planner)

    dummy_llm = DummyLLM()
    app = create_content_creation_graph(
        dummy_llm,
        checkpoint_mode="memory",
        summary_trigger_count=999,
        summary_keep_last=2,
        dynamic_breakpoint_enabled=True,
        dynamic_breakpoint_request_max_len=5,
    )
    state = _initial_state("123456")
    state["long_request_approved"] = True
    result = await app.ainvoke(state, {"configurable": {"thread_id": "bp-thread-2"}})
    assert result["topic_candidates"][0]["title"] == "t1"


def test_subgraph_nodes_present_when_enabled():
    app = create_content_creation_graph(
        None,
        checkpoint_mode="memory",
        use_subgraph=True,
    )
    node_names = set(app.get_graph().nodes.keys())
    assert "planning_flow" in node_names
    assert "writing_flow" in node_names


@pytest.mark.asyncio
async def test_time_travel_history_available(monkeypatch):
    async def fake_run_planner(llm, user_request, human_feedback, summary=""):
        return []

    monkeypatch.setattr(nodes_module, "run_planner", fake_run_planner)

    dummy_llm = DummyLLM()
    app = create_content_creation_graph(
        dummy_llm,
        checkpoint_mode="memory",
        summary_trigger_count=999,
        summary_keep_last=2,
    )
    config = {"configurable": {"thread_id": "test-thread"}}
    await app.ainvoke(_initial_state("test request"), config)

    history = [state for state in app.get_state_history(config)]
    assert history

    fork_config = {"configurable": {"thread_id": "test-thread-fork"}}
    app.update_state(fork_config, history[0].values)
    fork_state = app.get_state(fork_config)
    assert fork_state.values.get("user_request") == "test request"
