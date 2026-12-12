# Caller=none 越权审计

- 审计日期：2026-12-10
- 审计对象：`E:\AI\hive-ai-run` @ `8a8f1bce`（当前 master，比 `E:\AI\hive-ai` 的 `feat/stabilize-golden-path` @ `51df8d40` 新一天）；核心判定逻辑两棵树一致，关键结论已在两棵树各复现一遍
- 复现脚本：`docs/reports/caller-none-audit/`（`00`–`04`，复制到任一棵树即可跑）
- 标记：🔴 = 本机实测输出；📖 = 代码/数据评审结论

---

## 一、结论

**`caller=None` 不是"没传参"，它是"请求按当前栈帧猜身份"，而猜的规则是错的。**

具体是三条叠加，缺一条都构不成现在的越权：

1. **身份只在进程边界建立一次，往下每一跳都继承它**。`_scoped()` 把 `_SCOPE` 设成"当前 handler 所属模块"，但它只在 `direct=True` 的入口被调用；`Transport.send()` 的 direct 分支是裸调 `handler()`，不再切身份（📖 `api/private/_transport.py:86`）。于是链路一旦从平台身份进入（HTTP 闸、需求引擎、IPC、装配期），后续每个模块执行时身份都还是**入口那个平台身份**。
2. **空身份兜底成 `platform:boot`，而 `platform:*` 无条件放行**（📖 `api/private/_registry.py:215` → `:286`）。后台线程、定时器、线程池、装配期里任何一次 `caller=None` 调用，直接拿到全系统权限。
3. **`caller=None` 是代码里的主流写法**：生产代码 541 个调用点，524 个不带显式身份（96.9%）🔴。授权闸 `internal_call_mode=enforce` 名义上开着，实际判的是"入口模块"，不是"执行模块"。

所以现状不是"个别地方漏传 caller"，而是：**模块级授权在真实请求路径上从未生效过**——因为真实请求的每一跳都顶着平台身份。

本报告所有数字与结论都来自真装配（`_build(start_phase=False)`）+ 真 Registry，不是静态推断。

---

## 二、判定链（代码事实）

一次跨模块调用的授权，走的是这条链：

| 步 | 位置 📖 | 事实 |
| --- | --- | --- |
| 1 | `_registry.py:410` `call(name, payload, caller=None, direct=False)` | 五个参数里 caller 默认 `None` |
| 2 | `_registry.py:265` `caller = caller or self._implicit_caller()` | `None` 被替换成"猜" |
| 3 | `_registry.py:208-215` `_implicit_caller()` | `_SCOPE` 空 → `"platform:boot"`；`_SCOPE` 非空 → `module:<owner>` 或 `platform:<owner>` |
| 4 | `_registry.py:266` | `caller in ("demand_engine","boot")` 直接放行（裸字符串，任何人都能写） |
| 5 | `_registry.py:286` | `caller.startswith("platform:")` **无条件 return**，不查任何表 |
| 6 | `_registry.py:295` | `target in PLATFORM_UTILS` 放行，而 `PLATFORM_UTILS` **含 `demand_engine`**（`_registry.py:26`） |
| 7 | `_registry.py:290` | `owner == "agent_test"` 无条件放行 |
| 8 | `_transport.py:86` | `send()` 的 direct 分支：`return handler(self.ctx, payload or {})` —— **不建作用域、不埋 span** |
| 9 | `_registry.py:423/430` | 同步路由非 direct → `transport.send(...)` → 命中第 8 条 |
| 10 | `_registry.py:449-455` | `notify()` 的 direct 分支**却**调了 `_scoped(...)` —— 与 `send` 不对称，这是漏改的痕迹 |
| 11 | `_lang.py:238/248/273/283` | 需求树每条 `call`/`send` 都是 `caller=scope.get("caller")` |
| 12 | `_engine.py:601/670/689/729` | `scope = {..., "caller": None}` —— 需求树从根上就是无身份 |
| 13 | `_serve.py:98` | 本机 IPC 入口固定 `caller="platform:api-server"`，**不校验 `internal`** |
| 14 | `config.default.yaml` | `server.token: ''` —— 空令牌时 IPC 完全不校验报文来源 |

