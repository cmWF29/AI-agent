---
source: scripts/run_tests.py
hash: 1c1058fbab86ce86ec257b6b844dacc9282abfd3778c6f611cab946c818a4618
symbols:
- run_one
- main
generated: gen_docs.py v1
updated_at: '2026-11-25T13:07:49'
---

# run_tests.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

本地全量巡检 runner：按测试模块分发到多进程，隔离每个分片的数据目录。

## 符号

### `run_one`（function）— 源码第 64 行
- 职责: （无 docstring）
- 位置: `scripts/run_tests.py:64`

### `main`（function）— 源码第 108 行
- 职责: （无 docstring）
- 位置: `scripts/run_tests.py:108`
