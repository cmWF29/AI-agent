# 04 · 门禁与用例审计 + 场景矩阵门禁设计

- 审计对象（权威工作副本，只读，未修改）：`/home/user/Doubao/chats/38452724256755714/repo`
- 审计时间：2026-12-09（UTC+8）
- 审计方式：通读 17 条静态门禁脚本 + CI 两份 workflow + `scripts/gates.py`/`run_tests.py`/`precheck.py` + `docs/testing-layers.md` + `checks.yaml`；AST 统计 116 个 `test_*.py`（2045 方法 / 8289 断言）；Grep 场景关键词；**仅实测 2 个只读门禁进程**（`gate_deadcode.py`、`gate_docsync.py`），未跑全量测试/门禁（基线另有人在跑）。
- 证据标记：**🔴实测** = 本次运行/统计得到；**📖代码评审** = 读代码/配置推断，未运行。
- 配套机读明细：`test-file-stats.csv`（同目录，116 个测试文件逐文件用例数/断言数/零断言方法数）。

---

## 一、结论摘要（10 条）

1. **门禁主干是真的，不是摆设**：17 条静态门禁里 14 条有真实双向比对/可执行自检/真实落盘校验，能失败；`gate_copy`/`gate_wiring`/`gate_demand_lifecycle`/`gate_levels` 自带 `--self-test` 反例注入（`gate_copy.py:333`、`gate_wiring.py:137`、`gate_demand_lifecycle.py:153`、`gate_levels.py:206`），`gate_views.py:65-77` 每次运行内置 node 条件引擎真值探针（`NODE_PROBES`，`gate_views.py:36-62`）。**但 4 个 `--self-test` 没有接进 CI/precheck/gates（Grep 为空），属于"自检存在但不被看护"。**

2. **最该删/合并的第一候选：`gate_docsync.py` 与 `gen_docs.py --check` 近乎重复，且前者是后者的严格子集**。`gate_docsync.py:31` 直接调 `gen_docs.generate(write=False)`，而 `gen_docs.py:406-436` 的 `--check` 跑同一函数并额外检查 `facts_stale`（README/ARCHITECTURE/ROADMAP 的 `{{gen.*}}` 与路由块漂移，`gen_docs.py:326-343`）；`gate_docsync` 不查 `facts_stale`。CI 应直接跑 `gen_docs.py --check`，或让 `gate_docsync` 复用同一 main。**🔴实测 `gate_docsync.py` 墙钟 276s（脚本自报 275477ms，`gate_docsync.py:75`），是静态门禁里的绝对大头**；且 check 模式仍对 638 个源逐个 `render_doc`（`gen_docs.py:379` 无条件渲染，`:383` 才决定写盘），存在明确优化空间。

3. **前端六件套 + 文案门禁重复遍历同一批文件，应合并为一次扫描**：`gate_controls`/`gate_frontend`/`gate_inventory`/`gate_screens`/`gate_views`/`gate_card_size` 都独立 glob+`yaml.safe_load` 同一批 `view-*.yaml`（31 个）+ `console.yaml` + `render.js`/`manage.html`，`gate_copy` 也扫同一批 yaml/html/js。断言家族不同（状态机登记 / 信息预算 / 快照签名 / 可达图 / 条件与只读 / CSS 几何 / 文案），**不该删断言，但应合并成"一次加载、多规则产出"的扫描器**（`scripts/lib/scan/` 已有 `python_scan/js_scan/demand` 三套解析，可承接）。

4. **`gate_inventory.py` 是最接近"伪门禁"的一条**：它校验的 `ui-inventory.json`（233KB，已入库）由 `scripts/ui_inventory.py` 用真浏览器生成，但**生成器不在任何 CI workflow 里**（`.github/workflows/` 全量 Grep 无 `ui_inventory`；e2e.yml ui job 只跑 `verify_ui.py`/`verify_ui_forms.py`/`verify_im_secretary.py`/`verify_visual.py`，`e2e.yml:81-97`）。CI 静态 job 只校验提交快照的 sig 新鲜度与非空字段；而生成器对未登记控件用**通用默认状态机**填充（`ui_inventory.py:93-105`）、effect 默认"本页刷新"（`ui_inventory.py:80,180`），`gate_inventory.py:55-59` 对细粒度 ctl id 实际不校验（注释明说"对不上不算错"）。结论：**保留 sig 新鲜度这一条独有价值，其余并入 `gate_controls`/`gate_screens`，或把生成器接进 e2e ui job 后再谈"可点"**。

5. **覆盖率三道闸在 100% 口径下高度重叠**：`coverage.json:2-5,13` 行/分支/关键模块/改动行全部 100.0。整体行+分支 100%（`gate_coverage.py:148-160`）在数学上已包含关键模块 100%（`gate_coverage.py:75-104` 的 `_critical` 在总闸 100 时不可能再新增失败，且其内部 `:80-89` 第一段累加是死代码）与改动行 100% 的覆盖事实。数据流上 `gate_coverage.py:44` 跑 `coverage json` 产出报告，`gate_diff_coverage.py:140,151` 直接消费同一 coverage 数据文件（不重复采集），但两者各自做阈值/缺口解析。**diff 闸的独立价值只剩"PR 改动行归因注解"和"新文件漏进 coverage 报告"（`gate_diff_coverage.py:117-122`）**。建议合并为一次 coverage 采集 + 三段评估（总览/关键模块/改动行），保留 diff 的 PR 注解。

6. **`gate_skips.py` 与覆盖率排除存在"互相掩护"盲区**：`gate_skips.py:27-30` 只跑 6 个模块（`test_isolation*`/`test_plat`/`test_cloud_s3`/`test_cloud_webdav`）解析 skip；`skip_manifest.json:2-3` 允许列表为空（零 skip 策略）。但 `test_web_headless.py:37` 有 `@unittest.skipUnless(_browser_ready(), ...)`，**不在这 6 个模块内，gate_skips 看不见**；同时 `gate_coverage.py:30` 用 `OMIT=*/agent_test/*` 把测试代码整体排除出覆盖率。于是其余 110 个测试文件里的 skip 既不被 skip 门禁扫描、也不影响覆盖率。建议 gate_skips 改为 AST 全量扫描 `skipTest/@skip` + 仅对"真执行的 6 模块"做运行时原因核对，或直接全量 `unittest -v` 解析（复用分片日志）。

7. **CI 与本地 `precheck.py`/`gates.py` 三处清单已经分叉**：
   - CI static.matrix 17 条（`ci.yml:26-42`）；`scripts/lib/layers/l0_static.py:24-54` 的 L0 只有 **15 条**，缺 `audit_flow_contract.py`（全岗位状态机契约）和 `gate_architecture.py`（架构测试 runner）。`gates.py --only L0` 跑不到这两条。
   - `gate_architecture.py:21,29` 跑 `test_architecture + test_http_server`；而 `test_architecture` 在单测分片被排除（`ci.yml:96`、`precheck.py:87`），`test_http_server` 却同时在分片自动发现清单（`run_tests.py:40`）里 → **`test_http_server` 在 CI 跑两遍**（一个分片 + architecture 静态 job）。
   - `precheck.py:99-127` 覆盖率合并只合 `/tmp/hivecov`（分片），不含 architecture job 上传的 `coverage-arch`（`ci.yml:59-71`），本地与 CI 合并口径不一致。

8. **文档/配置/CI 三处阈值自相矛盾，实际执行 100%**：`scripts/coverage.json:13` `changed_line=100.0`；`gate_diff_coverage.py:37` 读它（缺配置才回退 90），故**实际卡 100%**。但 `gate_diff_coverage.py:2` docstring、`ci.yml:163` 步骤名"≥90%"、`README.md:255`、`docs/testing-layers.md:98`（同文件 `:84` 又写 100%）、`docs/technical-principles.md:86`、`docs/technical-details.md:225,254`、`docs/code/scripts/gate_diff_coverage.py.md:23` 共 8 处仍写 90%（`technical-details.md:225` 还残留 80/67/80/65 旧阈值）。`docs/testing-layers.md:12` 称 L1"41 个模块"，实际 `l1_unit.py:27-72` 为 **39 个**、`run_tests.py:31-57` 默认 **105 个**、private 实有 **116 个**；`:35` 写超时默认 120，`gates.py:61` 实为 900；`:105-106` 只列 8 个老模块。文档已系统性过期。

