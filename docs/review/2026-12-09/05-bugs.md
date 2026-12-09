# 05 · 自研多智能体系统真实编码 Bug 审查报告

- 权威工作副本：`/home/user/Doubao/chats/38452724256755714/repo`（产品代码 `ai_new/modules`，43 模块 / 约 7.2 万行 Python 3.12）
- 审查方式：只读静态分析 + 轻量检查（`python3 -m compileall -q ai_new`、`python3 -m pyflakes ai_new`、高危模式 grep）+ `/tmp` 最小复现；**未修改仓库任何文件**，未跑全量测试/门禁（避免与基线争 CPU）。
- 定级口径：**P0** 数据损坏/越权/崩溃；**P1** 功能错误/资源泄漏/安全控制失效；**P2** 边界/健壮性/性能/纵深防御。
- 标记：**🔴实测复现**（在 `/tmp` 用 importlib 加载纯函数跑通）／**📖代码评审确认**（静态链路完整、未起全量服务）。
- 原则：只报确认过的；风格项（类型注解、命名、dataclass、覆盖率）一律不报。

---

## 一、结论摘要

| 级别 | 数量 | 说明 |
|---|---|---|
| **P0** | **0** | 未发现可外部触发的数据损坏/越权/崩溃。核心原子写、路径守卫、锁、鉴权、幂等台账、ReAct 终止等均有扎实防护（见第五节）。 |
| **P1** | **3** | ① HTTP 入站无 socket 超时且线程无上限（DoS）；② cloud SSRF 守卫被 userinfo 绕过且客户端真实连私网；③ channel.post 幂等台账先 settle 后落盘，apply 失败后重放丢消息。 |
| **P2** | **10** | shm 信箱权限、caller 身份可被客户端预置、channel 输入未兜底、IPC 令牌非常量时间、准入表 fail-open、rsync `-e` 注入面、exec stdin 写无超时、shm 单槽并发丢响应、WebDAV cnonce 确定性等。 |

> 说明：本系统自称行/分支覆盖率 100%，且代码中可见大量针对历史 bug 的修复注释（如 `T-20261207-0002`、`T-2026...`）。本次存活问题主要集中在**覆盖率难以覆盖的资源生命周期、跨通道/跨进程时序、输入形状与安全守卫的解析缺口**，与任务提示方向一致。`scripts/skip_manifest.json` 的 `allowed` 为 `[]`（零登记豁免），未发现靠 skip 掩盖的路径；`coverage.json` 与 CI 步骤名 90%/100% 的差异属流程/文档口径，不是代码缺陷。

### 最危险 3 条

1. **P1 · HTTP 入站服务无 socket 超时、每连接一线程且无并发上限**
   `ai_new/modules/agent_common/http/private/_server.py:27-30`（`_Server(ThreadingHTTPServer)` 仅设 `daemon_threads=True`、`request_queue_size=128`，**未设 `timeout`**；全 http 模块 grep 不到任何 `timeout/settimeout`），阻塞点见 `_read_json_body` 的 `self.rfile.read(length)`（`_server.py:313`）及 `BaseHTTPRequestHandler` 读请求行/请求头。
   触发：建立连接后只发请求行/头不发完 body，或 keep-alive 空闲不发下一个请求；每个连接永久占用一个 daemon 线程，无上限。后果：线程/内存耗尽型 DoS（默认绑 `127.0.0.1`，本机任意进程可打；若绑 `0.0.0.0` 则任意持有效令牌的认证用户可打）。

2. **P1 · cloud SSRF 守卫被 URL userinfo 绕过，且 WebDAV 客户端按 `parts.hostname` 真实连私网**
   守卫 `ai_new/modules/agent/cloud/private/_guard.py:65-85`（`_parse_url` 不剥离 userinfo）、`106-125`（`host_is_blocked` 对 `evil.com@127.0.0.1` 判 False）、`148-163`（`validate_redirect` 同缺陷）；客户端 `ai_new/modules/agent/cloud/private/_webdav.py:215,227` 用 `urllib.parse.urlparse(...).hostname`（剥离 userinfo 取 `@` 后真实主机）建连。
   触发：端点或 30x Location 写成 `https://evil.com@127.0.0.1/`、`https://evil.com@169.254.169.254/`。🔴实测 `validate_endpoint` 对上述 URL 返回 `ok=True`。后果：显式 SSRF 防护（回环/私网/链路本地/云元数据）被绕过，客户端向私网地址发起连接。缓解：端点配置需 global/admin（`cloud/_pure.py:103`），当前单管理员部署下利用前提较高，故定 P1 而非 P0。

