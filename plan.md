# 内容创作系统（最终实现说明）

> 本文档已与当前代码一致，用于作业提交的“最终版说明”。

---

## 1. 系统概述

系统基于 LangGraph 的多角色协作流程，完成“选题 → 写作 → 审核 → 反馈回环”的完整闭环，并同题输出公众号与小红书双版本图文内容。

## 2. 作业要求对照（最终实现）

| 要求 | 最终实现 |
|------|----------|
| 至少 3 个角色 | Planner / Writer / Reviewer |
| 状态管理 | TypedDict + 显式状态键（含 messages/summary 等） |
| 至少 2 个外部工具 | WebSearch MCP + News Trends MCP + Filesystem MCP |
| 记忆持久化 | Memory / SQLite / Hybrid（可配置） |
| 条件路由 | Reviewer 审核结果 + 反馈回环 |
| 人机协同 | 静态断点（interrupt_before） + 动态断点（interrupt） |
| 同题双版本 | 公众号图文 + 小红书图文 |
| 拓展能力 | 时间旅行（history/replay/fork）与子图编排 |

---

## 3. 架构概览（与代码一致）

```mermaid
graph TB
    subgraph 用户交互层
        U[用户输入需求]
        HF[选题确认/自然语言反馈]
        RF[审核反馈/自然语言反馈]
    end

    subgraph LangGraph 智能体层
        R[Router]
        subgraph Planning 子图
            P[Planner]
            HFN[Human Feedback Node]
        end
        subgraph Writing 子图
            W[Writer]
            RV[Reviewer]
            RFB[Review Feedback Node]
        end
    end

    subgraph MCP 工具层
        S1[WebSearch MCP]
        S2[News & Trends MCP]
        S3[Filesystem MCP]
    end

    subgraph 持久化与日志
        C[Checkpointer: Memory/SQLite/Hybrid]
        T1[(topic_feedback)]
        T2[(review_feedback)]
        LOG[(review_feedback.jsonl)]
    end

    U --> R --> P --> HFN --> W --> RV --> RFB
    RFB -->|通过| O[公众号+小红书双版本输出]
    RFB -->|修改| W

    P --> S1
    P --> S2
    P --> S3
    W --> S1
```

---

## 4. 状态定义（关键字段）

```python
class ContentCreationState(TypedDict):
    user_request: str
    messages: List[BaseMessage]     # 用于摘要压缩
    summary: str
    long_request_approved: bool

    topic_candidates: List[TopicCandidate]
    selected_topic: Optional[TopicCandidate]
    human_feedback: str
    outline: List[str]

    draft_content_wechat: dict
    draft_content_xhs: dict
    reference_sources: List[str]

    review_result: Optional[ReviewResult]
    revision_count: int
    review_feedback: str

    final_article_wechat: Optional[dict]
    final_article_xhs: Optional[dict]

    current_agent: str
    should_continue: bool
```

---

## 5. 工作流与子图

- **默认模式**：单图串联（router → planner → human_feedback → writer → reviewer → review_feedback）。
- **子图模式**（`USE_SUBGRAPH=true`）：  
  - Planning 子图（planner + human_feedback）  
  - Writing 子图（writer + reviewer + review_feedback）

人机协同断点在单图模式由 `interrupt_before` 控制；子图模式则由子图内部断点承担。

---

## 6. 记忆与摘要

- **记忆模式**：
  - short → MemorySaver（进程内）
  - long → SQLite（持久化）
  - hybrid → Memory + SQLite（优先内存读）
- **摘要机制**：当消息数量超过 `SUMMARY_TRIGGER_COUNT`，自动摘要并保留最近 `SUMMARY_KEEP_LAST` 条。
- **多会话隔离**：`thread_id` 区分不同会话。

---

## 7. 断点机制

- **静态断点**：人机协同节点（选题/审核）。
- **动态断点**：当 `user_request` 超过阈值触发 `interrupt`，由 CLI 提示“继续/重写/退出”。

---

## 8. 时间旅行（History/Replay/Fork）

- `--show-history`：查看线程历史  
- `--replay-index`：回放到指定历史点  
- `--fork-index`：从历史点创建新线程分支  

---

## 9. MCP 工具

- **WebSearch MCP**：DuckDuckGo HTML 免费源  
- **News & Trends MCP**：Google News RSS  
- **Filesystem MCP**：本地选题库读写  

远程 MCP 可通过 `.env` 覆盖 `MCP_*_CMD` 接入代理脚本。

---

## 10. 配置项（.env）

```bash
CHECKPOINT_SQLITE_PATH=./data/checkpoints.db
CHECKPOINT_MODE=memory|sqlite|hybrid
MEMORY_MODE=short|long|hybrid

SUMMARY_TRIGGER_COUNT=6
SUMMARY_KEEP_LAST=2

USE_SUBGRAPH=false
DYNAMIC_BREAKPOINT_ENABLED=false
DYNAMIC_BREAKPOINT_REQUEST_MAX_LEN=120
```

---

## 11. 自动化测试

```bash
pytest -q
```

覆盖范围：
- 动态断点（interrupt 触发/跳过）
- 子图编排节点存在性
- 时间旅行（历史/分叉可用）
- 角色逻辑与持久化工具

---

## 12. 交付结构（实际目录）

```
nrcz/
├── README.md
├── requirements.txt
├── .env.example
├── src/
│   ├── main.py
│   ├── config.py
│   ├── agents/
│   ├── graph/
│   │   ├── state.py
│   │   ├── nodes.py
│   │   ├── subgraphs.py
│   │   └── workflow.py
│   ├── mcp/
│   └── utils/
├── data/
├── tests/
└── docs/
```

