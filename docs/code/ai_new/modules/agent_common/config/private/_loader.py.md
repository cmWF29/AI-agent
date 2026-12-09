---
source: ai_new/modules/agent_common/config/private/_loader.py
hash: 0cb85df08427c8199f6fbf657a4962b02222c712ba2a40c6dea2d932220ba19d
symbols:
- _data_dir
- setup
- _apply_env
- get
- set_value
- redacted
- _route_get
- _route_explain
- _route_set_value
- _config_path
- _read
- _write
- _deep_merge
- _nested_get
- _nested_set
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:21'
---

# _loader.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_common-config.md 尚未写，按 docs/design/README.md 模板补）

## 概览

配置实现：默认值 + 用户覆盖，深合并 dict。

## 符号

### `_data_dir`（function）— 源码第 24 行
- 职责: config 自己的数据目录（装配期还没有 ctx.storage，所以纯路径推导）。
- 位置: `ai_new/modules/agent_common/config/private/_loader.py:24`

### `setup`（function）— 源码第 34 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/config/private/_loader.py:34`

### `_apply_env`（function）— 源码第 51 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/config/private/_loader.py:51`

### `get`（function）— 源码第 61 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/config/private/_loader.py:61`

### `set_value`（function）— 源码第 66 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/config/private/_loader.py:66`

### `redacted`（function）— 源码第 72 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/config/private/_loader.py:72`

### `_route_get`（function）— 源码第 87 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/config/private/_loader.py:87`

### `_route_explain`（function）— 源码第 96 行
- 职责: 把"藏起来的运行时参数"摊开：说明与分组来自 params.yaml，值现读当前配置。
- 位置: `ai_new/modules/agent_common/config/private/_loader.py:96`

### `_route_set_value`（function）— 源码第 113 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/config/private/_loader.py:113`

### `_config_path`（function）— 源码第 124 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/config/private/_loader.py:124`

### `_read`（function）— 源码第 128 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/config/private/_loader.py:128`

### `_write`（function）— 源码第 138 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/config/private/_loader.py:138`

### `_deep_merge`（function）— 源码第 145 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/config/private/_loader.py:145`

### `_nested_get`（function）— 源码第 155 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/config/private/_loader.py:155`

### `_nested_set`（function）— 源码第 164 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/config/private/_loader.py:164`
