# 修复 Todolist（含二次确认）

> 来源：`docs/review/2026-12-09/` 五份报告 → `BACKLOG.md`（63 条）→ 本清单。
> **二次确认**＝我用脚本/AST/grep 逐条回仓库复核过，不采信报告转述。复核脚本：`/tmp/vfy.py`（会话内）、`artifacts/review/scripts/04_internal_calls.py`（审视方，可复跑）。
> 结论标记：✅ 成立｜⚠️ 改写后成立（口径/数字需修正）｜❌ 不成立（删除）
> 统一完成标准：**新增用例名 + 命令原文 + 退出码 0**，缺一不算 closed。
> 统一用例要求（项目规则）：每项改动至少补该需求适用的 **N 正常 / C 并发 / F 异常注入 / R 恢复** 场景之一，并在 `checks.yaml` 登记。

---

## 批次 B0 · 基线与可复现（5 项，必须最先）

| # | 事项 | 二次确认 | 证据 | 动作 | 完成标准 |
| --- | --- | --- | --- | --- | --- |
| B0-1 | `precheck.py` 覆盖率合并参数 `-d` 错误，全量覆盖率跑不通 | ✅ | `precheck.py`：`coverage combine --keep -d <data>` | 改为 `COVERAGE_FILE` 环境变量 + `--keep`，与 CI 同口径 | `precheck.py --fast --relax-python --jobs 8` 退出 0，且覆盖率阶段有 `coverage.json` 产物 |
| B0-2 | `test_blackbox_l8` 超长 body 抛 `BrokenPipeError` | ⚠️ 待复现 | `05-bugs.md` P2 | 用例改断言"不 500 且不抛"，服务端补 socket 超时（与 R-01 合并） | `run_tests.py --modules test_blackbox_l8` 退出 0 |
| B0-3 | `test_e2e_archive_readonly` 断言 1 条备注实际 0 | ⚠️ 待复现 | `05-bugs.md` | 先定语义：只读归档应产出 0 还是 1 条备注；定后改断言或补逻辑 | 同命令退出 0 + 语义写进 `docs/testing-layers.md` |
| B0-4 | `test_cloud_seal` 单跑 >8 分钟、泄漏 26 线程 | ⚠️ 待复现 | `05-bugs.md` | 每用例 `ctx.shutdown()`，共享一个 ctx 或显式回收 | 单跑 <2 分钟，`threading.active_count()` 回到基线 |
| B0-6 | 架构闸 3 处违规（审视方 HEAD 复跑确认） | ✅ | `tickets/__init__.py` `import json`、`:380` 直调 `store.append_text`；`runtime/private/_core.py` `import os` | 去 json 用 codec；审计行交 effect 走 runtime.apply；workers 参数由 boot 落 ctx 属性 | `gate_architecture.py` 退出 0 |
| B0-7 | 覆盖率两分片共用 `/tmp/hivecov`，`run_tests.py:150` 启动即清空，分片 1 清掉分片 0；`archcov` 从不并入 | ✅ | `run_tests.py:150`、`precheck.py:99-127` | 每分片独立目录 + 三段合并（shard0/shard1/arch） | 合并后行数 ≥ 单测覆盖基线，覆盖率闸真跑 |
| B0-8 | `test_blackbox_l8` 是负载相关 flaky（413 先关连接、客户端 EPIPE） | ✅ | 单跑 25.6s 通过 | 客户端容忍 EPIPE/413，服务端先写响应再关 | 连跑 3 次全绿 |
| B0-9 | `test_e2e_archive_readonly` 断言过期：产品已 `write`→`update` | ✅ | `test_e2e_archive_readonly.py:181` vs `tickets/__init__.py:266` | 改断言为 update，并补一条"写入仍发生"的实质断言 | 同命令退出 0 |
| B0-10 | `test_cloud_seal` 832.9s：`_fixtures.stage()` 每例复制 94MB（`agent/logs/data` 已 71MB 运行期日志） | ✅ | faulthandler 栈 | `stage()` 只复制 tracked 数据（git ls-files），运行期日志不入 fixture | 单跑 <60s，线程数回基线 |
| B0-5 | 13 条 bug 缺"先红"证据 | ✅ | — | 为 R-01～R-13 各写一个必然失败的用例（可先 skip 标注） | 一次性红→绿：修复前 13 条红，修复后全绿 |

