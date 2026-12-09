---
source: ai_new/modules/agent/library/private/_pure.py
hash: 2990a7a4421c4bbda9b130c352c7648b6cc8bc5517cb50619e1827260daae917
symbols:
- _glob_one
- _glob
- _glob_path
- _records
- _note_ok
- _check_desc
- _position
- reviewp
- _collect_ids
- _flatten_states
- _active_list
- _size_ok
- _check_missing
- _artifact_ok
- stage_contractp
- stage_refsp
- flow_to_statesp
- stage_apply_overridesp
- stage_conditionsp
- _stage_path
- _edge_verdict
- _path_excluded
- git_status_entries
- git_hash_paths
- git_fingerprints
- workspace_changes
- _stage_slice
- _hard_forbidden
- _git_sub
- _is_branch_cmd
- _is_git_write
- _is_force_push
- _is_write_cmd
- _python_code_writes
- _open_write_targets
- _is_command_evidence
- _ticket_in_name
- _work_branchp
- git_branch
- _is_ci_bypass
- _need_item
- stage_transitionp
- stage_forbiddenp
- stage_toolsp
- _next_tools
- stage_blockp
- flow_contextp
- stage_gapsp
- _gap_text
- _need_line
- prompt_blocks
- bind_tools
- positionp
- _disabled_skill_ids
- positionsp
- listp
- getp
- designp
- summaryp
- promptp
- prompt_fold
- checkp
- kind_file
- prompt_path
- save_record
- disabled_p
- skills_listp
- skill_statusp
- skill_uninstallp
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:19'
---

# _pure.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent-library.md 尚未写，按 docs/design/README.md 模板补）

## 概览

岗位库纯函数：种子与用户记录的合并、查询、成形。不读盘、不取时间。

## 符号

### `_glob_one`（function）— 源码第 4 行
- 职责: `*` `?` 通配，纯字符比较，不借标准库。
- 位置: `ai_new/modules/agent/library/private/_pure.py:4`

### `_glob`（function）— 源码第 21 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/library/private/_pure.py:21`

### `_glob_path`（function）— 源码第 27 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/library/private/_pure.py:27`

### `_records`（function）— 源码第 41 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/library/private/_pure.py:41`

### `_note_ok`（function）— 源码第 57 行
- 职责: 结论备注达标：存在至少一条达到最小长度的非空备注。
- 位置: `ai_new/modules/agent/library/private/_pure.py:57`

### `_check_desc`（function）— 源码第 74 行
- 职责: 单条流程检查规则翻成可读中文；形状来自 flows 记录，缺字段不报错。
- 位置: `ai_new/modules/agent/library/private/_pure.py:74`

### `_position`（function）— 源码第 96 行
- 职责: 岗位 = 系统提示词引用 + 红线/必做 + 工具清单 + 自己的状态机与验收检查。
- 位置: `ai_new/modules/agent/library/private/_pure.py:96`

### `reviewp`（function）— 源码第 131 行
- 职责: 一轮收尾评审：缺口清单 + 已回催次数 → 三态判定（纯计算，不带时钟）。
- 位置: `ai_new/modules/agent/library/private/_pure.py:131`

### `_collect_ids`（function）— 源码第 153 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/library/private/_pure.py:153`

### `_flatten_states`（function）— 源码第 171 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/library/private/_pure.py:171`

### `_active_list`（function）— 源码第 208 行
- 职责: 归一活跃状态集合：active 列表优先；否则回退单值 stage。
- 位置: `ai_new/modules/agent/library/private/_pure.py:208`

### `_size_ok`（function）— 源码第 217 行
- 职责: 文件字节下限：大小只认盘上/清单给出的 size，不从正文字数猜。
- 位置: `ai_new/modules/agent/library/private/_pure.py:217`

### `_check_missing`（function）— 源码第 228 行
- 职责: 单状态交付件条件判定：复用 glob/contains/note/artifact 规则，返回未达标项。
- 位置: `ai_new/modules/agent/library/private/_pure.py:228`

