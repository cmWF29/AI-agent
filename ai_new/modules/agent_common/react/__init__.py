"""Compute ReAct message and tool formats. The react-run demand owns the loop."""
from __future__ import annotations

import asyncio

from .private import _pure


def _msg_tpl(ctx):
    """消息模板表：react 模块自己的 data，读不到就退化成空。"""
    row = ctx.api.call("store.read", {
        "module": "agent_common/react", "path": "messages.yaml"}, caller=None)
    return row.get("value") or {}


def setup(ctx):
    for name, fn in [
        ("react.schemas", _pure.schemas),
        ("react.assistant", _pure.assistant),
        ("react.toolnames", _pure.toolnames),
        ("react.args", _pure.args),
        ("react.toolmsg", _pure.toolmsg),
        ("react.result", _pure.result),
        ("react.context_view", _pure.context_view),
        ("react.checkpoint", _pure.checkpoint),
        ("react.classify_tool", _pure.classify_tool),
        ("react.parse_final", _pure.parse_final),
        ("react.summarize", _pure.summarize),
        ("react.strip_fence", _pure.strip_fence),
        ("react.extract_json", _pure.extract_json),
        ("react.attach_protocol", _pure.attach_protocol),
    ]:
        ctx.api.register(name, lambda payload, fn=fn: fn(payload), module="react")
    ctx.api.register("react.run", _route_run, "Run the model and tool exchange loop.", module="react")
    return True


def _tool_threshold(ctx, payload):
    if payload.get("tool_output_chars"):
        return int(payload.get("tool_output_chars"))
    row = ctx.api.call("config.get",
        {"key": "sessions.context.tool_output_chars"}, caller=None)
    return int(row.get("value"))


def _cfg_int(ctx, key, default=0):
    """读整型配置；缺省或坏值给显式默认，避免把 0 当“开启”。"""
    row = ctx.api.call("config.get", {"key": key}, caller=None).get("value")
    try:
        return int(row)
    except (TypeError, ValueError):
        return default


def _fill(ctx, tpl, **kw):
    """消息模板填参：坏模板退回原文，不把整轮对话打成失败。

    模板是操作者维护的数据；缺键或多一个花括号属于数据错误，不是运行时错误。
    降级只影响文案（占位符原样可见），异常语义交给 ``codec.fill`` 的 ok/bad。
    """
    if not tpl:
        return ""
    return ctx.codec.fill({"tpl": str(tpl), "kw": kw}).get("text") or ""


def _argv_head(targs):
    """工具参数里的 argv 头：只认字符串数组，字符串不当命令看。

    ``argv`` 是字符串时按字符取 [0] 会拿到 'i'，git 动作就漏掉分支证据；
    这里与 tools 的入参收口同口径：形状不对就是没有 argv。
    """
    raw = (targs or {}).get("argv")
    argv = [str(a) for a in raw] if isinstance(raw, (list, tuple)) else []
    return argv, (argv[0] if argv else "")


async def _fold_turn(ctx, payload, messages, gate):
    """让同一个 LLM 压缩轮内旧工具往返：只喂非 system 内容，产出接续状态摘要。

    系统提示词不参与压缩、也不被改写；压缩结果只替换轮内旧 assistant/tool 轨迹，
    最近工具轮次仍原样保留，保证 tool_call_id 配对。

    返回 (摘要, 用量)：压缩也是真实 LLM 调用，它的 token 账必须随轮累计。
    """
    tpl = _msg_tpl(ctx)
    instruction = tpl.get("compact_instruction") or ""
    if not instruction:
        return "", None
    chars = _cfg_int(ctx, "sessions.context.state_chars", 1600)
    body = [m for m in messages if m.get("role") != "system" and m.get("kind") not in _pure.REFERENCE_KINDS]
    body = body + [{"role": "user", "content": _fill(ctx, instruction, chars=chars)}]
    answer = await ctx.runtime.acall("llm-chat", {
        "base_url": payload.get("base_url"),
        "api_key": payload.get("api_key"),
        "model": payload.get("model"),
        "cancel": gate,
        "messages": body,
        "tools": []})
    if not isinstance(answer, dict) or answer.get("ok") is False:
        return "", None
    if answer.get("finish") not in (None, "stop") or answer.get("tool_calls"):
        return "", answer.get("usage")
    text = ctx.api.call("react.strip_fence",
                        {"text": answer.get("content")}, caller=None).get("text") or ""
    text = text.strip()
    return (text[:chars] if text else ""), answer.get("usage")


def _logs_paths(ctx):
    row = ctx.api.call("config.get", {"key": "logs.paths"}, caller=None)
    return row.get("value") or {}


def _stage_parsed(ctx, calls):
    """识别阶段迁移调用：单独一条 stage_transition 才有效；其它组合一律回错给模型自修。"""
    moves = []
    for call in calls or []:
        fn = (call or {}).get("function") or {}
        if fn.get("name") == "stage_transition":
            moves.append(call)
    if not moves:
        return None
    if len(calls or []) != 1:
        return {"bad": "stage_transition_alone", "reply": ""}
    fn = (moves[0] or {}).get("function") or {}
    raw = fn.get("arguments")
    val = raw if isinstance(raw, dict) else ctx.api.call(
        "codec.json_decode", {"text": raw}, caller=None).get("value")
    if not isinstance(val, dict):
        return {"bad": "bad_arguments", "reply": ""}
    return {"bad": "", "reply": val.get("reply") or "",
            "summary": val.get("summary") or "", "to": val.get("to") or "",
            "verdict": val.get("verdict") or "",
            "checklist": val.get("checklist") or [],
            "violations": val.get("violations") or [],
            "questions": val.get("questions") or []}


def _blocked_parsed(ctx, calls):
    """识别 report_blocked 调用：单独一条才有效；证据核验在主循环按失败账本做。

    形状与 _stage_parsed 对齐：坏调用回 bad 让模型自修，合法调用回码与说明。"""
    hits = []
    for call in calls or []:
        fn = (call or {}).get("function") or {}
        if fn.get("name") == "report_blocked":
            hits.append(call)
    if not hits:
        return None
    if len(calls or []) != 1:
        return {"bad": "report_blocked_alone", "reply": "", "code": ""}
    fn = (hits[0] or {}).get("function") or {}
    raw = fn.get("arguments")
    val = raw if isinstance(raw, dict) else ctx.api.call(
        "codec.json_decode", {"text": raw}, caller=None).get("value")
    if not isinstance(val, dict):
        return {"bad": "bad_arguments", "reply": "", "code": ""}
    return {"bad": "", "reply": val.get("reply") or "", "code": val.get("code") or ""}


def _auto_summary(prev, reply, cap=1200):
    """没有模型摘要时由运行时收口：保留上一段摘要，再拼本轮正文尾部。"""
    text = str(reply or "").strip()
    if not text:
        return prev
    merged = ((prev or "") + "\n" + text).strip()
    return merged[-cap:] if cap > 0 else merged

def _cfg_list(ctx, key):
    """配置里的字符串列表；没配或类型不对给空表，由调用方决定空表的含义。"""
    value = ctx.api.call("config.get", {"key": key}, caller=None).get("value")
    return [str(x) for x in value if str(x)] if isinstance(value, list) else []


async def _git_run(ctx, root, argv, stdin_text=""):
    """在项目根跑一条只读 git 命令，回输出文本；失败、被截断都回 None。"""
    try:
        res = await ctx.api.acall("exec.run", {
            "argv": ["git", "-C", root] + argv, "stdin": stdin_text, "timeout": 30},
            caller=None)
    except Exception:  # noqa: BLE001 —— 取证失败不掀翻循环，调用方标 unchecked
        return None
    if not isinstance(res, dict) or res.get("ok") is not True or res.get("truncated"):
        return None
    return str(res.get("out") or "")


