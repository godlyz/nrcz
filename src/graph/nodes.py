from __future__ import annotations

from typing import Dict, List

from langchain_core.messages import AIMessage, HumanMessage
from langgraph.types import interrupt

from ..agents.planner import run_planner
from ..agents.writer import run_writer
from ..agents.reviewer import run_reviewer
from .state import ContentCreationState, ReviewResult, TopicCandidate

DEFAULT_SUMMARY_TRIGGER_COUNT = 6
DEFAULT_SUMMARY_KEEP_LAST = 2
SUMMARY_TEXT_LIMIT = 800


def _compact_text(text: str, limit: int = SUMMARY_TEXT_LIMIT) -> str:
    if not text:
        return ""
    if len(text) <= limit:
        return text
    return f"{text[:limit]}..."


def _build_memory_messages(
    human_content: str,
    ai_content: str,
) -> List:
    return [
        HumanMessage(content=_compact_text(human_content)),
        AIMessage(content=_compact_text(ai_content)),
    ]


async def _update_memory(
    state: ContentCreationState,
    llm,
    new_messages: List,
    summary_trigger_count: int,
    summary_keep_last: int,
) -> Dict:
    messages = list(state.get("messages") or [])
    messages.extend(new_messages)

    if len(messages) <= summary_trigger_count:
        return {"messages": messages}

    summary = state.get("summary", "")
    if summary:
        summary_prompt = (
            f"目前为止的对话摘要：{summary}\n\n"
            "请结合上方的新消息，扩展现有摘要："
        )
    else:
        summary_prompt = "请对上方的对话创建摘要："

    response = await llm.ainvoke(messages + [HumanMessage(content=summary_prompt)])
    keep_last = max(0, summary_keep_last)
    return {
        "summary": response.content,
        "messages": messages[-keep_last:] if keep_last else [],
    }


def build_nodes(
    llm,
    summary_trigger_count: int = DEFAULT_SUMMARY_TRIGGER_COUNT,
    summary_keep_last: int = DEFAULT_SUMMARY_KEEP_LAST,
    dynamic_breakpoint_enabled: bool = False,
    dynamic_breakpoint_request_max_len: int = 120,
):
    async def router_node(state: ContentCreationState) -> Dict:
        return {"current_agent": "planner"}

    async def planner_node(state: ContentCreationState) -> Dict:
        user_request = state.get("user_request", "")
        human_feedback = state.get("human_feedback", "")
        if (
            dynamic_breakpoint_enabled
            and user_request
            and len(user_request) > dynamic_breakpoint_request_max_len
            and not state.get("long_request_approved")
        ):
            interrupt(
                {
                    "type": "long_request",
                    "message": "用户需求过长，建议拆分或确认继续执行。",
                    "max_len": dynamic_breakpoint_request_max_len,
                    "actual_len": len(user_request),
                }
            )
        summary = state.get("summary", "")
        candidates = await run_planner(llm, user_request, human_feedback, summary=summary)

        titles = [c.get("title", "") for c in candidates if c.get("title")]
        memory_update = await _update_memory(
            state,
            llm,
            _build_memory_messages(
                f"用户需求：{user_request or '无'}；人类反馈：{human_feedback or '无'}",
                f"已生成{len(candidates)}个候选选题：{', '.join(titles)}",
            ),
            summary_trigger_count,
            summary_keep_last,
        )

        return {
            "topic_candidates": candidates,
            "selected_topic": None,
            "outline": [],
            "human_feedback": "",
            "current_agent": "planner",
            **memory_update,
        }

    def human_feedback(state: ContentCreationState) -> None:
        # 中断点：由 interrupt_before 控制暂停
        pass

    async def writer_node(state: ContentCreationState) -> Dict:
        selected = state.get("selected_topic")
        outline = state.get("outline") or (selected.get("outline") if selected else [])
        review_feedback = state.get("review_feedback", "")
        if not selected:
            return {"current_agent": "writer", "draft_content_wechat": {}, "draft_content_xhs": {}}

        summary = state.get("summary", "")
        wechat, xhs, sources = await run_writer(
            llm,
            selected,
            outline,
            review_feedback,
            summary=summary,
        )

        wechat_title = wechat.get("title", "")
        xhs_title = xhs.get("cover_title", "")
        memory_update = await _update_memory(
            state,
            llm,
            _build_memory_messages(
                f"确认选题：{selected.get('title', '')}；大纲：{', '.join(outline)}；"
                f"审核反馈：{review_feedback or '无'}",
                f"已生成稿件：公众号《{wechat_title}》；小红书《{xhs_title}》",
            ),
            summary_trigger_count,
            summary_keep_last,
        )

        return {
            "draft_content_wechat": wechat,
            "draft_content_xhs": xhs,
            "reference_sources": sources,
            "review_feedback": "",
            "current_agent": "writer",
            **memory_update,
        }

    async def reviewer_node(state: ContentCreationState) -> Dict:
        wechat = state.get("draft_content_wechat", {})
        xhs = state.get("draft_content_xhs", {})
        if not isinstance(wechat, dict):
            wechat = {}
        if not isinstance(xhs, dict):
            xhs = {}
        summary = state.get("summary", "")
        review = await run_reviewer(llm, wechat, xhs, summary=summary)
        if not isinstance(review, dict) or "passed" not in review:
            review = {
                "passed": True,
                "structure_score": 8,
                "content_score": 8,
                "originality_score": 8,
                "suggestions": [],
            }
        revision_count = state.get("revision_count", 0) + 1

        wechat_title = wechat.get("title", "")
        xhs_title = xhs.get("cover_title", "")
        memory_update = await _update_memory(
            state,
            llm,
            _build_memory_messages(
                f"待审核内容：公众号《{wechat_title}》；小红书《{xhs_title}》",
                f"审核结果：通过={review.get('passed')}；结构={review.get('structure_score')}；"
                f"内容={review.get('content_score')}；原创={review.get('originality_score')}",
            ),
            summary_trigger_count,
            summary_keep_last,
        )

        return {
            "review_result": review,
            "revision_count": revision_count,
            "current_agent": "reviewer",
            "final_article_wechat": wechat,
            "final_article_xhs": xhs,
            **memory_update,
        }

    def review_feedback_node(state: ContentCreationState) -> None:
        # 中断点：等待人类审核反馈
        pass

    return {
        "router": router_node,
        "planner": planner_node,
        "human_feedback": human_feedback,
        "writer": writer_node,
        "reviewer": reviewer_node,
        "review_feedback": review_feedback_node,
    }


def should_continue_to_write(state: ContentCreationState) -> str:
    if state.get("selected_topic"):
        return "continue"
    if state.get("human_feedback"):
        return "revise_topic"
    return "revise_topic"


def should_revise_or_finish(state: ContentCreationState) -> str:
    review: ReviewResult | None = state.get("review_result")
    revision_count = state.get("revision_count", 0)
    if state.get("review_feedback"):
        return "revise"
    if review and review.get("passed"):
        return "pass"
    if revision_count >= 3:
        return "pass"
    return "revise"
