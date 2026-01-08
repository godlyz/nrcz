from __future__ import annotations

import json
from typing import Dict, List
import re

from langchain_core.messages import HumanMessage, SystemMessage

from ..mcp.tools import get_news_trends, search_web, save_topic
from ..utils.json_utils import parse_json_with_retry
from ..utils.prompts import PLANNER_PROMPT


def _build_fallback_candidates(
    user_request: str, min_count: int = 3, reason: str | None = None
) -> List[Dict]:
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

    fallback_candidates: List[Dict] = []
    for idx, (title, outline) in enumerate(templates):
        desc = "系统补充候选选题。" if idx > 0 else (reason or "系统补充候选选题。")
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


def _extract_keywords(text: str, max_count: int = 6) -> List[str]:
    if not text:
        return []
    ascii_tokens = re.findall(r"[A-Za-z0-9][A-Za-z0-9\\-\\+\\.]{1,}", text)
    ascii_tokens = [token.lower() for token in ascii_tokens]
    cjk_tokens = re.findall(r"[\\u4e00-\\u9fff]{2,}", text)
    tokens = ascii_tokens + cjk_tokens
    # 去重并保留相对长的关键词
    seen = set()
    uniq = []
    for token in tokens:
        if token in seen:
            continue
        seen.add(token)
        uniq.append(token)
    uniq.sort(key=len, reverse=True)
    return uniq[:max_count]


def _candidate_has_keyword(candidate: Dict, keywords: List[str]) -> bool:
    if not keywords or not isinstance(candidate, dict):
        return True
    title = candidate.get("title", "") or ""
    desc = candidate.get("description", "") or ""
    outline = " ".join(candidate.get("outline", []) or [])
    haystack = f"{title} {desc} {outline}".lower()
    for keyword in keywords:
        if keyword and keyword.lower() in haystack:
            return True
    return False


def _ensure_min_candidates(
    candidates: List[Dict], user_request: str, min_count: int = 3
) -> List[Dict]:
    cleaned = [c for c in candidates if isinstance(c, dict)]
    existing_titles = {
        (c.get("title", "") or "").strip()
        for c in cleaned
        if isinstance(c, dict) and c.get("title")
    }
    if len(cleaned) >= min_count:
        return cleaned

    for item in _build_fallback_candidates(user_request, min_count=min_count):
        title = (item.get("title", "") or "").strip()
        if title and title in existing_titles:
            continue
        cleaned.append(item)
        if title:
            existing_titles.add(title)
        if len(cleaned) >= min_count:
            break
    return cleaned


async def run_planner(
    llm,
    user_request: str,
    human_feedback: str = "",
    summary: str = "",
) -> List[Dict]:
    trends = await get_news_trends(query=user_request, max_results=5)
    search_results = await search_web(query=user_request, max_results=5)

    context = {
        "user_request": user_request,
        "human_feedback": human_feedback,
        "news_trends": trends,
        "search_results": search_results,
    }

    messages = []
    if summary:
        messages.append(SystemMessage(content=f"此前对话摘要：{summary}"))
    messages.extend(
        [
            SystemMessage(content=PLANNER_PROMPT),
            HumanMessage(
                content=f"请基于以下素材生成选题：\n{json.dumps(context, ensure_ascii=False)}"
            ),
        ]
    )

    data = await parse_json_with_retry(llm, messages, max_retry=1)
    candidates = data.get("candidates", [])
    if not candidates:
        candidates = _build_fallback_candidates(
            user_request,
            reason="未获得有效选题输出，系统补充候选选题继续流程。",
        )
    else:
        keywords = _extract_keywords(user_request)
        if keywords:
            filtered = [c for c in candidates if _candidate_has_keyword(c, keywords)]
            candidates = filtered or []
        candidates = _ensure_min_candidates(candidates, user_request, min_count=3)

    # 选题库：保存候选标题与概要
    for c in candidates:
        title = c.get("title", "")
        desc = c.get("description", "")
        if title:
            await save_topic(title=title, content=desc, tags=[])

    return candidates
