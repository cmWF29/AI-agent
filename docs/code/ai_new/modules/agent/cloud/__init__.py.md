---
source: ai_new/modules/agent/cloud/__init__.py
hash: 5e266e72885d7ef6f01103f4ec6ff54686fceae34944b4cfb75fe605d442a901
symbols:
- setup
- _cfg
- _msg
- _doc
- _load_state
- _state_effect
- _json_line
- _audit_effect
- _audit
- _err
- _denied
- _resume_path
- _load_resume
- _resume_write_effect
- _resume_remove_effect
- _route_providers
- _route_profile_save
- _route_profile_list
- _route_profile_get
- _route_profile_switch
- _route_profile_delete
- _load_profile
- _provider_for
- _revalidate_endpoint
- _route_connection_test
- _route_probe_roundtrip
- _jitter_fraction
- _mtime
- _read_entry_bytes
- _collect_entries
- _manifest_doc
- _remote_manifest
- _remote_entries
- _route_sync_plan
- _route_sync_run
- _route_status
- _route_project_status
- _route_audit_list
- _register_tools
- _tool_fn
- _session_caller
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:19'
---

# __init__.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent-cloud.md 尚未写，按 docs/design/README.md 模板补）

## 概览

全局云端资料库：通用存储适配层 + 增量同步 + 公共级配置岗位。

## 符号

### `setup`（function）— 源码第 24 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/__init__.py:24`

### `_cfg`（function）— 源码第 48 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/__init__.py:48`

### `_msg`（function）— 源码第 53 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/__init__.py:53`

### `_doc`（function）— 源码第 58 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/__init__.py:58`

### `_load_state`（function）— 源码第 78 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/__init__.py:78`

### `_state_effect`（function）— 源码第 89 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/__init__.py:89`

### `_json_line`（function）— 源码第 93 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/__init__.py:93`

### `_audit_effect`（function）— 源码第 98 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/__init__.py:98`

### `_audit`（function）— 源码第 103 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/__init__.py:103`

### `_err`（function）— 源码第 118 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/__init__.py:118`

### `_denied`（function）— 源码第 122 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/__init__.py:122`

### `_resume_path`（function）— 源码第 130 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/__init__.py:130`

### `_load_resume`（function）— 源码第 134 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/__init__.py:134`

### `_resume_write_effect`（function）— 源码第 143 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/__init__.py:143`

### `_resume_remove_effect`（function）— 源码第 149 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/__init__.py:149`

### `_route_providers`（function）— 源码第 155 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/__init__.py:155`

### `_route_profile_save`（function）— 源码第 159 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/__init__.py:159`

### `_route_profile_list`（function）— 源码第 211 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/__init__.py:211`

### `_route_profile_get`（function）— 源码第 217 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/__init__.py:217`

### `_route_profile_switch`（function）— 源码第 225 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/__init__.py:225`

### `_route_profile_delete`（function）— 源码第 243 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/__init__.py:243`

### `_load_profile`（function）— 源码第 268 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/__init__.py:268`

### `_provider_for`（function）— 源码第 273 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/__init__.py:273`

### `_revalidate_endpoint`（function）— 源码第 280 行
- 职责: 运行时复检端点：保存后配置/白名单可能变化；非法交回校验错误码。
- 位置: `ai_new/modules/agent/cloud/__init__.py:280`

### `_route_connection_test`（function）— 源码第 287 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/__init__.py:287`

### `_route_probe_roundtrip`（function）— 源码第 319 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/__init__.py:319`

### `_jitter_fraction`（function）— 源码第 366 行
- 职责: [0,1) 抖动系数：随机令牌经摘要映射；随机数能力归 codec，本层不自持 RNG。
- 位置: `ai_new/modules/agent/cloud/__init__.py:366`

### `_mtime`（function）— 源码第 377 行
- 职责: best-effort 取本地文件 mtime（epoch 秒）；解析/stat 失败记 0。
- 位置: `ai_new/modules/agent/cloud/__init__.py:377`

### `_read_entry_bytes`（function）— 源码第 389 行
- 职责: 按清单条目回读本地字节：原始件读模块路径；压缩件走 archive 只读接缝。
- 位置: `ai_new/modules/agent/cloud/__init__.py:389`

### `_collect_entries`（function）— 源码第 406 行
- 职责: 扫描策略类别内的本地文件，合并 archive 压缩索引，形成本地清单（含 mtime）。
- 位置: `ai_new/modules/agent/cloud/__init__.py:406`

### `_manifest_doc`（function）— 源码第 456 行
- 职责: 远端权威清单：对象键 → 摘要/大小/类别/修改时间；只含本地受管对象。
- 位置: `ai_new/modules/agent/cloud/__init__.py:456`

### `_remote_manifest`（function）— 源码第 470 行
- 职责: 读远端权威清单；缺失/损坏/不可达都显式返回，调用方回退本地缓存并标注来源。
- 位置: `ai_new/modules/agent/cloud/__init__.py:470`

### `_remote_entries`（function）— 源码第 499 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/__init__.py:499`

### `_route_sync_plan`（function）— 源码第 510 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/__init__.py:510`

### `_route_sync_run`（function）— 源码第 547 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/__init__.py:547`

### `_route_status`（function）— 源码第 747 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/__init__.py:747`

### `_route_project_status`（function）— 源码第 751 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/__init__.py:751`

### `_route_audit_list`（function）— 源码第 756 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/__init__.py:756`

### `_register_tools`（function）— 源码第 773 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/__init__.py:773`

### `_tool_fn`（function）— 源码第 810 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/__init__.py:810`

### `_session_caller`（function）— 源码第 819 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/__init__.py:819`
