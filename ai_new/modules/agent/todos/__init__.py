"""Run the ticket relay and maintain its passive task list."""
from __future__ import annotations

from .private import _context, _execute, _label_tree, _pure, _replay, _tool_labels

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
    ctx.api.register("todos.replay", _replay.replay, module="todos", internal=True)
    _context.register(ctx)
    _tool_labels.register(ctx)
    _label_tree.register(ctx)
    ctx.api.register("todos.recall_tools", _tool_labels.recall_session,
                     "Look up label paths for the tools offered in a session.", module="todos", internal=True)
    ctx.api.register("todos.run_ticket", _execute.run_ticket, module="todos", internal=True)
    ctx.api.register("todos.apply", _route_apply,
                     "Apply Todo operations and return a session patch.", module="todos")
    ctx.api.register("todos.context", _route_context,
                     "Render the current Todo list as a system message.", module="todos")
    if not ctx.tools.has("todo"):
        ctx.tools.register(
            "todo",
            "Read and edit this ticket's private Todo list. List returns todos and counts. "
            "On not_found, list the saved IDs before retrying. Editing the list does not dispatch work.",
            [{"name": "action", "type": "string", "required": True,
             "variants": {"list": {}, "clear": {}, "replace": dict(required=["items"]),
                          "add": dict(required=["text"], optional=["id", "status"]),
                          "update": dict(required=["id"], optional=["text", "status"]),
                          "remove": dict(required=["id"])}},
             {"name": "id", "type": "string", "required": False,
              "desc": "On add, set an ID for safe retries. Same ID and data return the saved Todo. Omitting ID creates another Todo every call. Use an existing ID for update or remove."},
             {"name": "text", "type": "string", "required": False,
              "desc": "Nonblank task text required for add. Optional for update."},
             {"name": "status", "type": "string", "required": False,
              "enum": ["pending", "doing", "done"], "desc": "Defaults to pending on add."},
             {"name": "items", "type": "list", "items": {
                 "type": "object", "required": ["text"], "properties": {
                     "id": {"type": "string"}, "text": {"type": "string"},
                     "status": {"type": "string", "enum": ["pending", "doing", "done"]},
                     "note": {"type": "string"}}}, "required": False,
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
    if payload.get("todo_owner") and any("calls" in n or "kind" in n for n in payload.get("todos") or []):
        return dict(ok=False, code="managed_todo", error="Historical execution records are read-only.")
    if not isinstance(payload.get("args"), dict):
        # Demand input may contain tool arguments directly.
        payload["args"] = payload
    payload["tpl"] = _msg_tpl(ctx)
    payload["limit"] = None if payload.get("todo_owner") else _limit(ctx)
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

