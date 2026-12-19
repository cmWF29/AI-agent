"""Track log ownership and a unified index. Pure functions format and group entries. Demands apply writes.

Only system actions write session records, ticket histories, tool output, group messages and
system events. The LLM has no write route. Entries always have category=log and source=system.
"""
from __future__ import annotations

from .private import _pure


def setup(ctx):
    ctx.api.register("logs.record", _route_record,
                     "登记一条日志清单条目：成形→合并清单→返回写清单效果", module="logs")
    ctx.api.register("logs.group", _as_handler(_pure.group),
                     "日志清单按公共/项目/工单三级分组成形；纯分组不读正文", module="logs")
    ctx.api.register("logs.purge", _route_purge,
                     "剔除清单归属前缀（或单文件路径）下的条目；返回写清单效果", module="logs")
    return True


def _as_handler(fn):
    def handler(ctx, payload):
        payload = dict(payload or {})
        if "tpl" not in payload:
            payload["tpl"] = _msg_tpl(ctx)
        return fn(payload)
    return handler


def _msg_tpl(ctx):
    row = ctx.api.call("store.read", {
        "module": "agent/logs", "path": "messages.yaml"}, caller=None)
    return row.get("value") or {}


def _cfg_paths(ctx):
    row = ctx.api.call("config.get", {"key": "logs.paths"}, caller=None)
    return row.get("value") or {}


def _route_record(ctx, payload):
    """Return a manifest update for the caller to append to its effects without applying it here."""
    paths = _cfg_paths(ctx)
    now = ctx.api.call("clock.now", {}, caller=None)
    rel_path = payload.get("path") or ""
    entry = _pure.entry({
        "path": rel_path,
        "source": payload.get("source") or "system",
        "layer": payload.get("layer") or "public",
        "project": payload.get("project") or "",
        "ticket": payload.get("ticket") or "",
        "kind": payload.get("kind") or "",
        "name": payload.get("name") or rel_path.rsplit("/", 1)[-1],
        "now": now.get("iso"),
    })
    index_path = paths.get("index") or "index.yaml"
    old = ctx.api.call("store.read", {
        "module": "agent/logs", "path": index_path,
        "fallback": {"entries": []}}, caller=None)
    merged = _pure.index_upsert({
        "entries": (old.get("value") or {}).get("entries") or [],
        "entry": entry})
    return {"entry": entry, "effects": [
        {"kind": "write", "module": "agent/logs", "path": index_path, "value": merged}]}


def _route_purge(ctx, payload):
    """Return the manifest removal effect for the caller to apply with its other effects.

    project/tickets specify ownership without caller-built paths. paths still removes individual session records.
    """
    paths = _cfg_paths(ctx)
    prefix = payload.get("prefix") or ""
    prefixes = list(payload.get("prefixes") or [])
    projects, tickets = [], []
    pid = ctx.api.call("store.id", {"value": payload["project"]}, caller=None)["id"] if payload.get("project") else ""
    if pid:
        projects.append(pid)
        pp = paths.get("project") or ""
        if pp:
            prefixes.append(pp.format(project=pid))
    tp = paths.get("ticket") or ""
    for tid in payload.get("tickets") or []:
        nid = ctx.api.call("store.id", {"value": tid}, caller=None).get("id") or ""
        if nid:
            tickets.append(nid)
            if tp:
                prefixes.append(tp.format(project=pid, ticket=nid))
    index_path = paths.get("index") or "index.yaml"
    old = ctx.api.call("store.read", {
        "module": "agent/logs", "path": index_path,
        "fallback": {"entries": []}}, caller=None)
    merged = _pure.index_purge({
        "entries": (old.get("value") or {}).get("entries") or [],
        "prefix": prefix, "prefixes": prefixes,
        "paths": payload.get("paths") or [],
        "projects": projects, "tickets": tickets})
    return {"effects": [
        {"kind": "write", "module": "agent/logs", "path": index_path, "value": merged}]}
