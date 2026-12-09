---
source: ai_new/modules/agent/sessions/private/_run_pure.py
hash: ce04fef5bda3ed157ab2a081c914856cd3179c42e8422dd7e549f28debcc1daf
symbols:
- blockmark
- appendmsg
- _tail_text
- _tail_sig
- _auto_signature
- _auto_step
- _stalled_text
- _retrospect_enabled
- _sig
- _merge_tail
- _with_later
- bind_check
- mark
- bind_sync
- _msg_id
- _merge_latest
- _msg_sig
- _trim_wires
- wire_bundle
- wire_layout
- wire_prune_p
- _role_state
- finish
- resume_plan
- stuck_plan
- reply
- statsp
- _reuse_rank
- _reuse_order
- reuse_target
- active_same_role
- waitingp
- _evidence_text
- evidence_plan
- flow_plan
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:20'
---

# _run_pure.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：docs/design/agent-sessions.md

## 概览

会话运行相关的纯函数：追加消息、改状态、收尾、状态计数。

## 符号

### `blockmark`（function）— 源码第 27 行
- 职责: 给会话打/清人工冻结锁：锁内重算用，只动 meta.blocked 与 updated。
- 位置: `ai_new/modules/agent/sessions/private/_run_pure.py:27`

### `appendmsg`（function）— 源码第 51 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/sessions/private/_run_pure.py:51`

### `_tail_text`（function）— 源码第 94 行
- 职责: 末条模型正文：进度指纹的原料。
- 位置: `ai_new/modules/agent/sessions/private/_run_pure.py:94`

### `_tail_sig`（function）— 源码第 106 行
- 职责: 末条正文指纹成形：长度 + 摘要片段。
- 位置: `ai_new/modules/agent/sessions/private/_run_pure.py:106`

### `_auto_signature`（function）— 源码第 114 行
- 职责: 自动推进的进度签名：阶段、清单勾选与真实动作证据都算进展。
- 位置: `ai_new/modules/agent/sessions/private/_run_pure.py:114`

### `_auto_step`（function）— 源码第 130 行
- 职责: 累计本阶段自动轮次与连续无进展次数；换阶段即清零。
- 位置: `ai_new/modules/agent/sessions/private/_run_pure.py:130`

### `_stalled_text`（function）— 源码第 140 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/sessions/private/_run_pure.py:140`

### `_retrospect_enabled`（function）— 源码第 150 行
- 职责: 复盘开关：工单级标记优先；工单未显式设置时回退全局默认。兜底判定在纯函数内。
- 位置: `ai_new/modules/agent/sessions/private/_run_pure.py:150`

### `_sig`（function）— 源码第 158 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/sessions/private/_run_pure.py:158`

### `_merge_tail`（function）— 源码第 163 行
- 职责: 快照尾部有、本轮消息里丢了的条目按原位补回；公共前缀之前的压缩结果不动。
- 位置: `ai_new/modules/agent/sessions/private/_run_pure.py:163`

### `_with_later`（function）— 源码第 178 行
- 职责: 盘上比快照多出来的尾部消息：本会话跑着的时候人插进来的发言，必须接着带上。
- 位置: `ai_new/modules/agent/sessions/private/_run_pure.py:178`

### `bind_check`（function）— 源码第 186 行
- 职责: 会话项目绑定核验：项目归属以工单为单一真相源，会话只是副本。
- 位置: `ai_new/modules/agent/sessions/private/_run_pure.py:186`

### `mark`（function）— 源码第 203 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/sessions/private/_run_pure.py:203`

### `bind_sync`（function）— 源码第 233 行
- 职责: 挂接/复用时同步项目绑定（T-20261207-0002）：项目归属只信工单，副本随写入归一。
- 位置: `ai_new/modules/agent/sessions/private/_run_pure.py:233`

### `_msg_id`（function）— 源码第 252 行
- 职责: 消息身份优先用显式 id；缺 id 的旧条目退回内容签名，保证老存档也能合并。
- 位置: `ai_new/modules/agent/sessions/private/_run_pure.py:252`

