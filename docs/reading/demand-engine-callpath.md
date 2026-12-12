# 需求引擎调用链（reading 类文档）

> 这份文档只讲**怎么走通**，不抄签名、不列符号清单。签名会变，路径不会。

## 一句话

需求是 `agent_common/demand_engine/data/demands/*.yaml` 里的一段可插拔业务，用结构化语句写（`what` 说清对外承诺，`how.do` 说清怎么拼服务调用）；引擎只负责装载、路由、解释执行，不认识任何业务名词。

## 一条请求从哪进、到哪出

```
前端 / 调用方
   │  demand_engine.run  {id, input}
   ▼
_route_run            id 非空字符串、input 必须是对象（否则 ApiError bad_id / bad_input 400）
   ▼
Engine.arun_callable  (private/_engine.py)
   │  1. 按 id 找装载进来的需求记录
   │  2. 按 how.do 的语句树逐条解释：call → 参数模板求值 → 走 api.call
   │  3. 语句里声明的 effects 收集起来，交给 runtime.apply 一次落地
   ▼
被调模块的 route（例如 cloud.profile_save）
   ▼
runtime.apply         写盘 / 追加审计 / 删文件在这里统一执行并计量
```

关键在第二、三步之间：**需求本身不碰 IO**。它只描述「先调 A 拿 x，再用 x 调 B」，真正落盘由 `runtime.apply` 统一执行。这样同一份需求既能跑，又能被静态读全（`how.do` 里的 call 名就是全部依赖面）。

## 装载：谁把 yaml 变成可跑的东西

`Engine._load` 扫 `data/demands/*.yaml`，把每条读成记录：`what`（对外承诺）、`how`（执行计划）、`effects`（写面）、`enabled`/`callable`（是否在役）。带 `inherit:` 的会先把父需求的 `what` 合并进视图，**但合并只影响「怎么理解这条需求」，不影响执行计划** —— `how.do` 永远只用本条自己的。

`_signature` 记全量文件的指纹，热重载时靠它判断要不要重建；`notify_write` 在需求 yaml 被保存后触发重载，并把用到这条需求的视图（`_views_using`）标脏。

## 对外路由（都注册在 `setup()`）

| 路由 | 干什么 |
|---|---|
| `demand_engine.run` | 按 id 跑一条，入参 `{id, input}` |
| `demand_engine.batch` | 一次往返跑同层多条：`{calls:[{id,input}]}`，单条失败只标单条（`{ok:false,code}`），不拖垮同批 |
| `demand_engine.list` / `manifest` | 需求清单与清单摘要 |
| `demand_engine.resolve` | 按视图 key 取规格 |
| `demand_engine.views_index` / `view_spec` | 视图索引与单视图规格 |
| `demand_engine.console` / `chrome` / `click_machine` | 控制台数据、外壳、点击状态机规格 |

`batch` 的存在理由很实在：控制台一页要好几份数据，跨公网每条一个 RTT 就是几秒。

## 退役一条需求会发生什么

把 yaml 改成墓碑：`enabled: false` + `callable: false` + `retired{reason, by, date}` + `migration`，**id 保留**。装载层、QA 门禁、需求-测试映射、契约测试四处在装载时跳过 `enabled:false`；路由若还留着就必须一起删（本次退役 code-docs 家族时，`__init__.py` 里两条路由、9 个私有辅助、`setup()` 注册块都跟着删了，否则是运行期 NameError）。

## 相关门禁

- `scripts/gate_demand_qa.py --clarify`：需求正文够不够（题集 = 该需求激活题全集）。
- `scripts/gate_demand_qa.py --impl`：实现有没有违背已写明的部分（只看 verify.json 里的 drift）。
- `scripts/gate_demand_tests.py`：每条在役需求有没有对应用例。
- `scripts/gate_coverage.py`：公共 API 面行/分支覆盖率。

## 读这份文档之后该做什么

要改一条需求的行为，顺序是：先改 `what`（对外承诺），再改 `how.do`（执行计划），最后改实现与用例。反过来做就成了「实现迁就需求」或「需求迁就实现」，两种都会让门禁变成摆设。