### `_artifact_ok`（function）— 源码第 273 行
- 职责: 真实写盘证据：去重后只统计达到字节下限的条目，再核条数。
- 位置: `ai_new/modules/agent/library/private/_pure.py:273`

### `stage_contractp`（function）— 源码第 286 行
- 职责: 状态机契约定形：states/stages 列表（可嵌套 children、可 ref 引用子流程）→ 路径索引、初始与终态集合。
- 位置: `ai_new/modules/agent/library/private/_pure.py:286`

### `stage_refsp`（function）— 源码第 304 行
- 职责: 子流程引用表：流程记录中 kind=process 的条目归成 {id: states}，供契约 ref 展开。
- 位置: `ai_new/modules/agent/library/private/_pure.py:304`

### `flow_to_statesp`（function）— 源码第 317 行
- 职责: 旧流程 nodes/edges 归一为状态机 states：边转 next 邻接，无出边者标终态。
- 位置: `ai_new/modules/agent/library/private/_pure.py:317`

### `stage_apply_overridesp`（function）— 源码第 330 行
- 职责: 动态并入状态机覆盖：add 增节点，remove 删节点及其出边，edges 追加邻接。
- 位置: `ai_new/modules/agent/library/private/_pure.py:330`

### `stage_conditionsp`（function）— 源码第 369 行
- 职责: 汇总活跃状态交付件条件缺口：各活跃状态 checks 跑落盘校验，不做语义判断。
- 位置: `ai_new/modules/agent/library/private/_pure.py:369`

### `_stage_path`（function）— 源码第 395 行
- 职责: 状态机最短路径：从 start 沿 next 走到 target，含两端；不可达返回 None。
- 位置: `ai_new/modules/agent/library/private/_pure.py:395`

### `_edge_verdict`（function）— 源码第 420 行
- 职责: 从迁移边 when 文案里取结构化验收条件：只认 `verdict=accepted/rejected/blocked`。
- 位置: `ai_new/modules/agent/library/private/_pure.py:420`

### `_path_excluded`（function）— 源码第 435 行
- 职责: 路径是否落在调用方显式给的通配里：与交付件 checks 同一套纯通配，不借标准库。
- 位置: `ai_new/modules/agent/library/private/_pure.py:435`

### `git_status_entries`（function）— 源码第 448 行
- 职责: 把 ``git status --porcelain=v1 -z`` 的输出拆成状态项，每项形如 ``XY 路径``。
- 位置: `ai_new/modules/agent/library/private/_pure.py:448`

### `git_hash_paths`（function）— 源码第 467 行
- 职责: 从状态项里挑出要算内容指纹的路径：没被删除、没在冲突里、不是目录项的变更。
- 位置: `ai_new/modules/agent/library/private/_pure.py:467`

### `git_fingerprints`（function）— 源码第 482 行
- 职责: 把 ``git hash-object --stdin-paths`` 的输出对回输入路径：路径 → 内容指纹。
- 位置: `ai_new/modules/agent/library/private/_pure.py:482`

### `workspace_changes`（function）— 源码第 497 行
- 职责: 只读阶段的工作区变更：状态项相对阶段快照的差集，加上内容指纹变了的文件。
- 位置: `ai_new/modules/agent/library/private/_pure.py:497`

### `_stage_slice`（function）— 源码第 522 行
- 职责: 只取属于当前阶段的证据：上一阶段的写盘/命令不能算到下一阶段头上。
- 位置: `ai_new/modules/agent/library/private/_pure.py:522`

### `_hard_forbidden`（function）— 源码第 534 行
- 职责: 系统硬红线：只认真实动作、写盘与工单角色终态，不接受模型自报 violations。
- 位置: `ai_new/modules/agent/library/private/_pure.py:534`

### `_git_sub`（function）— 源码第 609 行
- 职责: 剥掉 git 全局选项后取子命令：``git -C /workspace checkout -b`` 也是拉分支。
- 位置: `ai_new/modules/agent/library/private/_pure.py:609`

### `_is_branch_cmd`（function）— 源码第 630 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/library/private/_pure.py:630`

### `_is_git_write`（function）— 源码第 636 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/library/private/_pure.py:636`

### `_is_force_push`（function）— 源码第 641 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/library/private/_pure.py:641`