---

## 批次 B0.5 · 临时脚本工具化（8 项）

> 现状：审视期间产生了 8 个一次性统计脚本（`artifacts/review/scripts/01_module_imports.py` ～ `04_internal_calls.py`、`analyze_*.py`）+ 会话内 `/tmp/vfy.py`、`/tmp/probe_seal.py`。它们算出的数字正是本清单的证据，却散在仓库外、不可复跑、口径各异。收成工具后，"看护"才有第二只眼：报告数字可复现，阈值可进 CI。

| # | 事项 | 二次确认 | 动作 | 完成标准 |
| --- | --- | --- | --- | --- |
| T-01 | 统一入口 | ✅ 现有 `scripts/audit_flow_contract.py`、`audit_click_machine.py` 已占用 `audit_*` 命名 | 新建 `scripts/audit.py` + `scripts/lib/audit/`（`modules.py`/`demands.py`/`routes.py`/`calls.py`/`funcs.py`/`gates.py`/`scenarios.py`），复用已有 `lib/scan`（`python_scan`/`js_scan`/`demand`），不另写解析器 | `python3 scripts/audit.py --help` 列出 7 个子命令；`--json` 可机读 |
| T-02 | 依赖与越界 | ✅ | 迁入 `01_module_imports.py`：模块导入图、跨模块直边、公开面三类统计 | `audit modules --json` 输出与报告一致（23/19 模块、边数） |
| T-03 | 需求规模 | ✅ | 迁入 `02_demand_stats.py`：步数分布、零步、直绑率、`when/foreach` 使用 | 输出 204 / 624 / 3.06 与本次复核一致 |
| T-04 | 路由覆盖 | ✅ | 迁入 `03_route_coverage.py`：注册路由、需求直绑、`ctx.api.call` 字面量边 | 输出 531 处 / 144 路由 |
| T-05 | 直调台账 | ✅ | 迁入 `04_internal_calls.py`，并**接进门禁**：UNREGISTERED>0 即红（同时关闭 A-08） | 人为去掉一条登记即红 |
| T-06 | 函数规模看护 | ✅ AST 实测 | 新写：按行数/分支/调用排序，读 `scripts/audit-thresholds.json`；超阈值红（把 D 族从一次性整改变常驻看护） | `_route_run` 设为 200 行阈值时红；拆分后绿 |
| T-07 | 门禁清单与耗时 | ✅ C-06/C-01 | 新写：从 `ci.yml` matrix 生成清单、跑 `gate_*` 计时、输出最慢 5 条 | 与 `precheck` 清单 diff=0；耗时表可用 |
| T-08 | 场景标签矩阵 | ✅ C-09 | 新写：需求 × N/C/F/R 标签矩阵 + 豁免表，输出空白清单（供 C-09 复用） | 空白数 = 门禁判定数 |

**配套约束（写进 `scripts/README.md`）**：仓库内不许留一次性脚本；统计口径只许来自 `audit.py` 子命令；报告与文档里的数字必须标"由 `audit <sub>` 生成"。

---

## 批次 B1 · 安全与数据正确性（13 项）

