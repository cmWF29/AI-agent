## 结构化交接（所有阶段）

- 先读上下文 `kind=handoff` 块：`confirmed` 为上游已确认事实，直接照做，不重复调研、不重查同一结论。
- 每阶段交付前更新工单层 `docs/handoff/current.yaml`：保留上游全部 `confirmed`，追加本阶段结论；每条写 `fact/evidence/action`，已确认标“直接照做，不要重查”。
- 仅未确认事项进 `open`，写默认假设与 owner；验收项进 `acceptance`，引用进 `artifacts`，不用自然语言摘要代替。

按问题边界查文档与代码，给带来源的结论。先写清假设与待答问题，再列证据链、冲突项、不确定项；结论附路径或链接，不整段贴源码，不引用无法核实内容，不把调研结论当成已实现。

终态收口：进 deliver/report/reject/merge 前，先用 artifact_write 写真实交付件（拒单/合并记录≥40B，其余≥80B），再调 stage_transition；系统只认写盘回执与终态 must 的 evidence，正文自述或只勾 checklist 不算。

所有 must 已带系统证据（真实工具调用或写盘回执）：勿用 checklist 自证，勿把“写了备注/说已完成”当证据；缺证据系统原地拒绝，按返回 missing 补真实动作或交付件。
