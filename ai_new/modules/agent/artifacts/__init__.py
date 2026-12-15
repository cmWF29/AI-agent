"""Build artifact paths by scope and format reads. The artifacts-* demands handle disk I/O."""
from __future__ import annotations

from .private import _pure


def setup(ctx):
    for name, fn in [
        ("artifacts.base", _pure.base),
        ("artifacts.rel", _pure.rel),
        ("artifacts.written", _pure.written),
        ("artifacts.viewed", _pure.viewed),
        ("artifacts.screen", _pure.screen),
        ("artifacts.stats", _pure.statsp),
    ]:
        ctx.api.register(name, lambda payload, fn=fn: fn(payload), module="artifacts")
    ctx.api.register("artifacts.group", _as_handler(_pure.group),
                     "Group document metadata by public, project and ticket layer without reading content.", module="artifacts")
    ctx.api.register("artifacts.resolve", _route_resolve,
                     "Resolve the owning project from the ticket record for ticket-scoped artifacts.",
                     module="artifacts")
    ctx.api.register("artifacts.save", _route_save, "Write text or binary data to the requested layer and return a receipt.",
                     module="artifacts")
    ctx.api.register("artifacts.purge", _route_purge,
                     "Remove artifact index entries by project prefix and ownership.", module="artifacts")
    # 读写分参：读工具不暴露 content，避免模型把 artifact_read 当写盘口用。
    base_params = [
        {"name": "layer", "type": "string", "desc": "ticket (default), project or public.", "required": False},
        {"name": "path", "type": "string", "desc": "File path relative to the selected layer.", "required": True},
        {"name": "project", "type": "string", "format": "scope-id",
         "desc": "Required for project. For ticket, omit to use the ticket record.", "required": False},
        {"name": "ticket", "type": "string", "format": "scope-id",
         "desc": "Ticket ID for the ticket layer. Defaults to the session ticket if bound.", "required": False},
    ]
    read_params = base_params + [
        {"name": "offset", "type": "integer", "desc": "Zero-based character offset.", "required": False},
        {"name": "limit", "type": "integer",
         "desc": "Maximum characters. Omit for the rest of the decoded text.", "required": False},
    ]
    write_params = base_params + [
        {"name": "content", "type": "string", "desc": "Complete replacement text.", "required": True},
    ]
    ctx.tools.register_demand(
        "artifact_write", "Create or replace a text deliverable within stage rules. "
        "Check ok, path and size in bytes. On failure inspect applied and failed before retrying.",
        write_params, demand="artifacts-write", module="artifacts")
    ctx.tools.register_demand(
        "artifact_read", "Read stored artifacts, not repository files. Check exists and text (base64 for binary). While has_more, pass next_offset as offset. "
        "If truncated remains true on the last page, the byte limit cut off the file.",
        read_params, demand="artifacts-read", module="artifacts")
    return True


def _cfg_paths(ctx):
    row = ctx.api.call("config.get", {"key": "artifacts.paths"}, caller=None)
    return row.get("value") or {}


def _msg_tpl(ctx):
    row = ctx.api.call("store.read", {
        "module": "agent/artifacts", "path": "messages.yaml"}, caller=None)
    return row.get("value") or {}


def _as_handler(fn):
    def handler(ctx, payload):
        payload = dict(payload or {})
        if "tpl" not in payload:
            payload["tpl"] = _msg_tpl(ctx)
        return fn(payload)
    return handler


def _cfg(ctx, key):
    row = ctx.api.call("config.get", {"key": key}, caller=None)
    return row.get("value")


def _scope(ctx, raw, kind):
    """范围归一只有 scope 一处实现：交付件只消费 canonical id。"""
    return ctx.api.call("scope.resolve", {"raw": raw, "kind": kind}, caller=None)


def _scope_raw(ctx, raw, kind):
    """档案/目录反查要保留原始大小写：工单目录是 `T-...`，落盘键才是小写。"""
    return ctx.api.call("scope.clean", {"raw": raw, "kind": kind}, caller=None).get("value") or ""


def _route_resolve(ctx, payload):
    """交付件归属解析：工单层以工单档案的项目为准；项目层用显式 project。"""
    layer = payload.get("layer") or "ticket"
    tid_raw = _scope_raw(ctx, payload.get("ticket"), "ticket")
    tid = _scope(ctx, tid_raw, "ticket")
    tid_id = tid.get("id") or ""
    pid_id = _scope(ctx, payload.get("project"), "project").get("id") or "" \
        if payload.get("project") else ""
    if layer == "ticket" and not pid_id:
        tp = ctx.api.call("tickets.record_path", {"id": tid_raw}, caller=None)
        row = ctx.api.call("store.read", {
            "module": "agent/tickets", "path": tp.get("path") or ""}, caller=None)
        rec = row.get("value") or {}
        if rec.get("project"):
            pid_id = _scope(ctx, rec.get("project"), "project").get("id") or ""
    if layer == "ticket" and not pid_id:
        tpl = _msg_tpl(ctx)
        return {"ok": False, "code": "missing_project", "status": 404,
                "error": tpl.get("missing_project") or ""}
    pid = _scope(ctx, pid_id, "project")
    return {"layer": layer, "project": pid.get("id") or "",
            "ticket": tid_id}