一句话概括：**第 1 步的默认值 + 第 3 步的兜底 + 第 5 步的无条件放行 + 第 8 步的身份不切换，四处相乘，等于没授权。**

值得单独指出的是，`caller=None` 在设计注释里就被写成了合法口径（📖 `_registry.py:4`）：

> 跨模块调用只对需求开放（caller 为 None 或 "demand_engine"），模块自己不伸手；

而 `_registry.py:20-21` 又写明意图是"从'不传 caller 就放行'变成'身份可判定、必须登记'"。**意图是对的，实现停在了第 8 步**——身份从没在 callee 侧落地。

---

## 三、实测（真装配，全部可复跑）

### 3.1 Registry 级最小复现（`00_scope_probe.py`）🔴

```
用例1  a.outer(身份 a) 里 caller=None 调 b.inner
       b.inner 执行时 _SCOPE = a        ← 应该是 b，串成了调用方的身份
用例2  普通线程里 caller=None 调 b.inner
       _SCOPE = <空>                     ← 空身份
用例3  _implicit_caller() = platform:boot
用例4  caller='platform:http' 直调 b.inner → 未被拦截
```

### 3.2 真装配 A/B（`02_ab_probe.py`）🔴

同一个目标 `knowledge.overview`（tickets 台账里**没有**这个模块），同一段模块代码，只换入口：

| 组 | 链路 | 结果 | 含义 |
| --- | --- | --- | --- |
| **A** | `demand_engine.run`（HTTP 闸身份）→ 需求 `do` 树 → `tickets` 能力 → `caller=None` 调目标 | `{'ok': True, 'leak': True}` | **越界成功**：模块内部拿到了不属于它的能力 |
| **B** | 同一段代码，以 `tickets` 自身作用域进入 | `internal_call_unregistered`（403） | 台账拦得住——**前提是身份正确** |
| **C** | `caller='platform:demand_engine'` 直接点名业务路由 | 通过 | 平台身份是万能钥匙，任何人手写这个字符串即可 |
| **D** | 后台线程 `caller=None` | 通过 | 空身份兜底成 `platform:boot` |
| **F-A** | 现存未登记对 `artifacts → scope.resolve`，经需求链身份 | 授权层通过（`leak: True`） | 生产里 `artifacts/__init__.py:76/81/180` 这三处一直在越界跑 |
| **F-B** | 同一对，以 `artifacts` 自身身份进入 | `internal_call_unregistered` | 正确身份下它本该 403 |

> F-A 返回体里的 `bad_sco` 是 `scope.resolve` 自己的入参校验失败，**发生在授权之后**，与本次审计无关；关键是 `leak: True`——授权层已被越过。

### 3.3 借需求引擎洗白（`03_launder_probe.py`）🔴

`internal-calls.yaml` 给 `tickets` 授权的是 `clock/config/logs/ops/projects/store`，**没有 knowledge**：

```
H1  tickets 身份直调 knowledge.save          → internal_call_unregistered（403，台账生效）
H2  tickets 身份改走 demand_engine.run("knowledge-write")  → ok=True，calls=[knowledge.save, runtime.apply]
```

即：**任何模块只要绕一步 `demand_engine.run`，就能执行任意需求，包括落盘写**。原因是 `demand_engine` 被列进 `PLATFORM_UTILS`（`_registry.py:26`），而 `_authorize` 第 6 步对 `PLATFORM_UTILS` 里的目标一律放行（`:295`）。台账因此可被一步绕过。

### 3.4 量化口径（`04_facts.py`）🔴

| 指标 | 数值 |
| --- | --- |
| 全部 `api.call/acall/notify` 调用点 | 936（生产 541、测试 395） |
| 生产里 `caller=None` | 520 |
| 生产里完全省略 caller | 4 |
| **生产里无显式身份合计** | **524 / 541 = 96.9%** |
| 生产里显式写身份 | 17（其中 `demand_engine` 7、`platform:memory` 3、`platform:api-server` 2 …） |
| 无身份分布 | 路由层 `__init__.py` 455 处 / 内层 `private/` 69 处 |
| 注册路由 | 393 条，其中 `internal=True` 35 条 |
| 跨模块直调 | 423 处（含平台件自调） |
| **业务模块跨模块直调、台账未登记** | **3 处，全部是 `artifacts → scope.{resolve,rel,clean}`**（`artifacts/__init__.py:76/81/180`） |