9. **场景覆盖现状：正常场景最厚，并发/故障/恢复是"点状存在、无门禁看护"**。AST 方法名启发式（📖下限，会漏 helper/数据驱动）：2045 个方法中命中并发 152、故障/负向 406、恢复/幂等 118，三类都无的纯正常 1427；**强故障注入方法仅 23 个、强恢复方法仅 35 个**（见第四节清单）。`checks.yaml` 22 个 check 中只有 14 个显式 `cases`（session-contract 1 + ticket-freeze 4 + agent-bench 9）；204 条需求里 **192 条在 checks 层没有任何并发/故障/恢复场景登记**（其余 123 条仅靠 `covers_all` 的 `test_demands` 契约测试 + 模块绑定，`gate_demand_tests.py:156-160`）。真正的 SIGKILL/6 进程抢锁/租约 sweep/恢复不双跑在 `scripts/resilience_drill.py:121-223`（L4，🔴代码评审为真演练），上游 500/断连在 `scripts/lib/layers/l6_blackbox.py:46-221`，但 **L2/L4/L6/L7 只在 `e2e.yml` 的 cron（每天 03:00）/手动触发跑（`e2e.yml:5-8`），不在 PR 合并闸**。这正是用户要求"这个要求本身要由门禁看护"的缺口。

10. **超级测试文件问题属实**：`test_core.py` 4790 行 / 175 方法 / 1156 断言（`wc -l` + 🔴AST），`test_react_routes.py` 946/61、`test_pure_edges.py` 899/50、`test_demand_engine_edges.py` 807/52。分片粒度是**模块级**（`run_tests.py:142` 按 `sorted(mods)[i%2]` 切，`test_core` 无法跨片），一个方法失败要重跑整个 4790 行模块；`test_architecture.py` 33 方法仅 40 断言（均 1.21，🔴AST），断言密度最低档。建议按"域/路由"拆文件并把慢模块从串行/分片瓶颈中剥离（`SERIAL_MODULES` 仅 4 个，`run_tests.py:60-61`）。

> 最该删：**`gate_docsync.py`（并入 `gen_docs --check`，顺带补 `facts_stale`）**；最该合并：**前端六件套 + copy 一次扫描**、**覆盖率三闸合一**、**gate_skips 全量 AST 化**。场景矩阵门禁最小可行规则见第五节末。

---

## 二、17 条静态门禁审计表

> 列含义：**防什么退化** / **实现方式（扫描什么，file:line）** / **能否真失败（反例自测/自检）** / **重叠** / **运行成本** / **判定**。
> 成本列：🔴=本次实测；📖=按脚本逻辑推断（未跑）。CI 静态 job 总超时 14min（`ci.yml:21`）、单门禁步骤 9min（`ci.yml:56`），17 条在 CI 是 17 个并行 matrix job（`ci.yml:22-42`），本地 `precheck.py:164` 用 ThreadPool 并发。

