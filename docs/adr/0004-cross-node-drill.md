# ADR 0004：双节点跨机演练的落点与节点通道鉴权

- 状态：已采纳（2026-12-12）
- 背景：交接文档 §7.2 要求把"Windows ↔ VPS 跨机"这一层接进 `scripts/node_drill_net.py`
  的演练口径，不许只在 loopback 上自证。

## 决定

1. **控制面在 VPS，执行节点在 Windows，通道一律由执行节点出站发起。**
   VPS 有公网 IP（104.168.148.112），Windows 在 NAT 后面没有可回连地址；
   任何"控制面主动连执行节点"的拓扑在本环境不成立。因此演练的控制面必须是真实
   服务（VPS 8788），执行节点用 `scripts/node_agent.py` 出站注册 + 心跳。
2. **新增 `scripts/node_drill_cross.py` 作为跨机演练脚本，`node_drill_net.py` 保持
   loopback 算法级演练（26 条断言）。** 理由是 `node_drill_net.py` 自带一个桩控制面
   在进程内 bind 127.0.0.1，并把 worker 作为本地子进程拉起；改成跨机需要同时在
   对端拉起进程、把日志/状态文件跨机读回、再处理 NAT 方向，改造量大约是重写它。
   跨机演练改用真实服务后，断言对象从"桩的字段"变成"真实租约与 fencing 行为"，
   证据强度更高而不是更低。
3. **节点 push 通道（`nodes.push_register` / `nodes.push_heartbeat`）进 HTTP 公开面，
   鉴权只由 `nodes.node_token` 共享密钥负责。** 节点进程不持有任何人用的会话票据，
   放在会话闸后面等于"开了鉴权的部署永远注册不上"。其余 nodes 写路由
   （register/heartbeat/acquire/reassign）仍留在会话闸后，见
   `test_nodes_push_public.py`。
4. **节点侧 TLS 信任走 `SSL_CERT_FILE`**，不引入 `--insecure` 开关：VPS 证书 SAN 里
   已含 `IP:104.168.148.112`，Windows 侧用同一张证书做信任根即可验证通过。

## 被否方案

- **在 `node_drill_net.py` 里加 `--remote` 直接 ssh 起对端 worker**：Windows 侧没有
  sshd，方向也不对（VPS 连不回 Windows），加了也跑不起来。
- **给节点发 `server.token` 当会话票据**：把管理员票据摊到执行节点上，等于把最高的
  那把钥匙复制到最不设防的机器；且与 `nodes-push-register` 的 `Q.auth.who`
  （公共令牌常量时间比对）直接冲突。
- **关掉 `auth.enabled` 让 push 通过**：等于为了打通演练把生产鉴权摘掉。

## 影响

- 双端配置都需要 `nodes.node_token`；未配置时按开放态放行（与 auth 开放口径一致），
  部署脚本必须显式写入。
- 跨机演练的端口只临时开在 VPS 侧，演练结束即关闭，不新增常驻暴露面。