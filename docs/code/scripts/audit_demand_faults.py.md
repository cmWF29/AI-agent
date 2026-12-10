---
source: scripts/audit_demand_faults.py
hash: b0b148a2cd62e70765c552ffddc7794a5f9812544a885c13a13284fd2ade0830
symbols:
- main
generated: gen_docs.py v1
updated_at: '2026-12-10T11:55:31'
---

# audit_demand_faults.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

逐需求异常审计：一次真实装配里，把每条需求自己的入参换成坏值，记录真实异常。

## 符号

### `main`（function）— 源码第 21 行
- 职责: （无 docstring）
- 位置: `scripts/audit_demand_faults.py:21`
