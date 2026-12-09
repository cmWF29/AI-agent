# trace（agent_common）

## 职责边界

调用链追踪开关与落盘（trace.open/trace.close）。

## 设计意图

排障要知道一次请求调了哪些能力，但常开 trace 会污染存储与性能。

## 不变量

1. trace 默认关，打开需显式开关与上限。
2. 落盘失败只记告警，不抛给业务。
3. trace 不承担审计职责。

## 状态机与时序

开启 → 采集 → 关闭 → 落盘（异步旁路）。

## 失败与恢复

落盘失败只记告警，不抛给业务。

## 边界：不该做什么

不要让 trace 承担审计（审计是 effect 清单）。

## 改动路径

`agent_common/trace/` → `test_trace`。
