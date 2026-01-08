from __future__ import annotations

import json
from typing import Dict, List, Tuple

from langchain_core.messages import HumanMessage, SystemMessage

from ..mcp.tools import search_web
from ..utils.json_utils import parse_json_with_retry
from ..utils.prompts import WRITER_PROMPT


async def run_writer(
    llm,
    topic: Dict,
    outline: List[str],
    review_feedback: str = "",
    summary: str = "",
) -> Tuple[Dict, Dict, List[str]]:
    topic_title = topic.get("title", "")
    query = f"{topic_title} {','.join(outline[:2])}"
    search_results = await search_web(query=query, max_results=6)
    sources = [item.get("url", "") for item in search_results if item.get("url")]

    context = {
        "topic": topic,
        "outline": outline,
        "review_feedback": review_feedback,
        "sources": search_results,
    }

    messages = []
    if summary:
        messages.append(SystemMessage(content=f"此前对话摘要：{summary}"))
    messages.extend(
        [
            SystemMessage(content=WRITER_PROMPT),
            HumanMessage(
                content=f"请根据以下信息写作：\n{json.dumps(context, ensure_ascii=False)}"
            ),
        ]
    )

    data = await parse_json_with_retry(llm, messages, max_retry=1)

    wechat = data.get("wechat") if isinstance(data, dict) else None
    xhs = data.get("xiaohongshu") if isinstance(data, dict) else None

    if not isinstance(wechat, dict) or not isinstance(xhs, dict):
        safe_outline = outline or ["背景现状", "关键趋势", "行业案例", "落地建议", "风险与展望"]
        sections = [
            {"heading": item, "content": f"{item} 的核心要点与简要分析。"}
            for item in safe_outline[:6]
        ]
        wechat = {
            "title": f"{topic_title}：趋势与落地观察",
            "summary": "基于选题与大纲生成的概要版内容，后续可扩展为完整稿件。",
            "sections": sections,
            "references": sources,
        }
        xhs = {
            "cover_title": f"{topic_title}：趋势速览",
            "body": [f"{item}：一句话要点。" for item in safe_outline[:6]],
            "tags": ["#AIGC", "#趋势", "#行业观察"],
            "cta": "你最关注哪个趋势？评论区聊聊～",
            "image_prompt": "现代科技感信息卡片风，清晰分栏，突出关键词与数据点。",
            "references": sources,
        }

    return wechat, xhs, sources
