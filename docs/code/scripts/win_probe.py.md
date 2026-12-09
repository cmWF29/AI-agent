---
source: scripts/win_probe.py
hash: 1203397e48e110e769283beb92c1463e9ee9b7e6158347a44459f2bab80dfdf5
symbols:
- _force_utf8_stdio
- _families
- _loopback_selfcheck
- main
generated: gen_docs.py v1
updated_at: '2026-11-23T15:23:51'
---

# win_probe.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

平台探针：在 CI 装配/用例之前先把 OS 与 plat 能力面打到日志里。

## 符号

### `_force_utf8_stdio`（function）— 源码第 18 行
- 职责: Windows runner（en-US 镜像）stdio 默认 ANSI 代码页 cp1252，中文 print 会抛
- 位置: `scripts/win_probe.py:18`

### `_families`（function）— 源码第 37 行
- 职责: 探测 socket 地址族可用性：属性存在不等于能绑，AF_UNIX 在 Windows 直接缺。
- 位置: `scripts/win_probe.py:37`

### `_loopback_selfcheck`（function）— 源码第 45 行
- 职责: 起一个 loopback 监听并回连一次；返回 (ok, 细节)。
- 位置: `scripts/win_probe.py:45`

### `main`（function）— 源码第 66 行
- 职责: （无 docstring）
- 位置: `scripts/win_probe.py:66`
