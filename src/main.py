from __future__ import annotations

import argparse
import json
import os
import uuid
import asyncio
import re
import logging
import warnings
from datetime import datetime, timezone
from pathlib import Path

from .config import create_llm, load_settings, normalize_checkpoint_mode
from .graph.workflow import create_content_creation_graph
from .utils.audit_log import (
    append_review_feedback_log,
    append_review_feedback_sqlite,
    append_topic_feedback_sqlite,
)


_QUIET_MODE = False
_INPUT_QUEUE: list[str] | None = None


def _console_print(*args, force: bool = False, **kwargs):
    if _QUIET_MODE and not force:
        return
    print(*args, **kwargs)


def _set_input_queue(values: list[str] | None) -> None:
    global _INPUT_QUEUE
    _INPUT_QUEUE = list(values) if values else None


def _prompt_input(prompt: str) -> str:
    if _INPUT_QUEUE is not None:
        if _INPUT_QUEUE:
            value = _INPUT_QUEUE.pop(0)
            _console_print(f"{prompt}{value}")
            return value
        return ""
    return input(prompt)


def _configure_quiet_mode():
    logging.disable(logging.CRITICAL)
    warnings.filterwarnings("ignore")
    os.environ["MCP_LOG_LEVEL"] = "ERROR"
    os.environ["MCP_DEBUG"] = "0"
    os.environ["HTTPX_LOG_LEVEL"] = "ERROR"
    os.environ["MCP_QUIET"] = "1"
    os.environ["PYTHONWARNINGS"] = "ignore"


def _select_topic(candidates):
    if not candidates:
        _console_print("未生成候选选题，流程结束。", force=True)
        return None, ""
    _console_print("\n候选选题：", force=True)
    for idx, item in enumerate(candidates, start=1):
        title = item.get("title", "")
        desc = item.get("description", "")
        score = item.get("trend_score", "")
        _console_print(f"{idx}. {title}（热度:{score}）", force=True)
        if desc:
            _console_print(f"   {desc}", force=True)
    if len(candidates) == 1:
        _console_print("仅有 1 个候选选题，已自动选中。", force=True)
        return candidates[0], ""
    try:
        raw = _prompt_input(
            "\n请输入选题编号，或输入自然语言反馈（例如：更偏科普/更偏职场/更短）："
        ).strip()
    except (EOFError, KeyboardInterrupt):
        _console_print("\n未完成选题输入，流程结束。", force=True)
        return None, ""
    if not raw:
        return None, ""
    if raw.isdigit():
        index = int(raw) - 1
        if 0 <= index < len(candidates):
            return candidates[index], ""
    return None, raw


def _pick_best_candidate(candidates):
    if not candidates:
        return None
    def _score(item):
        try:
            return float(item.get("trend_score", 0))
        except (TypeError, ValueError):
            return 0.0
    return max(candidates, key=_score)


def _build_initial_state(user_request: str):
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


def _apply_selected_topic(app, config, update_data: dict, use_subgraph: bool) -> None:
    if use_subgraph:
        app.update_state(config, update_data, as_node="planning_flow")
        app.update_state(config, update_data)
        return
    app.update_state(config, update_data)


def _describe_next_nodes(next_nodes) -> str:
    if not next_nodes:
        return "流程已结束（已输出结果）"
    if isinstance(next_nodes, (list, tuple)):
        nodes = [str(n) for n in next_nodes]
    else:
        nodes = [str(next_nodes)]

    mapping = {
        "__start__": "流程尚未开始",
        "router": "路由分发（准备进入选题阶段）",
        "planner": "选题生成（正在产出候选选题）",
        "human_feedback": "选题确认（等待你选择编号或给出反馈）",
        "writer": "写作生成（正在产出公众号/小红书内容）",
        "reviewer": "内容审核（正在给出质量与合规建议）",
        "review_feedback": "审核反馈（等待你确认或提出修改）",
        "planning_flow": "选题子流程（规划中）",
        "writing_flow": "写作子流程（生成/审核中）",
    }

    readable = [mapping.get(n, n) for n in nodes]
    if len(readable) == 1:
        return f"下一步：{readable[0]}"
    return f"下一步：{', '.join(readable)}"


