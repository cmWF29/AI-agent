# api（agent_common/api）

## 职责边界

路由注册表与传输面：注册（名称/实现/是否内部/是否写盘）、生成绑定、把 HTTP 请求映射成
`handler(ctx, payload)` 调用，并决定哪些路由可以被 HTTP 看到。不实现业务，不解释需求。

## 设计意图

**一张注册表就是一张能力目录**。为什么不用装饰器扫描模块自动发现：自动发现会让"谁能从 HTTP 调到"
变成隐式的（import 顺序变化就改可见性），而这张表可以离线审计——写盘闸、接线闸、文档与前端
都从它取证。`internal=True` 是显式否决："这条能力不许远程调"，不是默认值。

## 不变量

1. **准入表缺失即拒绝服务**：装配完成而 `platform-routes.yaml` 为空 → `platform_table_missing` 503。
   装配早期放行（否则 boot 起不来），这是唯一例外且带条件。
2. **`routes()` 只返回公开面**；内部路由不在文档目录、不在前端可见面。
3. 入站有上限：连接名额（`server.max_connections`）与请求超时（`server.request_timeout_seconds`），
   超限回 503，不排队到内存耗尽。
4. 出站 endpoint 拒 userinfo（`netloc` 含 `@` 即 `bad_endpoint`），重定向同样拒——防 SSRF
   利用"守卫看整串、客户端只看 hostname"的分叉。
5. 严格递增/严格数字的输入（游标、条数）非法即 400，不静默截断。

## 状态机与时序

装配：各模块 `setup(ctx)` 注册 → 生成绑定 → 编译传输 → 起 HTTP。
请求：鉴权闸 → 查表 → 调用 → 编码回包；SSE 走 `stream=True` 的 `{items, cursor}` 契约。

## 失败与恢复

- 注册重名：启动即抛（`route already registered`），不覆盖。
- 准入表缺失：503 + 明确 code，便于部署脚本判定"装配未完成"而不是"服务挂了"。
- 传输异常：按错误码分层（`bad_transport` 500 / `remote_timeout` 504 / `remote_error` 502）。

## 边界：不该做什么

- 不要把内部路由"临时"开放给 HTTP 调试——开放一次就等于永久后门。
- 不要在注册表里做业务分支（"如果是工单就…"），那属于需求。
- 不要用 `setdefault` 注入身份：客户端可控字段必须覆盖（R-05 事故）。

## 改动路径

1. `agent_common/api/private/_registry.py`：`register/routes/route/write_routes`。
2. `agent_common/api/private/_transport.py`：unix/tcp/shm 三种传输与守卫。
3. `agent_common/api/data/platform-routes.yaml`：平台路由登记（新增必须写 caller 与原因）。
