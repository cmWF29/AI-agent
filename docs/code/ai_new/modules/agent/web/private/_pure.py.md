---
source: ai_new/modules/agent/web/private/_pure.py
hash: 086c8c133796fa096fb59b7c55f2d634a99fbf3028bc63c9acede338c1e559a9
symbols:
- rel
- mime
- gate
- info
- console_path
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:21'
---

# _pure.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent-web.md 尚未写，按 docs/design/README.md 模板补）

## 概览

控制台纯函数：路径合法化、MIME 猜测、清单成形。读盘归 store。

## 符号

### `rel`（function）— 源码第 12 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/private/_pure.py:12`

### `mime`（function）— 源码第 17 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/private/_pure.py:17`

### `gate`（function）— 源码第 23 行
- 职责: 静态资源的登录门槛：页面与数据文件要登录，登录页和无数据的壳资源放行。
- 位置: `ai_new/modules/agent/web/private/_pure.py:23`

### `info`（function）— 源码第 39 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/private/_pure.py:39`

### `console_path`（function）— 源码第 44 行
- 职责: 控制台资源相对路径：模板由需求层配置表给出，纯函数只填参。
- 位置: `ai_new/modules/agent/web/private/_pure.py:44`
