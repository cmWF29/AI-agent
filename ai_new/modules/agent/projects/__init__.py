"""Manage project profiles with pure functions. Demands retrieve and persist data."""
from __future__ import annotations

from .private import _pure


def _msg_tpl(ctx):
    """消息模板表：项目模块自己的 data，读不到就退化成空。"""
    row = ctx.api.call("store.read", {
        "module": "agent/projects", "path": "messages.yaml"}, caller=None)
    return row.get("value") or {}


def _cfg_paths(ctx):
    row = ctx.api.call("config.get", {"key": "projects.paths"}, caller=None)
    return row.get("value") or {}


def _cfg_logs(ctx):
    row = ctx.api.call("config.get", {"key": "logs.paths"}, caller=None)
    return row.get("value") or {}


def _record(paths, pid):
    t = (paths or {}).get("record") or ""
    return t.format(id=pid) if t else pid


def _project_root(ctx, pid, root):
    """项目根路径的唯一校验入口：非空时必须经 store 的 absolute/realpath/越界守卫。

    返回规范化后的绝对路径；空串表示继续使用系统默认数据目录（legacy 模式）。
    """
    root = str(root or "").strip()
    if not root:
        return ""
    ws = ctx.api.call("store.workspace", {
        "project": pid, "root": root}, caller=None)
    if not ws.get("ok"):
        raise ctx.ApiError(ws.get("error") or "Project path unavailable. Check the configured root.",
                           code=ws.get("code") or "bad_root",
                           status=int(ws.get("status") or 400))
    return ws.get("root") or ""


def setup(ctx):
    """装配入口：注册纯函数；组合逻辑在 demand_engine/data/demands/projects-*.json。"""
    for name, fn in [
        ("projects.build", _pure.build),
        ("projects.archive", _pure.archive),
        ("projects.missing", _pure.missing),
        ("projects.record_path", _pure.record_path),
        ("projects.rooted", _pure.rooted),
        ("projects.conflict", _pure.conflict),
        ("projects.deleted", _pure.deleted),
        ("projects.renamed", _pure.renamed),
        ("projects.override_parts", _pure.override_parts),
        ("projects.toggle_override", _pure.toggle_override),
    ]:
        ctx.api.register(name, _as_handler(fn), module="projects")
    # 视图/列表/树在注册处统一时间口径：往下层传的仍是 epoch，对外只露 +08:00 ISO。
    for name, fn in [
        ("projects.view", _timed(_pure.view)),
        ("projects.present", _timed(_pure.present)),
        ("projects.screen", _timed(_pure.screen, nested=("items",))),
        ("projects.tree", _timed(_pure.tree, nested=("items", "archived"))),
    ]:
        ctx.api.register(name, fn, module="projects")
    ctx.api.register("projects.create", _route_create, "新建项目：归一→造档→查重→落盘→回执", module="projects")
    ctx.api.register("projects.set_root", _route_set_root, "设置项目路径：校验绝对路径→写档案→回执", module="projects")
    ctx.api.register("projects.workspace", _route_workspace, "解析项目工作区：公共层与工单隔离目录", module="projects")
    ctx.api.register("projects.restore", _route_restore, module="projects")
    ctx.api.register("projects.remove", _route_remove, "删除项目：purge 真删，否则归档", module="projects")
    ctx.api.register("projects.rename", _route_rename, "项目改名：查重→迁档→工单引用改挂", module="projects")
    ctx.api.register("projects.toggle", _route_toggle, "项目启停：翻转覆盖层禁用清单，定义正文仍指向公共库", module="projects")
    return True


