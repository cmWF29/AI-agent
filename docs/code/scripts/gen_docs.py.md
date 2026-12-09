---
source: scripts/gen_docs.py
hash: 0eacb677c4a9f46ddc06109e1e65f82344273427c5b5f0a3b3cd19cc6419ef0c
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
> 职责/入参出参/副作用/依赖/不变量/关联需求由人工在下方补充；生成器只提取 docstring 与符号。

## 概览

源码文档幂等生成器：每个源码文件一份 `docs/code/<镜像路径>.md`，拆到函数/类级别。

## 符号

### `_is_relative_to`（function）
- 职责: Py3.8 兼容：Path.is_relative_to 到 3.9 才有，gen_docs 在 3.8 也要能跑。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_sha256`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_py_symbols`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_js_symbols`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_yaml_keys`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_safe_yaml`（function）
- 职责: 解析 yaml；失败返回 ({}, 错误信息)，不让门禁崩溃在并发改动的文件上。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_tracked`（function）
- 职责: 只把已入库文件当文档源：projects/logs/tickets 等运行期落盘 yaml 不进文档镜像。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_collect_sources`（function）
- 职责: 返回 [(rel, kind, src)]。kind: py / js / yaml。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_summary`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `render_doc`（function）
- 职责: 生成单篇文档。prev 为已有文档头（用于保留更新时间）。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_now_iso`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_doc_path`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `parse_doc`（function）
- 职责: 解析文档机读头；无头或坏头返回 None。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_index_group`（function）
- 职责: 源码按模块归组：首屏架构页先看模块，再展开到文件。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_index_entry`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_write_index`（function）
- 职责: 写机读索引；架构页只读它，不在请求时扫 500 份文档。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_facts`（function）
- 职责: 直接从需求与直调台账数出来：需求条数、注册路由数、api.yaml 份数、直调清单。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_routes_block`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_sync_facts`（function）
- 职责: 把占位与清单块重算；返回与磁盘不一致的文档（write=False 时即 drift 清单）。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `generate`（function）
- 职责: 全量生成/比对。返回 {drift, missing, stale_hash, stale_symbols, orphans, stats}。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `scan`（function）
- 职责: 文档同步的唯一扫描口：结构化问题清单（C-01 把 gate_docsync 并进来）。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `main`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充
