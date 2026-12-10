---
source: ai_new/modules/agent_common/react/__init__.py
hash: 418c6eece92381d8000eab27f2b9814c2402de2b7eaf65f9939f97397ac0f7ab
symbols:
- _msg_tpl
- setup
- _tool_threshold
- _cfg_int
- _fill
- _argv_head
- _fold_turn
- _logs_paths
- _stage_parsed
- _blocked_parsed
- _auto_summary
- _cfg_list
- _git_run
- _git_root
- _git_branch
- _git_snapshot
- _ensure_stage_baseline
- _stage_workspace_evidence
- _exec_tool
- _rel_path
- _stash_tool_output
- _archive_wire
- _checkpoint
- _need_messages
- _route_run
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:22'
---

# __init__.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：docs/design/agent_common-react.md

## 概览

ReAct 模块：只提供消息/工具形状的纯计算。循环在 react-run 需求里。

## 符号

### `_msg_tpl`（function）— 源码第 9 行
- 职责: 消息模板表：react 模块自己的 data，读不到就退化成空。
- 位置: `ai_new/modules/agent_common/react/__init__.py:9`

### `setup`（function）— 源码第 16 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/react/__init__.py:16`

### `_tool_threshold`（function）— 源码第 38 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/react/__init__.py:38`

### `_cfg_int`（function）— 源码第 46 行
- 职责: 读整型配置；缺省或坏值给显式默认，避免把 0 当“开启”。
- 位置: `ai_new/modules/agent_common/react/__init__.py:46`

### `_fill`（function）— 源码第 55 行
- 职责: 消息模板填参：坏模板退回原文，不把整轮对话打成失败。
- 位置: `ai_new/modules/agent_common/react/__init__.py:55`

### `_argv_head`（function）— 源码第 66 行
- 职责: 工具参数里的 argv 头：只认字符串数组，字符串不当命令看。
- 位置: `ai_new/modules/agent_common/react/__init__.py:66`

### `_fold_turn`（function）— 源码第 77 行
- 职责: 让同一个 LLM 压缩轮内旧工具往返：只喂非 system 内容，产出接续状态摘要。
- 位置: `ai_new/modules/agent_common/react/__init__.py:77`

### `_logs_paths`（function）— 源码第 107 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/react/__init__.py:107`

### `_stage_parsed`（function）— 源码第 112 行
- 职责: 识别阶段迁移调用：单独一条 stage_transition 才有效；其它组合一律回错给模型自修。
- 位置: `ai_new/modules/agent_common/react/__init__.py:112`

### `_blocked_parsed`（function）— 源码第 137 行
- 职责: 识别 report_blocked 调用：单独一条才有效；证据核验在主循环按失败账本做。
- 位置: `ai_new/modules/agent_common/react/__init__.py:137`

### `_auto_summary`（function）— 源码第 159 行
- 职责: 没有模型摘要时由运行时收口：保留上一段摘要，再拼本轮正文尾部。
- 位置: `ai_new/modules/agent_common/react/__init__.py:159`

### `_cfg_list`（function）— 源码第 167 行
- 职责: 配置里的字符串列表；没配或类型不对给空表，由调用方决定空表的含义。
- 位置: `ai_new/modules/agent_common/react/__init__.py:167`

### `_git_run`（function）— 源码第 173 行
- 职责: 在项目根跑一条只读 git 命令，回输出文本；失败、被截断都回 None。
- 位置: `ai_new/modules/agent_common/react/__init__.py:173`

### `_git_root`（function）— 源码第 186 行
- 职责: 会话项目的仓库根；没有项目根回空串（各取证点据此判“取不到”）。
- 位置: `ai_new/modules/agent_common/react/__init__.py:186`

### `_git_branch`（function）— 源码第 202 行
- 职责: 仓库当前工作分支；取不到回空串。分支证据只认这个真实状态。
- 位置: `ai_new/modules/agent_common/react/__init__.py:202`

### `_git_snapshot`（function）— 源码第 214 行
- 职责: 会话项目工作区的 git 快照：状态项 + 变更文件的内容指纹；取不到回 None。
- 位置: `ai_new/modules/agent_common/react/__init__.py:214`

### `_ensure_stage_baseline`（function）— 源码第 241 行
- 职责: 每轮开始、动作发生前，给当前阶段留一份工作区快照（换阶段才重取）。
- 位置: `ai_new/modules/agent_common/react/__init__.py:241`

### `_stage_workspace_evidence`（function）— 源码第 259 行
- 职责: 只读阶段的工作区变更证据：现状减去阶段快照，再去掉运行数据目录。
- 位置: `ai_new/modules/agent_common/react/__init__.py:259`

### `_exec_tool`（function）— 源码第 282 行
- 职责: 单条工具执行：注册表命中直跑；占位需求回退；工具报错归一成观察结果，不掀翻整轮。
- 位置: `ai_new/modules/agent_common/react/__init__.py:282`

### `_rel_path`（function）— 源码第 334 行
- 职责: 路径模板填参：值为空的段整段去掉（未归属项目时不会拼出 projects//tickets/…）。
- 位置: `ai_new/modules/agent_common/react/__init__.py:334`

### `_stash_tool_output`（function）— 源码第 353 行
- 职责: 工具输出分级：超限先落 ticket 层日志，回路径与读取提示；落盘失败兜底全文回填。
- 位置: `ai_new/modules/agent_common/react/__init__.py:353`

### `_archive_wire`（function）— 源码第 385 行
- 职责: 报文只留指针；原文编码成行交给需求层随本轮旁路文件落盘，能力本身不写盘。
- 位置: `ai_new/modules/agent_common/react/__init__.py:385`

### `_checkpoint`（function）— 源码第 397 行
- 职责: 轮内中间落盘：把当前累积消息/摘要/步数写回会话记录。失败不掀翻 ReAct 循环。
- 位置: `ai_new/modules/agent_common/react/__init__.py:397`

### `_need_messages`（function）— 源码第 426 行
- 职责: messages 必须是 [{role, content}] 形状；塞字符串/对象就地拒，不进模型协议层。
- 位置: `ai_new/modules/agent_common/react/__init__.py:426`

### `_route_run`（function）— 源码第 436 行
- 职责: ReAct 闭环：轮次循环、终止判断、工具回填都在能力内部，需求树只留一次调用。
- 位置: `ai_new/modules/agent_common/react/__init__.py:436`
