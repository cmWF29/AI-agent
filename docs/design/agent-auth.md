# auth（agent/auth）

## 职责边界

登录与口令：`auth.login`（签发会话令牌）、`auth.change_password`、`auth.verify`（HTTP 闸前置校验）、
`auth.status`（登录页查询是否需要登录）。不负责权限模型（scope 守卫）、不负责用户目录。

## 设计意图

**verify 是系统调用，不走需求**：HTTP 闸在放行业务请求前必须先验令牌，这一步不能依赖需求树
（否则闸自身要等业务编排，形成环）。所以 `auth.verify` 登记在 platform-routes 里，caller 写 http-gate。

口令摘要只存哈希 + 盐（`password_hash`/`salt`），配置读取一律脱敏；能读到明文等于全库失守。

## 不变量

1. 令牌校验用常量时间比较（`hmac.compare_digest`），不用 `==`。
2. `auth.verify` 之外的路由不得自行解析令牌。
3. 登录失败不区分"用户不存在"与"口令错误"（防枚举）。
4. 改口令必须同时更新哈希与盐，并让旧令牌失效。
5. 登录响应里的 token 只在 body 出现一次，不写日志。

## 状态机与时序

登录页 → status → login（校验 → 签令牌）→ 后续请求 verify。

## 失败与恢复

- verify 失败：401 并指向登录；不降级为匿名放行。
- 口令改失败：旧口令仍有效（原子替换，不留半新半旧状态）。

## 边界：不该做什么

- 不要在业务路由里做鉴权分支。
- 不要把口令/令牌写进任何回执或日志。
- 不要用 `setdefault` 注入身份（客户端自报字段必须覆盖）。

## 改动路径

1. `agent/auth/__init__.py`：四个路由。
2. `agent/auth/private/`：摘要、令牌签发与校验。
3. 改完跑 `python3 scripts/run_tests.py --modules test_auth`。
