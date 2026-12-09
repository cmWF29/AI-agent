---
source: ai_new/modules/agent/auth/private/_pure.py
hash: 2faf5e6ed693ccaf506a61b46d3e5206ce0f047ea052e431f3314db3b05acccb
symbols:
- valid_token
- default_password_state
- credentials_ok
- change_password
- build_session
- session_valid
- session_view
- session_path
- throttle_keys
- throttle_check
- throttle_update
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:19'
---

# _pure.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent-auth.md 尚未写，按 docs/design/README.md 模板补）

## 概览

鉴权纯函数：凭据比对、会话成形与有效性判定。只依赖标准库，不读盘、不取时间。

## 符号

### `valid_token`（function）— 源码第 13 行
- 职责: 会话令牌只允许 URL 安全字符，拒绝路径片段与超长值。
- 位置: `ai_new/modules/agent/auth/private/_pure.py:13`

### `default_password_state`（function）— 源码第 23 行
- 职责: 判定是否仍是默认/空口令（纯计算，不读盘不计时钟）。
- 位置: `ai_new/modules/agent/auth/private/_pure.py:23`

### `credentials_ok`（function）— 源码第 45 行
- 职责: 用户名与摘要都相等才通过；空摘要一律拒绝，避免摘要引擎故障时放行。
- 位置: `ai_new/modules/agent/auth/private/_pure.py:45`

### `change_password`（function）— 源码第 60 行
- 职责: 改密校验（纯计算）：旧摘要匹配、新密码非空、两次新密码一致。不碰盘、不发摘要。
- 位置: `ai_new/modules/agent/auth/private/_pure.py:60`

### `build_session`（function）— 源码第 86 行
- 职责: 造会话记录形状：expires = issued + ttl；ttl 缺失/非法按 0 处理，不抛异常。
- 位置: `ai_new/modules/agent/auth/private/_pure.py:86`

### `session_valid`（function）— 源码第 97 行
- 职责: 会话是否存在、是否过期。缺少/非法 expires 一律按无效处理（fail-closed）。
- 位置: `ai_new/modules/agent/auth/private/_pure.py:97`

### `session_view`（function）— 源码第 119 行
- 职责: 对外露出的会话视图：不带内部字段。
- 位置: `ai_new/modules/agent/auth/private/_pure.py:119`

### `session_path`（function）— 源码第 126 行
- 职责: 注销要删的会话记录相对路径：模板由需求层配置表给出，纯函数只填参。
- 位置: `ai_new/modules/agent/auth/private/_pure.py:126`

### `throttle_keys`（function）— 源码第 138 行
- 职责: 登录节流键：IP 与“IP+账号”。
- 位置: `ai_new/modules/agent/auth/private/_pure.py:138`

### `throttle_check`（function）— 源码第 157 行
- 职责: 只读判定：当前键是否在锁定期；返回剩余秒数用于 Retry-After 文案。
- 位置: `ai_new/modules/agent/auth/private/_pure.py:157`

### `throttle_update`（function）— 源码第 174 行
- 职责: 记录一次登录结果，返回新台账与是否已进入锁定期。
- 位置: `ai_new/modules/agent/auth/private/_pure.py:174`
