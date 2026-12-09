# 44 条缺陷修复 · 进度锚点（可续跑）

> 用途：任何一次中断后，照这份文件就能接着跑，不用重新摸现场。
> 判定口径只认 `.github/workflows/ci.yml` 的 `static.matrix.gate`，本地用 `scripts/precheck.py` 复算，**不再等 CI 才知道结果**。

## 当前状态

- 完成 **39 / 44**：`#1 #2 #5 #6 #7 #8 #9 #10 #11 #12 #13 #14 #17 #18 #19 #21 #22 #23 #24 #25 #26 #27 #28 #29 #30 #31 #32 #33 #37 #38 #42 #43 #44`
- 静态门禁：`python3 scripts/precheck.py --fast --relax-python --jobs 8` → **18 项 18 通过 0 失败**
- 未完成：5 条（`#41` 前端 headless 层、**F** 渲染机制重写、收尾 `#47` 推送部署）
- 版本基线：`4ee6d4cc`（vm 权威副本 `/home/user/Doubao/chats/38452724256755714/repo`）

## 门禁怎么跑（顺序固定）

```bash
# 1) 解释器：CI 是 3.11。本机不是 3.11 时必须加 --relax-python，否则门禁直接判红（这是故意的）
python3 scripts/precheck.py --fast --relax-python --jobs 8      # 静态门禁，约 2 分钟
python3 scripts/precheck.py --relax-python --jobs 8             # 全量：+ 两分片单测 + 覆盖率 + 污染检查
```

- 改过源码后必须 `python3 scripts/gen_docs.py --write`，否则 `gate_docsync` 红。
- 改过控制台前端或 `console.yaml` / `view-*.yaml` 后必须**先起服务**（`python3 agent_start.py`，监听 127.0.0.1:8787）再 `python3 scripts/ui_inventory.py`，否则 `gate_inventory` 红。
- `code-docs.json` 与 `ui-inventory.json` 是确定性生成物，随源码一起提交即干净；`api/data/gen/bindings.yaml` 是装配期重编产物，已移出跟踪，不进仓。

## 排期（重排后的顺序，前项不过不进后项）

| 批次 | 条目 | 为什么排这个位置 |
| --- | --- | --- |
| P0 安全止血 | `#1 #2 #17 #18 #19 #20 #22 #23 #44` | 已完成 |
| P1 写回一致性 | `#5 #6 #7 #8 #9 #10 #11 #12 #13 #14` | 静默改坏用户数据，比界面问题致命 |
| P3 协议与可观测 | `#21 #37 #38 #42 #43` | 与 P1 共用 `store.write` 的 rev 底座，趁热做 |
| P2 前端 | F（渲染机制重写）→ `#24–#33` | `#24 #25 #31` 的根因是整页 innerHTML 重建，F 落地后自动消失，先改 F 再修剩下的 |
| P4 文档与验收 | `#34–#41` | 前四批改完代码形状才定，文档最后一次性生成 |

## P1 十条的修法要点（改前必须按行号读现状，不要照抄）

统一前置：`store.write` 引入 `rev`（单调版本）+ 校验 `base_rev`，冲突按需求声明的 merge 策略重试；跨进程共享对象统一走 `merge_lists`。

