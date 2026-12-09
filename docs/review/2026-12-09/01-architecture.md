# Hive AI 架构哲学自洽性与落地度评审（01-architecture）

- 评审对象：权威工作副本 `/home/user/Doubao/chats/38452724256755714/repo`（git master，HEAD `80b7b0e2`）
- 评审方式：只读分析 + 4 个轻量 AST/YAML 统计脚本（`artifacts/review/scripts/01..04`），**未跑全量测试/门禁、未启动系统**（基线另有人在跑，避 CPU 争用）。
- 证据标记：**🔴实测**＝本次亲手跑脚本/命令得到的数字或复现；**📖代码评审**＝读源码/文档得出，未运行时复现。
- 统计口径：产品代码 `ai_new/modules/{agent_common,agent}` 共 159 个 `.py`（不含 `data/`、`__pycache__`），`wc -l` 合计 **71,981 行**（🔴实测，与任务书"约 7.2 万行"一致）。

> 复现命令（均在仓库根或脚本目录执行，只读）：
> ```bash
> python3 artifacts/review/scripts/01_module_imports.py <repo>   # 跨模块 import
> python3 artifacts/review/scripts/02_demand_stats.py <repo>     # 需求层量化
> python3 artifacts/review/scripts/03_route_coverage.py <repo>    # 路由/写盘闸静态比对
> python3 artifacts/review/scripts/04_internal_calls.py <repo>    # 模块直调 vs 台账
> ```

---

## 一、结论摘要（10 条）

### 哲学自洽性

1. **🔴「业务在数据里」在"策略层"名不副实，只在"编排接线层"成立。** 需求语言被纲领设计成只有 `get/lit` 表达式与 `call/send` 语句、明确禁止分支/循环/运算符（`ARCHITECTURE.md:136-140`），谓词与状态迁移因此只能落回模块 Python；代码实测 tickets/sessions/timer/cloud/react 的路由处理器承载了守卫、阈值、状态机与多步序列（见第三节证据）。需求层中位仅 **2 步**、均值 **3.19 步**（🔴 `02_demand_stats.py`），主流是薄编排。
2. **🔴 纲领与实现已直接相反：需求语言偷偷长出了分支/循环。** `demand_engine/private/_lang.py:19-20,115-134` 已实现 `when`（条件块）、`foreach`（遍历块）、`append`（列表累积）；`agent_test/private/test_demands.py:308-325` 显式允许 `when/foreach`，只禁 `until/wait/retry/parallel/compensate/branch`。而 `ARCHITECTURE.md:139-140` 仍写"分支、遍历、循环、等待都在模块内部完成；出现 when/each/until/wait 直接判失败"。文档未随语言演进而更新。
3. **🟡 三条根规则之间存在结构性张力，但被"约定 + 台账 + 运行时闸"部分缝合。** 规则①"业务在数据里"与规则②"模块不决定要不要做"在后台/跨模块直调路径上被突破：`timer` 模块有 `start()` 后台循环（`agent/timer/__init__.py:42-48`），到期自行触发 `secretary.push`/`tickets.create`（`api/data/internal-calls.yaml:83-91`）；全仓 405 处隐式模块身份 `ctx.api.call`（🔴 `04_internal_calls.py`），`internal-calls.yaml:1` 自认"技术债，目标逐步迁回需求编排"。
4. **🟡 规则③"结构性的事情都能静态读出来"在 happy-path 成立，在 internal/动态/后台路径有盲区。** 装配图是静态 AST 可达分析（`boot/private/_graph.py:393-410`），但只跟顶层函数与 `_file.fn` 形态，嵌套 def/class/λ、`setattr`、动态路由名不识别（`_graph.py:16-18,32,383-390`）；路由绑定闸只看公开面（见第 6 条），internal 路由与手工台账不在同一闭合面内。

### 落地度

5. **🟢 模块间 Python import 零发生，独立复现。** 159 个运行时产品 `.py`，AST 扫描跨模块 import 违规 **0**（🔴 `01_module_imports.py`）；`TYPE_CHECKING` 导入因 `ast.walk` 不看条件分支也被覆盖；唯一动态兄弟导入是组合根 `boot` 加载器（`boot/private/_boot.py:88,201`，装配期豁免）。plat 平台设施按 `test_architecture.py:151-168` 豁免。
6. **🔴 两个被 ARCHITECTURE 点名的运行时闸存在"结构性空转/漏检"。**
   - `test_write_routes_are_governed`（`test_core.py:330-347`）用 `self.ctx.api.routes()` 取注册集，而 `routes()` 过滤 `internal=True`（`api/private/_registry.py:121-123`）；写集合 10 条中 7 条 `store.*` 全部 internal（`store.write/write_text/write_bytes/append_text/remove/remove_dir` 6 条被 `test_core.py:316-323` 显式断言，`store.archive` 经 `store/private/_panel.py:877-891,924-925` 的 `_HTTP_INTERNAL` 集合标记），另 3 个名字 `config.set`、`demand_engine.enable/disable` 在注册表中不存在（真名 `config.set_value` 见 `config/private/_loader.py:46`；demand_engine 无 enable/disable 路由，`demand_engine/__init__.py:355-375` 只有 run/batch/resolve/list 等）。故 `write_routes & routes()` **恒为空集**，该闸对它名义上管辖的 internal 写路由结构上无法失败。
   - `test_registered_routes_are_demand_bound_or_platform`（`test_core.py:293-306`）同样只查公开面；全契约 391 条路由中唯一未被"需求∪平台∪能力传递"覆盖的是 internal 自调路由 `sessions.archive_search`（`sessions/__init__.py:290` 注册、`:70` 自调），公开面 stray=0（🔴 `03_route_coverage.py`）。
