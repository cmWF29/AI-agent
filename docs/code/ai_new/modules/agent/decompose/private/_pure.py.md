---
source: ai_new/modules/agent/decompose/private/_pure.py
hash: 38bd2abd6b3e37e43ec42cc1820e0f8cecf05e0e897d5a8383b90f7beecd1279
symbols:
- _split_frontmatter
- _parse_meta_lines
- _req_package
- _as_list
- safe_pkg
- tool_defs
- parse_skill_doc
- _names
- promptize
- _norm_deps
- _norm_tool
- _norm_check
- parse
- install_parts
- install_effects
- _scan_limits
- _segments
- scan_bundle
- env_probe
- dep_plan
- audit_record
- register_guard
- idempotent_key
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:19'
---

# _pure.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent-decompose.md 尚未写，按 docs/design/README.md 模板补）

## 概览

拆解纯函数：包内容解析、提示词成形、模型返回成形、入库记录映射。

## 符号

### `_split_frontmatter`（function）— 源码第 16 行
- 职责: 拆出 frontmatter 行与正文；没有头部分隔符时整段算正文。
- 位置: `ai_new/modules/agent/decompose/private/_pure.py:16`

### `_parse_meta_lines`（function）— 源码第 31 行
- 职责: 极简 frontmatter 键值解析：顶层键平铺，缩进键归 metadata。不做类型转换。
- 位置: `ai_new/modules/agent/decompose/private/_pure.py:31`

### `_req_package`（function）— 源码第 53 行
- 职责: requirements 一行 → 包名；剥版本约束、注释与环境标记。
- 位置: `ai_new/modules/agent/decompose/private/_pure.py:53`

### `_as_list`（function）— 源码第 65 行
- 职责: 文本按换行/逗号拆清单；本就是列表就逐项转字符串。
- 位置: `ai_new/modules/agent/decompose/private/_pure.py:65`

### `safe_pkg`（function）— 源码第 86 行
- 职责: 校验待装 pip 包名：剥版本约束，拒掉含注入字符或环境标记的写法。
- 位置: `ai_new/modules/agent/decompose/private/_pure.py:86`

### `tool_defs`（function）— 源码第 113 行
- 职责: 拆解循环可调用的受限工具定义（供 ReAct 生成 function schema）。
- 位置: `ai_new/modules/agent/decompose/private/_pure.py:113`

### `parse_skill_doc`（function）— 源码第 138 行
- 职责: 包文本 → 结构化元数据：标识/说明、Python 依赖、脚本资源清单。
- 位置: `ai_new/modules/agent/decompose/private/_pure.py:138`

### `_names`（function）— 源码第 163 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/decompose/private/_pure.py:163`

### `promptize`（function）— 源码第 167 行
- 职责: 把系统提示词、包内容与现有工具名单拼成对话消息；成形规则归拆解模块。
- 位置: `ai_new/modules/agent/decompose/private/_pure.py:167`

### `_norm_deps`（function）— 源码第 204 行
- 职责: 依赖声明归一为四类清单；resources 另记脚本资源。
- 位置: `ai_new/modules/agent/decompose/private/_pure.py:204`

### `_norm_tool`（function）— 源码第 217 行
- 职责: 模型给的新工具定义 → 成形记录；与现有工具重名的不算新工具。
- 位置: `ai_new/modules/agent/decompose/private/_pure.py:217`

### `_norm_check`（function）— 源码第 244 行
- 职责: 模型给的交付件检查项 → 岗位记录里的契约检查对象；裸文本收成 note 备注。
- 位置: `ai_new/modules/agent/decompose/private/_pure.py:244`

### `parse`（function）— 源码第 270 行
- 职责: 模型返回对象 → 结构化草稿；引用现有工具核对白名单，新工具定义成形。
- 位置: `ai_new/modules/agent/decompose/private/_pure.py:270`

### `install_parts`（function）— 源码第 318 行
- 职责: 模型成形的拆解草稿 → 一个 Skill 单元的入库记录：岗位 + 流程 + 工具 + Skill 条目。
- 位置: `ai_new/modules/agent/decompose/private/_pure.py:318`

### `install_effects`（function）— 源码第 371 行
- 职责: 成形的 Skill 单元 + 现有四库字典 → 落盘 effects；产物无效则不产出任何写盘动作。
- 位置: `ai_new/modules/agent/decompose/private/_pure.py:371`

### `_scan_limits`（function）— 源码第 420 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/decompose/private/_pure.py:420`

### `_segments`（function）— 源码第 428 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/decompose/private/_pure.py:428`

### `scan_bundle`（function）— 源码第 432 行
- 职责: 不可信包清单安全校验：白名单后缀、路径穿越 / 绝对路径 / 符号链接逃逸、大小与数量上限。
- 位置: `ai_new/modules/agent/decompose/private/_pure.py:432`

### `env_probe`（function）— 源码第 503 行
- 职责: 从包声明的运行时 / 依赖推导缺失命令与环境变量；纯计算，不碰主机。
- 位置: `ai_new/modules/agent/decompose/private/_pure.py:503`

### `dep_plan`（function）— 源码第 524 行
- 职责: requirements 清单 ∩ 已装快照 → 缺失清单与固定 argv 安装计划。
- 位置: `ai_new/modules/agent/decompose/private/_pure.py:524`

### `audit_record`（function）— 源码第 556 行
- 职责: 组装一条拆解审计条目：来源 / 许可证 / 版本 / 时间 / 包清单 / 依赖与结果。
- 位置: `ai_new/modules/agent/decompose/private/_pure.py:556`

### `register_guard`（function）— 源码第 576 行
- 职责: 生成物与既有库 / builtin 的冲突判定：builtin 核心字段受保护，只允许新增或覆盖非 builtin。
- 位置: `ai_new/modules/agent/decompose/private/_pure.py:576`

### `idempotent_key`（function）— 源码第 623 行
- 职责: 同一 skill 标识 + 版本 → 标识与版本归一；摘要由路由层走 codec.digest。
- 位置: `ai_new/modules/agent/decompose/private/_pure.py:623`