def _route_create(ctx, payload):
    name = str(payload.get("name") or "").strip()
    if not name:
        return {"ok": False, "code": "missing_name", "status": 400,
                "error": "Supply a project name."}
    paths = _cfg_paths(ctx)
    pid = ctx.api.call("store.id", {"value": name}, caller=None)
    root = _project_root(ctx, pid.get("id"), payload.get("root"))
    now = ctx.api.call("clock.now", {}, caller=None)
    rec = ctx.api.call("projects.build", {
        "id": pid.get("id"), "name": name,
        "root": root,
        "created": now.get("ts")}, caller=None)
    ex = ctx.api.call("store.exists", {"module": "agent/projects",
        "path": _record(paths, pid.get("id"))}, caller=None)
    if ex.get("exists"):
        return ctx.api.call("projects.conflict",
            {"id": pid.get("id"), "tpl": _msg_tpl(ctx).get("conflict")}, caller=None)
    view = ctx.api.call("projects.view", {"rec": rec}, caller=None)
    view["effects"] = [{"kind": "write", "module": "agent/projects",
                "path": _record(paths, pid.get("id")), "value": rec}]
    return view


def _route_set_root(ctx, payload):
    """设置项目路径：读档→守卫→路径校验→写档案；不迁移既有数据，只改变后续工作区解析。"""
    pid = ctx.api.call("store.id", {"value": payload.get("id")}, caller=None)
    paths = _cfg_paths(ctx)
    row = ctx.api.call("store.read", {"module": "agent/projects",
        "path": _record(paths, pid.get("id"))}, caller=None)
    if row.get("value") is None:
        return ctx.api.call("projects.missing",
            {"id": pid.get("id"), "tpl": _msg_tpl(ctx).get("missing")}, caller=None)
    guard = _pure.guard_writable({"rec": row.get("value"), "tpl": _msg_tpl(ctx)})
    if guard.get("ok") is False:
        return guard
    open_rows = ctx.api.call("store.walk", dict(module="agent/tickets",
        root="", pattern=_ticket_glob(ctx, paths)), caller=None).get("rows") or []
    for ticket in open_rows:
        if not ticket or ticket.get("project") != pid["id"] or ticket.get("status") == "closed":
            continue
        if ticket.get("pm"):
            with ctx.storage.claim("agent/logs", ticket["pm"], inspecting=True) as available:
                if not available:
                    raise ctx.ApiError("Pause running tickets before changing workspace.", code="busy", status=409)
    root = _project_root(ctx, pid.get("id"), payload.get("root"))
    now = ctx.api.call("clock.now", {}, caller=None)
    rec = ctx.api.call("projects.rooted", {
        "rec": row.get("value"), "root": root,
        "now": now.get("ts")}, caller=None)
    view = ctx.api.call("projects.view", {"rec": rec}, caller=None)
    view["effects"] = [{"kind": "write", "module": "agent/projects",
                        "path": _record(paths, pid.get("id")), "value": rec}]
    return view


