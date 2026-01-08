from __future__ import annotations

import json
import os
import shlex
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from .client import call_mcp_tool


SERVER_DIR = Path(__file__).resolve().parent / "servers"

def _load_cmd_from_env(env_key: str, fallback: List[str]) -> List[str]:
    raw = os.getenv(env_key, "").strip()
    if not raw:
        return fallback
    return shlex.split(raw)


SERVER_COMMANDS = {
    "websearch": _load_cmd_from_env(
        "MCP_WEBSEARCH_CMD",
        [sys.executable, str(SERVER_DIR / "websearch_server.py")],
    ),
    "news_trends": _load_cmd_from_env(
        "MCP_NEWS_TRENDS_CMD",
        [sys.executable, str(SERVER_DIR / "news_trends_server.py")],
    ),
    "filesystem": _load_cmd_from_env(
        "MCP_FILESYSTEM_CMD",
        [sys.executable, str(SERVER_DIR / "filesystem_server.py")],
    ),
}


async def search_web(query: str, max_results: int = 5) -> List[Dict[str, Any]]:
    raw = await call_mcp_tool(
        SERVER_COMMANDS["websearch"],
        "search_web",
        {"query": query, "max_results": max_results},
    )
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return []
    return data.get("results", [])


async def get_news_trends(query: str = "", max_results: int = 5) -> List[Dict[str, Any]]:
    raw = await call_mcp_tool(
        SERVER_COMMANDS["news_trends"],
        "get_news_trends",
        {"query": query, "max_results": max_results},
    )
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return []
    return data.get("results", [])


async def save_topic(title: str, content: str, tags: Optional[List[str]] = None) -> bool:
    raw = await call_mcp_tool(
        SERVER_COMMANDS["filesystem"],
        "save_topic",
        {"title": title, "content": content, "tags": tags or []},
    )
    if not raw:
        return False
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return False
    return bool(data.get("ok"))


async def list_topics(limit: int = 10) -> List[Dict[str, Any]]:
    raw = await call_mcp_tool(
        SERVER_COMMANDS["filesystem"],
        "list_topics",
        {"limit": limit},
    )
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return []
    return data.get("topics", [])
