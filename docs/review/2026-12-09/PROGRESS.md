# 修复进度（对照 `TODOLIST.md`）

更新时间：2026-12-09 ✅ 表示已落地并有用例/门禁证据；🟡 部分；⬜ 未开始。

## 当前基线

`python3 scripts/precheck.py --fast --relax-python --jobs 8` → **14 通过 / 0 失败**（2026-12-09；条数变少是合并所致：docsync 并入 gen_docs、前端七件合一、架构闸自带用例）。

B1 安全批 **13/13**；B2 门禁真实化 **10/10**。

## B0 基线

| 项 | 状态 | 证据 |
| --- | --- | --- |
| B0-1 覆盖率合并参数 | ✅ | 数据目录内 `coverage combine --keep`（去掉不存在的 `-d`） |
| B0-2 blackbox 超长 body | ✅ | 客户端容忍 413 先关连接的 EPIPE；连跑 3 次全绿（6.4s/次，原 25.6s） |
| B0-3 archive_readonly 断言 | ✅ | 断言由 `write` 改 `update`，并保留实质断言 `args.text == "memo"` |
| B0-4 cloud_seal 线程泄漏与超时 | ✅ | 根因是 `_fixtures.stage()` 整目录复制（94MB）；改逐文件只搬 git 跟踪数据后 **832s → 30s** |
| B0-5 13 条 bug 先红 | 🟡 | R-01 已带红→绿用例；其余待写 |
| B0-6 架构闸 3 违规 | ✅ | tickets 去 `import json`（改纯函数拼审计行）、审计行改走 `runtime.apply` effect；runtime 去 `import os`（`--workers` 由 boot 写 `ctx.runtime_workers`）；`gate_architecture` 通过 |
| B0-7 覆盖率分片互清 | ✅ | 分片各用 `hivecov-0/1` + 汇总 `archcov` 到 `allcov` 再 combine |
| B0-8 blackbox flaky | ✅ | 见 B0-2 |
| B0-9 断言过期 | ✅ | 见 B0-3 |
| B0-10 cloud_seal 慢 | ✅ | 见 B0-4 |

## B0.5 工具化（全部完成）

| 项 | 状态 | 证据 |
| --- | --- | --- |
| T-01 统一入口 | ✅ | `scripts/audit.py` + `scripts/lib/audit/`，`--json/--check/--run/--top` |
| T-02 modules | ✅ | 23 / 19 模块，跨模块导入边 10 |
| T-03 demands | ✅ | 204 条 / 624 步 / 均值 3.06 / 零步 30（全为 view-*）/ when 2、foreach 3 |
| T-04 routes | ✅ | 静态注册 143（公开 132 / 内部 11），需求直绑 65.9% |
| T-05 calls（接门禁） | ✅ | 业务→业务未登记 0（台账补 5 条：artifacts→projects/tickets、secretary→timer、timer→sessions）；`test_audit_tools` 断言 violations 为空 |
| T-06 funcs（阈值看护） | ✅ | `scripts/audit-thresholds.json`（200 行/40 分支/150 调用）；当前超限 4 个：`react._route_run` 426、`http._make_handler` 408、`stage_transitionp` 289、`screens` 174 |
| T-07 gates 清单 | ✅ | CI 17 vs L0 15，缺 `audit_flow_contract.py`、`gate_architecture.py`（即 C-06） |
| T-08 scenarios 矩阵 | ✅ | 204 需求中带 C/F/R 标签 3 条、空白 201 条（门禁未接，红灯口径已可出数） |

性能：全套子命令 5.7s（AST 缓存 + 目录剪枝，原先 130s）。

## B1 安全（1/13）

| 项 | 状态 | 证据 |
| --- | --- | --- |
| R-01 入站超时/并发 | ✅ | `_Server` BoundedSemaphore + `settimeout`，超限回 503；`test_http_limits` 2 条 |
| R-02 SSRF userinfo | ✅ | `_guard._has_userinfo`：netloc 含 `@` 直接 bad_endpoint，redirect 同样拒；4 种绕过形态入用例 |
| R-03 先 settle 后落盘 | ✅ | settle 改为 effect 串**最后一条**，`runtime.apply` 支持 `atomic`（前一条失败即停）；台账不再先于正文结算 |
| R-04 shm 未 chmod | ✅ | `_ensure_shm_file` 建文件即 0600，信箱目录 0700；权限位用例 |
| R-05 客户端自报 caller | ✅ | 控制台注入从 `setdefault` 改**覆盖**；顺带修了 `inputs`/`calls` 批处理被当 dict 跳过、从未注入的真 bug |
| R-06 channel 非数字参数 500 | ✅ | `tail/since` 走 `_int_field`，非法转 `bad_limit/bad_cursor` 400 |
| R-07 IPC 令牌比较 | ✅ | `hmac.compare_digest`，源码探针用例防回退 |
| R-08 准入表 fail-open | ✅ | 装配完成（loaded 非空）而表为空 → `platform_table_missing` 503；装配早期仍放行 |
| R-09 rsync `-e` 注入 | ✅ | `_clean_ssh_args` 拒 shell 元字符，非法参数返 `bad_ssh_args`；7 种形态入用例 |
| R-12 WebDAV nc/cnonce | ✅ | nc 每请求递增、cnonce 随 nc 变；用例断言 nc 严格 +1 |
| R-13 stream 游标漏推 | ✅ | `at` 改严格递增（`max(now, prev+1)`）；同毫秒两次写入不再同游标 |
| R-10 exec stdin | ✅ | 喂 stdin 改旁路任务，与读并发；子进程不读 stdin 时超时看护照常生效（10MB stdin 用例 <3s 返回 timeout） |
| R-11 shm 单槽 | ✅ | 写请求→读到应答整段独占 `slot.lock`（服务端不参与），并发两方各拿自己的应答 |

## 下一步（按 TODOLIST 顺序）

1. R-02～R-13：每条先落失败用例，再修；优先 R-03（丢消息）、R-02（SSRF）、R-08（fail-open）。
2. B2：A-05 写盘闸改全量注册表 + 反例 ✅；C-06 清单单一来源 ✅；C-09 矩阵门禁 ✅（`scripts/gate_scenario_matrix.py`，六列只判回归、基线冻结存量）；余 C-01/C-02/C-03/C-04/C-05/C-07/C-10 待做。
3. B3 文档、B4 场景、B5 超级函数（`audit funcs` 阈值即验收口径）、B6 业界、B7 收尾。

## 复跑命令

```
python3 scripts/audit.py modules|demands|routes|calls|funcs|gates|scenarios [--json]
python3 scripts/run_tests.py --modules test_audit_tools test_http_limits --jobs 1
python3 scripts/precheck.py --fast --relax-python --jobs 8
```