- `#5` `Runtime.stop` 30s 超时当已收尾（`runtime/private/_core.py:209-241`）：区分「已收尾 / 超时未收尾」，超时保留 `_cancel` 位与在途登记、标 `orphan`，在途 run 返回后拒绝写盘（写前校验 orphan 位）。
- `#6` 同 key 二次 dispatch 与上一棒并发：dispatch 前查 `_runs[key]`，存在即返回同 future；`prev.result(timeout=None)` 改有界等待。
- `#7` dispatch slot 竞态（`_core.py:394-396` 先 submit 再赋 slot）：先原子占 slot 再 submit，占用失败返回 `busy`。
- `#8` `sessions.spawn` 对 in-flight 不拦截：spawn 前查同岗在途，存在则拒绝或复用；落盘前 settle。
- `#9` `tickets.freeze` 用 stop 前快照整条写回：stop 后再读最新记录写回，`manual_freeze` 单独字段并强制保留。
- `#10` `tickets.note_write` 整条写回回退并发状态：只 patch note，`status/history` 走 `merge_lists`。
- `#11` `sessions.talk` 收尾窗口被覆盖（`session-run.yaml:359-364,489-497`）：写回前比对消息条数与末尾签名，变了就 merge 再写。
- `#12` timer 项目级读-改-写并发丢更新。**已修（19/44）**：
  - 台账写入改成"只交这一批变化"：`_write_effect` 产出 `update + timer.mergeitems`，
    存储层锁内按 id 覆盖、追加、按 `drop` 删除；create/update/pause/resume/record/budget 六处
    不再交整档快照。`store.update` 增加显式 `create`：首次建档按空档起算，没声明仍回 `not_found`。
  - `_route_delete` 从 `remove 整个 timers.yaml` 改成 `update + drop=[该 id]`——旧写法删一条定时器
    等于清空整个项目；现在只删记录，`runs/<id>` 目录照旧清。
  - 前一次"回归"的真实根因：`timer-tick` 需求的 `effects.modules` 只声明了 `write`，
    `update` 未声明被需求层整条拒掉（失败只记成 apply 失败，表现为 fired 不落盘、同槽位重复建单）。
    声明补齐后链路即通——这类"效果类型未声明"必须在需求 yaml 与代码同步改。
  - 用例：`test_delete_one_keeps_siblings`（真装配，删一条留兄弟）、`MergeItemsTest` 三条、
    `WriteIntentTest` 三条（record 只交合并意图 / delete 只 drop 一条 / create 标 create）、
    `UpdateCreateTest` 两条（无 create 必 not_found、有 create 空档起算）。
  - 历史诊断（保留备查）：
  - `timer/__init__.py:_write_effect` 把整个项目的 `timers.yaml` 整档写回，6 处调用点各算全集；
    并发 create + record 时后写的抹掉前者。
  - 更严重的一处：`_route_delete` 用 `{"kind":"remove"}` 且 path 是 `_record_path(project, id)`，
    而 `_record_path` 与 id 无关（一个项目一个 `timers.yaml`）——**删一条 timer 等于清空全项目**。
  - 正确修法：`_write_effect` 改 `update + timer.mergeitems`（同 id 以本批为准、其余保留、drop 删除），
    且 `store.update` 需要支持「首次建档」（`create: true` 时以空档起算，否则新项目第一条 timer 永远 not_found）。
  - 回退原因：按此改完 tick 链路出现回归（`fired` 未落盘导致同槽位重复建单 3 次），
    根因在 `timer.record` 读旧档算 fired 与 update 的时序，需要连 `_route_record` 一起改并补并发用例。
    单独立项做，不和其余九条混在一起。
- `#13` channel seq/id 并发重号：seq 单调分配。

## 已完成条目的落点（便于回归）

- `#1 #2 #22` store 读写全片 internal + `_docpath.guard_pattern`（glob/walk 通配符放行、穿越/绝对/保留名拒绝）
- `#17` 非对象 body → 400 `bad_body`；`max_body_bytes` 8MB→1MB
- `#18` HTTP 边界按 `platform-routes.yaml` 准入，业务能力直调 → 400 `no_effect_context`
- `#19` 幂等 ghost 自愈：`_idem.STATUSES` 增 `broken`，告警落 `agent/logs/data/ops-alerts.jsonl`（已 gitignore）
- `#20` `ApiError` 空 message 构造即拒；业务 `ok:false` 按声明 status 映射 4xx
- `#23` `api/data/gen/` 移出跟踪
- `#5 #6 #7` runtime：stop 超时标 orphan、上一棒有界等待、占坑先于 submit
- `#9 #10` 冻结/解冻/备注改锁内更新（freezemark/unfreezemark/blockmark）
- `#8 #11` 会话：spawn 拦在途、talk 改锁内追加
- `#13` 频道序号原子发号（`store.next_seq`，基线取盘上最大号，不看行数）
- `#14` defer 先标记后派：claim 打 claimed+seq，成功 ack、失败 nack 重试，超上限丢弃留痕
- `#44` 非回环 + 免鉴权 → 启动期 `RuntimeError`

