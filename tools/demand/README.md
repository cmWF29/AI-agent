# tools/demand 需求治理工具集

本目录由 D10 收编生成：把散落在 `E:\AI` 根目录的需求治理脚本分为可复用工具与一次性归档。
原始脚本仍保留在 `E:\AI` 根目录，本次未删除；删除由主控决定。

## 路径约定

- `--root PATH`：hive-ai 仓库根，默认由本文件位置推断为 `E:\AI\hive-ai`。
- `--ai-root PATH`：仓库外治理工作区，默认是 `--root` 的父目录（`E:\AI`），承载 `spec-out/`、`batches/`、`fresh-queue.json`、`drift-ledger.json` 等。
- 所有可复用 CLI 均支持 `-h/--help` 与 `--selftest`；核心六工具为 `demand_questions.py`、`code_scope.py`、`write_back_spec.py`、`split_demand_yaml.py`、`merge_spec.py`、`clarify_counts.py`。
- 新文件统一 LF、UTF-8 无 BOM；归档副本仅复制并加 `DEPRECATED` 头，不修改 `E:\AI` 根目录原文件。

## 快速验证

```powershell
cd E:\AI\hive-ai
python tools/demand/demand_questions.py --help
python tools/demand/demand_questions.py --selftest
python tools/demand/code_scope.py --selftest
python tools/demand/write_back_spec.py --selftest
python tools/demand/split_demand_yaml.py --selftest
python tools/demand/merge_spec.py --selftest
python tools/demand/clarify_counts.py --selftest
```

## 可复用工具表