def _route_workspace(ctx, payload):
    """项目工作区只读视图：根路径、公共层、工单隔离目录与当前隔离档位。"""
    pid = ctx.api.call("store.id", {"value": payload.get("id")}, caller=None)
    paths = _cfg_paths(ctx)
    row = ctx.api.call("store.read", {"module": "agent/projects",
        "path": _record(paths, pid.get("id"))}, caller=None)
    if row.get("value") is None:
        return ctx.api.call("projects.missing",
            {"id": pid.get("id"), "tpl": _msg_tpl(ctx).get("missing")}, caller=None)
    rec = row.get("value") or {}
    ws = ctx.api.call("store.workspace", {
        "project": pid.get("id"), "ticket": payload.get("ticket") or "",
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
    pattern = (tickets + "/<工单ID>") if tickets else ""
    ws["ticket_pattern"] = pattern
    ws["layers"] = [
        {"name": "项目根", "path": ws.get("root_label") or "—",
         "scope": "外层边界；工单会话不整体挂载"},
        {"name": "公共文档", "path": dirs.get("documents") or "—",
         "scope": "项目内公共"},
        {"name": "公共日志", "path": dirs.get("logs") or "—",
         "scope": "项目内公共"},
        {"name": "公共交付件", "path": dirs.get("artifacts") or "—",
         "scope": "项目内公共"},
        {"name": "工单工作区", "path": pattern or "—",
         "scope": "仅本工单可见"},
    ]
    return ws


def _route_toggle(ctx, payload):
    """项目启停闭环：读档 → 纯函数翻转覆盖层禁用清单 → 写回项目档案；定义正文不回写公共库。

    项目档案不存在返 missing；类型/标识非法由纯函数返错误形状，不落盘。
    """
    pid = ctx.api.call("store.id", {"value": payload.get("project")}, caller=None)
    paths = _cfg_paths(ctx)
    row = ctx.api.call("store.read", {"module": "agent/projects",
        "path": _record(paths, pid.get("id"))}, caller=None)
    if row.get("value") is None:
        return ctx.api.call("projects.missing",
            {"id": pid.get("id"), "tpl": _msg_tpl(ctx).get("missing")}, caller=None)
    guard = _pure.guard_writable({"rec": row.get("value"), "tpl": _msg_tpl(ctx)})
    if guard.get("ok") is False:
        return guard
    kind = str(payload.get("kind") or "")
    target = str(payload.get("id") or "")
    if kind == "roles":
        seed = ctx.api.call("store.read", {"module": "agent/library",
                                           "path": "seed.yaml"}, caller=None).get("value") or {}
        user = ctx.api.call("store.read", {"module": "agent/library",
                                           "path": "roles.yaml"}, caller=None).get("value") or {}
        known = {str(r.get("id") or "") for r in (seed.get("roles") or []) if isinstance(r, dict)}
        known |= {str(k) for k in (user or {}) if k}
        if target not in known:
            return {"ok": False, "code": "role_not_found", "status": 404,
                    "error": "Unknown role %s." % target}
    now = ctx.api.call("clock.now", {}, caller=None)
    cascaded = []
    cascaded_names = []
    if payload.get("kind") == "tools" and payload.get("enabled") is False:
        lib = ctx.api.call("store.read", {"module": "agent/library",
                                          "path": "roles.yaml"}, caller=None)
        tool_id = str(payload.get("id") or "")
        for role_id, role in (lib.get("value") or {}).items():
            if tool_id in [str(t) for t in ((role or {}).get("tools") or [])]:
                cascaded.append(str(role_id))
                cascaded_names.append(str((role or {}).get("cn") or role_id))
    rec = ctx.api.call("projects.toggle_override", {
        "rec": row.get("value"), "kind": payload.get("kind"),
        "id": payload.get("id"), "enabled": payload.get("enabled"),
        "cascade_roles": cascaded,
        "now": now.get("ts"), "tpl": _msg_tpl(ctx)}, caller=None)
    if rec.get("ok") is False:
        return rec
    view = ctx.api.call("projects.view", {"rec": rec}, caller=None)
    view["overrides"] = ctx.api.call("projects.override_parts",
                                     {"rec": rec}, caller=None)
    view["cascaded"] = cascaded
    view["cascaded_names"] = cascaded_names
    view["effects"] = [{"kind": "write", "module": "agent/projects",
                        "path": _record(paths, pid.get("id")), "value": rec}]
    return view


def _ticket_glob(ctx, paths):
    """清扫用宽 glob：工单目录大小写由历史数据决定，不能只认 `T-`。

    glob 归 tickets 模块所有，不能拿 projects.paths 的展示口径凑数：
    `ticket_glob` 约定大写 T-，删除/归档要按事实扫描，否则小写 `t-*`
    的历史工单会被漏掉，知识/日志目录就留成孤儿。
    """
    row = ctx.api.call("config.get", {"key": "tickets.paths"}, caller=None)
    tpaths = row.get("value") or {}
    return (tpaths.get("purge_glob") or tpaths.get("ticket_glob")
            or paths.get("purge_glob") or paths.get("ticket_glob") or "")


def _purge_tickets(ctx, pid):
    """真删项目时清掉它名下的工单：工单必属项目，不能留指向空项目的孤儿单。

    返回 (effects, 被删工单 id 集合)；会话只记 ticket 不记 project，要靠这组 id 回扫。
    除了逐单目录，再整棵删一次项目工单树：glob 大小写/布局漂移漏扫时也不能留残档。
    """
    effects = []
    ticket_ids = []
    paths = _cfg_paths(ctx)
    listed = ctx.api.call("store.glob", {
        "module": "agent/tickets", "pattern": _ticket_glob(ctx, paths)}, caller=None)
    for rel in listed.get("items") or []:
        # 路径形状：projects/<project>/tickets/<id>/ticket.yaml
        segs = str(rel).split("/")
        if len(segs) != 5:
            continue
        if segs[1] != pid:
            continue
        ticket_ids.append(segs[3])
        tp = paths.get("ticket_prefix") or ""
        effects.append({"kind": "remove_dir", "module": "agent/tickets",
                        "path": tp.format(project=segs[1], seg=segs[3]) if tp else segs[3]})
    t = paths.get("project_dir") or ""
    effects.append({"kind": "remove_dir", "module": "agent/tickets",
                    "path": t.format(pid=pid) if t else pid})
    return effects, ticket_ids


def _purge_sessions(ctx, ticket_ids, project_id=""):
    """清掉挂在被删项目/工单上的 PM/角色会话。

    按会话记录的归属匹配：ticket 命中被删工单，或 project 命中被删项目。只认 ticket
    会漏掉“项目级会话已落盘、ticket 字段尚未写全”的记录，留下孤儿。
    

    删文件前先 stop 后台线程并等收尾：未定稿的线程若在 remove 后再落盘，会把会话写回。
    """
    if not ticket_ids:
        return []
    ids = {str(x).lower() for x in ticket_ids}
    effects = []
    removed = []
    listed = ctx.api.call("store.glob", {
        "module": "agent/logs",
        "pattern": _cfg_logs(ctx).get("session_glob") or ""}, caller=None)
    for rel in listed.get("items") or []:
        row = ctx.api.call("store.read", {
            "module": "agent/logs", "path": rel}, caller=None)
        rec = row.get("value") or {}
        by_ticket = str(rec.get("ticket") or "").lower() in ids
        by_project = bool(project_id) and str(rec.get("project") or "") == str(project_id)
        if not (by_ticket or by_project):
            continue
        sid = rec.get("id") or str(rel.rsplit("/", 1)[-1])[:-5]
        ctx.runtime.stop(sid)
        effects.append({"kind": "remove", "module": "agent/logs", "path": rel})
        removed.append(rel)
    if removed:
        purge = ctx.api.call("logs.purge", {"paths": removed}, caller=None)
        effects += purge.get("effects") or []
    return effects


def _purge_legacy_ticket_logs(ctx, ticket_ids):
    """清旧布局的工单日志目录：`tickets/<tid>/`。

    新布局把工单日志收进 `projects/<pid>/tickets/<tid>/`，项目树一删就干净；
    旧布局留在顶层 `tickets/`，不按工单清就会成为“工单没了、日志还在”的孤儿。
    路径取 logs 自己的配置，不让项目模块替日志拼路径。
    """
    cfg = _cfg_logs(ctx)
    tpl = cfg.get("legacy_ticket") or ""
    if not tpl:
        return []
    effects = []
    for tid in ticket_ids:
        nid = ctx.api.call("store.id", {"value": tid}, caller=None).get("id")
        for seg in {nid, str(tid)}:
            if seg:
                effects.append({"kind": "remove_dir", "module": "agent/logs",
                                "path": tpl.format(ticket=seg)})
    return effects


def _purge_ticket_knowledge(ctx, ticket_ids):
    """清掉被删工单的 ticket 层知识；该层前缀 tickets/<tid>，tid 经 store.id 归一为小写。"""
    effects = []
    # 知识层的 ticket 前缀是知识自己的模板，不能拿项目层模板顶替。
    kp = ctx.api.call("config.get", {"key": "knowledge.paths"}, caller=None).get("value") or {}
    tp = kp.get("ticket") or ""
    for tid in ticket_ids:
        nid = ctx.api.call("store.id", {"value": tid}, caller=None).get("id")
        for seg in {nid, str(tid)}:
            if seg:
                effects.append({"kind": "remove_dir", "module": "agent/knowledge",
                                "path": tp.format(ticket=seg) if tp else seg})
    return effects


def _purge_project_tree(ctx, module, pid, cfg_key, template_key, ident_key):
    """清掉项目在某个模块里的整棵前缀目录。

    路径模板必须取该模块自己的配置：projects.paths 只属于项目档案，不能拿它去
    拼 knowledge/artifacts/logs 的路径。默认模板字面相同会掩盖配置覆盖后的错删。
    """
    cfg = ctx.api.call("config.get", {"key": cfg_key}, caller=None).get("value") or {}
    t = cfg.get(template_key) or ""
    rel = t.format(**{ident_key: pid}) if t else pid
    return [{"kind": "remove_dir", "module": module, "path": rel}]


def _purge_indexes(ctx, pid, ticket_ids):
    """索引也是项目归属的一部分：目录删完必须同时摘掉知识/产物/日志清单条目。

    三个模块各自算前缀、各自写清单；项目模块只发归属，不替它们拼路径。
    """
    effects = []
    for demand, payload in [
        ("knowledge.purge", {"project": pid, "tickets": ticket_ids}),
        ("artifacts.purge", {"project": pid, "tickets": ticket_ids}),
        ("logs.purge", {"project": pid, "tickets": ticket_ids}),
    ]:
        out = ctx.api.call(demand, payload, caller=None)
        effects += (out or {}).get("effects") or []
    return effects


def _route_restore(ctx, payload):
    pid = payload["id"]
    path = _record(_cfg_paths(ctx), pid)
    address = dict(module="agent/projects", path=path)
    rec = ctx.api.call("store.read", address, caller=None).get("value") or {}
    if rec.get("id") != pid or not rec.get("archived"):
        raise ctx.ApiError("Select an archived project.", code="not_archived", status=409)
    updated = dict(rec, archived=False, updated=ctx.api.call("clock.now", {}, caller=None)["ts"])
    result = ctx.api.call("store.cas", dict(address, expected=rec, value=updated), caller=None)
    if not result.get("ok"):
        raise ctx.ApiError("Project changed. Refresh the list.", code="restore_conflict", status=409)
    return ctx.api.call("projects.view", {"rec": updated}, caller=None)


def _route_remove(ctx, payload):
    paths = _cfg_paths(ctx)
    pid = ctx.api.call("store.id", {"value": payload.get("id")}, caller=None)
    row = ctx.api.call("store.read", {"module": "agent/projects",
        "path": _record(paths, pid.get("id"))}, caller=None)
    if payload.get("purge") is True:
        # 删除必须命中真实档案；否则任意 id 都能触发目录清理，误删不再有边界。
        if row.get("value") is None:
            return ctx.api.call("projects.missing",
                {"id": pid.get("id"), "tpl": _msg_tpl(ctx).get("missing")}, caller=None)
        # 彻底删除不受归档限制：归档是"只读封存"，不是"防删除"；删掉归档项目是合法收尾。
        ticket_effects, ticket_ids = _purge_tickets(ctx, pid.get("id"))
        selected = payload.get("owners")
        if (payload.get("id") != pid["id"] or payload.get("confirm") != pid["id"]
                or row["value"].get("id") != pid["id"] or not isinstance(selected, dict)
                or set(selected) != set(ticket_ids)):
            raise ctx.ApiError("Project or tickets changed. Review the current deletion scope.",
                               code="project_scope", status=409)
        if ticket_ids:
            ctx.api.call("tickets.delete", dict(project=pid["id"], ids=ticket_ids,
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
                raise ctx.ApiError("Could not remove project commands.", code="project_commands", status=409)
        effects = list(ticket_effects)
        effects += _purge_sessions(ctx, ticket_ids, pid.get("id"))
        effects += _purge_ticket_knowledge(ctx, ticket_ids)
        effects += _purge_legacy_ticket_logs(ctx, ticket_ids)
        effects += _purge_project_tree(ctx, "agent/artifacts", pid.get("id"),
                                        "artifacts.paths", "project", "project")
        effects += _purge_project_tree(ctx, "agent/knowledge", pid.get("id"),
                                        "knowledge.paths", "project_dir", "id")
        effects += _purge_project_tree(ctx, "agent/logs", pid.get("id"),
                                        "logs.paths", "project", "project")
        effects += _purge_indexes(ctx, pid.get("id"), ticket_ids)
        effects.append({"kind": "remove", "module": "agent/projects",
                        "path": _record(paths, pid.get("id"))})
        out = ctx.api.call("projects.deleted", {"id": pid.get("id")}, caller=None)
        out["effects"] = effects
        return out
    paths2 = _cfg_paths(ctx)
    listed = ctx.api.call("store.glob", {
        "module": "agent/tickets", "pattern": _ticket_glob(ctx, paths2)}, caller=None)
    open_ids = []
    for rel in listed.get("items") or []:
        segs = str(rel).split("/")
        if len(segs) != 5 or segs[1] != pid.get("id"):
            continue
        trow = ctx.api.call("store.read", {"module": "agent/tickets", "path": rel}, caller=None)
        trec = trow.get("value") or {}
        if trec and trec.get("status") != "closed":
            open_ids.append(trec.get("id") or segs[3])
    guard = _pure.guard_archive({
        "rec": row.get("value"), "open_tickets": open_ids,
        "tpl": _msg_tpl(ctx)})
    if guard.get("ok") is False:
        return guard
    now = ctx.api.call("clock.now", {}, caller=None)
    rec = ctx.api.call("projects.archive", {"rec": row.get("value"),
        "now": now.get("ts")}, caller=None)
    view = ctx.api.call("projects.view", {"rec": rec}, caller=None)
    view["effects"] = [{"kind": "write", "module": "agent/projects",
                        "path": _record(paths, pid.get("id")), "value": rec}]
    return view


def _route_rename(ctx, payload):
    """改名只改显示名，项目 id 是稳定身份，不跟着名字漂移。

    id 一变，工单/知识/产物/日志四套目录与清单都会留在旧 id 下，之后的删除只能
    收拾新 id，旧数据就成了孤儿。身份与展示分离，改名不再触发任何跨目录搬迁。
    """
    pid = ctx.api.call("store.id", {"value": payload.get("id")}, caller=None).get("id")
    paths = _cfg_paths(ctx)
    row = ctx.api.call("store.read", {"module": "agent/projects",
        "path": _record(paths, pid)}, caller=None)
    if row.get("value") is None:
        return ctx.api.call("projects.missing",
            {"id": pid, "tpl": _msg_tpl(ctx).get("missing")}, caller=None)
    guard = _pure.guard_writable({"rec": row.get("value"), "tpl": _msg_tpl(ctx)})
    if guard.get("ok") is False:
        return guard
    name = str(payload.get("name") or "").strip()
    if not name:
        tpl = _msg_tpl(ctx).get("missing_name") or ""
        return {"ok": False, "code": "missing_name", "status": 400,
                "error": tpl}
    target = ctx.api.call("store.id", {"value": name}, caller=None).get("id") or ""
    if target and target != pid:
        ex = ctx.api.call("store.exists", {"module": "agent/projects",
            "path": _record(paths, target)}, caller=None)
        if ex.get("exists"):
            return ctx.api.call("projects.conflict",
                {"id": target, "tpl": _msg_tpl(ctx).get("conflict")}, caller=None)
    now = ctx.api.call("clock.now", {}, caller=None)
    rec = ctx.api.call("projects.renamed", {
        "rec": row.get("value"), "id": pid, "name": name,
        "now": now.get("ts")}, caller=None)
    view = ctx.api.call("projects.view", {"rec": rec}, caller=None)
    view["effects"] = [{"kind": "write", "module": "agent/projects",
                        "path": _record(paths, pid), "value": rec}]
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


def _as_handler(fn):
    """装配适配：纯函数只收 payload，路由协议仍是 fn(ctx, payload)；paths 缺省注入。"""
    def handler(ctx, payload):
        payload = dict(payload or {})
        if "paths" not in payload:
            payload["paths"] = _cfg_paths(ctx)
        return fn(payload)
    return handler
