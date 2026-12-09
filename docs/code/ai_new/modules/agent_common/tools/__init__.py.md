---
source: ai_new/modules/agent_common/tools/__init__.py
hash: a976582d62e385149692722275bb3d67a3b83ba1edb0574fa9c26637487bd850
symbols:
- _msg_tpl
- setup
- start
- register
- _shell_cwd
- _flag_shape_ok
- _sed_denied
- _git_denied
- _repo_read_denied
- _repo_read_argv
- _argv_list
- _argv_shape_error
- _tool_repo_read
- _shell_wrapped
- _tool_shell
- execute
- list_tools
- _project_external
- _route_pick
- _route_execute
- _collect_snapshot
- _route_external_run
- _route_list
- _route_deps
- _route_install_missing
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:22'
---

# __init__.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_common-tools.md 尚未写，按 docs/design/README.md 模板补）

## 概览

工具模块：注册、白名单、执行、依赖就绪探测。无业务；落盘由需求显式编排。

## 符号

### `_msg_tpl`（function）— 源码第 12 行
- 职责: 消息模板表：工具模块自己的 data，读不到就退化成空。
- 位置: `ai_new/modules/agent_common/tools/__init__.py:12`

### `setup`（function）— 源码第 19 行
- 职责: 装配入口：ctx.tools 指向注册表。
- 位置: `ai_new/modules/agent_common/tools/__init__.py:19`

### `start`（function）— 源码第 56 行
- 职责: 全部内置工具注册完成后，把外部登记工具并入注册表；内置同名优先，不被覆盖。
- 位置: `ai_new/modules/agent_common/tools/__init__.py:56`

### `register`（function）— 源码第 79 行
- 职责: 注册工具；kinds 为会话类型白名单（None=所有会话可见），deps 为依赖声明。
- 位置: `ai_new/modules/agent_common/tools/__init__.py:79`

### `_shell_cwd`（function）— 源码第 85 行
- 职责: 把 shell 的 cwd 收进项目工作区：公共层可进，当前 ticket 目录只看自己的。
- 位置: `ai_new/modules/agent_common/tools/__init__.py:85`

### `_flag_shape_ok`（function）— 源码第 171 行
- 职责: 按白名单校验一条命令的参数形状；返回 (拒绝原因, 位置参数列表)。
- 位置: `ai_new/modules/agent_common/tools/__init__.py:171`

### `_sed_denied`（function）— 源码第 214 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/tools/__init__.py:214`

### `_git_denied`（function）— 源码第 228 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/tools/__init__.py:228`

### `_repo_read_denied`（function）— 源码第 245 行
- 职责: 只读检索的参数级门禁；返回空串表示放行，否则返回可直接回给模型的原因。
- 位置: `ai_new/modules/agent_common/tools/__init__.py:245`

### `_repo_read_argv`（function）— 源码第 270 行
- 职责: 云主机没有 rg 时把 `rg` 映射为 grep，并剥掉 grep 不认识的 rg 专属选项。
- 位置: `ai_new/modules/agent_common/tools/__init__.py:270`

### `_argv_list`（function）— 源码第 296 行
- 职责: 工具入参 argv 的形状收口：只接受字符串数组。
- 位置: `ai_new/modules/agent_common/tools/__init__.py:296`

### `_argv_shape_error`（function）— 源码第 309 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_common/tools/__init__.py:309`

### `_tool_repo_read`（function）— 源码第 315 行
- 职责: 只读源码检索：复用 shell 的 cwd 收敛与进程通道，命令面收窄到查询。
- 位置: `ai_new/modules/agent_common/tools/__init__.py:315`

### `_shell_wrapped`（function）— 源码第 344 行
- 职责: 识别 bash/sh -c 这类嵌套 shell：它会把写盘动作藏进一行字符串，
- 位置: `ai_new/modules/agent_common/tools/__init__.py:344`

### `_tool_shell`（function）— 源码第 362 行
- 职责: 通用命令执行：argv 数组直传 exec.run，不经 shell；超时与打断复用进程通道。
- 位置: `ai_new/modules/agent_common/tools/__init__.py:362`

### `execute`（function）— 源码第 385 行
- 职责: 执行工具；注册表不隐式落盘，留存由需求编排。
- 位置: `ai_new/modules/agent_common/tools/__init__.py:385`

### `list_tools`（function）— 源码第 390 行
- 职责: 全部内置工具（脱敏描述）。
- 位置: `ai_new/modules/agent_common/tools/__init__.py:390`

### `_project_external`（function）— 源码第 395 行
- 职责: 按项目取外部登记工具字典、已禁用 Skill 集合与项目禁用工具名集合。
- 位置: `ai_new/modules/agent_common/tools/__init__.py:395`

### `_route_pick`（function）— 源码第 415 行
- 职责: 岗位工具名单：内置注册表 ∪ 公共外部登记，全量放行，只按项目显式禁用收口。
- 位置: `ai_new/modules/agent_common/tools/__init__.py:415`

### `_route_execute`（function）— 源码第 425 行
- 职责: 执行工具：注册表命中直跑；项目禁用工具拦截；未命中按公共登记回退占位，仍无则报 no_tool。
- 位置: `ai_new/modules/agent_common/tools/__init__.py:425`

### `_collect_snapshot`（function）— 源码第 458 行
- 职责: 遍历依赖收集在位快照：命令/包/环境变量/配置项。探测是主机事实，经 host/config 取。
- 位置: `ai_new/modules/agent_common/tools/__init__.py:458`

### `_route_external_run`（function）— 源码第 482 行
- 职责: 外部工具占位闭环：取登记记录 → 纯函数成形占位结果；不探测主机、不执行。
- 位置: `ai_new/modules/agent_common/tools/__init__.py:482`

### `_route_list`（function）— 源码第 494 行
- 职责: 清单闭环：内置注册表 ∪ 外部登记记录 → 按来源裁剪 → 收集在位快照 → 纯函数判定成形。
- 位置: `ai_new/modules/agent_common/tools/__init__.py:494`

### `_route_deps`（function）— 源码第 511 行
- 职责: 盘点闭环：合并清单 → 在位快照 → 纯函数聚合分类在位/缺失与就绪统计。
- 位置: `ai_new/modules/agent_common/tools/__init__.py:511`

### `_route_install_missing`（function）— 源码第 524 行
- 职责: 安装闭环：合并清单 → 在位快照 → 安装计划 → 逐条装缺失 pip 包。
- 位置: `ai_new/modules/agent_common/tools/__init__.py:524`
