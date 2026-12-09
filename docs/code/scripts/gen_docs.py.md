---
source: scripts/gen_docs.py
hash: 2781263ededdc9f28073e82683b109437627da81f7a9c19ec2db8e37658b64cf
symbols:
- _is_relative_to
- _sha256
- _py_symbols
- _js_symbols
- _yaml_keys
- _safe_yaml
- _tracked
- _collect_sources
- _summary
- design_doc_rel
- _module_key
- render_index
- render_doc
- _now_iso
- _doc_path
- parse_doc
- _index_group
- _index_entry
- _write_index
- _facts
- _routes_block
- _sync_facts
- generate
- scan
- main
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:23'
---

# gen_docs.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/tooling.md 尚未写，按 docs/design/README.md 模板补）

## 概览

源码文档幂等生成器：每个源码文件一份 `docs/code/<镜像路径>.md`，拆到函数/类级别。

## 符号

### `_is_relative_to`（function）— 源码第 44 行
- 职责: Py3.8 兼容：Path.is_relative_to 到 3.9 才有，gen_docs 在 3.8 也要能跑。
- 位置: `scripts/gen_docs.py:44`

### `_sha256`（function）— 源码第 53 行
- 职责: （无 docstring）
- 位置: `scripts/gen_docs.py:53`

### `_py_symbols`（function）— 源码第 57 行
- 职责: （无 docstring）
- 位置: `scripts/gen_docs.py:57`

### `_js_symbols`（function）— 源码第 65 行
- 职责: （无 docstring）
- 位置: `scripts/gen_docs.py:65`

### `_yaml_keys`（function）— 源码第 69 行
- 职责: （无 docstring）
- 位置: `scripts/gen_docs.py:69`

### `_safe_yaml`（function）— 源码第 73 行
- 职责: 解析 yaml；失败返回 ({}, 错误信息)，不让门禁崩溃在并发改动的文件上。
- 位置: `scripts/gen_docs.py:73`

### `_tracked`（function）— 源码第 81 行
- 职责: 只把已入库文件当文档源：projects/logs/tickets 等运行期落盘 yaml 不进文档镜像。
- 位置: `scripts/gen_docs.py:81`

### `_collect_sources`（function）— 源码第 92 行
- 职责: 返回 [(rel, kind, src)]。kind: py / js / yaml。
- 位置: `scripts/gen_docs.py:92`

### `_summary`（function）— 源码第 149 行
- 职责: （无 docstring）
- 位置: `scripts/gen_docs.py:149`

### `design_doc_rel`（function）— 源码第 155 行
- 职责: 源码 → 对应设计文档（docs/design/<group>-<module>.md）。
- 位置: `scripts/gen_docs.py:155`

### `_module_key`（function）— 源码第 178 行
- 职责: （无 docstring）
- 位置: `scripts/gen_docs.py:178`

### `render_index`（function）— 源码第 185 行
- 职责: AI 阅读路由：任务 → 设计文档 → 入口文件 → 关键约束。
- 位置: `scripts/gen_docs.py:185`

### `render_doc`（function）— 源码第 233 行
- 职责: 生成单篇文档。prev 为已有文档头（用于保留更新时间）。
- 位置: `scripts/gen_docs.py:233`

### `_now_iso`（function）— 源码第 294 行
- 职责: （无 docstring）
- 位置: `scripts/gen_docs.py:294`

### `_doc_path`（function）— 源码第 298 行
- 职责: （无 docstring）
- 位置: `scripts/gen_docs.py:298`

### `parse_doc`（function）— 源码第 302 行
- 职责: 解析文档机读头；无头或坏头返回 None。
- 位置: `scripts/gen_docs.py:302`

### `_index_group`（function）— 源码第 316 行
- 职责: 源码按模块归组：首屏架构页先看模块，再展开到文件。
- 位置: `scripts/gen_docs.py:316`

### `_index_entry`（function）— 源码第 326 行
- 职责: （无 docstring）
- 位置: `scripts/gen_docs.py:326`

### `_write_index`（function）— 源码第 338 行
- 职责: 写机读索引；架构页只读它，不在请求时扫 500 份文档。
- 位置: `scripts/gen_docs.py:338`

### `_facts`（function）— 源码第 376 行
- 职责: 直接从需求与直调台账数出来：需求条数、注册路由数、api.yaml 份数、直调清单。
- 位置: `scripts/gen_docs.py:376`

### `_routes_block`（function）— 源码第 399 行
- 职责: （无 docstring）
- 位置: `scripts/gen_docs.py:399`

### `_sync_facts`（function）— 源码第 408 行
- 职责: 把占位与清单块重算；返回与磁盘不一致的文档（write=False 时即 drift 清单）。
- 位置: `scripts/gen_docs.py:408`

### `generate`（function）— 源码第 428 行
- 职责: 全量生成/比对。返回 {drift, missing, stale_hash, stale_symbols, orphans, stats}。
- 位置: `scripts/gen_docs.py:428`

### `scan`（function）— 源码第 495 行
- 职责: 文档同步的唯一扫描口：结构化问题清单（C-01 把 gate_docsync 并进来）。
- 位置: `scripts/gen_docs.py:495`

### `main`（function）— 源码第 528 行
- 职责: （无 docstring）
- 位置: `scripts/gen_docs.py:528`
