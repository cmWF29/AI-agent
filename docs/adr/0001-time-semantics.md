# ADR-0001 时间语义分层：时间点 / 数值轴 / 计数器

- 状态：accepted（2026-12-12，D17 拍板）
- 决策者：需求侧（作者拍板），执行侧不得自行改写口径

## 结论

1. **时间点**（发生、创建、更新、过期、截止等可指认瞬时时刻的字段）：跨模块、对外出参与界面展示一律 ISO8601 字符串，带 `+08:00` 偏移，例如 `2026-12-12T09:30:00+08:00`；前端不二次解释时区。落盘记录与审计台账保留 epoch 秒，仅供内部排序与比较——成形点在模块路由出参边界（`clock.iso_value` / `clock.iso_fields`），同一条租约在列表、详情、树里必须是同一个形态。
2. **数值轴**：只表示相对量的数值，不指认时刻。代表是链路 `spans[].start`（相对链路起点的毫秒偏移）。这类字段是数字，不做 ISO 格式化。
3. **计数器**：单调递增、用于冲突裁决的整数。代表是节点写前校验的 fencing `epoch`（`nodes-renew` 明确「不换 token 不换 epoch」，`nodes-fence-check` 按 epoch 拒写）。这类字段是版本号，不是时间。

## 豁免清单（不在 ISO 口径内）

| 字段 | 类别 | 落地位置 | 依据 |
|---|---|---|---|
| `spans[].start` | 数值轴（相对毫秒偏移） | `demands/trace-get.yaml` | 需求正文已写「start 为相对偏移」，与 `dur_ms` 成对使用 |
| fencing `epoch` | 计数器（写前校验版本号） | `demands/nodes-renew.yaml`、`nodes-acquire.yaml`、`nodes-reassign.yaml`、`node-bind.yaml`、`nodes-fence-check.yaml` | 「epoch 与 token 不变」「过期 epoch 的旧写操作被拒写」 |
| 文件 `mtime` | 文件系统元数据（epoch 秒） | `demands/cloud-sync-plan.yaml`、`cloud-sync-run.yaml` | D14：元数据按 epoch 秒直接比较，不受展示时区约束 |

豁免字段必须在对应需求的 `how.io` 里写「非时间，不参与时区转换」，只写在本文档不算落地。

## 判据（怎么机械检查）

- 需求正文出现 `UTC`、`本地时间`、`时间戳`、`ts` 之类说法而没有 ISO 形态 → 判缺口，回需求侧补写。
- 需求正文把 `epoch` 当时间点用（如「epoch 秒转本地时间展示」）→ 判冲突，改为 ISO 时间点字段 + 单独的 epoch 元数据字段。
- 新增时间字段时先问：它指认时刻吗？指认→ISO；只表相对量→数值轴并进本文豁免表；只做版本裁决→计数器并进本文豁免表。

## 版本变更

- 2026-12-12 初版：D17 拍板后建立，同时把 D14 的 mtime 口径并入豁免表。
