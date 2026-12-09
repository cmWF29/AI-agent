# nodes（agent）

## 职责边界

节点协调：节点注册与心跳、项目租约（lease）与 fencing token、项目→节点分配、备份台账与迁移记录。

## 设计意图

云化多节点最怕“两个节点同时以为自己拥有同一项目”：翻车方式是双写同一份存储。办法是把所有权做成显式租约 + 单调递增的 fencing token，写方每次写入都带 token，过期 token 的写被拒——这比“用心跳判断”可靠得多。时间戳一律由入参传入，纯函数可测。

## 不变量

1. 租约必须带 `token` 与 `epoch`，续约只延长不换 token；换 token 只能经迁移并写入 `migrations`。
2. 过期租约不得续约成功，写方带过期 token 必须被拒（fencing）。
3. 纯计算不读时钟：`now` 由调用方传入，便于回放与测试。
4. 迁移必须先取新租约再释放旧租约，禁止中间出现无主窗口。
5. 备份台账只记“快照发生过”，正文由 store 承担。

## 状态机与时序

注册 → 心跳（更新 last_seen）→ acquire 租约 → 持有期续约 → 迁移（acquire 新/记录/释放旧）→ 释放或超时回收。

## 失败与恢复

心跳中断超过 TTL：租约标 `expired`，持有方写入被 fencing 拒绝；迁移记录留 `checkpoint` 以便返工。

## 边界：不该做什么

不要用时间戳比较代替 token 判定；不要在两节点间共享内存状态（必须经持久层交换）。

## 改动路径

`agent/nodes/__init__.py`（路由 + 工具注册）+ `private/_pure.py`（lease/fencing/allocate）+ `data/api.yaml` → `test_nodes`。