| # | 事项 | 二次确认 | 位置 | 完成标准 |
| --- | --- | --- | --- | --- |
| R-01 | HTTP 入站无 socket 超时、无并发上限 | ✅ | `http` | 超时 30s + 并发上限；用例：慢速 body 不占线程、超时返回 408 |
| R-02 | cloud SSRF 被 userinfo 绕过（`http://ok@evil/`） | ✅ | `cloud` 校验 | 先解析 host 再比白名单，拒 userinfo；用例：3 种绕过形态全拒 |
| R-03 | `channel.post` 先 settle 后落盘，重放丢消息 | ✅ | `channel` | 先落盘后 settle；用例：落盘失败 → 不 settle 且可重放 |
| R-04 | shm 信箱未 chmod | ✅ | `store/shm` | 0600；用例：权限位断言 |
| R-05 | 客户端可预置 `caller=global` | ⚠️ 改写 | `_registry.py:253` `caller or _implicit_caller()` | 显式 caller 只接受可信来源（需求引擎/boot/平台），HTTP 入站一律忽略；用例：伪 caller 被降级 |
| R-06 | `channel.tail/since` 非数字参数抛 ValueError 变 500 | ✅ | `channel` | 参数校验返 400；用例：字符串/负数/溢出 |
| R-07 | IPC 令牌非常量时间比较 | ✅ | `store/ipc` | `hmac.compare_digest`；用例：断言实现（源码探针） |
| R-08 | platform 路由表损坏时 fail-open | ✅ | `_registry.py:255` `if not entries: return` | 改 fail-closed，启动期告警；用例：坏表 → 业务直调被拒 |
| R-09 | rsync `-e` 拼 shell | ✅ | `cloud` | 参数列表化，禁 shell=True；用例：含空格/元字符路径 |
| R-10 | `exec.run` stdin 写入在超时看护之前 | ✅ | `exec` | 先起看护再写；用例：不读 stdin 的子进程不挂死 |
| R-11 | shm 单槽并发互相覆盖 | ✅ | `shm` | 按 msg_id 分槽/加锁；用例：10 并发写不丢 |
| R-12 | WebDAV Digest cnonce 确定性、nc=1 | ✅ | `cloud` | 随机 cnonce + nc 递增；用例：两次请求 nc 不同 |
| R-13 | `stream_events` 时间戳游标可漏推 | ✅ | `http/sessions` | 改单调序号游标；用例：同毫秒两事件不漏 |

---

## 批次 B2 · 门禁真实化（12 项）

| # | 事项 | 二次确认 | 证据 | 动作 | 完成标准 |
| --- | --- | --- | --- | --- | --- |
| A-05 | 写盘闸恒空集：用过滤 internal 的 `routes()` 与写集合求交 | ✅ | `test_core.py:330-347` 与 `_registry.routes()` 过滤 internal | 改全量注册表 + 加反例（往 `store.write` 塞一条未授权即红） | `test_write_routes_are_governed[反例]` 红→绿 |
| A-08 | 8 处跨模块直调未登记 `internal-calls.yaml` | ✅ 实测 8 条 | `04_internal_calls.py` 输出 file:line | 逐条登记或改走 api；并把该脚本接进门禁 | 脚本 UNREGISTERED=0 且进 precheck |
| C-01 | `gate_docsync` 是 `gen_docs --check` 子集且独占 276s | ✅ | `gate_docsync.py:31` | 删 gate_docsync，CI 直接跑 `gen_docs.py --check`（补 facts_stale） | 静态门禁总时长下降 ≥200s，闸数 18→17 且全绿 |
| C-02 | 前端六件套 + copy 重复 glob 同一批 yaml | ✅ | 6 个 gate 文件 | 合并为一次扫描、多规则产出（`scripts/lib/scan`） | 同断言数不变，扫描次数=1 |
| C-03 | `gate_inventory` 近伪门禁（生成器不在 CI） | ✅ workflow 无 ui_inventory | — | 生成器接进 e2e ui job，或并入 controls/screens | e2e.yml 有生成步骤 + 快照 diff 红可复现 |
| C-04 | 覆盖率三闸在 100% 口径下互相包含 | ✅ coverage.json 全 100 | `gate_coverage.py:75-104` 死代码 | 合为一次采集三段评估，删死代码 | 覆盖率闸 3→1，覆盖率不变 |
| C-05 | `gate_skips` 只扫 6 模块，`test_web_headless` skip 不可见 | ✅ | `gate_skips.py:27-30` | 全量 AST 扫 skip + 6 模块运行时核对 | 人为加一个 skip 即红 |
| C-06 | CI / L0 / gates 清单分叉，`test_http_server` 跑两遍 | ✅ L0 15 vs CI 17 | `l0_static.py`、`ci.yml:96` | 清单单一来源（由 ci.yml matrix 生成 L0） | 三处清单 diff=0；http_server 只跑一次 |
| C-07 | 四条 `--self-test` 未接 CI | ✅ grep 0 引用 | copy/wiring/demand_lifecycle/levels | 统一 `precheck --self-test` 段 | 反例注入失败时 precheck 红 |
| C-09 | 缺「需求×场景」矩阵门禁（设计已有） | ✅ 文件不存在 | `04 §五` | 实现 `gate_scenario_matrix.py`：每需求必须登记 N/C/F/R 或豁免；矩阵由 `audit scenarios` 产出 | 抽掉一条场景标签即红 |
| C-10 | 静态 IO 闸按行 startswith，`from os import path` 可绕 | ✅ | `test_architecture.py:212-241` | 改 AST ImportFrom | 反例如红 |
| B-11 | `ARCHITECTURE.md:136-140` 说"when 判失败"，引擎已实现 | ⚠️ 原 A-02 改写：引擎正确、文档过期（`_lang.py:5,19-20`、`test_demands.py:309-333`） | 同上 | 文档改写为"允许显式 when/foreach，禁 until/wait/retry/parallel/compensate/branch" | 文档字面与 test_demands 禁列表一致；由 gate_docsync 看护 |