3. **P1 · channel.post 幂等台账在 `runtime.apply` 落盘前就 settle=done，apply 失败后同键重放直接返回 reused，消息永久丢失**
   `ai_new/modules/agent/channel/__init__.py:94-98`（先 `store.settle(... status=done)`，再 `return rec`，`effects` 在 `82-88` 构造）；需求 `ai_new/modules/agent_common/demand_engine/data/demands/channel-post.yaml:14-29` 先 `channel.post`（L14）后 `runtime.apply`（L23）；重放命中 done 时 `channel/__init__.py:61-64` 直接返回 `{reused:True}` 不再追加。
   触发：`channel.post` 占位并 settle 成功，但随后 `runtime.apply` 的 `append_text` 因磁盘满/锁/IO 失败。后果：幂等台账谎称已投递，客户端用同一 `idem_key` 重试被去重，消息不再落盘（无 ghost 重建，对比 tickets 有 `_mark_ghost` 兜底）。

---

## 二、P0 详表

**本次未确认 P0。**

最接近 P0 的三条均因存在明确缓解条件而降级，特此说明，避免漏报误判：

- **C2（SSRF 绕过，见 P1-2）**：需 global/admin 配置端点，非匿名外部输入，故未到“越权”P0。
- **C4（caller 身份可预置，见 P2-4）**：HTTP 控制台本就是认证后的全项目操作员（默认注入 `scope=global`），伪造 caller 未超出当前单管理员既有权限，故为纵深防御 P2。
- **C1（HTTP DoS，见 P1-1）**：默认仅绑 loopback，远程利用需有效令牌；但本机任意进程可打且无上限，资源耗尽影响可用性，定 P1。

核心数据路径（store 原子写/CAS/锁、路径归一化、auth 令牌比较、demand 错误传播、react 终止、sessions 收尾合并）经逐行审查未发现可外部触发的损坏/越权/崩溃，详见第五节。

---

## 三、P1 详表

### P1-1　HTTP 入站服务无 socket 超时、线程无上限（慢连接/keep-alive 耗尽）

- **位置**：`ai_new/modules/agent_common/http/private/_server.py:27-30`（`class _Server(ThreadingHTTPServer)`，仅 `daemon_threads=True`、`request_queue_size=128`，无 `timeout`）；阻塞读 `_server.py:313` `raw = self.rfile.read(length)`；请求行/头读取走 `BaseHTTPRequestHandler.handle_one_request`（同样无超时）。全 `agent_common/http` 目录 grep `timeout|settimeout` **零命中**。
- **触发条件**：
  1. 客户端建立 TCP 连接后只发部分请求行/头，或声明 `Content-Length` 后不发完 body（`rfile.read(length)` 阻塞）；
  2. HTTP/1.1 keep-alive 连接发完一个请求后长期空闲（`handle_one_request` 阻塞读下一行）；
  3. 并发大量此类连接。`ThreadingHTTPServer` 每连接 `daemon` 线程，无信号量/最大连接数限制，`request_queue_size=128` 只影响 accept  backlog。
- **后果**：线程与内存持续增长直至 OOM/无法 accept，构成 DoS。默认绑 `127.0.0.1` 时本机任意低权进程可打；若部署为 `0.0.0.0`（非 loopback 强制鉴权，见 `_server.py` 鉴权段），任意持有效令牌者可打。
- **修复方向（一句话）**：给 `_Server`/`_Handler` 设置 socket 读超时（如 30s，覆盖请求行/头/body 与 keep-alive 空闲），并加并发连接/工作线程上限（信号量或有界线程池），超时连接关闭并计数。
- **验证方式**：📖代码评审确认（未起全量服务；`compileall` 通过、模块无 timeout 为静态事实）。

### P1-2　cloud SSRF 守卫被 URL userinfo 绕过，WebDAV 客户端真实连接私网

