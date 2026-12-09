---
source: ai_new/modules/agent/nodes/private/_pure.py
hash: 5a6649d52cc17aae31af0e582d80c68f720e48b81c8b3f38ed3c31c10c2e4eb4
symbols:
- _coerce_bool
- _coerce_role
- mask_endpoint
- empty_state
- _ts
- token_matches
- validate_node
- register
- heartbeat
- sweep_expired
- acquire
- renew
- release
- fence_check
- nodes_view
- brief_node
- assignments_view
- project_node
- record_backup
- backups_view
- status_view
- _rel_ok
- plan_snapshot
- verify_manifest
- _policy
- _slots
- _running
- _headroom
- pick_node
- idem_key
- record_migration
- migrations_view
- reassign
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:20'
---

# _pure.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent-nodes.md 尚未写，按 docs/design/README.md 模板补）

## 概览

节点协调纯计算：注册、心跳、租约、fencing、项目→节点分配、备份台账。

## 符号

### `_coerce_bool`（function）— 源码第 39 行
- 职责: 表单/工具都可能把布尔写成字符串；只有显式真值才算 true。
- 位置: `ai_new/modules/agent/nodes/private/_pure.py:39`

### `_coerce_role`（function）— 源码第 50 行
- 职责: 归一化节点归属：未声明默认执行节点；非法值回退执行节点，不写脏数据。
- 位置: `ai_new/modules/agent/nodes/private/_pure.py:50`

### `mask_endpoint`（function）— 源码第 56 行
- 职责: 把节点真实地址脱敏成只读展示串：保留协议名，主机/端口/套接字路径一律打码。
- 位置: `ai_new/modules/agent/nodes/private/_pure.py:56`

### `empty_state`（function）— 源码第 72 行
- 职责: 空状态：纯函数不携带默认业务档案。
- 位置: `ai_new/modules/agent/nodes/private/_pure.py:72`

### `_ts`（function）— 源码第 77 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/nodes/private/_pure.py:77`

### `token_matches`（function）— 源码第 84 行
- 职责: 节点令牌常量时间比对；期望密钥为空（本机开发未配共享密钥）时放行。
- 位置: `ai_new/modules/agent/nodes/private/_pure.py:84`

### `validate_node`（function）— 源码第 96 行
- 职责: 节点登记字段校验；返回错误码列表，空列表表示通过。
- 位置: `ai_new/modules/agent/nodes/private/_pure.py:96`

### `register`（function）— 源码第 111 行
- 职责: 登记（或刷新）一个执行节点；state 原地变更，返回结果 dict。
- 位置: `ai_new/modules/agent/nodes/private/_pure.py:111`

### `heartbeat`（function）— 源码第 143 行
- 职责: 心跳：刷新负载与最后见活时间。未知节点报 ``unknown_node``。
- 位置: `ai_new/modules/agent/nodes/private/_pure.py:143`

### `sweep_expired`（function）— 源码第 156 行
- 职责: 失联回收：最后见活超过 ttl 的节点置 ``lost``，其持有的租约全部释放。
- 位置: `ai_new/modules/agent/nodes/private/_pure.py:156`

### `acquire`（function）— 源码第 180 行
- 职责: 申领项目租约（项目固定落在一个节点，项目内工单在该节点执行）。
- 位置: `ai_new/modules/agent/nodes/private/_pure.py:180`

### `renew`（function）— 源码第 234 行
- 职责: 续租：token 匹配且租约未过期才延后 expires_at；可顺带更新检查点。
- 位置: `ai_new/modules/agent/nodes/private/_pure.py:234`

### `release`（function）— 源码第 254 行
- 职责: 主动释放租约；token 不匹配拒放（防旧持有者误放新持有者的租约）。
- 位置: `ai_new/modules/agent/nodes/private/_pure.py:254`

### `fence_check`（function）— 源码第 267 行
- 职责: 写前 fencing 校验：token 与当前 epoch 都必须吻合，否则拒写。
- 位置: `ai_new/modules/agent/nodes/private/_pure.py:267`

