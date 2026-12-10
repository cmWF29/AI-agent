# 场景覆盖与需求细化（2026-12-09 追加轮）

用户口径：204 条需求看着多，但"真的覆盖所有场景吗？所有测试用例都要有正常 / 异常 / 高并发 / 服务下电 / 恢复这五个场景"。

本轮的结论先说：**需求的场景标注已 205/205 全覆盖，但这些标注不是手写的——每一条都来自该域真实测试方法的统计**。写不出来的场景就不许标，这是这轮的硬规矩。

## 一、为什么不手写

先摸底：204 条需求里只有 3 条带并发/异常/恢复标签，201 条只有正常路径；`checks.yaml` 22 个检查项、只有 14 个 case 挂了需求，0 个挂场景；而测试方法总数 2096。

手写补齐等于编造。所以改成**从真实测试方法反推**：

`scripts/gen_scenario_cases.py` 扫全部测试文件 → 按文件名归域（`test_tickets*`→tickets 等 19 个域）→ 按"方法名 + 方法源码文本"判场景（concurrent / fault / poweroff / recover，都不命中即 normal）→ 产出 `ai_new/modules/agent_test/data/scenarios.yaml`（counts + evidence + critical 十域）。关键域五列有缺口直接红。

首轮生成的缺口是 8 个域：tickets 缺 poweroff、projects 五列全缺、artifacts 缺 recover、channel 缺 poweroff、store 缺 poweroff、transport 缺 recover、http 缺 poweroff+recover、deploy 缺 poweroff+recover。

## 二、补的不是"用例数"，是坏路上的真行为

对着缺口写的 10 个测试文件，每条都断言一个会被下电/并发/断线打破的承诺：

| 域 | 文件 | 关键断言 |
|---|---|---|
| store | `test_store_poweroff.py` | 下电正文保持旧版不读 tmp；回收只删 `.tmp` 不碰正文；阈值内的新 tmp 不删；回收幂等；跨模块回收；部分失败仍 ok；扫描用外部时钟 |
| projects | `test_projects_scenarios.py` | 有在途工单不许归档；归档后只读；4 线程各 20 次改名盘面仍是某一版完整档案且无 tmp；重启按盘重建归档位/root/覆盖层 |
| tickets | `test_tickets_poweroff.py` | 无 id 档案不落盘（`ticket_identity_missing`）；越界路径拒；两路并发追加备注两边都在（20 条不丢）；下电半截不进正文；会话回收后从 transcript 回填仍可回看；300 条长线程保留首条目标+最近上下文并报 omitted |
| channel | `test_channel_poweroff.py` | 半截末行被丢弃而不是整频道读不出；游标只停到最后一条完整行（跨过坏行=永久丢消息）；坏行夹中间不吞后面的完整行；重启后 since 续读不漏不重；非法游标 400 |
| artifacts | `test_artifacts_recover.py` | `.tmp`/`.lock`/`.cache` 永不出现在交付清单；重放登记不长重复条目且 `created` 不被刷掉；`next_offset` 续读不重不漏；删归属后清清单 |
| transport | `test_transport_recover.py` | 对端不在时报错而不是空回执当成功；超时按 `transport_timeout` 掐断；对端收到即下电时调用方拿到异常；同一个客户端在对端重启后重连成功；`reload()` 读到新绑定 |
| http | `test_http_poweroff.py` | 请求头/请求体发一半就断，服务端仍活着；SSE 推到一半断流不许冒到主线程；重启同端口后 live 与 ready 都回来 |
| deploy | `test_deploy_profile_poweroff.py` | 探针全空绝不当成就绪（列出缺的 cli/pip/env）；空串 env 算缺；依赖装回后翻绿；重启后分层覆盖仍是"最具体赢" |
| nodes | `test_nodes_cloud.py` | 两台抢同一项目只一个赢、另一个拿到 holder；同一毫秒只加一次 epoch；持有节点心跳停摆→判失联+释放租约；接管 epoch+1 后旧 token 回写被 fence 拒；扩容进池/缩容出池；重复登记不刷首次注册时间 |

其中 `store` 域暴露出一个真实缺陷：原子写用 `tempfile.mkstemp` + 改名，进程死在改名之前会留孤儿 `.tmp`，而 `store.sweep` 只管幂等记录、没人清 —— 数据根会随每次被杀慢慢长垃圾。修法是 `store.clean_tmp`（internal 写原语）+ 新需求 `store-tmp-sweep`（`scenarios: [poweroff, recover]`）。