- **位置**：
  - 守卫 `ai_new/modules/agent/cloud/private/_guard.py:65-85`（`_parse_url` 用 `split("://")`/`split("/")`/`rsplit(":",1)` 拆 host，**不剥离 `userinfo@`**）；
  - `_guard.py:106-125` `host_is_blocked`：`evil.com@127.0.0.1` 不是合法 IP，`ip_is_private` 返回 `None`，且无 `:` 端口分支，最终返回 `False`（未拦截）；
  - `_guard.py:148-163` `validate_redirect` 复用同一 `_parse_url`，30x Location 同样可绕过；
  - 真实建连 `ai_new/modules/agent/cloud/private/_webdav.py:215`（`parts = urllib.parse.urlparse(endpoint)`）、`:227` `self._host = parts.hostname`（urlparse 会剥离 userinfo，`evil.com@127.0.0.1` 的 `hostname == "127.0.0.1"`），`:256-260` 用该 host 建 `HTTP(S)Connection`。
- **触发条件**：cloud profile 的 `endpoint`（或同步过程中跟随的 30x Location）使用 userinfo 形式夹带私网主机，例如 `https://evil.com@127.0.0.1/`、`https://evil.com@169.254.169.254/latest/meta-data/`。
- **后果**：守卫声称“回环/私网/链路本地/云元数据一律拒绝”，但该形态判定为放行；客户端按 `@` 后真实主机向回环/私网/链路本地发起连接，SSRF 防护失效（可用于内网端口探测、云元数据访问尝试）。
- **修复方向（一句话）**：在 `_parse_url`/`host_is_blocked` 中先用 `urllib.parse.urlparse`（或显式 `split("@")`）剥离 userinfo，再对真实 host 做字面量 IP 与 DNS 解析后私网判定，`validate_redirect` 同步修复并补 userinfo 用例。
- **验证方式**：**🔴实测复现**（`/tmp` importlib 加载 `_guard.py`）：
  - `validate_endpoint("http://evil.com@127.0.0.1/", {"schemes":["http","https"]})` → `ok=True, errors=[], host='evil.com@127.0.0.1'`；
  - `validate_endpoint("https://evil.com@169.254.169.254/latest/meta-data/", ...)` → `ok=True`；
  - 对照组 `http://127.0.0.1/`、`http://10.0.0.5/` 均正确 `blocked_host`；`validate_redirect("https://example.com/", "http://evil.com@127.0.0.1/admin", ...)` 同样 `ok=True`。
  - 客户端建连行为由 `_webdav.py:215,227` 静态确认（`parts.hostname` 取 `@` 后主机）。
- **缓解因素**：`cloud.authorize`（`cloud/private/_pure.py:94-106`）要求 `scope=global` 或 `role=admin` 才能保存/运行 profile，当前单管理员部署下利用前提较高；但守卫本身是显式安全边界，且重定向场景的输入来自远端服务器，故定 P1。

### P1-3　channel.post 幂等台账先 settle 后落盘，apply 失败后重放丢消息

- **位置**：
  - `ai_new/modules/agent/channel/__init__.py:82-88` 构造 `body_effect`（`append_text`）与 `effects`；
  - `ai_new/modules/agent/channel/__init__.py:94-98` 在 `return rec` **之前**调用 `store.settle(... status="done", result_digest=...)`；
  - 需求 `ai_new/modules/agent_common/demand_engine/data/demands/channel-post.yaml:14-29`：先 `call: channel.post`（L14），后 `call: runtime.apply`（L23，应用 `out.effects`）；
  - 重放命中 done：`ai_new/modules/agent/channel/__init__.py:61-64` 直接 `return {"reused": True, ...}`，不再执行追加。
- **触发条件**：`channel.post` 内 `store.claim` 成功、`store.settle(done)` 成功，但随后 `runtime.apply` 执行 `append_text` 失败（磁盘满、`.locks` 锁异常、IO 错误、effect 被标记 `ok:false`）。
- **后果**：幂等台账记录“已投递”，实际频道文件无该消息；客户端/上游用同一 `idem_key` 重试时被 `reused` 去重，消息永久丢失，且无告警（对比 `tickets/_mark_ghost`（`tickets/__init__.py:367-382`）对“台账 done 但实体缺失”有 broken+重建兜底，channel 无此机制）。
- **修复方向（一句话）**：把 `store.settle(done)` 移到 `runtime.apply` 成功之后（或 apply 失败时 settle `failed`/保持 claim 可重试），并在重放命中 done 时校验频道文件中确有该 `seq`，缺失则按 ghost 重建。
- **验证方式**：📖代码评审确认（调用顺序由 demand YAML 与能力返回结构共同确定；未注入磁盘故障跑全链路）。

