# triage-undeclared-A3 摘要

- 采样：A3（三路独立采样之一；未读取 docs/triage-undeclared-A1* 或 A2*）
- 源码 HEAD：`df852fc2d167d50ebdf7633ac6c908514d736cef`
- 枚举口径：复用 `scripts/gate_spec_conformance.py` 的 route/event/errcode 枚举与 demand/platform 差集；总数 131（route 80 / event 3 / errcode 48）。
- 分诊命令：`rg -n "<ref>" --glob '!scripts/**' --glob '!docs/**'`；errcode 追加 HTTP 响应边界追踪。
- 执行环境：Windows `DESKTOP-1Q8AEGO` 沙箱切换超时；本轮在与 `df852fc2` 完全一致的 Linux 只读克隆中完成分析，尚未直接写入 `E:\AI\hive-ai`。

## 计数

| kind | total | declare | exempt | manual |
|---|---:|---:|---:|---:|
| route | 80 | 79 | 1 | 0 |
| event | 3 | 3 | 0 | 0 |
| errcode | 48 | 41 | 4 | 3 |
| **合计** | **131** | **123** | **5** | **3** |

## 1. 必须补需求声明（declare）

### route（79）

- `artifacts.written` — X1；ai_new/modules/agent/artifacts/__init__.py:215: out = ctx.api.call("artifacts.written", {"path": rel_path,
- `asr.present` — X1；ai_new/modules/agent/asr/__init__.py:39: return ctx.api.call("asr.present", {
- `asr.validate` — X1；ai_new/modules/agent/asr/__init__.py:33: check = ctx.api.call("asr.validate", {"audio": audio, "tpl": tpl}, caller=None)
- `auth.build_session` — X1；ai_new/modules/agent/auth/__init__.py:245: rec = ctx.api.call("auth.build_session", {
- `auth.credentials_ok` — X1；ai_new/modules/agent/auth/__init__.py:218: ok = ctx.api.call("auth.credentials_ok", {
- `auth.password_check` — X1；ai_new/modules/agent/auth/__init__.py:267: check = ctx.api.call("auth.password_check", {
- `auth.session_view` — X1；ai_new/modules/agent/auth/__init__.py:248: view = ctx.api.call("auth.session_view", {
- `channel.make` — X1；ai_new/modules/agent/channel/__init__.py:70: rec = ctx.api.call("channel.make", {
- `channel.since` — X1；ai_new/modules/agent/channel/__init__.py:100: return ctx.api.call("channel.since", {"rows": rows, "cursor": payload.get("cursor")},
- `channel.split` — X1；ai_new/modules/agent/channel/__init__.py:45: split = ctx.api.call("channel.split", {"text": txt.get("value")}, caller=None)
- `channel.tail` — X1；ai_new/modules/agent/channel/__init__.py:115: return ctx.api.call("channel.tail", {"channel": cid.get("id"), "rows": rows,
- `clock.since` — X1；ai_new/modules/agent/sessions/__init__.py:373: idle = ctx.api.call("clock.since",
- `codec.digest` — X1；ai_new/modules/agent/auth/__init__.py:22: row = ctx.api.call("codec.digest", {
- `codec.hex_from_base64` — X1；ai_new/modules/agent/artifacts/__init__.py:189: hx = ctx.api.call("codec.hex_from_base64", {"text": content}, caller=None)
- `codec.json_decode` — X1；ai_new/modules/agent/asr/private/_engine.py:47: parsed = ctx.api.call("codec.json_decode", {"text": raw}, caller=None)
- `codec.nonce` — X1；ai_new/modules/agent/auth/__init__.py:238: nonce = ctx.api.call("codec.nonce", {"length": 32}, caller=None)
- `codec.sse_decode` — X1；ai_new/modules/agent_common/llm/__init__.py:133: ev = ctx.api.call("codec.sse_decode", {"text": resp.get("text")}, caller=None)
- `codec.wave_decode` — X1；ai_new/modules/agent/asr/private/_engine.py:73: wav = ctx.api.call("codec.wave_decode", {
- `config.set_value` — X1；ai_new/modules/agent/auth/__init__.py:276: ctx.api.call("config.set_value", {
- `decompose.install_parts` — X1；ai_new/modules/agent/decompose/__init__.py:419: parts = ctx.api.call("decompose.install_parts", {
- `decompose.parse` — X1；ai_new/modules/agent/decompose/__init__.py:595: return ctx.api.call("decompose.parse", {
- `decompose.parse_skill_doc` — X1；ai_new/modules/agent/decompose/__init__.py:558: doc = ctx.api.call("decompose.parse_skill_doc", {
- `decompose.promptize` — X1；ai_new/modules/agent/decompose/__init__.py:568: prompt = ctx.api.call("decompose.promptize", {
- `host.env` — X1；ai_new/modules/agent/cloud/private/_seal.py:94: row = ctx.api.call("host.env", {"name": ENV_KEY_FILE}, caller=None)
- `host.executable` — X1；ai_new/modules/agent/decompose/__init__.py:151: exe = (ctx.api.call("host.executable", {}, caller=None) or {}).get("path") or "python"
- `host.importable` — X1；ai_new/modules/agent/decompose/__init__.py:230: probe = ctx.api.call("host.importable", {"name": chk["pkg"]}, caller=None)
- `host.which` — X1；ai_new/modules/agent/decompose/__init__.py:97: r = ctx.api.call("host.which", {"name": cmd}, caller=None)
- `knowledge.view` — X1；ai_new/modules/agent/knowledge/__init__.py:137: view = ctx.api.call("knowledge.view", {"path": rel_path,
- `llm.decode_sse` — X1；ai_new/modules/agent_common/llm/__init__.py:113: out = ctx.api.call("llm.decode_sse", {"items": resp.get("items") or []}, caller=None)
- `llm.encode` — X1；ai_new/modules/agent_common/llm/__init__.py:61: return ctx.api.call("llm.encode", {
- `logs.purge` — X1；ai_new/modules/agent/projects/__init__.py:290: purge = ctx.api.call("logs.purge", {"paths": removed}, caller=None)
- `net.request` — X1；ai_new/modules/agent/cloud/private/_providers.py:113: row = ctx.api.call("net.request", {
- `net.request_stream` — X1；ai_new/modules/agent_common/llm/__init__.py:104: resp = await ctx.api.acall("net.request_stream", {
- `projects.archive` — X1；ai_new/modules/agent/projects/__init__.py:405: rec = ctx.api.call("projects.archive", {"rec": row.get("value"),
- `projects.build` — X1；ai_new/modules/agent/projects/__init__.py:87: rec = ctx.api.call("projects.build", {
- `projects.conflict` — X1；ai_new/modules/agent/projects/__init__.py:94: return ctx.api.call("projects.conflict",
- `projects.deleted` — X1；ai_new/modules/agent/projects/__init__.py:384: out = ctx.api.call("projects.deleted", {"id": pid.get("id")}, caller=None)
- `projects.missing` — X1；ai_new/modules/agent/projects/__init__.py:109: return ctx.api.call("projects.missing",
- `projects.renamed` — X1；ai_new/modules/agent/projects/__init__.py:442: rec = ctx.api.call("projects.renamed", {
- `projects.rooted` — X1；ai_new/modules/agent/projects/__init__.py:116: rec = ctx.api.call("projects.rooted", {
- `projects.toggle_override` — X1；ai_new/modules/agent/projects/__init__.py:202: rec = ctx.api.call("projects.toggle_override", {
- `projects.view` — X1；ai_new/modules/agent/projects/__init__.py:96: view = ctx.api.call("projects.view", {"rec": rec}, caller=None)
- `react.args` — X1；ai_new/modules/agent_common/react/__init__.py:714: targs = ctx.api.call("react.args", {"value": raw.get("value")}, caller=None)
- `react.assistant` — X1；ai_new/modules/agent_common/react/__init__.py:587: amsg = ctx.api.call("react.assistant", {
- `react.attach_protocol` — X1；ai_new/modules/agent_common/react/__init__.py:449: view = ctx.api.call("react.attach_protocol", {
- `react.checkpoint` — X1；ai_new/modules/agent_common/react/__init__.py:411: ckpt = ctx.api.call("react.checkpoint", {
- `react.classify_tool` — X1；ai_new/modules/agent_common/react/__init__.py:355: cls = ctx.api.call("react.classify_tool",
- `react.context_view` — X1；ai_new/modules/agent_common/react/__init__.py:442: view = ctx.api.call("react.context_view",
- `react.extract_json` — X1；ai_new/modules/agent_common/react/__init__.py:575: extracted = ctx.api.call("react.extract_json",
- `react.parse_final` — X1；ai_new/modules/agent_common/react/__init__.py:582: parsed = ctx.api.call("react.parse_final", {
- `react.schemas` — X1；ai_new/modules/agent_common/react/__init__.py:514: schemas = ctx.api.call("react.schemas", {
- `react.strip_fence` — X1；ai_new/modules/agent_common/react/__init__.py:101: text = ctx.api.call("react.strip_fence",
- `react.toolmsg` — X1；ai_new/modules/agent_common/react/__init__.py:620: tmsg = ctx.api.call("react.toolmsg", {
- `react.toolnames` — X1；ai_new/modules/agent_common/react/__init__.py:596: names = ctx.api.call("react.toolnames", {
- `sessions.archive_search` — X1；ai_new/modules/agent/sessions/__init__.py:70: row = ctx.api.call("sessions.archive_search", {
- `sessions.build` — X1；ai_new/modules/agent/sessions/__init__.py:606: rec = ctx.api.call("sessions.build", {
- `sessions.commit` — X1；ai_new/modules/agent_common/demand_engine/data/demands/session-run.yaml:251: lit: sessions.commit
- `sessions.resume_plan` — X1；ai_new/modules/agent/sessions/__init__.py:325: plan = ctx.api.call("sessions.resume_plan", {
- `sessions.reuse_target` — X1；ai_new/modules/agent/sessions/__init__.py:576: pick = ctx.api.call("sessions.reuse_target", {
- `sessions.stuck_plan` — X1；ai_new/modules/agent/sessions/__init__.py:380: plan = ctx.api.call("sessions.stuck_plan", {
- `store.exists` — X1；ai_new/modules/agent/projects/__init__.py:91: ex = ctx.api.call("store.exists", {"module": "agent/projects",
- `store.next_seq` — X1；ai_new/modules/agent/secretary/__init__.py:235: seq = ctx.api.call("store.next_seq", {
- `store.write_bytes` — X1；ai_new/modules/agent_common/runtime/private/_core.py:28: "write_bytes": "store.write_bytes",
- `tickets.archive_transcript` — X1；ai_new/modules/agent/tickets/__init__.py:591: archived = ctx.api.call("tickets.archive_transcript", {
- `tickets.bindchild` — X1；ai_new/modules/agent/tickets/__init__.py:627: "fn": "tickets.bindchild",
- `tickets.bindrole` — X1；ai_new/modules/agent_common/demand_engine/data/demands/ticket-role-spawn.yaml:60: lit: tickets.bindrole
- `tickets.build` — X1；ai_new/modules/agent/tickets/__init__.py:459: rec = ctx.api.call("tickets.build", {
- `tickets.closefin` — X1；ai_new/modules/agent/tickets/__init__.py:551: closed = ctx.api.call("tickets.closefin", {
- `tickets.collect_session_ids` — X1；ai_new/modules/agent/tickets/__init__.py:281: sids = ctx.api.call("tickets.collect_session_ids", {
- `tickets.err` — X1；ai_new/modules/agent/tickets/__init__.py:190: return ctx.api.call("tickets.err", {
- `tickets.finish_apply` — X1；ai_new/modules/agent_common/demand_engine/data/demands/session-finished.yaml:209: lit: tickets.finish_apply
- `tickets.freezep` — X1；ai_new/modules/agent/tickets/__init__.py:305: out = ctx.api.call("tickets.freezep", {
- `tickets.newid` — X1；ai_new/modules/agent/tickets/__init__.py:457: fresh = ctx.api.call("tickets.newid", {
- `tickets.stale` — X1；ai_new/modules/agent/tickets/__init__.py:685: verdict = ctx.api.call("tickets.stale", {
- `tickets.unfreezep` — X1；ai_new/modules/agent/tickets/__init__.py:339: out = ctx.api.call("tickets.unfreezep", {
- `tickets.validate_project` — X1；ai_new/modules/agent/tickets/__init__.py:424: vproj = ctx.api.call("tickets.validate_project", {
- `timer.pause` — X1；ai_new/modules/agent/secretary/__init__.py:108: ("timer_pause", "timer.pause", "tool_timer_pause_desc", [
- `timer.resume` — X1；ai_new/modules/agent/secretary/__init__.py:110: ("timer_resume", "timer.resume", "tool_timer_resume_desc", [
- `tools.execute` — X1；ai_new/modules/agent_common/react/__init__.py:319: out = await ctx.api.acall("tools.execute", {

### event（3）

- `channel.posted` — X1；ai_new/modules/agent_common/demand_engine/data/demands/web-chat-reply.yaml:5: 'on': [channel.posted]
- `secretary.queued` — X1；ai_new/modules/agent_common/demand_engine/data/demands/secretary-autoflush.yaml:6: 'on': [secretary.queued]
- `sessions.finished` — X1；ai_new/modules/agent_common/demand_engine/data/demands/session-finished.yaml:5: 'on': [sessions.finished]

### errcode（41）

- `bad_body` — X3；ai_new/modules/agent_common/http/private/_server.py:333: self._json_error(ctx.ApiError("请求体必须是对象",
- `bad_calls` — X3；ai_new/modules/agent_common/demand_engine/__init__.py:37: raise ctx.ApiError("calls 必须是列表", code="bad_calls", status=400)
- `bad_framing` — X3；ai_new/modules/agent_common/http/private/_server.py:300: self._json_error(ctx.ApiError("不支持分块传输", code="bad_framing", status=400))
- `bad_id` — X3；ai_new/modules/agent_common/demand_engine/__init__.py:18: raise ctx.ApiError("id 必须是非空字符串", code="bad_id", status=400)
- `bad_input` — X3；ai_new/modules/agent_common/demand_engine/__init__.py:23: raise ctx.ApiError("input 必须是对象", code="bad_input", status=400)
- `bad_json` — X3；ai_new/modules/agent_common/http/private/_server.py:325: self._json_error(ctx.ApiError("请求体不是合法 YAML",
- `bad_params` — X3；ai_new/modules/agent_common/demand_engine/__init__.py:210: raise ctx.ApiError("params 必须是对象", code="bad_params", status=400)
- `bad_path` — X3；ai_new/modules/agent_common/http/private/_server.py:140: self._json_error(ctx.ApiError(
- `bad_payload` — X3；ai_new/modules/agent_common/api/private/_registry.py:194: raise self.ctx.ApiError(
- `bad_request` — X3；ai_new/modules/agent/sessions/__init__.py:90: raise ctx.ApiError("会话读取缺少 path 或 id", code="bad_request", status=400)
- `bad_transport` — X3；ai_new/modules/agent_common/api/private/_transport.py:67: raise self.ctx.ApiError("未知通信通道: %s (route %s)" % (kind, route),
- `config_invalid` — X3；ai_new/modules/agent_common/react/__init__.py:495: raise ctx.ApiError("sessions.react_cap 未配置或非正数：%r；轮次上限必须显式配置"
- `data_fail` — X3；ai_new/modules/agent_common/demand_engine/__init__.py:298: raise ctx.ApiError("%s：%s" % (name, val), code="data_fail", status=502)
- `idem_abandoned` — X3；ai_new/modules/agent/sessions/__init__.py:543: raise ctx.ApiError("会话创建已中止，需人工处置", code="idem_abandoned", status=409)
- `idem_ghost` — X3；ai_new/modules/agent/tickets/__init__.py:379: raise ctx.ApiError("原单已不在，需人工核对", code="idem_ghost", status=409)
- `idem_in_flight` — X3；ai_new/modules/agent/tickets/__init__.py:382: raise ctx.ApiError("同一建单请求正在进行", code="idem_in_flight", status=409)
- `internal_call_unregistered` — X3；ai_new/modules/agent_common/api/private/_registry.py:342: raise self.ctx.ApiError(
- `internal_route` — X3；ai_new/modules/agent_common/http/private/_server.py:259: self._json_error(ctx.ApiError("该能力不对外: %s" % name,
- `invalid_script` — X3；ai_new/modules/agent_common/store/private/_panel.py:892: raise ctx.ApiError("非法 scripts 清单路径: %r" % (raw,),
- `lease_expired` — X3；ai_new/modules/agent/nodes/private/_pure.py:245:        return {"ok": False, "code": "lease_expired"}
- `method_not_allowed` — X3；ai_new/modules/agent_common/http/private/_server.py:147: self._json_error(ctx.ApiError(
- `module_call_forbidden` — X3；ai_new/modules/agent_common/api/private/_registry.py:348: raise self.ctx.ApiError(
- `no_asset` — X3；ai_new/modules/agent/web/private/_panel.py:44: raise ctx.ApiError("资源不存在: %s" % rel, code="no_asset", status=404)
- `no_demand` — X3；ai_new/modules/agent_common/demand_engine/private/_engine.py:690: raise self.ctx.ApiError("需求不存在: %s" % demand_id, code="no_demand", status=404)
- `no_effect_context` — X3；ai_new/modules/agent_common/api/private/_registry.py:308: raise self.ctx.ApiError(
- `no_route` — X3；ai_new/modules/agent_common/api/private/_registry.py:354: raise self.ctx.ApiError("API 不存在: %s" % name, code="no_route", status=404)
- `no_tool` — X3；ai_new/modules/agent_common/tools/__init__.py:432: raise ctx.ApiError(tpl.format(name=name) if tpl else "", code="no_tool", status=404)
- `no_view` — X3；ai_new/modules/agent_common/demand_engine/__init__.py:238: raise ctx.ApiError("视图不存在：" + (requested or "（空）"), code="no_view", status=404)
- `not_callable` — X3；ai_new/modules/agent_common/demand_engine/private/_engine.py:660: raise self.ctx.ApiError("需求不按名调用: %s" % demand_id,
- `not_found` — X3；ai_new/modules/agent/sessions/__init__.py:429: raise ctx.ApiError("会话不存在：" + sid, code="not_found", status=404)
- `not_stream` — X3；ai_new/modules/agent_common/http/private/_server.py:352: self._json_error(ctx.ApiError("%s 不是流式路由" % name,
- `path_escape` — X3；ai_new/modules/agent/web/private/_panel.py:19: raise ctx.ApiError("路径越界: %s" % rel, code="path_escape", status=403)
- `payload_too_large` — X3；ai_new/modules/agent_common/http/private/_server.py:319: self._json_error(ctx.ApiError("请求体过大", code="payload_too_large", status=413))
- `platform_caller_unregistered` — X3；ai_new/modules/agent_common/api/private/_registry.py:326: raise self.ctx.ApiError(
- `remote_error` — X3；ai_new/modules/agent_common/api/private/_transport.py:145: raise self.ctx.ApiError("本地 socket 调用失败: %s (%s)" % (route, exc),
- `remote_timeout` — X3；ai_new/modules/agent_common/api/private/_transport.py:214: raise self.ctx.ApiError("共享内存锁等待超时: %s (%s)" % (route, exc),
- `role_disabled` — X3；ai_new/modules/agent/sessions/__init__.py:562: raise ctx.ApiError(guard, code="role_disabled", status=403)
- `script_not_found` — X3；ai_new/modules/agent_common/store/private/_panel.py:904: raise ctx.ApiError("scripts 清单文件不存在: %s" % rel,
- `ticket_ambiguous` — X3；ai_new/modules/agent/tickets/__init__.py:133: raise ctx.ApiError("工单 %s 同时挂在多个项目下（%s），拒绝按猜测定位"
- `tool_unavailable` — X3；ai_new/modules/agent_common/tools/__init__.py:442: raise ctx.ApiError(tpl.format(name=name) if tpl else tpl,
- `unauthorized` — X3；ai_new/modules/agent_common/http/private/_server.py:218: self._json_error(ctx.ApiError("未登录或会话已失效",

## 2. 平台豁免（exempt）

- `route:sessions.active_same_role` — X2；仅在路由契约、注册元组、capability-routes 台账和测试中出现；生产代码无 api.call/acall、需求 call/send 或前端消费点，外部不可观测。
- `errcode:bad_thing` — X3；仅测试桩 code= 命中，无生产抛出/返回点；HTTP 响应边界没有该码的生产赋值来源，属内部测试诊断码，外部不可观测。
- `errcode:forbidden` — X3；仅测试桩 code= 命中，无生产抛出/返回点；HTTP 响应边界没有该码的生产赋值来源，属内部测试诊断码，外部不可观测。
- `errcode:spec_broken` — X3；仅测试桩 code= 命中，无生产抛出/返回点；HTTP 响应边界没有该码的生产赋值来源，属内部测试诊断码，外部不可观测。
- `errcode:timeout` — X3；门禁枚举到的 code="timeout" 仅来自测试桩 test_idem.py:73；生产侧 _rsync.py:104/119 虽有 dict code，但全仓无 import/call，且 exec.run 超时只写 killed="timeout" 而非响应 code。追不到 HTTP 响应体或事件 payload 的 code 赋值点，当前外部不可观测。

## 3. 人工复核（manual）

- `errcode:archive_companion_missing` — X3；ArchiveCorrupt.code 只挂在异常对象上；该异常不是 ctx.ApiError，_json_error 兜底为 internal（_server.py:459-465），但需求 yaml 又承诺三类明确错误码。HTTP 响应体是否保留该码存在证据冲突，需人工确认异常类型/响应映射后再定 declare/exempt。
- `errcode:archive_corrupt` — X3；ArchiveCorrupt.code 只挂在异常对象上；该异常不是 ctx.ApiError，_json_error 兜底为 internal（_server.py:459-465），但需求 yaml 又承诺三类明确错误码。HTTP 响应体是否保留该码存在证据冲突，需人工确认异常类型/响应映射后再定 declare/exempt。
- `errcode:archive_index_missing` — X3；ArchiveCorrupt.code 只挂在异常对象上；该异常不是 ctx.ApiError，_json_error 兜底为 internal（_server.py:459-465），但需求 yaml 又承诺三类明确错误码。HTTP 响应体是否保留该码存在证据冲突，需人工确认异常类型/响应映射后再定 declare/exempt。

## 4. 收尾门禁

- Windows 目标命令（待 `E:\AI\hive-ai` 环境恢复后补跑）：`python scripts\gate_spec_conformance.py; "exit=$LASTEXITCODE"`。
- 本轮在精确 HEAD 的 Linux 只读克隆执行等价命令：

```text
$ python scripts/gate_spec_conformance.py; echo exit=$?
exit=1
UNDECL route    artifacts.written（没有需求声明它）
UNDECL route    asr.present（没有需求声明它）
UNDECL route    asr.validate（没有需求声明它）
UNDECL route    auth.build_session（没有需求声明它）
UNDECL route    auth.credentials_ok（没有需求声明它）
UNDECL route    auth.password_check（没有需求声明它）
UNDECL route    auth.session_view（没有需求声明它）
UNDECL route    channel.make（没有需求声明它）
UNDECL route    channel.since（没有需求声明它）
UNDECL route    channel.split（没有需求声明它）
RED unstructured 从 7305 涨到 7755（棘轮只许降）
GATE FAIL
```
