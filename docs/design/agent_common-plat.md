# plat（agent_common）

## 职责边界

平台适配层：锁（fcntl/msvcrt）、本机传输（socket/共享内存槽）、进程信号（Job Object / setsid）三档 OS 差异收口，并以 `ctx.plat` 面挂给业务模块。

## 设计意图

跨平台代码最容易被“本机能跑”掩盖：Windows 没有 fcntl，Linux 没有 Job Object。让业务直接 import 平台原语，等于把 OS 判断散进每个模块。收口成 `ctx.plat` 后，差异只在一处，且可以做能力探测——不支持的档位返回 `unsupported_platform`，而不是导入期崩溃或偷偷模拟。

## 不变量

1. 业务模块不得直接 import fcntl/msvcrt/win32job，一律走 `ctx.plat`。
2. 能力探测（`plat.capability`）必须如实上报：不支持就说 unsupported，不冒充已验证。
3. 导入期不得执行平台系统调用（探测延迟到 setup 之后）。
4. 三个子面（lock/net/proc）互相独立，任一不可用不影响其他两个。

## 状态机与时序

setup 挂 `ctx.plat` → 首次使用时探测能力 → 调用具体原语 → 不支持则结构化降级。

## 失败与恢复

能力缺失时调用方收到 `unsupported_platform`，由业务决定降级路径（例如无 Job Object 时改用进程组回收）。

## 边界：不该做什么

不要在这里写业务语义；不要用 try/except ImportError 兜底冒充支持。

## 改动路径

`agent_common/plat/__init__.py`（capability / `_Plat`）+ `private/_lock.py`、`_net.py`、`_proc.py`、`_winjob.py` → `test_plat`。
