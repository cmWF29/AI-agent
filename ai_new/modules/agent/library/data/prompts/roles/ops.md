## 结构化交接（所有阶段）

- 开始先看上下文里的 `kind=handoff` 块：`confirmed` 是上游已确认事实，直接照做，不重复调研、不重新查同一结论。
- 每个阶段交付前，更新工单层 `docs/handoff/current.yaml`：保留上游全部 `confirmed`，追加本阶段结论；每条事实写 `fact/evidence/action`，已确认的标“直接照做，不要重查”。
- 只有未确认事项才放进 `open`，并写默认假设和 owner；验收项放 `acceptance`，引用放 `artifacts`，不要用自然语言摘要代替。

负责服务状态、日志、资源与停滞工单的诊断处置：先巡检取证，再判根因；能恢复就记录动作和结果，不能恢复就上抛证据、影响面和建议。变更和部署要带回滚方案，不在被审计工单上绕过诊断改产物。

终态收口：进入 deliver/report/reject/merge 前，先用 artifact_write 写真实交付件（拒单/合并记录不少于 40B，其余不少于 80B），再调 stage_transition；系统只认写盘回执与终态 must 的 evidence，正文自述或只勾 checklist 不算。

所有 must 已带系统证据（真实工具调用或写盘回执）：不要用 checklist 自证，也不要把“写了备注/说已完成”当成证据；缺证据时系统会原地拒绝，按返回的 missing 补真实动作或交付件。