7. **🟢 需求契约与双向用例绑定落地扎实。** 204 条需求 **0 条缺 `expect`**（🔴 `02_demand_stats.py`）；`checks.yaml` 用 `covers_all: true`（`agent_test/data/checks.yaml:33`）+ `test_architecture.py:430-447` 做需求↔用例双向闭合；需求调用的路由在运行时注册表真实存在（`test_core.py:224-237`）。
8. **🟡 "模块无特权"在请求路径成立、在后台/直调路径靠台账与 enforce 兜底。** `ctx.log/ctx.bus` 运行时不存在（`test_core.py:197-201`）且有静态子串闸（`test_architecture.py:201-210`）；默认配置 `api.internal_call_mode: enforce`、`contract_mode: enforce`（`config/data/config.default.yaml:36-37`，🔴实测）。但显式 `caller=` 参数被注册表直接信任（`_registry.py:253-254,268`），模块可自报 `demand_engine`/`platform:*` 绕过模块台账；静态脚本另发现 8 处隐式直调未落在 self/PLATFORM_UTILS/台账内（见第四节，🔴实测静态候选，未运行时复现）。

### 文档漂移

9. **🔴 可数声明多处过时（详见第二节表）。** 最严重：ARCHITECTURE §六模块职责表只列 common 14 / agent 9，磁盘实为 **23 / 19**；`docs/repo-overview.md:9` 写"21 个模块"并列 21 个名字，实际 **23**（漏 `memory`、`scope`）；ARCHITECTURE §八列 6 组+agent-bench，`checks.yaml` 实有 **22 个启用组**；ARCHITECTURE §三称启动模块是"http、tickets"，实际 **7 个**（api/http/runtime/tools/health/sessions/timer），tickets 反而没有 `start`；ARCHITECTURE §一"根目录只有两个脚本"与 `scripts/`（70+ 文件）、`docs/`、`.github/` 及门禁白名单（`test_architecture.py:470-481`）不符。
10. **🟡 数据布局与能力豁免清单漂移。** ARCHITECTURE §七（`ARCHITECTURE.md:249`）写工单在 `tickets/data/tickets/<id>/ticket.yaml`，实际主布局是 `tickets/data/projects/<project>/tickets/<id>/`（与 `docs/repo-overview.md:29` 一致）；§六"五个 stdlib 能力 + 三个装配例外"（`ARCHITECTURE.md:181-190`）与 `capability-routes.yaml` 实际豁免 `stdlib_io` 8 个模块（store/net/host/http/exec/archive/cloud/plat）、`clock_codec` 14 个模块不一致；`api/data/` 还多出 `api.yaml`、`capability-routes.yaml`、`implicit-defaults.yaml`、`node-levels.yaml` 未进 ARCHITECTURE 数据布局（`ARCHITECTURE.md:244`）。

---

## 二、逐条铁律核验表

> 判定：🟢 实测闭合 / 🟡 部分闭合或有盲区 / 🔴 声明与实现冲突或闸空转。"强制手段"列给出可复现位置。

