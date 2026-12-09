---
source: ai_new/modules/agent_common/api/private/_gen.py
hash: e179d68aa18f01926309337de110173c2c911a25e1a0d65c573403e5ab77bf88
symbols:
- data_dir
- groups_of
- modules_of
- route_literals
- build
- compile_transport
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:21'
---

# _gen.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_common-api.md 尚未写，按 docs/design/README.md 模板补）

## 概览

把部署意图编译成运行时通信绑定：代码是模板，绑定是产物。

## 符号

### `data_dir`（function）— 源码第 33 行
- 职责: api 自己的数据目录（编译可以在装配之前跑，所以纯路径推导）。
- 位置: `ai_new/modules/agent_common/api/private/_gen.py:33`

### `groups_of`（function）— 源码第 42 行
- 职责: 模块组：优先按给定 root 找；root 不是仓库布局（如测试的临时数据根）时退回源码树。
- 位置: `ai_new/modules/agent_common/api/private/_gen.py:42`

### `modules_of`（function）— 源码第 50 行
- 职责: 模块清单：组下面的一层目录，组本身不是模块。
- 位置: `ai_new/modules/agent_common/api/private/_gen.py:50`

### `route_literals`（function）— 源码第 60 行
- 职责: 源码里出现的、形如 `模块.函数` 的字符串（用来核对编译结果是否覆盖调用）。
- 位置: `ai_new/modules/agent_common/api/private/_gen.py:60`

### `build`（function）— 源码第 79 行
- 职责: 返回绑定记录（纯函数：同一输入必得同一输出）。
- 位置: `ai_new/modules/agent_common/api/private/_gen.py:79`

### `compile_transport`（function）— 源码第 131 行
- 职责: 把部署意图编译成绑定文件；返回统一的 envelope（服务与命令行共用）。
- 位置: `ai_new/modules/agent_common/api/private/_gen.py:131`