| # | 门禁（ci.yml 行） | 防什么退化 | 实现方式（证据） | 能否真失败 | 与哪条重叠 | 运行成本 | 判定 |
|---|---|---|---|---|---|---|---|
| 1 | **代码-文档同步** `gate_docsync.py`（`:26`） | 源码改了文档哈希/符号没同步、孤儿文档、机读索引漂移 | 调 `gen_docs.generate(write=False)`（`gate_docsync.py:31`），映射 missing/stale_hash/stale_symbols/orphans/index_error/parse_errors（`:35-71`） | 能：动态全仓现算，哈希+符号双向闭合；有 `test_docsync.py`（6 方法）。**无 CLI `--self-test`** | **与 `gen_docs.py --check`（`gen_docs.py:406-436`）重复**，且漏 `facts_stale`（`gen_docs.py:326-343`） | **🔴 276s**（638 源，自报 275477ms）；check 模式仍全量 `render_doc`（`gen_docs.py:379`） | **合并/删除入口**：CI 改跑 `gen_docs.py --check`（补 facts 检查），`gate_docsync` 仅保留 `--json` 适配或直接删 |
| 2 | **控件状态机** `gate_controls.py`（`:27`） | 页面加按钮没登记 controls、迁移指向未声明状态、disabled 有出边 | 同算法扫 `view-*.yaml` actions（`:30-54`）与 `console.yaml controls`（`:57-60`）双向差集；校验 states/transitions/disabled（`:80-94`） | 能：双向集合差 + 状态机合法性；**无 `--self-test`、无专属 test 文件**（靠真实仓） | 与 #7 screens（壳层边）、#6 inventory（快照状态机）、#3 copy（同扫 view yaml） | 📖 小：~31 yaml + console，亚秒级 | **必要，保留**；断言独立（控件登记闭合），但扫描应并入前端一次遍历 |
| 3 | **界面文案** `gate_copy.py`（`:28`） | AI 味禁用句式、营销空词、感叹号、标签超长、术语不一致、后端字段泄漏 | 扫 html/js/yaml 界面字符串（`:286-318`），C1–C9 规则（`:45-54,234-283`） | **能且有 `--self-test`**：临时目录注入 C1/C2/C3/C4/C6/C7/C8/C9 全命中 + 干净样本 0 误判（`:333-383`）；**但 CI 不跑 `--self-test`**（`ci.yml:57` 只跑裸脚本） | 与 #4 frontend（同扫 view yaml note/label，规则不同）、#2 controls | 📖 小：html/js/yaml 正则，亚秒级 | **必要，保留**；建议把 `--self-test` 接进 CI 或 `test_copy` 单测，否则自检长期不被看护 |
| 4 | **界面信息预算** `gate_frontend.py`（`:29`） | 网格卡堆字段、note 复述标题、品牌区渐变/发光 | 扫 `view-*.yaml` cards 区块 meta 行数/note 字数（`:39-62`）+ `manage.html` logo 渐变/阴影正则（`:65-72`） | 能：阈值断言；**无自检**；`manage.html` 缺失时 `:66` 直接抛异常（非干净红，健壮性小瑕） | 与 #3 copy（同扫 note/label）、#9 card_size（同读 manage.html） | 📖 小 | **必要，保留**；并入前端扫描器；补文件缺失的干净失败 |
| 5 | **运维指标** `gate_ops.py`（`:30`） | 统计条指标与 ops-metrics 不一致、value 引用不存在的取数源、指标重复/缺核心项 | `view-ops.yaml` stats 行 vs `ops-metrics.yaml` 顺序/label/value（`:54-59`）；`data.overview.<as>` 必须在 `ops-overview.yaml do.as`（`:29-35,62-66`）；key 唯一 + 项目/工单/会话必备（`:67-73`） | 能：语义级取数源闭合；**无自检**；`demand_ids()`（`:38-44`）是死函数 | 与 #2/#7 同属 console/view 数据族，但断言独立（指标溯源） | 📖 小：3 个 yaml | **必要，保留**；删死函数；扫描并入一次遍历 |
| 6 | **可点实例** `gate_inventory.py`（`:31`） | 可点 DOM 没控件 id/状态机/去向、清单过期 | 读已提交 `ui-inventory.json`（`:35`），先校验源码 sig 哈希（`:19-28,40-45`），再逐行查 ctl/kind/states/transitions/effect（`:49-73`） | **弱/半伪**：sig 新鲜度能失败；但 ctl 非空即过（`:51-59` 多数分支 `pass`），states/effect 由生成器默认填充（`ui_inventory.py:93-105,180`）；**生成器不在 CI**（见摘要 4） | 与 #2 controls、#7 screens 断言重叠（kind/states/transitions）；与 #4/#9 同读前端源 | 📖 小：读 233KB JSON + 哈希 | **降级/合并**：sig 新鲜度并入前端扫描；状态机/去向校验归 #2/#7；若保留"真能点"必须把 `ui_inventory.py` 接进 e2e ui job 真浏览器生成 |
| 7 | **界面状态图** `gate_screens.py`（`:32`） | 页面孤岛、跳转目标未声明、浮层关不掉、壳层边控件未登记、入口不可达 | 从 view actions + screen_machine 派生 nodes/edges（`:49-80`）；边端点/浮层 close/壳层 ctl/入边/可达性（`:93-141`） | 能：图可达性 + 浮层关闭 + 壳层登记；**无自检**；`:114` 注释明确页内按钮 id 归 #2 | 与 #2 controls（控件登记）、#6 inventory（快照状态机）部分重叠；与 #4 同扫 view | 📖 小：图遍历，亚秒 | **必要，保留**（独有可达性/浮层关闭）；扫描并入前端一次遍历 |
| 8 | **视图层** `gate_views.py`（`:33`） | 条件表达式语法/引擎失效、写操作无只读禁用、工具卡多出口/不折叠 | ① 每次运行起 node 跑 `spec.js condOf` 真值探针（`NODE_PROBES`，`:36-62,65-77`）；② 扫条件子句语法（`:97-115`）；③ write 需求写操作必须有 disabled_when 且项目/工单带归档/锁定守卫（`:145-177`）；④ render.js toolCardHtml 单一出口+折叠（`:180-204`） | **能且每次内置可执行自检**（node 缺失会判红，`:70-71`；CI ubuntu 预装 node）；无独立 `--self-test` | 与 #2/#7 同扫 view yaml；与 #9 同读 render.js；只读守卫与 #12 生命周期互补 | 📖 中：起 1 个 node 进程（~0.2-1s）+ 正则 | **必要，保留**；node 依赖应写入 `scripts/requirements.txt` 或 CI setup-node（当前靠 runner 预装，📖风险） |
| 9 | **卡片尺寸** `gate_card_size.py`（`:34`） | 展开态卡片宽窄不一、写死像素、按序号单独改样式、内联尺寸 | 正则解析 manage.html `<style>` CSS 规则（`:23-30,47-100`）+ render.js pcard 模板内联 style（`:103-105`） | 能：精确 CSS 声明断言；文件缺失干净失败（`:41-43`）；**无自检** | 与 #4 frontend（同读 manage.html）、#8 views（同读 render.js） | 📖 小 | **必要，保留**；并入前端扫描器 |
| 10 | **需求↔用例语义** `gate_demand_tests.py`（`:35`） | 需求只挂模块名不挂具体用例、用例方法不存在/空壳、bench 标签无断言、映射表过期 | 读 `checks.yaml`（`:36-37`）+ AST 校验测试方法存在且含 assert（`:49-69,188-192`）；bench OK 标签前必须有 `must()`（`:72-124`）；需求↔check 双向闭合（`:131-148,194-197`）；映射表新鲜度（`:214-217`） | **能**：AST + 源码标签 + 映射 diff；有 `test_gate_demand_tests.py`（6 方法）；无 CLI 自检 | 与 #12 生命周期同扫 demands（轴不同：映射 vs 收口）；与 `test_demands` 运行时契约互补 | 📖 中：AST 解析 116 文件中被引用的 + verify_api_e2e | **必要，保留**（场景矩阵门禁的天然宿主，见第五节） |
| 11 | **接线** `gate_wiring.py`（`:36`） | 表单→需求→API 路由入参断线、需求空转、豁免失效 | 路由 inputs（`:33-41`）、需求 call with（`:44-60`）、表单 submit params（`:63-75`）三向比对；豁免白名单 + 失效豁免报错（`:78-90,127-129`） | **能且有 `--self-test`**（构造缺参样本必抓，`:137-161`）；CI 不跑；**注意 `:110` 路由不存在时 `continue` 静默跳过**（called-but-undeclared 方向未覆盖） | 与 #13 deadcode（都建 demand call 路由集合，`gate_deadcode.py:67-71`）；与 #12 同扫 demands | 📖 小：yaml 解析 | **必要，保留**；补"调用了不存在路由"的反向检查；self-test 接 CI |
| 12 | **需求生命周期** `gate_demand_lifecycle.py`（`:37`） | 入口写需求没声明 completion、异步交接无消费者/事件没人发没人注册 | 入口 submit 写需求（`:46-61`）；completion inline 或 `{event,consumer}` 校验消费者存在/启用/on/do（`:116-144`）；`hooks.point/emit` 生产代码 + yaml send 证据（`:64-94,145-149`） | **能且有 `--self-test`**（缺声明/完整链路/缺消费者三态，`:153-189`）；有 `test_demand_lifecycle.py`；CI 不跑 self-test | 与 #10 同扫 demands（轴不同）；与 #11 同扫表单/需求 | 📖 中：全仓 glob `*.py` 正则 hook（`:68`） | **必要，保留**；self-test 接 CI |
| 13 | **死代码** `gate_deadcode.py`（`:38`） | 定义后无引用的函数/方法/import、孤儿路由/工具、JS 死函数 | `scripts/lib/scan` 建引用图 + 注册表/需求 DSL/字符串路由/工具表/前端绑定（`:61-71`）；Python 活性判定（`:76-100`）、孤儿路由/工具（`:118-139`）、JS（`:142-154`） | 能：证据链 + 可注入源码自测（`scan(py_sources=...)`，`:51-57`）；有 `test_deadcode.py`（5 方法）；**CLI 无 `--self-test`**；`--ui` 动态档 opt-in 且失败降级（`:184-238`），**CI 不带 `--ui`（`ci.yml:38`），动态浏览器档不在 CI** | 与 #11 wiring 共用 demand 路由解析；与 #1 docsync 共用 python/js scan；与 #17 architecture 测试不同轴 | **🔴 12.1s**（280 py/4590 符号/25782 边，0 命中） | **必要，保留**；与 docsync 合并源码遍历；`--ui` 动态档要么接 e2e 要么明确标注仅本地 |
| 14 | **全岗位状态机契约** `audit_flow_contract.py`（`:39`） | 岗位状态机无终态/死状态/断头边/自环、终态无必交项、PM 结单不经知识态、必交项证据非法 | 读 `seed.yaml` + 岗位库 `_pure` 契约（`:24-32`）；可达性/边/终态/包装态/必交项/证据/PM 知识态（`:57-170`） | 能：真实契约图审计；有 `test_flow_contract_all_roles.py`、`test_flow_audit_gate.py`；**无 CLI 自检** | 与 #2 controls（不同对象：岗位流程 vs 页面控件）；与 #17 architecture 测试互补 | 📖 小：读 seed + 纯函数 | **必要，保留**；**但 L0 漏登记（见摘要 7），应补进 `l0_static.py:24-54`** |
| 15 | **隐式默认值** `gate_implicit_defaults.py`（`:40`） | 代码藏未登记业务默认值、`except Exception: pass` 静默吞异常、登记表过期 | 正则扫 `p/payload/args/params/body.get(...)or/默认常量`（`:33-58`）与静默 except（`:69-90`）；登记表精确匹配 + 过期条目报错（`:93-145`） | 能：未登记/过期双向；**无 `--self-test`、无专属 test 文件** | 与 #11 wiring 豁免白名单机制类似（但对象不同）；与 #13 deadcode 同扫 py | 📖 中：rglob 全 modules py 两遍（`:47,71`） | **必要，保留**；两遍扫描可合一；补 self-test |
| 16 | **层级约束** `gate_levels.py`（`:41`） | center/node 能力错配、node 能力暴露中心路由、center 下沉节点通道、命名空间不变量破坏、证据文件不存在 | L1 声明完整/悬空、L2/L3 互斥、L4 命名空间、L5 证据存在（`:100-153`）；L6 需求挂接仅报告不判红（`:169-192`） | **能且有 `--self-test`**（注入 L1–L5 全命中 + 干净样本 0 误判，`:206-283`）；有 `test_levels.py`（12 方法）；CI 不跑 self-test | 与 #13 deadcode（路由/能力引用）弱重叠；L6 报告项与 #10 需求映射互补 | 📖 小：3 个 yaml + 证据文件存在性 | **必要，保留**；self-test 接 CI；L6 报告项可考虑进场景矩阵报告 |
| 17 | **架构与需求契约** `gate_architecture.py`（`:42`，cov:true） | 结构性用例不进覆盖率分片、避免拖垮单测墙钟 | **本质是测试 runner**：`unittest test_architecture test_http_server`（`:21,29`），可选 `coverage run --branch`（`:22-29`） | 能（退出码透传）；`test_architecture.py` 33 方法/40 断言（🔴AST，密度 1.21）；无独立自检 | 与 `test_architecture` 是"runner vs 用例"，非冗余；但 `test_http_server` 与单测分片重复（摘要 7） | 📖 中：跑 2 个 unittest 模块 + 覆盖率；CI 步骤 9min 上限 | **保留但正名**：它不是静态门禁，应归入 L1/测试 job；消除 `test_http_server` 双跑；L0 补登记或明确不归 L0 |

