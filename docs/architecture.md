# 架构设计（内容创作系统）

## 架构图（Mermaid）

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
        S1[Open WebSearch MCP]
        S2[Google News & Trends MCP]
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

    P --> C
    W --> C
    RV --> C

    HF --> HFN
    HF --> T1
    RF --> T2
    RF --> LOG
```

## 流程图（Mermaid）

```mermaid
flowchart LR
    Start([开始]) --> Planner[Planner 生成选题]
    Planner --> HumanFeedback[人机协同: 选题反馈]
    HumanFeedback -->|选择编号| Writer[Writer 写作双版本]
    HumanFeedback -->|自然语言反馈| Planner
    Writer --> Reviewer[Reviewer 审核]
    Reviewer --> ReviewFeedback[人机协同: 审核反馈]
    ReviewFeedback -->|接受| End([结束/输出])
    ReviewFeedback -->|自然语言反馈| Writer
```

## 组件说明

- **CLI 交互层（src/main.py）**  
  负责用户输入、选题确认、审核反馈、输出格式渲染（Markdown/JSON）与日志落库。

- **LangGraph 工作流层（src/graph/**）  
  `workflow.py` 组装图；`nodes.py` 组织节点；`state.py` 定义状态。

- **智能体角色层（src/agents/**）  
  Planner/Writer/Reviewer 三角色协作，内部产出结构化 JSON，CLI 支持 Markdown/JSON 输出渲染。

- **MCP 工具层（src/mcp/**）  
  内置 MCP Server（WebSearch/News/Filesystem）+ stdio 客户端适配。

- **持久化层（Checkpointer + 日志）**  
  Checkpointer 支持 Memory/SQLite/Hybrid；  
  审核反馈 JSONL + SQLite；选题反馈写 SQLite。

## 模块依赖

- `src/main.py` → `src/config.py` → LLM  
- `src/main.py` → `src/graph/workflow.py`  
- `src/graph/workflow.py` → `src/graph/nodes.py` + `src/graph/checkpointer.py`  
- `src/graph/nodes.py` → `src/agents/*`  
- `src/agents/*` → `src/utils/prompts.py` + `src/utils/json_utils.py`  
- `src/agents/*` → `src/mcp/tools.py` → `src/mcp/client.py` → `src/mcp/servers/*`  
- `src/utils/audit_log.py` → `data/review_feedback.jsonl` + `CHECKPOINT_SQLITE_PATH`

## 数据流说明

1) `user_request` 进入 Planner  
2) Planner 调用 MCP 工具，生成 `topic_candidates`  
3) 人机协同：  
   - 输入编号 → `selected_topic`  
   - 自然语言反馈 → 写入 `topic_feedback`（SQLite）并回到 Planner  
4) Writer 生成双版本草稿（公众号 / 小红书）  
5) Reviewer 审核，产出 `review_result`  
6) 人机协同：  
   - 输入审核反馈 → 记入 JSONL + SQLite（UTC ISO 8601 时间戳），再回写 Writer  
   - 留空表示接受 → 输出最终内容  
7) CLI 输出：  
   - 内部 JSON → Markdown/JSON 渲染（不改变持久化结构）  
8) Checkpointer 保存每步状态（Memory/SQLite/Hybrid）

## 异常与约束（当前实现）

- **审核反馈落库**：JSONL + SQLite（同库）  
- **选题反馈落库**：SQLite（同库）  
- **循环上限**：`revision_count` 最多 3 次  
- **混合持久化**：Memory + SQLite（可清理指定线程）  
- **断点机制**：静态断点（`interrupt_before`）+ 动态断点（`interrupt` 触发）  
- **时间旅行**：`get_state_history` 支持回放/分叉  
- **子图编排**：规划子图 + 写作审核子图  
- **兜底选题**：Planner 无有效输出时基于需求生成兜底选题继续流程  
- **写作兜底**：Writer 输出异常时自动生成结构化内容  
- **审核兜底**：Reviewer 输出异常时自动生成默认审核结果  

## 实现要点

- Checkpointer：Memory / SQLite / Hybrid（跨进程恢复）  
- `interrupt_before=['human_feedback', 'review_feedback']` 人机协同（子图模式下由子图承载）  
- 条件路由 + 回环（Reviewer 决策）  
- 动态断点：基于 `interrupt` 触发并可人工修正后继续  
- 时间旅行：历史状态回放与分支执行  