## 收尾动作（全部改完才做一次）

```bash
python3 scripts/precheck.py --relax-python --jobs 8     # 必须 18/18 且单测全绿
git push origin master
bash /opt/ai_new/scripts/deploy.sh || true
chown -R hive:hive /opt/ai_new && systemctl restart hive-ai && sleep 4
curl -sk https://127.0.0.1:8788/api/health/live
```

### P3 已落地（#37 #42 #43）

- `#37` README 承诺的 `data/logs/app.jsonl` 从未产生：全仓没有任何需求订阅点，`ops-record`
  永远没人调。按清单"要么落地、要么删掉承诺"二选一，**删承诺**并改成真实机制描述：
  事件去处由订阅需求决定，模块自己不许写日志（ARCHITECTURE/README/ROADMAP 三处同改）。
- `#42 #43` 进程模型与启动日志：
  - 模型写实：**一个主进程 + 有界线程池**（会话池/api 桥接池/工具池），不是多进程、无子进程需回收；
    README 与 `boot/private/_boot.py` 文档串同步。
  - `--workers N` 显式参数（`'--workers=N'` 亦可）：非法/缺值直接退出码 2，不静默退回默认值；
    取值经 `AI_NEW_WORKERS` 落到会话池，`Runtime._workers()` 优先它、否则读 `runtime.session_workers`。
  - 启动横幅两行到 stdout（systemd journal 收）：`[hive-ai] version=… listen=… modules=N
    workers=session:… hook_poll_s:…` + 模块清单；配置读失败也照打（观测不许掀翻启动）。
  - 收尾顺序：SIGTERM → 停 hook 轮询线程 → `server.shutdown()` → `server_close()`。
  - 用例：`WorkersArgTest`（三种合法写法 + 四种非法）、`BannerTest`（四项齐全 + 配置故障兜底）。
- 仍未做：`#21`（默认 JSON + `Accept: application/yaml` 才回 YAML + 去掉 js-yaml bundle）、
  `#38`（trace 七点埋点；当前 `on` 订阅为 0，trace 路由全是空转）。

### P3 已落地（#21 内容协商）

- HTTP 响应默认 **JSON**（`application/json; charset=utf-8`）；只有 `Accept: application/yaml`
  才回 YAML（block 风格）。成功体与错误体走同一套协商，`jq`/curl/代理不装解析器也能直读。
- YAML 输出不再产生锚点：`codec` 的 dumper 换成 `_NoAliasDumper`（`ignore_aliases → True`，以框架回调形式挂上去，避免死代码门禁误判）。
- SSE 帧改 JSON：`data: {...}` 直接 `JSON.parse`；前端删掉 `js-yaml` bundle
  （`assets/js-yaml.min.js` 已删，`login.html` 的引用一并去掉），`readYaml/yamlBody` 改 `readJson/jsonBody`，
  `rawHtml` 的结构化原文改用 `JSON.stringify`，请求头 `Content-Type` 全改 `application/json`。
- 用例：`test_content_negotiation_json_by_default` / `..._yaml_only_when_asked` / `test_error_body_follows_accept`、
  `test_yaml_output_has_no_anchors`；`ui-inventory.json` 重生成（385 可点实例 / 19 页）。

### P3 已落地（#38 trace 埋点）

- 结论先纠正清单：埋点**不是 0**。`api/registry._scoped` 对每次路由调用都开 span
  （`call:<module>`，带 parent 串联、异常记 `error`+异常类名），`demand_engine` 对每条需求
  另开 `demand:<id>` / `dispatch:<hook>` span。七个必埋点由这两层天然覆盖，不需要再点七处。
- 真正断的是**落盘**：`trace/private/_trace.py` 写盘调 `st.append_text`，而存储面只有
  `append_text_locked`——AttributeError 被 `except: pass` 吞掉，现象是 `trace/<day>/` 目录天天建、
  文件一个不写、`trace/list` 永远 0 条。
- 修法：抽 `_flush_batch(batch)` 走 `append_text_locked`，失败写进 `_S["write_errors"]`（不再静默）；
  `trace.list` 回带 `write_errors[0:5]`，让"目录有、文件无"这种故障一眼可见。
