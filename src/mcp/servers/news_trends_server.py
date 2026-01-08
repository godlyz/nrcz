#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Google News & Trends MCP（RSS 免费版）
"""

import json
import logging
import os
from typing import List
from urllib.parse import quote
import xml.etree.ElementTree as ET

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

mcp = FastMCP("news-trends", debug=debug, host="0.0.0.0")


def _build_rss_url(query: str, hl: str, gl: str) -> str:
    ceid = f"{gl}:zh-Hans" if hl.startswith("zh") else f"{gl}:{hl}"
    if query:
        return (
            "https://news.google.com/rss/search?"
            f"q={quote(query)}&hl={hl}&gl={gl}&ceid={ceid}"
        )
    return f"https://news.google.com/rss?hl={hl}&gl={gl}&ceid={ceid}"


def _parse_rss_xml(xml_text: str, max_results: int) -> List[dict]:
    items: List[dict] = []
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return items

    for item in root.findall(".//channel/item")[:max_results]:
        title = item.findtext("title", default="")
        link = item.findtext("link", default="")
        published = item.findtext("pubDate", default="")
        source = item.findtext("source", default="")
        items.append(
            {
                "title": title,
                "link": link,
                "published": published,
                "source": source,
            }
        )
    return items


@mcp.tool()
async def get_news_trends(query: str = "", max_results: int = 5, hl: str = "zh-CN", gl: str = "CN") -> str:
    """
    获取 Google News RSS 热点

    Args:
        query: 搜索关键词（为空则返回热点）
        max_results: 返回条数
        hl: 语言
        gl: 地区
    """
    rss_url = _build_rss_url(query, hl, gl)
    items: List[dict] = []
    try:
        import feedparser  # 延迟导入，兼容 Python 3.13+

        feed = feedparser.parse(rss_url)
        for entry in feed.entries[:max_results]:
            items.append(
                {
                    "title": entry.get("title", ""),
                    "link": entry.get("link", ""),
                    "published": entry.get("published", ""),
                    "source": entry.get("source", {}).get("title", ""),
                }
            )
    except Exception:
        async with httpx.AsyncClient() as client:
            resp = await client.get(rss_url, timeout=20.0)
            resp.raise_for_status()
            items = _parse_rss_xml(resp.text, max_results)
    return json.dumps({"results": items, "rss_url": rss_url}, ensure_ascii=False)


if __name__ == "__main__":
    mcp.run()
