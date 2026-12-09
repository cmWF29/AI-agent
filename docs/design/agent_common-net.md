# net（agent_common）

## 职责边界

出站 HTTP(S) 客户端（一次性请求与流式请求）。不做出站准入策略的最终裁决（由调用方的白名单与 endpoint 校验决定）。

## 设计意图

出站是安全面最薄的一层：B1 之前 `netloc` 含 `@` 的 URL 能绕过主机校验（`http://good@evil`）。把出站收成单一入口后，SSRF 判定只需改一处，而且所有调用（llm、cloud、webhook）自动继承。

## 不变量

1. 单一入口：模块不得 import requests/httpx 自行发请求（架构闸按 AST 判）。
2. URL 校验先于连接：netloc 含 `@`、非 http/https、IP 字面量在黑名单内一律 `bad_endpoint`。
3. 必须有超时与响应体上限，缺省值来自配置而非硬编码。
4. 流式与一次性共用同一套校验，不允许流式路径少检查一次。

## 状态机与时序

调用 → URL 校验 → 连接（超时/上限）→ 一次性返回 或 逐块 yield。

## 失败与恢复

校验失败不发起连接；连接超时返回结构化错误码；流式中途断流向上抛，不吞成空响应。

## 边界：不该做什么

不要在这里放宽白名单；不要把重试策略写在客户端（重试属于调用方的业务决定）。

## 改动路径

`agent_common/net/__init__.py` 两个路由 + `private/_client.py`（`_check_endpoint`）→ `test_net`。