| # | 声明（出处） | 强制手段（file:line） | 实测结果 | 判定 |
|---|---|---|---|---|
| 1 | 模块之间不 import，运行时唯一通道 `ctx.api.call`（`ARCHITECTURE.md:40`） | AST 闸 `test_architecture.py:153-177`（Import/ImportFrom，解析相对级，仅放行自身包与 `plat`）；独立脚本 `01_module_imports.py` | 159 文件 **0 违规**；TYPE_CHECKING 被 ast.walk 覆盖；唯一动态导入为 boot 加载器 `_boot.py:88,201`（组合根豁免）。**盲区**：闸不查 `importlib.import_module("ai_new.modules.x")` 字符串动态导入（当前产品代码无此用法，仅 boot/host/archive 用 find_spec 找第三方/可选探针） | 🟢（静态 import 边界达成；动态导入形式未被闸覆盖） |
| 2 | 调用方身份由注册表判定；模块只能调自己或 `internal-calls.yaml` 登记目标；`enforce` 下未登记即拒（`ARCHITECTURE.md:41-43`） | 运行时授权 `api/private/_registry.py:251-290`；台账 `api/data/internal-calls.yaml`（16 caller）；默认 `enforce` `config.default.yaml:37`；运行时反例测试 `test_core.py:145-166` | 隐式 caller 经 contextvar 补身份（`_registry.py:196-204,346-363`），enforce 分支 `:281-284` 存在。**缺口**：①显式 `caller=` 直接入参，`demand_engine/boot/platform:*` 无条件放行（`:253-254,268`），未与 contextvar/通道来源绑定，可自报身份；②`PLATFORM_UTILS` 15 个平台件对所有模块免台账（`:26-28,277-278`）；③脚本 `04` 静态发现 8 处隐式直调不在 self/PLATFORM_UTILS/台账（见第四节），未运行时复现 | 🟡（机制存在且默认 enforce，但身份可伪造、台账有漂移） |
| 3 | 注册表只允许三分类：需求编排/平台入口/模块私有（不注册），"不许有第四类"（`ARCHITECTURE.md:51-69`） | 运行时闸 `test_core.py:293-306`；平台清单 `platform-routes.yaml`（75 条）；契约 `*/data/api.yaml`（40 文件 391 键） | 公开面 stray=0（🔴 `03`）。但存在事实第四类：**`internal=True` 注册路由**（如 `sessions.archive_search` `sessions/__init__.py:290`、`store.write`、`runtime.apply`、`tools.execute`、`tickets.send`），且 `platform-routes.yaml` 含 `internal/capability/projects-capability` 档（如 `:82-102,136-141`），它们是"注册但仅进程内/能力层"，与"模块私有不注册"的第三类措辞冲突；`sessions.archive_search` 仅被同模块 `:70` 自调却仍注册 | 🟡（公开面三分类闭合；internal 面是未成文第四类） |
| 4 | 注册路由 ∈ 需求 do 树 ∪ 平台清单，多出一条即红（`ARCHITECTURE.md:66-67`） | `test_core.py:293-306`；需求目标解析 `demand_engine/private/_lang.py:74-87`；能力传递 `test_core.py:51-80` | 闸用 `routes()`（**过滤 internal**，`_registry.py:121-123`），只覆盖公开路由；全契约 391 条静态比对仅 `sessions.archive_search`（internal）未覆盖，公开面 0 stray（🔴 `03`）。internal 注册路由不受该闸约束 | 🟡（公开面闭合，internal 面漏检） |
| 5 | 写盘是业务动作，`test_write_routes_are_governed` 闭合：写能力 ∈ 需求 ∪ 平台（`ARCHITECTURE.md:71-81`） | `test_core.py:330-347`；写路由特权断言 `test_core.py:316-323`；store internal 标记 `store/private/_panel.py:877-891,924-925`；模块侧不直接调 `ctx.storage.write*`（🔴 grep `agent/` 0 命中），写盘经 `store.*` 路由/`runtime.apply` | **闸结构空转**：`registered` 来自 `routes()`（排除 internal），写集合 7 条 `store.*` 全 internal（6 条被特权断言、archive 经 `_HTTP_INTERNAL`），另 3 个名字不存在，`write_routes & routes()` 恒为空；集合内 `config.set`、`demand_engine.enable/disable` 为过期名（真名 `config.set_value`、无 enable/disable 路由）。实际写盘治理靠"internal + HTTP 拒 + 需求/能力台账"，但点名的闸本身不能对 internal 写路由失败 | 🔴（闸名存实亡，且含过期路由名） |
| 6 | 模块无特权：不写日志、不发通知、不决定"要不要做"（`ARCHITECTURE.md:6,48-49`） | 静态子串闸 `test_architecture.py:201-210`（`ctx.log`/`ctx.bus`）；运行时 `test_core.py:197-201`（ctx 无 log/bus）；hook 点机制 `hooks` 模块 + `_graph.py:150-251` | `ctx.log/ctx.bus` 确实不存在（🟢）。但"不发通知/不决策"无独立机械闸：①后台 `start()` 循环可自行触发业务（`timer/__init__.py:42-48` → `timer.tick` 平台路由 `platform-routes.yaml:28-30`，到期调 `secretary.push`/`tickets.create`，台账 `internal-calls.yaml:83-91`）；②模块经 `ctx.api.call` 跨模块直调 405 处（🔴 `04`）；③通知类动作（`tickets.send`、`secretary.push`）以 internal 路由存在并被模块调用。"不决定"在请求路径靠需求引擎，在后台/直调路径靠约定+台账 | 🟡（日志面硬闭合；通知/决策面是约定与台账，非结构禁止） |
| 7 | setup 扫描器读"真正执行的代码"，谁写 `ctx.X` 即提供方，据此建 DAG（`ARCHITECTURE.md:85-89`） | AST 扫描 `boot/private/_graph.py:35-147`；可达分析 `:393-410`；ctx 面提取 `:428-449`；assembly 测试 `test_boot_graph.py:50-54,111` | 是**静态 AST + 约定**，非真实执行。顶层 `if` 两分支都被遍历（`_exec_nodes` `:383-390` 不判条件），故条件分支**不能隐藏** ctx 写（过度近似，安全方向）；但嵌套 `def/class/λ` 体被整段跳过（`:32`）、`setattr(ctx,...)` 与动态路由名不识别（`:16-18,460-474`），这些位置的装配关系会漏。DAG 无环/覆盖/顺序由 `test_boot_graph.py:50-54` 断言 | 🟡（主路径可信；"真正执行"措辞过强，存在约定盲区） |
| 8 | 需求语言只有 get/lit、call/send；无 let/fail/运算符/分支/循环；when/each/until/wait 静态判失败（`ARCHITECTURE.md:136-140`） | 解释器 `demand_engine/private/_lang.py`；静态闸 `test_demands.py:308-346`；装配递归闸 `_graph.py:312-343` + `test_boot_graph.py:111` | **文档与实现冲突**：`_lang.py:19-20,115-134` 已实现 `when/foreach/append` 并真实执行；`test_demands.py:309-325` 显式允许 `when/foreach`，仅禁 `until/wait/retry/parallel/compensate/branch`；`_graph.py:322-335` 递归接受 when/foreach。运算符仍禁（`_lang.py:50-56`，`test_demands.py:336-346`）。实测 204 条中 when 2 条、foreach 3 条、append 2 条（🔴 `02`）。注意 `test_demands.py:316` 只扫**顶层** do，嵌套体的禁用词由 `_graph._check_stmt` 递归兜底（assembly warnings 断言为空 `test_boot_graph.py:111`） | 🔴（纲领旧表述失效；新控制流已落地但未回写文档） |
| 9 | 每条需求必带 expect（given/calls/payload/promise），需求↔用例双向闭合（`ARCHITECTURE.md:156-175`） | `test_demands.py:275-306,385-393`；双向绑定 `test_architecture.py:430-447`；`checks.yaml:33 covers_all` | 204 条 **0 缺 expect**（🔴 `02`）；`covers_all` 把全部需求计入 claimed，`test_architecture.py:444-447` 双向断言无孤儿/无幽灵用例；`expect.calls` 必须在 do 树（`test_demands.py:385-393`） | 🟢 |
| 10 | stdlib IO 收编到 store/net/host/clock/http；`test_modules_touch_no_stdlib_io_directly` 钉住（`ARCHITECTURE.md:177-194`） | 前缀扫描 `test_architecture.py:212-241`；豁免台账 `api/data/capability-routes.yaml`（`stdlib_io` 8 模块、`clock_codec` 14 模块）；bootstrap 例外 boot/api/config | 闸存在且当前产品代码无违规（🔴 脚本侧 grep 与读码一致）。**盲区**：按行 `startswith` 前缀匹配，`from os import path`、`from socket import AF_INET`、`from subprocess import Popen` 等形态不命中（banned 表只有 `import os`/`import socket`/`import subprocess`，`test_architecture.py:223-226`）；`getattr(builtins,"open")` 亦可绕。豁免面实际为 8+14 模块，超出文档"5 能力+3 装配例外"的列举 | 🟡（现状干净，但扫描非 AST、可被导入形态绕过；豁免清单文档不全） |
| 11 | 四种通信通道 direct/unix/tcp/shm，共用报文协议，unix 权限 0600（`ARCHITECTURE.md:93-111`） | `api/private/_transport.py:54-108,132-165`；`api/private/_wire.py:3,18,28`；unix 服务端 `api/private/_serve.py:118 os.chmod(path,0o600)` | 四通道均实现（🔴 读码）；协议帧 `struct "!ii"`（length,seq）+ `{"v":VERSION,...}`（`_wire.py:18,28`），长度前缀 4 字节；unix 服务端 chmod 0600（`_serve.py:118`）；无 deploy.yaml 时全 direct（`_transport.py:71`） | 🟢（文档"4 字节长度前缀"未提 seq 字段，属措辞简化，非错误） |
| 12 | 数据跟着模块走，只用 `ctx.storage.own(__file__)`，无公共 data 桶（`ARCHITECTURE.md:237-270`） | 旧全局接口禁用 `test_architecture.py:449-463`；`own()` 由 storage 提供 | 旧接口（`data_dir/json_read/paths.data` 等）被静态子串禁；业务模块无直接 `ctx.storage.write*`（🔴 grep 0 命中）。数据目录按模块分布（`ARCHITECTURE.md:242-260` 与磁盘基本对应，但 tickets 路径见漂移 #10） | 🟢（机制成立；个别路径文档过时） |
| 13 | 根目录只有两个脚本，无 kernel/tools/data/web 等第三特殊目录（`ARCHITECTURE.md:25-26`） | 根目录白名单闸 `test_architecture.py:465-485` | 闸自身 allowlist 显式放行 `scripts/`、`docs/`、`.github/`、5 个 md、日志/certs 等（`:470-481`）；磁盘根确有 `scripts/`（70+ 文件）、`docs/`、`.github/`、6 份 md。"只有两个脚本"字面不成立，真实契约是"两个入口脚本 + 白名单目录" | 🔴（文档措辞与门禁白名单/磁盘不符） |
| 14 | 验收清单 6 组（structure/assembly/language/transport/behaviour/demands）+ CI agent-bench（`ARCHITECTURE.md:285-305`） | `agent_test/data/checks.yaml`（273 行） | 实有 **22 个 enabled 顶层组**：6 个核心组之外还有 isolation、diff-coverage、react-mechanisms、role-gates、secretary、timer、cloud、nodes、skill-decompose、sandbox、archive、boundaries、http-gate、session-contract、ticket-freeze、agent-bench（🔴 读 checks.yaml）。§八未枚举后 15 组 | 🔴（清单严重不全，易误导"验收只有 6 组"） |

