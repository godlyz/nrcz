from __future__ import annotations

import os
from contextlib import AsyncExitStack
from typing import Any, Dict, List, Optional
import json

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def call_mcp_tool(
    server_command: List[str],
    tool_name: str,
    arguments: Optional[Dict[str, Any]] = None,
) -> str:
    """以 stdio 方式调用 MCP 工具，单次调用即释放资源。"""
    if not server_command:
        raise ValueError("server_command 不能为空。")

    arguments = arguments or {}
    server_params = StdioServerParameters(
        command=server_command[0],
        args=server_command[1:],
        env=os.environ,
    )

    async with AsyncExitStack() as stack:
        read, write = await stack.enter_async_context(stdio_client(server_params))
        client = await stack.enter_async_context(ClientSession(read, write))
        await client.initialize()
        result = await client.call_tool(tool_name, arguments=arguments)
        if result and hasattr(result, "content"):
            return _normalize_content(result.content)
        return ""


def _normalize_content(content: Any) -> str:
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: List[str] = []
        for item in content:
            if hasattr(item, "text"):
                parts.append(getattr(item, "text"))
            elif isinstance(item, dict) and "text" in item:
                parts.append(str(item.get("text")))
            else:
                parts.append(str(item))
        return "".join(parts)
    if isinstance(content, dict):
        if "text" in content:
            return str(content.get("text"))
        return json.dumps(content, ensure_ascii=False)
    return str(content)
