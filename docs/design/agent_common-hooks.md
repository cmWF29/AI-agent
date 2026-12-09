# hooks（agent_common）

## 职责边界

事件点与发射（hooks.point / hooks.emit）。

## 设计意图

需求之间不许互相调用，跨需求协作只能靠事件；没有订阅的点会被扫描器点名删掉。

## 不变量

1. 每个 emit 必须有登记过的 point。
2. 每个订阅必须有消费者与动作（gate_demand_lifecycle）。
3. 事件只做通知，不承载返回值。

## 状态机与时序

能力 emit → 需求按 on 订阅 → 消费动作。

## 失败与恢复

消费失败按需求 on_error 处理，事件本身不重放。

## 边界：不该做什么

不要把事件当 RPC（不要等返回值）；不要留无人订阅的点。

## 改动路径

`agent_common/hooks/`；订阅表在需求 YAML 的 on/completion。