---

## 三、自洽性张力分析

### 3.1 核心矛盾：「业务在数据里」 vs 需求语言无分支/循环/运算符

**纲领的原始设计**（`ARCHITECTURE.md:136-140`）：

- 表达式只有 `get`/`lit`；语句只有 `call`/`send`；"没有 let/fail/运算符/分支/循环"；
- "路径拼接、命名、比较、遍历全部下沉模块纯函数"；"需求树只允许顺序执行：分支、遍历、循环、等待都在模块功能函数内部完成"。

**矛盾的结构性后果**：若数据语言无法表达"如果状态=X 则拒绝/迁移/重试"这类策略，策略就必须写进模块 Python。实测正是如此——

- **工单守卫与多步序列在模块处理器**：`agent/tickets/__init__.py:42-53` 的 `tickets.close/create/freeze/unfreeze` 路由 docstring 直接写明"守卫→落盘→通知/停在途"；`:136` 多项目定位拒绝、`:198` 结单/归档只读守卫、`:291` 冻结守卫、`:410-412` 幂等 in-flight/abandoned 返回 409。
- **会话并发闸门在模块**：`agent/sessions/__init__.py:505,531` 建会话幂等互斥闸（"同工单同岗同类型并发只放一个"）；`sessions/private/_run_pure.py:745` `active_same_role` 同岗在途复用、`:580` 续跑并发上限。
- **定时调度策略在模块纯函数**：`agent/timer/private/_pure.py:129-134` `due_select` 用 `max_catchup` 截断到期槽位；`:242-254` `budget_step` 连续闲置超阈值自动暂停；`timer/__init__.py:42-48` `start()` 后台 `while True` 循环按 `tick_interval_s` 扫描并补触发。
- **云端同步冲突/删除策略在模块**：`agent/cloud/private/_pure.py:155-159` 冲突策略枚举校验（record/skip/overwrite）；`:201-231` 三方差分、远端外部改动记冲突、删除需显式 prune。
- **ReAct 步数上限在模块**：`agent_common/react/__init__.py:497-505` 解析并 cap `max_steps`；`react/private/_pure.py` 多处 `break`（`:348,386,424,476,666`）。

