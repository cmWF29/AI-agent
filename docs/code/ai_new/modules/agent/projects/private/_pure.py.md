---
source: ai_new/modules/agent/projects/private/_pure.py
hash: 3fcd1230d01ea4a8b655c79273aaf101ffa479ddb0c8b6abc9b69451b227721d
symbols:
- build
- view
- present
- tree
- _ticket_view
- screen
- guard_archive
- guard_writable
- archive
- renamed
- rooted
- missing
- conflict
- deleted
- record_path
- _clean_list
- override_parts
- toggle_override
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:20'
---

# _pure.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent-projects.md 尚未写，按 docs/design/README.md 模板补）

## 概览

项目模块的纯函数：输入数据，输出数据。不读盘、不取时间、不发请求。

## 符号

### `build`（function）— 源码第 5 行
- 职责: 造一条项目档案：id/name/created 由调用方给（id 来自 store，created 来自 clock）。
- 位置: `ai_new/modules/agent/projects/private/_pure.py:5`

### `view`（function）— 源码第 21 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/projects/private/_pure.py:21`

### `present`（function）— 源码第 29 行
- 职责: 读档后定型：缺档案返 not_found 形状，否则返视图。分支在模块内部，需求不写 when。
- 位置: `ai_new/modules/agent/projects/private/_pure.py:29`

### `tree`（function）— 源码第 37 行
- 职责: 项目 → 工单两级归组：项目行与工单行都由需求取来，这里只分组成形。
- 位置: `ai_new/modules/agent/projects/private/_pure.py:37`

### `_ticket_view`（function）— 源码第 75 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/projects/private/_pure.py:75`

### `screen`（function）— 源码第 82 行
- 职责: 列表：rows 是档案记录列表，这里只挑要露出的字段；非档案文件（如 messages.yaml 文案模板）
- 位置: `ai_new/modules/agent/projects/private/_pure.py:82`

### `guard_archive`（function）— 源码第 90 行
- 职责: 归档前置：项目里还有没结单的工单就不许归档。
- 位置: `ai_new/modules/agent/projects/private/_pure.py:90`

### `guard_writable`（function）— 源码第 108 行
- 职责: 归档后只读：改名、启停、删除、建单、发消息一律拒绝。
- 位置: `ai_new/modules/agent/projects/private/_pure.py:108`

### `archive`（function）— 源码第 120 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/projects/private/_pure.py:120`

### `renamed`（function）— 源码第 128 行
- 职责: 改名后的档案：换 id/name，created/archived 原样保留。
- 位置: `ai_new/modules/agent/projects/private/_pure.py:128`

### `rooted`（function）— 源码第 137 行
- 职责: 写入项目根路径：只替换 root 与 updated，其余档案字段原样保留。
- 位置: `ai_new/modules/agent/projects/private/_pure.py:137`

### `missing`（function）— 源码第 148 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/projects/private/_pure.py:148`

### `conflict`（function）— 源码第 155 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/projects/private/_pure.py:155`

### `deleted`（function）— 源码第 162 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/projects/private/_pure.py:162`

### `record_path`（function）— 源码第 166 行
- 职责: 项目档案落盘相对路径：模板由需求层配置表给出，纯函数只填参。
- 位置: `ai_new/modules/agent/projects/private/_pure.py:166`

### `_clean_list`（function）— 源码第 179 行
- 职责: 清单逐项转字符串、去空白、去空项、保序去重；形状规整归项目模块。
- 位置: `ai_new/modules/agent/projects/private/_pure.py:179`

### `override_parts`（function）— 源码第 189 行
- 职责: 项目档案 → 四类禁用 id/name 清单；档案或缺字段缺省空清单（全启用）。
- 位置: `ai_new/modules/agent/projects/private/_pure.py:189`

### `toggle_override`（function）— 源码第 196 行
- 职责: 按项目档案翻转某类条目启停：启用移出禁用清单，禁用加入；去重保序，不回写公共库。
- 位置: `ai_new/modules/agent/projects/private/_pure.py:196`