- 测试桩也有责任：`test_trace.py` 的 Storage 桩里写了 `append_text`，生产没有，桩替生产圆谎。
  桩已对齐 `append_text_locked`，并新增 `test_flush_batch_writes_and_reports_errors`。
- 实测（vm，真实服务）：起服务 → 打 3 个接口 + 1 次 rpc → `trace/list` 返回 `total: 9`，
  `trace/20261209/10.jsonl` 落盘。

## 2026-12-09 P2 前端（#24–#33，F 除外）

- **#24** 渲染代次 `RENDER_EPOCH`：`render()` 开头 `++RENDER_EPOCH`，`await resolvePage` 回来若已换代直接 `return`；`refreshAs` 同样取代次后校验，旧页数据不再贴到新页。
- **#25** 成员表按视图命名空间：`window.RENDER_MEMBERS = {view, roles}` + `RENDER_MEMBERS_BY_VIEW[vk]`，读取统一走 `viewMembers()`。
- **#26** 兜底链不许被一次异常掐死：`schedulePoll` 失败按指数退避（上限 60s）续期、成功回落声明间隔；`refreshAs` 用 `try/finally` 复位 `INV_BUSY`（原提前 return 与渲染抛错都会让刷新链永久 busy）。
- **#27** `Math.max(15000, poll*5)` → `Number(spec.poll) || 2500`，兜底回到规格声明值。
- **#28** 乐观发送与渲染解耦：`render` 抛错只影响画面；60s 无回执看门狗把 `sending` 落 `failed` 供重发。
- **#29** 401 不再 `return`（等于把未发送标成功）：`clearToken()` 后抛 `{status:401, auth:true}`，两处分支都改。
- **#30** 澄清卡：`data-busy` 连点保护 + `try/catch` 失败横幅 + 随需求带 `msg_id` 走服务端幂等。
- **#31** 整页重建前 `LAZY_TREE = {}`，节点表不再只增不减、ctx 不再被钉住。
- **#32** `render.js:213` 排序 `desc` 方向 `""` → `-1`（空串乘积恒 0，与 133/1684 对齐）。
- **#33** 删掉 `$("logout").onclick` 第二绑定，只保留 `CLICK_HANDLERS.logout`。
- **未做（唯一剩余结构项）**：F 区块树重写 + 自有 CSS。已落地的只是请求代次与节点表回收；"新增一条消息只新增 DOM 节点"仍需把 `chatHtml`/`renderView` 改成节点级增量，属结构性改造。
- 门禁：`gen_docs.py --write` → `ui_inventory.py`（576 实例 / 19 页）→ `precheck --fast --relax-python --jobs 8` = 18/18。提交 `1f5c9de9`（代码）、清单另提一次。

## P4 黑盒层（#40）与文档生成化（#34–#36 #39）

- **#34** README 路由清单由 `gen_docs.py` 从 `internal-calls.yaml` + 注册表现生成，标记块 `gen:routes:begin/end`，改需求或台账重跑即更新。
- **#35/#36** ARCHITECTURE 的需求数改 `{{gen.demands}}` 占位（现渲染 204）；`gen_docs.py --check` 把 facts drift 计入失败；ROADMAP 的“不做 DSL 扩展”写死禁令改为由实现与实际用法决定。
- **#39** `agent_test/__init__.py` docstring 的入口名从 `test_start.py` 改回真实入口 `scripts/run_tests.py`。
- **#40** 新增 `agent_test/private/test_blackbox_l8.py`（9 条，全绿）：协议（默认 JSON + charset、Accept yaml 协商与去锚点、错误体同样协商且 error/code 非空）；错误路径（404 `no_route`、写路由 GET 405、无令牌 401、坏 body 400、2MB body 413）；并发（同 key 六路并发派发后运行表最多一条登记、12 路并发读全 200、stop 回结构且 orphan 可枚举）。
- 门禁：`gen_docs --write` → `precheck --fast` 18/18。提交 `dd473528`（文档）、`4ee6d4cc`（黑盒层）。