---

## 四、P2 简表

| # | 位置（file:line） | 触发条件 | 后果 | 修复方向 | 验证 |
|---|---|---|---|---|---|
| P2-1 | `agent_common/api/private/_serve.py:185-188`（shm `req.bin/resp.bin` 以 `open("wb")` 默认权限创建，未 chmod；对比同文件 unix socket `:118` 显式 `os.chmod(path,0o600)`） | 同机多用户，shm 目录默认 umask（通常 0644） | 其他本地用户可读写信箱，注入 IPC 请求或读取响应（可能含令牌/业务数据） | 创建后 `chmod 0600`、目录 `0700` | 📖 |
| P2-2 | `agent_common/http/private/_server.py:221`（`slot.setdefault("caller", dict(_OPERATOR_CALLER))`）＋`agent/timer/private/_pure.py:12-26`（`normalize_caller` 对 payload 中合法 `scope` 直接接受，含 `global`，与其 docstring“不由模型随意抬到 global”矛盾）＋透传链路 `demand_engine/data/demands/timer-create.yaml:40-41`；守卫 `agent/timer/__init__.py:175` | 已认证控制台请求在 `input.caller` 预置 `{"scope":"global",...}`，`setdefault` 不覆盖客户端值；经 timer-create 需求透传到 `timer.create` | 服务端“强制注入操作员身份”的边界被客户端预置值绕过；当前单管理员控制台本就 global，提权有限，但多用户/低权令牌接入时可越项目作用域 | HTTP 层对 caller 强制赋值（非 setdefault），timer 等作用域守卫只信任服务端注入身份、忽略客户端 `caller` | 🔴纯函数实测 `normalize_caller({"caller":{"scope":"global"}})` 返回 `scope=global`；📖HTTP→需求链路 |
| P2-3 | `agent/channel/private/_pure.py:27`（`int(raw)` 无 try）、`:34`（`int(r.get("seq"))`/`int(p.get("cursor"))`）；路由 `agent/channel/__init__.py:105,120-123` 直传；`channel.watch` 登记为 http-sse（`agent_common/api/data/platform-routes.yaml:10-12`） | SSE/请求带 `?limit=abc`、`?cursor=xyz` 等非数字 | `ValueError` 冒泡为 500/流异常，而非 400（健壮性，非越权） | 路由层捕获 `ValueError` 归 400，或纯函数内兜底为默认/忽略非法值 | 🔴实测 `tail(limit="abc")`、`since(cursor="xyz")` 均抛 `ValueError` |
| P2-4 | `agent_common/api/private/_serve.py:82`（`rec.get("token") != token`） | 本地 IPC（unix 0600 / loopback tcp / shm）共享令牌比较 | 非常量时间比较，存在时序侧信道（利用需本地代码执行，风险低） | 改用 `hmac.compare_digest`（HTTP 侧 `auth` 已用 compare_digest，可对齐） | 📖 |
| P2-5 | `agent_common/api/private/_registry.py:244-249`（加载异常 `found={}`）＋`:259-261`（`entries` 为空时 `_authorize` 直接 `return` 放行 `platform:http`） | 生产装配后 `platform-routes.yaml` 损坏/缺失/不可读（运行期配置故障） | HTTP 外部直调准入闸静默 fail-open；`internal` 路由仍被 http 层挡，但非 internal 业务路由可绕过需求编排直调（跳过 effect） | 装配完成后表为空/加载异常应 fail-closed；仅“装配早期”显式放行并打标记/告警 | 📖（注释明示“空表=退回旧放行”，属有意取舍，但运行期 fail-open 风险应收口） |
| P2-6 | `agent/cloud/private/_rsync.py:97-98`（`argv += ["-e", "ssh " + str(ssh_args)]`） | cloud profile 的 `ssh_args` 含 shell 元字符（配置信任面） | rsync 的 `-e` 命令串经 `/bin/sh` 解析，`;`/`$()`/反引号可致命令注入（需能改 cloud 配置） | `ssh_args` 以 argv 列表/`shlex.quote` 方式传参，避免拼接 shell 命令串 | 📖（`subprocess.run` 本身用 list argv、无 `shell=True`，仅 `-e` 字符串被 rsync 内部 shell 解析） |
| P2-7 | `agent_common/exec/private/_runner.py:246-249`（stdin `write/drain/close` 在超时看门狗循环 `:294-307` **之前**，无 `wait_for`） | 子进程不读 stdin 且输入超过管道缓冲（约 64KB），`await proc.stdin.drain()` 阻塞 | `exec.run` 永久挂起，配置的 `timeout=300` 不生效，协程/资源泄漏（`exec.run` 为 internal，非 HTTP） | stdin 写入包 `asyncio.wait_for`，或把写入并入看门狗循环并在超时后 kill 进程组 | 📖 |
| P2-8 | `agent_common/api/private/_serve.py:183-188,194-214`（req/resp 各单文件单槽，服务端单线程顺序处理）＋客户端 `agent_common/api/private/_transport.py:197-242`（按 `rseq==seq` 轮询同一 `resp.bin`） | 两个 shm 客户端并发发请求：B 覆盖 req 槽/resp 槽，A 的响应被 B 覆盖 | 并发 shm 客户端偶发 504 超时/请求丢失（无数据损坏）；`seq` 匹配给人多路复用错觉，但单槽无法承载并发响应 | 每客户端独立响应槽/请求 id 路由，或明确 shm 单消费者并在多客户端时改走 unix/tcp | 📖（部署若确为单 shm 消费者则不触发，故 P2） |
| P2-9 | `agent/cloud/private/_webdav.py:348-349`（`nc=1` 硬编码，`cnonce = md5(nonce + ":" + str(nc))[:8]` 确定性派生，非随机） | WebDAV Digest 认证（默认 HTTPS） | cnonce 可预测、nc 恒为 1，削弱防重放（被动抓包+nonce 未一次性时可重放）；HTTPS 下风险低 | cnonce 改用 `secrets.token_hex`/codec 安全随机，nc 按 nonce 计数递增 | 📖（产品代码无 `import random`，随机数均走 codec 安全接缝，此处为派生而非随机） |
| P2-10 | `agent_common/runtime/private/_core.py:384-401`（`stream_events` 以 `at` 时间戳为游标去重，`stream_put` 每次写 `at=self._now()`） | 同一时钟分辨率内两次 `stream_put` 使 `at` 不变，订阅者被 Event 唤醒后 `at==cursor` 走空返回 | 极端快速连续追加时该批草稿不被 SSE 推送（下一次 put 恢复），属偶发漏推/延迟，非数据损坏 | 游标改用单调递增序号（而非时间戳），或在 `at` 相同时仍返回增量版本号 | 📖（生产 `time.time` 分辨率下概率极低，故 P2；列为待观察） |

