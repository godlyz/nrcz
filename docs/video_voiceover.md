# 演示操作流程详细版（非口播）

> 目标：完整演示 **动态断点 / 静态断点 / 子图编排 / 时间旅行 / 记忆持久化 / 同题双版本输出**。  
> 说明：该文档用于**录屏或现场演示操作**，不是口播稿；如需自动化演示，见“自动化演示（可选）”。

---

## 0. 进入项目目录

```bash
cd nrcz
```

---

## 1. 环境准备与配置

1) 安装依赖：
```bash
pip install -r requirements.txt
```

2) 复制并编辑配置：
```bash
cp .env.example .env
```

3) 打开 `.env`，确保以下关键配置存在且值一致（用于保证演示完整性）：
```
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_API_KEY=YOUR_KEY
DEEPSEEK_MODEL_NAME=deepseek-chat

# 记忆：混合持久化（演示 long + short）
MEMORY_MODE=hybrid
CHECKPOINT_SQLITE_PATH=./data/checkpoints.db

# 子图编排：必须开启
USE_SUBGRAPH=true

# 动态断点：必须开启，阈值设为 120
DYNAMIC_BREAKPOINT_ENABLED=true
DYNAMIC_BREAKPOINT_REQUEST_MAX_LEN=120
```

---

## 2. 启动主流程（动态断点 + 选题确认 + 审核回环）

使用固定 `thread_id`，便于后续时间旅行：
```bash
python -m src.main --thread-id demo-001 --output-format markdown --request "请写一篇关于AIGC应用趋势的图文，要求覆盖行业背景、关键技术、典型场景、真实案例、落地路径、风险与合规建议、未来三年预测，并给出面向中小企业的行动清单，补充人才与组织变革、数据治理、成本估算、ROI评估方法、实施步骤与里程碑，字数尽量详细一些"
```
> 若之前已运行过同一 `thread_id`，可能直接沿用历史状态跳过选题确认。为确保“选题确认”步骤可演示，建议使用新线程（如 `demo-002`），或加 `--clear-memory` 清理该线程缓存。
> 默认已静默（仅输出最终 Markdown），但必要的交互提示仍会显示；如需展示全部过程日志与提示，可加 `--verbose`。

### 2.1 动态断点触发（必须演示）
当出现提示：
```
⚠️ 触发动态断点：需求过长
- 当前长度: ...
- 建议上限: 120
请输入新的需求（更短），或输入 c 继续，输入 q 退出：
```
输入更短需求，例如（用于触发选题确认）：
```
请给出AIGC应用趋势的几个选题
```

### 2.2 选题确认（必须演示）
> 若需求写得很明确，系统会自动跳过选题确认并直接进入写作。  
> 为确保“选题确认”可演示，请使用概念型需求（如“请给出 AIGC 应用趋势的几个选题”或在需求里写“给我几个选题”）。

系统输出候选选题后，按提示输入编号（系统会保证至少 3 个候选）：
```
请输入选题编号，或输入自然语言反馈（例如：更偏科普/更偏职场/更短）：
```
输入：
```
1
```

### 2.3 审核反馈回环（必须演示）
> 若需求明确，系统会自动接受审核结果并跳过人工反馈。  
> 为确保“审核反馈回环”可演示，可加 `--interactive-review` 强制开启审核交互。  
> 开启审核交互时，会先展示“当前稿件（用于反馈）”，便于提出修改意见。

当出现审核结果提示：
```
请输入审核反馈（留空表示接受）：
```
输入反馈触发重写：
```
更口语，增加一条真实案例
```
再次出现同一提示时，**直接回车（留空）**接受最终结果。

---

## 3. 输出检查要点（演示时需停留展示）

确认终端中依次出现以下模块：
- `====== 公众号图文（Markdown） ======`（含标题、摘要、分节正文、参考来源）
- `====== 小红书图文（Markdown） ======`（含封面标题、正文、标签、引导语、配图提示词）
- `====== 审核结果（Markdown） ======`（结构/内容/原创评分与建议）

---

## 4. 时间旅行演示（必须演示）

### 4.1 查看历史
```bash
python -m src.main --thread-id demo-001 --show-history
```
观察输出中的索引（`[0]` 为最新）。

### 4.2 回放历史（示例：索引 0）
```bash
python -m src.main --thread-id demo-001 --replay-index 0
```

### 4.3 分叉新线程（示例：索引 1）
```bash
python -m src.main --thread-id demo-001 --fork-index 1 --fork-thread-id demo-001-fork
```
看到提示 `已创建新分支线程` 即完成演示。

---

## 5. 持久化验证（可选，但推荐）

1) 检查 SQLite 是否生成：
```bash
ls data
```
应看到 `checkpoints.db`。

2)（可选）检查审核反馈日志：
- 文件：`data/review_feedback.jsonl`

---

## 6. 自动化演示（可选）

> 目的：减少手动输入，便于录屏“一镜到底”。  
> 注意：若终端/环境对交互有特殊限制，建议用 `expect` 方案。

### 方案 0：内置演示模式（推荐）

```bash
python -m src.main --demo --output-format markdown
```

说明：将自动完成 **动态断点 → 选题确认 → 审核回环 → 时间旅行** 全流程演示，可用 `--thread-id` 指定线程。

### 方案 A：输入重定向脚本（简单、依赖最少）

```bash
bash scripts/demo_auto.sh
```

### 方案 B：expect 脚本（更稳，适合多提示交互）

```bash
expect scripts/demo_expect.sh
```

### 可选环境变量（两种脚本通用）

```bash
# 线程 ID / 输出格式
THREAD_ID=demo-001
OUTPUT_FORMAT=markdown

# 交互输入
LONG_REQUEST="请写一篇关于AIGC应用趋势的图文，要求覆盖行业背景、关键技术、典型场景、真实案例、落地路径、风险与合规建议、未来三年预测，并给出面向中小企业的行动清单，补充人才与组织变革、数据治理、成本估算、ROI评估方法、实施步骤与里程碑，字数尽量详细一些"
SHORT_REQUEST="请写一篇关于AIGC应用趋势的图文"
TOPIC_CHOICE=1
REVIEW_FEEDBACK="更口语，增加一条真实案例"

# 时间旅行
RUN_TIME_TRAVEL=1
REPLAY_INDEX=0
FORK_INDEX=1
FORK_THREAD_ID=demo-001-fork
```

说明：脚本已包含“留空接受审核结果”的输入，无需手动补空行。

---

## 7. 常见问题排查（快速定位）

- 动态断点未触发：确认 `.env` 中 `DYNAMIC_BREAKPOINT_ENABLED=true` 且请求长度超过阈值 `120`。  
- 未出现选题：可能是复用旧线程直接沿用历史状态，建议换 `thread_id` 或加 `--clear-memory`；若确实是规划节点无有效输出，系统会自动补足候选选题（可继续演示）。  
- 审核未触发回环：确保第一次审核反馈**非空**，第二次输入空行接受即可结束。
