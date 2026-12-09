---
source: ai_new/modules/agent/secretary/private/_pure.py
hash: 7b8dc433f7b9b4ebf1801cf45df23fe61b8064dc5b7fe4187ac254c5c0fd8956
symbols:
- empty_state
- _find
- enqueue
- last_batch_no
- claim_batch
- merge
- to_brief
- title
- mark_merged
- mark_failed
- discard
- queue_view
- status_machine
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:20'
---

# _pure.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent-secretary.md 尚未写，按 docs/design/README.md 模板补）

## 概览

项目秘书纯函数：队列成形、批量认领、后发优先合并、回填与失败回滚。

## 符号

### `empty_state`（function）— 源码第 23 行
- 职责: 新建一份空队列状态；路由层在读不到档案时用，纯函数不自带默认数据。
- 位置: `ai_new/modules/agent/secretary/private/_pure.py:23`

### `_find`（function）— 源码第 28 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/secretary/private/_pure.py:28`

### `enqueue`（function）— 源码第 35 行
- 职责: 入队（幂等）：同一 (project, msg_id) 重复投递回原条目，不新建、不二次建单。
- 位置: `ai_new/modules/agent/secretary/private/_pure.py:35`

### `last_batch_no`（function）— 源码第 71 行
- 职责: 已有批次里的最大编号：进程重启后序号从这里续，不能从 0 重来。
- 位置: `ai_new/modules/agent/secretary/private/_pure.py:71`

### `claim_batch`（function）— 源码第 81 行
- 职责: 原子取整批：全部 pending -> processing，挂同一个 batch_id。
- 位置: `ai_new/modules/agent/secretary/private/_pure.py:81`

### `merge`（function）— 源码第 113 行
- 职责: 后发优先合并：按 at 升序逐条覆盖，同字段后发的非空值覆盖前面的；逐字段留来源 msg_id。
- 位置: `ai_new/modules/agent/secretary/private/_pure.py:113`

### `to_brief`（function）— 源码第 142 行
- 职责: 成形需求结构化 brief：合并结果 + 原文兜底；goal 缺省取最后一条活跃消息原文。
- 位置: `ai_new/modules/agent/secretary/private/_pure.py:142`

### `title`（function）— 源码第 164 行
- 职责: 建单标题：取首行、折叠空白、按字符上限截断；goal 原文不在这里裁剪。
- 位置: `ai_new/modules/agent/secretary/private/_pure.py:164`

### `mark_merged`（function）— 源码第 182 行
- 职责: 建单成功回填：批次条目 -> merged，记工单号与并入时间；批次记录挂工单。
- 位置: `ai_new/modules/agent/secretary/private/_pure.py:182`

### `mark_failed`（function）— 源码第 200 行
- 职责: 失败回滚：批次内 processing 条目全部回 pending，attempts+1、last_error 写入；
- 位置: `ai_new/modules/agent/secretary/private/_pure.py:200`

### `discard`（function）— 源码第 220 行
- 职责: 撤回一条：pending/processing -> discarded；终态不许翻回。
- 位置: `ai_new/modules/agent/secretary/private/_pure.py:220`

### `queue_view`（function）— 源码第 234 行
- 职责: 视图数据：counts / rows / batches。纯展示成形，文案标签由视图词表映射。
- 位置: `ai_new/modules/agent/secretary/private/_pure.py:234`

### `status_machine`（function）— 源码第 294 行
- 职责: 队列状态机：回包状态枚举、合法迁移；带 entry 时附它当前状态与可去状态。
- 位置: `ai_new/modules/agent/secretary/private/_pure.py:294`
