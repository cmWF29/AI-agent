# 逐需求场景跑出来的缺陷清单（2026-12-09）

> **2026-12-10 更新：34 条全部就地修好，登记清零，205×6 = 1230 格全 passed（58 格 na）。**
> 修法不是加断言、也不是登记 skip，而是把"坏入参必须结构化拒绝"补进产品：
>
> | 家族 | 条数 | 崩在哪 | 怎么修的 |
> | --- | --- | --- | --- |
> | 入参形状不校验 | 22 | library `_pure._records`（dict 当 key）、`statsp` 对 `max` 直接 int()、`skill_uninstallp` 对 id 直接 strip、`decompose.parse_skill_doc` 对 skill_md 直接 splitlines、`knowledge.search` 对 query 直接 lower、`health.live` 拿 started 做减法、`react.context_view` 拿 messages 当 dict、`tools.external_run` 拿 tool 当 key | 在模块入口统一校验：library / decompose / knowledge / sessions 的 `_as_handler` 加 `_guard_text`（id/kind/role/flow/skill_md/query/text 位必须是字符串，`max` 必须是整数）；health 的 `_with_mount` 校验 `started` 是秒数；react 加 `_need_messages`（messages 必须是消息对象列表）；tools 的 external_run 校验 `tool` 是工具名。坏类型一律 ApiError(`bad_input`, 400) |
> | 读盘不认半截/非文本文件 | 12 | `store._panel._route_walk` / `_route_walk_text` 直接 `read_text(encoding="utf-8")` | 改走 `read_text_resolved`（解压后按 UTF-8 替换坏字节），并在扫描期文件被另一实例原子替换时跳过该份（OSError 不逸出） |
> | 顺带挖出的写盘缺陷 | 1 | `library.prompt_path` 在记录没标 `prompt_file` 时把路径拼成目录 `prompts`，`os.replace` 到目录在 Windows 直接 WinError 5 | 按岗位 id 兜底成 `<id>.md`；并在 `store.write_text` 路由拒写"目标是目录"（ApiError `bad_path`） |
>
> 下面保留的是当时的原始清单，作为"发现 → 修复"的对照，不再代表当前状态。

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