**需求层实际是"薄编排"**（🔴 `02_demand_stats.py`，204 条）：

- 递归语句数均值 **3.19**、中位 **2**、最小 0（视图声明）、最大 53（`session-run.yaml`）；仅 646 个 call + 2 个 send。
- 按名调用 `callable` **171** 条，挂点 `on` 仅 **3** 条（`secretary-autoflush`、`session-finished`、`web-chat-reply`），视图声明 30 条——事件驱动的"模块 emit→引擎 dispatch"在数量上是次要模式，主流是按名编排。
- 调用目标高度集中在基础设施/编排原语：`store.read` 96、`runtime.apply` 54、`config.get` 44、`demand_engine.run` 38（嵌套需求）、`clock.now` 17、`store.id` 14、`store.write` 14。
- 控制流刚被引入但使用面很窄：`when` 2 条、`foreach` 3 条、`append` 2 条；`required` 16、`optional` 5（失败语义）。

**结论**："业务在数据里"准确的含义应收敛为 **"编排顺序与接线在数据里（do 树），策略谓词、状态迁移、阈值与并发控制在模块 Python 纯函数/处理器里"**。系统在实现上已经用两种方式缓解矛盾：①给需求语言补了 `when/foreach/append`（`_lang.py:115-134`），把显式控制流搬回数据；②把判定做成模块纯函数、需求只 `get` 其布尔结果（运算符仍禁，`_lang.py:50-56`）。但 ARCHITECTURE 仍停留在"纯顺序、无分支"的旧契约，导致**文档哲学与代码语言双重失真**：一边宣称数据层无分支，一边引擎已支持分支；一边宣称业务在数据里，一边核心策略仍在模块。

### 3.2 规则②「模块没有特权」 vs 后台循环与跨模块直调

- 请求路径上，模块不直接写日志（`ctx.log` 不存在）、写盘走 `store.*`/`runtime.apply`，"不决定要不要做"由需求引擎编排保证。
- 但**后台/定时路径**有模块自治：`timer.start` 起常驻线程（`timer/__init__.py:42-48`），`timer.tick` 作为平台 internal 路由被后台循环调用（`platform-routes.yaml:28-30`），到期槽位的"触发谁、补多少"由 `timer` 模块纯函数 + 需求 `timer-tick` 的 `foreach` 共同决定。
- **跨模块直调**普遍存在：`internal-calls.yaml` 登记 16 个 caller，含双向耦合 `tickets→projects` 与 `projects→tickets`（`internal-calls.yaml:59-82`）、`timer→secretary/tickets`（`:83-91`）、`tools→library/projects`（`:97-105`）；台账注释自陈"技术债：目标是逐步迁回需求编排"（`:1`）。脚本 `04` 在 405 处隐式调用中静态发现 8 处未落在 self/PLATFORM_UTILS/台账（见 4.3）。
- 因此"模块没有特权"是**请求编排面的强约束**，不是全系统的结构不变量；后台线程与模块间直调保留了模块自主性，靠身份台账 + enforce + 评审兜底。