| 路径 | 用途 | 输入 | 输出 | 是否幂等 |
|---|---|---|---|---|
| `tools/demand/_demand_common.py` | 共享引导库：默认 root/ai-root、通用参数解析、--selftest 调度。 | 被各收编脚本 import；无独立命令行输入。 | 无独立输出；提供 prepare/selftest 辅助函数。 | 是（纯函数与路径解析，不写业务数据） |
| `tools/demand/demand_questions.py` | 按门禁同口径打印需求活跃题面，并可输出 code_scope 函数级作用域。 | 需求 ID；可选 --json/--code；读取需求 yaml、题库、门禁与源码。 | 人读题单或 JSON；只读，不写文件。 | 是（只读） |
| `tools/demand/code_scope.py` | 把需求 do 树 route 收窄到注册 handler 及同文件调用闭包，输出函数级作用域。 | 需求 ID（CLI）或需求记录 dict（库调用）；读取仓库源码。 | JSON 作用域列表；库调用返回 list[dict]。 | 是（只读） |
| `tools/demand/write_back_spec.py` | 把 spec-out/<id>.json 的 answers/gaps 机械写回需求 yaml，执行回查、门禁、备份与台账。 | 需求 ID；spec-out/<id>.json；可选 --mark/--keep-on-fail；读取需求 yaml、证据源码、门禁。 | 更新需求 yaml、spec-out/_yaml-before 备份、drift-ledger.json；--mark 时更新 fresh-queue.json。 | 基本幂等：重复执行收敛到同一 answers 块；备份不覆盖，drift 按需求覆盖；--mark 重复置 done。 |
| `tools/demand/split_demand_yaml.py` | 把平面需求 yaml 机械拆成 what/how 两段，逐条 flatten 深比较后落盘。 | 需求 ID 或 --all；可选 --dry；读取需求 yaml 与 _schema.py。 | 拆分后的需求 yaml、spec-out/_yaml-before-split 备份、batches/yaml-split-diff.md（非 dry）。 | 是：首次迁移后重复运行 SKIP；--dry 不写；备份不覆盖。 |
| `tools/demand/merge_spec.py` | 合并 clarify.json 与 verify.json 为 spec-out/<id>.json，并做结构自检。 | 需求 ID；spec-out/<id>.clarify.json 与可选 .verify.json。 | spec-out/<id>.json 与控制台 PASS/WARN/FAIL。 | 是（同名产物确定性覆盖） |
| `tools/demand/clarify_counts.py` | 统计澄清产物 answered/partial/na/unspecified 与废答线索。 | 需求 ID 或 --plan N；读取 spec-out/<id>.clarify.json 与需求 yaml。 | 控制台计数；可选 --json-out JSON。 | 是（只读；--json-out 为确定性覆盖） |
| `tools/demand/verify_spec_out.py` | 回查合并产物题集完整性、证据逐字命中、drift/gaps 结构。 | 需求 ID；spec-out/<id>.json、需求 yaml、证据源码。 | 控制台 PASS/FAIL 与问题明细；不写文件。 | 是（只读） |
| `tools/demand/fresh_queue.py` | 从需求 yaml 生成 fresh-queue.json/md 重做队列，并保留已 done 状态。 | 仓库内需求 yaml；可选已有 fresh-queue.json。 | fresh-queue.json 与 fresh-queue.md。 | 是（按需求重建 pending 行，保留 done/provenance） |
| `tools/demand/make_batches.py` | 把 fresh-queue.json 的 pending 按模块族稳定切成每批最多 6 条。 | fresh-queue.json。 | batch-plan.json 与控制台批次清单。 | 是（确定性覆盖） |
| `tools/demand/b_export_gaps.py` | 按批次导出 unspecified/unknown 缺口 Markdown 与统计 JSON。 | --batch、--ids 或 --ids-from；spec-out clarify 产物与 demand_questions 题面。 | batches/<BATCH>-gaps.md 与 <BATCH>-gaps.stats.json。 | 是（同名报告确定性覆盖） |
| `tools/demand/b02_export_gaps.py` | B02 六需求缺口导出，同时作为 b_export_gaps 的字段规则/题面查询基础库。 | 固定 B02 六需求；spec-out cloud-*.clarify.json。 | batches/B02-gaps.md 与控制台 JSON。 | 是（确定性覆盖） |
| `tools/demand/mark_queue_done.py` | 把回查通过的指定需求在 fresh-queue.json 中标记 done。 | 固定六需求；spec-out/<id>.json 与 verify_spec_out 回查。 | 更新 fresh-queue.json；控制台跳过/标记明细。 | 是（重复标记仍为 done，回查失败不写） |
| `tools/demand/gate_selftest.py` | 在临时目录构造四分类夹具，验证门禁 PASS/PARTIAL/UNSPEC/NA 与两级门禁隔离。 | 无业务输入；使用仓库 scripts/gate_demand_qa.py 与题库。 | 临时夹具目录、控制台 SELFTEST 结果；退出码 0/1。 | 是（只写系统临时目录） |
| `tools/demand/write_back_clarify.py` | 把 _fresh/<id>.clarify.json 的 answers/gaps 写回需求 yaml 并跑门禁。 | 需求 ID；可选 --dry；spec-out/_fresh clarify 产物。 | 更新需求 yaml、spec-out/_yaml-before-answers 备份、门禁输出。 | 基本幂等：重复写回同一 answers/gaps 块；备份不覆盖。 |
| `tools/demand/write_back_req.py` | 把 batches/req-draft/<id>.yaml 的 what/how 段拼回主需求 yaml，并做越界自检。 | 需求 ID；可选 --dry；草案与主需求 yaml。 | 更新主需求 yaml、spec-out/_yaml-before-reqwrite 备份。 | 基本幂等：重复拼接结果收敛；备份不覆盖，失败自动回滚。 |
| `tools/demand/validate_req_draft.py` | 静态校验需求草案只新增允许字段、来源注释可追溯、claim/promise 不改。 | 需求 ID 或 --all；batches/req-draft 草案与主需求。 | 控制台 OK/FAIL 与问题明细；不写文件。 | 是（只读） |
| `tools/demand/verify_req_writeback.py` | 写回后比对备份与现值：answers 尾段、what/how 外字段、claim/promise。 | 需求 ID；主需求 yaml 与 spec-out/_yaml-before-reqwrite 备份。 | 控制台 PASS/FAIL 与差异键；不写文件。 | 是（只读） |
| `tools/demand/replay_d10.py` | 重放 B01-B03 共 18 条需求的 6 条只读流程，并在临时沙箱重放 merge_spec，比较原版/收编版退出码、stdout/stderr 与产物字节 hash。 | 可选 --ids、--report、--original-root；默认 18 条与 --ai-root 下原版脚本。 | Markdown hash 报告；默认只在显式 --report 时写文件，merge 沙箱只写系统临时目录。 | 是（真实工作区只读；merge 仅写临时沙箱；报告按路径覆盖） |

