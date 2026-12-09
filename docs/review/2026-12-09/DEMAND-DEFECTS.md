# 逐需求场景跑出来的缺陷清单（2026-12-09）

这 22 条不是「用例写得不对」，是按每条需求自己声明的入参注入坏值后，产品真的抛出了代码级异常
（TypeError / AttributeError / WebDavError），也就是没有做到「坏输入必须结构化拒绝」。

复现：`python3 scripts/audit_demand_faults.py`（一次真装配，逐条注入它自己读的那个参数）。

| 需求 | 注入点 | 真实异常 | 修法方向 |
| --- | --- | --- | --- |
| `cloud-sync-plan` | `id` | WebDavError | 入口加形状校验，坏类型回 ApiError(bad_args) |
| `decompose-install` | `skill_md` | AttributeError | 入口加形状校验，坏类型回 ApiError(bad_args) |
| `decompose-register` | `skill_md` | AttributeError | 入口加形状校验，坏类型回 ApiError(bad_args) |
| `health-live` | `started` | TypeError | 入口加形状校验，坏类型回 ApiError(bad_args) |
| `knowledge-search` | `query` | AttributeError | 入口加形状校验，坏类型回 ApiError(bad_args) |
| `library-check` | `flow` | TypeError | 入口加形状校验，坏类型回 ApiError(bad_args) |
| `library-design` | `kind` | TypeError | 入口加形状校验，坏类型回 ApiError(bad_args) |
| `library-get` | `kind` | TypeError | 入口加形状校验，坏类型回 ApiError(bad_args) |
| `library-list` | `kind` | TypeError | 入口加形状校验，坏类型回 ApiError(bad_args) |
| `library-prompt-patch` | `role` | TypeError | 入口加形状校验，坏类型回 ApiError(bad_args) |
| `library-role-prompt` | `role` | TypeError | 入口加形状校验，坏类型回 ApiError(bad_args) |
| `position-get` | `id` | TypeError | 入口加形状校验，坏类型回 ApiError(bad_args) |
| `position-tools` | `role` | TypeError | 入口加形状校验，坏类型回 ApiError(bad_args) |
| `react-run` | `messages` | AttributeError | 入口加形状校验，坏类型回 ApiError(bad_args) |
| `role-session-members` | `role` | TypeError | 入口加形状校验，坏类型回 ApiError(bad_args) |
| `role-session-open` | `role` | TypeError | 入口加形状校验，坏类型回 ApiError(bad_args) |
| `session-spawn` | `role` | TypeError | 入口加形状校验，坏类型回 ApiError(bad_args) |
| `session-state` | `max` | TypeError | 入口加形状校验，坏类型回 ApiError(bad_args) |
| `skill-disable` | `id` | TypeError | 入口加形状校验，坏类型回 ApiError(bad_args) |
| `skill-enable` | `id` | TypeError | 入口加形状校验，坏类型回 ApiError(bad_args) |
| `skill-uninstall` | `id` | AttributeError | 入口加形状校验，坏类型回 ApiError(bad_args) |
| `tool-external-run` | `tool` | TypeError | 入口加形状校验，坏类型回 ApiError(bad_args) |

处理原则：

- 登记不等于豁免：`gate_demand_scenes.py` 会打印 defect 格数，对应需求不记 `by`；
- 修完删登记、把该需求六场景跑成 passed，才会变回 `by`；
- 这也说明上一版「脏载荷全绿」是假的：那版只喂一份固定脏字典，多数需求根本没读它。