另有 18 处是平台件之间的自调（`http→web.gate/auth.verify`、`react→library/projects`、`store→projects.workspace`、`tools→scope.args`、`demand_engine→trace` 等），不归 `internal-calls.yaml` 管，但同样在平台身份下无条件放行——它们属于"平台件本身缺乏边界"，是另一个问题（见 §6.8）。

那 3 处是**活着的越界**：在 `internal_call_mode=enforce` 下它们本该 403，能跑通只能说明执行身份不是 `module:artifacts`。反证——把它们放到正确身份下跑（F-B），立刻 403。

---

## 四、需求登记现在到底怎么做的

### 4.1 四种登记物

| 登记物 | 位置 | 回答的问题 |
| --- | --- | --- |
| 需求（一个 YAML = 一条业务） | `demand_engine/data/demands/*.yaml` | 这条业务由哪些能力按什么顺序组成、允许写哪些模块（`effects`） |
| 跨模块直调台账 | `api/data/internal-calls.yaml` | 业务模块 A 允许直调哪些模块（技术债清单，只减不增） |
| 平台入口准入表 | `api/data/platform-routes.yaml` | 哪些路由可以不经需求、由谁（http-gate / view / internal …）直接点名 |
| 层级声明 | `api/data/node-levels.yaml` | 能力属于 center 还是 node，证据文件在哪 |

### 4.2 静态闸链是闭合的，这点必须承认

L0 层有四道门禁看着它：`gate_deadcode`（孤儿路由）、`gate_levels`（层级/证据/需求挂接）、`gate_wiring`（表单→需求→入参贯通）、`gate_demand_lifecycle`（写需求必须声明 completion、异步必须有消费者）；再加一条运行时闸测试 `test_registered_routes_are_demand_bound_or_platform`（`test_core.py`）。

实测：🔴

```
python -m unittest ...CoreTest.test_registered_routes_are_demand_bound_or_platform \
                   ...CoreTest.test_privileged_routes_are_internal
Ran 2 tests in 4.903s — OK
```

静态口径复核：393 条注册路由中，341 条被需求 `do` 树（含聚合能力的内部路由）绑定，76 条在平台准入表，**漏网 0 条**（另有 2 条靠 `fn: {lit: ...}` 锁内回调与 `internal` 豁免，属正当）。

### 4.3 但登记只约束"有没有写下来"，不约束"能不能调"

三条实证：

1. **运行时从不读需求登记表**。`_authorize` 只认 `caller` 字符串前缀，从不查"这条路由是否属于正在执行的那条需求"。
2. **唯一真正生效的需求约束是 `effects` 落盘契约**（`demand_engine/private/_effects.py`）。它管"这条需求允许写哪些模块、哪些 kind"，`runtime.apply` 时校验，越界即拒。这是整套登记体系里唯一有牙齿的一环——**它只管写盘，不管调用**。
3. **登记口径本身偏松**：`tickets.bindrole` 这类纯函数只要在需求 YAML 任意位置出现一次字面量，就算"已登记"，即使它作为 API 对外可见、可被任何模块用 `caller=None` 摸到。

结论：**需求登记目前是"完备性证明"，不是"准入依据"。** 它回答"这个能力有没有主"，不回答"这次调用有没有权"。

### 4.4 顺带三个已失效的机制

| 机制 | 现状 |
| --- | --- |
| `internal=True`（35 条） | 只挡 HTTP；IPC 入口 `_serve.py:98` 不查，平台身份可直调。含 `tools.execute`、`exec.run`、`store.write`、`runtime.apply` |
| `server.token` | 默认 `''`（`config.default.yaml`），为空则 IPC 报文不校验来源 |
| `api.internal_call_mode=enforce` | 对"平台身份"链路完全不生效；只对入口模块恰好是业务模块时生效 |

