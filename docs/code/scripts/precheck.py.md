---
source: scripts/precheck.py
hash: d64512c95f6a7178aed48e295f160299ad71bf29f1108d353f6658f5b826398d
symbols:
- gates
- env_problems
- run_static
- run_units
- coverage_stage
- dirty_data
- main
generated: gen_docs.py v1
updated_at: '2026-12-09T07:18:19'
---

# precheck.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

本地复算 CI 的唯一入口：判定口径只认 .github/workflows/ci.yml。

## 符号

### `gates`（function）— 源码第 39 行
- 职责: 从 ci.yml 的 static matrix 里读出唯一的门禁清单。
- 位置: `scripts/precheck.py:39`

### `env_problems`（function）— 源码第 55 行
- 职责: 环境自检：版本或依赖不满足就直接判失败，绝不静默变绿。
- 位置: `scripts/precheck.py:55`

### `run_static`（function）— 源码第 73 行
- 职责: （无 docstring）
- 位置: `scripts/precheck.py:73`

### `run_units`（function）— 源码第 81 行
- 职责: 两分片单测 + 合并覆盖率，口径与 ci.yml 的 unit/coverage 两个 job 对齐。
- 位置: `scripts/precheck.py:81`

### `coverage_stage`（function）— 源码第 103 行
- 职责: 合并分片覆盖率后依次跑三条覆盖率门禁，与 ci.yml coverage job 一致。
- 位置: `scripts/precheck.py:103`

### `dirty_data`（function）— 源码第 142 行
- 职责: 产品数据零污染：ai_new/modules 下的 data/ 不许被改动。
- 位置: `scripts/precheck.py:142`

### `main`（function）— 源码第 151 行
- 职责: （无 docstring）
- 位置: `scripts/precheck.py:151`
