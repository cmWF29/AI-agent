---
source: scripts/verify_visual.py
hash: 41dd5382378e81e409c58d2b1e7e9f0a6b4fddea0c12e4b951825cfa85a8c096
symbols:
- _seed_data
- start_server
- shot
- diff_ratio
- run
- _compare
- main
generated: gen_docs.py v1
updated_at: '2026-11-25T17:05:19'
---

# verify_visual.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

像素级视觉回归：固定视口截取核心视图，与仓库基线逐像素比对。

## 符号

### `_seed_data`（function）— 源码第 37 行
- 职责: 按 git 已跟踪文件平铺各模块 data/，排除本地压测残留，固定首屏。
- 位置: `scripts/verify_visual.py:37`

### `start_server`（function）— 源码第 57 行
- 职责: （无 docstring）
- 位置: `scripts/verify_visual.py:57`

### `shot`（function）— 源码第 78 行
- 职责: （无 docstring）
- 位置: `scripts/verify_visual.py:78`

### `diff_ratio`（function）— 源码第 88 行
- 职责: （无 docstring）
- 位置: `scripts/verify_visual.py:88`

### `run`（function）— 源码第 99 行
- 职责: （无 docstring）
- 位置: `scripts/verify_visual.py:99`

### `_compare`（function）— 源码第 123 行
- 职责: （无 docstring）
- 位置: `scripts/verify_visual.py:123`

### `main`（function）— 源码第 145 行
- 职责: （无 docstring）
- 位置: `scripts/verify_visual.py:145`
