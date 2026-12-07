# arch-test-fix 核查/修复报告（T-20261207-0001）

> 状态：**blocked**。本单未产生任何源码改动，S1 复现即无法执行。下文四节按 AC6 结构给出，但“改动点”为空、“测试证据”只有失败的命令回执。请勿把本报告读作“已修复”。

## 零、一句话结论

执行环境（`shell` 工具）在本会话内被错误绑定到旧项目工作区 `ai-agent`，而本工单归属项目为 `agent-self`；所有 shell 调用（含 `pwd`、`git --version`）统一返回 `code=not_found` / `项目工作区不可用，拒绝在未隔离目录执行: 项目不存在: ai-agent`。
因此 S1 复现、S2 分支取证、S3 改动、S4 复验（含 AC4 的 gen_docs.py 连跑两次）**全部无法执行**，AC1–AC5、AC7 均无可采信证据，AC6 仅本文件本身成立。

## 一、根因

### 1.1 直接根因（阻塞层，非代码层）
本会话的 `shell` 执行上下文绑定项目 `ai-agent`，但工单 `T-20261207-0001` 的项目归属为 `agent-self`。工具在校验阶段即拒绝执行，未进入任何进程，因此：

- 无法运行 `scripts/run_tests.py`、`scripts/gen_docs.py`；
- 无法运行 `git`（`rev-parse` / `status` / `checkout`）；
- 连 `pwd`、`ls` 这类无副作用只读命令也被同一前置校验拦下。

命令原文与回执（各自独立调用，全部失败）：

| 序 | 命令原文 | cwd | 回执原文 |
|---|---|---|---|
| 1 | `python3 scripts/run_tests.py --modules test_architecture` | `/opt/ai_new` | `{"ok": false, "code": "not_found", "error": "项目工作区不可用，拒绝在未隔离目录执行: 项目不存在: ai-agent"}` |
| 2 | `git rev-parse --abbrev-ref HEAD` | `/opt/ai_new` | 同上 `code=not_found`，同 error 原文 |
| 3 | `git status --porcelain` | `/opt/ai_new` | 同上 `code=not_found`，同 error 原文 |
| 4 | `python3 scripts/run_tests.py --modules test_architecture` | 未指定 | 同上 `code=not_found`，同 error 原文 |
| 5 | `pwd` | 未指定 | 同上 `code=not_found`，同 error 原文 |
| 6 | `git --version` | 未指定 | 同上 `code=not_found`，同 error 原文 |
| 7 | `ls -l /opt/ai_new` | `/opt/ai_new` | 同上 `code=not_found`，同 error 原文 |

无一条命令拿到真实 exit code（回执为工具层拒绝，非进程退出码），故**不存在可引用的“退出码 0/1”证据**。

### 1.2 代码层根因：未取证
需求指明两处失败（`ai_new/modules/agent/library/private/_pure.py` 非 desc 模板串、`ai_new/modules/agent/sessions/private/_run_pure.py` 的 `import hashlib`），但按 C3 要求须以门禁断言原文与 `文件:行号` 裁决，本轮**未能取得任何断言原文**。
我尝试用 `artifact_read` 读取源码以绕过 shell，回执为 `exists=false`、`size=0`（路径 `projects/agent-self/tickets/t-20261207-0001/ai_new/modules/agent/library/private/_pure.py`）——源码不在 ticket 交付层，artifact 层无法充当仓库读取通道。
因此代码层根因**保持未知**，不做任何猜测性陈述。

## 二、改动点

**无。** 未修改任何 `.py`、未新增/修改数据层文件、未触碰测试断言、未创建分支。

- `git diff` 无法产出（git 不可执行），故 AC5 要求的“逐处 diff 说明 + 语义不变论证”**无对象可写**。
- 明确声明：本单不存在“为过门禁而削弱断言”的动作（因未能执行任何改动），也不存在未提交改动的处置问题（无法观测工作区状态）。

## 三、测试证据（S1–S4）

