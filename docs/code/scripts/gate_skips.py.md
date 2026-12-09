---
source: scripts/gate_skips.py
hash: 844b45d227e5ad3d21357be1b562bda730d2bf6a0cdae139390d7fcc21d4c318
symbols:
- modules_with_skips
- platform_name
- load_manifest
- run
- main
generated: gen_docs.py v1
updated_at: '2026-11-25T12:16:01'
---

# gate_skips.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

Skip 门禁：只允许登记过的平台/外部依赖跳过，防止用例被静默 skip 掉。

## 符号

### `modules_with_skips`（function）— 源码第 31 行
- 职责: 自动发现：哪个测试文件里有跳过分支，就把它纳入探测，避免名单漂移。
- 位置: `scripts/gate_skips.py:31`

### `platform_name`（function）— 源码第 42 行
- 职责: （无 docstring）
- 位置: `scripts/gate_skips.py:42`

### `load_manifest`（function）— 源码第 50 行
- 职责: （无 docstring）
- 位置: `scripts/gate_skips.py:50`

### `run`（function）— 源码第 65 行
- 职责: （无 docstring）
- 位置: `scripts/gate_skips.py:65`

### `main`（function）— 源码第 79 行
- 职责: （无 docstring）
- 位置: `scripts/gate_skips.py:79`
