---
source: ai_new/modules/agent_common/plat/private/_proc.py
hash: 5ec4ca8e5fe83bfaa3c07fd4d92541a6326d62191eea6b9ef745fa23ee2b04a6
symbols:
- proc_capability
- supports_fork
- install_stop_handler
generated: gen_docs.py v1
updated_at: '2026-11-23T13:04:29'
---

# _proc.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_common-plat.md 尚未写，按 docs/design/README.md 模板补）

## 概览

进程/信号的平台适配：fork 语义、停止信号在 POSIX 与 Windows 的差异收口。

## 符号

### `proc_capability`（function）— 源码第 16 行
- 职责: 进程/信号档位上报；不支持的能力显式标 supported=false 与降级码。
- 位置: `ai_new/modules/agent_common/plat/private/_proc.py:16`

### `supports_fork`（function）— 源码第 34 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/plat/private/_proc.py:34`

### `install_stop_handler`（function）— 源码第 38 行
- 职责: 注册优雅关停处理器；返回 ``{ok, installed, unsupported}``。
- 位置: `ai_new/modules/agent_common/plat/private/_proc.py:38`