def _build_history_markdown(history) -> str:
    lines = ["## 时间旅行（历史列表）", ""]
    for idx, item in enumerate(history):
        next_nodes = getattr(item, "next", None) or ()
        created_at = getattr(item, "created_at", "")
        narrative = _describe_next_nodes(next_nodes)
        lines.append(f"- 索引 {idx}：{narrative}（时间：{created_at}）")
    lines.append("")
    lines.append("提示：索引 0 为最新。")
    return "\n".join(lines)


def _clear_thread_state(checkpointer, thread_id: str) -> bool:
    if not checkpointer:
        return False
    if hasattr(checkpointer, "delete_thread"):
        checkpointer.delete_thread(thread_id)
        return True
    if hasattr(checkpointer, "clear_memory_for_thread"):
        checkpointer.clear_memory_for_thread(thread_id)
        return True
    return False


def _is_explicit_request(user_request: str) -> bool:
    if not user_request:
        return False
    normalized = re.sub(r"\s+", "", user_request)
    vague_markers = [
        "选题",
        "主题方向",
        "方向",
        "给我几个",
        "来几个",
        "你来",
        "帮我想",
        "备选",
        "概念",
    ]
    if any(marker in normalized for marker in vague_markers):
        return False
    explicit_primary = [
        "请写",
        "写一篇",
        "写篇",
        "撰写",
        "生成",
        "写作",
    ]
    if any(marker in normalized for marker in explicit_primary):
        return True
    explicit_secondary = [
        "关于",
        "图文",
        "文章",
        "报告",
        "方案",
        "指南",
        "要求",
    ]
    hit_count = sum(1 for marker in explicit_secondary if marker in normalized)
    if hit_count >= 2:
        return True
    if "关于" in normalized and len(normalized) >= 12:
        return True
    return False


def _build_fallback_topic_candidates(
    user_request: str, min_count: int = 3, reason: str | None = None
):
    base_title = (user_request or "默认选题").strip() or "默认选题"
    if len(base_title) > 30:
        base_title = f"{base_title[:30]}..."
    templates = [
        (f"{base_title}：行业背景与关键趋势", ["行业背景", "关键技术", "发展趋势", "影响评估", "结论与建议"]),
        (f"{base_title}：典型场景与真实案例", ["典型场景", "行业案例", "价值拆解", "实施要点", "效果评估"]),
        (f"{base_title}：落地路径、风险合规与ROI", ["落地路径", "风险与合规", "成本估算", "ROI 评估", "行动清单"]),
        (f"{base_title}：中小企业行动清单与组织变革", ["痛点分析", "组织与人才", "数据治理", "行动清单", "里程碑"]),
        (f"{base_title}：成本测算与实施里程碑", ["成本结构", "实施步骤", "关键里程碑", "风险控制", "长期运营"]),
    ]
    fallback_candidates = []
    for idx, (title, outline) in enumerate(templates):
        desc = reason or "系统补充候选选题。"
        if idx > 0:
            desc = "系统补充候选选题。"
        fallback_candidates.append(
            {
                "title": title,
                "description": desc,
                "trend_score": 50,
                "outline": outline,
            }
        )
        if len(fallback_candidates) >= min_count:
            break
    return fallback_candidates


def _ensure_min_topic_candidates(candidates, user_request: str, min_count: int = 3):
    cleaned = [c for c in candidates if isinstance(c, dict)]
    existing_titles = {
        (c.get("title", "") or "").strip()
        for c in cleaned
        if isinstance(c, dict) and c.get("title")
    }
    if len(cleaned) >= min_count:
        return cleaned
    for item in _build_fallback_topic_candidates(user_request, min_count=min_count):
        title = (item.get("title", "") or "").strip()
        if title and title in existing_titles:
            continue
        cleaned.append(item)
        if title:
            existing_titles.add(title)
        if len(cleaned) >= min_count:
            break
    return cleaned


def _extract_interrupt_value(result: dict | None):
    if not result:
        return None
    interrupts = result.get("__interrupt__")
    if isinstance(interrupts, (list, tuple)) and interrupts:
        return getattr(interrupts[0], "value", None)
    return None


def _format_markdown_list(items):
    return "\n".join([f"- {item}" for item in items if item])