`test_registry_edges.py:208` 甚至把 `_implicit_caller() == "platform:boot"` 断言成**正确行为**——不安全兜底被测试固化了。

---

## 五、根因

1. **执行身份与调用身份混为一谈**。`_SCOPE` 记录的是"谁把我叫起来的"，却被当成"我是谁"用于授权。正确语义应是：`_SCOPE` 在**每次**进入 handler 时切到该 handler 的 owner（与 `notify` 的 direct 分支一致），退出时恢复。
2. **平台身份是一个无结构的字符串前缀**。`platform:*` 无条件放行，使得任何能拼字符串的代码都能自封平台；而 `agent_common` 的每个模块（store/tools/react/runtime/demand_engine）都被隐式授予了这个身份。
3. **`caller=None` 被当成"合法默认值"**。默认值让 96.9% 的调用点无需表态，授权闸的执法对象因此永远是"猜出来的身份"。
4. **需求登记没有进入运行时的判定路径**。登记体系与授权体系是两套互不引用的东西，靠静态闸维持"看起来一致"。

---

## 六、修复方案

按"先堵死、再纠正、再收敛"三步，每步都能独立上线、独立回滚。

### P0（安全，必须一次做完，否则等于没做）

1. **`send`/`notify` 的身份切换对齐**
   `Registry.call/acall` 的同步 direct 分支与 `Transport.send` 的 direct 分支，统一改为进入 `_scoped(route, ...)`；`Transport.send` 需要拿到 route 对象（现在只传 handler，签名要改）。改完 `_SCOPE` 恒等于"正在执行的模块"。
2. **删掉 `platform:boot` 兜底**
   `_implicit_caller()` 在 `_SCOPE` 为空时**抛错**（`code=anonymous_caller`, 403），不再猜。装配期需要调用的一律显式 `caller="platform:boot"`，且 `platform:boot` 从"无条件放行"降级为"只放行 platform-routes 里 caller=boot 的条目"。
3. **`platform:*` 不再凭前缀放行**
   与 `platform:http` 合并成同一条路径：一律查 `platform-routes.yaml`，`tier` 决定能调什么；未登记 → 403 `platform_route_unregistered`。顺手删掉 `caller in ("demand_engine","boot")` 这条裸字符串后门（`:266`）。
4. **`demand_engine` 退出 `PLATFORM_UTILS`**
   业务模块调 `demand_engine.run` 必须显式登记在 `internal-calls.yaml`（默认只允许 `http-frontend` 与引擎自身），否则 H2 那条洗白路径依旧存在。
5. **IPC 边界补两道**
   `_serve.py` 校验目标路由的 `internal` 标记：非平台白名单一律拒；`server.token` 为空且监听非回环时启动失败（与 HTTP 的 `server.auth` 同口径）。

### P1（正确性，与 P0 同期或紧随）

6. **授权改用"执行身份 + 需求上下文"双要素**
   `_authorize` 签名加 `demand_id`：需求树里的调用，目标必须出现在该需求的 `do` 树（或其声明的 `effects` 允许的模块）内，否则 403 `route_not_in_demand`。这才是"登记即准入"。
7. **`caller` 参数去掉默认值**
   `call(name, payload, *, caller)` 改为强制关键字；`agent_common` 与业务模块分两套入口（`api.call_module` / `api.call_platform`），让"我要以什么身份调"成为必答题。524 处调用点用脚本批量补，不做手工。
8. **3 处未登记业务直调收口**
   `artifacts → scope.{resolve,rel,clean}`：要么进 `internal-calls.yaml` 带理由，要么把 `scope` 的三个纯函数下沉到 `PLATFORM_UTILS` 对应的平台件（它们本来就是纯路径计算）。同期单独评审 18 处平台件自调，给平台件之间也立一套边界，不要用"都是平台"当免检。
9. **`agent_test` 的无条件放行加范围**
   只允许测试模块调用 `agent_test` 自己的路由与平台纯函数，不允许借此调业务写能力。

