#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Open WebSearch MCP（简化版）
使用 DuckDuckGo HTML 结果页进行免费搜索（无 Key）。
"""

import json
import logging
import os
import re
from typing import List
from urllib.parse import quote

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

mcp = FastMCP("open-websearch", debug=debug, host="0.0.0.0")


def _parse_ddg_html(html: str, max_results: int) -> List[dict]:
    titles = re.findall(r'class="result__a".*?href="(.*?)".*?>(.*?)</a>', html, re.S)
    snippets = re.findall(r'class="result__snippet".*?>(.*?)</a>', html, re.S)

    results = []
    for idx, item in enumerate(titles[:max_results]):
        url, title = item
        title = re.sub(r"<.*?>", "", title).strip()
        snippet = ""
        if idx < len(snippets):
            snippet = re.sub(r"<.*?>", "", snippets[idx]).strip()
        results.append({"title": title, "url": url, "snippet": snippet})
    return results


@mcp.tool()
async def search_web(query: str, max_results: int = 5, engine: str = "duckduckgo") -> str:
    """
    网络搜索（免费源）

    Args:
        query: 搜索关键词
        max_results: 返回条数（默认 5）
        engine: 搜索引擎（目前仅支持 duckduckgo）
    """
    if engine != "duckduckgo":
        return json.dumps({"results": [], "error": "暂仅支持 duckduckgo"}, ensure_ascii=False)

    url = f"https://duckduckgo.com/html/?q={quote(query)}"
    async with httpx.AsyncClient(follow_redirects=True) as client:
        resp = await client.get(url, timeout=20.0)
        if resp.status_code != 200:
            return json.dumps({"results": [], "error": f"http_status:{resp.status_code}"}, ensure_ascii=False)
        results = _parse_ddg_html(resp.text, max_results=max_results)

    return json.dumps({"results": results}, ensure_ascii=False)


if __name__ == "__main__":
    mcp.run()
