#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
远程 MCP 代理模板（stdio）

用途：
1) 本地以 stdio 形式提供 MCP 工具
2) 将工具调用转发到远程 MCP 服务（HTTP 示例）

注意：
- 这是模板，请根据你的远程 MCP 协议进行改造
- 默认假设远程服务提供 HTTP JSON API
"""

import json
import os
import logging
from typing import Any, Dict, Optional

import httpx
from mcp.server.fastmcp import FastMCP

log_level = os.getenv("MCP_LOG_LEVEL", "INFO").upper()
logging.basicConfig(level=log_level)
logging.getLogger().setLevel(log_level)
logging.getLogger("mcp").setLevel(log_level)
logging.getLogger("mcp.server").setLevel(log_level)
if os.getenv("MCP_QUIET", "0") == "1":
    logging.disable(logging.CRITICAL)
    import warnings
    warnings.filterwarnings("ignore")
debug = os.getenv("MCP_DEBUG", "0") == "1"

mcp = FastMCP("remote-mcp-proxy", debug=debug, host="0.0.0.0")

# 远程服务基础配置
REMOTE_BASE_URL = os.getenv("REMOTE_MCP_BASE_URL", "").strip()
REMOTE_API_KEY = os.getenv("REMOTE_MCP_API_KEY", "").strip()

# 远程路径（按需调整）
WEBSEARCH_PATH = os.getenv("REMOTE_MCP_WEBSEARCH_PATH", "/tools/search_web")
NEWS_TRENDS_PATH = os.getenv("REMOTE_MCP_NEWS_TRENDS_PATH", "/tools/get_news_trends")
FILESYSTEM_SAVE_PATH = os.getenv("REMOTE_MCP_FILESYSTEM_SAVE_PATH", "/tools/save_topic")
FILESYSTEM_LIST_PATH = os.getenv("REMOTE_MCP_FILESYSTEM_LIST_PATH", "/tools/list_topics")


def _require_base_url() -> Optional[str]:
    if not REMOTE_BASE_URL:
        return None
    return REMOTE_BASE_URL.rstrip("/")


async def _post(path: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    base_url = _require_base_url()
    if not base_url:
        return {"error": "REMOTE_MCP_BASE_URL 未配置"}

    url = f"{base_url}{path}"
    headers = {}
    if REMOTE_API_KEY:
        headers["Authorization"] = f"Bearer {REMOTE_API_KEY}"

    async with httpx.AsyncClient() as client:
        resp = await client.post(url, json=payload, headers=headers, timeout=30.0)
        resp.raise_for_status()
        return resp.json()


@mcp.tool()
async def search_web(query: str, max_results: int = 5, engine: str = "duckduckgo") -> str:
    """
    代理：WebSearch
    """
    data = await _post(WEBSEARCH_PATH, {"query": query, "max_results": max_results, "engine": engine})
    return json.dumps(data, ensure_ascii=False)


@mcp.tool()
async def get_news_trends(query: str = "", max_results: int = 5, hl: str = "zh-CN", gl: str = "CN") -> str:
    """
    代理：News & Trends
    """
    data = await _post(
        NEWS_TRENDS_PATH,
        {"query": query, "max_results": max_results, "hl": hl, "gl": gl},
    )
    return json.dumps(data, ensure_ascii=False)


@mcp.tool()
async def save_topic(title: str, content: str, tags: Optional[list] = None) -> str:
    """
    代理：保存选题
    """
    data = await _post(
        FILESYSTEM_SAVE_PATH,
        {"title": title, "content": content, "tags": tags or []},
    )
    return json.dumps(data, ensure_ascii=False)


@mcp.tool()
async def list_topics(limit: int = 10) -> str:
    """
    代理：读取选题库
    """
    data = await _post(FILESYSTEM_LIST_PATH, {"limit": limit})
    return json.dumps(data, ensure_ascii=False)


if __name__ == "__main__":
    mcp.run()
