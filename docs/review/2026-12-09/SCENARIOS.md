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
