"""Execute a single ticket Todo graph and expose its list view."""
from __future__ import annotations

from .private import _context, _execute, _label_tree, _pure, _tool_labels

def _limit(ctx):
    """Use the configured limit. A missing value prevents additions."""
    v = ctx.api.call("config.get", {"key": "todos.max_items"}, caller=None).get("value")
    return int(v or 0)


def _msg_tpl(ctx):
    """Read Todo message templates or use an empty mapping."""
    row = ctx.api.call("store.read", {
        "module": "agent/todos", "path": "messages.yaml"}, caller=None)
    return row.get("value") or {}


def setup(ctx):
    _context.register(ctx)
    _tool_labels.register(ctx)
    _label_tree.register(ctx)
    ctx.api.register("todos.recall_tools", _tool_labels.recall_session,
                     "Recall selection questions for the tools offered in a session.", module="todos", internal=True)
    ctx.api.register("todos.run_ticket", _execute.run_ticket, module="todos", internal=True)
    ctx.api.register("todos.apply", _route_apply,
                     "Apply Todo operations and return a session patch.", module="todos")
    ctx.api.register("todos.context", _route_context,
                     "Render the current Todo list as a system message.", module="todos")
    if not ctx.tools.has("todo"):
        ctx.tools.register(
            "todo",
            _msg_tpl(ctx).get("todo_tool_desc") or "",
            [{"name": "action", "type": "string", "required": True,
             "desc": _msg_tpl(ctx).get("todo_tool_action") or ""},
             {"name": "id", "type": "string", "required": False,
              "desc": "Use a todo ID from list for update and remove. On add, supply a unique ID to avoid defaulting to the session ticket ID."},
             {"name": "text", "type": "string", "required": False,
              "desc": "Nonblank task text required for add. Optional for update."},
             {"name": "status", "type": "string", "required": False,
              "desc": "pending (default for add), doing or done."},
             {"name": "items", "type": "list", "items": {"type": "object"}, "required": False,
              "desc": _msg_tpl(ctx).get("todo_tool_items") or ""}],
            None, module="todos", kinds=None, deps={}, builtin=True,
            demand="todo-write")
    return True


def _session_id(payload):
    """Accept the session ID in args or at the top level."""
    args = payload.get("args") if isinstance(payload.get("args"), dict) else {}
    return str(payload.get("session") or args.get("session")
               or payload.get("session_id") or "")


def _session_exists(ctx, sid):
    """Check the session record. Return None if the lookup is unavailable for direct tool calls."""
    try:
        logs = ctx.api.call("config.get", {"key": "logs.paths"}, caller=None).get("value") or {}
        sp = ctx.api.call("sessions.record_path",
                          {"paths": logs, "id": sid}, caller=None) or {}
        row = ctx.api.call("store.read",
                           {"module": "agent/logs", "path": sp.get("path")}, caller=None)
        return bool((row or {}).get("value"))
    except Exception:  # noqa: BLE001 - Direct calls can lack a session store.
        return None


def _route_apply(ctx, payload):
    """Return a session patch and effects only when the list changes."""
    payload = dict(payload or {})
    if payload.get("todo_owner") and (payload.get("args") or {}).get("action") != "list":
        args = payload.get("args") or {}
        if args.get("action") == "add" and args.get("tool") == "todo":
            return _execute.inquiry_add(ctx, payload.get("todos") or [], args)
        return {"ok": False, "code": "managed_todo", "status": 409,
                "error": "Submit work to the ticket. A Todo advances only through its current receipt."}
    if not isinstance(payload.get("args"), dict):
        # Demand input may contain tool arguments directly.
        payload["args"] = payload
    payload["tpl"] = _msg_tpl(ctx)
    payload["limit"] = _limit(ctx)
    sid = _session_id(payload)
    if sid and _session_exists(ctx, sid) is False:
        # Q.act.pre requires an existing session.
        return {"ok": False, "code": "not_found", "status": 404,
                "error": payload["tpl"].get("session_missing") or ("Session not found: %s" % sid)}
    out = _pure.apply_ops(payload)
    if out.get("ok") and out.get("changed"):
        out["session_patch"] = {"todos": out["todos"]}
        # The session checkpoint persists the patch.
        effect = {"kind": "write", "module": "agent/logs", "target": "session",
                  "via": "session_patch", "patch": {"todos": out["todos"]}}
        if sid:
            effect["session"] = sid
        out["effects"] = [effect]
        out["tip"] = payload["tpl"].get("todowrite_tip") or ""
    return out


def _route_context(ctx, payload):
    """Return the entire list as a system message or None for an empty list (Q.bound.list)."""
    payload = dict(payload or {})
    payload["tpl"] = _msg_tpl(ctx)
    return _pure.context(payload)