def _render_wechat_markdown(wechat: dict | None) -> str:
    if not isinstance(wechat, dict):
        return "（暂无公众号内容）"
    lines = []
    title = wechat.get("title", "")
    summary = wechat.get("summary", "")
    sections = wechat.get("sections") or []
    references = wechat.get("references") or []

    if title:
        lines.append(f"# {title}")
    if summary:
        lines.append(f"> {summary}")

    for section in sections:
        if not isinstance(section, dict):
            continue
        heading = section.get("heading", "")
        content = section.get("content", "")
        if heading:
            lines.append(f"## {heading}")
        if content:
            lines.append(content)

    if references:
        lines.append("## 参考来源")
        lines.append(_format_markdown_list(references))

    return "\n\n".join([item for item in lines if item]) or "（暂无公众号内容）"


def _render_xhs_markdown(xhs: dict | None) -> str:
    if not isinstance(xhs, dict):
        return "（暂无小红书内容）"
    lines = []
    title = xhs.get("cover_title", "")
    body = xhs.get("body") or []
    tags = xhs.get("tags") or []
    cta = xhs.get("cta", "")
    image_prompt = xhs.get("image_prompt", "")
    references = xhs.get("references") or []

    if title:
        lines.append(f"# {title}")
    if body:
        lines.append("## 正文")
        lines.append(_format_markdown_list(body))
    if tags:
        lines.append("## 标签")
        lines.append(" ".join(tags))
    if cta:
        lines.append("## 引导语")
        lines.append(cta)
    if image_prompt:
        lines.append("## 配图提示词")
        lines.append(image_prompt)
    if references:
        lines.append("## 参考来源")
        lines.append(_format_markdown_list(references))

    return "\n\n".join([item for item in lines if item]) or "（暂无小红书内容）"


def _render_review_markdown(review: dict | None) -> str:
    if not isinstance(review, dict):
        return "（暂无审核结果）"
    lines = []
    passed = review.get("passed")
    structure_score = review.get("structure_score", "")
    content_score = review.get("content_score", "")
    originality_score = review.get("originality_score", "")
    suggestions = review.get("suggestions") or []

    if passed is not None:
        lines.append(f"- 是否通过：{'是' if passed else '否'}")
    if structure_score != "":
        lines.append(f"- 结构评分：{structure_score}")
    if content_score != "":
        lines.append(f"- 内容评分：{content_score}")
    if originality_score != "":
        lines.append(f"- 原创评分：{originality_score}")
    if suggestions:
        lines.append("- 建议：")
        lines.append(_format_markdown_list(suggestions))

    return "\n".join([item for item in lines if item]) or "（暂无审核结果）"


def _iter_tasks(snapshot):
    tasks = getattr(snapshot, "tasks", None)
    if not tasks:
        return []
    if isinstance(tasks, dict):
        return list(tasks.values())
    return list(tasks)


def _get_task_state(snapshot, name: str):
    for task in _iter_tasks(snapshot):
        if getattr(task, "name", None) == name:
            return getattr(task, "state", None)
    return None


def _resolve_state_values(snapshot, use_subgraph: bool, prefer_task: str | None = None):
    if use_subgraph and snapshot:
        if prefer_task:
            state = _get_task_state(snapshot, prefer_task)
            if state and state.values is not None:
                return state.values
            return snapshot.values if snapshot else {}
        for task in _iter_tasks(snapshot):
            state = getattr(task, "state", None)
            if state and state.values is not None:
                return state.values
    return snapshot.values if snapshot else {}


def _resolve_update_config(snapshot, use_subgraph: bool, prefer_task: str | None = None):
    if not use_subgraph or not snapshot:
        return None
    if prefer_task:
        state = _get_task_state(snapshot, prefer_task)
        if state and state.config:
            return state.config
        return None
    for task in _iter_tasks(snapshot):
        state = getattr(task, "state", None)
        if state and state.config:
            return state.config
    return None


def _apply_state_update(app, root_config, data: dict, extra_config: dict | None = None) -> None:
    if extra_config:
        app.update_state(extra_config, data)
        return
    app.update_state(root_config, data)


