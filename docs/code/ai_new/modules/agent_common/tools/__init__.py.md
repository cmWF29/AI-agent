---
source: ai_new/modules/agent_common/tools/__init__.py
hash: 96c1b4c6d29b9f0624e9c233cdc3071614c8181052cfb9d1e07e9e745304f46f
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
> 职责/入参出参/副作用/依赖/不变量/关联需求由人工在下方补充；生成器只提取 docstring 与符号。

## 概览

工具模块：注册、白名单、执行、依赖就绪探测。无业务；落盘由需求显式编排。

## 符号

### `_msg_tpl`（function）
- 职责: 消息模板表：工具模块自己的 data，读不到就退化成空。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `setup`（function）
- 职责: 装配入口：ctx.tools 指向注册表。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `start`（function）
- 职责: 全部内置工具注册完成后，把外部登记工具并入注册表；内置同名优先，不被覆盖。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `register`（function）
- 职责: 注册工具；kinds 为会话类型白名单（None=所有会话可见），deps 为依赖声明。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_shell_cwd`（function）
- 职责: 把 shell 的 cwd 收进项目工作区：公共层可进，当前 ticket 目录只看自己的。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_flag_shape_ok`（function）
- 职责: 按白名单校验一条命令的参数形状；返回 (拒绝原因, 位置参数列表)。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_sed_denied`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_git_denied`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_repo_read_denied`（function）
- 职责: 只读检索的参数级门禁；返回空串表示放行，否则返回可直接回给模型的原因。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_repo_read_argv`（function）
- 职责: 云主机没有 rg 时把 `rg` 映射为 grep，并剥掉 grep 不认识的 rg 专属选项。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_argv_list`（function）
- 职责: 工具入参 argv 的形状收口：只接受字符串数组。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_argv_shape_error`（function）
- 职责: （无 docstring）
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_tool_repo_read`（function）
- 职责: 只读源码检索：复用 shell 的 cwd 收敛与进程通道，命令面收窄到查询。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_shell_wrapped`（function）
- 职责: 识别 bash/sh -c 这类嵌套 shell：它会把写盘动作藏进一行字符串，
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_tool_shell`（function）
- 职责: 通用命令执行：argv 数组直传 exec.run，不经 shell；超时与打断复用进程通道。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `execute`（function）
- 职责: 执行工具；注册表不隐式落盘，留存由需求编排。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `list_tools`（function）
- 职责: 全部内置工具（脱敏描述）。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_project_external`（function）
- 职责: 按项目取外部登记工具字典、已禁用 Skill 集合与项目禁用工具名集合。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_route_pick`（function）
- 职责: 岗位工具名单：内置注册表 ∪ 公共外部登记，按名单交集/会话类型与项目禁用裁剪。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_route_execute`（function）
- 职责: 执行工具：注册表命中直跑；项目禁用工具拦截；未命中按公共登记回退占位，仍无则报 no_tool。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_collect_snapshot`（function）
- 职责: 遍历依赖收集在位快照：命令/包/环境变量/配置项。探测是主机事实，经 host/config 取。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_route_external_run`（function）
- 职责: 外部工具占位闭环：取登记记录 → 纯函数成形占位结果；不探测主机、不执行。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_route_list`（function）
- 职责: 清单闭环：内置注册表 ∪ 外部登记记录 → 按来源裁剪 → 收集在位快照 → 纯函数判定成形。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_route_deps`（function）
- 职责: 盘点闭环：合并清单 → 在位快照 → 纯函数聚合分类在位/缺失与就绪统计。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充

### `_route_install_missing`（function）
- 职责: 安装闭环：合并清单 → 在位快照 → 安装计划 → 逐条装缺失 pip 包。
- 入参/出参: 待人工补充
- 副作用/依赖/不变量: 待人工补充
- 关联需求/测试: 待人工补充