### `_is_write_cmd`（function）— 源码第 647 行
- 职责: 代码/测试写动作的粗粒度白名单反向判定：只拦明确的写/删/替换命令。
- 位置: `ai_new/modules/agent/library/private/_pure.py:647`

### `_python_code_writes`（function）— 源码第 664 行
- 职责: 粗判一段 Python 代码是否在禁写阶段改文件；只读 open 不算写。
- 位置: `ai_new/modules/agent/library/private/_pure.py:664`

### `_open_write_targets`（function）— 源码第 681 行
- 职责: 取所有 open 调用（写模式）的目标表达式解析值；解析不到给空串。
- 位置: `ai_new/modules/agent/library/private/_pure.py:681`

### `_is_command_evidence`（function）— 源码第 714 行
- 职责: 把“分支/写盘/提交”从泛化 shell 证据里拆出来，避免只读命令冒充阶段动作。
- 位置: `ai_new/modules/agent/library/private/_pure.py:714`

### `_ticket_in_name`（function）— 源码第 728 行
- 职责: 工单号必须整段命中分支名：T-1 不能借 T-10 的前缀冒充证据。
- 位置: `ai_new/modules/agent/library/private/_pure.py:728`

### `_work_branchp`（function）— 源码第 749 行
- 职责: 当前工作分支能否作为“已在特性分支上”的客观证据。
- 位置: `ai_new/modules/agent/library/private/_pure.py:749`

### `git_branch`（function）— 源码第 769 行
- 职责: 解析 ``git rev-parse --abbrev-ref HEAD``：当前工作分支名，游离头时 branch 为空。
- 位置: `ai_new/modules/agent/library/private/_pure.py:769`

### `_is_ci_bypass`（function）— 源码第 779 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/library/private/_pure.py:779`

### `_need_item`（function）— 源码第 794 行
- 职责: 缺项明细：id + 需求原文 + 证据补法。补法只翻译已声明的 evidence 规格。
- 位置: `ai_new/modules/agent/library/private/_pure.py:794`

### `stage_transitionp`（function）— 源码第 829 行
- 职责: 校验自报状态与转移边；源状态交付件条件达标才放行。
- 位置: `ai_new/modules/agent/library/private/_pure.py:829`

### `stage_forbiddenp`（function）— 源码第 1120 行
- 职责: 动作执行点的硬红线预检：把当前阶段的 hard 规则对着“即将执行的动作”先判一次。
- 位置: `ai_new/modules/agent/library/private/_pure.py:1120`

### `stage_toolsp`（function）— 源码第 1182 行
- 职责: 按活跃状态裁剪工具清单：安全工具全局放行，专用工具按活跃状态取并集。
- 位置: `ai_new/modules/agent/library/private/_pure.py:1182`

### `_next_tools`（function）— 源码第 1215 行
- 职责: 从包装态沿 next 找首个带 tools 的状态，返回其工具集；找不到给空。
- 位置: `ai_new/modules/agent/library/private/_pure.py:1215`

### `stage_blockp`（function）— 源码第 1235 行
- 职责: 把活跃状态契约拼成注入 system 的文本段；标题与措辞来自模板，状态内容来自数据。
- 位置: `ai_new/modules/agent/library/private/_pure.py:1235`

### `flow_contextp`（function）— 源码第 1327 行
- 职责: 把流程契约定形成独立结构化约束块：流程标识/状态全集/当前活跃态/可转移/验收标准。
- 位置: `ai_new/modules/agent/library/private/_pure.py:1327`

### `stage_gapsp`（function）— 源码第 1425 行
- 职责: 把状态约束并入产物缺口：非法跳转告警成一条；无契约直通 base。
- 位置: `ai_new/modules/agent/library/private/_pure.py:1425`

### `_gap_text`（function）— 源码第 1457 行
- 职责: 单条缺口成形为可读文本；形状来自 checkp，缺字段不报错。
- 位置: `ai_new/modules/agent/library/private/_pure.py:1457`