### 2.1 覆盖率阶段 3 条门禁（`precheck.py:117-121` / `ci.yml:150-167`）

| 门禁 | 实现 | 能否真失败 | 重叠/掩护 | 判定 |
|---|---|---|---|---|
| **覆盖率总闸** `gate_coverage.py` | `coverage json --omit=*/agent_test/*`（`:30,43-45`）；行/分支/关键模块阈值（`:118-122,152-160`）；100% 时列缺口文件（`:172-185`） | 能：缺数据即红（`:131-133`）、阈值红 | 100% 下 `_critical`（`:75-104`）是总闸子集；`:80-89` 第一段累加为死代码 | **保留为唯一总闸**，关键模块改为报告段；删死代码 |
| **Skip 门禁** `gate_skips.py` | 只跑 6 模块 `unittest -v`（`:27-30,57-68`）解析 skip；manifest 必须有 counterpart/reason（`:42-54`）；当前 allowed=[]（`skip_manifest.json:2-3`） | 能：未登记/原因漂移/探测模块失败都红（`:85-98`） | **盲区**：其余 110 个测试文件 skip 不扫（`test_web_headless.py:37` 漏网）；测试代码被覆盖率 omit（`gate_coverage.py:30`）形成"skip 不影响覆盖、覆盖不扫 skip" | **改 AST 全量扫描 + 复用分片日志**，运行时核对只保留 6 模块 |
| **改动行覆盖率** `gate_diff_coverage.py` | git diff 取新增可执行行（`:64-97`），与 coverage executed/missing 比对（`:100-135`）；读 `changed_line`（`:37`） | 能：无 base 红（`:42-52`）、新文件未进报告红（`:117-122`）、阈值红 | 100% 总闸下覆盖事实冗余；与总闸各跑一次 `coverage json`（`:155`） | **保留 PR 归因价值，合并进总闸一次报告**；阈值文案统一为 100% |

### 2.2 伪门禁/弱门禁识别（对照 `docs/technical-principles.md:89`："只检查文件存在、只断言 HTTP 200、只截图不看状态，都不算门禁"）

- **`gate_inventory.py`（最接近）**：CI 只校验提交快照非空 + sig，动态"可点"由不在 CI 的浏览器生成器产出，且默认状态机/默认 effect 填充（见 #6）。
- **`gate_architecture.py`**：名为"静态门禁"，实为 unittest runner（`gate_architecture.py:21`），不做静态判定；建议改名归类。
- **`gate_ops.py` 的 `demand_ids()`（`:38-44`）、`gate_coverage.py:80-89` 第一段循环**：死代码，不影响判定但误导维护者。
- 17 条里**没有**"只断言 200"或"只截图"的门禁；截图类 `verify_visual.py`（`e2e.yml:97`）属 e2e 层且有视觉基线断言，不在 17 条内，但同样**只在 nightly e2e.yml 跑、不进 PR 闸**。

---

## 三、用例分层与超级测试问题

### 3.1 L0–L7 实际覆盖（📖代码评审 + 🔴AST）

| 层 | 入口/实现 | 实际跑什么 | 与 CI 关系 |
|---|---|---|---|
| **L0** 静态 | `scripts/gates.py:36` → `scripts/lib/layers/l0_static.py:24-54` | **15 条** gate 子进程（缺 `audit_flow_contract`、`gate_architecture`） | CI 用 `ci.yml:26-42` 的 17 条 matrix，**L0 与 CI 分叉** |
| **L1** 后端 UT | `gates.py:37` → `l1_unit.py:27-72` | **39 个**模块（BASELINE 8 + EXTRA 31），经 `run_tests.py --modules`（`l1_unit.py:90-94`） | CI 单测分片跑 `run_tests.py` 全量自动发现（`ci.yml:96`），**L1 只覆盖 39/116** |
| **L2** 接口契约 | `l2_contract.py:1-55` | 真 HTTP 闸打空 payload/超长/类型/缺字段/404/401/403/坏报文/幂等/越权/穿越，禁 500（`:34-35`） | **仅 nightly** `e2e.yml:36-47`（`--only L2,L4,L7`） |
| **L3** 系统 E2E | `l3_e2e.py`（转调 verify_pages/verify_e2e） | 真浏览器 + 真后端业务闭环 | nightly `e2e.yml:49-108` ui job（verify_ui/forms/im/visual） |
| **L4** 韧性 | `l4_resilience.py:28-39` → `resilience_drill.py` | **真 SIGKILL + 6 进程抢锁 + 租约 sweep + 恢复不双跑**（`resilience_drill.py:121-223`），但只覆盖通用 `store/_idem` 台账 | **仅 nightly** `e2e.yml:36-47`；`gates.py:34` 注释"L4 仍是接线骨架"已过期（实际已完整） |
| **L5** 覆盖率 | `docs/testing-layers.md:18,73-99` | `gate_coverage` + `gate_diff_coverage`（+gate_skips） | **PR 闸**（`ci.yml:117-174`）；但 `gates.py:35-43` LAYERS **没有 L5 入口** |
| **L6** HTTP 黑盒 E2E | `l6_blackbox.py` → `verify_api_e2e.py` | **27 个注册场景**（26 业务 + bench，`verify_api_e2e.py:1407-1435`）；含真上游 500/断连降级（`l6_blackbox.py:46-221`）、12 路并发（`verify_api_e2e.py:339`） | nightly `e2e.yml:148-194`（api job）+ bench job `:196-245` |
| **L7** 运维韧性 | `l7_ops.py` | 落盘断言/停服重启同目录重装/整树迁移/上游挂起/cron 到点建单（`testing-layers.md:69`） | **仅 nightly** `e2e.yml:36-47` |

**关键结论**：PR 合并闸（`ci.yml`）= 17 静态 + 2 分片单测 + 3 覆盖率；**所有故障注入/恢复/浏览器/黑盒 E2E（L2/L3/L4/L6/L7）只在每天 03:00 的 `e2e.yml` cron 跑（`e2e.yml:5-8`），PR 不触发**。这意味着"异常注入后处理、服务恢复"目前**不阻断合入**，只在夜间暴露。

### 3.2 用例规模与断言强度（🔴AST 实测，明细见 `test-file-stats.csv`）

- private 目录 **116 个 `test_*.py`、39769 行、2045 个 `test_*` 方法、8289 条 assert 调用，平均 4.05 断言/方法**。
- 口径说明：任务所称"118 个 test_*.py"= private 116 + 根目录 `test_start.py` + `scripts/test_render_lane.py`（`scripts/purge_test_nodes.py` 虽匹配 `test_*.py` 但属运维脚本，git 跟踪共 119 个）；本报告 AST 统计只覆盖 private 下 116 个 unittest 模块。
- 断言类型 Top：`assertEqual` 5086、`assertTrue` 1126、`assertIn` 648、`assertFalse` 584、`assertRaises` 231、`assertNotIn` 188、`assertIsNone` 155。
- **用例数最多 15 文件**：

| 文件 | 行数 | 方法数 | 断言数 | 均断言/方法 |
|---|---|---|---|---|
| test_core.py | 4790 | 175 | 1156 | 6.6 |
| test_react_pure.py | — | 62 | 116 | 1.9 |
| test_react_routes.py | 946 | 61 | 173 | 2.8 |
| test_demand_engine_edges.py | 807 | 52 | 187 | 3.6 |
| test_pure_edges.py | 899 | 50 | 273 | 5.5 |
| test_nodes.py | — | 49 | 162 | 3.3 |
| test_run_pure.py | 679 | 47 | 176 | 3.7 |
| test_loop_guard.py | — | 45 | 132 | 2.9 |
| test_cloud_guard.py | — | 39 | 49 | 1.3 |
| test_isolation_windows.py | — | 38 | 91 | 2.4 |
| test_security_boundaries.py | — | 38 | 167 | 4.4 |
| test_architecture.py | 781 | 33 | 40 | **1.21** |
| test_demand_engine_routes.py | — | 31 | 103 | 3.3 |
| test_http_server.py | — | 31 | 92 | 3.0 |
| test_demand_engine.py | — | 30 | 94 | 3.1 |

