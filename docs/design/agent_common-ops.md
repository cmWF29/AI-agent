# ops（agent_common/ops）

## 职责边界

运维指标的纯计算：总览装配（`ops.assemble`）、记录（`ops.record`）、事件与跨度（`ops.events`/
`ops.spans_events`）。读写走 store 需求，本模块只算不写。

## 设计意图

指标必须**有源**：`ops-metrics.yaml` 里每个指标的 `data.overview.<as>` 都要能在 ops-overview
需求树里找到真实取数点（`gate_ops` 校验）。没有数据源的指标不许硬塞——否则界面上的数字会变成
"看着像真的"的装饰。

## 不变量

1. 指标与视图统计行一一对应（顺序、label、value 全等），排序也是契约。
2. 指标 key 唯一；没有数据源的指标直接红。
3. 记录与事件只追加，不改历史；时间统一用 clock。
4. 计算函数零 IO（纯函数），写盘由需求 effect 完成。

## 状态机与时序

能力产生事件 → `ops.record` 记录 → `ops.events` 读回 → 视图按指标取数展示。

## 失败与恢复

- 指标源缺失：门禁先红（构建期），运行期不出现"空指标"。
- 记录失败：随 effect 回滚（与 runtime 同串），不产生只写一半的指标。

## 边界：不该做什么

- 不要在 ops 里直接读文件或调模型。
- 不要新增"看起来合理"但没有取数源的指标。
- 不要把指标口径散到前端（口径在 `ops-metrics.yaml`）。

## 改动路径

1. `agent_common/ops/private/_pure.py`：assemble/record/events/spans_events。
2. `agent_common/ops/data/ops-metrics.yaml`：指标登记与取数源。
3. 改完跑 `python3 scripts/gate_ops.py` 与 `python3 scripts/run_tests.py --modules test_ops`。
