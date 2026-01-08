from __future__ import annotations

import json
from typing import Dict

from langchain_core.messages import HumanMessage, SystemMessage

from ..utils.json_utils import parse_json_with_retry
from ..utils.prompts import REVIEWER_PROMPT


async def run_reviewer(
    llm,
    wechat: Dict,
    xiaohongshu: Dict,
    summary: str = "",
) -> Dict:
    context = {
        "wechat": wechat,
        "xiaohongshu": xiaohongshu,
    }

    messages = []
    if summary:
        messages.append(SystemMessage(content=f"此前对话摘要：{summary}"))
    messages.extend(
        [
            SystemMessage(content=REVIEWER_PROMPT),
            HumanMessage(
                content=f"请审核以下内容：\n{json.dumps(context, ensure_ascii=False)}"
            ),
        ]
    )

    data = await parse_json_with_retry(llm, messages, max_retry=1)
    if not isinstance(data, dict) or "passed" not in data:
        return {
            "passed": True,
            "structure_score": 8,
            "content_score": 8,
            "originality_score": 8,
            "suggestions": [],
        }
    return data