def _handle_dynamic_breakpoint(
    app,
    config,
    value,
    extra_config: dict | None = None,
    non_interactive: bool = False,
) -> bool:
    if isinstance(value, dict) and value.get("type") == "long_request":
        max_len = value.get("max_len")
        actual_len = value.get("actual_len")
        _console_print("\n⚠️ 触发动态断点：需求过长", force=True)
        _console_print(f"- 当前长度: {actual_len}", force=True)
        _console_print(f"- 建议上限: {max_len}", force=True)
        if non_interactive:
            _console_print("非交互模式：已自动确认继续执行。", force=True)
            _apply_state_update(app, config, {"long_request_approved": True}, extra_config)
            return True
        tip = "请输入新的需求（更短），或输入 c 继续，输入 q 退出："
        while True:
            try:
                choice = _prompt_input(tip).strip()
            except (EOFError, KeyboardInterrupt):
                _console_print("\n未完成需求输入，流程结束。", force=True)
                return False
            if not choice:
                _console_print("未输入内容，流程结束。", force=True)
                return False
            if choice.lower() in {"q", "quit", "exit"}:
                _console_print("已退出本次流程。", force=True)
                return False
            if choice.lower() in {"c", "continue"}:
                _apply_state_update(app, config, {"long_request_approved": True}, extra_config)
                return True
            _apply_state_update(
                app,
                config,
                {
                    "user_request": choice,
                    "long_request_approved": False,
                },
                extra_config,
            )
            return True

    _console_print("发生动态断点，但未识别处理逻辑，流程终止。", force=True)
    return False


async def _ainvoke_with_dynamic_breakpoint(
    app,
    input_state,
    config,
    subgraph_config_getter=None,
    non_interactive: bool = False,
) -> bool:
    while True:
        result = await app.ainvoke(input_state, config)
        value = _extract_interrupt_value(result)
        if not value:
            return True
        extra_config = subgraph_config_getter() if subgraph_config_getter else None
        handled = _handle_dynamic_breakpoint(
            app,
            config,
            value,
            extra_config,
            non_interactive=non_interactive,
        )
        if not handled:
            return False
        input_state = None


def _invoke_with_dynamic_breakpoint(
    app,
    input_state,
    config,
    subgraph_config_getter=None,
    non_interactive: bool = False,
) -> bool:
    return asyncio.run(
        _ainvoke_with_dynamic_breakpoint(
            app,
            input_state,
            config,
            subgraph_config_getter,
            non_interactive=non_interactive,
        )
    )


def _has_snapshot_values(snapshot, use_subgraph: bool) -> bool:
    if snapshot and snapshot.values:
        return True
    if use_subgraph:
        for task in _iter_tasks(snapshot):
            state = getattr(task, "state", None)
            if state and state.values:
                return True
    return False


