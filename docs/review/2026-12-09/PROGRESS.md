# 修复进度（对照 `TODOLIST.md`）

更新时间：2026-12-09 ✅ 表示已落地并有用例/门禁证据；🟡 部分；⬜ 未开始。

## 当前基线

`python3 scripts/precheck.py --fast --relax-python --jobs 8` → **16 通过 / 0 失败**（2026-12-09；条数变少是合并所致：docsync 并入 gen_docs、前端七件合一、架构闸自带用例；新增「设计文档」「架构文档事实」两条）。

B1 安全批 **13/13**；B2 门禁真实化 **10/10**；B0.5 工具化 8/8；文档体系 **42/42 模块有设计文档**（基线债务 0）。

## 文档体系（设计文档 + 阅读路由 + 门禁）

| 层 | 产物 | 谁看护 |
| --- | --- | --- |
| 入口 | `AGENTS.md`（三步读法：INDEX → design/模块 → code/按行号） | `test_architecture.test_root_holds_only_two_entrypoints` 白名单 + `gate_design_docs` |
| 路由 | `docs/INDEX.md`（任务路由表 + 42 模块表 + 故障段，由 `gen_docs.py` 生成） | `gen_docs.py --check`、`gate_design_docs` |
| 设计 | `docs/design/*.md` 42 份，每份 7 节（职责/意图/不变量/时序/失败/边界/改动路径） | `gate_design_docs`（小节齐全、无占位、不变量 ≥3、正文 ≥300 字、基线冻结缺口） |
| 镜像 | `docs/code/**` 符号带源码行号 + 设计文档链接 | `gen_docs.py --check` |
| 事实 | `ARCHITECTURE.md` 事实块与 §六 模块表全部生成 | `gen_architecture_facts.py --check`（进 CI） |

## B3 文档对齐（11 项）

| # | 状态 | 证据 |
| --- | --- | --- |
| B-01 模块数 23/19 | ✅ | 事实块生成：`23（agent_common）/ 19（agent）/ 42 合计` |
| B-02 验收组 22 启用 | ✅ | 事实块：`22 启用 / 22 顶层组 / 31 条（含子用例）` |
| B-03 启动模块 7 | ✅ | 事实块列出 7 个；`test_startup_modules_match_documented_facts` 逐条断言 |
| B-04 根目录措辞 | ✅ | 改为"两个可执行脚本 + 代码根 ai_new/modules + docs/scripts 不参与装配" |
| B-05 工单路径 | ✅ | `projects/<project>/tickets/<id>/ticket.yaml` |
| B-06 能力豁免表 | ✅ | 事实块从 `test_architecture` 豁免表取真值（capability 计数） |
| B-07 api/data 七个 yaml | ✅ | §七 补齐 api/capability-routes/implicit-defaults/node-levels/deploy/internal-calls/platform-routes |
| B-08 覆盖率口径 | ✅ | 事实块读 `coverage.json`（100/100/100/100）；README/technical-*/testing-layers 全部对齐；`gate_design_docs` 扫描散落旧数字（80.0%/67.0%/≥90%） |
| B-09 Windows 强隔离 | ✅ | `isolation-status.md` 补读法：Job Object 属 weak 档，strong 缺 namespace/容器/受限令牌 |
| B-10 迁移归属 | ✅ | ARCHITECTURE §五 写明"引擎管时机、纯函数管判定"，与 technical-principles 同一口径 |
| A-06 internal 第四类 | ✅ | §二·补 表格加第四类；`registry.internal_routes()` 取证口；`test_core` 断言 doc 非空/不混公开面/准入表只能 caller: internal；查出并修 4 条真实不一致（store.update/store.cas/store.write_workspace_text 标 capability、store.workspace 标 view） |

## B4 首批（E-07 断言密度）

| # | 状态 | 证据 |
| --- | --- | --- |
| E-07 架构断言密度 ≥2.0 | ✅ | 1.21 → **2.02**（33 方法 40 断言 → 40 方法 81 断言）；新增 `ArchitectureFactsTest` 15 条事实断言 + 密度自检用例（低于 2.0 直接红） |

## B0 基线