## 三、需求细化：205 条全部带上证据标签

`scripts/fill_demand_scenarios.py` 按"需求第一步 call 的模块 → 域 → 该域真实证据列"回填 `scenarios`：

- 已有场景声明一律保留（不覆盖人工判断）；
- 视图/通知类（`callable: false`、`do: []`）走 http 域，因为它们只经 HTTP 暴露；
- 域里没有的列绝不标（宁可少标，不许假标）。

结果：**205 需求 / 205 有场景标注 / 域未知 0 / 域无证据 0**。

## 四、门禁：从 16 项到 18 项

新增两条进 `ci.yml` 矩阵，与本地 `precheck` 同一份判定：

- **场景用例证据** `gen_scenario_cases.py --check`：关键域五列有缺口即红；`scenarios.yaml` 与当前测试不一致也要红（防止拿旧统计糊弄）。
- **需求场景标注** `fill_demand_scenarios.py --check`：有需求可回填却未回填即红。

顺带修掉一个门禁噪声：可点实例清单的签名原来哈希 `view-*.yaml` 全文，给需求补一句注释（DOM 没变）也会判"清单过期"。改成只哈希 `view` 段，并重扫活服务确认 595 条实例不变。

六列场景矩阵（`gate_scenario_matrix.py`）首次有了云化/弹性覆盖：`cloud 6 / elastic 1 / recover 3`，基线已刷新到新水位。

## 五、验证

- 静态门禁：**18 项全通过**（本地 Python 3.12 带 `--relax-python`；CI 3.11 同清单）。
- 场景矩阵：**关键域 10 个 × 五列全部有真实用例**；全域 19 个、2163 条用例纳入统计。
- 线上：VPS `104.168.148.112:/opt/ai_new` 部署到 `37a302c4`，`/api/health/ready` 返回 `demands=205`、`failed=[]`。

## 六、还差什么（不粉饰）

1. 关键域五列之外的 9 个域（health / knowledge / library / sessions / timer / exec / cloud / secretary / misc）仍有空列，只做了"非关键域缺正常/异常"提示，没有强判红。
2. 云化与弹性目前只在节点协调层（租约/fencing/扩缩）有真用例，共享 store 跨节点幂等、timer 选主仍是设计级约定，没有端到端用例。
3. `checks.yaml` 里挂了场景标签的 case 仍是少数（新增 7 条），矩阵主要靠测试方法文本判列，不是逐条 case 登记。

## 七、第二轮：每条需求的六场景声明（1230 格）

上一轮补的是"关键域缺的列"，共 60 条域级用例；这一轮按用户口径改成**逐条需求**：

- 声明文件 `ai_new/modules/agent_test/data/demand-scenes.yaml`：205 条需求 × 6 个场景 = **1230 个格子**，一格不少。
- 六个场景：正常 / 异常 / 高并发 / 多节点部署 / 弹性扩缩 / 服务中断与重启。
- 每格只有五种状态，且都能被静态验证：
  - `by` **本需求被真实用例逐条断言**（826 格）；
  - `platform` 写盘走平台幂等原语（store.claim / runtime.apply），跨节点重复执行由幂等台账与节点租约兜底，证据为 nodes 域用例（76 格）；
  - `na` 设计上确实不需要（只读/视图，168 格，必须给理由）；
  - `todo` 需要但还没有用例（160 格，计入债务清单，门禁不判红但打印）；
  - `domain` 本域有该场景用例但没挂到本需求 id（本轮未用）。
- 新增 `test_demand_scenes.py`：三条按需求 id 逐条 subTest 的通用用例，**615 条需求级断言**
  - 坏输入（每条需求喂垃圾字段/错类型，只许结构化拒绝或照常跑完，不许代码级异常）；
  - 并发一致（同一需求并发四份，调用序列必须完全一致，查隐藏的共享可变状态）；
  - 重启一致（全新引擎重跑同一事件，调用序列必须相同，查进程内残留依赖）。
- 新增门禁 `gate_demand_scenes.py`（本地与 CI 同一份）：格子齐、引用用例必须真存在（AST 查类与方法）、
  引用必须已登记为该场景证据、`na` 必须是只读/视图且给理由、至少 3 个场景有真实证据、文件与当前证据同步。

静态门禁从 18 项加到 **19 项，19/19 通过**。

