---
source: ai_new/modules/agent/artifacts/private/_pure.py
hash: 536634abd99c673c686c70b9929e3434df1183aec27eadcc325df0e1e4e00e7f
symbols:
- _bad
- base
- rel
- written
- viewed
- hidden
- screen
- statsp
- classify
- entry
- index_upsert
- index_purge
- group
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:19'
---

# _pure.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 职责/入参出参/副作用/依赖/不变量/关联需求由人工在下方补充；生成器只提取 docstring 与符号。

## 概览

交付件纯函数：分层前缀、越界防护、读取成形。不碰盘。

## 符号

### `_bad`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `base`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `rel`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `written`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `viewed`（function）
- 职责: 读取视图：可按字符分页，长文让调用方 offset/limit 分页核验。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `hidden`（function）
- 职责: 运行时内部件（任意 `.` 开头的路径段）不进清单：锁、临时件、缓存都不是交付件。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `screen`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `statsp`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `classify`（function）
- 职责: 校验文档类型与来源枚举；缺省 doc_kind=artifact、source=llm。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `entry`（function）
- 职责: 清单条目成形：文档恒 category=document。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `index_upsert`（function）
- 职责: 旧清单 entries + 新条目 → 按 path 去重合并；已有条目保留 created，刷新 updated/name。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `index_purge`（function）
- 职责: 剔除归属前缀或归属字段下的条目；删项目/工单目录后清清单用。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `group`（function）
- 职责: 清单条目 → 公共/项目/工单三级归属树；纯分组，不读正文。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充
