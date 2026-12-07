---
source: ai_new/modules/agent/sessions/private/_run_pure.py
hash: 6d9b5a22a6d6e7a28f28e8fbf87e6ac2b17e888a23257c038ef0b03911cf6f0f
symbols:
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
> 职责/入参出参/副作用/依赖/不变量/关联需求由人工在下方补充；生成器只提取 docstring 与符号。

## 概览

会话运行相关的纯函数：追加消息、改状态、收尾、状态计数。

## 符号

### `appendmsg`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_tail_text`（function）
- 职责: 末条模型正文：进度指纹的原料。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_tail_sig`（function）
- 职责: 末条正文指纹成形：长度 + 摘要片段。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_auto_signature`（function）
- 职责: 自动推进的进度签名：阶段、清单勾选与真实动作证据都算进展。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_auto_step`（function）
- 职责: 累计本阶段自动轮次与连续无进展次数；换阶段即清零。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_stalled_text`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_retrospect_enabled`（function）
- 职责: 复盘开关：工单级标记优先；工单未显式设置时回退全局默认。兜底判定在纯函数内。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_sig`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_merge_tail`（function）
- 职责: 快照尾部有、本轮消息里丢了的条目按原位补回；公共前缀之前的压缩结果不动。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_with_later`（function）
- 职责: 盘上比快照多出来的尾部消息：本会话跑着的时候人插进来的发言，必须接着带上。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `bind_check`（function）
- 职责: 会话项目绑定核验：项目归属以工单为单一真相源，会话只是副本。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `mark`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_msg_id`（function）
- 职责: 消息身份优先用显式 id；缺 id 的旧条目退回内容签名，保证老存档也能合并。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_merge_latest`（function）
- 职责: 收尾写盘前的读-改-写合并：以本轮快照为主序，把盘上最新存档里
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_msg_sig`（function）
- 职责: 消息身份：检查点会在运行中把本轮消息写回 latest，收尾时不能把同一批再拼一遍。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_trim_wires`（function）
- 职责: 归档瘦身：只留最近 N 条带完整上游报文的回合，旧回合保留正文与工具回执。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `wire_bundle`（function）
- 职责: 旁路报文文件路径与正文：本轮没有报文时也给出可写空文件，避免空路径掀翻收尾。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `wire_layout`（function）
- 职责: 会话旁路报文的目录布局：glob 的 root 与删除路径前缀。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `wire_prune_p`（function）
- 职责: 旁路报文文件的保留裁决：按文件名（时间戳定长前缀，字典序即时间序）只留最近 keep 份。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_role_state`（function）
- 职责: 系统裁决角色状态：completed / blocked / failed / working。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `finish`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `resume_plan`（function）
- 职责: 启动回收：把上次进程崩溃前卡在 running 的会话分两类。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `stuck_plan`（function）
- 职责: 运行期自愈扫描：把卡在 running 但已无在途任务、或停滞超阈值的会话复位 idle。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `reply`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `statsp`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_reuse_rank`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_reuse_order`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `reuse_target`（function）
- 职责: 复用目标：同 ticket、同 role、未 gone 的会话里做确定性选择。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `active_same_role`（function）
- 职责: 同工单同岗在途查重：筛出同 ticket、同 role 且状态在途的已有会话。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `waitingp`（function）
- 职责: 判断本轮是否停在等待用户输入：末次 assistant 纯文本收尾，且自上一条用户消息
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_evidence_text`（function）
- 职责: 从真实会话消息生成工单证据件；机器生成，不靠角色手写空文件。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `evidence_plan`（function）
- 职责: 工单证据效果：只对开发/QA 角色生成，PM 与普通会话不落。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `flow_plan`（function）
- 职责: 一轮收尾后的闭环动作清单：三态判定已在 library.review，这里只翻译成 effects。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充
