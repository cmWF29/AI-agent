---
source: ai_new/modules/agent/cloud/private/_guard.py
hash: 074701ca96573d83c660e8137072f1dde1c0fa6a48dbb94127a554e71f1acec6
symbols:
- __init__
- _has_userinfo
- _parse_url
- _unwrap
- ip_is_private
- host_is_blocked
- validate_endpoint
- validate_redirect
- _reserved_name
- sanitize_key
- resolve_within
- check_body_size
generated: gen_docs.py v1
updated_at: '2026-11-23T09:13:11'
---

# _guard.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent-cloud.md 尚未写，按 docs/design/README.md 模板补）

## 概览

出站与路径安全校验（纯函数，不联网、不碰盘）。

## 符号

### `__init__`（method）— 源码第 58 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_guard.py:58`

### `_has_userinfo`（function）— 源码第 65 行
- 职责: netloc 里出现 `@` 就是 userinfo：守卫按整串判主机、客户端按 hostname 连接，两边会分叉。
- 位置: `ai_new/modules/agent/cloud/private/_guard.py:65`

### `_parse_url`（function）— 源码第 77 行
- 职责: 极简 URL 拆分：(scheme, host, path)；不引入 urllib 接缝外的解析库。
- 位置: `ai_new/modules/agent/cloud/private/_guard.py:77`

### `_unwrap`（function）— 源码第 100 行
- 职责: IPv4-mapped IPv6（::ffff:a.b.c.d）解包成 IPv4 地址对象。
- 位置: `ai_new/modules/agent/cloud/private/_guard.py:100`

### `ip_is_private`（function）— 源码第 107 行
- 职责: 字面量 IP 是否落在拦截网段；无法解析返回 None（交域名白名单/解析接缝判定）。
- 位置: `ai_new/modules/agent/cloud/private/_guard.py:107`

### `host_is_blocked`（function）— 源码第 118 行
- 职责: 主机名/字面量地址拦截：字面量直判；域名不在这里做 DNS（解析接缝回填后判定）。
- 位置: `ai_new/modules/agent/cloud/private/_guard.py:118`

### `validate_endpoint`（function）— 源码第 140 行
- 职责: 校验端点协议与主机。返回 ``{"ok", "errors"}``；错误码见 messages.yaml。
- 位置: `ai_new/modules/agent/cloud/private/_guard.py:140`

### `validate_redirect`（function）— 源码第 163 行
- 职责: 校验 30x 跳转目标：相对地址拼回 base 后，按端点规则复检目标主机。
- 位置: `ai_new/modules/agent/cloud/private/_guard.py:163`

### `_reserved_name`（function）— 源码第 185 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/cloud/private/_guard.py:185`

### `sanitize_key`（function）— 源码第 190 行
- 职责: 远端对象键校验：拒绝绝对路径 / UNC / ``..`` 穿越 / 编码穿越 / Windows 保留名。
- 位置: `ai_new/modules/agent/cloud/private/_guard.py:190`

### `resolve_within`（function）— 源码第 211 行
- 职责: 本地路径防符号链接逃逸：realpath 后必须仍在 root 之内，否则抛 GuardError。
- 位置: `ai_new/modules/agent/cloud/private/_guard.py:211`

### `check_body_size`（function）— 源码第 222 行
- 职责: 响应/上传体体积校验；超限抛 GuardError。max_bytes 为 0/缺省表示不限制。
- 位置: `ai_new/modules/agent/cloud/private/_guard.py:222`
