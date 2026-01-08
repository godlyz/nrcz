import pytest

import src.graph.nodes as nodes_module
import src.main as main_module
from src.config import Settings


class DummyLLM:
    async def ainvoke(self, _messages):
        class Resp:
            content = "summary"

        return Resp()


def _install_fake_agents(monkeypatch, calls):
    async def fake_run_planner(llm, user_request, human_feedback, summary=""):
        calls["planner"].append(user_request)
        return [
            {
                "title": "选题1",
                "description": "desc",
                "trend_score": 80,
                "outline": ["要点1", "要点2"],
            }
        ]

    async def fake_run_writer(llm, topic, outline, review_feedback, summary=""):
        calls["writer"] += 1
        return (
            {"title": f"公众号-{topic['title']}", "summary": "s", "sections": [], "references": []},
            {
                "cover_title": f"小红书-{topic['title']}",
                "body": [],
                "tags": [],
                "cta": "x",
                "image_prompt": "p",
                "references": [],
            },
            ["u1"],
        )

    async def fake_run_reviewer(llm, wechat, xiaohongshu, summary=""):
        calls["reviewer"] += 1
        return {
            "passed": True,
            "structure_score": 9,
            "content_score": 8,
            "originality_score": 8,
            "suggestions": [],
        }

    monkeypatch.setattr(nodes_module, "run_planner", fake_run_planner)
    monkeypatch.setattr(nodes_module, "run_writer", fake_run_writer)
    monkeypatch.setattr(nodes_module, "run_reviewer", fake_run_reviewer)


def test_cli_demo_flow_with_breakpoints(monkeypatch, capsys):
    calls = {"planner": [], "writer": 0, "reviewer": 0}
    _install_fake_agents(monkeypatch, calls)

    settings = Settings(
        deepseek_api_key="dummy",
        checkpoint_mode="memory",
        summary_trigger_count=2,
        summary_keep_last=1,
        use_subgraph=False,
        dynamic_breakpoint_enabled=True,
        dynamic_breakpoint_request_max_len=5,
    )

    monkeypatch.setattr(main_module, "load_settings", lambda: settings)
    monkeypatch.setattr(main_module, "create_llm", lambda _settings: DummyLLM())
    monkeypatch.setattr(main_module, "append_review_feedback_log", lambda *_args, **_kwargs: None)

    inputs = iter(["短需求", "1", "更口语", ""])
    monkeypatch.setattr("builtins.input", lambda _=None: next(inputs))

    main_module.run_cli("1234567", thread_id="cli-demo", memory_mode="memory")

    output = capsys.readouterr().out
    assert "触发动态断点" in output
    assert calls["planner"][0] == "短需求"
    assert calls["writer"] >= 2
    assert calls["reviewer"] >= 2


def test_cli_time_travel_and_persistence(monkeypatch, tmp_path, capsys):
    calls = {"planner": [], "writer": 0, "reviewer": 0}
    _install_fake_agents(monkeypatch, calls)

    sqlite_path = tmp_path / "checkpoints.db"
    settings = Settings(
        deepseek_api_key="dummy",
        checkpoint_mode="memory",
        checkpoint_sqlite_path=str(sqlite_path),
        summary_trigger_count=2,
        summary_keep_last=1,
        use_subgraph=False,
        dynamic_breakpoint_enabled=False,
    )

    monkeypatch.setattr(main_module, "load_settings", lambda: settings)
    monkeypatch.setattr(main_module, "create_llm", lambda _settings: DummyLLM())

    inputs = iter(["1", ""])
    monkeypatch.setattr("builtins.input", lambda _=None: next(inputs))
    main_module.run_cli("测试需求", thread_id="travel-1", memory_mode="sqlite")
    assert sqlite_path.exists()

    monkeypatch.setattr("builtins.input", lambda _=None: pytest.fail("不应触发交互输入"))
    main_module.run_cli("", thread_id="travel-1", memory_mode="sqlite", show_history=True)
    output = capsys.readouterr().out
    assert "状态历史" in output
    assert "未找到历史状态" not in output

    main_module.run_cli("", thread_id="travel-1", memory_mode="sqlite", replay_index=0)
    output = capsys.readouterr().out
    assert "回放至" in output

    main_module.run_cli(
        "",
        thread_id="travel-1",
        memory_mode="sqlite",
        fork_index=0,
        fork_thread_id="travel-1-fork",
    )
    output = capsys.readouterr().out
    assert "已创建新分支线程" in output


def test_cli_demo_flow_with_subgraph(monkeypatch, capsys):
    calls = {"planner": [], "writer": 0, "reviewer": 0}
    _install_fake_agents(monkeypatch, calls)

    settings = Settings(
        deepseek_api_key="dummy",
        checkpoint_mode="memory",
        summary_trigger_count=2,
        summary_keep_last=1,
        use_subgraph=True,
        dynamic_breakpoint_enabled=False,
    )

    monkeypatch.setattr(main_module, "load_settings", lambda: settings)
    monkeypatch.setattr(main_module, "create_llm", lambda _settings: DummyLLM())

    inputs = iter(["1", ""])
    monkeypatch.setattr("builtins.input", lambda _=None: next(inputs))

    main_module.run_cli("测试需求", thread_id="cli-subgraph", memory_mode="memory")

    output = capsys.readouterr().out
    assert calls["planner"][0] == "测试需求"
    assert calls["writer"] >= 1
    assert calls["reviewer"] >= 1
    assert "公众号图文" in output
    assert "公众号-选题1" in output


def test_cli_output_format_json(monkeypatch, capsys):
    calls = {"planner": [], "writer": 0, "reviewer": 0}
    _install_fake_agents(monkeypatch, calls)

    settings = Settings(
        deepseek_api_key="dummy",
        checkpoint_mode="memory",
        summary_trigger_count=2,
        summary_keep_last=1,
        use_subgraph=False,
        dynamic_breakpoint_enabled=False,
    )

    monkeypatch.setattr(main_module, "load_settings", lambda: settings)
    monkeypatch.setattr(main_module, "create_llm", lambda _settings: DummyLLM())

    inputs = iter(["1", ""])
    monkeypatch.setattr("builtins.input", lambda _=None: next(inputs))

    main_module.run_cli(
        "测试需求",
        thread_id="cli-json",
        memory_mode="memory",
        output_format="json",
    )

    output = capsys.readouterr().out
    assert "\"title\"" in output
    assert "公众号-选题1" in output
    assert "\"cover_title\"" in output
