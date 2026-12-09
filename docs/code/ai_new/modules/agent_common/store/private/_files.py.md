---
source: ai_new/modules/agent_common/store/private/_files.py
hash: 38ac652d2b42b806d9f16adf2b7fb52d7c005011298d06ff6872b45f7bd5ff92
symbols:
- replace_file
- ensure_dir
- write_text_atomic
- write_bytes_atomic
- _read_text_once
- read_text
- write_text
- safe_id
- write_bytes
- append_text_atomic
- remove_tree
- pack
- modules_root
- find_orphan_tmp
- remove_files
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:22'
---

# _files.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：docs/design/agent_common-store.md

## 概览

纯函数文件工具。

## 符号

### `replace_file`（function）— 源码第 25 行
- 职责: 原子改名；Windows 上杀软/读句柄短暂占用目标时退避重试，不把并发放大成写失败。
- 位置: `ai_new/modules/agent_common/store/private/_files.py:25`

### `ensure_dir`（function）— 源码第 53 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_files.py:53`

### `write_text_atomic`（function）— 源码第 63 行
- 职责: 先写临时文件再改名：断电/并发都不会留下半个文件。
- 位置: `ai_new/modules/agent_common/store/private/_files.py:63`

### `write_bytes_atomic`（function）— 源码第 93 行
- 职责: 二进制原子写：临时文件 + 原子改名，掉电不留半个文件。
- 位置: `ai_new/modules/agent_common/store/private/_files.py:93`

### `_read_text_once`（function）— 源码第 123 行
- 职责: 单次读文本；单独成函数，平台分支用例可替换 IO 而不改真实 os.name。
- 位置: `ai_new/modules/agent_common/store/private/_files.py:123`

### `read_text`（function）— 源码第 128 行
- 职责: 读文本；Windows 上目标正被原子改名/杀软扫描时短暂占用，退避重读。
- 位置: `ai_new/modules/agent_common/store/private/_files.py:128`

### `write_text`（function）— 源码第 144 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_files.py:144`

### `safe_id`（function）— 源码第 158 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_files.py:158`

### `write_bytes`（function）— 源码第 172 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_files.py:172`

### `append_text_atomic`（function）— 源码第 186 行
- 职责: 追加写走「读全量 → 临时文件 → 原子改名」：不留半截文件。
- 位置: `ai_new/modules/agent_common/store/private/_files.py:186`

### `remove_tree`（function）— 源码第 228 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_files.py:228`

### `pack`（function）— 源码第 238 行
- 职责: entries: [(目录, 归档前缀)]；把目录内容压进 dest（zip）。
- 位置: `ai_new/modules/agent_common/store/private/_files.py:238`

### `modules_root`（function）— 源码第 272 行
- 职责: 仓库里的 modules 根（从本文件往上找）。
- 位置: `ai_new/modules/agent_common/store/private/_files.py:272`

### `find_orphan_tmp`（function）— 源码第 286 行
- 职责: 列出断电/崩溃留下的临时文件：原子写先建 `.tmp` 再改名，进程死在中间就留下它。
- 位置: `ai_new/modules/agent_common/store/private/_files.py:286`

### `remove_files`（function）— 源码第 302 行
- 职责: 删一批文件，返回（删掉数、失败明细）：失败不抛，断电清理要能"部分成功"。
- 位置: `ai_new/modules/agent_common/store/private/_files.py:302`
