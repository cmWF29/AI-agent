---
source: ai_new/modules/agent_common/exec/private/_runner.py
hash: c122c2deb4f279b933fb284d5c69960f70204ab30c8450760b95af4d0cdb628a
symbols:
- _read_text
- _holdback
- _norm_text
- _virtual_path
- _bwrap_command
- _arun
- run
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:22'
---

# _runner.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_common-exec.md 尚未写，按 docs/design/README.md 模板补）

## 概览

进程执行：起进程、喂输入、收输出，超时与打断都能停。

## 符号

### `_read_text`（function）— 源码第 23 行
- 职责: 把一条输出流读成一串文本块：自实现按块读 + 行切分，不借 ``readline``。
- 位置: `ai_new/modules/agent_common/exec/private/_runner.py:23`

### `_holdback`（function）— 源码第 53 行
- 职责: 超长行按块交出时，末尾未成形的 UTF-8 字符与可能被切断的 CR 留到下一块。
- 位置: `ai_new/modules/agent_common/exec/private/_runner.py:53`

### `_norm_text`（function）— 源码第 73 行
- 职责: Windows 管道默认把 "
- 位置: `ai_new/modules/agent_common/exec/private/_runner.py:73`

### `_virtual_path`（function）— 源码第 78 行
- 职责: 规范 bwrap 命名空间内的虚拟路径，拒绝 ``..``/空字节/相对路径。
- 位置: `ai_new/modules/agent_common/exec/private/_runner.py:78`

### `_bwrap_command`（function）— 源码第 99 行
- 职责: 把一次 shell 调用包进 bwrap mount namespace；只认显式 sandbox 描述。
- 位置: `ai_new/modules/agent_common/exec/private/_runner.py:99`

### `_arun`（function）— 源码第 182 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/exec/private/_runner.py:182`

### `run`（function）— 源码第 346 行
- 职责: 同步壳：桥接异步核心到进程级事件循环，供同步内部调用与兼容路径使用。
- 位置: `ai_new/modules/agent_common/exec/private/_runner.py:346`
