---
source: ai_new/modules/agent_common/archive/private/_engine.py
hash: c5d5e106ef6cb9c146cf066833e11fc2efdc3ce7961c284d168db85e4510bc45
symbols:
- _unlink_once
- _unlink_retry
- _cache_singleton
- _metrics_singleton
- _config
- _modules_root
- _dir_of
- __init__
- _checksum
- scan
- policy_is_skipped
- _layer
- _cleanup_temp
- _compress_one
- _rel_of
- _module_of
- _register_raw
- ctx_now
- compress
- _record_for
- resolve_abs
- resolve_raw
- read_text
- read_bytes
- read_lines
- stats
- _messages
- metrics
- index_query
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:21'
---

# _engine.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_common-archive.md 尚未写，按 docs/design/README.md 模板补）

## 概览

压缩执行引擎：扫描候选 → 策略判定 → 原子压缩 → 校验 → 登记索引 → 清理临时。

## 符号

### `_unlink_once`（function）— 源码第 26 行
- 职责: 单次删除；单独成函数，平台分支用例可替换 IO 而不改真实 os.name。
- 位置: `ai_new/modules/agent_common/archive/private/_engine.py:26`

### `_unlink_retry`（function）— 源码第 31 行
- 职责: Windows 杀软/索引器短暂持有句柄时退避重试；最终失败仍抛出，不静默丢错。
- 位置: `ai_new/modules/agent_common/archive/private/_engine.py:31`

### `_cache_singleton`（function）— 源码第 47 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/archive/private/_engine.py:47`

### `_metrics_singleton`（function）— 源码第 59 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/archive/private/_engine.py:59`

### `_config`（function）— 源码第 68 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/archive/private/_engine.py:68`

### `_modules_root`（function）— 源码第 72 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/archive/private/_engine.py:72`

### `_dir_of`（function）— 源码第 79 行
- 职责: 模块数据目录：与 store 同一套镜像规则（AI_NEW_DATA 覆盖时按组/模块平铺）。
- 位置: `ai_new/modules/agent_common/archive/private/_engine.py:79`

### `__init__`（method）— 源码第 97 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/archive/private/_engine.py:97`

### `_checksum`（function）— 源码第 102 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/archive/private/_engine.py:102`

### `scan`（function）— 源码第 109 行
- 职责: 只读扫描：列出候选并给出冷热判定，不写盘。
- 位置: `ai_new/modules/agent_common/archive/private/_engine.py:109`

### `policy_is_skipped`（function）— 源码第 163 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/archive/private/_engine.py:163`

### `_layer`（function）— 源码第 167 行
- 职责: 归属层：public / project / ticket；按路径首段判定，缺省 public。
- 位置: `ai_new/modules/agent_common/archive/private/_engine.py:167`

### `_cleanup_temp`（function）— 源码第 177 行
- 职责: 清理同目录下本次压缩留下的临时文件；半截临时文件不许留存。
- 位置: `ai_new/modules/agent_common/archive/private/_engine.py:177`

### `_compress_one`（function）— 源码第 186 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/archive/private/_engine.py:186`

### `_rel_of`（function）— 源码第 260 行
- 职责: 绝对路径 → 相对 modules 根的路径（去掉 group/module/data 前缀）。
- 位置: `ai_new/modules/agent_common/archive/private/_engine.py:260`

### `_module_of`（function）— 源码第 271 行
- 职责: 从绝对路径反推 module 名（agent/logs 这种），供索引记录归属。
- 位置: `ai_new/modules/agent_common/archive/private/_engine.py:271`

### `_register_raw`（function）— 源码第 281 行
- 职责: 把未压缩候选登记进索引（status=raw）；已归档条目不覆盖。
- 位置: `ai_new/modules/agent_common/archive/private/_engine.py:281`

### `ctx_now`（function）— 源码第 309 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/archive/private/_engine.py:309`

### `compress`（function）— 源码第 314 行
- 职责: 编排压缩：显式 paths 优先；否则压缩扫描判定为冷的全部候选。
- 位置: `ai_new/modules/agent_common/archive/private/_engine.py:314`

### `_record_for`（function）— 源码第 346 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/archive/private/_engine.py:346`

### `resolve_abs`（function）— 源码第 351 行
- 职责: 按绝对路径读原始字节：原文在就读原文；不在则按索引读压缩流并校验。
- 位置: `ai_new/modules/agent_common/archive/private/_engine.py:351`

### `resolve_raw`（function）— 源码第 408 行
- 职责: 按 (module, rel) 解析，转发到绝对路径出口。
- 位置: `ai_new/modules/agent_common/archive/private/_engine.py:408`

### `read_text`（function）— 源码第 413 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/archive/private/_engine.py:413`

### `read_bytes`（function）— 源码第 421 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/archive/private/_engine.py:421`

### `read_lines`（function）— 源码第 430 行
- 职责: 按行区间读：start/end/limit 裁剪；不解压整文件进多行列表之外的副本。
- 位置: `ai_new/modules/agent_common/archive/private/_engine.py:430`

### `stats`（function）— 源码第 449 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/archive/private/_engine.py:449`

### `_messages`（function）— 源码第 461 行
- 职责: 模块文案台账：读不到就退化成空表，不阻断观测。
- 位置: `ai_new/modules/agent_common/archive/private/_engine.py:461`

### `metrics`（function）— 源码第 467 行
- 职责: 观测面汇总：压缩台账 + 解压时延分位 + 缓存命中，全部由真实样本 / 台账计算。
- 位置: `ai_new/modules/agent_common/archive/private/_engine.py:467`

### `index_query`（function）— 源码第 510 行
- 职责: 索引只读查询：按类别 / 年龄过滤，返回已压缩与未压缩两类条目。
- 位置: `ai_new/modules/agent_common/archive/private/_engine.py:510`