- **断言密度最低（方法≥5）**：`test_docsync.py` 1.00、`test_gate_demand_tests.py` 1.17、`test_levels.py` 1.17、`test_deadcode.py` 1.20、`test_architecture.py` 1.21、`test_cloud_guard.py` 1.26、`test_demands.py` 1.29、`test_api.py` 1.52。
- **9 个 AST 层 0 直接断言的方法**（🔴，可能委托 helper 断言，需人工复核）：`test_cloud_provider_adapters.py:18 test_connection`、`test_core.py:4101 test_todos_apply_contract_accepts_tool_args`、`test_plat.py:93 test_acquire_release_then_reacquire`、`test_plat.py:246 test_timeout_does_not_block_forever`、`test_role_gates.py:208/216/442/450`（4 个岗位流转）、`test_serve_edges.py:257 test_shm_lock_failures`。

### 3.3 超级测试文件的具体问题（📖代码评审 + 🔴行数/方法数）

1. **失败定位粗**：`run_tests.py:64-93` 每个模块一个子进程，模块内任一方法失败只回传该模块尾部 20 行（`:93`）；`test_core.py` 175 个方法、4790 行，失败时定位到方法仍需人工翻日志，CI 注解只取 `FAIL/ERROR` 前 12 行（`ci.yml:101-106`）。
2. **串行时长/分片不均**：分片按**模块名排序后取模**（`run_tests.py:142` `sorted(mods)[i%total]`），`test_core` 这种巨模块无法跨片，必然落在某一片成为长尾；`SERIAL_MODULES` 仅 4 个（`run_tests.py:60-61`），`test_core` 走并行池但单模块自身串行跑 175 方法。CI 单测步骤上限 15min（`ci.yml:93`），`test_core` 是最可能撞线的模块（`l1_unit.py:91-92` 注释也记录过 jobs=4 时 test_core 假红）。
3. **覆盖归因差**：覆盖率按文件聚合（`gate_coverage.py:56-72` 按前缀聚合），`test_core` 同时覆盖 HTTP 闸/匿名/请求体/SSE/队列/压缩等多域，失败或缺口无法归因到单一业务域，与第四节场景矩阵的"按需求/域归因"目标冲突。
4. **维护面与评审成本**：4790 行单文件混合纯函数、路由、安全、SSE、队列，违反用户"模块与业务分离"架构哲学；建议按域拆为 `test_core_http_gate.py`/`test_core_sse.py`/`test_core_defer_queue.py` 等，拆分后再按方法级分片（`run_tests.py` 支持 `--modules`，但分片目前只到模块）。

---

## 四、场景矩阵（正常 / 高并发 / 异常注入 / 恢复）

### 4.1 现有场景分布（🔴AST 方法名/文档启发式，📖为下限：helper 委托、数据驱动、字符串拼接会漏计）

- 2045 个测试方法中：命中**并发 C=152**、**故障/负向 F=406**、**恢复/幂等 R=118**；三类都无的纯正常 1427。
- **强故障注入方法仅 23 个**（方法名含 SIGKILL/5xx/断连/malformed/corrupt/写盘失败/挂起等），集中在：`test_archive.py`（corrupt 校验 4 个）、`test_http_server.py`（SSE 断连/写失败 4 个）、`test_store_files_edges.py`（原子写失败清理 2 个）、`test_cloud_pure_edges.py`（密钥写失败）、`test_core.py`（SSE 断连、上游失败）、`test_security_boundaries.py`（503/坏分块）、`test_plat.py`（超时不阻塞）、`test_secretary.py`（malformed 批次）、`test_blackbox_l8.py`（坏 body/并发不 500）等。
- **强恢复方法仅 35 个**，集中在：`test_idem.py`/`test_idem_edges.py`（租约接管/sweep 5 个）、`test_cloud*.py`（分片续传/失败续跑 6 个）、`test_run_pure.py`（resume 4 个）、`test_nodes.py`（重连/不抢已持租约 2 个）、`test_timer.py`（暂停恢复）、`test_secretary.py`（重启后续批）、`test_core.py`（延迟队列重启重放）、`test_net_client.py`（5xx 重试恢复）等。

### 4.2 核心业务域 × 场景矩阵（按测试文件名前缀归域，🔴AST 计数；文件名跨域有交叉，如 test_docsync 因 "sync" 被误归云同步，仅作分布参考）

| 业务域 | 相关文件数 | 方法数 | 并发 C | 故障 F | 恢复 R | 三类齐备文件 |
|---|---|---|---|---|---|---|
| 项目 projects | 1 | 4 | 0 | 0 | 1 | 0 |
| 工单 ticket | 5 | 59 | 3 | 3 | 2 | 0 |
| 会话 session | 7 | 141 | 5 | 19 | 15 | 0 |
| 知识 knowledge/library/archive | 11 | 156 | 12 | 25 | 6 | 1 |
| 定时器 timer | 4 | 53 | 1 | 12 | 8 | 0 |
| 节点 nodes/transport/isolation | 13 | 213 | 26 | 59 | 21 | 1 |
| 云同步 cloud/s3/webdav | 12 | 180 | 24 | 49 | 17 | 1 |
| 鉴权 auth/security/http | 5 | 282 | 25 | 57 | 17 | 0 |
| 渠道 channel/web/react | 5 | 171 | 11 | 25 | 7 | 0 |
| 交付件 artifacts/store/tools/decompose | 12 | 143 | 2 | 23 | 1 | 0 |

**读法**：并发与故障在"节点/云/鉴权"等基础设施域较厚；**项目、工单、交付件、渠道四个业务域的并发/恢复明显偏薄**（项目域仅 1 个文件 4 方法且无并发/故障；工单 59 方法仅 3 并发/3 故障/2 恢复；交付件 143 方法仅 2 并发/1 恢复）。注意这是方法名启发式，`test_core.py` 等大文件被归到鉴权域，实际承载多域用例，需以第五节的"需求→用例标签"精确归因替代。

### 4.3 空格清单（哪些需求完全没有异常/恢复场景）

**A. checks.yaml 登记层（门禁可直接看护的口径，🔴解析 `checks.yaml`）**

- 204 条需求（`demands/*.yaml` 实有 204 个 id，含 31 个 `view-*`）；`checks.yaml` 共 **22 个 check**，其中显式点名需求（`check.demands` + `cases[].demands`）**81 条**，其余 **123 条仅靠 `covers_all`（`test_demands`，`checks.yaml:33`）或模块绑定**。
- 显式登记了并发/故障/恢复语义 case 的需求仅 **12 条**：
  - agent-bench 9 case 反指 10 条：`ticket-create`、`ticket-message`、`ticket-note`、`ticket-split`、`session-run`、`session-finished`、`projects-archive`、`knowledge-write`、`artifacts-write`、`ticket-close`（`checks.yaml:230-273`）；
  - ticket-freeze 4 case 反指 `ticket-freeze`、`ticket-unfreeze`（`checks.yaml:200-221`）。
