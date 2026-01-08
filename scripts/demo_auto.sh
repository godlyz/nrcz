#!/usr/bin/env bash
set -euo pipefail

# 自动化演示（输入重定向方式）
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if [[ ! -f .env ]]; then
  echo "未找到 .env，请先执行：cp .env.example .env 并填写 Key"
  exit 1
fi

PYTHON_BIN="${PYTHON:-python}"
THREAD_ID="${THREAD_ID:-demo-001}"
OUTPUT_FORMAT="${OUTPUT_FORMAT:-markdown}"

LONG_REQUEST="${LONG_REQUEST:-请写一篇关于AIGC应用趋势的图文，要求覆盖行业背景、关键技术、典型场景、真实案例、落地路径、风险与合规建议、未来三年预测，并给出面向中小企业的行动清单，补充人才与组织变革、数据治理、成本估算、ROI评估方法、实施步骤与里程碑，字数尽量详细一些}"
SHORT_REQUEST="${SHORT_REQUEST:-请给出AIGC应用趋势的几个选题}"
TOPIC_CHOICE="${TOPIC_CHOICE:-1}"
REVIEW_FEEDBACK="${REVIEW_FEEDBACK:-更口语，增加一条真实案例}"

RUN_TIME_TRAVEL="${RUN_TIME_TRAVEL:-1}"
REPLAY_INDEX="${REPLAY_INDEX:-0}"
FORK_INDEX="${FORK_INDEX:-1}"
FORK_THREAD_ID="${FORK_THREAD_ID:-${THREAD_ID}-fork}"

echo ">> 启动主流程（自动输入：动态断点/选题确认/审核回环）"
cat <<EOF | "$PYTHON_BIN" -m src.main --verbose --thread-id "$THREAD_ID" --output-format "$OUTPUT_FORMAT" --request "$LONG_REQUEST"
$SHORT_REQUEST
$TOPIC_CHOICE
$REVIEW_FEEDBACK

EOF

if [[ "$RUN_TIME_TRAVEL" == "1" ]]; then
  echo ">> 时间旅行：历史列表"
  "$PYTHON_BIN" -m src.main --thread-id "$THREAD_ID" --show-history

  echo ">> 时间旅行：回放索引 $REPLAY_INDEX"
  "$PYTHON_BIN" -m src.main --thread-id "$THREAD_ID" --replay-index "$REPLAY_INDEX"

  echo ">> 时间旅行：分叉索引 $FORK_INDEX"
  "$PYTHON_BIN" -m src.main --thread-id "$THREAD_ID" --fork-index "$FORK_INDEX" --fork-thread-id "$FORK_THREAD_ID"
fi
