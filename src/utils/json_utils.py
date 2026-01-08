import json
from typing import Any, List

from langchain_core.messages import HumanMessage, BaseMessage


def parse_json(text: str) -> Any:
    """解析可能带有代码块的 JSON 文本。"""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        # 去掉可能的语言标记
        if cleaned.startswith("json"):
            cleaned = cleaned[4:].strip()
    # 尝试截取第一个花括号到最后一个花括号
    if "{" in cleaned and "}" in cleaned:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        cleaned = cleaned[start : end + 1]
    return json.loads(cleaned)


async def parse_json_with_retry(
    llm,
    messages: List[BaseMessage],
    max_retry: int = 1,
) -> Any:
    """
    通过 LLM 重试保证 JSON 输出正确性。
    """
    last_error: Exception | None = None
    current_messages = list(messages)
    for _ in range(max_retry + 1):
        response = await llm.ainvoke(current_messages)
        try:
            return parse_json(response.content)
        except json.JSONDecodeError as exc:
            last_error = exc
            current_messages.append(
                HumanMessage(content="上一次输出不是有效 JSON，请仅输出 JSON。")
            )
    if last_error:
        raise last_error
    return {}
