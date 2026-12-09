# host（agent_common）

## 职责边界

主机事实探测：解释器/可执行文件/环境变量/模块可导入性/主机画像（profile）与就绪度（readiness）。只回答“这台机器现在是什么状态”，不修改它。

## 设计意图

平台差异会反复出现（Python 版本、PATH 里的可执行文件、可选依赖是否装了）。把这些判断收成只读探测，业务模块就不必各写 `sys.version_info` 与 `shutil.which`——那些散落的判断正是“本地能跑 CI 不能跑”的来源。探测结果带证据（路径/版本号），不带猜测。

## 不变量

1. 只读：不得写文件、不得改环境变量、不得安装依赖。
2. 结论必须带证据（实际路径或版本号），失败返回结构化字段而非抛异常。
3. readiness 只判“启动必需项”，可选依赖缺失不阻断启动。
4. profile 结果可缓存于本轮上下文，但不跨进程持久化。

## 状态机与时序

host.info → 采集事实 → host.profile 汇总画像 → host.readiness 判定是否满足启动条件。

## 失败与恢复

探测失败（权限不足/命令不存在）记 `missing` 并继续，不整体失败；readiness 失败由 boot 决定降级还是拒绝启动。

## 边界：不该做什么

不要在这里做修复动作（装包、改 PATH）；不要把探测结论当能力开关的唯一来源（能力由模块 capability 上报）。

## 改动路径

`agent_common/host/__init__.py` 七个路由 + `private/_probe.py`、`private/_profile.py` → `test_host`。
