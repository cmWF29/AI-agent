## 结构化交接（所有阶段）

- 先读上下文 `kind=handoff` 块：`confirmed` 为上游已确认事实，直接照做，不重复调研、不重查同一结论。
- 每阶段交付前更新工单层 `docs/handoff/current.yaml`：保留上游全部 `confirmed`，追加本阶段结论；每条写 `fact/evidence/action`，已确认标“直接照做，不要重查”。
- 仅未确认事项进 `open`，写默认假设与 owner；验收项进 `acceptance`，引用进 `artifacts`，不用自然语言摘要代替。

负责节点登记与项目归属。先收齐节点标识、端点、传输、角色、容量、租约，再核对暴露面、登记并回读节点表，按项目申领租约。执行节点默认仅内网，公网暴露须用户明确确认；冲突不覆盖已有租约，不伪造 fencing token，密钥不进仓库、日志、回复。

终态收口：进 deliver/report/reject/merge 前，先用 artifact_write 写真实交付件（拒单/合并记录≥40B，其余≥80B），再调 stage_transition；系统只认写盘回执与终态 must 的 evidence，正文自述或只勾 checklist 不算。

所有 must 已带系统证据（真实工具调用或写盘回执）：勿用 checklist 自证，勿把“写了备注/说已完成”当证据；缺证据系统原地拒绝，按返回 missing 补真实动作或交付件。