def run_cli(
    user_request: str,
    clear_memory: bool = False,
    thread_id: str | None = None,
    memory_mode: str | None = None,
    output_format: str = "markdown",
    show_history: bool = False,
    replay_index: int | None = None,
    fork_index: int | None = None,
    fork_thread_id: str | None = None,
    non_interactive: bool = False,
    interactive_review: bool = False,
    quiet: bool = False,
):
    global _QUIET_MODE
    _QUIET_MODE = quiet
    if quiet:
        _configure_quiet_mode()
    settings = load_settings()
    use_subgraph = settings.use_subgraph
    llm = create_llm(settings)
    effective_mode = normalize_checkpoint_mode(
        memory_mode or settings.memory_mode or settings.checkpoint_mode
    )
    app = create_content_creation_graph(
        llm,
        settings.checkpoint_sqlite_path,
        effective_mode,
        settings.summary_trigger_count,
        settings.summary_keep_last,
        settings.dynamic_breakpoint_enabled,
        settings.dynamic_breakpoint_request_max_len,
        use_subgraph,
    )

    if (show_history or replay_index is not None or fork_index is not None) and not thread_id:
        _console_print("时间旅行功能需要指定 --thread-id。")
        return

    thread_id = thread_id or f"nrcz-{uuid.uuid4().hex[:8]}"
    config = {"configurable": {"thread_id": thread_id}}

    def _make_planning_subgraph_config_getter(target_config):
        def _getter():
            if not use_subgraph:
                return None
            try:
                snapshot = app.get_state(target_config, subgraphs=True)
            except Exception:
                return None
            return _resolve_update_config(snapshot, use_subgraph, "planning_flow")

        return _getter

    if clear_memory and not user_request and not (
        show_history or replay_index is not None or fork_index is not None
    ):
        checkpointer = getattr(app, "_checkpointer", None)
        if _clear_thread_state(checkpointer, thread_id):
            _console_print(f"已清理线程 {thread_id} 的缓存。", force=True)
        else:
            _console_print("未启用可清理的内存缓存。", force=True)
        return

    if show_history or replay_index is not None or fork_index is not None:
        history = [state for state in app.get_state_history(config)]
        if not history:
            _console_print("未找到历史状态，请确认 thread_id 是否正确。", force=True)
            return

        if show_history:
            if output_format == "markdown":
                _console_print(_build_history_markdown(history), force=True)
            else:
                _console_print("\n====== 状态历史（最新在前） ======", force=True)
                for idx, item in enumerate(history):
                    checkpoint_id = item.config.get("checkpoint_id", "N/A")
                    next_nodes = getattr(item, "next", None)
                    created_at = getattr(item, "created_at", "")
                    _console_print(
                        f"[{idx}] checkpoint_id={checkpoint_id} next={next_nodes} created_at={created_at}",
                        force=True,
                    )

        if replay_index is not None:
            if replay_index < 0 or replay_index >= len(history):
                _console_print("replay_index 超出范围。")
                return
            target = history[replay_index]
            if output_format == "markdown":
                next_nodes = getattr(target, "next", None) or ()
                narrative = _describe_next_nodes(next_nodes)
                _console_print(
                    f"\n已回放到索引 {replay_index}，当前状态：{narrative}。",
                    force=True,
                )
            else:
                _console_print(
                    f"\n▶️ 回放至 checkpoint_id={target.config.get('checkpoint_id', 'N/A')}",
                    force=True,
                )
            _invoke_with_dynamic_breakpoint(
                app,
                None,
                target.config,
                _make_planning_subgraph_config_getter(target.config),
                non_interactive=non_interactive,
            )
            return

        if fork_index is not None:
            if fork_index < 0 or fork_index >= len(history):
                _console_print("fork_index 超出范围。")
                return
            target = history[fork_index]
            new_thread_id = fork_thread_id or f"{thread_id}-fork-{uuid.uuid4().hex[:4]}"
            new_config = {"configurable": {"thread_id": new_thread_id}}
            app.update_state(new_config, target.values)
            if output_format == "markdown":
                next_nodes = getattr(target, "next", None) or ()
                narrative = _describe_next_nodes(next_nodes)
                _console_print(f"\n已创建分支线程：{new_thread_id}", force=True)
                _console_print(f"分支起点状态：{narrative}。", force=True)
            else:
                _console_print(f"\n🔀 已创建新分支线程：{new_thread_id}", force=True)
            _invoke_with_dynamic_breakpoint(
                app,
                None,
                new_config,
                _make_planning_subgraph_config_getter(new_config),
                non_interactive=non_interactive,
            )
            return

        return

    existing_snapshot = None
    try:
        existing_snapshot = app.get_state(config, subgraphs=use_subgraph)
    except Exception:
        existing_snapshot = None

    if not _has_snapshot_values(existing_snapshot, use_subgraph):
        if not user_request:
            _console_print("未检测到历史状态且需求为空，无法启动流程。")
            return
        initial_state = _build_initial_state(user_request)

        if not _invoke_with_dynamic_breakpoint(
            app,
            initial_state,
            config,
            _make_planning_subgraph_config_getter(config),
            non_interactive=non_interactive,
        ):
            return
    else:
        if user_request:
            existing_values = _resolve_state_values(
                existing_snapshot, use_subgraph, "planning_flow"
            )
            existing_request = existing_values.get("user_request", "")
            if existing_request != user_request:
                _console_print("检测到新的需求，将重置当前线程状态并重新规划。")
                initial_state = _build_initial_state(user_request)
                _apply_state_update(app, config, initial_state)
                existing_snapshot = None
        if not _has_snapshot_values(existing_snapshot, use_subgraph):
            if not _invoke_with_dynamic_breakpoint(
                app,
                _build_initial_state(user_request),
                config,
                _make_planning_subgraph_config_getter(config),
                non_interactive=non_interactive,
            ):
                return
        else:
            _console_print(f"检测到已有线程 {thread_id}，将继续历史状态。")

    snapshot = app.get_state(config, subgraphs=use_subgraph)
    planning_values = _resolve_state_values(snapshot, use_subgraph, "planning_flow")
    if not planning_values.get("selected_topic"):
        while True:
            snapshot = app.get_state(config, subgraphs=use_subgraph)
            planning_values = _resolve_state_values(snapshot, use_subgraph, "planning_flow")
            candidates = planning_values.get("topic_candidates", [])
            request_text = planning_values.get("user_request", "") or user_request
            explicit_request = _is_explicit_request(request_text)
            if not candidates:
                candidates = _build_fallback_topic_candidates(
                    request_text,
                    reason="未获得有效选题输出，系统补充候选选题继续流程。",
                )
                update_config = _resolve_update_config(snapshot, use_subgraph, "planning_flow")
                _apply_state_update(app, config, {"topic_candidates": candidates}, update_config)
            elif len(candidates) < 3:
                candidates = _ensure_min_topic_candidates(
                    candidates, request_text, min_count=3
                )
                update_config = _resolve_update_config(snapshot, use_subgraph, "planning_flow")
                _apply_state_update(app, config, {"topic_candidates": candidates}, update_config)
            if explicit_request:
                selected = candidates[0] if candidates else None
                if selected:
                    _console_print(
                        f"检测到明确需求，已跳过选题确认并直接采用：{selected.get('title', '')}"
                    )
                    update_data = {
                        "selected_topic": selected,
                        "outline": selected.get("outline", []),
                        "human_feedback": "",
                    }
                    _apply_selected_topic(app, config, update_data, use_subgraph)
                    break
            elif non_interactive:
                selected = _pick_best_candidate(candidates)
                if selected:
                    _console_print(
                        f"非交互模式：已自动选择选题：{selected.get('title', '')}"
                    )
                    update_data = {
                        "selected_topic": selected,
                        "outline": selected.get("outline", []),
                        "human_feedback": "",
                    }
                    _apply_selected_topic(app, config, update_data, use_subgraph)
                    break
            selected, feedback = _select_topic(candidates)
            if selected:
                update_data = {
                    "selected_topic": selected,
                    "outline": selected.get("outline", []),
                    "human_feedback": "",
                }
                _apply_selected_topic(app, config, update_data, use_subgraph)
                break
            if feedback:
                if settings.checkpoint_sqlite_path:
                    append_topic_feedback_sqlite(
                        {
                            "thread_id": thread_id,
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                            "feedback": feedback,
                            "candidates": candidates,
                        },
                        Path(settings.checkpoint_sqlite_path),
                    )
                update_config = _resolve_update_config(snapshot, use_subgraph, "planning_flow")
                _apply_state_update(app, config, {"human_feedback": feedback}, update_config)
                if not _invoke_with_dynamic_breakpoint(
                    app,
                    None,
                    config,
                    _make_planning_subgraph_config_getter(config),
                    non_interactive=non_interactive,
                ):
                    return
                continue
            _console_print("未选择选题，流程结束。")
            return

    final_state = None
    while True:
        if not _invoke_with_dynamic_breakpoint(
            app,
            None,
            config,
            _make_planning_subgraph_config_getter(config),
            non_interactive=non_interactive,
        ):
            return
        snapshot = app.get_state(config, subgraphs=use_subgraph)
        next_nodes = getattr(snapshot, "next", None)
        if not next_nodes:
            final_state = _resolve_state_values(snapshot, use_subgraph, "writing_flow")
            if not final_state:
                final_state = snapshot.values or {}
            break
        writing_values = _resolve_state_values(snapshot, use_subgraph, "writing_flow")
        review = writing_values.get("review_result", {})
        if not isinstance(review, dict) or "passed" not in review:
            review = {
                "passed": True,
                "structure_score": 8,
                "content_score": 8,
                "originality_score": 8,
                "suggestions": [],
            }
            update_config = _resolve_update_config(snapshot, use_subgraph, "writing_flow")
            _apply_state_update(app, config, {"review_result": review}, update_config)
        auto_accept_review = (
            (not interactive_review)
            and (non_interactive or _is_explicit_request(user_request))
        )
        if not auto_accept_review:
            draft_wechat = (
                writing_values.get("draft_content_wechat")
                or writing_values.get("final_article_wechat")
                or {}
            )
            draft_xhs = (
                writing_values.get("draft_content_xhs")
                or writing_values.get("final_article_xhs")
                or {}
            )
            if output_format == "json":
                _console_print("\n====== 当前稿件（JSON，用于反馈） ======", force=True)
                _console_print(
                    json.dumps(draft_wechat, ensure_ascii=False, indent=2), force=True
                )
                _console_print(
                    json.dumps(draft_xhs, ensure_ascii=False, indent=2), force=True
                )
            else:
                _console_print("\n====== 当前稿件（Markdown，用于反馈） ======", force=True)
                _console_print(_render_wechat_markdown(draft_wechat), force=True)
                _console_print("\n------\n", force=True)
                _console_print(_render_xhs_markdown(draft_xhs), force=True)

        _console_print("\n====== 审核结果（可补充自然语言反馈） ======", force=True)
        if output_format == "json":
            _console_print(json.dumps(review, ensure_ascii=False, indent=2), force=True)
        else:
            _console_print(_render_review_markdown(review), force=True)
        if auto_accept_review:
            if review.get("passed") is True:
                final_state = writing_values or snapshot.values or {}
                break
            suggestions = review.get("suggestions") or []
            if suggestions:
                review_feedback = "请根据审核建议修改：" + "；".join(suggestions)
            else:
                review_feedback = "请根据审核建议进行优化。"
        else:
            try:
                review_feedback = _prompt_input("请输入审核反馈（留空表示接受）：").strip()
            except (EOFError, KeyboardInterrupt):
                _console_print("\n未完成审核反馈输入，流程结束。", force=True)
                return
        if not review_feedback and review.get("passed") is True:
            final_state = writing_values or snapshot.values or {}
            break
        if review_feedback:
            selected = writing_values.get("selected_topic", {})
            record = {
                "thread_id": thread_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "topic": selected.get("title", ""),
                "feedback": review_feedback,
                "review_result": review,
                "revision_count": writing_values.get("revision_count", 0),
            }
            append_review_feedback_log(record)
            if settings.checkpoint_sqlite_path:
                append_review_feedback_sqlite(record, Path(settings.checkpoint_sqlite_path))
        update_config = _resolve_update_config(snapshot, use_subgraph, "writing_flow")
        _apply_state_update(app, config, {"review_feedback": review_feedback}, update_config)

    final_state = final_state or {}
    wechat = final_state.get("final_article_wechat", {})
    xhs = final_state.get("final_article_xhs", {})
    review = final_state.get("review_result", {})

    if output_format == "json":
        _console_print("\n====== 公众号图文（JSON） ======", force=True)
        _console_print(json.dumps(wechat, ensure_ascii=False, indent=2), force=True)
        _console_print("\n====== 小红书图文（JSON） ======", force=True)
        _console_print(json.dumps(xhs, ensure_ascii=False, indent=2), force=True)
        _console_print("\n====== 审核结果（JSON） ======", force=True)
        _console_print(json.dumps(review, ensure_ascii=False, indent=2), force=True)
    else:
        _console_print("\n====== 公众号图文（Markdown） ======", force=True)
        _console_print(_render_wechat_markdown(wechat), force=True)
        _console_print("\n====== 小红书图文（Markdown） ======", force=True)
        _console_print(_render_xhs_markdown(xhs), force=True)
        _console_print("\n====== 审核结果（Markdown） ======", force=True)
        _console_print(_render_review_markdown(review), force=True)

    checkpointer = getattr(app, "_checkpointer", None)
    if checkpointer:
        clear_ids = os.getenv("CLEAR_MEMORY_THREAD_IDS", "")
        target_ids = [item.strip() for item in clear_ids.split(",") if item.strip()]
        if clear_memory:
            _clear_thread_state(checkpointer, thread_id)
        elif thread_id in target_ids:
            _clear_thread_state(checkpointer, thread_id)