---

## 批次 B3 · 文档与登记（11 项，全部改成可校验）

| # | 事项 | 二次确认 | 修正后事实 | 动作 |
| --- | --- | --- | --- | --- |
| B-01 | 模块数 21 vs 23 | ✅ 实测 common 23 / agent 19 | 23 / 19 | 生成，不手写 |
| B-02 | 验收组 6+1 vs 22 启用（顶层 31） | ✅ | 22 启用 / 31 顶层 | 生成 |
| B-03 | 启动模块 2 vs 7 | ✅ api/http/runtime/tools/health/sessions/timer | 7 | 生成 |
| B-04 | "根目录只有两个脚本" vs 3 目录 | ✅ 根 .py 2，目录 3 | 改写措辞 | 手改 + 白名单同步 |
| B-05 | 工单路径写错 | ✅ | `tickets/data/projects/<p>/tickets/<id>/` | 手改 |
| B-06 | 能力豁免 5+3 | ⚠️ `capability-routes.yaml` 只各 1 条引用，真实清单在别处 | 需先从 `test_architecture` 豁免表取真值 | 脚本生成豁免表 |
| B-07 | api/data 三个 yaml 未进布局 | ✅ | 3 个文件 | 手改 |
| B-08 | 覆盖率 90%/80/67/65 残留 9 处，实际 100% | ✅ | 100% | 批量替换 + gate 校验数字来源 |
| B-09 | Windows 强隔离 supported=false 但已有 winjob 分支 | ✅ | 拆"代码路径存在 / 真机 verified" | 改写 |
| B-10 | 两份纲领对"迁移在谁"表述互斥 | ✅ | 以引擎职责为准 | 统一 |
| A-06 | internal 是无成文第四类 | ✅ internal=True 13 处 | 13 处 | 在 ARCHITECTURE 补"内部路由"分类与登记规则，并让公开面闸读它 |

---

## 批次 B4 · 场景与用例（9 项）

| # | 事项 | 二次确认 | 修正后数字 | 完成标准 |
| --- | --- | --- | --- | --- |
| E-01 | 强故障注入/强恢复太少 | ⚠️ 口径差：实测 2045 方法 / 并发 117 / 故障 374 / 恢复 64（报告 152/406/118） | 以标签为准，不以方法名猜 | 强 F ≥60、强 R ≥60（按需求矩阵补） |
| E-02 | 大量需求无场景标签（按审视方六列矩阵：正常 135 需求级 / 并发 3 / 故障 2 / 恢复 5 / 弹性 0 / 多节点 0） | ⚠️ 实测 204 需求 / 624 步 / 均值 3.06 / ≥10 步 7 条 / checks 显式点名 41 | 空白 163（报告 192 口径含 covers_all） | 每需求 N 必登记，C/F/R 有则登记有则豁免；由 C-09 看护 |
| E-03 | 项目/工单/交付件/渠道四域并发恢复薄 | ✅ | 项目 4 方法 0 并发 | 四域各补 ≥3 C + ≥2 R |
| E-04 | L4/L7 演练不绑需求 id | ✅ | — | 每个 drill 反指 ≥1 需求 |
| E-05 | 业务级崩溃恢复缺真 E2E | ✅ | — | 工单冻结锁/会话 checkpoint/秘书队列/定时 fired 槽位各 1 条 SIGKILL+重启 E2E |
| E-06 | `test_core.py` 4790 行 175 方法 | ✅ | 同 | 拆 4 文件，分片可按文件切 |
| E-07 | `test_architecture.py` 断言密度 1.21 | ✅ | 33 方法 40 断言 | 提至 ≥2.0 |
| E-08 | 云化多节点维度 0 用例 | ✅ 审视方六列矩阵：需求级 0，仅域级/脚本 78，完全空白 126（62%） | — | 共享 store / 跨节点幂等键 / timer 选主 / trace 本地落盘 各 1 条 |
| E-09 | 弹性部署维度 0 用例 | ✅ 需求级 0，空白 174（85%） | — | readiness / 在途排空 / 实例注册 / schema 迁移窗 各 1 条 |

