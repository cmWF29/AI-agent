---
source: scripts/compact_sessions.py
hash: 1633a7874bcb3408673056dbf3933948cc1133b809208644af2a36ff32e8f2a4
symbols:
- _policy
- _pointer
- _plan
- _dump
- _write
- main
generated: gen_docs.py v1
updated_at: '2026-12-06T20:52:45'
---

# compact_sessions.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 职责/入参出参/副作用/依赖/不变量/关联需求由人工在下方补充；生成器只提取 docstring 与符号。

## 概览

存量会话瘦身：把旧版内联的上游报文导出到 wire 旁路，再换成指针；随后切分活跃段/冷存档。

## 符号

### `_policy`（function）
- 职责: keep/max_bytes/路径模板都取配置默认值；命令行只做显式覆盖。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_pointer`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_plan`（function）
- 职责: 算一份会话文件的迁移计划：导出哪些行、记录怎么写、要不要切冷段。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_dump`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_write`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `main`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充