| 项 | 状态 | 证据 |
| --- | --- | --- |
| B0-1 覆盖率合并参数 | ✅ | 数据目录内 `coverage combine --keep`（去掉不存在的 `-d`） |
| B0-2 blackbox 超长 body | ✅ | 客户端容忍 413 先关连接的 EPIPE；连跑 3 次全绿（6.4s/次，原 25.6s） |
| B0-3 archive_readonly 断言 | ✅ | 断言由 `write` 改 `update`，并保留实质断言 `args.text == "memo"` |
| B0-4 cloud_seal 线程泄漏与超时 | ✅ | 根因是 `_fixtures.stage()` 整目录复制（94MB）；改逐文件只搬 git 跟踪数据后 **832s → 30s** |
| B0-5 13 条 bug 先红 | 🟡 | R-01 已带红→绿用例；其余待写 |
| B0-6 架构闸 3 违规 | ✅ | tickets 去 `import json`（改纯函数拼审计行）、审计行改走 `runtime.apply` effect；runtime 去 `import os`（`--workers` 由 boot 写 `ctx.runtime_workers`）；`gate_architecture` 通过 |
| B0-7 覆盖率分片互清 | ✅ | 分片各用 `hivecov-0/1` + 汇总 `archcov` 到 `allcov` 再 combine |
| B0-8 blackbox flaky | ✅ | 见 B0-2 |
| B0-9 断言过期 | ✅ | 见 B0-3 |
| B0-10 cloud_seal 慢 | ✅ | 见 B0-4 |

## B0.5 工具化（全部完成）

| 项 | 状态 | 证据 |
| --- | --- | --- |
| T-01 统一入口 | ✅ | `scripts/audit.py` + `scripts/lib/audit/`，`--json/--check/--run/--top` |
| T-02 modules | ✅ | 23 / 19 模块，跨模块导入边 10 |
| T-03 demands | ✅ | 204 条 / 624 步 / 均值 3.06 / 零步 30（全为 view-*）/ when 2、foreach 3 |
| T-04 routes | ✅ | 静态注册 143（公开 132 / 内部 11），需求直绑 65.9% |
| T-05 calls（接门禁） | ✅ | 业务→业务未登记 0（台账补 5 条：artifacts→projects/tickets、secretary→timer、timer→sessions）；`test_audit_tools` 断言 violations 为空 |
| T-06 funcs（阈值看护） | ✅ | `scripts/audit-thresholds.json`（200 行/40 分支/150 调用）；当前超限 4 个：`react._route_run` 426、`http._make_handler` 408、`stage_transitionp` 289、`screens` 174 |
| T-07 gates 清单 | ✅ | CI 17 vs L0 15，缺 `audit_flow_contract.py`、`gate_architecture.py`（即 C-06） |
| T-08 scenarios 矩阵 | ✅ | 204 需求中带 C/F/R 标签 3 条、空白 201 条（门禁未接，红灯口径已可出数） |

性能：全套子命令 5.7s（AST 缓存 + 目录剪枝，原先 130s）。

## B1 安全（1/13）

| 项 | 状态 | 证据 |
| --- | --- | --- |
| R-01 入站超时/并发 | ✅ | `_Server` BoundedSemaphore + `settimeout`，超限回 503；`test_http_limits` 2 条 |
| R-02 SSRF userinfo | ✅ | `_guard._has_userinfo`：netloc 含 `@` 直接 bad_endpoint，redirect 同样拒；4 种绕过形态入用例 |
| R-03 先 settle 后落盘 | ✅ | settle 改为 effect 串**最后一条**，`runtime.apply` 支持 `atomic`（前一条失败即停）；台账不再先于正文结算 |
| R-04 shm 未 chmod | ✅ | `_ensure_shm_file` 建文件即 0600，信箱目录 0700；权限位用例 |
| R-05 客户端自报 caller | ✅ | 控制台注入从 `setdefault` 改**覆盖**；顺带修了 `inputs`/`calls` 批处理被当 dict 跳过、从未注入的真 bug |
| R-06 channel 非数字参数 500 | ✅ | `tail/since` 走 `_int_field`，非法转 `bad_limit/bad_cursor` 400 |
| R-07 IPC 令牌比较 | ✅ | `hmac.compare_digest`，源码探针用例防回退 |
| R-08 准入表 fail-open | ✅ | 装配完成（loaded 非空）而表为空 → `platform_table_missing` 503；装配早期仍放行 |
| R-09 rsync `-e` 注入 | ✅ | `_clean_ssh_args` 拒 shell 元字符，非法参数返 `bad_ssh_args`；7 种形态入用例 |
| R-12 WebDAV nc/cnonce | ✅ | nc 每请求递增、cnonce 随 nc 变；用例断言 nc 严格 +1 |
| R-13 stream 游标漏推 | ✅ | `at` 改严格递增（`max(now, prev+1)`）；同毫秒两次写入不再同游标 |
| R-10 exec stdin | ✅ | 喂 stdin 改旁路任务，与读并发；子进程不读 stdin 时超时看护照常生效（10MB stdin 用例 <3s 返回 timeout） |
| R-11 shm 单槽 | ✅ | 写请求→读到应答整段独占 `slot.lock`（服务端不参与），并发两方各拿自己的应答 |

