---
source: scripts/gen_demand_specs.py
hash: 6880c2c6585bfb4d286d616609ee36be6df5bf330ebe437ae2add1453f3c7fff
symbols:
- _q
- _load
- _spec_block
- main
generated: gen_docs.py v1
updated_at: '2026-12-10T16:38:22'
---

# gen_demand_specs.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

把每条需求升级成 SDD 规格：需求 yaml 追加 spec 段，声明它的用例清单。

## 符号

### `_q`（function）— 源码第 33 行
- 职责: JSON 字符串就是合法的 YAML 双引号标量，省掉手写转义的坑。
- 位置: `scripts/gen_demand_specs.py:33`

### `_load`（function）— 源码第 38 行
- 职责: （无 docstring）
- 位置: `scripts/gen_demand_specs.py:38`

### `_spec_block`（function）— 源码第 44 行
- 职责: 需求断言写一次，用例清单只列场景：断言按场景复制 6 遍会让文档虚胖（同一条抄 6 次）。
- 位置: `scripts/gen_demand_specs.py:44`

### `main`（function）— 源码第 65 行
- 职责: （无 docstring）
- 位置: `scripts/gen_demand_specs.py:65`