> 备注：P2-10 为“机制上成立但生产触发概率低”的边界项，若团队认为时间戳分辨率足够可降级为“已知取舍”，但代码层面游标唯一性假设确实存在。

---

## 五、已排查但确认不是 bug 的高危模式（防误报）

1. **store 原子写“无 fsync”**：`agent_common/store/private/_files.py` 用 `mkstemp` + `os.fdopen` 写全 + `os.replace` 改名，崩溃/并发下不会出现半个可见文件；缺 `fsync` 仅影响掉电耐久性（rename 可能未持久化），属耐久性取舍而非正确性 bug。`write_text_locked/append_text_locked`（`store/private/_panel.py:324-336`）还叠加跨进程 flock + 进程内锁。
2. **store 路径穿越守卫严谨**：`store/private/_docpath.py` 做两次 URL 解码、精确 `..` 段判定、`resolve(strict=False)` 后 `relative_to` 包含校验、Windows 保留名/UNC 拦截；`agent/web/private/_panel.py:17-29` 静态资源另有段过滤 + realpath 包含 + store guard 三重防护；`archive.resolve_abs` 注册为 `internal=True`（`agent_common/archive/__init__.py:20-21`），HTTP 不可达，不存在任意文件读。
3. **跨进程锁原语可靠**：`agent_common/plat/private/_lock.py` POSIX 走 `fcntl.flock`（同进程独立 fd 也互斥）、Windows 走 `msvcrt.locking` 且 NBLCK 轮询带超时；同路径重入显式抛 `lock_reentrant`，超时抛 `lock_timeout`，失败路径关闭自持句柄，未见死锁/泄漏。
4. **YAML 反序列化与令牌比较安全**：codec 统一用 `_YAML_LOADER`（SafeLoader 系，`agent_common/codec/private/_codec.py`），无 `yaml.load` 裸用；`agent/auth/private/_pure.py` 令牌用 `hmac.compare_digest`、会话校验 fail-closed、登录节流有界淘汰（`throttle_update` 超量按最新时间裁剪）。
5. **demand_engine 错误传播与调用身份可信**：`demand_engine/private/_lang.py` 中必需步失败后跳过后续语句（仅 `runtime.apply` 例外用于清理/收尾），结果经 `ok=False` 逐层回传；引擎内 api 调用身份为 `platform:demand_engine`（`_registry.py:254` 信任），`input.caller` 只是随需求 `with` 映射的数据，不改变注册表调用身份。
6. **ReAct 循环终止完备**：`agent_common/react/__init__.py:493-523` 强制 `sessions.react_cap>0`（缺失即 500，不静默零步），`_pure.loop_probe` 同签名失败熔断、`gate` 取消位在循环顶与 LLM 调用处双重检查、工具批 `asyncio.gather` 后按模型原序串行收口；`react.toolnames`（`_pure.py:118-119`）对所有 tool_call 取名，不存在“有 tool_calls 却无 tool 回执”的悬空消息。
7. **cloud 三方差分不静默覆盖**：`cloud/private/_pure.py:196-238` `diff_plan` 对远端被改的条目记 `conflicts` 并 `continue`（不进 `to_push`）；`cloud/__init__.py:679-695` 仅在全部对象成功、无冲突、无未处理删除时才提交远端 manifest，manifest 写失败不更新本地缓存，下轮重试。
8. **进程执行无 shell 注入面（除 P2-6）**：`agent_common/exec/private/_runner.py:226` 用 `asyncio.create_subprocess_exec(*command)`（list argv，无 `shell=True`），超时/取消 `proc.kill()` 后 `await proc.wait()`，输出有字符上限且管道持续读空；`cloud/private/_rsync.py:104` 同样 list argv + `timeout`，`TimeoutExpired` 由 `subprocess.run` 杀子进程。
9. **sessions 收尾读改写合并防丢消息**：`sessions/private/_run_pure.py` 的 `_merge_latest`（L257-309，按消息 id/签名补回运行期插话并保持相对顺序）、`_merge_tail`（L163-175）、`mark` 的 `_with_later`（L203-230）共同避免旧快照整档覆盖运行中插入的人类发言；`sessions/__init__.py` 的 spawn 幂等 done 但实体缺失时有 ghost/重建路径。
10. **runtime dispatch 并发闸门无明显 check-then-act 窗口**：`agent_common/runtime/private/_core.py:477-497` 在锁内置 `_dispatch_guard` 占坑、submit 后才释放并登记 `_runs`，`_work` 用 `token` 校验防止旧棒次覆盖，`finally` 清理 guard/token/run；并发第二次 dispatch 直接回 busy。

