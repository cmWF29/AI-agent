# sandbox（agent）

## 职责边界

隔离档位策略：`capability`（本机可支持哪些档）、`pick_tier`（按需求选档）、`plan`（执行计划）、`guard_path`（路径穿越拦截，含 Windows 语义）。

## 设计意图

隔离是“按库降级”的典型：Linux 能 unshare，Windows 只能 ACL + Job Object。把“选档”和“计划”做成纯计算，好处是可以在任何平台上推演强档计划（用于对比与审计），而不必真的具备该能力。路径守卫把 Windows 特有语义（盘符、UNC、保留名、长路径前缀、段尾点空格）单独放 `_winpath`，避免 POSIX 归一化误判。

## 不变量

1. 选择的高档位必须由 capability 证明可用，否则返回 `unsupported_platform`，不静默降档。
2. `plan` 是纯计算：不读时钟、不探测 OS（能力由入参给出）。
3. `guard_path` 归一化后判包含关系，越界拒绝；符号链接必须在 realpath 之后复核。
4. Windows 语义与 POSIX 语义分开实现，不互相兜底。

## 状态机与时序

capability 探测 → pick_tier（需求 + 能力）→ plan 生成执行计划 → 运行期 guard_path 逐次守卫。

## 失败与恢复

档位不可用时明确返回 unsupported，由调用方决定降级或拒绝执行；路径守卫失败即拒请求。

## 边界：不该做什么

不要把真实隔离写在纯计算里（这里只出计划）；不要用 POSIX 规则处理 Windows 路径。

## 改动路径

`agent/sandbox/__init__.py` 四个路由 + `private/_pure.py`、`private/_winpath.py` → `test_sandbox`。