- **其余 192 条需求在 checks 层没有任何 normal/concurrent/fault/recover 场景登记**（normal 由 `covers_all` 契约测试隐式覆盖，但并发/故障/恢复无标签、无绑定、无豁免）。典型高风险却未登记四类场景的业务需求（📖按前缀与 tags 推断，需在第五节策略里强制）：
  - **项目**：`projects-create/rename/archive/delete/list`（仅 `projects-archive` 进 bench，create/rename/delete 无并发/恢复标签；`test_orphan_projects.py` 仅 4 方法且无 C/F）。
  - **工单**：`ticket-create/message/note/close/split/freeze/unfreeze` 中仅 create/message/note/split/close/freeze 有 bench/freeze 标签，**`ticket-unfreeze` 有恢复 case 但 `ticket-close` 级联、`ticket-split` 并发合并只在 bench 一条**；工单消息写入中断、结单后恢复、冻结锁崩溃恢复无独立标签。
  - **会话**：`session-run/finished` 进 bench，但**会话追加写盘中断、运行中 SIGKILL 后 checkpoint 恢复、多轮并发回催**只在 `test_run_pure`/`test_e2e_session_append` 代码里，未在 checks.yaml 登记。
  - **知识/交付件**：`knowledge-write`/`artifacts-write` 仅 bench 最终态；**知识版本并发写、交付件写盘中断/原子 rename 失败、归档损坏恢复**（代码在 `test_archive`/`test_store_files_edges`）未反指需求。
  - **定时器**：`timer-create/update/toggle/delete/tick`（`checks.yaml:73-86` 只绑模块），**cron 到点重复触发幂等、调度线程 SIGKILL 后 fired 槽位恢复、改表达式并发**无场景标签（L7 有 cron 演练但未绑需求）。
  - **节点/云同步**：`nodes-*`（19 条，`checks.yaml:109-133`）、`cloud-*`（16 条，`:87-108`）只绑模块；**租约过期接管、心跳断连重注册、云同步断点续传/失败重试**代码存在（`test_nodes.py`/`test_cloud_sync.py`/`test_cloud_s3.py`）但未在 checks 层标场景。
  - **鉴权/渠道**：`auth-login/logout/status/change-password`、`console-shell/chrome`（http-gate check 起于 `checks.yaml:178`）只绑模块；**登录节流并发、令牌过期/篡改、渠道消息断连重发**（`test_llm_auth.py`/`test_channel_routes.py`）未登记。

**B. 代码执行层（📖/🔴 关键词 + 方法名，存在但未被需求门禁看护）**

- 强故障注入 23 个方法、强恢复 35 个方法（4.1），但**没有一条通过 `checks.yaml` 的 `cases` 反指需求**（除 bench 9 标签外），即 `gate_demand_tests.py` 的双向闭合（`:182-184,194-197`）目前只校验"case 反指需求"，不校验"需求缺场景"。
- L4 `resilience_drill.py` 4 个演练（SIGKILL 接管 `:121-147`、6 进程抢锁 `:150-173`、租约 sweep `:176-190`、恢复不双跑 `:193-223`）只测通用 `store/_idem`，**不绑定任何业务需求 id**；L6 上游 500/断连（`l6_blackbox.py:149-221`）同样未进 `checks.yaml`。
- **服务恢复维度的业务级缺口**（📖）：项目/工单/会话/知识/定时器/渠道的"进程重启后从落盘继续、租约过期接管、幂等不双跑"在基础设施层（idem/nodes/cloud/timer）有覆盖，但**业务编排层（如工单冻结锁、会话 checkpoint、秘书队列、定时 fired 槽位）的崩溃恢复多为纯函数/单测，缺少"真 SIGKILL + 重启 + 同一数据目录"的业务级 E2E**（L7 覆盖了落盘/重启/迁移/cron，`testing-layers.md:69`，但仅 nightly 且未绑需求）。

---

## 五、`gate_scenario_matrix.py` 设计方案（可落地，不改仓库，仅设计）

### 5.1 目标与原则

1. **需求 YAML 显式声明 `scenarios`**：`normal / concurrent / fault / recover` 四类，每类要么绑定**真实用例 id**（unittest 方法或 e2e OK 标签），要么给**显式豁免**（理由 + 白名单条目）。
2. **`checks.yaml` 登记用例标签**：每个 `cases[]` 增加 `scenario:` 字段（normal/concurrent/fault/recover）与可选 `evidence:`（注入类型），作为门禁的用例台账。
3. **门禁只读、可本地复算**：复用 `gate_demand_tests.py` 已有的 AST 方法校验（`:49-69`）与 bench 标签/must 校验（`:72-124`），不重复造解析。
4. **强制范围由确定性规则派生，不靠需求自报**（防"全部标 normal"）；豁免必须进**提交的白名单文件**并带理由/owner/过期日。
5. **门禁进 CI `static.matrix.gate`（第 18 条）与 `precheck.py` 清单**，PR 即卡；nightly 的 L2/L4/L6/L7 作为深度补充，不替代静态声明门禁。

### 5.2 数据结构（建议新增/扩展，均为只读设计）

**(a) 需求 YAML 增加声明（示例，非改仓库）**

```yaml
# ai_new/modules/agent_common/demand_engine/data/demands/ticket-create.yaml
id: ticket-create
tags: [write, stateful, persistence]      # 风险标签，驱动强制范围
scenarios:
  normal:
    cases: ["ticket-create-normal"]      # 对应 checks.yaml 里的 case id 或 test 方法
  concurrent:
    cases: ["ticket-create-concurrent-merge"]
  fault:
    cases: ["ticket-create-upstream-5xx"] # 故障注入用例/e2e 标签
  recover:
    exempt: "EXM-0042"                    # 引用 scenario-exemptions.yaml 的白名单 id
```

**(b) `checks.yaml` 的 case 增加场景标签（扩展现有 14 个显式 case）**

```yaml
- id: ticket-create-concurrent-merge
  scenario: concurrent                    # normal|concurrent|fault|recover
  evidence: race                           # race|sigkill|lease-sweep|upstream-5xx|disconnect|malformed|write-fail|restart
  test: test_concurrent_create_same_title  # 可选：unittest 方法；e2e 用 id 对应 verify_api_e2e 标签
  demands: [ticket-create]
  asserts: 同标题并发只建一条且无孤儿
```

**(c) 新增白名单 `scripts/scenario-exemptions.yaml`（豁免唯一来源）**

```yaml
version: 1
exemptions:
  - id: EXM-0042
    demand: ticket-create
    scenario: recover
    reason: 建单为同步请求-响应，无后台异步状态；恢复由通用 idem 台账与 ticket-freeze 覆盖
    owner: <git-username>
    created: 2026-12-09
    expires: 2027-03-09                    # 到期自动红，需续期或补用例
    evidence_refs: ["test_idem.py::test_lease_expiry_allows_takeover"]
```

**(d) 强制策略 `scripts/scenario-policy.yaml`（确定性派生，防自报）**

```yaml
force_all_scenarios:
  prefixes: [projects-, ticket-, session-, knowledge-, library-, timer-, nodes-,
             cloud-, auth-, channel-, artifacts-, secretary-]
  tags_any: [write, async, stateful, external, network, persistence, concurrency]
  # 命中前缀或任一风险标签 => concurrent/fault/recover 强制（normal 始终强制）
normal_always_required: true
exempt_allowed_scenarios: [concurrent, fault, recover]   # normal 不允许豁免（必须有真实正常用例）
domain_exemption_ratio_cap: 0.60        # 单个强制域豁免占比 >60% 即红（防 blanket 豁免）
require_evidence_markers: true         # 绑定用例源码必须含对应场景标记，防错标
```

### 5.3 判定规则（门禁逐条）

1. **normal 强制**：每条需求（含 31 个 view 需求？建议 view 仅要求 normal，C/F/R 按其背后 write 需求继承——见 5.5）必须有 `scenarios.normal.cases` 绑定到**真实存在且含断言**的用例（AST 方法存在 + `_method_asserts`，或 e2e 标签存在 + 前置 `must()`），否则红。`normal` **不接受豁免**。
2. **强制范围派生**：需求命中 `force_all_scenarios.prefixes` 或 `tags_any` 任一，即进入"四类强制"集合 `M`；其余只读/纯展示需求（如 `view-*`、纯查询）仅要求 normal，C/F/R 可豁免但需白名单。
3. **强制三类槽位**：对 `d ∈ M`、`s ∈ {concurrent,fault,recover}`：
   - 若 `scenarios.s.cases` 非空：每个 case 必须 ① 在 `checks.yaml` 登记且 `scenario == s`；② 绑定的 unittest 方法存在且有断言，或 e2e 标签在 `verify_api_e2e.py` 真实打印且前置 `must()`（复用 `gate_demand_tests.py:72-124`）；③ **证据标记一致**：`evidence` 与用例源码/场景函数中的标记匹配（concurrent→`threading/Process/ThreadPool/Barrier/并发`；fault→`SIGKILL/5xx/500/disconnect/malformed/corrupt/write.*fail/timeout`；recover→`restart/recover/resume/sweep/lease/takeover/restore/幂等`），不匹配判"场景标签造假"。
   - 若 `scenarios.s.exempt` 非空：必须命中 `scenario-exemptions.yaml` 中 `(demand, scenario)` 条目，且 `reason` 非空、`owner` 非空、`expires` 未过期、`evidence_refs` 指向真实存在的测试/演练；豁免条目若对应需求已不在 `M`（标签/前缀变更）→ **过期豁免红**（仿 `gate_wiring.py:127-129` 失效豁免）。
   - 两者皆空 → **缺场景红**（这是"全部标 normal"的主拦截点：强制需求不能只声明 normal）。
