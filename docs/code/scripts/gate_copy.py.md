---
source: scripts/gate_copy.py
hash: b5e405cd3476a6ebf3ab91ffb585949ea70cd09c0b2361da1fd3cadc265a1673
symbols:
- normalize
- _count_chars
- _strip_js_comments
- __init__
- line
- _classify
- _yaml_value
- scan_yaml
- scan_html
- _looks_like_code
- scan_js
- _check_common
- _check_by_kind
- _check_title_heading
- scan
- _aggregate
- run
- _self_test
- main
generated: gen_docs.py v1
updated_at: '2026-11-23T09:13:19'
---

# gate_copy.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

文案门禁：控制台前端与页面词表上"看得见的字"必须过的静态闸。

## 符号

### `normalize`（function）— 源码第 79 行
- 职责: 规范化：去空白/标点/占位符后比较同义。
- 位置: `scripts/gate_copy.py:79`

### `_count_chars`（function）— 源码第 84 行
- 职责: 计入字数：去掉 {占位符} 与标点空白后的可见字符数。
- 位置: `scripts/gate_copy.py:84`

### `_strip_js_comments`（function）— 源码第 90 行
- 职责: （无 docstring）
- 位置: `scripts/gate_copy.py:90`

### `__init__`（method）— 源码第 99 行
- 职责: （无 docstring）
- 位置: `scripts/gate_copy.py:99`

### `line`（method）— 源码第 106 行
- 职责: （无 docstring）
- 位置: `scripts/gate_copy.py:106`

### `_classify`（function）— 源码第 112 行
- 职责: （无 docstring）
- 位置: `scripts/gate_copy.py:112`

### `_yaml_value`（function）— 源码第 126 行
- 职责: （无 docstring）
- 位置: `scripts/gate_copy.py:126`

### `scan_yaml`（function）— 源码第 135 行
- 职责: 返回 (行号, 字段名, 界面文案, 类别)。跳过注释行与结构化值。
- 位置: `scripts/gate_copy.py:135`

### `scan_html`（function）— 源码第 169 行
- 职责: （无 docstring）
- 位置: `scripts/gate_copy.py:169`

### `_looks_like_code`（function）— 源码第 203 行
- 职责: （无 docstring）
- 位置: `scripts/gate_copy.py:203`

### `scan_js`（function）— 源码第 215 行
- 职责: （无 docstring）
- 位置: `scripts/gate_copy.py:215`

### `_check_common`（function）— 源码第 234 行
- 职责: （无 docstring）
- 位置: `scripts/gate_copy.py:234`

### `_check_by_kind`（function）— 源码第 257 行
- 职责: （无 docstring）
- 位置: `scripts/gate_copy.py:257`

### `_check_title_heading`（function）— 源码第 269 行
- 职责: C7：页面标题与首个区块标题规范化后不得同义。
- 位置: `scripts/gate_copy.py:269`

### `scan`（function）— 源码第 286 行
- 职责: （无 docstring）
- 位置: `scripts/gate_copy.py:286`

### `_aggregate`（function）— 源码第 321 行
- 职责: （无 docstring）
- 位置: `scripts/gate_copy.py:321`

### `run`（function）— 源码第 328 行
- 职责: （无 docstring）
- 位置: `scripts/gate_copy.py:328`

### `_self_test`（function）— 源码第 333 行
- 职责: （无 docstring）
- 位置: `scripts/gate_copy.py:333`

### `main`（function）— 源码第 386 行
- 职责: （无 docstring）
- 位置: `scripts/gate_copy.py:386`
