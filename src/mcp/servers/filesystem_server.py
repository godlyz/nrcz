#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Filesystem MCP（本地选题库）
"""

import json
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import List, Optional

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

mcp = FastMCP("filesystem", debug=debug, host="0.0.0.0")

DATA_PATH = Path(__file__).resolve().parents[3] / "data" / "topics.json"


def _load_topics() -> List[dict]:
    if not DATA_PATH.exists():
        return []
    try:
        return json.loads(DATA_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []


def _save_topics(topics: List[dict]) -> None:
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    DATA_PATH.write_text(json.dumps(topics, ensure_ascii=False, indent=2), encoding="utf-8")


@mcp.tool()
async def save_topic(title: str, content: str, tags: Optional[List[str]] = None) -> str:
    """
    保存选题到本地 JSON

    Args:
        title: 选题标题
        content: 选题摘要或大纲
        tags: 话题标签（可选）
    """
    topics = _load_topics()
    topics.append(
        {
            "title": title,
            "content": content,
            "tags": tags or [],
            "created_at": datetime.utcnow().isoformat(),
        }
    )
    _save_topics(topics)
    return json.dumps({"ok": True, "count": len(topics)}, ensure_ascii=False)


@mcp.tool()
async def list_topics(limit: int = 10) -> str:
    """
    读取本地选题库

    Args:
        limit: 返回条数
    """
    topics = _load_topics()
    return json.dumps({"topics": topics[-limit:]}, ensure_ascii=False)


if __name__ == "__main__":
    mcp.run()