4. **白名单防滥用**：① 豁免必须显式 id 引用，禁止需求 YAML 内联自由文本理由（理由只在白名单，便于审计/到期）；② 单域豁免率 > `domain_exemption_ratio_cap` 红；③ 过期豁免红；④ 白名单条目必须有 `evidence_refs`（哪怕是"由通用 L4 覆盖"也要指向 `resilience_drill.py` 具体 check），不允许空口豁免。
5. **双向闭合**：`checks.yaml` 中每个带 `scenario` 的 case 必须反指真实需求（复用 `gate_demand_tests.py:179-184`）；需求声明的 case 必须在 checks 登记（防孤儿声明）。
6. **矩阵报告**：每次运行打印 `需求 × 4 场景` 状态表（`bound/exempt/missing`）与按域统计；`--json` 出机读结果；`--write` 可生成 `docs/reports/scenario-matrix.md`（类似 `gate_demand_tests.py:221-246` 的映射表新鲜度校验，CI 只比对不写盘）。
7. **自检**：提供 `--self-test`（仿 `gate_levels.py:206-283`）：临时目录构造 ① 强制需求只标 normal → 必红；② 绑定不存在方法 → 必红；③ 把普通 normal 用例错标 fault（无故障标记）→ 必红；④ 豁免过期/无 owner → 必红；⑤ 合规四场景 + 有效豁免 → 通过。**自检必须接进 CI 或 `test_gate_scenario_matrix.py`**，避免重蹈 4 个 self-test 不被看护的覆辙。

### 5.4 伪代码

```python
# scripts/gate_scenario_matrix.py（设计稿，非现存代码）
def evaluate(demands, checks, policy, exemptions, ast_index, e2e_labels):
    problems, matrix = [], {}
    forced = {d.id for d in demands if is_forced(d, policy)}   # 前缀/标签确定性派生
    for d in demands:
        row = {}
        # 规则1：normal 永远强制且不可豁免
        normal = d.scenarios.get("normal", {})
        if not normal.get("cases") or not all(verify_case(c, checks, ast_index, e2e_labels, "normal")
                                              for c in normal["cases"]):
            problems.append(f"{d.id}: normal 缺真实绑定用例")
        for s in ("concurrent", "fault", "recover"):
            slot = d.scenarios.get(s, {})
            if d.id not in forced:
                row[s] = "optional"
                continue
            if slot.get("cases"):
                for cid in slot["cases"]:
                    case = find_check_case(checks, cid)
                    if not case or case.scenario != s:
                        problems.append(f"{d.id}:{s} case {cid} 未登记或场景标签不符")
                    elif not verify_case(cid, checks, ast_index, e2e_labels, s):
                        problems.append(f"{d.id}:{s} case {cid} 不存在/无断言/证据标记不符")
                row[s] = "bound"
            elif slot.get("exempt"):
                ex = find_exemption(exemptions, d.id, s, slot["exempt"])
                if not ex or ex.expired() or not ex.reason or not ex.owner or not ex.evidence_refs:
                    problems.append(f"{d.id}:{s} 豁免无效/过期/缺理由或证据")
                elif d.id not in forced:
                    problems.append(f"{d.id}:{s} 豁免已失效（需求不再强制）")
                row[s] = "exempt"
            else:
                problems.append(f"{d.id}:{s} 强制场景缺失（不得只标 normal）")
                row[s] = "missing"
        matrix[d.id] = row
    # 规则4：单域豁免比例上限
    for domain, ids in group_by_domain(forced):
        ratio = count_exempt(matrix, ids) / len(ids)
        if ratio > policy.domain_exemption_ratio_cap:
            problems.append(f"域 {domain} 豁免率 {ratio:.0%} 超上限")
    return problems, matrix
```

`verify_case` 复用：unittest 方法存在 + `_method_asserts`（`gate_demand_tests.py:55-69`）；e2e 标签存在 + `must()` 计数（`:72-124`）；证据标记用 5.3-3 的正则在方法源码/场景函数源码上匹配。

### 5.5 判定表（哪些模块/需求强制四类、哪些允许豁免）

| 需求类别 | 判定来源 | normal | concurrent | fault | recover |
|---|---|---|---|---|---|
| 核心写/状态/异步/外部/持久化需求（10 前缀 + write/async/stateful/external/network/persistence/concurrency 标签） | `scenario-policy.yaml` 确定性派生 | **强制绑定** | **强制**：绑定或白名单豁免 | **强制**：绑定或白名单豁免 | **强制**：绑定或白名单豁免 |
| 纯查询/只读/视图展示（`view-*`、`*-list/read/search` 且无风险标签） | 前缀 + 标签 | 强制绑定 | 可选（可豁免，理由入白名单） | 可选 | 可选 |
| 平台/基础设施能力（nodes/cloud/auth/store/idem） | 前缀命中 | 强制 | 强制（并发是其核心语义） | 强制（故障注入是其核心语义） | 强制（恢复/租约是其核心语义） |
| 一次性脚本/运维工具需求（ops-* 且无 write） | 标签/前缀 | 强制 | 可豁免 | 可豁免 | 可豁免 |
| 豁免 | 白名单 | **不允许** | 允许（理由+owner+过期+证据） | 允许 | 允许 |

> 视图需求（31 个 `view-*`）建议：normal 绑定其背后 write 需求的用例或 `verify_ui*` 场景；C/F/R 不重复强制，继承其提交的 write 需求（避免同一业务在 view 与 demand 双份维护）。

### 5.6 最小可行规则（MVP，可先落地再迭代）

1. **每条需求必须有 `scenarios.normal` 绑定真实用例**（AST/e2e 校验，复用 `gate_demand_tests`），否则红。
2. **命中 10 个核心前缀或 7 个风险标签的需求，concurrent/fault/recover 三槽位必须"绑定带证据标签的真实用例"或"引用 `scenario-exemptions.yaml` 有效豁免"**，否则红；禁止只声明 normal。
3. **绑定用例必须过"存在 + 有断言 + 场景标签与源码标记一致"三关**，防错标/空壳；豁免必须有理由/owner/过期日/证据引用，过期或失效即红。
4. 门禁注册为 CI static 第 18 条 + `precheck.py` 自动纳入（`precheck.py:38-51` 从 ci.yml 解析，无需改 precheck 逻辑），并配 `--self-test`。
5. 首期可只对 **write/async/stateful/external 标签 + 10 前缀** 强制，只读需求先只要求 normal；豁免率上限 60% 先以报告+警告运行一个迭代，再转硬红（但"缺槽位且无豁免"首期即红）。

---

## 六、冗余合并建议与成本估算

### 6.1 实测/推断成本（🔴实测仅 2 个门禁；其余 📖按脚本逻辑与 CI 超时推断，最终以基线实测为准）