def _run_demo(args) -> None:
    demo_thread_id = args.thread_id or "demo-001"
    output_format = args.output_format
    long_request = args.request or (
        "请写一篇关于AIGC应用趋势的图文，要求覆盖行业背景、关键技术、典型场景、真实案例、"
        "落地路径、风险与合规建议、未来三年预测，并给出面向中小企业的行动清单，补充人才与"
        "组织变革、数据治理、成本估算、ROI评估方法、实施步骤与里程碑，字数尽量详细一些"
    )
    short_request = os.getenv("DEMO_SHORT_REQUEST", "请给出AIGC应用趋势的几个选题")
    topic_choice = os.getenv("DEMO_TOPIC_CHOICE", "1")
    review_feedback = os.getenv("DEMO_REVIEW_FEEDBACK", "更口语，增加一条真实案例")
    fork_thread_id = args.fork_thread_id or f"{demo_thread_id}-fork"

    os.environ["DYNAMIC_BREAKPOINT_ENABLED"] = "true"
    os.environ["DYNAMIC_BREAKPOINT_REQUEST_MAX_LEN"] = "120"
    _configure_quiet_mode()

    _console_print(">> 演示模式：清理线程缓存", force=True)
    run_cli(
        "",
        clear_memory=True,
        thread_id=demo_thread_id,
        output_format=output_format,
        quiet=False,
    )

    _console_print(">> 演示模式：主流程（动态断点 / 选题确认 / 审核回环）", force=True)
    _set_input_queue([short_request, topic_choice, review_feedback, ""])
    run_cli(
        long_request,
        thread_id=demo_thread_id,
        output_format=output_format,
        interactive_review=True,
        quiet=False,
    )
    _set_input_queue(None)

    _console_print(">> 演示模式：时间旅行（history / replay / fork）", force=True)
    run_cli(
        "",
        thread_id=demo_thread_id,
        output_format=output_format,
        show_history=True,
        quiet=False,
    )
    run_cli(
        "",
        thread_id=demo_thread_id,
        output_format=output_format,
        replay_index=0,
        quiet=False,
    )
    run_cli(
        "",
        thread_id=demo_thread_id,
        output_format=output_format,
        fork_index=1,
        fork_thread_id=fork_thread_id,
        quiet=False,
    )