> 另：`scripts/skip_manifest.json` 的 `allowed` 为 `[]`（零登记豁免），未发现靠 skip 掩盖的豁免路径；`compileall` 报错仅来自 `artifacts/` 下被误存为 `.py` 的中文提示词数据文件，非产品代码；`pyflakes` 输出以未使用导入为主（风格项，按要求不报）。

---

## 六、建议的回归用例（每条 bug 对应一个）

1. **P1-1 HTTP 超时/连接上限**：起 `_Server`，① 建连后只发请求行不发 body，断言服务端在配置超时内关闭连接（而非永久挂起线程）；② 并发 N 个慢连接 + keep-alive 空闲连接，断言工作线程数/连接数有上限、accept 不被永久阻塞；③ 慢连接期间正常请求仍可响应。
2. **P1-2 SSRF userinfo**：对 `cloud._guard.validate_endpoint/validate_redirect` 传 `http(s)://evil.com@127.0.0.1/`、`@169.254.169.254`、`@10.0.0.0/8` 形态，断言 `ok=False` 且返回 host 为剥离 userinfo 后的真实主机；补 `_webdav` 客户端对该 URL 的建连目标断言（mock `http.client` 校验 `host` 参数为私网主机时被拒）。
3. **P1-3 channel 幂等顺序**：monkeypatch `runtime.apply` 使 `append_text` 失败，用同一 `idem_key` 连续两次 `channel.post`，断言：首次失败后台账可重试/不返回 reused，第二次成功后频道文件恰有一条消息（不丢不重）；并断言 settle 发生在 apply 成功之后。
4. **P2-1 shm 权限**：启动 shm 通道后断言 `req.bin/resp.bin` 权限为 `0600`、shm 目录为 `0700`（非 root 同机用户不可读写）。
5. **P2-2 caller 身份强制**：经 HTTP 调 `demand_engine.run(timer-create)`，在 `input.caller` 预置 `scope=global`/伪造 `role=admin`，断言服务端注入身份覆盖客户端值（或 timer 作用域守卫不接受 payload 抬权）；`timer.normalize_caller` 对非服务端来源的 `global` 拒绝/降级。
6. **P2-3 channel 输入兜底**：经 `channel.watch` SSE 与 `channel.read_tail` 传 `limit/cursor` 为 `abc/xyz/负数/超大值`，断言返回 400 结构化错误而非 500/流中断；合法数字与缺省值行为不变。
7. **P2-4 IPC 令牌时序**：`_serve.handle` 令牌比较改用 `hmac.compare_digest`；补常量时间比较单测（可选时序断言），错误令牌仍返回 401。
8. **P2-5 准入表 fail-closed**：令 `platform-routes.yaml` 缺失/写入非法 YAML/不可读，断言装配完成后 `platform:http` 对非白名单路由拒绝（`no_effect_context`/403），仅装配早期允许放行且有显式状态/告警。
9. **P2-6 rsync `-e` 注入**：`ssh_args` 含 `;id`、`$(id)`、反引号、空格分隔参数，断言最终 argv 中 `-e` 后为安全转义/列表形式，shell 元字符不被执行（mock `subprocess.run` 校验 argv）。
10. **P2-7 exec stdin 超时**：构造不读 stdin 的子进程 + 大于管道缓冲的 stdin，断言 `exec.run` 在 `timeout` 内返回 `killed=timeout`，不永久挂起、协程可回收。
11. **P2-8 shm 并发**：两个 shm 客户端以不同 seq 并发 `_shm` 调用，断言双方都收到各自 seq 的响应（或服务端明确拒绝并发并引导 unix/tcp）；补 req/resp 槽竞争的时序用例。
12. **P2-9 WebDAV cnonce**：断言 Digest 认证的 `cnonce` 每次随机且 `nc` 递增（mock codec 随机接缝），重放同一 nonce+nc 被服务端/客户端逻辑拒绝。
13. **P2-10 stream 游标**：在同一 `clock.now()` 时间戳内连续两次 `runtime.stream_put`，断言 `stream_events` 第二次轮询能返回增量（游标改为单调序号后），不出现空 items 漏推。

---

### 审查边界与未覆盖项（如实说明）

- 未跑全量测试/门禁、未起多进程压测（遵循“不与基线争 CPU”）；P1-1/P1-3/P2-7/P2-8 为静态链路 + 机制确认，未做故障注入全链路复现，建议按第六节用例补测。
- 未逐行审查 `agent_common/llm`（上游 API 客户端）、`agent/projects`、`agent/knowledge`、`agent/library`、`agent/ops`、`agent/nodes`、`agent/asr` 等非指定热点模块；本次聚焦任务指定的 11 个热点与高危模式 grep。
- 报告中所有 `file:line` 均基于当前工作副本 `/home/user/Doubao/chats/38452724256755714/repo`；复现脚本仅放 `/tmp`，未对仓库做任何写入。