### `nodes_view`（function）— 源码第 294 行
- 职责: 节点列表视图：健康度按 last_seen + ttl 推导，附带本节点持有的项目。
- 位置: `ai_new/modules/agent/nodes/private/_pure.py:294`

### `brief_node`（function）— 源码第 333 行
- 职责: 工具面节点行：只留调度判断需要的字段，剖掉注册/心跳时间戳等回执噪声。
- 位置: `ai_new/modules/agent/nodes/private/_pure.py:333`

### `assignments_view`（function）— 源码第 342 行
- 职责: 项目→节点分配表视图（含已释放记录，供审计）。
- 位置: `ai_new/modules/agent/nodes/private/_pure.py:342`

### `project_node`（function）— 源码第 365 行
- 职责: 单项目归属查询；无租约返回 None。
- 位置: `ai_new/modules/agent/nodes/private/_pure.py:365`

### `record_backup`（function）— 源码第 380 行
- 职责: 登记一份备份台账（快照文件由 store 能力落地，此处只记元数据）。
- 位置: `ai_new/modules/agent/nodes/private/_pure.py:380`

### `backups_view`（function）— 源码第 389 行
- 职责: 备份状态视图：每行归一出最近备份时间与结果。
- 位置: `ai_new/modules/agent/nodes/private/_pure.py:389`

### `status_view`（function）— 源码第 408 行
- 职责: 运维页只读组合视图：节点状态 + 项目归属 + 备份状态。
- 位置: `ai_new/modules/agent/nodes/private/_pure.py:408`

### `_rel_ok`（function）— 源码第 421 行
- 职责: 快照条目相对路径校验：拒绝绝对路径、盘符、``..`` 穿越片段。
- 位置: `ai_new/modules/agent/nodes/private/_pure.py:421`

### `plan_snapshot`（function）— 源码第 433 行
- 职责: 生成快照清单计划：条目逐条做越界校验，拒绝项单列，不混进清单。
- 位置: `ai_new/modules/agent/nodes/private/_pure.py:433`

### `verify_manifest`（function）— 源码第 456 行
- 职责: 按摘要校验快照清单：缺摘要记 missing，摘要不符记 mismatch。
- 位置: `ai_new/modules/agent/nodes/private/_pure.py:456`

### `_policy`（function）— 源码第 472 行
- 职责: 归一调度策略；preempt_back 默认 False（恢复后不自动抢回）。
- 位置: `ai_new/modules/agent/nodes/private/_pure.py:472`

### `_slots`（function）— 源码第 484 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/nodes/private/_pure.py:484`

### `_running`（function）— 源码第 489 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/nodes/private/_pure.py:489`

### `_headroom`（function）— 源码第 497 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/nodes/private/_pure.py:497`

### `pick_node`（function）— 源码第 501 行
- 职责: 按容量余量 + 亲和性给存活节点打分，返回最优候选。
- 位置: `ai_new/modules/agent/nodes/private/_pure.py:501`

### `idem_key`（function）— 源码第 537 行
- 职责: 工单动作 / 交付件幂等键：项目 + 工单 + 操作 + 安全点序号。
- 位置: `ai_new/modules/agent/nodes/private/_pure.py:537`

### `record_migration`（function）— 源码第 548 行
- 职责: 追加一条迁移台账记录（审计可见：从哪到哪、原因、epoch、时间）。
- 位置: `ai_new/modules/agent/nodes/private/_pure.py:548`

### `migrations_view`（function）— 源码第 556 行
- 职责: 迁移台账视图：按迁移时间倒序。
- 位置: `ai_new/modules/agent/nodes/private/_pure.py:556`

### `reassign`（function）— 源码第 563 行
- 职责: 下线回迁纯编排：detect → fence → reassign → resume → verify。
- 位置: `ai_new/modules/agent/nodes/private/_pure.py:563`