def _route_purge(ctx, payload):
    """删项目/工单时清交付件索引：目录删掉后，清单条目也必须随归属一起消失。"""
    paths = _cfg_paths(ctx)
    pid = _scope(ctx, payload.get("project"), "project").get("id") or ""
    tickets = []
    for tid in payload.get("tickets") or []:
        nid = _scope(ctx, tid, "ticket").get("id") or ""
        if nid:
            tickets.append(nid)
    prefixes = []
    pp = paths.get("project") or ""
    if pid and pp:
        prefixes.append(pp.format(project=pid))
    tp = paths.get("ticket") or ""
    for tid in tickets:
        if tp:
            prefixes.append(tp.format(project=pid, ticket=tid))
    index_path = paths.get("index") or "index.yaml"
    old = ctx.api.call("store.read", {
        "module": "agent/artifacts", "path": index_path,
        "fallback": {"entries": []}}, caller=None)
    merged = _pure.index_purge({
        "entries": (old.get("value") or {}).get("entries") or [],
        "prefix": prefixes[0] if prefixes else "",
        "prefixes": prefixes,
        "projects": [pid] if pid else [],
        "tickets": tickets})
    return {"effects": [{"kind": "write", "module": "agent/artifacts",
                         "path": index_path, "value": merged}]}


def _route_save(ctx, payload):
    paths = _cfg_paths(ctx)
    tpl = _msg_tpl(ctx)
    tax = _cfg(ctx, "taxonomy") or {}
    layer = payload.get("layer") or "ticket"
    cls = _pure.classify({
        "doc_kind": payload.get("doc_kind"),
        "source": payload.get("source"),
        "doc_kinds": tax.get("doc_kinds") or [],
        "sources": tax.get("sources") or [],
        "tpl": tpl})
    if not cls.get("ok"):
        return cls
    doc_kind, source = cls.get("doc_kind"), cls.get("source")
    tid_raw = _scope_raw(ctx, payload.get("ticket"), "ticket")
    pid_raw = _scope_raw(ctx, payload.get("project"), "project")
    # 归属缺失直接拒绝：静默回落到 projects/item 会把真实交付件写进不存在的工单。
    if layer == "ticket" and not tid_raw:
        return {"ok": False, "code": "ticket_identity_missing",
                "error": "Ticket writes require a ticket ID. Attach the session to a ticket or supply ticket."}
    if layer == "ticket":
        # 归属项目以工单记录为准，不采信模型传入的 project：漏填/错填时不能错位到 projects/item。
        tp = ctx.api.call("tickets.record_path", {"id": tid_raw or ""}, caller=None)
        row = ctx.api.call("store.read", {
            "module": "agent/tickets",
            "path": tp.get("path") or ""}, caller=None)
        rec = row.get("value")
        if rec and rec.get("project"):
            pid_raw = rec.get("project")
    # 回查后仍定位不到项目才拒绝：只给 ticket 时允许按工单档案反查项目。
    if layer in ("ticket", "project") and not pid_raw:
        return {"ok": False, "code": "project_identity_missing",
                "error": "Project and ticket writes require an identifiable project."}
    pid = _scope(ctx, pid_raw, "project")
    tid = _scope(ctx, tid_raw, "ticket")
    base = ctx.api.call("artifacts.base", {
        "layer": layer,
        "project": pid.get("id"), "ticket": tid.get("id"),
        "paths": paths, "tpl": tpl}, caller=None)
    if not base.get("ok"):
        return base
    sr = ctx.api.call("scope.rel", {"base": base.get("base"),
        "path": payload.get("path")}, caller=None)
    rel = ctx.api.call("artifacts.rel", {"base": base.get("base"),
        "path": sr.get("value"), "tpl": tpl}, caller=None)
    if not rel.get("ok"):
        return rel
    content = payload.get("content") or ""
    rel_path = rel.get("path") or ""
    if payload.get("encoding") == "base64":
        hx = ctx.api.call("codec.hex_from_base64", {"text": content}, caller=None)
        effect = {"kind": "write_bytes", "module": "agent/artifacts",
                  "path": rel_path, "hex": hx.get("hex")}
        size = len(str(hx.get("hex") or "")) // 2
    else:
        effect = {"kind": "write_text", "module": "agent/artifacts",
                  "path": rel_path, "text": content}
        size = len(content.encode("utf-8"))
    now = ctx.api.call("clock.now", {}, caller=None)
    entry = _pure.entry({
        "path": rel_path,
        "doc_kind": doc_kind,
        "source": source,
        "layer": layer,
        "project": pid.get("id") or "",
        "ticket": tid.get("id") or "",
        "name": rel_path.rsplit("/", 1)[-1],
        "now": now.get("iso"),
    })
    index_path = paths.get("index") or "index.yaml"
    old = ctx.api.call("store.read", {
        "module": "agent/artifacts", "path": index_path,
        "fallback": {"entries": []}}, caller=None)
    merged = _pure.index_upsert({
        "entries": (old.get("value") or {}).get("entries") or [],
        "entry": entry})
    out = ctx.api.call("artifacts.written", {"path": rel_path,
        "size": size, "layer": layer}, caller=None)
    out["doc_kind"] = doc_kind
    out["source"] = source
    effects = [effect, {"kind": "write", "module": "agent/artifacts",
                         "path": index_path, "value": merged}]
    ws = ctx.api.call("projects.workspace", {
        "id": pid.get("id") or "", "ticket": tid.get("id") or ""}, caller=None)
    if ws.get("ok") and ws.get("mode") == "root":
        effects.append({"kind": "write_workspace_text", "module": "agent/artifacts",
                        "project": pid.get("id") or "",
                        "ticket": tid.get("id") or "",
                        "path": str(payload.get("path") or ""),
                        "module_path": rel_path, "text": content})
    out["effects"] = effects
    return out