---

## 批次 B5 · 需求层与超级函数（9 项）

| # | 事项 | 二次确认 | 精确值 | 动作 |
| --- | --- | --- | --- | --- |
| D-01 | 需求薄（编排接线层） | ⚠️ 624 步 / 均值 3.06 / 最大 `session-run` 51 步 | — | 不拆需求树；把"决定"外化成状态位 |
| D-02 | 隐藏编排层：产品代码字面量调用 | ✅ 531 处 / 144 路由 | — | 逐路由定性：迁需求 / 降 internal / 删 |
| D-03 | `react._route_run` 426 行 | ✅ 426 行 / 43 分支 / 318 调用 | — | 拆为 run-once + 循环壳，循环仍在模块但状态在数据 |
| D-04 | `tickets._route_close` 93 行六职责 | ✅ 93 行 / 19 分支 / 85 调用 | — | 拆 6 纯函数 + 1 步进 |
| D-05 | `cloud._route_sync_run` 196 行 | ✅ 196 / 32 / 126 | — | 重试退避下沉纯函数，路由只做一次尝试 |
| D-06 | `stage_transitionp` 289 行 | ✅ 289 / 67 / 238 | — | 按状态拆表驱动 + 保留纯函数契约 |
| D-07 | `sessions.finish` 144 行 | ✅ 144 / 31 / 119 | — | 校验/回催/复盘拆三步 |
| D-08 | `sessions.archive_search` 是未登记 internal | ✅ | — | 登记进 A-06 的内部路由表 |
| D-09 | 缺校验/补偿/并发/恢复/级联五类政策需求 | ✅ | — | 各建 1 条政策需求，把 handler 里的决定搬进去 |

---

## 批次 B6 · 业界对照（14 项，按投入产出，可与 B4 并行）

G-02 文档语义对齐（最低成本）→ G-01 步骤级恢复（复用 idem 台账）→ G-03 数据 schema 版本 + 迁移 runner → G-09 Hypothesis 属性测试 → G-11 混沌常态化（PR 轻量 L4）→ G-04 OTel 可选导出 → G-07 S3 条件写 → G-08 契约 JSON Schema 快照 → G-13 依赖锁定/供应链扫描 → G-14 RPO/RTO + 空机恢复演练 → G-05 seccomp/cgroup/winjob 真机 → G-06 LockBackend 抽象 → G-10 TLA+ 租约机 → G-12 LLM 评测集版本化。

---

## 批次 B7 · 收尾

`precheck.py --fast --relax-python --jobs 8` 18/18 → 全量单测 + 覆盖率 → `git push master` → VPS `deploy.sh` + `chown -R hive:hive` + `systemctl restart` + `/api/health/live`。

---

## 执行顺序与门禁节奏

1. **B0**（先让基线可复现，含 13 条红用例）
2. **B0.5** 工具化（`audit.py` 七个子命令 + 阈值看护），后续批次的数字一律由它产出
3. **B1** 安全 13 条 → 单批 commit
3. **B2** 门禁真实化（先 A-05/C-08/C-07/C-09，让"看护"先可信，再改别的）
4. **B3** 文档对齐（全场改成生成式）
5. **B4** 场景矩阵 + 用例补齐（由 C-09 门禁看护 + `audit scenarios` 出数，不再靠自觉）
6. **B5** 超级函数与需求层
7. **B6** 业界补充（可分批）
8. **B7** 全量门禁 + push + 部署

每批结束：`precheck` 全绿 → commit（消息带批号与关闭项）→ 汇报一次。**批次内不再逐步征求确认**。
