---
source: ai_new/modules/agent/cloud/private/_rsync.py
hash: c46d1eee94e384ada172989ff2567ddf89b81c2e470c71fbc0347c4228e73f41
symbols:
- _clean_ssh_args
- detect
- probe
- is_available
- sync
- _is_remote
- _sync_tree
- _delete_extras
generated: gen_docs.py v1
updated_at: '2026-11-23T13:04:23'
---

# _rsync.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent-cloud.md 尚未写，按 docs/design/README.md 模板补）

## 概览

rsync 通道：二进制探测 + 命令封装；Windows 无 rsync 时走同接口的本地树同步。

## 符号

### `_clean_ssh_args`（function）— 源码第 51 行
- 职责: ssh 透传参数只允许普通词元：出现 shell 元字符直接拒绝（R-09）。
- 位置: `ai_new/modules/agent/cloud/private/_rsync.py:51`

### `detect`（function）— 源码第 66 行
- 职责: 返回 rsync 二进制路径；未安装返回 None。结果按进程缓存。
- 位置: `ai_new/modules/agent/cloud/private/_rsync.py:66`

### `probe`（function）— 源码第 75 行
- 职责: 探测结果结构化：可用 / 不可用都显式给出 code 与 detail。
- 位置: `ai_new/modules/agent/cloud/private/_rsync.py:75`

### `is_available`（function）— 源码第 93 行
- 职责: 同步接口是否可用：POSIX 看 rsync；Windows 有本地 shutil 兜底。
- 位置: `ai_new/modules/agent/cloud/private/_rsync.py:93`

### `sync`（function）— 源码第 98 行
- 职责: 执行一次 rsync 同步；未安装直接返回 unsupported_platform。
- 位置: `ai_new/modules/agent/cloud/private/_rsync.py:98`

### `_is_remote`（function）— 源码第 149 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_rsync.py:149`

### `_sync_tree`（function）— 源码第 157 行
- 职责: Windows 本地目录同步：等价 ``rsync -a --checksum`` 的本地子集。
- 位置: `ai_new/modules/agent/cloud/private/_rsync.py:157`

### `_delete_extras`（function）— 源码第 192 行
- 职责: ``--delete`` 的本地语义：目标多出的文件/目录删掉，源有的一律保留。
- 位置: `ai_new/modules/agent/cloud/private/_rsync.py:192`
