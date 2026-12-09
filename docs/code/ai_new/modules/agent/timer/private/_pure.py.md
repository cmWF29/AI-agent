---
source: ai_new/modules/agent/timer/private/_pure.py
hash: 042a2955b61bdce41b22d0b4e4838b0cc567f56125af8f4f212986cb2e58e129
symbols:
- normalize_caller
- mergeitems
- idem_signature
- validate_shape
- validate_spec
- quota_check
- authorize
- filter_scope
- due_select
- run_record
- last_run_view
- view_row
- view_rows
- project_groups
- index_stats
- progress_sig
- budget_step
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:21'
---

# _pure.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent-timer.md 尚未写，按 docs/design/README.md 模板补）

## 概览

定时器纯函数：规格校验、配额、幂等键、槽位挑选、审计条目与视图成形。

## 符号

### `normalize_caller`（function）— 源码第 12 行
- 职责: 调用方上下文归一：缺省按项目作用域；scope 不由模型随意抬到 global。
- 位置: `ai_new/modules/agent/timer/private/_pure.py:12`

### `mergeitems`（function）— 源码第 29 行
- 职责: 台账合并：同 id 以本批为准，新 id 追加，drop 里的 id 删除，其余保留。
- 位置: `ai_new/modules/agent/timer/private/_pure.py:29`

### `idem_signature`（function）— 源码第 52 行
- 职责: 幂等键原始串：项目|标题|类型|表达式|时区|动作|工单|岗位。
- 位置: `ai_new/modules/agent/timer/private/_pure.py:52`

### `validate_shape`（function）— 源码第 61 行
- 职责: 必填与枚举形状校验；表达式/时区/间隔的时刻校验归 clock.schedule_next。
- 位置: `ai_new/modules/agent/timer/private/_pure.py:61`

### `validate_spec`（function）— 源码第 76 行
- 职责: 规格校验收口：形状 + clock 推算结果 → next_at 或错误码。
- 位置: `ai_new/modules/agent/timer/private/_pure.py:76`

### `quota_check`（function）— 源码第 90 行
- 职责: 项目内配额：在档定时器数 ≥ 上限 → quota_exceeded。
- 位置: `ai_new/modules/agent/timer/private/_pure.py:90`

### `authorize`（function）— 源码第 99 行
- 职责: 作用域裁决：project 管本项目；ticket 再加工单相等；global 放行跨项目。
- 位置: `ai_new/modules/agent/timer/private/_pure.py:99`

### `filter_scope`（function）— 源码第 119 行
- 职责: 按作用域过滤可见记录：global 全量，project/ticket 各自收口。
- 位置: `ai_new/modules/agent/timer/private/_pure.py:119`

### `due_select`（function）— 源码第 129 行
- 职责: 挑出未执行过的到期槽位，受 max_catchup 上限截断；同槽位重复 tick 不重复触发。
- 位置: `ai_new/modules/agent/timer/private/_pure.py:129`

### `run_record`（function）— 源码第 138 行
- 职责: 执行审计条目：成功/失败都留痕；失败保留槽位待重试，attempt 累加回退。
- 位置: `ai_new/modules/agent/timer/private/_pure.py:138`

### `last_run_view`（function）— 源码第 153 行
- 职责: 最近一次结果视图形状：at/ok/detail/attempt。
- 位置: `ai_new/modules/agent/timer/private/_pure.py:153`

### `view_row`（function）— 源码第 164 行
- 职责: 列表给 UI 的字段（契约 §10.2）。
- 位置: `ai_new/modules/agent/timer/private/_pure.py:164`

### `view_rows`（function）— 源码第 185 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/timer/private/_pure.py:185`

### `project_groups`（function）— 源码第 189 行
- 职责: 按项目分组的调度概览：项目是定时器的作用域，不是表格里一列就完事。
- 位置: `ai_new/modules/agent/timer/private/_pure.py:189`

### `index_stats`（function）— 源码第 207 行
- 职责: 聚合统计：活动/暂停/本日触发。
- 位置: `ai_new/modules/agent/timer/private/_pure.py:207`

### `progress_sig`（function）— 源码第 221 行
- 职责: 跟踪目标进展签名：目标会话的岗位状态、阶段、清单/动作/产出计数与消息条数集合。
- 位置: `ai_new/modules/agent/timer/private/_pure.py:221`

### `budget_step`（function）— 源码第 242 行
- 职责: 进展预算：同签名记闲置，有进展清零；连续闲置超阈值自动暂停（idle_budget）。
- 位置: `ai_new/modules/agent/timer/private/_pure.py:242`