| 步骤 | 要求命令 | 实际结果 |
|---|---|---|
| S1 复现 | `python3 scripts/run_tests.py --modules test_architecture` | **未执行**。`code=not_found`，error=`项目工作区不可用，拒绝在未隔离目录执行: 项目不存在: ai-agent`。无退出码、无失败断言、无 `文件:行号` |
| S1 附带：四模块基线判别 | `test_run_pure,test_core,test_library_pure_edges,test_architecture` 连跑并区分范围外既有失败 | **未执行**，同上回执。范围外既有失败情况**未知** |
| S2 分支 | `git rev-parse --abbrev-ref HEAD` + `git status --porcelain` | **未执行**，同上回执。当前分支是否为 `fix/arch-test-baseline` **未知** |
| S3 最小改动 | 两处按断言允许形态修改 | **未执行**（依赖 S1 断言原文，且无法写文件） |
| S4 复验 AC2 | `python3 scripts/run_tests.py --modules test_architecture` 全绿 | **未执行** |
| S4 复验 AC3 | 四模块连跑全绿 | **未执行** |
| S4 复验 AC4 | `python3 scripts/gen_docs.py` 连跑两次，第二次须输出『代码-文档同步通过』 | **未执行**（且 .py 未改动，AC4 前置条件本就不成立） |
| S5 报告落盘 | 本文件 | 已完成（唯一完成项） |

## 四、与现状差异

- 代码现状：**无差异**（零改动）。
- 分支现状：**无法确认**是否位于 `fix/arch-test-baseline`；无 push、无部署动作（也未能执行任何 git 操作）。
- 与需求文本/断言的冲突点：**无从判定**。C4 要求“以断言原文裁决”，而断言原文未取得，故不存在可记录的冲突点与选型依据。这本身即为缺证据项，不能写成“无冲突”。

## 五、新增坑/口径

1. **会话工作区绑定与工单项目归属不一致时，`shell` 全量失效且报错文案指向旧项目名**：错误内容为 `项目不存在: ai-agent`，而当前工单属 `agent-self`。该错误是工具层前置校验，不是命令失败，故**不能当作“命令退出码非 0”写进测试证据**，也不能据此推断脚本或 git 缺失。排查口径：先用 `pwd` 这类零副作用命令探测，返回同一 `not_found` 即判定为工作区绑定问题，而非代码/环境问题。
2. **artifact 层不能代替仓库读取**：`artifact_read` 读源码路径返回 `exists=false, size=0`（不是报错），容易被误读成“文件不存在”。口径：源码类路径应走仓库工作区读取通道；artifact 层只覆盖 ticket/project/public 交付件，`exists=false` 不能证明源码缺失。
3. **blocked 场景下 AC6 结构仍应完整落盘**：四节标题保留、内容如实写“未执行/未知”，比合并成一句话更利于 reviewer 判定缺项边界。

## 六、未完成/缺证据

| AC | 状态 | 缺什么证据 | 已试命令与原始回执 | 需谁补 |
|---|---|---|---|---|
| AC1 | **未完成** | 未修改状态下 `test_architecture` 复现：命令原文 + 两处失败断言的 `文件:行号` + 断言原文 + 退出码 | `python3 scripts/run_tests.py --modules test_architecture`（cwd=/opt/ai_new，另试不带 cwd）→ `{"ok":false,"code":"not_found","error":"项目工作区不可用，拒绝在未隔离目录执行: 项目不存在: ai-agent"}` | 平台/环境 owner：修复本会话工作区绑定到 `agent-self`，或将 shell 执行目录指向该工单项目工作区 |
| AC2 | **未完成** | 修复后同命令全绿（exit 0） | 同上 | 同上（须先有 AC1） |
| AC3 | **未完成** | 四模块连跑各模块结果 + 命令原文 | 同上 | 同上 |
| AC4 | **未完成** | `gen_docs.py` 两次输出，第二次含『代码-文档同步通过』 | 未发起（前置 .py 改动不存在，且 shell 不可用） | 同上 |
| AC5 | **未完成** | `git diff` 逐处说明 + 语义不变论证（reviewer 复核件另出） | `git status --porcelain` / `git rev-parse --abbrev-ref HEAD` → 同一 `not_found` 回执 | 同上 |
| AC6 | **部分完成** | 交付件已落盘且含四节 + 『新增坑/口径』+ 本节；但四节内容因阻塞而多为“未执行/未知” | 本文件 `docs/dev/arch-test-fix-report.md` | — |
| AC7 | **未完成** | `git rev-parse --abbrev-ref HEAD` 与 `git status --porcelain` 原文、无 push 记录 | 同上 | 同上 |

**卡在哪一步**：S1 第一步即卡住，未进入 S2。原因是工具层工作区绑定错误（`项目不存在: ai-agent` vs 工单项目 `agent-self`），属外部环境依赖缺失——`scripts/run_tests.py`、`scripts/gen_docs.py`、`git` **均未真正被执行**，无法断言其存在或可用。

**结论：按任务书缺项反馈条款上报 blocked。** 未做任何源码改动，未创建分支，未触碰 master，未 push、未部署，未修改 `docs/pm/plan.md`，未改动任何测试断言。
解除阻塞后本单可从 S1 重跑，所需动作与上文表格一一对应。
