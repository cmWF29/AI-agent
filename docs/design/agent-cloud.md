# cloud（agent/cloud）

## 职责边界

远端备份/同步：配置档案（新增/切换/删除）、连接测试、同步计划与执行（rsync over ssh）、WebDAV、
状态回读。不负责本地数据根读写（store）、不负责调度（timer/需求）。

## 设计意图

云同步是**唯一会碰外部凭据与外部网络**的业务模块，所以它必须显式：档案要能切换、要能单独测连接、
要能把"要同步什么"先算成 plan 再执行。plan/run 分开是为了让失败停在可解释的位置——plan 阶段
不会动远端，run 阶段失败可以重跑而不必重新推导。

## 不变量

1. **ssh 参数拒 shell 元字符**：`-e` 透传参数非法一律 `bad_ssh_args`（R-09），否则就是命令注入。
2. WebDAV Digest 的 `nc` 每请求递增、`cnonce` 随 `nc` 变（R-12），重放必须被服务端识别。
3. 远端地址与凭据只从档案取，不回显到日志；错误信息不得带密码。
4. 同步方向与删除策略必须显式（默认不删远端）；`--delete` 类行为要单独开关。
5. 连接失败先报"哪一层失败"（DNS/TCP/TLS/鉴权），不笼统说"同步失败"。

## 状态机与时序

档案：新建 → 测试连接 → 激活/切换 → 删除。
同步：plan（算差异）→ run（传输）→ status（回读）→ 失败重试（同一 plan 可重跑）。

## 失败与恢复

- 传输中断：plan 可重算，run 重跑；已传文件按 mtime/size 跳过，不整包重传。
- 鉴权失败：返回上游状态码与原因，不重试到锁定账号。
- 排查：`_route_connection_test`（分层探测）与 `_route_probe_roundtrip`（端到端往返）先跑这两个。

## 边界：不该做什么

- 不要把凭据写进 plan 或 history。
- 不要在 cloud 里直接读写本地数据根（走 store）。
- 不要给 ssh 命令拼字符串：参数数组 + 白名单校验。

## 改动路径

1. `agent/cloud/__init__.py`：路由表（providers/profile_*/connection_test/sync_plan/sync_run/status）。
2. `agent/cloud/private/_rsync.py`：`_clean_ssh_args` 与命令组装。
3. `agent/cloud/private/_webdav.py`：Digest nc/cnonce。
4. 改完跑 `python3 scripts/run_tests.py --modules test_cloud_webdav` 与 `test_cloud_s3`。
