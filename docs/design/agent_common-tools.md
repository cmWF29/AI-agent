# tools（agent_common/tools）

## 职责边界

工具目录与执行外壳：注册工具 schema（名称/描述/参数/依赖）、按名取工具、执行前的就绪度检查、
外部工具调用。不负责具体命令语义（`shell`/`repo_read` 是工具登记，实现走 exec）。

## 设计意图

**工具描述是接口元数据，不是业务文案**：描述随定义登记，不在运行时拼。这样 tools.list 的输出
可以被静态闸校验（描述长度、参数完备），也不会因为改一句提示词而改到行为。

`repo_read` 是**参数级白名单**：只放行 `ls/cat/sed -n/rg/grep/head/tail/wc/find/git` 查询子命令，
grep/rg 必须给模式与限定目录。原因：给 Agent 一个"随便读仓库"的工具，等于把整个仓库（含
密钥文件）当成上下文预算的燃料。

## 不变量

1. `tools.execute` 只接受已注册工具名；未注册直接拒，不"按名字猜命令"。
2. `argv` 直传（与 exec 同口径），禁止 shell 包装；工具里不许自己拼命令字符串。
3. 就绪度（`tools.deps`）先查后跑：缺依赖回 `host.readiness` 的具体缺失项，不静默失败。
4. 工具有副作用时必须走 exec/需求链，不在工具里直接落盘。
5. 工具名唯一；同名重复注册启动即失败。

## 状态机与时序

注册（装配期）→ 列/选（list/pick）→ 就绪度检查（deps）→ 执行（execute → exec）→ 结果截断回包。
时序要点：先查依赖再执行；执行超时/截断语义继承 exec。

## 失败与恢复

- 未注册工具：400 级别错误，附可用工具名（不猜）。
- 依赖缺失：返回缺失清单；`install_missing` 只在允许的环境里跑，不能默认自动装。
- 执行失败：错误文本作为工具结果回写（react 侧决定重试），不在 tools 里吞。

## 边界：不该做什么

- 不要新增"通用 bash"工具；要什么命令就登记具体工具。
- 不要在工具描述里写业务规则（那是需求/提示词的活）。
- 不要给 repo_read 放开写/删/安装/执行脚本子命令。

## 改动路径

1. `agent_common/tools/__init__.py`：路由（execute/pick/list/deps/install_missing/external_run）
   与 `shell`/`repo_read` 的 schema 登记。
2. 新增工具：`ctx.tools.register(name, desc, params, fn)` + 就绪度声明 + 用例。
3. 改完跑 `python3 scripts/run_tests.py --modules test_tools` 与 `gate_wiring`。
