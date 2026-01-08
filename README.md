# 内容创作系统（公众号 + 小红书）

基于 LangGraph 的多角色协作智能体，输出“同题双版本”图文内容：
- 公众号图文：深度结构化文章
- 小红书图文：短段落 + 标签 + 引导语 + 配图提示词
CLI 默认输出 Markdown（内部仍保存结构化 JSON），可用 `--output-format json` 切换为 JSON 输出。

## 功能特性

- 3 角色协作：Planner / Writer / Reviewer
- 双版本输出：公众号图文 + 小红书图文
- MCP 工具接入：Open WebSearch / Google News & Trends / Filesystem
- 记忆持久化：短期（MemorySaver）/长期（SQLite）
- SQLite 持久化：跨进程恢复（`CHECKPOINT_SQLITE_PATH`）
- 混合持久化（Memory + SQLite）：`CHECKPOINT_MODE=hybrid` 或 `MEMORY_MODE=hybrid`
- 多会话线程：`thread_id` 隔离并可复用续写
- 自动摘要：消息超过 6 条触发摘要并压缩上下文
- 断点机制：静态断点（人机协同）+ 动态断点（条件中断）
- 时间旅行：状态历史回放与分叉（基于线程）
- 子图编排：规划子图 + 写作审核子图
- 写作兜底：Writer 异常输出自动生成结构化内容
- 审核兜底：Reviewer 异常输出自动生成默认审核结果
- 审核反馈归档：`nrcz/data/review_feedback.jsonl`（UTC ISO 8601 时间戳）
- 审核反馈 SQLite：与 Checkpointer 同库（表 `review_feedback`，UTC ISO 8601 时间戳）
- 选题反馈 SQLite：与 Checkpointer 同库（表 `topic_feedback`，UTC ISO 8601 时间戳）
- 人机协同：选题确认与审核断点（直连模式 `interrupt_before`，子图模式由子图承载）
- 自动化测试：pytest

## 目录结构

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
│   ├── mcp/
│   └── utils/
├── data/
└── tests/
```

## 环境准备

1) 安装依赖

```bash
cd nrcz
pip install -r requirements.txt
```

2) 配置环境变量

```bash
cp .env.example .env
```

编辑 `.env`，填写 DeepSeek Key，其他项按需修改（以下为默认示例）：

```
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_API_KEY=sk-xxx
DEEPSEEK_MODEL_NAME=deepseek-chat

# SQLite 持久化（默认开启 hybrid）
CHECKPOINT_SQLITE_PATH=./data/checkpoints.db
CHECKPOINT_MODE=hybrid
MEMORY_MODE=
CLEAR_MEMORY_THREAD_IDS=

# 摘要配置
SUMMARY_TRIGGER_COUNT=6
SUMMARY_KEEP_LAST=2

# 子图编排开关
USE_SUBGRAPH=false

# 动态断点
DYNAMIC_BREAKPOINT_ENABLED=false
DYNAMIC_BREAKPOINT_REQUEST_MAX_LEN=120
```

## 运行示例

```bash
python -m src.main --request "请写一篇关于AIGC应用趋势的图文"
```

命令：清理当前线程的 Memory 缓存
```bash
python -m src.main --request "..." --clear-memory
```

命令：指定会话线程（多会话隔离与续写）
```bash
python -m src.main --request "..." --thread-id nrcz-demo-001
```

命令：显式记忆模式（覆盖 .env）
```bash
python -m src.main --request "..." --memory-mode short
```

命令：输出格式切换（默认 markdown）
```bash
python -m src.main --request "..." --output-format markdown
python -m src.main --request "..." --output-format json
```

记忆模式说明：
- short（短期）：仅内存记忆（MemorySaver），进程退出即清空
- long（长期）：SQLite 持久化（SqliteSaver），可跨进程恢复
- hybrid（混合）：内存读写 + SQLite 落盘（优先内存读）

命令：时间旅行（查看历史 / 回放 / 分叉）
```bash
python -m src.main --thread-id nrcz-demo-001 --show-history
python -m src.main --thread-id nrcz-demo-001 --replay-index 0
python -m src.main --thread-id nrcz-demo-001 --fork-index 2 --fork-thread-id nrcz-demo-001-fork
```

动态断点说明：
- 启用 `DYNAMIC_BREAKPOINT_ENABLED=true` 后，当 `user_request` 超过阈值会暂停，并提示“继续/重写/退出”，基于 `interrupt` 机制实现。

执行流程（最终）：
1. Planner 生成 3-5 个候选选题（无有效输出时生成兜底选题）
2. 在 CLI 中输入**选题编号**或**自然语言反馈**（人机协同）
3. Writer 输出公众号 + 小红书双版本
4. Reviewer 审核并给出建议
5. 输入自然语言审核反馈（如“更口语/加案例/更短”），系统回写重写

## 自动化测试

```bash
pytest -q
```

覆盖范围：
- 动态断点（超长请求触发 + CLI 交互处理）
- 静态断点（选题确认 + 审核反馈回环）
- 子图编排节点检查
- 时间旅行（历史 / 回放 / 分叉）
- SQLite 持久化与线程隔离
- 记忆模式覆盖（`--memory-mode`）

测试结果以本地执行为准。

## MCP 服务替换说明（使用已有服务）

默认使用内置 MCP 服务器（`nrcz/src/mcp/servers`）以 stdio 方式启动。  
已有独立 MCP 服务时，在 `.env` 中配置命令覆盖：

```
MCP_WEBSEARCH_CMD="python /path/to/your/websearch_server.py"
MCP_NEWS_TRENDS_CMD="python /path/to/your/news_trends_server.py"
MCP_FILESYSTEM_CMD="python /path/to/your/filesystem_server.py"
```

说明：
- 以上命令会覆盖 `nrcz/src/mcp/tools.py` 的默认启动方式
- 服务为 stdio 形式时直接填写启动命令

## Tavily（扩展接入）

更精准搜索可在 `.env` 中配置：

```
TAVILY_API_KEY=YOUR_KEY
```

当前实现默认使用免费源（DuckDuckGo + Google News RSS）。  
若后续接入 Tavily MCP，可在 `nrcz/src/mcp/servers` 中新增服务并在 `MCP_*_CMD` 覆盖。

## 演示脚本与样例输出

- 演示脚本：`nrcz/docs/demo_script.md`
- 样例输出：`nrcz/docs/sample_output.md`
- 远程 MCP 连接说明：`nrcz/docs/remote_mcp.md`
- 演示视频口播稿：`nrcz/docs/video_voiceover.md`

## 说明

- MCP 工具默认以 stdio 方式临时拉起服务器进程，便于本地演示
- Open WebSearch 使用 DuckDuckGo HTML 免费源，可能受限流影响
- Google News & Trends 使用 RSS，无需 Key
- 若需要更精准搜索可启用 Tavily（在 `.env` 中配置）

## 实现要点

- Checkpointer：Memory / SQLite / Hybrid（`CHECKPOINT_MODE` 或 `MEMORY_MODE`）
- 人机协同：`interrupt_before` + 动态断点（`interrupt`）
- 条件路由：Reviewer 判定通过/修改
