# 私有函数测试清理记录

口径：**测试只打公共 API**（每个模块 `__init__.py` 注册的路由与公开函数）。
直接调用 `private/**` 内部函数的用例全部删除——私有函数只被模块 API 内部调用，
入口处的公共 API 测试已经把数据筛过一遍，再对内部点对点测试，只是把实现细节冻住：
重构必红、文案改动必红，而需求语义变了反而未必红。

## 结果

| 项 | 数量 |
| --- | --- |
| 删除用例函数 | 1,076 个（原 2,009） |
| 删除代码行 | 13,968 行（原 40,168） |
| 整文件删除 | 29 个（原 118） |
| 部分删除 | 56 个文件 |
| 剩余用例 | 931 个 / 89 个文件 |
| 语法体检 | 0 处错误；无残留对已删模块的 import |

## 因此被摘掉的检查项（待以 API 口重写）

这 4 个 check 的实现文件被整体删除（它们 100% 只打私有函数），已从 `checks.yaml` 移除：

- `language`（需求语言与引擎）→ 原 `test_demand_engine.py`，现由 `test_demands`（逐条跑 204 条需求契约）承担
- `transport`（通信通道抽象）→ 原 `test_transport.py`，待重写为「按需求 do 树跑通、transport 可切换」的 API 级用例
- `react-mechanisms`（ReAct 机制）→ 原 `test_react_mechanisms.py`，待重写为「走 react 路由 + 状态机断言」
- `sandbox`（沙箱隔离）→ 原 `test_sandbox.py`，待重写为「越界请求经 API 被拒」

**这四项不是"不用测了"，是"要换门口测"。** 属于欠账，记在这里，迁移需求 yaml 时按需补。

## 覆盖率口径随之变更

`scripts/coverage.json` + `scripts/gate_coverage.py`：

- 旧：整体行/分支 100% + 关键模块 100%（实际上是被私有函数测试撑起来的）
- 新：**公共 API 面 100%**（`ai_new/modules/*/*/__init__.py`，当前 42 个文件），行与分支都要 100%
- `private/**` 不再设门槛；整体覆盖率只打印，不进门槛

## 附带摘除的一条 case

`session-contract` 里的 `test_run_pure.py::test_flow_repush_with_unknown_stage_goes_idle`
也是纯函数级用例（直接构造流程字典断言 `next`），随本次清理一并删除；
该需求的会话契约仍由 `covers_all`（逐条跑 204 条需求）兜底，待以 API 口补回。

## 清理后暴露出来的死代码（重要）

删掉私有测试后跑 `scripts/gate_deadcode.py`，红了：**34 个符号"全仓无引用"**（其中产品代码 15 个、测试辅助函数 19 个）。

这不是删坏了，这是删对了：
这些私有函数在生产代码里没有任何调用点，唯一的"引用者"就是刚被删掉的私有测试。
测试在给死代码续命——有测试、有覆盖率、有绿色 CI，但它根本不在任何需求的执行路径上。

样例：`sessions/private/_archive.py:86 archive_merge`、`sandbox/private/_winpath.py:125 guard_rel`、
`agent_common/host/private/_profile.py:53 resolve_layered`、`demand_engine/private/_engine.py:513 set_enabled`、
`agent_common/graph/private/_pure.py:110 step_limit`。

处置：不做白名单豁免。要么它被某条需求的 `do` 树真正调用，要么它该删。这是需求迁移时要一并裁决的事。

---

## 残留清理（2026-12-11）

删用例会留下两类垃圾：只被被删用例用过的 import，和只被被删用例调用的测试辅助函数。
`_clean_test_dead.py` 直接复用 `gate_deadcode.scan()` 的判定（不另立口径），按行删除后 `ast.parse` 校验，语法错就整文件跳过。

- 删掉 39+4 个测试文件里的 **100 个未使用 import**、**17 个测试辅助函数**（`test_pure_edges.py` 里 `ContractTest._states` 独占了整个类，整类删除）。
- 死代码命中从 **136 → 15**：剩下的 15 个全是产品私有函数（`cloud/_guard.resolve_within`、`cloud/_seal.mask`、`graph/_pure.step_limit`、`host/_profile.resolve_layered` 等），属真实欠账，不做任何豁免。
- 校验：`python -m compileall ai_new/modules/agent_test` 通过；改动过的三个模块 `unittest` 7 用例全绿。
