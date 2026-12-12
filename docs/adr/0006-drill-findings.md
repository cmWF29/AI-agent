# ADR 0006：双端常驻与三件套演练中暴露的五个实现缺陷与取舍

- 状态：已采纳（2026-12-12）
- 关联：ADR 0004（跨机演练落点）、ADR 0005（控制台四缺陷）、`docs/demand-counts.md`
- 上下文文档：`E:\AI\HANDOFF-双端部署与故障演练.md` §5/§6（演练三件套、已知缺陷）

## 背景

阶段 D/E 把"控制面在 VPS 8788、执行节点在 Windows 8790"真正跑起来后，15 格演练暴露出
一批"单机测不出来"的实现问题：节点在台账里注册过却永远 `lost`、Windows 节点首轮心跳就崩、
高并发心跳大批 502、灾备还原后目录与快照不全等。这些问题都不是演练脚本的写法问题，
而是代码在跨机/并发/还原语义上的真实缺陷。本 ADR 记下判据、改法与取舍，避免以后
再被同一类问题绊倒。

## 决策

### 1. 节点出站客户端必须按控制面的真实响应格式解析（YAML 优先兼容 JSON）

判据：节点注册后台账 `last_seen` 必须持续推进；`push_register`/`push_heartbeat` 不得出现
"注册成功一次、心跳永远失败"的半死状态。

事实：控制面 RPC 一律回 `Content-Type: application/yaml`（`agent_common/http/private/_server.py`
只有这一处出报文体），而 `scripts/push_node_client.py` 早期写的是 `json.loads`。跨机部署后
每次注册/心跳都在 `bad_payload` 上失败，且错误被 `except PushError: sleep` 吞掉，表现为
"两个 systemd 单元都 active、台账里节点恒为 lost"（🔴 实测：`vps-entry` 停在
`2026-12-13T01:16:43`，`win-01` 的 `last_seen` 不推进）。

改法：`_decode()` 先试 JSON 再退 `yaml.safe_load`，解不开按 `bad_payload` 上抛；心跳循环
在错误码变化与恢复时各写一行 `stderr` 事件（`push_error` / `push_recovered`），不再静默。

被否：把控制面改成回 JSON —— 会动全部 RPC 契约与前端解析，收益为零；只加 `Accept` 协商 ——
服务端没有协商实现，等于同时改两端。

### 2. Windows 缺 `os.getloadavg` 不能打死节点进程

判据：Windows 上 `host_load()` 必须返回结构完整的负载字典。

事实：`os.getloadavg` 在 Windows 不存在且抛 `AttributeError`（不是 `OSError`），
`except OSError` 接不住，节点在首轮心跳前就崩（🔴 实测：`node-agent-*-err.log` 里
`AttributeError: module 'os' has no attribute 'getloadavg'`，任务"在跑但没进程"）。

改法：`getattr(os, "getloadavg", None)` 判空后如实回 `0.0`，`jobs` 与容量字段承担负载表达；
配套用例锁"有/无/OSError"三态与容量字段恒为整数。

### 3. 台账写入先排进程内写闸，CAS 只挡跨进程

判据：32 并发 200 条心跳必须全部成功，且同一项目只有一个租约持有者。

事实：控制面是单进程多线程，所有写都去抢同一个 `registry.json`。32 并发下大批请求互相撞车，
`_CAS_RETRIES=8` 很快耗尽（🔴 实测：65/200 成功，其余 `conflict_exhausted` 502）。
把重试提到 16 并加抖动只到 90/200，说明瓶颈不是重试次数而是"同进程内本不该竞争"。

改法：模块级 `_WRITE_LOCK`（`threading.RLock`）包住整个读-改-写，CAS 语义保留给"两个服务
实例共享同一数据根"的跨进程场景。改后 200/200 成功，10 个项目抢锁单持有者不变量成立。

被否：把心跳拆到按节点的小文件（能进一步降竞争）——要改台账结构、迁移已有数据、重做全部
读写用例，风险远大于收益；单纯加大重试次数 —— 实测只能把 65 抬到 90，且把延迟推高。

### 4. 演练要打"用户真能打到"的入口：写路由走需求编排

