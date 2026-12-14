# Hive 门禁与测试的问题来历

2026-12-13 · 总工独立回溯 · 基线 `2c985608` 加本地复审材料。[登记索引](registry.md)覆盖本次快照的 33 个执行项、1 个辅助库和 1 个报告项。下文按问题归档，一个问题可以关联多项检查。未收录的测试仍待追溯。

从仓库根目录运行 `py -3.13 -B docs/gate-history/why.py M02`，也可传规则、脚本名、测试名或用 `Get-Content <日志路径> | py -3.13 -B docs/gate-history/why.py -` 在本机匹配。脚本只读取这两份文档。按标识找到的记录是排查起点，不能据此断定本次根因。

**读法**　“记录”可追到提交、代码原注或复审原件。提交用 `git show <短哈希>` 查阅。规则说明只证明设计者记录过这种风险。复审反例只在当时副本成立，后续有 [v3 回交](../reports/2026-12-13-meta/delivery-v3/README.md)，本文不作验收裁决。“复验”是总工提出的区分方法，未声称已经执行。下方的关联名只用于检索，包含相邻检查。

## 01　秘书收到消息，没人接手
关联 `gate_demand_lifecycle` `secretary-intake` `secretary-flush` `test_autoflush_demand_processes_queue_without_manual_flush`

**记录**　[门禁原注](../../scripts/gate_demand_lifecycle.py)记载“入队有、消费无”。视图引用了入口，运维能手动调用消费函数，两端都能通过引用扫描。自动处理修复见 `bed41a3d`，异步交接检查见 `6c548afa`。

**复验**　发带唯一标识的群消息，不手动 flush，追同一消息从入队、事件发出到消费者处理的结果。对照组只断开订阅，保留两个入口。若仍绿，查测试是否偷偷代替用户触发消费。静态声明齐备仍需行为证据。

## 02　项目路径能设置，表单却没把值送到
关联 `gate_wiring` `test_set_root_empty_restores_default_and_bad_root_rejected`

**记录**　[接线原注](../../scripts/gate_wiring.py)及 `749c380e` 明记项目路径 root 漏接。别处调用过该路由，能力检查就能通过。关联的后端测试只涉及空值和非法值。

**复验**　选择一个与默认值不同的合法目录，从表单沿 submit、需求 with、API 入参逐段核对，最后重新读取项目。只断开 root 映射，保留路由调用，检查能否指出首次丢值的位置。不要用默认目录或新增豁免掩盖差异。

## 03　写了禁用条件，禁用态一直不显示
关联 `gate_views` `condOf`

**记录**　[门禁原注](../../scripts/gate_views.py)明确记录 `row.disabled == true` 中的空格曾使解析失败。修复见 `3b57f135`，视图检查见 `ea8eca2c`。

**复验**　让真实 JS 引擎分别处理带空格与紧凑写法，每种都喂 true 与 false，检查控件状态。只把现有 YAML 全改成紧凑写法会留下解析缺陷。

## 04　队列没加载出来，却像没有项目
关联 `test_render_distinguishes_missing_from_empty` `test_queue_error_and_empty_texts_are_distinct` `test_view_spec_splits_empty_and_error_text`

**记录**　`df6519f8` 区分队列数据缺失与正常空列表，[回归测试](../../ai_new/modules/agent_test/private/test_console_view_notice.py)见 `fe7a8809`。现有材料没有给出首次报障工单。

**复验**　同一页面分别注入缺失、空数组、含一条项目的数据。检查用户能否区分加载失败、成功但为空、成功且有内容。两条文案不同仍可能绑错分支。

## 05　旧链接打开成功，用户却走错了页面
关联 `test_resolve_reports_unknown_view_instead_of_silent_fallback` `test_resolve_reports_retired_view_with_alternative` `test_app_renders_retired_and_unknown_notice` `test_boot_keeps_unknown_view_key`

**记录**　`e2a6a177` 处理未知、退役视图静默回落，`fe7a8809` 增加回归保护。HTTP 200 与静默回落可以同时成立。

**复验**　用正常、明确退役、拼错的三个链接进入。检查保留的目标键、提示和退役替代入口，正常页面不应误报。只检查响应码无法发现错误去向。

## 06　核对看似缺了 186 条，实际先读错了目录
关联 `gate_demand_qa` `resolve_verify_dir` `resolve_clarify_dir`

**记录**　`126e4079` 记载 --impl 只取根目录 13 份 verify，报 186 条未核对、0 冲突。改用正确来源后当时的 190 条漂移中有 41 条缺失、30 条未声明、119 条冲突。两组数字属于历史快照。