def _git_root(ctx, session):
    """会话项目的仓库根；没有项目根回空串（各取证点据此判“取不到”）。

    只有 exec 能起进程；项目根由 projects.workspace 解析，react 不拼路径。
    """
    try:
        ws = ctx.api.call("projects.workspace", {
            "id": session.get("project") or "", "ticket": session.get("ticket") or "",
            "cwd": ""}, caller=None) or {}
    except Exception:  # noqa: BLE001 —— 没有项目根的会话同样取不到证据
        return ""
    if ws.get("ok") is False:
        return ""
    return str(ws.get("root") or "")


async def _git_branch(ctx, session):
    """仓库当前工作分支；取不到回空串。分支证据只认这个真实状态。"""
    root = _git_root(ctx, session)
    if not root:
        return ""
    text = await _git_run(ctx, root, ["rev-parse", "--abbrev-ref", "HEAD"])
    if text is None:
        return ""
    return str(ctx.api.call("library.git_branch", {"text": text},
                            caller=None).get("branch") or "")


async def _git_snapshot(ctx, session):
    """会话项目工作区的 git 快照：状态项 + 变更文件的内容指纹；取不到回 None。
    """
    root = _git_root(ctx, session)
    if not root:
        return None
    text = await _git_run(ctx, root, ["status", "--porcelain=v1", "-z", "--untracked-files=all"])
    if text is None:
        return None
    entries = ctx.api.call("library.git_status_entries", {"text": text},
                           caller=None).get("entries") or []
    entries = [str(x) for x in entries]
    paths = ctx.api.call("library.git_hash_paths", {"entries": entries},
                         caller=None).get("paths") or []
    fingerprints = {}
    if paths:  # 没有变更文件就不必起 hash-object
        prints = await _git_run(ctx, root, ["hash-object", "--stdin-paths"],
                                "\n".join(str(x) for x in paths))
        if prints is None:
            return None
        fingerprints = ctx.api.call("library.git_fingerprints", {
            "paths": paths, "text": prints}, caller=None).get("fingerprints")
    if fingerprints is None:  # 指纹表作废：宁可标“未核”，不退化成只看状态项
        return None
    return {"entries": entries, "fingerprints": fingerprints}


async def _ensure_stage_baseline(ctx, session):
    """每轮开始、动作发生前，给当前阶段留一份工作区快照（换阶段才重取）。

    只读阶段“是否改了源码”要在迁移时与这份快照做差；快照若等到迁移时才留，
    本阶段之前的动作就全被漏掉。
    """
    meta = session.setdefault("meta", {})
    base = meta.get("stage_baseline")
    stage = str(meta.get("stage") or "")
    if isinstance(base, dict) and base.get("stage") == stage:
        return
    now = await _git_snapshot(ctx, session)
    if now is None:
        meta.pop("stage_baseline", None)
    else:
        meta["stage_baseline"] = dict(now, stage=stage)


async def _stage_workspace_evidence(ctx, session):
    """只读阶段的工作区变更证据：现状减去阶段快照，再去掉运行数据目录。

    不看文件后缀：真实仓库工作区在本阶段多出或变化了什么，就以什么为证。
    取不到证据（git 不可用、不是仓库、会话没有项目根、没有快照）时不判违规，
    但带 unchecked 如实回给状态机，不冒充“已核实未改”。
    """
    meta = session.setdefault("meta", {})
    stage = str(meta.get("stage") or "")
    now = await _git_snapshot(ctx, session)
    if now is None:
        return {"changes": [], "unchecked": "git_unavailable"}
    base = meta.get("stage_baseline")
    if not isinstance(base, dict) or base.get("stage") != stage:
        meta["stage_baseline"] = dict(now, stage=stage)
        return {"changes": [], "unchecked": "no_baseline"}
    out = ctx.api.call("library.workspace_changes", {
        "baseline": base.get("entries") or [], "current": now.get("entries") or [],
        "base_fp": base.get("fingerprints") or {}, "cur_fp": now.get("fingerprints") or {},
        "exclude": _cfg_list(ctx, "library.data_exclude")}, caller=None) or {}
    return {"changes": [str(x) for x in (out.get("changes") or [])], "unchecked": ""}


async def _exec_tool(ctx, fn, targs, session, contract=None, stage_prev=""):
    """单条工具执行：注册表命中直跑；占位需求回退；工具报错归一成观察结果，不掀翻整轮。

    协程内 await 工具路由；子进程/外部调用走异步子进程与流，等待期挂起事件循环
    而不占线程。只负责取回结果，写盘与消息组装由主循环串行收口。
    """
    try:
        name = str(fn.get("name") or "")
        selected = (session.get("catalog") or {}).get(name, {})
        binding = selected.get("binding") if selected.get("module") == "project_command" else None
        if name in ("shell", "artifact_write") or binding:
            meta = session.get("meta") or {}
            stage = str(meta.get("stage") or stage_prev or "")
            if stage:
                argv, argv0 = _argv_head(targs)
                if binding:
                    argv = binding["argv"] + argv
                    argv0 = argv[0]
                # 只有 git 动作需要分支证据：一次 rev-parse 远比重跑一条写命令便宜。
                branch = await _git_branch(ctx, session) if argv0 == "git" else ""
                guard = ctx.api.call("library.stage_forbidden", {
                    "contract": contract or {},
                    "stage": stage,
                    "tool": "shell" if binding else name,
                    "argv": argv,
                    "path": (targs or {}).get("path") or "",
                    "commands": meta.get("stage_commands") or [],
                    "artifacts": meta.get("stage_artifacts") or [],
                    "data_exclude": _cfg_list(ctx, "library.data_exclude"),
                    "branch": branch,
                    "main_branches": _cfg_list(ctx, "library.main_branches"),
                    "ticket": session.get("ticket") or "",
                    "role": session.get("role") or "",
                    "roles": session.get("roles") or []}, caller=None)
                hits = guard.get("hits") or []
                if hits:
                    tpl = _msg_tpl(ctx).get("stage_action_forbidden") or ""
                    text = _fill(ctx, tpl, stage=stage,
                                 hits="；".join(str(x) for x in hits),
                                 next="、".join(guard.get("next") or []) or "-")
                    return {"ok": False, "code": "stage_forbidden", "error": text,
                            "stage": stage, "next": guard.get("next") or []}
        out = await ctx.api.acall("tools.execute", {
            "name": fn.get("name"), "args": targs, "defer": True,
            "session": session}, caller=None)
        if isinstance(out, dict) and out.get("deferred"):
            if session.get("serial_executor"):
                result = await ctx.api.acall("demand_engine.run", {
                    "id": out["demand"], "input": out.get("input") or {}}, caller=None)
                out = result.get("result", result)
                if isinstance(out, dict):
                    out = dict(out)
                    if result.get("ok") is False:
                        out["ok"] = False
                    elif result.get("ok") is True:
                        out.setdefault("ok", True)
            else:
                out = await ctx.runtime.acall(out.get("demand"), out.get("input") or {})
        if session.get("tool_request") and session.get("format_tool") == name:
            session["tool_receipt"] = dict(owner=session["tool_owner"], request=session["tool_request"],
                                           tool=name, executed=True,
                                           ok=out["ok"] if isinstance(out, dict) and type(out.get("ok")) is bool else None)
        return out
    except ctx.ApiError as exc:
        # 工具报错要作为观察结果回给模型，让它自己纠错，不能掀翻整轮
        return {"ok": False, "error": exc.message, "code": exc.code}
    except Exception as exc:  # noqa: BLE001 —— 未归一的工具异常同样只能变成观察结果
        # 只有 BaseException（协程取消/进程退出）才允许穿透；普通异常不能打断同轮其它工具。
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc),
                "code": type(exc).__name__}