### P2（结构，防止回潮）

10. **登记与运行时同源**
    `internal-calls.yaml` / `platform-routes.yaml` 由 `api` 模块在装配期编译成判定表（已有 `_internal_calls()` / `_platform_routes()`，只需让 `_authorize` 必须命中），并加一道门禁：`_authorize` 的每条放行分支必须在 `ARCHITECTURE.md` 有对应条目。
11. **把"身份"写进 trace 与报文**
    现在 trace span 的 `caller` 记的是 `route["module"]`（📖 `_registry.py:368-369`），不是授权身份——出事后无法从链路反查"当时凭的是谁的身份"。改为同时记 `auth_caller` 与 `exec_module`；`_wire.pack()` 现在只带 `trace`，跨机调用必须把 `caller` 一起过网（📖 `_wire.py:23-32`），否则分布式下身份只能在中心侧猜。

### 验收用例（按项目规则覆盖四类场景）

| 场景 | 用例 |
| --- | --- |
| 正常 | 需求树内调用本需求登记的路由 → 200；模块调自己 → 200；模块调台账已登记目标 → 200 |
| 异常 | ①模块调未登记目标 → 403 `internal_call_unregistered`（**从需求链进入也必须 403**，即本报告 F-B 变成唯一结果）；②`caller="platform:whatever"` 未登记 → 403；③空作用域 `caller=None` → 403 `anonymous_caller`；④模块借 `demand_engine.run` 洗白 → 403 |
| 并发 | 8 线程 × 200 次混合身份并发调用，`_SCOPE` 不串味（contextvars 每线程/每协程独立）；同一需求并发 20 次，授权判定无共享可变状态 |
| 服务中断与恢复 | 需求执行到第 2 步进程被 kill -9；重启后幂等台账不重跑（现有 `store.claim/settle` 已覆盖），且**恢复后的续跑仍带着原 demand 身份**，不降级成 `platform:boot` |
| 弹性部署 / 云化多节点 | ①节点侧 `role != control` 时 demand 身份不出中心；②IPC 走 tcp/unix/shm 三条通道，身份与 token 一同过网（现在 `_wire.pack` 只带 `trace`，需补 `caller`）；③跨机调用被拒时错误码可辨识（`remote_error` vs `unauthorized`），不能让节点静默降权 |

---

## 七、复现方式

```powershell
# 在仓库根执行；五个脚本互不依赖，可单跑
python docs/reports/caller-none-audit/00_scope_probe.py    # Registry 级最小复现，秒级
python docs/reports/caller-none-audit/02_ab_probe.py       # 真装配 A/B/F，约 10s
python docs/reports/caller-none-audit/03_launder_probe.py  # 借需求引擎洗白，约 10s
python docs/reports/caller-none-audit/01_scan_callers.py   # AST 全量调用点扫描，秒级
python docs/reports/caller-none-audit/04_facts.py          # 口径统计（含真装配路由清单），约 10s
```

脚本全部使用临时数据目录（`_fixtures.stage` + `tempfile`），跑完自清，不写仓库数据；`02` 会注册若干 `.__intrusion` 探针路由，只存在于该进程内。

> 在本仓（`feat` 分支）跑会看到 515/536 这类略小数，与报告的 520/541 差异来自两棵树相隔一天的 34 条缺陷修复补丁；**报告数字以 `hive-ai-run` @ `8a8f1bce` 为准**。

---

## 八、附：本次审计的边界

- 只审"谁允许调谁"这一条链路；业务正确性、落盘一致性、幂等语义不在范围内（`effects` 契约与 `store.claim` 已另行评审）。
- `E:\AI\crewai`、`E:\AI\tmp-probe`、`E:\AI\tools` 是外部参考、一次性探针与工具目录，不属本项目，未纳入审计。
- `E:\AI\hive-ai-data` 是运行数据根，`agent_common/trace` 下只有 2026-11-21 的 5207 条 span，`caller` 字段全部为模块名（非授权身份），无法据此反查历史越权；这也是 §6.11 建议把 `auth_caller` 写进 trace 的原因。