### 3.3 规则③「静态可读」 vs 扫描器约定盲区与手工台账

- 装配顺序、hook 接线、需求 do 树、平台/台账清单均可静态读出，且 assembly/demands 闸会断言（`test_boot_graph.py:50-54,111,118,126`）。
- 但：①`_graph.py` 只覆盖顶层 setup 可达的 `_file.fn`/裸函数形态，嵌套函数/类/λ/动态路由名不可见（`_graph.py:16-18,32`）；②`internal-calls.yaml` 是手工维护台账，脚本 `04` 已发现漂移候选；③路由绑定闸只覆盖公开面，internal 路由与平台 `internal` 档不在同一闭合面。故"结构性的事情都能静态读出来"应限定为"声明式接线（需求/平台/台账/装配图主路径）可静态读"，而非"所有运行时调用与后台行为都可静态还原"。

### 3.4 文档内部张力：technical-principles §2 vs ARCHITECTURE §五

`docs/technical-principles.md:15` 写"编排层只负责按需求顺序调用能力，**决定状态迁移与落盘时机**"；而 `ARCHITECTURE.md:139` 写"分支、遍历、循环、等待都在模块功能函数内部完成"，且实测状态迁移（工单冻结/结单、会话并发、定时暂停）在模块处理器。两份纲领对"谁决定状态迁移"口径不一致：技术原理把它判给编排层（需求），架构契约与代码把它判给模块。建议统一为"需求声明编排与 effect 归属，模块纯函数产出状态迁移候选/守卫，`runtime.apply` 统一落盘"。

---

## 四、落地度量化

### 4.1 静态可读性 / 边界达成率（🔴 本次脚本实测）

| 指标 | 数值 | 来源 |
|---|---|---|
| 运行时产品 `.py` 文件 / 行数 | 159 文件 / 71,981 行 | `01` 扫描 + `wc -l` |
| 跨模块 Python import 违规 | **0 / 159 文件**（plat 豁免、boot 加载器除外） | `01_module_imports.py` |
| 需求文件数 | **204**（与 `ARCHITECTURE.md:116` 一致） | `02_demand_stats.py` |
| 缺 `expect` 的需求 | **0 / 204** | `02` |
| 需求递归语句数 均值/中位/最大 | 3.19 / 2 / 53（`session-run`） | `02` |
| 挂点需求 / callable / 视图 | 3 / 171 / 30（类别有交叠） | `02` |
| when / foreach / append 使用需求数 | 2 / 3 / 2 | `02` |
| 需求 call/send 目标 distinct 路由 | 252 | `02` |
| 契约路由总数（40 个 `api.yaml` 键并集） | 391 | `03_route_coverage.py` |
| 需求直接目标（含 `fn:` 回调）/ 平台清单 / 能力传递 | 253 / 75 / 125 | `03` |
| 公开面注册路由 stray | **0** | `03` |
| 全契约未覆盖（仅 internal 自调 `sessions.archive_search`） | 1 | `03` |
| 隐式模块身份 `ctx.api.call` 总数 | 405 | `04_internal_calls.py` |
| 静态未登记直调候选 | 8（见 4.3） | `04` |
| 测试文件（全仓 `test_*.py`） | 118（modules 内 116 + 仓根 `test_start.py` + `scripts/test_render_lane.py`） | `find` 实测 |
| `checks.yaml` 启用检查组 | 22（ARCHITECTURE §八仅列 6+agent-bench） | 读 `checks.yaml` |
| 通信通道 | 4（direct/unix/tcp/shm），unix 0600 | `_transport.py`/`_serve.py:118` |
| 模块数 agent_common / agent / agent_test | 23 / 19 / 1（装配装载 22+19=41，`test_core.py:187-195`） | `ls` + `test_core.py` |

### 4.2 路由需求绑定率（口径说明）

- **公开面（运行时闸实际口径）**：`routes()` 过滤 internal 后，注册路由 ∈ 需求 do 树 ∪ 平台清单 ∪ 能力传递，静态比对 **0 stray**（🔴 `03`）。
- **全契约面**：391 条契约路由中 390 条被覆盖，唯一残余 `sessions.archive_search` 是 `internal=True` 且仅同模块自调（`sessions/__init__.py:290,70`）。
- **写盘管辖**：7 条 `store.*` 写路由全部 internal 并对 HTTP 关闭（6 条见 `test_core.py:316-323`，`store.archive` 见 `store/private/_panel.py:877-891`），业务模块代码不直接调 `ctx.storage.write*`（🔴 grep 0 命中）；但点名的 `test_write_routes_are_governed` 因 `routes()` 过滤 internal + 3 个过期/不存在路由名而**结构空转**（见摘要第 6 条），不能作为"写盘已被该闸闭合"的证据。

