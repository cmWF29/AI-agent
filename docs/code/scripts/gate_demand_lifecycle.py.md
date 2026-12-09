---
source: scripts/gate_demand_lifecycle.py
hash: a2b316c2f60033f04bb18f093a45e8bc5d8de397387e5387ab9060f47004b856
symbols:
- _load
- _demands
- entry_demands
- _hook_evidence
- scan
- self_test
- main
generated: gen_docs.py v1
updated_at: '2026-11-27T11:01:19'
---

# gate_demand_lifecycle.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 职责/入参出参/副作用/依赖/不变量/关联需求由人工在下方补充；生成器只提取 docstring 与符号。

## 概览

需求生命周期门禁：入口写需求必须声明"做完没有"，异步交接必须有消费者。

## 符号

### `_load`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_demands`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `entry_demands`（function）
- 职责: 视图真正能触发的写需求：表单 submit + composer submit。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_hook_evidence`（function）
- 职责: event -> {'point': [file], 'emit': [file]}，只看生产代码。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `scan`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `self_test`（function）
- 职责: 三态自检：缺 completion、完整链路、消费者被删。样本必须落在 scan() 真实读取的路径下，
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `main`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充
