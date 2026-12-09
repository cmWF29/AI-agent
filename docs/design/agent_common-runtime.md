# runtime（agent_common/runtime）

## 职责边界

负责**把能力交出来的效果清单变成落盘动作**，并在失败时给出确定语义。不负责解释需求树
（那是 demand_engine）、不负责进程执行（那是 exec）、不负责业务判断（写不写、写给谁由需求决定）。

## 设计意图

能力（store、tickets、channel…）只算"该发生什么"，不自己落盘。这样做的原因有两条：
一是审计要能回答"这次请求到底写了什么"，效果清单本身就是审计事实；二是写入顺序影响正确性
（消息先落正文还是先记结算），顺序必须在执行器里一次性定死，不能散落在二十个能力里各写各的。

被否决的方案：让每个能力自己写盘再自己记 done——试过，重放时无法区分"写成功但没记 done"与
"根本没写"，只能靠人工核对，等于没有幂等。

## 不变量

1. **结算（settle）必须是效果串的最后一条**。先结算后落正文时，apply 失败会让同一 key 重放被判
   `reused`，消息永久丢失。
2. **`atomic` 语义是"失败即停"**：前一条写失败，后面的效果一律不执行，包括 settle。
3. **没落盘就没有 done**：只有 settle 成功才算完成，任何中间失败都可安全重放。
4. **流游标严格递增**：`stream_put` 同一毫秒内两次写入也必须换游标（`max(now, prev+1)`），
   否则按 `at` 比对的订阅方会漏推。
5. 后台线程数只来自 `ctx.runtime_workers`（装配期由 boot 写入），模块不自己读环境变量。

## 状态机与时序

一次 `apply`：校验 → 逐条执行 effect → 每条成功后推进内部进度 → 遇到失败按 `atomic` 决定停或续 →
最后一条 settle 成功才返回 `ok`。流（stream）是旁路：写失败不拖垮正文收全。

## 失败与恢复

- 失败响应带 `ok:false` 与具体失败的那一条；调用方据此决定重试而不是重放整串。
- 重启恢复：settle 未落盘的 key 没有 done 记录，重放会重新执行——这是设计上的"至少一次"，
  因此每个 effect 必须自身幂等（store 的 update/cas 语义承担这一点）。
- 排查入口：`runtime.apply` 的 kinds 表在 `agent_common/runtime/private/_core.py` 顶部；
  kind→路由映射改了要同步契约 `runtime/data/api.yaml`（`atomic` 字段是 2026-12-09 补的）。

## 边界：不该做什么

- 不要在能力里直接调 `store.write` 绕过 apply（架构闸 `test_abilities_declare_effects_instead_of_touching_disk` 会红）。
- 不要把 settle 提前"优化"到写盘之前——这就是 R-03 丢消息的原始形态。
- 不要让 apply 承担业务分支（写不写是需求的事）。

## 改动路径

1. 先读 `agent_common/runtime/private/_core.py::apply`（效果串执行与 atomic）与 `_KIND_ROUTES`（kind 映射表）。
2. 再读 `agent_common/runtime/data/api.yaml`（入参契约，可选字段 `req:false`）。
3. 加新 kind：映射表 + 契约 + `test_runtime_core` 用例三处一起改，否则接线闸会红。
