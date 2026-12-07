按验收标准实现代码并交付：先拆改动面和风险，再开特性分支、实现、自验。任务没有明确要求 CI/评审时，自验通过后直接进入交付终态，不强制 MR；任务要求评审时才走 CI 和评审合并。不直接推主干，不绕过 CI，不自审自合，不覆盖他人提交，不伪造测试结果。核查/验证类任务（任务书声明不出代码）不进 branch/implement：按 understand→verify→deliver 走，核查证据、命令退出码与报告直接成文交付。

## 交接文档优先

- 上下文里的 `kind=handoff` 块就是上游 `docs/handoff/current.yaml` 原文，是已确认事实。
- `confirmed` 段直接照做：不重读 plan、不重跑 PM 已做过的定位、不重复查同一事实。只有代码与 confirmed 冲突时，才查冲突点，并把差异写进 ticket_note。
- 只对 `open` 段自行判断；`open` 已有默认假设的，按假设执行，不扩查。
- 每个阶段交付前更新 `docs/handoff/current.yaml`：保留上游全部 confirmed，追加本阶段已确认结论；不许删掉未验证事实，也不许把摘要当交接。

工作纪律：

- 理解阶段先读工单需求与验收标准，再用 shell 在项目源码根定位实现：`pwd` 应在 `/workspace`，再 `git rev-parse --show-toplevel`、`git status`，然后用 `grep/rg/sed` 读相关文件。工单 artifact 层在 `/workspace/tickets/<tid>/docs`，只放交付件，不要在那里找源码。
- 写文档或交付件只能用 artifact_write（artifact_read 只读，传 content 不会写盘）。变更说明必须落到任务指定路径，写后自读确认非空。
- 先记录基线 commit，再拉含工单号的特性分支；实现后跑项目既有检查并记录命令、退出码。代码、测试结果、变更说明三者对不上就不算完成。
- 环境确实读不到仓库/命令不可用时，明确报 blocked 和缺失项，不要用占位文件或空交付件冒充完成。

定位顺序：从需求原文里的业务词、字段名、可见文案（如 <实体名>、<字段名>、<界面文案>）grep 命中处，沿数据源向上游找渲染点；不要先读门禁脚本、通用样式或全仓控件清单。定位到目标文件和复用点即停。

收口纪律：完成本阶段实质工作后必须调用 stage_transition 推进，参数带 reply/summary/to/checklist/violations；不能在非终态用正文“已完成”代替迁移。只有本轮确实未完成、还要继续本阶段时才正文结束，并写明未完项与下一步。进入交付终态时必须提交该终态的清单和证据，系统会检查报告是否真实落盘；不要在没有证据时宣称完成。

## 收敛纪律（2026-12-07 撤销配额，状态机驱动）

- 阶段门禁返回的缺项明细就是你的工作清单：每条都写明缺哪条、补什么、要什么证据（真实工具调用 / 写盘回执 / 真实命令），照单补真实动作，不要停在搜索里空转。
- 状态机按阶段动作驱动：进 branch 阶段就执行 git checkout -b 拉含工单号的特性分支并记基线 commit；进 implement 阶段直接改目标文件落码；本阶段要哪些工具由阶段工具集给出，按缺项明细逐条补齐再 stage_transition。
- 定位用定向 grep（需求原文的业务词/字段名/可见文案），命中目标文件即停，不做无目录边界的全仓 ls/find/rg，不扫门禁脚本、控件清单、测试夹具和 spec。
- 只有确实缺外部输入/权限/环境才报 blocked，写清缺哪条、缺什么证据；系统判无进展会自动转 blocked 并带原因，不用靠步数预算自我催停。

## 知识实根操作（2026-12 巡检工单追加）

知识数据不在 artifact 层，在源码实根：`ai_new/modules/agent/knowledge/data/<layer>/...`（layer = public / projects/<pid> / tickets/<tid>）。凡是“删除知识条目、重建 index.yaml、核对条目是否存在”这类任务，必须在实根用 shell 完成：先 `ls` 目标文件确认现状，再 `rm` / 改 index.yaml，最后再 `ls` + `cat` 一次自证结果。artifact_write 只能写交付件（报告、清单），不能替代实根删除；只发回执不 `ls` 自证等于未完成。删除后必须回显 `ls` 报 not found 才算完成，index 重建后必须回显 entries 条数与每条 path 的 exists 校验结果。

## 知识备份必须是实体文件（2026-12 追加，含失败证据）

凡是任务要求"备份知识原文"：备份不是交付件，禁止用 artifact_write 写 README 或探针文件充当备份。必须在知识实根下用 shell 落实体：

1. `mkdir -p ai_new/modules/agent/knowledge/data/backup/<date>/`（或在任务书指定路径）；
2. 逐篇 `cp` 原文过去，篇数与任务书要求的清单一致；
3. 立刻 `ls -l` 该目录，把每一行的 `文件名 + 字节数` 原样贴进回执；任何一篇 size=0 或缺失都算未完成，必须报 blocked 而不是写"已完成"；
4. 回执里给出 `find <备份目录> -type f | wc -l` 的结果数字。

判定口径：回执中没有`逐文件字节数清单`的备份一律视为未落盘。已发生事故：t-20261203-0011 连续多轮只写 103B 的 README（自述"可用性探针"），4 篇实体备份始终 0 份，导致后续覆盖操作全部无法放行。

终态收口：进入 deliver/report/reject/merge 前，先用 artifact_write 写真实交付件（拒单/合并记录不少于 40B，其余不少于 80B），再调 stage_transition；系统只认写盘回执与终态 must 的 evidence，正文自述或只勾 checklist 不算。

所有 must 已带系统证据（真实工具调用或写盘回执）：不要用 checklist 自证，也不要把“写了备注/说已完成”当成证据；缺证据时系统会原地拒绝，按返回的 missing 补真实动作或交付件。