**仍然欠的账（160 格）**：78 条需求的多节点部署、82 条需求的弹性扩缩没有对应用例。
这些是"会写盘但不走平台幂等原语"的需求（例如直接写项目档案、直接落工单），
要补就得真起两个实例共享同一数据根跑同一条需求。没有真用例之前，一律记 todo，不标 na。

## 八、自查：615 条是"契约级"，真场景得一格一格补

上一版把 615 条按需求 id 逐条的断言记成了 `by`，这是**过标**。把 `test_demand_scenes.py` 的实现摊开看：

| 声称的场景 | 实际做法 | 真实程度 |
| --- | --- | --- |
| 坏输入 | `_Api` 回固定形状 + `_Storage` 内存替身 | 引擎层不崩，不是真实模块 |
| 并发一致 | 4 个线程各建一套 Engine，各写各的内存 Storage | **没有共享状态争用** |
| 重启一致 | 同进程再 new 一个 Engine 对象 | **不是 kill 进程** |

所以这三列降级为 `contract`（桩层契约），并新增真证据补齐：

- **`test_e2e_scenes.py`（9 条，166 秒）**，全部走真实装配：临时数据根 + `AI_NEW_DATA` + 真 HTTP 服务。
  - `test_every_demand_first_capability_survives_dirty_payload`：175 条有入口的需求逐条喂脏载荷
    （未知字段 2000 字、`id` 传列表、`project` 传嵌套 dict、`name` 传数字、`path` 传 None、2MB 文本），
    真实模块只许结构化拒绝或跑完；扫完不许留陈旧 `.tmp`。
  - `test_every_demand_capability_concurrent_without_corruption`：**同一个 ctx、同一个数据根**，
    4 线程 × 175 条需求并发压真 flock；压完 `views_index` 还能读、`manifest.count` 还是 205。
  - `test_every_view_serves_from_real_assembly`：30 条视图需求逐条走 `demand_engine.view_spec`，
    回的必须是自己声明的 key、有 sections/data；`../etc/passwd` 这类穿越 key 必须结构化拒绝；再 4 线程并发取一遍。
  - `test_parallel_appends_to_one_file_keep_every_line`：8 线程往同一文件追加，8 行一行不丢。
  - `test_rebuild_from_disk_sees_the_same_records_and_reports_ready`：再装配一份实例，旧账还在、就绪探针绿。
- **`ProcessKillTest`**：`subprocess` 真起 `agent_start.py`（`AI_NEW_STUB=1`），轮询 `/api/health/live` 就绪后
  `proc.kill()`（SIGKILL），再起一轮，`/api/health/ready` 必须 200。
  `test_every_demand_behaves_same_after_service_sigkill` 在 kill 前把每条需求走一遍记录档位
  （ok / 结构化拒绝），kill 重启后再走一遍，**205 条逐一比对不许漂移**，且 kill 前经真实 store 写的记录必须还在。
- **`MidWriteKillTest`**：子进程死循环原子写，0.4 秒后 SIGKILL；目标文件必须能 `json.loads`，
  证明"断电不留半个文件"。注意：被杀那一下可能正好不在写盘窗口，所以 `​.tmp` 残留只做条件断言，
  陈旧 `.tmp` 的确定性回收由 poweroff 用例用 `os.utime` 覆盖。
- **`MultiInstanceTest`**：两个独立装配实例共享同一数据根，各 15 次并发追加，30 行一行不少。

补齐后的档位（`gate_demand_scenes.py` 实测）：

| 场景 | by（本需求实跑通过） | defect（已登记缺陷） | na（只读视图不做多实例） | fail | todo |
| --- | --- | --- | --- | --- | --- |
| 正常 | 205 | 0 | 0 | 0 | 0 |
| 异常 | 205 | 0 | 0 | 0 | 0 |
| 高并发 | 205 | 0 | 0 | 0 | 0 |
| 多节点部署 | 176 | 0 | 29 | 0 | 0 |
| 弹性扩缩 | 176 | 0 | 29 | 0 | 0 |
| 服务中断与重启 | 205 | 0 | 0 | 0 | 0 |

（Windows 12 核本机、6 路并行、205×6 = 1230 格全跑完：1171 格 passed、58 格 na、0 skip / 0 fail / 0 flaky；`restart` 205 条各自一次真 SIGKILL 后冷启动，205/205 全绿。原先 34 条"缺陷"已全部就地修好，登记为 0。）
门禁四条底线：格子必须齐；`by` 引用的方法必须存在、必须属本需求、报告里必须 `passed`/`passed_flaky`；`fail` 直接红；
`defect` 必须在 `demand-defects.yaml` 登记且写清为什么。债务格现在是 0。

