"""Execute a single PM-owned Todo state machine and expose its list view."""
from __future__ import annotations

from .private import _execute, _pure

def _limit(ctx):
    """待办上限只有一处来源：配置；读不到就按 0 处理（等于不收新条目），不在这里写死。"""
    v = ctx.api.call("config.get", {"key": "todos.max_items"}, caller=None).get("value")
    return int(v or 0)


def _msg_tpl(ctx):
    """消息模板表：待办模块自己的 data，读不到就退化成空。"""
    row = ctx.api.call("store.read", {
        "module": "agent/todos", "path": "messages.yaml"}, caller=None)
    return row.get("value") or {}


def setup(ctx):
    ctx.api.register("todos.run_ticket", _execute.run_ticket, module="todos", internal=True)
    ctx.api.register("todos.apply", _route_apply,
                     "待办增删查改：纯函数成形，回落盘用的会话补丁", module="todos")
    ctx.api.register("todos.context", _route_context,
                     "待办上下文：当前清单拼成一条 system 消息", module="todos")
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
    """从工具入参/需求 input 里取会话 id：args.session 与顶层 session 都认。"""
    args = payload.get("args") if isinstance(payload.get("args"), dict) else {}
    return str(payload.get("session") or args.get("session")
               or payload.get("session_id") or "")


def _session_exists(ctx, sid):
    """会话档存在性：经 sessions.record_path + store.read 反查。

    返回 True/False；链路未装配（单测假 ctx、直调工具）时返回 None，不阻断无会话直调。
    """
    try:
        logs = ctx.api.call("config.get", {"key": "logs.paths"}, caller=None).get("value") or {}
        sp = ctx.api.call("sessions.record_path",
                          {"paths": logs, "id": sid}, caller=None) or {}
        row = ctx.api.call("store.read",
                           {"module": "agent/logs", "path": sp.get("path")}, caller=None)
        return bool((row or {}).get("value"))
    except Exception:  # noqa: BLE001 — 反查链路缺失时退化为不校验，不能拖垮工具直调
        return None


def _route_apply(ctx, payload):
    """待办动作：当前表 + 本次参数 → 新表；有改动才回会话补丁与 effects，由会话快照落盘。"""
    payload = dict(payload or {})
    if payload.get("todo_owner") and (payload.get("args") or {}).get("action") != "list":
        return {"ok": False, "code": "managed_todo", "status": 409,
                "error": "Submit work to the PM. A Todo advances only through its current receipt."}
    if not isinstance(payload.get("args"), dict):
        # 工具经需求进来时入参就是工具参数本身，直接当动作参数用
        payload["args"] = payload
    payload["tpl"] = _msg_tpl(ctx)
    payload["limit"] = _limit(ctx)
    sid = _session_id(payload)
    if sid and _session_exists(ctx, sid) is False:
        # 需求 Q.act.pre：记录已存在是前提；会话档缺失即 not_found，不静默建空表
        return {"ok": False, "code": "not_found", "status": 404,
                "error": payload["tpl"].get("session_missing") or ("会话不存在：%s" % sid)}
    out = _pure.apply_ops(payload)
    if out.get("ok") and out.get("changed"):
        out["session_patch"] = {"todos": out["todos"]}
        # effects 描述“写会话档”这一落盘意图：实际写盘由会话检查点消费 session_patch 完成，
        # 工具本身不直接写 agent/logs（与 claim“不自己写盘”一致）。
        effect = {"kind": "write", "module": "agent/logs", "target": "session",
                  "via": "session_patch", "patch": {"todos": out["todos"]}}
        if sid:
            effect["session"] = sid
        out["effects"] = [effect]
        out["tip"] = payload["tpl"].get("todowrite_tip") or ""
    return out


def _route_context(ctx, payload):
    """待办上下文：拼成 system 消息；空表回 None 让编排跳过。

    todo-context 需求 Q.bound.list 要求全量返回、不截断，且无 config 项，
    因此这里不再读 todos.max_items / 不传 limit（纯函数侧 limit=None 即不截断）。
    """
    payload = dict(payload or {})
    payload["tpl"] = _msg_tpl(ctx)
    return _pure.context(payload)