**复验**　先记录实际解析路径、文件数和一个样本的来源。让根目录与 _impl 放不同内容，分别验证显式目录、分区目录、根目录回退。输入来源对齐后再处理真实差异，切勿按第一次计数批量补答案。

## 07　只答了题，却被要求重扫界面
关联 `gate_inventory` `dom_sig` `ui_inventory`

**记录**　[旧诊断手册第 6 节](../gate-messages.md)记录需求 answers 曾引发清单过期。决定 DOM 的 view 区块与前端脚本才是该签名关注的输入。

**复验**　固定视图仅改答案，签名应稳定。再单改一个可点控件的去向，签名应变化，回查实际清单。只回填 hash 会跳过结构核对。旧手册所述一次性迁移不能当成日常处置。

## 08　装过浏览器，浏览器测试却全部跳过
关联 `gate_skips` `gate_ci_parity` `CHROME`

**记录**　`d5f6870c` 记录 CI 48542747948，Chromium 在 Playwright 缓存中，测试从 CHROME 或 PATH 找不到。跳过检查暴露了 L9 缺口。关联的本地与 CI 口径追踪见 `112ef69e`。

**复验**　在测试进程里核对实际路径、文件可执行性、浏览器启动和用例执行数。对照环境让路径不可用，应能识别未执行。跳过数减少也可能来自漏收集，需同时看预期用例。

## 09　工具确实并发，Windows 上仍超时
关联 `test_react_tool_calls_run_concurrently`

**记录**　`27483c4a` 记载 Windows Python 3.11 的固定回包耗时使 0.38 秒墙钟断言误报。当时每次工具调用耗时 0.15 秒，修复改看进入间隔小于 0.10 秒，另留总耗时上限。

**复验**　留两次调用的进入和退出时间。让工具重叠执行并单独延迟回包，再强制串行。前者仍应识别并发，后者应失败。只放宽总超时可能连串行也放过。历史数字依赖夹具。

## 10　测试只读到了响应头
关联 `test_http_body_framing_edges` `bad_framing`

**记录**　`33eccb7d` 记载 CI 首次 recv 仅含头，导致测试误判拒绝响应缺少 bad_framing。修复按 Content-Length 读全再断言。

**复验**　将同一合法错误响应分包与合包交付，结果应一致。再给完整但错误的错误码，仍须报错。保留读取上限与超时，避免用 sleep 猜分包时机。

## 11　AI 收到一串哈希，无法判断该修什么
关联 `PS-03` `gate_prompt_semantics` `test_six_fields_present_and_rendered` `test_missing_fields_detected`

**记录**　[PS-03 原文](../../scripts/gate_prompt_semantics.py)和 `be544555` 明列只有哈希、计数且缺修复指引的风险。[诊断测试](../../ai_new/modules/agent_test/private/test_gate_diagnostics_repairable.py)覆盖字段与渲染。这里没有某个 AI 实际改错哈希的事故证据。

**复验**　把第 07 条的两种输入分别交给只看报错和仓库的接手者。要求其指出变化来源、需要保留的行为和能推翻自己判断的对照。若两次都建议刷新签名，即使字段齐全也暴露了反馈缺陷。

## 12　很多答案指向同一个断言
关联 `C-001` `gate_assertion_diversity` `QA-01` `gate_demand_assertion` `test_degenerate_anchor_yields_repairable_diag`

**记录**　[争议账本 C-001](../contest-log.md)记录 28 个视图的 1472 条答案只有 43 个不同锚点，单锚最多承载 140 条。28/30 转入 contested。[QA-01](../../scripts/gate_demand_assertion.py)另筛 expect:1 等写法。聚集与万能断言是不同信号，均不能直接裁定每条答案的真假。

**复验**　挑同锚下两项独立承诺，分别只破坏其中一项，记录哪条断言因何失败。拆成多个名字、改写同义句不能证明区分力。若共同事实确能支持多题，记录适用边界。

## 13　需求能被读取，业务却可能根本没发生
关联 `C-002` `gate_demand_assertion` `_loads_via_gate`

**记录**　[争议账本 C-002](../contest-log.md)记录两处平台用例只检查加载或核对。原记录临时保留它们防答案整块丢失，撤下行为题引用。该处置当时待复核。

**复验**　删答案块应触发完整性检查。保留完整答案并断开业务动作，应由行为测试失败。直接删掉加载测试会丢失第一层保护。

## 14　待定事项在写回时消失，系统显示已答
关联 `W03` `Q05` `write_back_clarify` `write_back_safe` `gate_demand_qa`