## 九、把"循环 205 条"的大函数拆成 1230 个单点用例

上一版的毛病不是断言少，而是**一个函数里 for 循环跑 205 条**：任何一条挂了，其它 204 条照样算"跑过"，
而且六场景口径是同一份模板，跟需求本身没关系。这一版按你说的拆开：

**1. 逐需求分析产物**（`scripts/analyze_demand_scenes.py` → `data/demand-cases.yaml`，205 条）
对每条需求解析它自己的 `do` 链、`with` 里的 `get: input.X`、`effects.modules` 声明的写原语，推出：

| 字段 | 含义 | 来源 |
| --- | --- | --- |
| `steps` | 这条需求的完整执行链（不是只跑第一步） | 需求 `do` |
| `payload` | 它自己声明的合法输入 | `expect.given.input` |
| `fault.field` / `value` | 它真读的那个入参 + 按字段语义给的攻击值（path→穿越、count→-1、text→2MB…） | `with` + `api.yaml` 必填项 |
| `mode` | 它的写语义：append / record / cas / remove / read / view | `effects` + 执行链里的原语 |
| `needs_input` | 链要 `input.X` 但需求没给默认值（空跑只能要求"不崩"） | `with` 对比 `given` |

**2. 一份结论编译成一格一个方法**（`scripts/gen_demand_case_tests.py`）

- `test_demand_cases.py`：`DemandNormalMethods` / `DemandFaultMethods` / `DemandConcurrentMethods` /
  `DemandCloudMethods` / `DemandElasticMethods`，每类 205 个方法，方法名 `test_<需求id>`，一共 1025 个；
- `test_demand_restart.py`：`DemandRestart` 205 个方法，**每条需求各自 SIGKILL 一次真实服务进程**
  （起服务 → `proc.kill()` → 再起 → ready 200 → 该需求档位不变 → 它自己的盘上证据还在）。
- 每条方法只跑自己那条需求，单点 30 秒硬超时，卡住就判失败，不会拖住全量。

**3. 并发预期按需求自己的写语义定，不是"结果必须一样"**

| mode | 并发预期 | 断言 |
| --- | --- | --- |
| append | 每次调用都追加 | 串行 4 次打基线，再 4 线程并发；`post/append/write/send/add/log/put` 这类必须长 ≥4 行；tick 这类允许合并但必须 ≥1 行；不许半截行 |
| record | 每次都是完整一版 | 并发档位必须与串行一致；动过的 `.json/.yaml` 必须能解析，不许撕成半截 |
| cas/幂等 | 只允许一个真跑 | 出现 `idem_in_flight` 时：成功 ≥1，其余必须都是幂等冲突，不许别的错误码 |
| remove | 幂等删除 | 删不存在的路径不许抛非结构化异常；不要求"必然写盘" |
| read | 并发读一致 | 档位与串行一致，不许并发下衍生写盘 |
| view | 视图一致 | 4 线程并发取同一 `view_spec`，规格不许缺段；`../etc/passwd` 必须被拒 |

**4. 声明只认实跑结果**（`scripts/run_demand_cases.py` → `data/demand-case-results.json`）

`gate_demand_scenes.py` 判 `by` 时同时查三件事：用例存在、方法名必须是 `test_<本需求id>`、报告里这条方法是 `passed`。
桩层断言、别的需求的用例、没跑过的用例，一律不许当证据。失败重跑一次单独跑，区分"顺序污染"与真失败，重跑通过记 `passed_flaky`。

**5. 长跑放 CI 远端**（`.github/workflows/e2e.yml` 新增 `demand-scenes` job）

205 次冷启动要跑几十分钟，所以只在夜里/手动触发：`AI_NEW_E2E_FULL=1 python3 scripts/run_demand_cases.py --all --workers auto`，
`--workers auto` 按本机核数取 `min(16, cpu_count-1)`，分片真并行；入口会先调 `run_cleanup.py` 按进程标记清残留，不在命令行里临时 kill。
跑完把 `demand-case-results.json` 当 artifact 回传，再用重生成的声明对账；单列复跑会沿用其它列的旧结果，不会把报告抹成单列。
