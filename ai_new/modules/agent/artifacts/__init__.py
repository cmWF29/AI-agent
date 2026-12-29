"""Build artifact paths by scope and format reads. The artifacts-* demands handle disk I/O."""
from __future__ import annotations

from hive_policy import module_text, scope_directory

from .private import _pure


def setup(ctx):
    for name, fn in [
        ("artifacts.base", _pure.base),
        ("artifacts.rel", _pure.rel),
        ("artifacts.viewed", _pure.viewed),
        ("artifacts.screen", _pure.screen),
        ("artifacts.index_change", _pure.index_change),
    ]:
        ctx.api.register(name, lambda payload, fn=fn: fn(payload), module="artifacts")
    ctx.api.register("artifacts.resolve", _route_resolve,
                     "Resolve the owning project from the ticket record for ticket-scoped artifacts.",
                     module="artifacts")
    ctx.api.register("artifacts.save", _route_save, "Write text or binary data to the requested layer and return a receipt.",
                     module="artifacts")
    ctx.api.register("artifacts.purge", _route_purge,
                     "Remove artifact index entries by recorded project and ticket ownership.", module="artifacts")
    return True


def _cfg_paths(ctx):
    row = ctx.api.call("config.get", {"key": "artifacts.paths"}, caller=None)
    return row.get("value") or {}


def _msg_tpl(ctx):
    row = ctx.api.call("store.read", {
        "module": "agent/artifacts", "path": "messages.yaml"}, caller=None)
    return row.get("value") or {}


def _cfg(ctx, key):
    row = ctx.api.call("config.get", {"key": key}, caller=None)
    return row.get("value")


def _scope(ctx, raw, kind):
    """范围归一只有 scope 一处实现：交付件只消费 canonical id。"""
    return ctx.api.call("scope.resolve", {"raw": raw, "kind": kind}, caller=None)


def _scope_raw(ctx, raw, kind):
    """档案/目录反查要保留原始大小写：工单目录是 `T-...`，落盘键才是小写。"""
    return ctx.api.call("scope.clean", {"raw": raw, "kind": kind}, caller=None).get("value") or ""


def _ticket_record(ctx, tid):
    path = ctx.api.call("tickets.record_path", {"id": tid}, caller=None).get("path")
    if not path:
        return {}
    result = ctx.api.call("store.read", dict(module="agent/tickets", path=path), caller=None)
    if result.get("ok") is False:
        raise ctx.ApiError(result["error"], code=result["code"], status=result["status"])
    return result.get("value") or {}


def _route_resolve(ctx, payload):
    """交付件归属解析：工单层以工单档案的项目为准；项目层用显式 project。"""
    layer = payload.get("layer") or "ticket"
    tid_raw = _scope_raw(ctx, payload.get("ticket"), "ticket")
    tid_id = _scope(ctx, tid_raw, "ticket").get("id") if layer != "project" and tid_raw else ""
    pid_id = _scope(ctx, payload.get("project"), "project").get("id") or "" \
        if payload.get("project") else ""
    if layer == "ticket" and not pid_id:
        rec = _ticket_record(ctx, tid_raw)
        if rec.get("project"):
            pid_id = _scope(ctx, rec.get("project"), "project").get("id") or ""
    if layer == "ticket" and not pid_id:
        tpl = _msg_tpl(ctx)
        return {"ok": False, "code": "missing_project", "status": 404,
                "error": (tpl.get("missing_project") or module_text("agent/artifacts", "missing_project")).format(ticket=tid_raw)}
    pid = _scope(ctx, pid_id, "project")
    return {"layer": layer, "project": pid.get("id") or "",
            "ticket": tid_id}


def _index_effect(paths, args, **file):
    return dict(kind="update", module="agent/artifacts", path=paths.get("index") or "index.yaml",
                fn="artifacts.index_change", create=True, return_value=False, args=args, **file)


def _route_purge(ctx, payload):
    """Bind the caller's removal boundaries to the writer's locked index check."""
    paths = _cfg_paths(ctx)
    project = payload["project"]
    removing = [scope_directory(paths, project, tid) for tid in payload["tickets"]]
    if payload["project_purge"]:
        removing.append(scope_directory(paths, project))
    return {"effects": [_index_effect(paths, dict(payload, removing=removing))]}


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
                "error": tpl["ticket_identity_missing"]}
    if layer == "ticket":
        # 归属项目以工单记录为准，不采信模型传入的 project：漏填/错填时不能错位到 projects/item。
        rec = _ticket_record(ctx, tid_raw)
        if not rec or not rec.get("project"):
            return {"ok": False, "code": "ticket_project_unresolved",
                    "error": tpl["ticket_project_unresolved"].format(ticket=tid_raw)}
        pid_raw = rec["project"]
    # 回查后仍定位不到项目才拒绝：只给 ticket 时允许按工单档案反查项目。
    if layer == "project" and not pid_raw:
        return {"ok": False, "code": "project_identity_missing",
                "error": tpl["project_identity_missing"]}
    pid = _scope(ctx, pid_raw, "project")
    tid = {"id": ""} if layer == "project" else _scope(ctx, tid_raw, "ticket")
    base = ctx.api.call("artifacts.base", {
        "layer": layer,
        "project": pid.get("id"), "ticket": tid.get("id"),
        "paths": paths, "tpl": tpl}, caller=None)
    if not base.get("ok"):
        return base
    rel = ctx.api.call("artifacts.rel", {"base": base.get("base"),
        "path": payload.get("path"), "tpl": tpl}, caller=None)
    if not rel.get("ok"):
        return rel
    if layer == "project" and _pure.ticket_directory(paths, rel["path"]):
        return dict(ok=False, code="reserved_ticket_directory", status=409, error=tpl["reserved_ticket_directory"])
    content = payload.get("content") or ""
    rel_path = rel.get("path") or ""
    if payload.get("encoding") == "base64":
        hx = ctx.api.call("codec.hex_from_base64", {"text": content}, caller=None)
        if not hx.get("ok") or not isinstance(hx.get("hex"), str):
            return dict(ok=False, code="invalid_base64", status=400, error=tpl["invalid_base64"])
        body = dict(hex=hx["hex"])
        size = len(str(hx.get("hex") or "")) // 2
    else:
        body = dict(text=content)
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
    out = _pure.written({"path": rel_path,
        "size": size, "layer": layer})
    out["doc_kind"] = doc_kind
    out["source"] = source
    retain = layer == "ticket" and payload.get("retain") is True
    effects = [_index_effect(paths, dict(entry=entry), module_path=rel_path, retain=retain, **body)]
    ws = {} if "hex" in body else ctx.api.call("projects.workspace", {
        "id": pid.get("id") or "", "ticket": tid.get("id") or ""}, caller=None)
    if ws.get("ok") and ws.get("mode") == "root":
        relative = payload["path"]
        if layer == "project":
            out["workspace_path"] = "artifacts/" + relative
        elif layer == "ticket":
            out["workspace_path"] = "tickets/" + tid["id"] + "/" + relative
        effects.append({"kind": "write_workspace_text", "module": "agent/artifacts",
                        "project": pid.get("id") or "",
                        "ticket": tid.get("id") or "",
                        "path": str(payload.get("path") or ""),
                        "module_path": rel_path, "text": content})
    out["effects"] = effects
    return out
