---
source: ai_new/modules/agent/sessions/private/_archive.py
hash: d7ae49a3def9e3f840dd0e566d950c120762944880c006859c6a65b81729157b
symbols:
- archive_path
- _weight
- archive_split
- archive_merge
- wire_strip
- archive_hits
generated: gen_docs.py v1
updated_at: '2026-12-06T20:52:38'
---

# _archive.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 职责/入参出参/副作用/依赖/不变量/关联需求由人工在下方补充；生成器只提取 docstring 与符号。

## 概览

会话归档纯函数：活跃段/冷存档切分、合并回读、内联报文瘦身、冷段检索。

## 符号

### `archive_path`（function）
- 职责: 冷存档落盘路径：模板由调用方给出，本函数只填 id/seq。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_weight`（function）
- 职责: 一条消息的体量：正文 + 工具调用参数。报文指针已不含正文，不再单独计。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `archive_split`（function）
- 职责: 按条数上限与字节上限切分：最近消息留活跃段，更早的整段移入冷存档。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `archive_merge`（function）
- 职责: 回读：按 seq 升序把冷段拼回活跃段，得到完整消息序列。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `wire_strip`（function）
- 职责: 内联报文瘦身：把消息里的 request/response 正文换成指针摘要。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `archive_hits`（function）
- 职责: 冷段关键词检索：返回与 session_recall 同形的命中片段。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充
