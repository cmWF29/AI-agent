# 全量审视缺陷台账（2026-12-09）

来源：五份分报告（同目录 `01-architecture.md` / `02-industry.md` / `03-demands-boundary.md` / `04-gates-scenarios.md` / `05-bugs.md`，合计 1437 行）+ 审视方独立复核的基线。
状态列只有三档：`open` / `fixing` / `closed`。**每条 closed 必须附：用例名 + 命令原文 + 退出码**，否则不算关闭。

项目规则（本轮起生效）：所有需求需覆盖 **并发 / 异常注入 / 服务中断与恢复 / 弹性部署 / 云化多节点**，并配对应用例。

---

## 一、安全与数据正确性（按严重度）

| 编号 | 严重度 | 问题 | 位置 | 状态 |
| --- | --- | --- | --- | --- |
| R-01 | P1 | HTTP 入站无 socket 超时、每连接一线程且无并发上限，慢连接/keep-alive 可耗尽线程 | `agent_common/http/private/_server.py:27-30`、`:313` | open |
| R-02 | P1 | cloud SSRF 守卫被 URL userinfo 绕过（`https://evil.com@127.0.0.1/` 判 ok），WebDAV 客户端按 `hostname` 真实连私网 | `agent/cloud/private/_guard.py:65-85,106-125,148-163`、`_webdav.py:215,227` | open |
| R-03 | P1 | `channel.post` 先 settle 后落盘，apply 失败后同键重放返回 reused，消息永久丢失 | `agent/channel/__init__.py:94-98`、`demands/channel-post.yaml:14-29` | open |
| R-04 | P2 | shm 信箱文件未 chmod，同机多用户可读写（unix socket 侧已 0600） | `agent_common/api/private/_serve.py:185-188` | open |
| R-05 | P2 | 客户端可预置 `caller={scope:global}` 绕过服务端注入（`setdefault` 不覆盖） | `agent_common/http/private/_server.py:221`、`timer/private/_pure.py:12-26` | open |
| R-06 | P2 | `channel.tail/since` 对非数字参数直传 `int()`，抛 ValueError 变 500 而非 400 | `agent/channel/private/_pure.py:27,34`、`channel/__init__.py:105,120-123` | open |
| R-07 | P2 | IPC 令牌非常量时间比较（时序侧信道） | `agent_common/api/private/_serve.py:82` | open |
| R-08 | P2 | 运行期 `platform-routes.yaml` 损坏时准入闸 fail-open（空表即放行 `platform:http`） | `agent_common/api/private/_registry.py:244-249,259-261` | open |
| R-09 | P2 | rsync `-e` 拼接 `ssh_args` 字符串，经 `/bin/sh` 解析可注入（配置信任面） | `agent/cloud/private/_rsync.py:97-98` | open |
| R-10 | P2 | `exec.run` 的 stdin 写入在超时看门狗之前且无 `wait_for`，可永久挂起 | `agent_common/exec/private/_runner.py:246-249,294-307` | open |
| R-11 | P2 | shm 单槽 req/resp + 单线程处理，多客户端并发会互相覆盖 | `agent_common/api/private/_serve.py:183-214`、`_transport.py:197-242` | open |
| R-12 | P2 | WebDAV Digest `cnonce` 确定性派生、`nc=1`，防重放削弱 | `agent/cloud/private/_webdav.py:348-349` | open |
| R-13 | P2 | `stream_events` 以时间戳为游标，同分辨率内两次 put 可能漏推 | `agent_common/runtime/private/_core.py:384-401` | open |

**本次未确认 P0**，最接近 P0 的三条（R-02 / R-05 / R-01）均因存在明确缓解条件而降级，理由见 `05-bugs.md` 第二节。

---

## 二、门禁与基线

| 编号 | 问题 | 证据 | 状态 |
| --- | --- | --- | --- |
| G-01 | `gate_architecture` 3 处真实违规：`tickets` 直调 `store.append_text`、直接 `import json`；`runtime` 直接 `import os` | 审视方独立复跑 `python3 scripts/gate_architecture.py --coverage-dir /tmp/archcov` | open |
| G-02 | `precheck.py` 覆盖率合并参数错误（`coverage combine -d` 不存在），全量覆盖率阶段跑不通 | `scripts/precheck.py:117-121`、`.github/workflows/ci.yml:150-167` | open |
| G-03 | 97 条路由没有任何需求调用（闭合率 100% 指的是另一口径） | `03-demands-boundary.md` | open |
| G-04 | 需求 204 条中 30 条 `view-*` 为零步骤（视图规格混进需求统计） | 同上 | open |
| G-05 | 缺「需求 × 场景矩阵」门禁；`04-gates-scenarios.md` 第五节已给出 `gate_scenario_matrix.py` 可落地设计（数据/规则/伪代码/豁免表） | 同报告 §5 | open |

---

## 三、超级函数（越界证据）

| 编号 | 函数 | 行数 | 状态 |
| --- | --- | --- | --- |
| S-01 | `stage_transitionp` | 289 | open |
| S-02 | `cloud._route_sync_run` | 196 | open |
| S-03 | `sessions.finish` | 144 | open |
| S-04 | `tickets._route_close` | 93 | open |

判定口径见 `docs/dev/architecture-decisions.md` D2（单需求步骤 ≤12、嵌套 ≤1、终结于落盘）。

---

## 四、用例与场景缺口

| 编号 | 问题 | 状态 |
| --- | --- | --- |
| T-01 | `test_blackbox_l8` 超长 body 用例抛 `BrokenPipeError`（服务端提前断连，客户端未处理） | open |
| T-02 | `test_e2e_archive_readonly` 断言 1 条备注、实际 0 条 | open |
| T-03 | `test_cloud_seal` 单跑 >8 分钟，每用例新建 ctx 不 shutdown，泄漏 26 个线程 | open |
| T-04 | 场景矩阵空白：大量需求没有异常/恢复用例；并发与恢复靠人记得补 | open（待 G-05 落地后由门禁接管） |
| T-05 | 云化多节点维度完全缺失：共享 store、跨节点幂等键、timer 单点、trace 本地落盘均未验 | open |

---

## 五、修复顺序（按"先止血、再立规、最后清债"）

1. **止血**：R-01（socket 超时 + 线程上限）、R-03（settle 改在 apply 之后或加 ghost 重建）、R-02（剥离 userinfo 后校验 + 连接前二次校验）。
2. **立规**：G-02（修 `precheck` 合并参数，让覆盖率阶段真跑）、G-01（三处违规改成走能力路由）、G-05（`gate_scenario_matrix.py` 落地，把六类场景变成红绿）。
3. **清债**：R-04～R-13 逐条；S-01～S-04 按 D2 拆块（先外化决定为状态位，再拆步骤）。
4. **用例**：T-01～T-03 先修绿，T-04/T-05 由 G-05 门禁持续看护。

每一步都必须：改数据 → 生成物重生 → 门禁全绿 → 单条 commit → closed 附用例名/命令/退出码。
