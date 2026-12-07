# 多角色工单的成本与收敛规则

来源：T-20261127-0002 真实自然语言跑，2026-11-27。实根：`ai_new/modules/agent/knowledge/data/public/multi-role-cost-control.md`。T-20261203-0011 校正。

## 结论

一个小需求烧到约 20 元，不是模型单价问题，是编排预算失控：

- 单轮 ReAct 步数与单次工具输出必须设上限（生效值见「固定规则」第 1 条）：一轮里反复把大输出送上游，成本随步数线性放大。
- 执行/验收阶段 PM 若只有 ticket_read/note/todo 而没有 role_task/role_spawn，角色返工时 PM 实际什么都做不了，只能反复等或重复派。**现状已修复**：PM 工具集已含 role_spawn/role_task/artifact_read/prompt_read/prompt_patch/knowledge_write。
- 同一角色会话返工被 `bindrole` 重复 append，工单里出现两条同 session 记录，状态机与前端计数重复。
- 角色提示词没有硬预算，开发在全仓扫 spec/门禁/夹具，测试停在“设计阶段无 shell”，评审没被拉起。
- `auto_retrospective=false` 且 PM 没有 `knowledge_write`，结单后不可能沉淀知识。**现状已修复**：PM 持有 knowledge_write。

## 固定规则

1. 单轮 ReAct 步数上限与工具输出 6000 字符是防烧钱/防溢出的物理护栏：输出超长即落盘，单轮到步数上限由系统续跑下一轮。任何一方不得把它当“多少步内必须交付”的业务预算催工。**（本条为本篇唯一生效阈值，别处不得再写第二套步数/字符上限，避免互相打脸。）**
2. 角色数量按需拉起，不设上限，超编用任务书收敛；同角色同目标只 role_task，不重复 role_spawn。返工轮次由 library.review_max_retries 熔断，到限转卡点交 PM 裁决，不做静默配额。
3. PM 执行阶段必须持有 role_spawn/role_task/artifact_read/prompt_read/prompt_patch/knowledge_write；角色卡住先改提示词再重派。
4. 角色任务书写清目标、边界、产出路径、验收标准与缺项反馈方式，不写步数/文件数配额；收敛靠阶段门禁的缺项明细（缺哪条、补什么、要什么证据），无进展由系统转 blocked 带原因。
5. 测试 design→run 必须进下一轮用 shell；QA 未执行不得进评审；评审空产物直接 blocked。
6. 结单后 PM 写一条 public/project 知识，再关单；没有可沉淀要显式写“无需沉淀”。

## 验收口径

- 看工单消息条数、单轮步数、token 使用和结单结论，不只看“有没有回复”。
- 返工次数 >2 或同角色出现两条会话记录，视为编排缺陷。
- 角色长时间只读不写，视为提示词/任务书缺陷，不是角色“不听话”。
- 写回执不算证据：回执被截断（本单实测单次 50k 字符）时，必须以 artifact_read/knowledge_read 分页回读的 `exists/size/片段` 为准，不能拿“调用发出去了”当落盘。

## 踩坑备注（T-20261203-0011）

- `knowledge_search` 是词表命中而非语义检索：用自然语言整串查 `"multi-role cost control"` 返回 0 条，用篇目名 `name=multi-role-cost-control` 能命中，二者都不说明索引坏了。判索引健康要固定口径 + 二跑 + 给正例篇目名。
- 覆盖已有知识必须有前置快照且快照自身经回读确认 `exists=true`、`size>0`；未备份篇目即使平台支持 `force` 也不得覆盖。
