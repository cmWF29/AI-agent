---
source: ai_new/modules/agent_common/store/private/_panel.py
hash: 3bbec5d267b5ae6fbeb8c7019368fc4b5ac1f2447acc844d84ea7fe5075b2fa8
symbols:
- module_dir
- modules_root
- module_data
- __init__
- dir
- path
- json_read
- json_write
- yaml_read
- yaml_write
- read_text
- write_text
- list_dir
- exists
- is_dir
- stat_size
- stat_mtime
- glob
- walk
- dirs
- read_bytes
- write_bytes
- _meta_rel
- _lock_path
- write_text_locked
- append_text_locked
- revision
- remove
- __init__
- next_seq
- own
- repo_text
- path
- safe_id
- now_iso
- _dir_of
- _p
- _guard
- _guard_pattern
- _route_id
- _route_next_seq
- _route_exists
- _route_read
- _route_cas
- _merge_lists
- _route_write
- _route_update
- _route_remove
- _route_glob
- _route_walk
- _route_walk_text
- _route_read_text
- _route_write_text
- _route_write_workspace_text
- _route_append_text
- _route_doc_revision
- _route_remove_dir
- _route_read_bytes
- _route_write_bytes
- _route_workspace
- _route_resolve_doc
- _route_doc_lock_capability
- _route_clean_tmp
- _route_archive
- setup
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:22'
---

# _panel.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：docs/design/agent_common-store.md

## 概览

存储面板：挂在 ctx.storage 上的能力。

## 符号

### `module_dir`（function）— 源码第 45 行
- 职责: 文件所属模块的目录：往上走到最高的、仍带 __init__.py 的那层包。
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:45`

### `modules_root`（function）— 源码第 61 行
- 职责: 仓库里的 modules 根（部署布局的相对基准）。
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:61`

### `module_data`（function）— 源码第 77 行
- 职责: 模块自己的数据目录（纯路径推导，不需要 ctx）。
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:77`

### `__init__`（method）— 源码第 109 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:109`

### `dir`（method）— 源码第 119 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:119`

### `path`（method）— 源码第 129 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:129`

### `json_read`（method）— 源码第 139 行
- 职责: 解析不是存储的事：读字节归我，认格式归 codec。
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:139`

### `json_write`（method）— 源码第 154 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:154`

### `yaml_read`（method）— 源码第 165 行
- 职责: 解析不是存储的事：读字节归我，认格式归 codec（YAML）。
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:165`

### `yaml_write`（method）— 源码第 178 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:178`

### `read_text`（method）— 源码第 190 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:190`

### `write_text`（method）— 源码第 196 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:196`

### `list_dir`（method）— 源码第 202 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:202`

### `exists`（method）— 源码第 216 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:216`

### `is_dir`（method）— 源码第 222 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:222`

### `stat_size`（method）— 源码第 228 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:228`

### `stat_mtime`（method）— 源码第 241 行
- 职责: 最后修改时刻（秒）；文件不在就回 0。
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:241`

### `glob`（method）— 源码第 258 行
- 职责: 相对路径匹配（posix 写法），返回排序后的相对路径。
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:258`

### `walk`（method）— 源码第 270 行
- 职责: 递归列出文件（相对路径）；目录不存在时返回空。
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:270`

### `dirs`（method）— 源码第 286 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:286`

### `read_bytes`（method）— 源码第 300 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:300`

### `write_bytes`（method）— 源码第 306 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:306`

### `_meta_rel`（method）— 源码第 313 行
- 职责: 文档侧车元数据路径：``<doc>.meta.yaml``。
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:313`

### `_lock_path`（method）— 源码第 319 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:319`

### `write_text_locked`（method）— 源码第 324 行
- 职责: 覆盖写：跨进程锁 → 进程内锁 → 原子改名。
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:324`

### `append_text_locked`（method）— 源码第 331 行
- 职责: 追加写：跨进程锁 → 进程内锁 → 读全量 + 原子改名。
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:331`

### `revision`（method）— 源码第 338 行
- 职责: 加锁临界区内做「读元数据 → 令牌校验 → 落正文 → 记修订历史」。
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:338`

### `remove`（method）— 源码第 391 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:391`

### `__init__`（method）— 源码第 419 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:419`