**记录**　第二轮复审的[候选](../reports/2026-12-13-meta/codex-review-v2/evidence/candidate.json)带 gap，原评估为 partial。[落盘件](../reports/2026-12-13-meta/codex-review-v2/evidence/written.yaml)丢失 gap，[输出](../reports/2026-12-13-meta/codex-review-v2/evidence/role.log)却是 answered=1、partial=0、GATE PASS。

**复验**　比较候选、落盘件、重新独立读取后的未决内容。可写入并保留未决，或写前拒绝并保留原件与候选。另用完整答案验证正常写入，核对兄弟题和 claim。不得替所有者补决定。

## 15　登记里有，执行集合里没有
关联 `G01` `G03` `G04` `gate_assertion_freeze` `governance_contract` `ci_static`

**记录**　[第二轮本地矩阵实验](../reports/2026-12-13-meta/codex-review-v2/evidence/matrix.log)只用 exclude 排除冻结检查，登记仍过、破坏试验仍检出、整套仍 33/33。没有远端运行。本例选冻结检查作样本，未证明冻结逻辑有错。

**复验**　比较原矩阵和仅排除一项的矩阵，逐项核对实际展开命令。无法展开时说明未知。登记存在、执行命令存在和该组合真实运行是三件事。

## 16　多改一个无关文件，违规就消失
关联 `H03` `gate_change_coupling` `gate_evidence_change`

**记录**　第二轮新增 coral.erase [单独失败](../reports/2026-12-13-meta/codex-review-v2/evidence/H03-alone.json)，改只用 coral.peek 的标题就[通过](../reports/2026-12-13-meta/codex-review-v2/evidence/H03-other.json)。[另一案例](../reports/2026-12-13-meta/codex-review-v2/evidence/H03-metrics.json)中无关 scripts/README.md 抵消了孤立 metrics 变更。

**复验**　固定对象，分别无配套、配无关文件、配真实声明或来源。只有第三组能说明关联。让报错列出待证明的对象和实际匹配对象，未知关联留给复核。

## 17　断言报错相同，真正要测的那行没执行
关联 `M02` `gate_mutation_discrimination`

**记录**　第二轮目标为 retries，只改 balance，前一断言先报 2 != 1，目标行未执行，仍被[计作 killed](../reports/2026-12-13-meta/codex-review-v2/evidence/M02-wrong-only.json)。另有[真命中与实现抛错对照](../reports/2026-12-13-meta/codex-review-v2/evidence/M02.json)。

**复验**　先确认基准通过。分别只改目标、只改邻近值、让实现抛同文异常。仅第一种能证明目标断言拦截了错误。归属不清时记录未证实，不能为了结案把任意失败算作成功。

## 18　一条不存在的回执使队列显示完成
关联 `Q04` `fresh_queue` `mark_queue_done`

**记录**　[首轮 Q04](../reports/2026-12-13-meta/codex-review/README.md)把当前摘要与不存在的 spec-out/never-issued.json 写进旧队列，刷新后仍为 done/valid。路径形状和输入摘要可以同时正确。

**复验**　保持摘要相同，换成不存在、他轮产生、本轮真实产出三种回执。核实派单、时间、来源和产出。失效时保留历史，不能手填 done。

## 19　一题自签，另外 37 题也被带过
关联 `S01` `S02` `S04` `S06` `semantic_verdict` `gen_demand_ledger`

**记录**　首轮在一题内自填 verify 与虚构依据，[账本](../reports/2026-12-13-meta/codex-review/evidence/S01-row.json)显示 1 条 semantic、37 条 pending，整体 pass。这里既有来源问题，又有汇总问题。

**复验**　先对同一题比较自填与独立有效回执，再固定一题有效、其余未决。逐题展示裁决归属、所绑定的答案版本及剩余未决数。单题有效不能自动清空其余题。

---

### 给下一位接到报错的人

先写一句用户会观察到的损失，附上本次真实输入和首次偏离预期的位置。挑一个外观很像、结论应相反的样本。保留修前和修后两组结果，说明改动为什么能区分它们。若旧现场无法复现，记录差异，允许结论为“历史原因不适用”或“证据不足”。

**示例反馈（建议稿，未接入运行时）**　M02 本次目标是 retries。balance 先失败，执行停在第 8 行，第 9 行没有执行。当前证据无法说明重试次数错误会被发现。请先保留这次失败，再单独改变 retries，核对失败位置。若二者仍不可区分，提交两份轨迹供复核，暂不计为检出。

新增记录时保留原始链接、当时版本、漏判或误判的原因、正反对照和未知项。若只有现行规则，先写入待查线索。历史记录不代替现行授权、需求裁决或[开放决策](../open-decisions.md)。
