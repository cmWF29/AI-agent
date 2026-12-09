---
source: ai_new/modules/agent_common/store/private/_idem.py
hash: 9a61b8140fdffee0fa7b9102975437ab0d8cfd3635a5ca2bcdadd58e3f1ffcd8
symbols:
- _bucket_dir
- _key_name
- _rec_path
- _now
- _iso
- _read
- _write
- _lock
- _unlock
- _route_claim
- _route_renew
- _route_settle
- _route_sweep
- register
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:22'
---

# _idem.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：docs/design/agent_common-store.md

## 概览

幂等台账：副作用占位、租约、结算与回收。

## 符号

### `_bucket_dir`（function）— 源码第 29 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_idem.py:29`

### `_key_name`（function）— 源码第 33 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_idem.py:33`

### `_rec_path`（function）— 源码第 37 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_idem.py:37`

### `_now`（function）— 源码第 44 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_idem.py:44`

### `_iso`（function）— 源码第 52 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_idem.py:52`

### `_read`（function）— 源码第 60 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_idem.py:60`

### `_write`（function）— 源码第 69 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_idem.py:69`

### `_lock`（function）— 源码第 73 行
- 职责: 对记录旁挂的 .lock 做独占锁；OS 原语收口在 plat 适配层。
- 位置: `ai_new/modules/agent_common/store/private/_idem.py:73`

### `_unlock`（function）— 源码第 87 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_idem.py:87`

### `_route_claim`（function）— 源码第 98 行
- 职责: 占位：拿到执行权返回 claimed=true；已做完返回 done + 结果摘要。
- 位置: `ai_new/modules/agent_common/store/private/_idem.py:98`

### `_route_renew`（function）— 源码第 134 行
- 职责: 续租：执行体还活着就延长租约，进程死了自然过期。
- 位置: `ai_new/modules/agent_common/store/private/_idem.py:134`

### `_route_settle`（function）— 源码第 152 行
- 职责: 结算：done 落结果摘要，failed 落错误码，abandoned 交人工。
- 位置: `ai_new/modules/agent_common/store/private/_idem.py:152`

### `_route_sweep`（function）— 源码第 176 行
- 职责: 回收扫描：列出（并可按 mark 标记）租约过期仍未结算的记录。
- 位置: `ai_new/modules/agent_common/store/private/_idem.py:176`

### `register`（function）— 源码第 205 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_idem.py:205`