def _rel_path(ctx, tpl, fallback, **kw):
    """路径模板填参：值为空的段整段去掉（未归属项目时不会拼出 projects//tickets/…）。

    路径决定数据落点，所以坏模板退回 fallback 而不是把 ``{fid`` 原样当目录名。
    """
    if tpl:
        if "{project}" in tpl and not kw.get("project"):
            tpl = tpl.replace("projects/{project}/", "").replace("projects/{project}", "")
        got = ctx.codec.fill({"tpl": tpl, "kw": kw})
        if not got.get("ok"):
            return fallback
        rel = (got.get("text") or "").strip("/")
        while "//" in rel:
            rel = rel.replace("//", "/")
        if rel:
            return rel
    return fallback


def _page_history(ctx, session, messages, step):
    capacity = session.get("capacity_tokens")
    usage = session.get("last_usage") or {}
    if "sources" not in session or not capacity or not usage.get("total_tokens"):
        return messages
    if session.get("inline_request") and "context" not in session.get("format_candidates", []):
        return messages
    reserve = max(session.get("peak_reply", 0), usage.get("completion_tokens", 0))
    session["peak_reply"] = reserve
    start = next((i for i in reversed(range(len(messages))) if messages[i].get("tool_calls")), None)
    if start is None:
        return messages
    recent = messages[start+1:]
    extra = sum(len(m.get("content", "").encode("utf8")) for m in recent)
    if usage["total_tokens"] + extra + reserve < capacity:
        return messages
    args_size = sum(len(str((c.get("function") or {}).get("arguments", "")).encode("utf8"))
                    for c in messages[start]["tool_calls"])
    page_current = args_size > max(reserve, capacity - usage["total_tokens"])
    head = messages if page_current else messages[:start]
    prior = [m for m in head if m.get("tool_calls") or m["role"] == "tool" or m.get("kind") == "history-ref"]
    if not prior:
        return messages
    body = [{k: m[k] for k in ("role", "content", "tool_calls", "tool_call_id", "name") if k in m}
            for m in prior]
    encoded = ctx.api.call("codec.json_encode", {"value": body}, caller=None)["text"]
    stored = _stash_tool_output(ctx, session, "", encoded, 0, "history-%d" % step)
    if not stored.get("stashed"):
        return messages
    ids = {id(m) for m in prior}
    keep = [m for m in head if id(m) not in ids]
    content = stored["content"]
    if page_current:
        results = [dict(tool=m.get("name"), result=m["content"]) for m in recent if m["role"] == "tool"]
        if session.get("inline_request"):
            ref = ctx.api.call("codec.json_decode", {"text": content}, caller=None).get("value") or {}
            short_calls = []
            for item in messages[start]["tool_calls"]:
                source = {"arguments_source": ref.get("source"), "tool_call_id": item.get("id")}
                pointer = ctx.api.call("codec.json_encode", {"value": source}, caller=None)["text"]
                short_calls.append(dict(item, function=dict(item["function"], arguments=pointer)))
            return keep + [dict(messages[start], tool_calls=short_calls)] + recent
        content += "\n" + ctx.api.call("codec.json_encode", {"value": results}, caller=None)["text"]
    keep.append(dict(role="assistant", kind="history-ref", content="Archived tool exchange\n" + content))
    return keep if page_current else keep + messages[start:]


def _save_source(ctx, session, key, text):
    digest = ctx.api.call("codec.digest", {"text": text}, caller=None)["hex"]
    body = ctx.api.call("codec.json_encode", {"value": {"text": text}}, caller=None)["text"]
    path = "context/" + digest + ".json"
    written = ctx.api.call("store.write_text", {"module": "agent/logs", "path": path, "text": body}, caller=None)
    if written.get("ok") is False:
        raise ctx.ApiError("Could not store tool output.", code="context_write", status=500)
    size = dict(chars=len(text), lines=text.count("\n") + int(bool(text) and not text.endswith("\n")),
                bytes=len(text.encode("utf8")))
    session["sources"][key] = dict(size, digest=digest)
    return dict(source=key, **size), path


def _describe_receipt(ctx, session, key, result):
    info = {k: result[k] for k in ("ok", "code", "truncated", "dropped_chars")
            if isinstance(result, dict) and k in result}
    if info.get("ok") is False and isinstance(result.get("error"), str):
        info["error"] = result["error"][:320]
    if isinstance(result, dict) and "out" in result and "err" in result:
        for field in ("out", "err"):
            text = result[field]
            if isinstance(text, str) and text:
                ref, _ = _save_source(ctx, session, key + "/" + field, text)
                info[field] = dict(retained=ref, omitted_chars=result.get("dropped_chars", {}).get(field, 0))
        if result.get("truncated"):
            info["notice"] = "Output is incomplete. Read the original by range or measure it at the source."
    return info


def _stash_tool_output(ctx, session, call_id, text, threshold, stamp="", *, result=None):
    """工具输出分级：超限先落 ticket 层日志，回路径与读取提示；落盘失败兜底全文回填。"""
    cls = ctx.api.call("react.classify_tool",
                       {"content": text, "threshold": threshold}, caller=None)
    if not cls.get("large"):
        return {"content": text, "stashed": False}
    session = session or {}
    if "sources" in session:
        if "catalog" in session and "context" not in session["catalog"]:
            return {"content": text, "stashed": False, "fallback": "reader_unavailable"}
        key = "tool/%s/%s" % (session["attempt"], stamp)
        ref, path = _save_source(ctx, session, key, text)
        entry = dict(source=key, tool="context", action="read",
                     receipt_json={k: v for k, v in ref.items() if k != "source"})
        entry.update(_describe_receipt(ctx, session, key, result))
        if not stamp.startswith("history-"):
            session["result_source"] = key
        if isinstance(result, dict) and "effects" in result:
            receipt = {k: v for k, v in result.items() if k != "effects"}
            compact = ctx.api.call("codec.json_encode", {"value": dict(entry, receipt=receipt)}, caller=None)["text"]
            if not ctx.api.call("react.classify_tool", {"content": compact, "threshold": threshold},
                                caller=None).get("large"):
                return {"content": compact, "stashed": True, "path": path, "size": len(text)}
        return {"content": ctx.api.call("codec.json_encode", {"value": entry}, caller=None)["text"],
                "stashed": True, "path": path, "size": len(text)}
    fid = call_id or ("out-%s" % (stamp or "x"))
    project = session.get("project") or ""
    ticket = session.get("ticket") or ""
    pt = _logs_paths(ctx).get("tool") or ""
    rel_path = _rel_path(ctx, pt, "%s/%s" % (ticket, fid),
                         project=project, ticket=ticket, fid=fid)
    body_effect = {"kind": "write_text", "module": "agent/logs",
                   "path": rel_path, "text": text}
    rec = ctx.api.call("logs.record", {
        "path": rel_path, "kind": "tool", "layer": "ticket",
        "project": project, "ticket": ticket, "name": fid}, caller=None)
    # body_effect 恒在，效果清单不会为空，无需再判空。
    effects = [body_effect] + (rec.get("effects") or [])
    res = ctx.runtime.apply({"effect": effects}) or {}
    applied = res.get("applied") or []
    # 单条写盘失败会被 apply 记成 {ok:false}；任一失败就不能给模型假路径，回退全文回填。
    applied_ok = not any(isinstance(a, dict) and a.get("ok") is False for a in applied)
    if not applied_ok:
        return {"content": text, "stashed": False, "fallback": "write_failed"}
    tpl = _msg_tpl(ctx).get("stash_note") or ""
    note = _fill(ctx, tpl, size=cls.get("size"), path=rel_path)
    return {"content": note, "stashed": True, "path": rel_path,
            "rel_path": rel_path, "size": cls.get("size")}