## 附带模板目录

`templates/` 存放 clarify、dispatch、fix、judge、review、verify 等需求治理 Markdown 模板；它们不是 Python CLI，不纳入 175 个根目录脚本盘点，因此不出现在上方脚本工具表中。

## 一次性归档表（`_archive/`）

以下脚本是一次性排障、临时改数据、一次性 ledger/答案源/探针/补丁等历史脚本。归档副本文件头含 `DEPRECATED` 与替代品说明；除文件头外保留原脚本内容，不保证在收编后的目录结构中直接运行。

| 路径 | 用途 | 输入 | 输出 | 是否幂等 |
|---|---|---|---|---|
| `tools/demand/_archive/_add_layers.py` | 给题库打领域标签（layer），并补前端文案族 8 题。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_add_layers.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_add_log_q.py` | 无模块文档字符串；按文件名推断的历史脚本：_add_log_q | 历史脚本输入（见归档文件头/源码与 `E:\AI\_add_log_q.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_add_put_family.py` | 把「落点族」17 条单变量问写进题库（只增不删）。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_add_put_family.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_add_rel_q.py` | 无模块文档字符串；按文件名推断的历史脚本：_add_rel_q | 历史脚本输入（见归档文件头/源码与 `E:\AI\_add_rel_q.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_add_ui_inherit.py` | 给含 view 的视图需求补 inherit: [platform-contract, platform-ui-contract]。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_add_ui_inherit.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_add_ui_interact.py` | 补前端交互族 6 题（可点/去向/门禁/等待/重复/状态机指针）。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_add_ui_interact.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_add_view_observable.py` | 给 3 条视图需求补 what.observable：每个可见元素写成「槽位 + 尺寸档 + 形态」的可断言句子， | 历史脚本输入（见归档文件头/源码与 `E:\AI\_add_view_observable.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_answers_channel.py` | channel 四条需求的 answers 块（事实来自 channel/__init__.py + private/_pure.py + store/_files.py）。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_answers_channel.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_answers_chat2.py` | web-chat-reply / message-wire 的 answers 块。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_answers_chat2.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_answers_know.py` | knowledge 7 条 + library 3 条读面 + position 3 条。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_answers_know.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_answers_last.py` | 补齐 5 条剩余需求：api-notify / logs-index / ops-logs / view-forms / view-logs 的日志族。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_answers_last.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_answers_nodes.py` | nodes 批：14 条读面 + node-bind / node-configure 两条写面。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_answers_nodes.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_answers_opsrec_fix.py` | 补 ops-record 的 Q.log.index。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_answers_opsrec_fix.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_answers_proj_sec.py` | projects 6 条 + secretary 6 条。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_answers_proj_sec.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_answers_read_big.py` | 读面大批次：artifacts / project-* / auth / archive / cloud / code-docs / library / decompose-index / | 历史脚本输入（见归档文件头/源码与 `E:\AI\_answers_read_big.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_answers_session.py` | sessions 批次答案源（第一批 7 条）：session-list/get/state/wait/send/ask/draft。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_answers_session.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_answers_session2.py` | sessions 批次答案源（第二批 7 条）：run/spawn/destroy/finished/machine/resume/stuck-scan。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_answers_session2.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_answers_session3.py` | sessions 批次答案源（第三批 3 条）：role-session-members/message/open。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_answers_session3.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_answers_session_log.py` | session-send 补日志族 7 题（会话记录即日志）。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_answers_session_log.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_answers_thin.py` | 薄读面批次：trace / tools(读) / api / health / sandbox / todo / console / demands / views。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_answers_thin.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_answers_ticket.py` | 第四批：ticket-role-spawn / ticket-thread / view-ops。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_answers_ticket.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_answers_ticket_read.py` | ticket 批读面 7 条：list/get/file/files/role-task/roles。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_answers_ticket_read.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_answers_ticket_write.py` | ticket 批写面：create / create-audit / close / freeze / unfreeze / message / note / split / stall-scan。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_answers_ticket_write.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_answers_timer.py` | timer 批：create/update/toggle/delete/tick（写）+ list/index（读）。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_answers_timer.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_answers_view_a.py` | view 批次 A：arch / architecture / artifacts / click-machine / cloud-info / cloud / code-doc / forms。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_answers_view_a.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_answers_view_b.py` | view 批次 B：knowledge-doc / knowledge / logs / node-chat / nodes / position / positions / project-detail。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_answers_view_b.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_answers_view_c.py` | view 批次 C：projects-list / secretary-info / secretary / skill-chat / skill-decompose / | 历史脚本输入（见归档文件头/源码与 `E:\AI\_answers_view_c.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_answers_w1.py` | 写面批次 W1：artifacts-write / knowledge-write / library-design / todo-write / project-override-toggle。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_answers_w1.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_answers_w2.py` | 写面 W2：auth-login / auth-change-password / cloud 四写 / cloud-sync-run / ops-export / archive-gc。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_answers_w2.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_answers_w3.py` | 写面 W3：react-run / ops-record / skill 三件 / decompose 四件。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_answers_w3.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_append_answers.py` | 在已有 answers 上追加/覆盖若干题（不整体替换）。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_append_answers.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_append_plan.py` | 题库规模测算（2026-12-10） | 历史脚本输入（见归档文件头/源码与 `E:\AI\_append_plan.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_apply_answers.py` | 把已写好的答案块追加到需求 yaml（answers: 顶层）。已存在 answers: 则整体替换。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_apply_answers.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_bank_coverage.py` | 无模块文档字符串；按文件名推断的历史脚本：_bank_coverage | 历史脚本输入（见归档文件头/源码与 `E:\AI\_bank_coverage.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_bare_fixture.py` | 端到端验证 BARE：答了但没锚点，门禁必须红。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_bare_fixture.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_check_bank.py` | 无模块文档字符串；按文件名推断的历史脚本：_check_bank | 历史脚本输入（见归档文件头/源码与 `E:\AI\_check_bank.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_check_example.py` | 无模块文档字符串；按文件名推断的历史脚本：_check_example | 历史脚本输入（见归档文件头/源码与 `E:\AI\_check_example.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_check_overlap.py` | 核对：checks.yaml 点名的用例是否落在待删集合里。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_check_overlap.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_checks_audit.py` | checks.yaml 覆盖率体检：需求被"具体用例节点"覆盖 vs 只靠 covers_all。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_checks_audit.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_checks_vs_deleted.py` | 检查 checks.yaml 指向的测试模块是否还存在；并数一下公共 API 面规模。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_checks_vs_deleted.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_classify_tests.py` | 分类测试函数：只打私有函数 / 走公共 API。并统计可删规模。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_classify_tests.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_classify_tests2.py` | 按 import 真实来源分类测试函数（private 别名调用才算打私有）。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_classify_tests2.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_clean_refs.py` | 把已删测试模块名从脚本名单里摘掉。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_clean_refs.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_clean_test_dead.py` | 清理测试文件里因删用例而残留的未使用 import 与只在被删用例里用过的辅助函数。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_clean_test_dead.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_cov_selftest.py` | 覆盖率门禁自测：scope_totals 只统计 __init__.py，且 100% 口径判定正确。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_cov_selftest.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_cut_dead.py` | 删除 gate_deadcode 报出的产品私有死函数（按 AST 定位，整块移除）。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_cut_dead.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_cut_dead2.py` | 第二轮：删掉因第一轮删除而新暴露的死符号，以及 _winjob.supported 属性。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_cut_dead2.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_cut_dead_loop.py` | 循环：解析 gate_deadcode 输出 -> 按 AST 删除对应定义（含类方法） -> 直到无红或无可删。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_cut_dead_loop.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_d21_fix_markers.py` | D21 落点：把「待定/待拍板/待确认」改写成 decided 三件套；真实产品语义（待人工补齐）不改。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_d21_fix_markers.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_dbg_gate.py` | 无模块文档字符串；按文件名推断的历史脚本：_dbg_gate | 历史脚本输入（见归档文件头/源码与 `E:\AI\_dbg_gate.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_demand_stats.py` | 无模块文档字符串；按文件名推断的历史脚本：_demand_stats | 历史脚本输入（见归档文件头/源码与 `E:\AI\_demand_stats.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_do_tree.py` | 打印需求 do 树（缩进版），只给结构不跑契约。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_do_tree.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_doc_answer_contract.py` | 7. 答案契约（v2）：answers 块 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_doc_answer_contract.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_doc_deadcode.py` | 统计清理后死代码门禁的暴露面，并写进清理文档。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_doc_deadcode.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_doc_philosophy_75.py` | 7.5 问了必须有测，否则等于没问 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_doc_philosophy_75.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_doc_philosophy_api_test.py` | 无模块文档字符串；按文件名推断的历史脚本：_doc_philosophy_api_test | 历史脚本输入（见归档文件头/源码与 `E:\AI\_doc_philosophy_api_test.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_docsync_diag.py` | 在进程内跑 gate_docsync.scan，打印问题明细（只读诊断，不改仓库）。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_docsync_diag.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_docsync_test.py` | gate_docsync 语义化实测（不依赖 git 基线）： | 历史脚本输入（见归档文件头/源码与 `E:\AI\_docsync_test.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_drop_case.py` | session-contract 里那条纯函数 case 已随清理删除，予以摘除并记账。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_drop_case.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_drop_checks.py` | 移除指向已删（纯私有）测试模块的 check，并记录待重写清单。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_drop_checks.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_drop_checks_and_doc.py` | 1) 移除 4 个指向已删纯私有测试的 check；2) 重写清理清单文档。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_drop_checks_and_doc.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_drop_mirror_docs.py` | 删除已删源码对应的文档镜像（孤儿文档）。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_drop_mirror_docs.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_fill_geom_answers.py` | 给 3 条示范视图需求补 Q.ui.geom.* / Q.ui.term.* 的 clarify 答案。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_fill_geom_answers.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_fix_bank.py` | 无模块文档字符串；按文件名推断的历史脚本：_fix_bank | 历史脚本输入（见归档文件头/源码与 `E:\AI\_fix_bank.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_fix_bank2.py` | 无模块文档字符串；按文件名推断的历史脚本：_fix_bank2 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_fix_bank2.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_fix_bank_rule8.py` | 无模块文档字符串；按文件名推断的历史脚本：_fix_bank_rule8 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_fix_bank_rule8.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_fix_chrome.py` | 把硬编码的 /usr/local/bin/chromium 换成跨平台解析（CHROME 环境变量优先，否则用 playwright 自带浏览器）。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_fix_chrome.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_fix_e2e_cards.py` | 把 e2e 里"按项目卡文本找卡"的判定从 innerText 换成 textContent（堆叠态不可见但可读）。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_fix_e2e_cards.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_fix_plan_num.py` | 无模块文档字符串；按文件名推断的历史脚本：_fix_plan_num | 历史脚本输入（见归档文件头/源码与 `E:\AI\_fix_plan_num.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_fix_terms.py` | 批量改写答案源里的术语：整档覆盖→整份写入；断言文案里的「角色」→「岗位」；去后端字段词。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_fix_terms.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_fix_terms2.py` | 批量改写答案源措辞：去掉 C8/C9 命中的后端字段词与术语。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_fix_terms2.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_fix_terms3.py` | 收尾四条文案：产物→交付件、角色→岗位、工具页措辞。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_fix_terms3.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_fix_test_imports.py` | 补回被清理误删的模块级 import（测试里用到的私有别名）。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_fix_test_imports.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_fix_test_imports2.py` | 把上一轮插错位置的 import 挪到顶层第一个 class 之前（sys.path 初始化之后）。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_fix_test_imports2.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_fix_test_imports3.py` | 给 test_asr / test_cloud 补回被误删的私有别名 import。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_fix_test_imports3.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_gate_selftest.py` | 门禁自测：判定函数是否正确，以及「全答」时能否真的变绿。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_gate_selftest.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_gate_selftest2.py` | 门禁 v2 自测。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_gate_selftest2.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_gen_migration_list.py` | 无模块文档字符串；按文件名推断的历史脚本：_gen_migration_list | 历史脚本输入（见归档文件头/源码与 `E:\AI\_gen_migration_list.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_gen_report.py` | 无模块文档字符串；按文件名推断的历史脚本：_gen_report | 历史脚本输入（见归档文件头/源码与 `E:\AI\_gen_report.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_geom_probe.py` | 几何新题的爆红探针：逐条需求打印层 + 活跃题数 + 命中的 Q.ui.geom.*。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_geom_probe.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_l1_probe.py` | 跑每个失败的 L1 模块，抓出 NameError 的缺失名字与该文件现有 import 区。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_l1_probe.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_layer_saving.py` | 无模块文档字符串；按文件名推断的历史脚本：_layer_saving | 历史脚本输入（见归档文件头/源码与 `E:\AI\_layer_saving.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_newq_stat.py` | 新增题的爆红统计（机械口径）。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_newq_stat.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_nf_diff.py` | 无模块文档字符串；按文件名推断的历史脚本：_nf_diff | 历史脚本输入（见归档文件头/源码与 `E:\AI\_nf_diff.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_patch_example.py` | 无模块文档字符串；按文件名推断的历史脚本：_patch_example | 历史脚本输入（见归档文件头/源码与 `E:\AI\_patch_example.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_post_purge_check.py` | 删除后体检：语法、剩余用例、空类、空文件。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_post_purge_check.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_probe_disk.py` | 起一份真服务，建项目+工单，dump 落盘树，用于核对着陆路径。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_probe_disk.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_probe_list.py` | 看 projects-list 返回的项目项结构（新建后）。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_probe_list.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_probe_members.py` | 服务侧核对：spawn 后工单 roles 与 thread 的 role_threads 是否成形。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_probe_members.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_probe_ui.py` | 打开项目页并打印控制台/网络失败，定位"项目卡不出现"。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_probe_ui.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_probe_ui2.py` | 按 verify_e2e 的时序建项目，抓 RPC 响应与 toast。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_probe_ui2.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_purge2.py` | 删除私有专用用例（类感知版）：整类删、整函数删，最后删空文件。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_purge2.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_purge_private_tests.py` | 删除"只打私有函数"的用例；被 checks.yaml 点名的除外。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_purge_private_tests.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_qa_list.py` | 列出某条需求要答的题（qid / ask / answer_at / answer_shape / domain），供逐题作答。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_qa_list.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_qa_list2.py` | 用门禁自己的 applies() 列某需求的题（与门禁同口径，避免手写判定偏差）。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_qa_list2.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_qa_missing.py` | 无模块文档字符串；按文件名推断的历史脚本：_qa_missing | 历史脚本输入（见归档文件头/源码与 `E:\AI\_qa_missing.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_qa_stats.py` | 无模块文档字符串；按文件名推断的历史脚本：_qa_stats | 历史脚本输入（见归档文件头/源码与 `E:\AI\_qa_stats.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_rb.py` | 通用读需求 22 题装配：只填本需求特有的事实，其余给统一口径。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_rb.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_red_prefix.py` | 列某个前缀下仍红的需求、题量与路由，供分批答题。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_red_prefix.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_red_summary.py` | 列红色需求，按 id 前缀分组计数，便于挑下一批。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_red_summary.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_red_views.py` | 列仍红的 view-* 需求及各自缺几题。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_red_views.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_ref_check.py` | 检查是否还有对已删除测试模块的引用。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_ref_check.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_rename_keys.py` | 无模块文档字符串；按文件名推断的历史脚本：_rename_keys | 历史脚本输入（见归档文件头/源码与 `E:\AI\_rename_keys.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_replay_all.py` | 按依赖顺序重放全部答案源（幂等：每个脚本整体覆盖自己那几条需求）。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_replay_all.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_repro_l3.py` | 复现 L3 单场景：起服务 -> 跑 verify_e2e --scenario project -> 打印项目落盘。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_repro_l3.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_resign_inventory.py` | 按新的签名口径回填 ui-inventory.json 的 sig（视图区块未变，只是算法去掉了 answers 噪声）。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_resign_inventory.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_routes.py` | 打印需求的路由序列、effects 与 tags（门禁同口径）。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_routes.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_smoke_import.py` | 导入冒烟：遍历 ai_new/modules 下全部包并 import，任一失败即报。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_smoke_import.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_state_anchor_check.py` | 无模块文档字符串；按文件名推断的历史脚本：_state_anchor_check | 历史脚本输入（见归档文件头/源码与 `E:\AI\_state_anchor_check.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_sync_progress.py` | 同步进度文档：demands-migration.md 与 DESIGN-PHILOSOPHY.md 的数字与勾选。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_sync_progress.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_sync_progress2.py` | 把进度数字回填到 docs/demands-migration.md 与 DESIGN-PHILOSOPHY.md §9。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_sync_progress2.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_test_audit.py` | 调研 agent_test 的形态：规模、耦合方式、重复度。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_test_audit.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_test_audit2.py` | 量化"业务字面量耦合"与装配重复。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_test_audit2.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_test_audit3.py` | 无模块文档字符串；按文件名推断的历史脚本：_test_audit3 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_test_audit3.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_test_audit4.py` | 无模块文档字符串；按文件名推断的历史脚本：_test_audit4 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_test_audit4.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_to_lf.py` | 把指定文本文件的 CRLF 统一成 LF（UTF-8 不动 BOM，二进制跳过）。重跑幂等。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_to_lf.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_view_dump.py` | 把 view-*.yaml 的 view 区块压成一行摘要：sections/data/empty/actions/forms/menu。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_view_dump.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_views_lib.py` | 视图题的成套作答器：按每个视图自己的 view 区块填 37 题。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_views_lib.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/_wt.py` | 写类需求的 35 道通用写盘题（同一套 store 写盘机制，只有落点/粒度按需求覆盖）。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\_wt.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/apply_d8_d9_text.py` | cloud-profile-save 正文落地 D8 + D9（规则性批量改写，用脚本执行）。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\apply_d8_d9_text.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/apply_inherit.py` | 给 18 条需求加根字段 inherit: [platform-contract]（幂等，已有则跳过）。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\apply_inherit.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/apply_inherit_all.py` | 给全部在役需求加根字段 inherit: [platform-contract]（幂等，已有则跳过）。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\apply_inherit_all.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/b02_ledger.py` | B02 台账归并：把六条 verify 产物的 drift 追加进 E:\AI\drift-ledger.json。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\b02_ledger.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/b03_ledger.py` | B03 台账归并：把 B03 六条 verify 产物的 drift 追加进 drift-ledger.json（scope=B03）。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\b03_ledger.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/b_reaudit.py` | 存量批澄清复核汇总：生成 E:\AI\batches\clarify-reaudit.md（PROCESS-RULES §10.7 ③）。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\b_reaudit.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/compare_fresh.py` | 对比 _fresh（无继承）与 _fresh2（有 inherit）的四类计数变化，只算两边都有的需求。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\compare_fresh.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/d11_impact.py` | D11 影响面清单：数清楚 code-docs 家族退役要动多少东西，逐项标 删/改/留。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\d11_impact.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/draft_clarify.py` | 草案的四类计数对比：主文件（补写前）× 草案（补写后），逐条跑 --clarify。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\draft_clarify.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/draft_stats.py` | 草案统计：每条草案的来源三分类计数（新增列表条目口径）+ what 子段仍未覆盖情况。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\draft_stats.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/eval_scan.py` | 扫描器命中率评估：召回（对已知 GT）+ 精度代理（符号是否在 yaml 原文里出现过）。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\eval_scan.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/fix_errors_src.py` | 把指定文件 what.errors 段内「项目规则」来源统一改成平台既有约定来源。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\fix_errors_src.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/fix_legacy_anchors.py` | 一次性修复：前 6 条红 yaml 的非法 verified_by（文件:行）机械转 state: 锚点。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\fix_legacy_anchors.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/fix_policy_keys.py` | 修复 patch_policy_fixtures.py 的产物：把未加引号的键名补回引号。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\fix_policy_keys.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/flt_derived.py` | 把 §10.2 的 value=unknown + derived 写法机械转成 value=可推出部分（不动语义）： | 历史脚本输入（见归档文件头/源码与 `E:\AI\flt_derived.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/gap_matrix.py` | 把 18 条需求的新答产物按「每缺哪几题」汇总成一张表。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\gap_matrix.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/impl_summary.py` | 汇总 _impl 下所有 verify.json：按 kind 计数，并把「用例缺口」从 missing 里分出来。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\impl_summary.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/inherit_selftest.py` | 验证 inherit 机制：继承来的 what 能支撑答案，锚点落在父需求 yaml 上也解析得通。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\inherit_selftest.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/ledger_two_level.py` | 两级门禁的台账落地：requirement-blocked / impl-blocked / done。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\ledger_two_level.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/make_impl_queue.py` | 按模块族切 impl 核对队列（每组 ≤6 条，退役/契约不进队列）。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\make_impl_queue.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/mech_pass.py` | 机械层：把 yaml 里已persist的 answers 适配成 clarify.json，再过澄清门禁取四计数与缺口。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\mech_pass.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/normalize_clarify.py` | 按 PROCESS-RULES §1 的锚点规范归一 clarify.json（只动路径前缀与非法 value，不动语义）： | 历史脚本输入（见归档文件头/源码与 `E:\AI\normalize_clarify.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/normalize_platform_src.py` | 把草案里的平台约定来源注释统一成一种写法。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\normalize_platform_src.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/patch_demand_readers.py` | 把所有"读需求 yaml"的入口统一过 _schema.flatten。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\patch_demand_readers.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/patch_policy_fixtures.py` | 测试夹具批量补全：所有 "policy": {...} 字面量必须带齐 6 个必填键。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\patch_policy_fixtures.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/probe3.py` | 我们的工具清单（tools.yaml 里的 name） | 历史脚本输入（见归档文件头/源码与 `E:\AI\probe3.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/probe_crewai.py` | 无模块文档字符串；按文件名推断的历史脚本：probe_crewai | 历史脚本输入（见归档文件头/源码与 `E:\AI\probe_crewai.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/probe_crewai2.py` | 无模块文档字符串；按文件名推断的历史脚本：probe_crewai2 | 历史脚本输入（见归档文件头/源码与 `E:\AI\probe_crewai2.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/probe_ours.py` | 1) 代码规模 | 历史脚本输入（见归档文件头/源码与 `E:\AI\probe_ours.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/qa_fresh.py` | 按需求逐条做"全新上下文"问答：一条需求一次独立 completion，串行推进。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\qa_fresh.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/reclass_drift.py` | drift 口径统一：只保留 code↔promise 真冲突。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\reclass_drift.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/redo_merge.py` | 把 spec-out/redo/<id>.redo.json 的重答结果合并回 spec-out/<id>.clarify.json。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\redo_merge.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/redo_plan.py` | 从 12 份 spec-out/<id>.clarify-review.json 提取 redo 题号，生成重答派单清单。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\redo_plan.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/redo_report.py` | 12 条需求重答前后四类计数对比 + 仍判 unknown 的题目清单。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\redo_report.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/scan_consistency.py` | 需求 × 实现 机械一致性扫描器（五类）。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\scan_consistency.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/spec_agent.py` | 一条需求 = 一次全新 LLM 调用（无历史、无别的需求的答案可抄）。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\spec_agent.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/split_diff_report.py` | 204 条全量迁移的逐条等价指纹（对照 spec-out/_yaml-before-split 原件）。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\split_diff_report.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/src_dist.py` | 统计 18 条需求当前正文（what/how）里每条断言的来源分布。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\src_dist.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |
| `tools/demand/_archive/summary_gaps.py` | 汇总 18 条需求的新答情况：逐条跑 --clarify，输出四类计数 + 缺口题号清单。 | 历史脚本输入（见归档文件头/源码与 `E:\AI\summary_gaps.py` 原件） | 控制台输出与历史产物；归档副本仅供追溯 | 否（一次性历史脚本，未做幂等改造） |

## 相关报告

- 盘点表：`E:\AI\batches\d10-inventory.md`
- 重放 hash 对照：`E:\AI\batches\d10-replay-report.md`
- 重放器：`tools/demand/replay_d10.py`（默认 18 条 × 6 条只读命令，108/108 命令与 18/18 bundle 逐字节一致；另在临时沙箱完成 18/18 merge_spec 产物 hash 对照）。

## 硬边界

- 只写入 `tools/demand/` 与 `E:\AI\batches\d10-*.md`。
- 不删除 `E:\AI` 根目录原脚本；不改 `ai_new/`、`scripts/`、`docs/`；不执行 git commit。