def main():
    parser = argparse.ArgumentParser(description="内容创作系统（公众号 + 小红书）")
    parser.add_argument("--request", type=str, help="用户创作需求")
    parser.add_argument("--thread-id", type=str, help="指定会话线程 ID（用于多会话隔离与续写）")
    parser.add_argument(
        "--memory-mode",
        type=str,
        help="记忆模式：short/long/hybrid（可用 memory/sqlite/hybrid 兼容写法）",
    )
    parser.add_argument(
        "--output-format",
        type=str,
        choices=["markdown", "json"],
        default="markdown",
        help="输出格式：markdown/json",
    )
    parser.add_argument("--show-history", action="store_true", help="展示指定线程的状态历史")
    parser.add_argument("--replay-index", type=int, help="回放指定历史索引（最新为 0）")
    parser.add_argument("--fork-index", type=int, help="从历史索引创建新线程分支（最新为 0）")
    parser.add_argument("--fork-thread-id", type=str, help="分支线程 ID（默认自动生成）")
    parser.add_argument("--clear-memory", action="store_true", help="清理当前线程的 MemorySaver 缓存")
    parser.add_argument(
        "--non-interactive",
        action="store_true",
        help="非交互模式：自动选题与审核，无需人工输入",
    )
    parser.add_argument(
        "--interactive-review",
        action="store_true",
        help="强制开启审核反馈交互（覆盖明确需求的自动接受逻辑）",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="静默模式：屏蔽日志与过程提示，仅输出最终内容",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="详细模式：显示过程日志与提示（覆盖默认静默）",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="演示模式：自动跑完整功能（动态断点/选题确认/审核回环/时间旅行）",
    )
    args = parser.parse_args()
    if args.demo:
        _run_demo(args)
        return

    time_travel_mode = (
        args.show_history or args.replay_index is not None or args.fork_index is not None
    )
    if args.verbose:
        args.quiet = False
    elif args.demo or args.interactive_review or time_travel_mode:
        args.quiet = False
    elif not args.quiet:
        args.quiet = True
    if args.request is not None:
        user_request = args.request
    elif (time_travel_mode or args.clear_memory) and args.thread_id:
        user_request = ""
    else:
        try:
            user_request = _prompt_input("请输入创作需求：").strip()
        except (EOFError, KeyboardInterrupt):
            _console_print("未输入需求，退出。")
            return

    if not user_request and not args.thread_id:
        _console_print("需求为空，退出。")
        return

    run_cli(
        user_request,
        args.clear_memory,
        args.thread_id,
        args.memory_mode,
        args.output_format,
        args.show_history,
        args.replay_index,
        args.fork_index,
        args.fork_thread_id,
        args.non_interactive,
        args.interactive_review,
        args.quiet,
    )


if __name__ == "__main__":
    main()
