#!/usr/bin/expect -f
set timeout -1

if {![file exists ".env"]} {
  puts "未找到 .env，请先执行：cp .env.example .env 并填写 Key"
  exit 1
}

set python_bin "python"
if {[info exists env(PYTHON)] && $env(PYTHON) != ""} {
  set python_bin $env(PYTHON)
}

set thread_id "demo-001"
if {[info exists env(THREAD_ID)] && $env(THREAD_ID) != ""} {
  set thread_id $env(THREAD_ID)
}

set output_format "markdown"
if {[info exists env(OUTPUT_FORMAT)] && $env(OUTPUT_FORMAT) != ""} {
  set output_format $env(OUTPUT_FORMAT)
}

set long_request {请写一篇关于AIGC应用趋势的图文，要求覆盖行业背景、关键技术、典型场景、真实案例、落地路径、风险与合规建议、未来三年预测，并给出面向中小企业的行动清单，补充人才与组织变革、数据治理、成本估算、ROI评估方法、实施步骤与里程碑，字数尽量详细一些}
if {[info exists env(LONG_REQUEST)] && $env(LONG_REQUEST) != ""} {
  set long_request $env(LONG_REQUEST)
}

set short_request {请给出AIGC应用趋势的几个选题}
if {[info exists env(SHORT_REQUEST)] && $env(SHORT_REQUEST) != ""} {
  set short_request $env(SHORT_REQUEST)
}

set topic_choice "1"
if {[info exists env(TOPIC_CHOICE)] && $env(TOPIC_CHOICE) != ""} {
  set topic_choice $env(TOPIC_CHOICE)
}

set review_feedback {更口语，增加一条真实案例}
if {[info exists env(REVIEW_FEEDBACK)] && $env(REVIEW_FEEDBACK) != ""} {
  set review_feedback $env(REVIEW_FEEDBACK)
}

set run_time_travel 1
if {[info exists env(RUN_TIME_TRAVEL)] && $env(RUN_TIME_TRAVEL) != ""} {
  if {[string equal $env(RUN_TIME_TRAVEL) "0"]} {
    set run_time_travel 0
  } else {
    set run_time_travel 1
  }
}

set replay_index "0"
if {[info exists env(REPLAY_INDEX)] && $env(REPLAY_INDEX) != ""} {
  set replay_index $env(REPLAY_INDEX)
}

set fork_index "1"
if {[info exists env(FORK_INDEX)] && $env(FORK_INDEX) != ""} {
  set fork_index $env(FORK_INDEX)
}

set fork_thread_id "${thread_id}-fork"
if {[info exists env(FORK_THREAD_ID)] && $env(FORK_THREAD_ID) != ""} {
  set fork_thread_id $env(FORK_THREAD_ID)
}

puts ">> 启动主流程（expect 自动输入）"
set cmd [list $python_bin -m src.main --verbose --thread-id $thread_id --output-format $output_format --request $long_request]
eval spawn $cmd

expect "请输入新的需求（更短），或输入 c 继续，输入 q 退出："
send -- "$short_request\r"

expect "请输入选题编号，或输入自然语言反馈"
send -- "$topic_choice\r"

expect "请输入审核反馈（留空表示接受）："
send -- "$review_feedback\r"

expect "请输入审核反馈（留空表示接受）："
send -- "\r"

expect eof

if {$run_time_travel == 1} {
  puts ">> 时间旅行：历史列表"
  exec $python_bin -m src.main --verbose --thread-id $thread_id --show-history

  puts ">> 时间旅行：回放索引 $replay_index"
  exec $python_bin -m src.main --verbose --thread-id $thread_id --replay-index $replay_index

  puts ">> 时间旅行：分叉索引 $fork_index"
  exec $python_bin -m src.main --verbose --thread-id $thread_id --fork-index $fork_index --fork-thread-id $fork_thread_id
}