### `_merge_latest`（function）— 源码第 257 行
- 职责: 收尾写盘前的读-改-写合并：以本轮快照为主序，把盘上最新存档里
- 位置: `ai_new/modules/agent/sessions/private/_run_pure.py:257`

### `_msg_sig`（function）— 源码第 312 行
- 职责: 消息身份：检查点会在运行中把本轮消息写回 latest，收尾时不能把同一批再拼一遍。
- 位置: `ai_new/modules/agent/sessions/private/_run_pure.py:312`

### `_trim_wires`（function）— 源码第 320 行
- 职责: 归档瘦身：只留最近 N 条带完整上游报文的回合，旧回合保留正文与工具回执。
- 位置: `ai_new/modules/agent/sessions/private/_run_pure.py:320`

### `wire_bundle`（function）— 源码第 342 行
- 职责: 旁路报文文件路径与正文：本轮没有报文时也给出可写空文件，避免空路径掀翻收尾。
- 位置: `ai_new/modules/agent/sessions/private/_run_pure.py:342`

### `wire_layout`（function）— 源码第 349 行
- 职责: 会话旁路报文的目录布局：glob 的 root 与删除路径前缀。
- 位置: `ai_new/modules/agent/sessions/private/_run_pure.py:349`

### `wire_prune_p`（function）— 源码第 358 行
- 职责: 旁路报文文件的保留裁决：按文件名（时间戳定长前缀，字典序即时间序）只留最近 keep 份。
- 位置: `ai_new/modules/agent/sessions/private/_run_pure.py:358`

### `_role_state`（function）— 源码第 390 行
- 职责: 系统裁决角色状态：completed / blocked / failed / working。
- 位置: `ai_new/modules/agent/sessions/private/_run_pure.py:390`

### `finish`（function）— 源码第 426 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/sessions/private/_run_pure.py:426`

### `resume_plan`（function）— 源码第 572 行
- 职责: 启动/周期回收：没干完的会话一律自动续跑，不设人工确认门槛。
- 位置: `ai_new/modules/agent/sessions/private/_run_pure.py:572`

### `stuck_plan`（function）— 源码第 637 行
- 职责: 运行期自愈扫描：把卡在 running 但已无在途任务、或停滞超阈值的会话复位 idle。
- 位置: `ai_new/modules/agent/sessions/private/_run_pure.py:637`

### `reply`（function）— 源码第 673 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/sessions/private/_run_pure.py:673`

### `statsp`（function）— 源码第 681 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/sessions/private/_run_pure.py:681`

### `_reuse_rank`（function）— 源码第 700 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/sessions/private/_run_pure.py:700`

### `_reuse_order`（function）— 源码第 709 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/sessions/private/_run_pure.py:709`

### `reuse_target`（function）— 源码第 722 行
- 职责: 复用目标：同 ticket、同 role、未 gone 的会话里做确定性选择。
- 位置: `ai_new/modules/agent/sessions/private/_run_pure.py:722`

### `active_same_role`（function）— 源码第 745 行
- 职责: 同工单同岗在途查重：筛出同 ticket、同 role 且状态在途的已有会话。
- 位置: `ai_new/modules/agent/sessions/private/_run_pure.py:745`

### `waitingp`（function）— 源码第 763 行
- 职责: 判断本轮是否停在等待用户输入：末次 assistant 纯文本收尾，且自上一条用户消息
- 位置: `ai_new/modules/agent/sessions/private/_run_pure.py:763`

### `_evidence_text`（function）— 源码第 798 行
- 职责: 从真实会话消息生成工单证据件；机器生成，不靠角色手写空文件。
- 位置: `ai_new/modules/agent/sessions/private/_run_pure.py:798`

### `evidence_plan`（function）— 源码第 842 行
- 职责: 工单证据效果：只对开发/QA 角色生成，PM 与普通会话不落。
- 位置: `ai_new/modules/agent/sessions/private/_run_pure.py:842`

### `flow_plan`（function）— 源码第 847 行
- 职责: 一轮收尾后的闭环动作清单：三态判定已在 library.review，这里只翻译成 effects。
- 位置: `ai_new/modules/agent/sessions/private/_run_pure.py:847`