def _archive_wire(ctx, session, wire, ref_base, at):
    """报文只留指针；原文编码成行交给需求层随本轮旁路文件落盘，能力本身不写盘。"""
    if not isinstance(wire, dict) or not wire:
        return None, ""
    sid = str(session.get("id") or "")
    wid = "%s:%s" % (sid, session.get("inline_request") or at)
    ptr = _pure.wire_pointer({"wire": wire, "id": wid, "ref": ref_base})
    line = ctx.api.call("codec.json_encode", {
        "value": {"id": wid, "wire": wire}}, caller=None)
    return ptr, (line.get("text") or "") + "\n"


def _checkpoint(ctx, session, path, messages, summary, steps):
    """轮内中间落盘：把当前累积消息/摘要/步数写回会话记录。失败不掀翻 ReAct 循环。

    路径由编排层（session-run）算好传入；react 不拼会话布局。写盘交 runtime 落地，
    能力自己不伸手。检查点只缩小崩溃窗口，跨轮接续仍以 summary 为准。
    """
    if not path or not (session or {}).get("id"):
        return
    try:
        now = ctx.api.call("clock.now", {}, caller=None)
        # 轮内人可能又发了消息：先读盘上最新记录，让检查点把这些追加保住，
        # 否则整段覆盖会把「运行中插入的人类发言」抹掉。
        latest = ctx.api.call("store.read", {
            "module": "agent/logs", "path": path}, caller=None).get("value")
        ckpt = ctx.api.call("react.checkpoint", {
            "rec": session, "messages": messages, "summary": summary,
            "steps": steps, "now": now.get("ts"), "latest": latest}, caller=None)
        ctx.runtime.apply({"effect": {"kind": "write", "module": "agent/logs",
                                      "path": path, "value": ckpt}})
    except Exception as exc:  # noqa: BLE001 —— 检查点失败不中断本轮，收尾仍会整段写盘
        # 失败必须留痕：以前完全 pass，崩溃后只能看到“消息停在半截”，查不出是写盘被拒。
        # 记在会话快照里随收尾落盘，下轮读记录就能看到窗口内检查点没写成。
        meta = session.setdefault("meta", {})
        prev = meta.get("checkpoint_failed") or {}
        meta["checkpoint_failed"] = {
            "count": int(prev.get("count") or 0) + 1,
            "error": "%s: %s" % (type(exc).__name__, exc)}


async def _observe(ctx, event, message):
    if not event:
        return
    calls = message.get("tool_calls") or []
    invoked = [(item.get("function") or {}).get("name") for item in calls]
    text = message.get("content")
    if not text and invoked:
        text = "Requested tools " + ", ".join(filter(None, invoked))
    if not text:
        return
    if not isinstance(text, str):
        text = ctx.api.call("codec.json_encode", {"value": text}, caller=None)["text"]
    observation = dict(event, role=message["role"], text=text, at=message.get("at"))
    if invoked:
        observation["calls"] = invoked
        observation["requests"] = [c.get("function") for c in calls]
    try:
        result = await ctx.api.acall("todos.observe", {"event": observation}, caller=None)
    except Exception as exc:
        result = dict(error=str(exc))
    if result.get("error"):
        message["observation_error"] = result["error"]


def _event(ctx, session):
    if not getattr(ctx, "cfg", {}).get("todos", {}).get("label_inquiry"):
        return {}
    return dict(project=session.get("project"), ticket=session.get("ticket"), session=session.get("id"))


def _observation(event, call):
    if not event:
        return {}
    fn = call.get("function") or {}
    return dict(event, tool=fn.get("name"), call_id=call.get("id"), arguments=fn.get("arguments"))


def _field_error(path, value, spec):
    kind = spec.get("type")
    types = {"array": (list,), "object": (dict,), "string": (str,), "number": (float, int),
             "integer": (int,), "boolean": (bool,)}
    if isinstance(kind, str) and kind in types and type(value) not in types[kind]:
        if kind == "array" and isinstance(value, str):
            return f"{path} is a quoted string. Pass the JSON array itself without surrounding quotes."
        return f"{path} expects a JSON {kind}."
    if spec.get("enum") and value not in spec["enum"]:
        return f"{path} must be one of {spec['enum']}."
    if kind == "array" and isinstance(spec.get("items"), dict) and spec["items"]:
        if len(value) < spec.get("minItems", 0):
            return f"{path} requires at least {spec['minItems']} item(s)."
        for index, item in enumerate(value):
            error = _field_error(f"{path}[{index}]", item, spec["items"])
            if error:
                return error
    if kind == "object":
        for field in spec.get("required", []):
            if field not in value:
                return f"Missing required field {path}.{field}."
        for field, child in spec.get("properties", {}).items():
            if field in value:
                error = _field_error(f"{path}.{field}", value[field], child)
                if error:
                    return error
    return ""


def _format_error(name, calls, params, decode, spec=()):
    if len(calls) != 1 or calls[0].get("function", {}).get("name") != name:
        names = [str(call.get("function", {}).get("name") or "<unnamed>") for call in calls]
        return f"Expected one call to {name}. Received {len(names)} ({', '.join(names)})."
    args = decode(calls[0]["function"].get("arguments"))
    if not isinstance(args, dict):
        return f"Expected a JSON object for {name} arguments."
    required = set(params["required"])
    allowed = set(params["properties"])
    for field in spec:
        variants = field.get("variants")
        if not variants:
            continue
        key = field["name"]
        choice = args.get(key)
        if not isinstance(choice, str) or choice not in variants:
            return f"Invalid or missing {key} for {name}. Choose one of {list(variants)}."
        variant = variants[choice]
        required.update(variant.get("required", []))
        allowed = required.union(variant.get("optional", []))
        name += "." + choice
    missing = sorted(required - args.keys())
    extra = sorted(args.keys() - allowed)
    issues = []
    if missing:
        issues.append("Missing required fields " + repr(missing) + ".")
    if extra:
        issues.append("Unexpected fields " + repr(extra) + ".")
        issues.append("Accepted fields " + repr(sorted(allowed)) + ".")
    if issues:
        return f"Invalid arguments for {name}. " + " ".join(issues)
    if name == "memory" and ("query" in args) == ("number" in args):
        return "Supply exactly one of query or number."
    if name == "repo_read" and ("path" in args) == ("argv" in args):
        return "Supply exactly one of path or argv."
    for field, value in args.items():
        error = _field_error(field, value, params["properties"].get(field, {}))
        if error:
            return error
    return ""


def _valid_calls(calls):
    if not isinstance(calls, (list, tuple)):
        return False
    seen = set()
    for call in calls:
        if not isinstance(call, dict) or not isinstance(call.get("function"), dict):
            return False
        key, name = call.get("id"), call["function"].get("name")
        if (not isinstance(key, str) or not key or not key.isprintable() or any(c.isspace() for c in key)
                or key in seen or not isinstance(name, str) or not name.strip()):
            return False
        seen.add(key)
    return True


def _legacy_diagnostic(out, name, schemas):
    if not isinstance(out, dict) or out.get("ok") is not False:
        return out
    fn = next((row["function"] for row in schemas if row["function"]["name"] == name), None)
    if not fn:
        return out
    params = fn["parameters"]
    names = [k if k in params.get("required", []) else "[" + k + "]" for k in params["properties"]]
    reason = out.get("error") or out.get("code") or "Operation failed."
    diagnostic = f"{name}: {str(reason).splitlines()[0]}\nUsage: {name}({', '.join(names)})"
    return dict(out, hive_diagnostic=diagnostic)


