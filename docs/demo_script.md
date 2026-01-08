# 演示脚本（3–5 分钟，逐步操作版）

> 目标：完整演示 **动态断点 / 静态断点 / 子图编排 / 时间旅行 / 记忆持久化**，全流程必演示。

---

## 0. 进入项目目录

```bash
cd nrcz
```

---

## 1. 确认依赖已安装

```bash
pip install -r requirements.txt
```

---

## 2. 配置 .env（必须）

1) 无 `.env` 时先复制：
```bash
cp .env.example .env
```

2) 打开 `.env`，按下面内容**确保这些行存在且值一致**：
```
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_API_KEY=YOUR_KEY
DEEPSEEK_MODEL_NAME=deepseek-chat

# 记忆：混合持久化（演示 long + short）
MEMORY_MODE=hybrid
CHECKPOINT_SQLITE_PATH=./data/checkpoints.db

# 摘要阈值（保持默认即可）
SUMMARY_TRIGGER_COUNT=6
SUMMARY_KEEP_LAST=2

# 子图编排：必须开启
USE_SUBGRAPH=true

# 动态断点：必须开启，阈值设为 120
DYNAMIC_BREAKPOINT_ENABLED=true
DYNAMIC_BREAKPOINT_REQUEST_MAX_LEN=120
```

---

## 2.5 一键演示模式（可选）

无需手动输入，自动演示 **动态断点 / 选题确认 / 审核回环 / 时间旅行**：

```bash
python -m src.main --demo --output-format markdown
```

> 可用 `--thread-id` 指定线程；如需自定义短需求/选题编号/审核反馈，可在环境变量中设置（见脚本方案）。

---

## 3. 启动主流程（包含动态断点 + 静态断点）

使用固定线程 ID，便于后续时间旅行：
```bash
python -m src.main --thread-id demo-001 --output-format markdown --request "请写一篇关于AIGC应用趋势的图文，要求覆盖行业背景、关键技术、典型场景、真实案例、落地路径、风险与合规建议、未来三年预测，并给出面向中小企业的行动清单，补充人才与组织变革、数据治理、成本估算、ROI评估方法、实施步骤与里程碑，字数尽量详细一些"
```
> 若之前已运行过同一 `thread_id`，可能直接沿用历史状态跳过选题确认。为确保“选题确认”可演示，建议使用新线程（如 `demo-002`），或加 `--clear-memory` 清理该线程缓存。
> 默认已静默（仅输出最终 Markdown），但必要的交互提示仍会显示；如需展示全部过程日志与提示，可加 `--verbose`。

### 3.1 动态断点触发（必须演示）
当看到提示：
```
⚠️ 触发动态断点：需求过长
请输入新的需求（更短），或输入 c 继续，输入 q 退出：
```
输入更短的需求，例如：
```
请给出AIGC应用趋势的几个选题
```

### 3.2 静态断点：选题确认（必须演示）
> 若需求写得很明确，系统会自动跳过选题确认并直接进入写作。  
> 为确保“选题确认”可演示，请使用概念型需求（如“请给出 AIGC 应用趋势的几个选题”或在需求里写“给我几个选题”）。

系统会输出候选选题，按提示输入一个编号（系统会保证至少 3 个候选），例如：
```
1
```

### 3.3 静态断点：审核反馈回环（必须演示）
> 若需求明确，系统会自动接受审核结果并跳过人工反馈。  
> 为确保“审核反馈回环”可演示，可加 `--interactive-review` 强制开启审核交互。  
> 开启审核交互时，会先展示“当前稿件（用于反馈）”，便于提出修改意见。

当出现审核结果提示：
```
请输入审核反馈（留空表示接受）：
```
输入反馈触发重写，例如：
```
更口语，增加一条真实案例
```
随后再次出现审核结果时，输入空行接受最终输出。

---

## 4. 时间旅行演示（必须演示）

### 4.1 查看历史
```bash
python -m src.main --thread-id demo-001 --show-history
```
将看到历史索引列表（最新为 0）。

### 4.2 回放历史（取索引 0）
```bash
python -m src.main --thread-id demo-001 --replay-index 0
```

### 4.3 分叉新线程（取索引 1）
```bash
python -m src.main --thread-id demo-001 --fork-index 1 --fork-thread-id demo-001-fork
```
此时会创建新分支线程并继续执行。

---

## 5. 收尾总结（口播要点）

- 已演示动态断点（`interrupt`）与静态断点（`interrupt_before`）
- 已演示子图编排（`USE_SUBGRAPH=true`）
- 已演示时间旅行（history / replay / fork）
- 记忆持久化为 Hybrid（Memory + SQLite）
- 同题双版本输出（公众号 + 小红书，Markdown 渲染）