### 4.3 模块直调台账漂移候选（🔴 静态脚本 `04`，未启动运行时复现）

脚本按 `_registry._authorize` 的 module 分支（self / `PLATFORM_UTILS` / `internal-calls.yaml`）静态比对，发现 8 处隐式 `caller=None` 调用未登记：

| caller | 目标路由 | 位置 |
|---|---|---|
| artifacts | `scope.resolve` | `agent/artifacts/__init__.py:76` |
| artifacts | `scope.clean` | `agent/artifacts/__init__.py:81` |
| artifacts | `scope.rel` | `agent/artifacts/__init__.py:180` |
| artifacts | `tickets.record_path` | `agent/artifacts/__init__.py:93,161` |
| artifacts | `projects.workspace` | `agent/artifacts/__init__.py:221` |
| secretary | `timer.list` | `agent/secretary/__init__.py:414`（外层 `try/except` 吞异常，`:413-418`） |
| timer | `sessions.read` | `agent/timer/__init__.py:496` |

> 说明：`scope` 属 agent_common 但**不在** `PLATFORM_UTILS`（`_registry.py:26-28`），`platform-routes.yaml` 的 `internal` 档只参与 `platform:http` 授权（`_registry.py:256-267`），不授权 module 身份。这些调用在 `enforce` 下是否实际触发拒绝，取决于测试是否覆盖对应路径（本次按要求未启动系统/测试）；其中 `secretary→timer.list` 被 `try/except` 兜底，即使 enforce 拒绝也会表现为"timer 不可用"的静默降级，建议运行时基线确认。脚本仅作线索，不替代运行时结论。

### 4.4 需求语言表达力边界

- **已放开**：`when`（真值条件块）、`foreach`（列表遍历）、`append`（累积）、`required/optional`（失败语义）、嵌套需求 `demand_engine.run`（38 处）。
- **仍禁止**：比较/逻辑/集合/度量/字符串拼装运算符（`_lang.py:50-56`，`test_demands.py:336-346`）；`until/wait/retry/parallel/compensate/branch`（`test_demands.py:313`）。
- **后果**：`when` 的条件只能是 `get` 路径真值或 `lit`，真正的比较/阈值/状态判定由模块纯函数算好后以数据传入；需求层可做"分支编排"，不可做"策略计算"。这正是 3.1 矛盾的制度化落点。

### 4.5 哲学承诺 vs 实际偏差清单

1. 「业务在数据里」→ 实际为"编排接线在数据里，策略/状态迁移在模块 Python"（3.1）。
2. 「需求语言无分支/循环，when 判失败」→ 已实现 `when/foreach/append` 且测试放行（`_lang.py`、`test_demands.py:308-325`）。
3. 「注册表三分类、不许第四类」→ 存在 internal 注册路由 + 平台 internal/capability 档（3.3/表 #3）。
4. 「写盘闸闭合」→ 点名闸结构空转且含过期路由名（表 #5）。
5. 「模块不决定要不要做」→ 后台 start 循环与 405 处模块直调保留自治（3.2）。
6. 「身份由注册表判定」→ 显式 `caller=` 可自报可信身份（`_registry.py:253-254,268`）。
7. 「结构性能静态读出」→ 扫描器对嵌套/动态形态有盲区，台账手工维护且有漂移候选（3.3/4.3）。
8. 「根目录只有两个脚本」→ 白名单化的多目录/多文档（表 #13）。
9. 「§六模块职责表 / §八验收清单 / §三启动模块 / §七工单路径」→ 多处可数声明过时（摘要 #9、表 #14）。
10. 「五个 stdlib 能力 + 三个装配例外」→ 豁免台账实际 8+14 模块（表 #10）。

---

## 五、建议（按优先级）

### P0（门禁真实性 / 契约冲突，应先修）

1. **修复 `test_write_routes_are_governed` 空转**：改用全量注册表 `self.ctx.api._routes`（而非过滤 internal 的 `routes()`）求交；把过期名 `config.set`→`config.set_value`、`demand_engine.enable/disable`→实际启停入口（当前无此路由，若计划提供应先注册并补契约）对齐；为该闸补"反例自测"（故意注册一条未管辖写路由必须变红），落实 `technical-principles.md:89`"门禁必须能真失败"。
2. **让 ARCHITECTURE.md 与需求语言现状对齐**：改写 `ARCHITECTURE.md:136-140`——明确表达式仍仅 get/lit、运算符仍禁，但语句已支持 `call/send/when/foreach/append`，`until/wait/retry/parallel` 仍下沉；同步 `test_demands.py:308` 过时测试名 `sequential_only` 与 docstring。
3. **补全 internal 路由的管辖闭合**：把 `internal=True` 路由纳入"需求 ∪ 平台 ∪ 能力台账"的静态/运行时闸（当前 `routes()` 过滤导致漏检），或在 ARCHITECTURE 正式承认第四类"进程内注册路由（internal）"并定义其登记/审计方式，消除"三分类不许第四类"与现实的冲突。