async def _route_run(ctx, payload):
    """ReAct 闭环：轮次循环、终止判断、工具回填都在能力内部，需求树只留一次调用。

    存档 messages 全量保留；发往上游的上下文视图只带 system + 滚动摘要 + 本轮指令，
    历史原始往返不进载荷。本轮新增往返在视图内可见，收口后并入滚动摘要。
    """
    session = payload.get("session") or {}
    archive = list(payload.get("messages") or [])
    path = payload.get("path") or ""
    summary = session.get("summary") or ""
    at0 = ctx.api.call("clock.now", {}, caller=None).get("ts")
    wire_ref = "wire/%s/%s.jsonl" % (str(session.get("id") or ""),
                                    str(at0).replace(":", "-").replace("/", "-"))
    if session.get("inline_request") and session.get("practice_id"):
        wire_ref = "wire/%s/practice-%s.jsonl" % (session["id"], session["practice_id"])
    elif session.get("tool_request"):
        wire_ref = "wire/%s/%s.jsonl" % (session["tool_request"], session["attempt"].rsplit("/", 1)[-1]
                                         if isinstance(session["attempt"], str) else session["attempt"])
    wire_lines = []
    memory_text = payload.get("memory_text") or ""
    handoff_text = payload.get("handoff_text") or ""
    view = ctx.api.call("react.context_view",
                        {"messages": archive, "summary": summary,
                         "memory_text": memory_text,
                         "handoff_text": handoff_text,
                         "stage": payload.get("stage_prev") or ""}, caller=None)
    if "inquiry_dispatch" not in session:
        proto_row = ctx.api.call("store.read_text", {
            "module": "agent_common/react", "path": "prompts/final-format.md"}, caller=None)
        view = ctx.api.call("react.attach_protocol", {
            "messages": view.get("messages") or [],
            "protocol": proto_row.get("value") or ""}, caller=None)
    # 额外系统注记（如会话待办、阶段提醒）由编排层算好传进来：react 不认识任何业务概念，
    # 只负责把它接到本轮视图尾部；没有就给空。
    messages = list(view.get("messages") or [])
    continuation = payload.get("continuation") or []
    for turn in continuation:
        if turn.get("role") not in ("assistant", "user") or not isinstance(turn.get("content"), str):
            raise ctx.ApiError("Expected a user or assistant text turn.", code="bad_request", status=400)
        messages.append(dict(role=turn["role"], content=turn["content"]))
    if "inquiry_dispatch" in session and session.get("observation_pair"):
        messages.extend(session["observation_pair"])
    extra = payload.get("extra")
    if isinstance(extra, dict) and (extra.get("content") or "").strip():
        if extra.get("kind") == "todo-context":
            index = next((i for i, m in enumerate(messages) if m.get("role") != "system"), len(messages))
            messages.insert(index, dict(extra, role="user", content="Recorded Todo state (reference only)\n" + extra["content"]))
        else:
            messages = messages + [extra]
    new_msgs = []
    # 账目跨轮累计：从会话已有账起加，收尾只落一份总账，不逐轮重算。
    usage_acc = dict((session.get("meta") or {}).get("usage") or {})
    # 失败账本从上一轮接续：总账是跨轮证据（report_blocked 靠它核验），streak 是连续计数。
    err_ledger = dict((session.get("meta") or {}).get("err_ledger") or {})
    err_streak = dict((session.get("meta") or {}).get("err_streak") or {})
    # ---- 再驱动门禁：机制锁（同签名循环/绑定错位/环境损坏）未解前不烧一轮模型 ----
    # PM 催办、巡检、resume 全部经此命中即转人工；人工插话在 sessions 侧解禁。
    hold = _pure.run_hold({"meta": session.get("meta") or {}})
    if hold.get("hold"):
        return ctx.api.call("react.result", {
            "messages": archive, "steps": 0, "cancelled": False,
            "failed": {"code": "redrive_held",
                       "error": _fill(ctx, _msg_tpl(ctx).get("redrive_held") or "",
                                      reason=hold.get("reason"))},
            "summary": summary, "summary_by_model": False, "new_messages": [],
            "stage": "", "stage_approved": False, "verdict": "",
            "checklist": [], "violations": [], "todos": session.get("todos"),
            "stage_actions": (session.get("meta") or {}).get("stage_actions") or [],
            "stage_artifacts": (session.get("meta") or {}).get("stage_artifacts") or [],
            "stage_commands": (session.get("meta") or {}).get("stage_commands") or [],
            "usage": usage_acc,
            "err_ledger": err_ledger, "err_streak": err_streak,
            "wire_path": "", "wire_text": ""}, caller=None)
    new_summary = summary
    summary_by_model = False
    new_stage = ""
    new_verdict = ""
    new_checklist, new_violations = [], []
    steps = 0
    done = False
    # 空转裁决结果：同签名错误连续重复到上限即不再继续（while 谓词收口，不是事后补救）。
    looped = False
    # 轮次上限是必需配置：缺失/非正数等于“永远零步”，静默跑完比报错更难查，
    # 所以这里显式失败，把配置错误留在需求调用点而不是变成一次空回复。
    cap = _cfg_int(ctx, "sessions.react_cap", 0)
    if cap <= 0:
        raise ctx.ApiError("Missing or nonpositive sessions.react_cap (%r). Set an explicit positive turn limit."
                           % cap, code="config_invalid", status=500)
    max_steps = payload.get("max_steps")
    if max_steps not in (None, ""):
        try:
            max_steps = int(max_steps)
        except (TypeError, ValueError):
            raise ctx.ApiError("Expected an integer for max_steps. Received %r." % (max_steps,),
                               code="bad_request", status=400)
        if max_steps > 0:
            cap = max_steps
    threshold = _tool_threshold(ctx, payload)
    compact_chars = _cfg_int(ctx, "sessions.context.compact_chars", 0)
    compact_keep = _cfg_int(ctx, "sessions.context.compact_keep", 2)
    # 空转治理参数：同签名失败连续多少次判循环、report_blocked 最少要几笔同签名证据。
    # 配置在 config.default.yaml 显式声明（需求显式化），这里只做安全回落。
    loop_guard = _cfg_int(ctx, "sessions.loop_guard.max_same_error", 3)
    report_min = _cfg_int(ctx, "sessions.loop_guard.report_min", 2)
    last_fold = 0
    schemas = ctx.api.call("react.schemas", {
        "tools": payload.get("tools"),
        "allow_stage": bool(payload.get("require_stage")),
        "stage_contract": payload.get("stage_contract") or {}}, caller=None)
    gate = payload.get("cancel") or {}
    cancelled = False
    failed = None
    # 快照必须早于本轮任何动作：只读阶段的改码取证以它为基线。
    await _ensure_stage_baseline(ctx, session)
    event = _event(ctx, session)
    dispatch = session.get("inquiry_dispatch")
    formatter = session.get("format_tool")
    candidates = set(session.get("format_candidates") or [])
    if dispatch is not None:
        offered = {t["name"] for t in payload.get("tools") or []}
        schemas = [s for s in schemas if s["function"]["name"] in offered]
        if formatter and (offered != {formatter} or len(schemas) != 1):
            raise ctx.ApiError("Expected the selected tool signature.", code="bad_request", status=400)
        if candidates and (formatter or not candidates.issubset({s["function"]["name"] for s in schemas})):
            raise ctx.ApiError("Expected the offered tool signatures and browse.", code="bad_request", status=400)
        event_id = dispatch.get("event_id")
        if event and event_id:
            event["occurrence"] = event_id
    if event and not formatter and not (dispatch and dispatch.get("continuing")):
        if dispatch is not None:
            text = session.get("inquiry_input")
            role = dispatch.get("input_role", "user")
        else:
            inputs = _pure.current_inputs(archive + continuation)
            text = inputs[-1].get("content") if inputs else ""
            role = "user"
        if text:
            await _observe(ctx, event, dict(role=role, content=text, at=at0))
    while not (steps >= cap or done or looped):
        if gate and ctx.runtime.cancelled(gate.get("id"), gate.get("since")):
            cancelled = True
            break
        if gate:
            ctx.runtime.stream_clear(gate.get("id"))
        # 失败账本注记每轮重建并强制注入：压缩把旧轨迹折掉也丢不了“同签名已失败 N 次，
        # 禁止重试”。这是协议的一部分，不是事后提醒——模型每轮都先看到失败证据。
        messages = [m for m in messages if (m or {}).get("kind") != "fail-ledger"]
        note = _pure.fail_note({"ledger": err_ledger,
                                "tpl": _msg_tpl(ctx).get("fail_ledger_note") or ""})
        if dispatch is None and (note.get("text") or "").strip():
            messages = messages + [{"role": "system", "kind": "fail-ledger",
                                    "content": note["text"]}]
        if not session.get("serial_executor"):
            messages = _page_history(ctx, session, messages, steps)
        answer = await ctx.runtime.acall("llm-chat", {
            "base_url": payload.get("base_url"),
            "api_key": payload.get("api_key"),
            "model": payload.get("model"),
            "cancel": gate,
            "messages": messages,
            "tools": schemas})
        if not isinstance(answer, dict):
            answer = {}
        # 用量账：只要上游回了 usage 就累计，被打断/报错的调用没有账就不计。
        usage_acc = _pure.acc_usage({"acc": usage_acc, "add": answer.get("usage")})
        if answer.get("ok") is False:
            if answer.get("wire"):
                _, line = _archive_wire(ctx, session, answer["wire"], wire_ref, at0)
                wire_lines.append(line)
            # 后端没交答复（报错或被打断）：这一轮没有可交付的内容，不写半截消息
            failed = answer
            cancelled = (answer.get("killed") == "cancelled"
                         or (bool(gate) and ctx.runtime.cancelled(gate.get("id"), gate.get("since"))))
            break
        calls = answer.get("tool_calls")
        if calls is not None and not _valid_calls(calls):
            if answer.get("wire"):
                _, line = _archive_wire(ctx, session, answer["wire"], wire_ref, at0)
                wire_lines.append(line)
            failed = dict(code="llm_bad_payload",
                          error="Expected named calls with unique, nonempty IDs. No operation ran.")
            break
        parsed = {"reply": answer.get("content"), "summary": "", "stage": "", "verdict": ""}
        move = _stage_parsed(ctx, calls) if dispatch is None and payload.get("require_stage") else None
        is_move = move is not None
        if is_move:
            # 阶段迁移是普通动作调用：不执行副作用，由状态机校验后决定是否落到本轮结果。
            parsed = {"reply": move.get("reply") or "", "summary": move.get("summary") or "",
                      "stage": move.get("to") or "", "verdict": move.get("verdict") or "",
                      "checklist": move.get("checklist") or [],
                      "violations": move.get("violations") or [],
                      "questions": move.get("questions") or []}
        blk = _blocked_parsed(ctx, calls) if dispatch is None else None
        is_blk = blk is not None
        if is_blk:
            # report_blocked 是附证据的阻塞出口：单独调用、证据核验后才落锁。
            parsed = {"reply": blk.get("reply") or "", "summary": "", "stage": "",
                      "verdict": "", "checklist": [], "violations": [], "questions": []}
        if "sources" in session:
            session["last_usage"] = answer.get("usage")
        if not calls and "sources" not in session:
            # 纯文本就是本轮终点：允许正文里带旧式结构化字段，但不再强制、不再回灌。
            stripped = ctx.api.call("react.strip_fence",
                                    {"text": answer.get("content")}, caller=None)
            extracted = ctx.api.call("react.extract_json",
                                     {"text": stripped.get("text")}, caller=None)
            raw = ctx.api.call("codec.json_decode",
                               {"text": extracted.get("text")}, caller=None)
            if raw.get("ok") is False:
                # 真实模型会把逗号/引号写坏：先让 codec 逐字段抢救，救不回来才整段当正文。
                raw = ctx.codec.json_salvage(extracted.get("text"))
            parsed = ctx.api.call("react.parse_final", {
                "obj": raw.get("value"), "content": answer.get("content")}, caller=None)
        at = ctx.api.call("clock.now", {}, caller=None).get("ts")
        wire_ptr, wire_line = _archive_wire(ctx, session, answer.get("wire"), wire_ref, at)
        wire_lines.append(wire_line)
        amsg = ctx.api.call("react.assistant", {
            "content": parsed["reply"],
            "tool_calls": calls,
            "questions": parsed.get("questions") or [],
            "wire": wire_ptr,
            "at": at}, caller=None)
        if "sources" in session:
            amsg["finish"] = answer.get("finish")
            amsg["usage"] = answer.get("usage")
        messages = messages + [amsg]
        new_msgs.append(amsg)
        steps += 1
        if session.get("inline_request") and gate and ctx.runtime.cancelled(gate.get("id"), gate.get("since")):
            cancelled = True
            break
        finish = answer.get("finish")
        if (finish not in (None, "stop", "tool_calls") or
                (session.get("inline_request") and finish not in ("stop", "tool_calls"))):
            failed = dict(code="incomplete_reply", error=f"Incomplete response (finish={finish!r}). "
                          "The exchange was saved. No call ran and no answer was delivered.")
            break
        if dispatch is not None and candidates and calls:
            selected = calls[0]["function"]["name"]
            if selected in candidates:
                formatter = session["format_tool"] = selected
                if session.get("inline_request"):
                    session["tool_request"] = session["inline_request"]
                    session["invocation_id"] = calls[0]["id"]
            elif any(c["function"]["name"] in candidates for c in calls):
                failed = dict(code="format_tool", error="No operation executed. Invoke a tool separately.")
                break
        checked = formatter
        if session.get("serial_executor") and calls and not checked:
            name = calls[0]["function"]["name"]
            if name in session.get("controls", {}):
                checked = name
        if checked and calls:
            signature = next((s["function"] for s in schemas if s["function"]["name"] == checked), None)
            if signature is None:
                failed = dict(code="format_tool", error="No operation executed. Choose an offered tool.")
                break
            spec = (session.get("controls") or {}).get(checked) or (session.get("catalog") or {}).get(checked, {})
            error = _format_error(
                checked, calls or [], signature["parameters"],
                lambda text: ctx.api.call("codec.json_decode", {"text": text}, caller=None).get("value"),
                spec.get("params", []))
            if error:
                failed = dict(code="format_tool", error="No operation executed. " + error)
                break
        await _observe(ctx, event, amsg)
        if dispatch is not None and (not formatter or not calls):
            break
        names = ctx.api.call("react.toolnames", {
            "tool_calls": amsg.get("tool_calls")}, caller=None)
        if (is_move or is_blk) and len(calls) > 1:
            control = "report_blocked" if is_blk else "stage_transition"
            rejection = dict(ok=False, code=control + "_alone",
                             error=f"No operation ran. Call {control} alone.")
            for call in calls:
                name = call["function"]["name"]
                out = _legacy_diagnostic(rejection, name, schemas)
                enc = ctx.api.call("codec.json_encode", {"value": out}, caller=None)
                receipt = ctx.api.call("react.toolmsg", {
                    "id": call["id"], "name": name, "content": enc["text"], "at": at}, caller=None)
                messages.append(receipt)
                new_msgs.append(receipt)
                await _observe(ctx, _observation(event, call), receipt)
            _checkpoint(ctx, session, path, archive + new_msgs, new_summary, steps)
            continue
        if is_blk:
            # 阻塞收口：证据码必须命中失败账本（防谎报靠核证据），核验通过才落锁，
            # 否则回拒绝观察继续循环。落锁即本轮终点，系统记 loop_detected/env_broken。
            call0 = (calls or [{}])[0]
            if blk.get("bad"):
                out = {"ok": False, "code": blk["bad"],
                       "error": "Call report_blocked alone with an object containing code."}
            else:
                chk = _pure.report_check({"ledger": err_ledger, "code": blk.get("code"),
                                          "min": report_min})
                if chk.get("ok"):
                    out = {"ok": True, "locked": True,
                           "signature": chk.get("signature"), "count": chk.get("count")}
                    locked = _fill(ctx, _msg_tpl(ctx).get("report_blocked_locked") or "",
                                   signature=chk.get("signature"), count=chk.get("count"))
                    failed = {"code": chk.get("reason"),
                              "error": ("%s %s" % (locked, blk.get("reply") or "")).strip()}
                    done = True
                else:
                    out = {"ok": False, "code": "evidence_unverified",
                           "error": _msg_tpl(ctx).get("report_blocked_denied") or ""}
            out = _legacy_diagnostic(out, "report_blocked", schemas)
            enc = ctx.api.call("codec.json_encode", {"value": out}, caller=None)
            tmsg = ctx.api.call("react.toolmsg", {
                "id": call0.get("id"), "name": "report_blocked",
                "content": enc.get("text") or "",
                "at": ctx.api.call("clock.now", {}, caller=None).get("ts")}, caller=None)
            messages = messages + [tmsg]
            new_msgs.append(tmsg)
            await _observe(ctx, _observation(event, call0), tmsg)
            _checkpoint(ctx, session, path, archive + new_msgs, new_summary, steps)
            continue
        if is_move:
            # 迁移校验在动作点完成：模型只声明目标与清单，可不可达由状态机判断。
            call0 = (calls or [{}])[0]
            contract = payload.get("stage_contract") or {}
            if move.get("bad"):
                out = {"ok": False, "code": move["bad"],
                       "error": "Call stage_transition alone with an object containing to and reply."}
            else:
                workspace = await _stage_workspace_evidence(ctx, session)
                out = ctx.api.call("library.stage_transition", {
                    "contract": contract,
                    "prev": payload.get("stage_prev") or "",
                    "active": payload.get("stage_active") or [],
                    "nxt": move.get("to") or "",
                    "checked": move.get("checklist") or [],
                    "violations": move.get("violations") or [],
                    "verdict": move.get("verdict") or "",
                    "todos": session.get("todos") or [],
                    "called_tools": (session.get("meta") or {}).get("stage_actions") or [],
                    "artifacts": (session.get("meta") or {}).get("stage_artifacts") or [],
                    "commands": (session.get("meta") or {}).get("stage_commands") or [],
                    "changes": workspace["changes"],
                    "changes_unchecked": workspace["unchecked"],
                    "data_exclude": _cfg_list(ctx, "library.data_exclude"),
                    "branch": await _git_branch(ctx, session),
                    "main_branches": _cfg_list(ctx, "library.main_branches"),
                    "ticket": session.get("ticket") or "",
                    "role": session.get("role") or "",
                    "roles": session.get("roles") or [],
                    "conditions": False}, caller=None)
            out = _legacy_diagnostic(out, "stage_transition", schemas)
            enc = ctx.api.call("codec.json_encode", {"value": out}, caller=None)
            tmsg = ctx.api.call("react.toolmsg", {
                "id": call0.get("id"), "name": "stage_transition",
                "content": enc.get("text") or "",
                "at": ctx.api.call("clock.now", {}, caller=None).get("ts")}, caller=None)
            messages = messages + [tmsg]
            new_msgs.append(tmsg)
            await _observe(ctx, _observation(event, call0), tmsg)
            if out.get("ok") is True:
                new_stage = move.get("to") or ""
                new_verdict = move.get("verdict") or ""
                new_checklist = move.get("checklist") or []
                new_violations = move.get("violations") or []
                if str(move.get("summary") or "").strip():
                    new_summary = move["summary"]
                    summary_by_model = True
                _checkpoint(ctx, session, path, archive + new_msgs, new_summary, steps)
                done = True
            else:
                _checkpoint(ctx, session, path, archive + new_msgs, new_summary, steps)
            continue
        if not amsg.get("tool_calls") or not names:
            # 没有工具调用就是本轮终点：不再为了补 stage 主动回灌第二次模型调用。
            if str(parsed.get("summary") or "").strip():
                new_summary = parsed["summary"]
                summary_by_model = True
            else:
                new_summary = _auto_summary(summary, parsed.get("reply"))
            # 纯文本不构成迁移：stage/verdict/清单只认单独调用的 stage_transition，
            # 正文里旧式结构化字段一律不落，避免绕开动作点的可达性与门禁校验。
            new_stage = ""
            new_verdict = ""
            new_checklist = []
            new_violations = []
            _checkpoint(ctx, session, path, archive + new_msgs, new_summary, steps)
            done = True
            continue
        # 工具步：先把这条带 tool_calls 的 assistant 落检查点，崩溃后存档不丢这一步
        _checkpoint(ctx, session, path, archive + new_msgs, new_summary, steps)
        # 同一轮的多条工具协程并发跑（gather），再按模型原顺序收口回填；
        # 工具在异步轨并发阻塞，写盘/消息组装仍在主循环串行，避免并发落盘竞争。
        jobs = []
        tool_idx = 0
        allowed = {(((sc or {}).get("function") or {}).get("name"))
                   for sc in schemas if isinstance(sc, dict)}

        async def _deny(name):
            """模型硬报当前状态未授权的工具：不执行，只回一条观察结果。"""
            tpl = _msg_tpl(ctx).get("tool_not_in_stage") or ""
            text = (_fill(ctx, tpl, name=name) if tpl
                    else "Tool %s is unavailable at this stage. No action ran." % name)
            return {"ok": False, "error": text}

        async def _invoke(fn, args):
            if fn["name"] not in allowed:
                return await _deny(fn["name"])
            if args is None:
                return dict(ok=False, code="bad_arguments",
                            error="Expected a JSON object for the tool arguments. The tool did not run.")
            return await _exec_tool(ctx, fn, args, session, contract=payload.get("stage_contract") or {},
                                    stage_prev=payload.get("stage_prev") or "")

        for call in amsg.get("tool_calls") or []:
            tool_idx += 1
            fn = (call or {}).get("function") or {}
            args = fn.get("arguments")
            if isinstance(args, str):
                args = ctx.api.call("codec.json_decode", {"text": args}, caller=None).get("value")
            targs = ctx.api.call("react.args", {"value": args}, caller=None) if isinstance(args, dict) else None
            jobs.append((call, fn, tool_idx, targs))
        outs = await asyncio.gather(*[_invoke(fn, targs) for _, fn, _, targs in jobs])
        # 空转治理基线：批前动作/写盘/命令计数，批末对比判进展（机械信号，不判语义）。
        m_before = session.get("meta") or {}
        counts_before = (len(m_before.get("stage_actions") or []),
                         len(m_before.get("stage_artifacts") or []),
                         len(m_before.get("stage_commands") or []))
        sigs = []
        for (call, fn, tool_idx, targs), out in zip(jobs, outs):
            if (session.get("tool_request") and session.get("format_tool") == fn.get("name")
                    and "tool_receipt" not in session and isinstance(out, dict) and out.get("ok") is False):
                session["tool_receipt"] = dict(owner=session["tool_owner"], request=session["tool_request"],
                                               tool=fn["name"], executed=None, ok=False)
            # 工具可声明会话补丁（如 todo 的新清单）：由主循环并入会话快照随检查点落盘，
            # 工具本身不伸手写盘；补丁不回填给模型，避免它把补丁当业务数据再解析一遍。
            patch = out.get("session_patch") if isinstance(out, dict) else None
            if isinstance(patch, dict):
                session.update(patch)
                out = {k: v for k, v in out.items() if k != "session_patch"}
            if session.get("serial_executor") and fn.get("name") == "todo" and isinstance(out, dict):
                out = {k: v for k, v in out.items() if k not in ("effects", "tip")}
            # 阶段动作账本：只记真实成功的工具，供状态机 required_tools 门禁核验；
            # 换阶段时由 sessions.finish 清零，避免上一阶段的动作冒充本阶段证据。
            name = fn.get("name") or ""
            if name == "context" and "sources" in session and isinstance(out, dict) and out.get("ok") and out.get("resume"):
                session["transfer"] = dict(action=out["resume"], note=out["note"])
                done = True
            # 证据只认工具真实成功回执：ok 缺失或非 True 一律不算动作，
            # 避免“工具回了个业务错误码”被记成本阶段已执行。
            if name and name != "finish" and isinstance(out, dict) and out.get("ok") is True:
                meta = session.setdefault("meta", {})
                acted = list(meta.get("stage_actions") or [])
                if name not in acted:
                    acted.append(name)
                meta["stage_actions"] = acted[-40:]
                # 写盘证据只认工具真实回执：交付件门禁据此判定，模型正文自述不算。
                if name == "artifact_write":
                    # 变量名不能叫 path：外层 path 是会话记录路径，同名会把检查点
                    # 写进交付件的目录里（本地复现过整份会话记录落到 agent/logs/<交付件>）。
                    art_path = str((out or {}).get("path") or "")
                    if art_path:
                        arts = [a for a in (meta.get("stage_artifacts") or [])
                                if isinstance(a, dict) and str(a.get("path") or "") != art_path]
                        arts.append({"path": art_path, "size": int(out.get("size") or 0),
                                     "stage": str(meta.get("stage") or "")})
                        meta["stage_artifacts"] = arts[-40:]
                # 命令证据：git 分支/强推、CI 绕过、装依赖提权都只认真实 argv 与退出码。
                if name == "shell":
                    argv = [str(a) for a in ((targs or {}).get("argv") or [])]
                    if argv:
                        cmds = list(meta.get("stage_commands") or [])
                        cmds.append({"argv": argv, "code": (out or {}).get("code"),
                                     "ok": (out or {}).get("ok") is True,
                                     "stage": str(meta.get("stage") or "")})
                        meta["stage_commands"] = cmds[-80:]
            # 失败签名入账：成功回执无签名，失败才有账。文本指纹经 codec.digest
            #（摘要是能力），签名=工具名|错误码|指纹。
            err_row = out if isinstance(out, dict) else {}
            digest = ""
            if err_row.get("ok") is not True and (err_row.get("code") or err_row.get("error")):
                digest = (ctx.api.call("codec.digest", {
                    "text": "%s\n%s" % (err_row.get("code") or "",
                                       err_row.get("error") or ""),
                    "algorithm": "md5"}, caller=None) or {}).get("hex") or ""
            sigs.append(_pure.error_signature({"name": fn.get("name"), "out": out,
                                               "digest": digest}).get("signature") or "")
            if (name == "checklist" and (targs or {}).get("action") == "open" and isinstance(out, dict)
                    and out.get("ok") is True and isinstance(out.get("text"), str)):
                content = out["text"]
            else:
                content = ctx.api.call("codec.json_encode", {"value": out}, caller=None).get("text") or ""
            stamp = "%d-%d" % (steps, tool_idx)
            stash = _stash_tool_output(ctx, session, (call or {}).get("id"), content, threshold, stamp, result=out)
            if not session.get("serial_executor") and isinstance(out, dict) and out.get("ok") is False:
                visible = out
                if stash.get("stashed"):
                    visible = dict(ok=False, code=out.get("code"), error=str(out.get("error") or "")[:320],
                                   details=stash["content"])
                visible = _legacy_diagnostic(visible, fn.get("name"), schemas)
                stash["content"] = ctx.api.call("codec.json_encode", {"value": visible}, caller=None)["text"]
            tmsg = ctx.api.call("react.toolmsg", {
                "id": (call or {}).get("id"), "name": fn.get("name"),
                "content": stash["content"],
                "at": ctx.api.call("clock.now", {}, caller=None).get("ts")}, caller=None)
            messages = messages + [tmsg]
            new_msgs.append(tmsg)
            await _observe(ctx, _observation(event, call), tmsg)
        # ---- 失败账本步进 + 空转裁决 ----
        # 进展=本批动作/写盘/命令证据有增量（机械信号）；进展或换签名都把连续计数断开。
        m_after = session.setdefault("meta", {})
        progressed = (len(m_after.get("stage_actions") or []),
                      len(m_after.get("stage_artifacts") or []),
                      len(m_after.get("stage_commands") or [])) != counts_before
        if progressed:
            err_streak = _pure.fail_ledger({"ledger": err_ledger, "streak": err_streak,
                                           "signature": "", "progress": True})["streak"]
        for sig in sigs:
            if not sig:
                continue
            step = _pure.fail_ledger({"ledger": err_ledger, "streak": err_streak,
                                      "signature": sig, "progress": False})
            err_ledger, err_streak = step["ledger"], step["streak"]
        m_after["err_ledger"] = err_ledger
        m_after["err_streak"] = err_streak
        probe = _pure.loop_probe({"streak": err_streak, "limit": loop_guard})
        if probe.get("loop"):
            # 同签名连续失败到上限：判空转循环，本轮终止并带证据码收口。
            # 这是 while 谓词收口，不是事后熔断——模型换姿势原样重试只会撞同一堵墙。
            looped = True
            failed = {"code": probe.get("code") or "loop_detected",
                      "error": _fill(ctx, _msg_tpl(ctx).get("loop_stop") or "",
                                     signature=probe.get("signature"),
                                     count=probe.get("count"))}
        # 一次工具批只落一次检查点：工具结果在同一批里全部拿齐，逐条落盘只是把
        # 同一份整会话记录读写 N 遍（26MB 会话 × N 工具 = 2N 次 52MB 级 IO）。
        # 批末落盘把崩溃窗口收在同一批内部，写盘次数从 1+N 收到 1+1。
        _checkpoint(ctx, session, path, archive + new_msgs, new_summary, steps)
        # 轮内旧轨迹超过预算：由 LLM 自己压成 state，只保留最近工具轮次；system 不动。
        if compact_chars > 0 and steps - last_fold >= 3:
            used = sum(len(str((m or {}).get("content") or "")) for m in messages)
            if used >= compact_chars:
                folded, fold_usage = await _fold_turn(ctx, payload, messages, gate)
                usage_acc = _pure.acc_usage({"acc": usage_acc, "add": fold_usage})
                if folded:
                    new_summary = folded
                    summary_by_model = True
                    messages = _pure.compact_view({
                        "messages": messages, "summary": folded,
                        "keep": compact_keep}).get("messages") or messages
                    last_fold = steps
                    _checkpoint(ctx, session, path, archive + new_msgs, new_summary, steps)
    if gate:
        ctx.runtime.stream_clear(gate.get("id"))
    full = archive + new_msgs
    return ctx.api.call("react.result", {"messages": full, "steps": steps,
                                          "cancelled": cancelled,
                                          "failed": failed,
                                          "summary": new_summary,
                                          "summary_by_model": summary_by_model,
                                          "new_messages": new_msgs,
                                          "stage": new_stage,
                                          "stage_approved": bool(new_stage),
                                          "verdict": new_verdict,
                                          "checklist": new_checklist,
                                          "violations": new_violations,
                                          "todos": session.get("todos"),
                                          "stage_actions": (session.get("meta") or {}).get("stage_actions") or [],
                                          "stage_artifacts": (session.get("meta") or {}).get("stage_artifacts") or [],
                                          "stage_commands": (session.get("meta") or {}).get("stage_commands") or [],
                                          "usage": usage_acc,
                                          "err_ledger": err_ledger,
                                          "err_streak": err_streak,
                                          "wire_path": wire_ref,
                                          "wire_text": "".join(wire_lines)}, caller=None)