### `next_seq`（method）— 源码第 425 行
- 职责: AtomicAdd 发号：按桶返回单调递增序号。
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:425`

### `own`（method）— 源码第 440 行
- 职责: 某个模块自己的数据目录（调用方传自己的 __file__）。
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:440`

### `repo_text`（method）— 源码第 447 行
- 职责: 读仓库内只读文本：只放行源码与 docs/code 镜像，拒绝越界路径。
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:447`

### `path`（method）— 源码第 471 行
- 职责: 配置里的部署路径（TLS 证书这类），不是模块数据。
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:471`

### `safe_id`（method）— 源码第 483 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:483`

### `now_iso`（method）— 源码第 489 行
- 职责: 现在几点了不是存储的事：时间归 clock。
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:489`

### `_dir_of`（function）— 源码第 500 行
- 职责: `agent/knowledge` 这种模块名 → 它的数据目录（部署搬根时跟着走）。
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:500`

### `_p`（function）— 源码第 514 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:514`

### `_guard`（function）— 源码第 518 行
- 职责: 路径边界闸：越界/注入片段直接抛结构化 ApiError，不放行进文件 IO。
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:518`

### `_guard_pattern`（function）— 源码第 527 行
- 职责: glob/walk 系列的 pattern 闸：通配符放行，越界片段按路径同规格拒绝。
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:527`

### `_route_id`（function）— 源码第 535 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:535`

### `_route_next_seq`（function）— 源码第 539 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:539`

### `_route_exists`（function）— 源码第 543 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:543`

### `_route_read`（function）— 源码第 548 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:548`

### `_route_cas`（function）— 源码第 561 行
- 职责: 比较并交换 JSON/YAML 记录：跨进程锁内比对当前值，只有仍等于 expected 才落盘。
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:561`

### `_merge_lists`（function）— 源码第 595 行
- 职责: 把旧档里只增不减的列表并进新值：旧项在前，按值去重。
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:595`

### `_route_write`（function）— 源码第 614 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:614`

### `_route_update`（function）— 源码第 649 行
- 职责: 锁内读改写的原子提交：按当前盘上记录调纯函数，算完立即落盘。
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:649`

### `_route_remove`（function）— 源码第 684 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:684`

### `_route_glob`（function）— 源码第 693 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:693`

### `_route_walk`（function）— 源码第 711 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:711`

### `_route_walk_text`（function）— 源码第 732 行
- 职责: 整树取文本：返回 [{path, text}]，给知识检索/注入这类按原文匹配的场景。
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:732`

### `_route_read_text`（function）— 源码第 756 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:756`

### `_route_write_text`（function）— 源码第 765 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:765`

### `_route_write_workspace_text`（function）— 源码第 776 行
- 职责: 写项目工作区文本：ticket 会话落 <root>/tickets/<id>/<path>，并镜像到 artifacts 模块。
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:776`

### `_route_append_text`（function）— 源码第 813 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:813`

### `_route_doc_revision`（function）— 源码第 820 行
- 职责: 文档修订闭环：加锁校验令牌 → 落正文 → 记历史；冲突回 409，不覆盖。
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:820`

### `_route_remove_dir`（function）— 源码第 831 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:831`

### `_route_read_bytes`（function）— 源码第 841 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:841`

### `_route_write_bytes`（function）— 源码第 852 行
- 职责: 二进制写入：给 hex 就按 hex，给 value 就按 base64。
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:852`

### `_route_workspace`（function）— 源码第 865 行
- 职责: 只读：解析项目工作区（含 ticket 子目录）各层绝对目录并做越界校验；不写盘。
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:865`

### `_route_resolve_doc`（function）— 源码第 870 行
- 职责: 只读：校验文档相对路径落在模块数据根之内，返回 realpath；不写盘。
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:870`

### `_route_doc_lock_capability`（function）— 源码第 875 行
- 职责: 文档锁档位上报：进程内锁具备，跨进程 OS 锁未落地，不冒充已支持。
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:875`

### `_route_clean_tmp`（function）— 源码第 880 行
- 职责: 断电/崩溃回收：删掉原子写留下的孤儿 `.tmp`。
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:880`

### `_route_archive`（function）— 源码第 896 行
- 职责: 把给定模块的数据目录打成 zip，落在该模块自己的 exports 下。
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:896`

### `setup`（function）— 源码第 930 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/store/private/_panel.py:930`
