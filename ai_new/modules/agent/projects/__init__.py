"""Manage project profiles with pure functions. Demands retrieve and persist data."""
from __future__ import annotations

from hive_policy import TicketRecords, deletion_path, module_text, policy, project_record_path, scope_directory

from .private import _pure


def _msg_tpl(ctx):
    """消息模板表：项目模块自己的 data，读不到就退化成空。"""
    row = ctx.api.call("store.read", {
        "module": "agent/projects", "path": "messages.yaml"}, caller=None)
    return row.get("value") or {}


def _route_record_path(ctx, payload):
    return {"path": project_record_path(ctx.cfg, payload["id"])}


def _current(ctx, pid):
    row = ctx.api.call("store.read", dict(module="agent/projects", path=project_record_path(ctx.cfg, pid)), caller=None)
    if row.get("ok") is False:
        return dict(ok=False, code=row["code"], status=row["status"], error=row["error"])
    if not (row.get("value") or {}).get("id"):
        return ctx.api.call("projects.missing", dict(id=pid, tpl=_msg_tpl(ctx).get("missing")), caller=None)
    return row


def _project_root(ctx, pid, root):
    """Validate configured roots with the store. An empty root selects module directories."""
    root = str(root or "").strip()
    if not root:
        return ""
    ws = ctx.api.call("store.workspace", {
        "project": pid, "root": root}, caller=None)
    if not ws.get("ok"):
        raise ctx.ApiError(ws.get("error") or module_text("agent/projects", "root_unavailable"),
                           code=ws.get("code") or "bad_root",
                           status=int(ws.get("status") or 400))
    return ws.get("root") or ""


def setup(ctx):
    """装配入口：注册纯函数；组合逻辑在 demand_engine/data/demands/projects-*.json。"""
    ctx.api.register("projects.missing", _pure.missing, module="projects")
    ctx.api.register("projects.record_path", _route_record_path, module="projects")
    ctx.api.register("projects.override_parts", _pure.override_parts, module="projects")
    ctx.api.register("projects.screen", _timed(_pure.screen, nested=("items",)), module="projects")
    ctx.api.register("projects.create", _route_create, "Prepare a new project record", module="projects")
    ctx.api.register("projects.create_record", _pure.create_record, module="projects", internal=True)
    ctx.api.register("projects.set_root", _route_set_root, "设置项目路径：校验绝对路径→写档案→回执", module="projects")
    ctx.api.register("projects.workspace", _route_workspace, "解析项目工作区：公共层与工单隔离目录", module="projects")
    ctx.api.register("projects.remove", _route_remove, "删除项目：purge 真删，否则归档", module="projects")
    ctx.api.register("projects.archive", _route_archive, "Archive or restore without removing files", module="projects")
    ctx.api.register("projects.rename", _route_rename, "项目改名：查重→迁档→工单引用改挂", module="projects")
    return True


def _project_key(ctx, name):
    if name.isascii():
        return name
    key = ctx.api.call("codec.digest", dict(text=name), caller=None)["hex"]
    return "project-" + key[:policy.console.project_suffix_chars]


def _route_create(ctx, payload):
    name = str(payload.get("name") or "").strip()
    if not name:
        return {"ok": False, "code": "missing_name", "status": 400,
                "error": module_text("agent/projects", "missing_name")}
    pid = ctx.api.call("store.id", {"value": _project_key(ctx, name)}, caller=None)["id"]
    target = dict(module="agent/projects", path=project_record_path(ctx.cfg, pid))
    root = _project_root(ctx, pid, payload.get("root"))
    tpl = _msg_tpl(ctx)["conflict"]
    # An obvious duplicate needs no claim. The writer checks again under both locks.
    if ctx.api.call("store.exists", target, caller=None)["exists"]:
        return _pure.conflict(dict(id=pid, tpl=tpl))
    draft = dict(id=pid, name=name, root=root, created=ctx.api.call("clock.now", {}, caller=None)["ts"])
    view = _timed(_pure.view)(ctx, {"rec": draft})
    view["effects"] = [dict(kind="update", **target, claim=pid, create=True, return_value=False,
                            fn="projects.create_record", args=dict(draft, tpl=tpl))]
    return view


def _route_set_root(ctx, payload):
    """设置项目路径：读档→守卫→路径校验→写档案；不迁移既有数据，只改变后续工作区解析。"""
    pid = ctx.api.call("store.id", {"value": payload.get("id")}, caller=None)
    row = _current(ctx, pid["id"])
    if row.get("ok") is False:
        return row
    guard = _pure.guard_writable({"rec": row.get("value"), "tpl": _msg_tpl(ctx)})
    if guard.get("ok") is False:
        return guard
    open_rows = ctx.api.call("store.walk", dict(module="agent/tickets",
        root="", recursive=False, pattern=TicketRecords(ctx.cfg).path("*", "*")), caller=None).get("rows") or []
    for ticket in open_rows:
        if not ticket or ticket.get("project") != pid["id"] or ticket.get("status") == "closed":
            continue
        if ticket.get("pm"):
            with ctx.storage.claim("agent/logs", ticket["pm"], inspecting=True) as available:
                if not available:
                    raise ctx.ApiError(module_text("agent/projects", "active_workspace"), code="busy", status=409)
    root = _project_root(ctx, pid.get("id"), payload.get("root"))
    now = ctx.api.call("clock.now", {}, caller=None)
    rec = _pure.rooted({
        "rec": row.get("value"), "root": root,
        "now": now.get("ts")})
    view = _timed(_pure.view)(ctx, {"rec": rec})
    view["effects"] = [{"kind": "write", "module": "agent/projects",
                        "path": project_record_path(ctx.cfg, pid.get("id")), "value": rec}]
    return view