判据：演练每格的调用路径必须与真实使用面一致，不能为了跑绿去放宽鉴权。

事实：`platform:http` 身份只放行 `platform-routes.yaml` 登记项与 `http-*`/`view*` 前缀，
直调 `nodes.acquire`/`nodes.reassign`/`nodes.fence_check` 一律 `no_effect_context` 400
（🔴 实测：`nodes.acquire 失败: status=400 ... no_effect_context`）。

改法：`drill_matrix.py` 增加 `DEMANDS` 映射，写路由统一走
`POST /api/rpc/demand_engine/run {id, input}` 并解出内层 `result`；"被拒"这类结论用
`biz_soft()` 把业务失败当结果收下（旧令牌 `token_mismatch` 就是通过判据）。
`nodes.verify_snapshot` 既不在准入表也没有铺需求，改由 ssh 在 VPS 进程内调纯函数验——
它本来就没有对外入口，硬造 HTTP 面等于扩接口。

被否：把 nodes 写路由加进 `platform-routes.yaml` —— 等于把业务写能力开给 HTTP 直调，
违背"业务能力不对外直调"的治理约定；为 `verify_snapshot` 新铺一条需求 —— 需求计数、
证据门禁、页面/表单联动全要跟着改，是为演练改产品。

### 5. 灾备还原是"还原成快照那一刻"，不是"叠加复制"

判据：还原后目标项目目录与快照逐文件 `sha256` 全等，重复还原幂等。

事实：`restore_node_snapshot.py` 只复制不清理，快照之后写进目录的残留物会留在还原结果里
（🔴 实测：还原后写探针文件再还原，逐文件全等判定变 False）。

改法：默认清掉快照之外的文件与空目录，`--keep-extra` 作为显式逃逸口；补 5 例用例
（还原/清理/保留/缺目录/幂等）。

被否：把判据改成"快照内文件都在即可" —— 那不是灾备语义，等于允许脏数据长期驻留。

### 附：节点基址必须用证书 SAN 覆盖的地址

VPS 证书 SAN 只有 `IP:104.168.148.112`（无 `127.0.0.1`），节点走 `https://127.0.0.1:8788`
会在 TLS 校验阶段就失败并落成 `network` 错误。`hive-node.service` 的基址固定为公网地址，
信任根仍用 `SSL_CERT_FILE`，不开 `--insecure`。被否：给证书补 `127.0.0.1` SAN —— 要重新签发
并同步到两端，收益只是省一次出网回环。

### 附二：外部数据根里的契约文件也要随代码刷新

判据：`AI_NEW_DATA` 指向的数据根会被运行时优先读取，改完代码后平台入口必须仍然通。

事实：数据根是"模块 data 的镜像"，`platform-routes.yaml` 这类契约文件也在里面。
本地数据根停留在旧快照时，`demand_engine.run` 不在准入表 → 控制台所有取数都
`no_effect_context` 400（🔴 实测：冒烟第一步 `run('views-list')` 就抛
`业务能力不对外直调…：demand_engine.run`）。重跑 `scripts/e2e_stage_data.py` 把契约
文件覆盖回仓库版本后，控制台与需求页立刻正常。

改法：部署流程里"拉代码"之后必须跟一步"重装数据根契约文件 + 重启服务"；
`e2e_stage_data.py` 是 `dirs_exist_ok` 覆盖式复制，只覆盖仓库里有的文件，运行时产生的
项目/工单/台账不受影响。

## 影响

- 上述改动全部带用例：`test_push_node_client_decode.py`（6 例）、`test_node_agent_host.py`（4 例）、
  `test_nodes_routes.py`（写闸 + 重试）、`test_restore_node_snapshot.py`（5 例）。
- 架构门禁 `test_architecture` 的"业务模块不得自带时钟/编解码"规则把 `import time/random`
  挡了回来：抖动退避改为进程内写闸后，`nodes` 模块不再需要自带时钟与随机源。
- 演练脚本本身也修了四处口径：节点通道令牌要进请求体、按端口清上一轮遗留节点、项目名带
  时间戳避免 `lease_held`、端口占用格按真实退出码判定（`| tail` 会把退出码换成 0）。