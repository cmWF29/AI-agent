# boot（agent_common/boot）

## 职责边界

组合根：读 profile/配置、按依赖图装配模块、写回运行时参数（线程数等）、暴露装配体检。
不实现业务，不注册业务路由——它只决定"谁先起、谁依赖谁"。

## 设计意图

**装配失败要暴露成事实，而不是靠日志猜**：`health.assemble` 直接给出每个模块的装配结果与缺失项，
部署脚本据此判断"装配没完成"还是"服务挂了"。把装配顺序写成图（`_graph.plan`）而不是一堆
`setup(ctx)` 顺序调用，是因为模块增删时手写顺序必然错，而错位的表现是"某能力偶发 500"。

## 不变量

1. 装配顺序只由图决定；模块之间不得互相 `import`（跨模块导入由架构闸判红）。
2. 进程级参数（`runtime_workers`、端口、数据根）由 boot 写入 `ctx`，模块不自己读环境变量。
3. 每个模块 `setup` 返回成功/失败都要落进体检结果；失败不静默跳过。
4. 装配早期（准入表还没生成）允许 HTTP 放行，装配完成后准入表为空必须 503。
5. 启动后不得再做装配期动作（`ctx` 已冻结）。

## 状态机与时序

读 profile → 解析依赖图 → 逐模块 setup（按拓扑序）→ 写 ctx 参数 → 生成绑定 → 起传输 → 体检可查。

## 失败与恢复

- 某模块 setup 抛异常：装配结果标红并保留异常原文；进程不继续起（起一半的服务比不起来更难查）。
- 依赖环：装配前直接拒绝（图检测），不靠运行时超时暴露。
- 排查入口：`health.assemble` → 对应模块的 `setup` 返回。

## 边界：不该做什么

- 不要在 boot 里写业务默认值（默认值归 config 的显式登记表）。
- 不要用 `import` 顺序暗示依赖（依赖只能来自图）。
- 不要把"启动脚本"再写一份在 boot 里；`agent_start.py` 是唯一入口。

## 改动路径

1. `agent_common/boot/private/_boot.py`：装配主流程与 `ctx` 参数写入。
2. `agent_common/boot/private/_graph.py::plan`：依赖图与拓扑序。
3. 改完跑 `python3 scripts/run_tests.py --modules test_boot` 与 `python3 scripts/gate_architecture.py`。
