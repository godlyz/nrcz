import pytest

import src.graph.nodes as nodes_module
from src.graph.nodes import should_continue_to_write, should_revise_or_finish


def test_should_continue_to_write():
    assert should_continue_to_write({"selected_topic": {"title": "t"}}) == "continue"
    assert should_continue_to_write({"selected_topic": None, "human_feedback": "更短"}) == "revise_topic"
    assert should_continue_to_write({"selected_topic": None, "human_feedback": ""}) == "revise_topic"


def test_should_revise_or_finish():
    assert (
        should_revise_or_finish({"review_result": {"passed": True}, "revision_count": 1})
        == "pass"
    )
    assert (
        should_revise_or_finish(
            {"review_result": {"passed": True}, "revision_count": 1, "review_feedback": "更短"}
        )
        == "revise"
    )
    assert (
        should_revise_or_finish({"review_result": {"passed": False}, "revision_count": 3})
        == "pass"
    )
    assert (
        should_revise_or_finish({"review_result": {"passed": False}, "revision_count": 1})
        == "revise"
    )


@pytest.mark.asyncio
async def test_reviewer_node_fallback(monkeypatch):
    async def _fake_run_reviewer(_llm, _wechat, _xhs, summary=""):
        return None

    monkeypatch.setattr(nodes_module, "run_reviewer", _fake_run_reviewer)
    nodes = nodes_module.build_nodes(
        llm=None,
        summary_trigger_count=6,
        summary_keep_last=2,
    )
    reviewer = nodes["reviewer"]
    result = await reviewer(
        {
            "draft_content_wechat": {"title": "t"},
            "draft_content_xhs": {"cover_title": "c"},
            "summary": "",
            "revision_count": 0,
            "messages": [],
        }
    )
    assert result["review_result"]["passed"] is True
