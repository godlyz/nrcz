from __future__ import annotations

from typing import List, Optional
from typing_extensions import TypedDict
from langchain_core.messages import BaseMessage


class TopicCandidate(TypedDict):
    """候选选题结构。"""

    title: str
    description: str
    trend_score: float
    outline: List[str]


class ReviewResult(TypedDict):
    """审核结果结构。"""

    passed: bool
    structure_score: int
    content_score: int
    originality_score: int
    suggestions: List[str]


class ContentCreationState(TypedDict):
    """内容创作系统全局状态。"""

    # 用户输入
    user_request: str

    # 对话消息与摘要（用于压缩上下文）
    messages: List[BaseMessage]
    summary: str
    long_request_approved: bool

    # 选题阶段
    topic_candidates: List[TopicCandidate]
    selected_topic: Optional[TopicCandidate]
    human_feedback: str
    outline: List[str]

    # 撰写阶段
    draft_content_wechat: dict
    draft_content_xhs: dict
    reference_sources: List[str]

    # 审核阶段
    review_result: Optional[ReviewResult]
    revision_count: int
    review_feedback: str

    # 最终输出
    final_article_wechat: Optional[dict]
    final_article_xhs: Optional[dict]

    # 流程控制
    current_agent: str
    should_continue: bool