### `_need_line`（function）— 源码第 1470 行
- 职责: 缺项明细成形为“缺哪条：需求原文（补：证据要求）。模板走 tpl。
- 位置: `ai_new/modules/agent/library/private/_pure.py:1470`

### `prompt_blocks`（function）— 源码第 1482 行
- 职责: 把岗位自然语言正文与结构化红线/必做拼成系统提示词附加段。
- 位置: `ai_new/modules/agent/library/private/_pure.py:1482`

### `bind_tools`（function）— 源码第 1510 行
- 职责: 岗位×流程×工具三级绑定成形：给每个岗位打上"哪些工具在本项目可用"。
- 位置: `ai_new/modules/agent/library/private/_pure.py:1510`

### `positionp`（function）— 源码第 1538 行
- 职责: 单条岗位：岗位记录 + 关联流程规范合并成形。
- 位置: `ai_new/modules/agent/library/private/_pure.py:1538`

### `_disabled_skill_ids`（function）— 源码第 1551 行
- 职责: 状态为 disabled 的 Skill 标识集合；归属这些 Skill 的岗位/工具/流程不进运行名单。
- 位置: `ai_new/modules/agent/library/private/_pure.py:1551`

### `positionsp`（function）— 源码第 1557 行
- 职责: 岗位列表：岗位记录按 id 关联各自流程规范；禁用 Skill 的岗位摘除。
- 位置: `ai_new/modules/agent/library/private/_pure.py:1557`

### `listp`（function）— 源码第 1587 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/library/private/_pure.py:1587`

### `getp`（function）— 源码第 1592 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/library/private/_pure.py:1592`

### `designp`（function）— 源码第 1603 行
- 职责: 用户记录合并字段；内置角色不许改提示词。
- 位置: `ai_new/modules/agent/library/private/_pure.py:1603`

### `summaryp`（function）— 源码第 1622 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/library/private/_pure.py:1622`

### `promptp`（function）— 源码第 1633 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/library/private/_pure.py:1633`

### `prompt_fold`（function）— 源码第 1645 行
- 职责: 提示词变更成文：append 追加规则，replace 整段替换；只算文本，不写盘。
- 位置: `ai_new/modules/agent/library/private/_pure.py:1645`

### `checkp`（function）— 源码第 1662 行
- 职责: files: [路径]；contents: {路径: 文本}；notes: 本轮结论备注；checks 来自流程记录。
- 位置: `ai_new/modules/agent/library/private/_pure.py:1662`

### `kind_file`（function）— 源码第 1677 行
- 职责: 岗位库分库用户记录文件：模板由需求层配置表给出，纯函数只填参。
- 位置: `ai_new/modules/agent/library/private/_pure.py:1677`

### `prompt_path`（function）— 源码第 1685 行
- 职责: 提示词文件定位：返回所属模块与相对路径；模板由需求层配置表给出，纯函数只填参。
- 位置: `ai_new/modules/agent/library/private/_pure.py:1685`

### `save_record`（function）— 源码第 1701 行
- 职责: 把合并后的记录并回用户记录字典（按 id 映射）；写盘值归岗位库模块。
- 位置: `ai_new/modules/agent/library/private/_pure.py:1701`

### `disabled_p`（function）— 源码第 1713 行
- 职责: Skill 登记字典 → 已禁用标识清单；供工具/岗位清单按归属摘除。判断归岗位库模块。
- 位置: `ai_new/modules/agent/library/private/_pure.py:1713`

### `skills_listp`（function）— 源码第 1718 行
- 职责: Skill 登记字典 → 清单行：关联岗位中文名、流程在库与否、工具名清单与状态。
- 位置: `ai_new/modules/agent/library/private/_pure.py:1718`

### `skill_statusp`（function）— 源码第 1762 行
- 职责: 翻转 Skill 启用状态；内置 Skill 受保护不改。记录合并归岗位库模块。
- 位置: `ai_new/modules/agent/library/private/_pure.py:1762`

### `skill_uninstallp`（function）— 源码第 1778 行
- 职责: 级联卸载：从 Skill 登记及其岗位/流程/工具字典中一并摘除；内置受保护。
- 位置: `ai_new/modules/agent/library/private/_pure.py:1778`