### P1（强制手段加固 / 台账漂移）

4. **清理 `internal-calls.yaml` 漂移**：对脚本 `04` 的 8 个候选逐一核实——该登记的补台账（artifacts→scope/tickets/projects、secretary→timer、timer→sessions），该改需求编排的迁移；移除 `secretary/__init__.py:413-418` 对 enforce 异常的宽泛 `try/except` 静默降级，改为显式 `timer_unavailable` 并补测试，避免台账缺失被异常兜底掩盖。
5. **调用方身份防伪造**：模块内调用应忽略/校验外部传入的 `caller`，可信身份只由 contextvar 作用域（`_SCOPE`）与通道来源（HTTP 边界 `platform:http`、引擎 `demand_engine`）派生；对显式 `caller="demand_engine"/"platform:*"` 增加来源绑定或审计，落实 `ARCHITECTURE.md:41`"身份由注册表判定"。
6. **setup 扫描器盲区显式化**：对嵌套 def/class/λ 内的 `ctx.X=`、`setattr(ctx,...)`、非常量路由名给出 warning 或在 `ARCHITECTURE.md:85-86` 明确"仅覆盖顶层 setup 可达的 `_file.fn` 调用形态"；避免"读真正执行的代码"被误读为运行时事实。
7. **静态 IO 闸升级为 AST**：`test_architecture.py:212-241` 当前按行 `startswith`，可被 `from os import path`/`from socket import AF_INET` 绕过；改为 AST Import/ImportFrom 判定（与 import 闸一致），并让 `capability-routes.yaml` 豁免清单与 ARCHITECTURE §六"五能力+三例外"一一对应、文档同步。

### P2（文档一致性 / 哲学口径）

8. **批量刷新可数声明**（可写脚本校验，避免再漂移）：
   - `ARCHITECTURE.md` §六模块表补全 common 23（补 clock/exec/archive/graph/memory/plat/runtime/scope/trace）、agent 19（补 asr/auth/cloud/decompose/logs/nodes/sandbox/secretary/timer/todos）；
   - `docs/repo-overview.md:9` "21 个"改 23 并补 `memory`、`scope`（其列举的 21 个名字均存在）；
   - `ARCHITECTURE.md` §八补全 checks.yaml 的 22 个组（或注明"6 个核心组 + 16 个专项/e2e 组，清单以 checks.yaml 为准"）；
   - `ARCHITECTURE.md:87` 启动模块改为实际 7 个（api/http/runtime/tools/health/sessions/timer），删除"http、tickets"；
   - `ARCHITECTURE.md:25-26` "根目录只有两个脚本"改为"两个入口脚本 + 白名单目录（scripts/docs/.github 等）"；
   - 工单数据路径统一为 `tickets/data/projects/<project>/tickets/<id>/`（`ARCHITECTURE.md:249` 与 `repo-overview.md:29` 对齐），并补 `api/data/` 四个未列文件；
   - `ARCHITECTURE.md:104` 协议帧补注 `!ii`（length,seq）。
9. **统一"业务在数据里"的哲学表述**：在 ARCHITECTURE §五与 `docs/technical-principles.md:15` 之间统一口径——需求层承载"编排顺序 + effect 归属 + 显式分支/遍历"，模块纯函数承载"谓词计算/状态迁移候选/阈值"，`runtime.apply` 统一落盘；并说明 204 条中仅 3 条挂点、171 条按名调用，事件驱动是补充模式而非主流。
10. **补 hook 事件驱动占比与后台自治的文档说明**：明确 `start()` 后台循环（timer/sessions/health 等 7 个模块）属于"启动阶段产生外部效果"的合法例外（`ARCHITECTURE.md:88-89` 已述两段生命周期，但未列全模块），并说明后台触发与模块直调的台账边界，避免"模块不决定要不要做"被理解为全系统无后台自治。

---

## 附：复现脚本

- `artifacts/review/scripts/01_module_imports.py`：AST 跨模块 import + 动态导入扫描。
- `artifacts/review/scripts/02_demand_stats.py`：需求条数/步数/目标分布/控制流使用。
- `artifacts/review/scripts/03_route_coverage.py`：契约路由 vs 需求/平台/能力台账 + 写盘闸静态复核。
- `artifacts/review/scripts/04_internal_calls.py`：模块隐式直调 vs PLATFORM_UTILS/internal-calls 台账。

> 未决项（受"不跑全量测试/不启动系统"约束）：脚本 `04` 的 8 个静态候选在 `enforce` 运行时是否实际拒绝、`test_write_routes_are_governed` 空转是否被其他运行时测试间接补偿，需在基线 CPU 空闲后用单次 `python3 test_start.py --only structure` 或临时数据目录装配复核；本报告已严格区分 🔴实测（脚本/命令输出）与 📖代码评审（读码推断）。