def _route_workspace(ctx, payload):
    """项目工作区只读视图：根路径、公共层、工单隔离目录与当前隔离档位。"""
    pid = ctx.api.call("store.id", {"value": payload.get("id")}, caller=None)
    row = _current(ctx, pid["id"])
    if row.get("ok") is False:
        return row
    rec = row.get("value") or {}
    ws = ctx.api.call("store.workspace", {
        "project": pid.get("id"), "ticket": payload.get("ticket") or "",
        "snapshot": payload.get("snapshot") is True,
        "cwd": payload.get("cwd") or "",
        "root": rec.get("root") or ""}, caller=None)
    ws = dict(ws or {})
    ws["project"] = {"id": rec.get("id") or pid.get("id"),
                     "name": rec.get("name") or "", "root": rec.get("root") or "",
                     "archived": rec.get("archived") is True}
    ws["root_label"] = (ws.get("root") or rec.get("root")
                        or _msg_tpl(ctx).get("workspace_default_root") or "")
    dirs = ws.get("dirs") or {}
    tickets = (dirs.get("tickets") or "").rstrip("/")
    pattern = (tickets + module_text("agent/projects", "ticket_suffix")) if tickets else ""
    ws["ticket_pattern"] = pattern
    ws["layers"] = [
        {"name": module_text("agent/projects", "root_name"), "path": ws.get("root_label") or "—",
         "scope": module_text("agent/projects", "root_scope")},
        {"name": module_text("agent/projects", "docs_name"), "path": dirs.get("documents") or "—",
         "scope": module_text("agent/projects", "project_scope")},
        {"name": module_text("agent/projects", "logs_name"), "path": dirs.get("logs") or "—",
         "scope": module_text("agent/projects", "project_scope")},
        {"name": module_text("agent/projects", "artifacts_name"), "path": dirs.get("artifacts") or "—",
         "scope": module_text("agent/projects", "project_scope")},
        {"name": module_text("agent/projects", "ticket_name"), "path": pattern or "—",
         "scope": module_text("agent/projects", "ticket_scope")},
    ]
    return ws


def _purge_tickets(ctx, pid):
    """Include historical IDs at the configured depth. Never descend into a workspace."""
    records = TicketRecords(ctx.cfg)
    listed = ctx.api.call("store.glob", dict(module="agent/tickets", pattern=records.path(pid, "*")), caller=None)
    ticket_ids = []
    for path in listed["items"]:
        owner = records.identity(path)
        if not owner or owner[0] != pid:
            raise ctx.ApiError(module_text("agent/projects", "project_changed"), code="project_scope", status=409)
        ticket_ids.append(owner[1])
    # tickets.delete checks each binding and removes its private directory under the owner claim.
    return [dict(kind="remove_dir", module="agent/tickets", path=records.project_dir(pid))], ticket_ids


def _route_remove(ctx, payload):
    pid = ctx.api.call("store.id", {"value": payload.get("id")}, caller=None)
    if payload.get("purge") is not True:
        raise ctx.ApiError(module_text("agent/projects", "confirm_project"), code="project_scope", status=409)
    row = _current(ctx, pid["id"])
    if row.get("ok") is False:
        return row
    # 彻底删除不受归档限制：归档是"只读封存"，不是"防删除"；删掉归档项目是合法收尾。
    ticket_effects, ticket_ids = _purge_tickets(ctx, pid.get("id"))
    selected = payload.get("owners")
    intent = dict(module="agent/tickets", path=deletion_path(pid["id"]))
    pending = ctx.api.call("store.read", intent, caller=None).get("value")
    if (pending and pending.get("purge") and pending.get("owners") == selected
            and isinstance(selected, dict) and set(ticket_ids) <= set(selected)):
        ticket_ids = list(selected)
    if (payload.get("id") != pid["id"] or payload.get("confirm") != pid["id"]
            or row["value"].get("id") != pid["id"] or not isinstance(selected, dict)
            or set(selected) != set(ticket_ids)):
        raise ctx.ApiError(module_text("agent/projects", "project_changed"),
                           code="project_scope", status=409)
    for owner in ("artifacts", "logs"):
        ticket_effects.append(dict(kind="remove_dir", module="agent/" + owner,
                                   path=scope_directory(ctx.cfg[owner]["paths"], pid["id"])))
    ctx.api.call("tickets.delete", dict(project=pid["id"], ids=ticket_ids, project_purge=True,
                 permanent=True, owners=selected), caller=None)
    commands = dict(module="agent_common/tools", path="project-commands.yaml")
    while True:
        old = ctx.api.call("store.read", commands, caller=None).get("value")
        if not old or pid["id"] not in old:
            break
        updated = dict(old)
        del updated[pid["id"]]
        result = ctx.api.call("store.cas", dict(commands, expected=old, value=updated), caller=None)
        if result.get("ok"):
            break
        if not result.get("conflict"):
            raise ctx.ApiError(module_text("agent/projects", "command_removal"), code="project_commands", status=409)
    effects = ticket_effects
    effects.append({"kind": "remove", "module": "agent/projects",
                    "path": project_record_path(ctx.cfg, pid.get("id"))})
    effects.append(dict(kind="remove", **intent))
    out = _pure.deleted({"id": pid.get("id")})
    out["effects"] = effects
    return out