## 下一步（按 TODOLIST 顺序）

1. R-02～R-13：每条先落失败用例，再修；优先 R-03（丢消息）、R-02（SSRF）、R-08（fail-open）。
2. B2：A-05 写盘闸改全量注册表 + 反例 ✅；C-06 清单单一来源 ✅；C-09 矩阵门禁 ✅（`scripts/gate_scenario_matrix.py`，六列只判回归、基线冻结存量）；余 C-01/C-02/C-03/C-04/C-05/C-07/C-10 待做。
3. B3 文档、B4 场景、B5 超级函数（`audit funcs` 阈值即验收口径）、B6 业界、B7 收尾。

## 追加轮：场景五列 + 需求细化（已完成）

- 场景矩阵改为从真实测试方法生成：`scripts/gen_scenario_cases.py` → `agent_test/data/scenarios.yaml`（19 域 / 2163 用例 / 关键域 10 个）。
- 关键域缺口 8 个全部补齐：store、projects、tickets、channel、artifacts、transport、http、deploy 各加真用例（共 10 个新测试文件），加上 nodes 云化多节点 11 条。
- 顺手修的真缺陷：原子写孤儿 `.tmp` 无人回收 → `store.clean_tmp` + 需求 `store-tmp-sweep`；可点实例签名把注释算进 DOM 变化 → 只哈希 view 段。
- 需求场景标注 205/205（`scripts/fill_demand_scenarios.py` 按域证据回填，不覆盖人工判断，不假标）。
- 门禁 16 → **18 项**（新增「场景用例证据」「需求场景标注」），本地 18/18 通过。
- 六列矩阵首次有云化/弹性覆盖：cloud 6 / elastic 1 / recover 3，基线已刷新。
- 提交：`b2fcca14` → `42b52da1` → `962a0577` → `37a302c4`；VPS 部署到 `37a302c4`，ready 返回 demands=205。

## 复跑命令

```
python3 scripts/audit.py modules|demands|routes|calls|funcs|gates|scenarios [--json]
python3 scripts/run_tests.py --modules test_audit_tools test_http_limits --jobs 1
python3 scripts/precheck.py --fast --relax-python --jobs 8
```

## 追加轮：把 615 条"需求级断言"降级为契约级，补真场景

- 自查结论：`test_demand_scenes.py` 用 `_Api`/`_Storage` 桩，所谓并发是 4 个独立 Engine 各写各的内存，
  所谓重启是同进程 new 对象。三列（异常/并发/重启）由 `by` 降为 `contract`。
- 新增 `test_e2e_scenes.py`（9 条 / 166 秒，全真实装配）：逐需求脏载荷 175 条、逐需求同 ctx 4 线程并发 175 条、
  逐视图 `view_spec` 30 条（含路径穿越 key）、8 线程 flock 追加、双实例共享数据根、真 SIGKILL 服务重启后逐需求档位比对。
- 声明矩阵重算：正常 30 by / 175 contract，异常 175 by / 30 contract，并发 205 by，
  重启 204 by / 1 contract；多节点 5 by / 38 platform / 84 na / 78 todo，弹性 1 by / 38 platform / 84 na / 82 todo。
- 门禁 `gate_demand_scenes.py` 增加 `contract` 档与"至少一格硬证据"底线，仍 19/19。
