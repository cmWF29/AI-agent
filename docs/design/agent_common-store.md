# store（agent_common/store）

## 职责边界

数据根的唯一读写原语：文本/字节读写、CAS 更新、追加、打包、删除、目录遍历，以及幂等占位
（claim/renew/settle/sweep）。不管业务含义，也不直接对外——所有原语都是进程内能力。

## 设计意图

为什么全部 `internal=True`：能读数据根就等于能拿到 `server.token`、`llm.api_key`、
`password_hash+salt`。旧的"HTTP 只读"口径是错的，读过等于拿走。所以前端一律经需求编排取数，
不经 HTTP 直连 store。

为什么把幂等单独成 `_idem.py`：占位/续租/结算/清扫是四件互相约束的事（租约过期要能被别人抢，
已完成要能直接返回结果），放一起才能保证"同一 key 只有一个执行者"这一个不变量。

## 不变量

1. **跨进程互斥只靠文件锁**（flock）：同一台机器内有效；跨节点目前**不支持**（见云化多节点缺口）。
2. **写原语必须显式声明 `writes=True`**：写盘闸用注册表取证，声明缺失等于绕过审计。
3. **CAS 只认版本令牌**：并发写不许"后写覆盖"，冲突返回失败由调用方重试。
4. 权限：新建文件 0600、目录 0700（R-04）；不允许用默认 umask 建数据文件。
5. 路径必须归一化后判断越界，拒绝 `..` 与空字节。

## 状态机与时序

幂等记录四态：不存在 → claimed（带 lease）→ done（带结果摘要）→ expired（可被重新 claim）。
时序要点：claim 成功后才允许执行；执行完成必须 settle；settle 与业务落盘由 runtime 保证同串。

## 失败与恢复

- 进程崩在 claim 之后：租约到期后他人可重新 claim，代价是可能重复执行一次（效果需幂等）。
- 结算写失败：`runtime.apply` 的 atomic 会停掉后续，重放时重新执行。
- 文件锁拿不到：按超时返回 `remote_timeout`，不静默继续写。

## 边界：不该做什么

- 不要让业务模块直接碰 `pathlib`/`open`（架构闸按 AST 判导入与裸 `open(`）。
- 不要给 store 加"按业务名查表"的便捷方法——那是需求的活。
- 不要把租约改成进程内字典：重启即丢，且跨进程失效。

## 改动路径

1. `agent_common/store/private/_panel.py`：原语注册表与 `_HTTP_INTERNAL`、`_WRITE_PRIMITIVES`。
2. `agent_common/store/private/_idem.py`：claim/renew/settle/sweep。
3. 改完跑 `python3 scripts/run_tests.py --modules test_shm_mailbox`（权限）与 `test_core`（写盘闸）。