| 项 | 证据 | 墙钟/超时 |
|---|---|---|
| `gate_docsync.py` | 🔴本次 `time` 实测 | **12.06s**（deadcode）/ **275.98s**（docsync，脚本自报 275477ms）；CI 单步上限 9min（`ci.yml:56`），static job 14min（`:21`） |
| `gate_deadcode.py` | 🔴本次实测 | 12.06s（280 py/4590 符号/25782 边） |
| 其余 15 条静态门禁 | 📖 均为 yaml/regex/AST 小扫描，无浏览器/无全量测试 | 估计 0.1–2s/条（`gate_views` 额外起 1 个 node 进程）；CI 17 个 matrix job 并行，墙钟取最慢（docsync 量级） |
| 单测 2 分片 | `ci.yml:73-115` | job 超时 20min、单步 15min（`:93`）；`run_tests.py` 模块级并行 jobs=3（`ci.yml:96`），`test_core` 为长尾 |
| 覆盖率合并 + 3 门禁 | `ci.yml:117-174` | coverage job 6min、合并 3min（`:138`）、diff 3min（`:164`） |
| e2e（nightly） | `e2e.yml` | ops 15min（L2/L4/L7）、ui 25min、scenario 20min（9 矩阵）、api 25min、bench 20min、windows 40min |

> 注：本次实测时另有基线在跑，磁盘/CPU 可能竞争，docsync 的 276s 建议基线空闲时复测；但其 check 模式全量 `render_doc`（`gen_docs.py:379`）与 638 文件遍历是确定性开销，优化空间成立。

### 6.2 合并方案（按收益排序）

1. **`gate_docsync` 并入 `gen_docs --check`（删 1 个 CI job/脚本入口）**
   - 现状：`gate_docsync.py:31` 与 `gen_docs.py:411` 同一 `generate(write=False)`；`gen_docs --check` 多查 `facts_stale`（`gen_docs.py:416-420`）。
   - 动作：CI 第 26 行改跑 `python3 scripts/gen_docs.py --check`；`gate_docsync.py` 仅保留 `--json` 兼容层或删除；check 模式跳过 `render_doc` 全文渲染（只算 hash+symbols，`gen_docs.py:357-377`），预计 docsync 从 ~276s 降到与 deadcode 同量级（~10–20s，📖待 profile 验证；建议先 `cProfile` 定位 275s 是渲染还是磁盘遍历）。
   - 维护面：少 1 个脚本、1 份 CI 清单、1 套文档。

2. **前端/界面扫描簇 8 合 1（controls/copy/frontend/ops/inventory/screens/views/card_size）**
   - 现状：8 个脚本各自 glob+`yaml.safe_load` 31 个 `view-*.yaml` + `console.yaml`，`copy`/`frontend`/`card_size`/`views` 重复读 `render.js`/`manage.html`；CI 8 个 matrix job 各自 checkout+setup-python+pip install（`ci.yml:44-54`，虽有 cache 仍有进程与解析开销）。
   - 动作：在 `scripts/lib/scan/` 新增 `frontend_scan.py`，一次加载所有 view/console/html/js，产出 `controls/screens/budget/copy/card/ops/inventory` 多组 findings；`gate_*.py` 退化为薄入口（或 CI 只留 1 个 `gate_frontend_cluster.py`）。**断言一条不删**，只合并遍历与加载。
   - 收益（📖估算）：本地省 8 次进程启动 + 重复 YAML/JS 解析（约 10–40s）；CI 省 7 个 matrix job 的调度/依赖安装与 7 份重复日志；维护面从 8 脚本收敛到 1 扫描器 + 规则表。
   - 注意：`gate_inventory` 的浏览器动态生成（`ui_inventory.py`）不要并入静态扫描，应单独决定"接 e2e ui job 真生成"或"降级为 sig 校验"。

3. **覆盖率三闸合一（gate_coverage + gate_diff_coverage，gate_skips 另算）**
   - 现状：`gate_coverage.py:44` 跑 `coverage json` 产出报告；`gate_diff_coverage.py:140,151` 消费同一 coverage 数据文件，二者各自解析阈值/缺口；100% 总闸已含关键模块与改动行的覆盖事实（摘要 5）。
   - 动作：一次 coverage 采集，三个评估器（总览行/分支、关键模块、base..HEAD 改动行）输出分段结论；保留 diff 的 PR 注解与"新文件未进报告"检查（`gate_diff_coverage.py:117-122`）；`_critical` 死代码（`gate_coverage.py:80-89`）删除。
   - 收益：省重复的报告解析/进程启动与三套阈值维护（📖数秒级，主要是维护面），CI coverage job 步骤从 3 个脚本变 1 个；阈值文案统一 100%（消除 8 处 90% 误导）。

4. **`gate_skips` 全量 AST 化 + 复用分片日志**
   - 现状：只跑 6 模块（`gate_skips.py:27-30`），与单测分片重复执行 `test_isolation/test_plat/test_cloud_s3/test_cloud_webdav`（这些也在 `run_tests.py:31-57` 默认清单）；`test_web_headless.py:37` 的 skip 漏网。
   - 动作：AST 全量扫 `skipTest/@skip`（116 文件）做登记一致性；运行时原因核对改为解析 CI 分片 `-v` 日志（`ci.yml:100` 已 tee 日志），不再单独起 6 模块进程；manifest 维持零 skip 策略。
   - 收益：消除 6 模块重复执行（📖约 20s，`gate_skips.py:4` 自述约 20s），补齐盲区。

5. **CI/本地清单对齐（低成本高收益）**
   - `l0_static.py:24-54` 补 `audit_flow_contract`（纯静态，应进 L0）；`gate_architecture` 归类到 L1/测试 job 或在 L0 显式标注为 runner。
   - 消除 `test_http_server` 双跑：从 `run_tests.py:40` 默认清单移除（它由 `gate_architecture.py:21` 统一跑），或从 architecture runner 移除（二选一，保持单一执行点）。
   - `precheck.py:99-127` 覆盖率合并纳入 `coverage-arch`（`ci.yml:59-71` 产物），与 CI 一致。
   - 修正文档漂移：`testing-layers.md:12`（41→39/116）、`:35`（120→900）、`:84/:98`（统一 100%）、`:105-106`（8 模块→现状）；`ci.yml:163`、`README.md:255`、`technical-principles.md:86`、`technical-details.md:225,254`、`gate_diff_coverage.py:2` 统一为 100%；`run_tests.py:4`（31 模块）、`l1_unit.py:3`（41）、`gates.py:5,34`（九道/骨架）等过期注释一并清理。

### 6.3 不建议合并/删除的门禁（明确保留）

- `gate_demand_tests`（需求↔用例语义，场景矩阵门禁的宿主）、`gate_demand_lifecycle`（异步收口）、`gate_wiring`（参数贯通）、`gate_levels`（center/node 不变量）、`audit_flow_contract`（岗位状态机）、`gate_implicit_defaults`（默认值/静默异常登记）、`gate_views`（条件引擎+只读+工具卡）、`gate_screens`（可达图）、`gate_card_size`（CSS 几何）、`gate_ops`（指标溯源）、`gate_copy`（文案）、`gate_controls`（控件登记）、`gate_deadcode`（引用活性）——断言家族独立、均有真实失败路径，**合并的是"扫描遍历/进程"，不是判定逻辑**。
- L2/L4/L6/L7 虽只在 nightly，但它们是故障/恢复场景的真实验证（`resilience_drill.py`、`l6_blackbox.py`、`l7_ops.py`），**不应删，应通过第五节的静态声明门禁把"该有场景"卡进 PR，再由 nightly 跑真实演练**，形成"声明→绑定→夜间真跑"闭环。

---

## 附：审计边界与未完成项

- 未跑全量测试/门禁（遵守"基线另有人跑"）；仅运行 `gate_deadcode.py`、`gate_docsync.py` 两个只读进程做耗时实测（🔴）。其余成本为 📖代码/CI 超时推断，待基线墙钟回填。
- 场景分类为方法名/文档启发式（🔴AST 计数 + 📖解释），helper 委托与数据驱动用例会低估；精确归因以第五节 `checks.yaml` 场景标签 + AST/e2e 校验为准。
- 未逐行读 `scripts/lib/layers/l3_e2e.py`、`l7_ops.py`、`verify_e2e.py`、`verify_pages.py` 全文（e2e 层结论来自 `e2e.yml`、`testing-layers.md` 与 `l6/l4` 源码）；如需 L3/L7 逐用例断言强度，可另行审计。
- 报告未修改仓库任何文件；新增产物仅本报告与 `test-file-stats.csv`（位于交付目录）。