def _route_archive(ctx, payload):
    pid = ctx.api.call("store.id", {"value": payload["id"]}, caller=None)["id"]
    path = project_record_path(ctx.cfg, pid)
    row = _current(ctx, pid)
    if row.get("ok") is False:
        return row
    rec = row["value"]
    if rec.get("id") != payload["id"]:
        return ctx.api.call("projects.missing", dict(id=pid, tpl=_msg_tpl(ctx).get("missing")), caller=None)
    if payload["archived"]:
        items = payload["tickets"]
        if any(t.get("pausing") or (not t.get("frozen") and t["status"] != "closed"
               and (t.get("phase") == "working" or t.get("queued")
                    or (t.get("pm") and not t.get("phase")))) for t in items):
            raise ctx.ApiError(module_text("agent/projects", "active_archive"), code="busy", status=409)
    updated = dict(rec, archived=payload["archived"], updated=ctx.api.call("clock.now", {}, caller=None)["ts"])
    view = _timed(_pure.view)(ctx, {"rec": updated})
    view["effects"] = [dict(kind="write", module="agent/projects", path=path, value=updated)]
    return view


def _route_rename(ctx, payload):
    """改名只改显示名，项目 id 是稳定身份，不跟着名字漂移。

    id 一变，工单/知识/产物/日志四套目录与清单都会留在旧 id 下，之后的删除只能
    收拾新 id，旧数据就成了孤儿。身份与展示分离，改名不再触发任何跨目录搬迁。
    """
    pid = ctx.api.call("store.id", {"value": payload.get("id")}, caller=None).get("id")
    row = _current(ctx, pid)
    if row.get("ok") is False:
        return row
    guard = _pure.guard_writable({"rec": row.get("value"), "tpl": _msg_tpl(ctx)})
    if guard.get("ok") is False:
        return guard
    name = str(payload.get("name") or "").strip()
    if not name:
        tpl = _msg_tpl(ctx).get("missing_name") or ""
        return {"ok": False, "code": "missing_name", "status": 400,
                "error": tpl}
    target = ctx.api.call("store.id", {"value": _project_key(ctx, name)}, caller=None).get("id") or ""
    if target and target != pid:
        ex = ctx.api.call("store.exists", {"module": "agent/projects",
            "path": project_record_path(ctx.cfg, target)}, caller=None)
        if ex.get("exists"):
            return _pure.conflict({"id": target, "tpl": _msg_tpl(ctx).get("conflict")})
    now = ctx.api.call("clock.now", {}, caller=None)
    rec = _pure.renamed({
        "rec": row.get("value"), "id": pid, "name": name,
        "now": now.get("ts")})
    view = _timed(_pure.view)(ctx, {"rec": rec})
    view["effects"] = [{"kind": "write", "module": "agent/projects",
                        "path": project_record_path(ctx.cfg, pid), "value": rec}]
    return view


_VIEW_TIME = ("created", "updated")


def _shape_row(ctx, row):
    """树/列表里的行不是扁平记录：project 是项目视图、tickets 是工单视图列表。
    只按行本身点名时间字段会把这两处漏掉（tree 曾因此仍露 epoch）。"""
    out = ctx.clock.iso_fields(row, _VIEW_TIME)
    for key in ("project", "ticket"):
        if isinstance(out.get(key), dict):
            out[key] = ctx.clock.iso_fields(out[key], _VIEW_TIME)
    for key in ("tickets", "items"):
        if isinstance(out.get(key), list):
            out[key] = [ctx.clock.iso_fields(x, _VIEW_TIME) for x in out[key]]
    return out


def _timed(fn, nested=()):
    """视图成形后统一时间口径：项目行 created、工单行 updated 一律 +08:00 ISO。

    epoch 只留在落盘记录与排序比较里；对外（页面、接口、下游需求）一律 ISO 文本，
    免得同一份数据在列表、详情、树里三种写法。nested 是列表内嵌行的字段名。
    """
    def handler(ctx, payload):
        out = ctx.clock.iso_fields(fn(payload), _VIEW_TIME)
        # nested 里的键由纯函数结构保证一定存在且是列表（view/present/screen/tree 都如此），
        # 因此这里不做「不是 list 就跳过」的死分支：真出意外就当场炸，别静默漏成形。
        for key in nested:
            out[key] = [_shape_row(ctx, row) for row in out[key]]
        return out
    return handler
