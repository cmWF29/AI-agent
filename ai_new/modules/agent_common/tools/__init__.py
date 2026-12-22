"""Register, allowlist and execute tools and probe dependencies. Demands explicitly orchestrate writes."""
from __future__ import annotations

import platform

from .private import _registry, _pure, _commands

def _msg_tpl(ctx):
    """Read tool messages or use an empty mapping."""
    row = ctx.api.call("store.read", {
        "module": "agent_common/tools", "path": "messages.yaml"}, caller=None)
    return row.get("value") or {}


def setup(ctx):
    """Expose the tool registry on the context."""
    ctx.tools = _registry.ToolRegistry(ctx)
    # Only the in-process agent can execute this route. Console actions use demand_engine.
    ctx.api.register("tools.execute", _route_execute,
                     "Execute a registered tool. Respect project exclusions.",
                     module="tools", internal=True)
    ctx.api.register("tools.pick", _route_pick,
                     "List available built-in and project tools subject to project exclusions.", module="tools")
    ctx.tools.install("agent_common/tools", exec=_tool_exec, project_tool=_project_tool)
    return ctx.tools


def _exec_cwd(ctx, raw, session):
    """Resolve cwd through the store within project and ticket boundaries. Preserve legacy projects without a workspace root."""
    session = session or {}
    project = session.get("project") or ""
    if not project:
        return {"ok": True, "cwd": raw or "", "ensure": False}
    ws = ctx.api.call("projects.workspace", {
        "id": project, "ticket": session.get("ticket") or "",
        "cwd": raw or ""}, caller=None)
    if not ws.get("ok"):
        tpl = _msg_tpl(ctx).get("workspace_unavailable") or ""
        return {"ok": False, "code": ws.get("code") or "workspace_unavailable",
                "error": tpl.format(error=ws.get("error") or "") if tpl else
                (ws.get("error") or "")}
    if ws.get("mode") != "root":
        return {"ok": True, "cwd": raw or "", "ensure": False,
                "sandbox": {"engine": "path"}}
    if not raw:
        return {"ok": True, "cwd": ws.get("cwd") or "", "ensure": True,
                "sandbox": ws.get("sandbox") or {"engine": "path"}}
    if not ws.get("cwd_allowed") or ws.get("cwd_other_ticket"):
        tpl = _msg_tpl(ctx).get("cwd_outside") or ""
        return {"ok": False, "code": "cwd_outside",
                "error": tpl.format(path=ws.get("cwd") or raw) if tpl else
                (ws.get("cwd") or raw)}
    return {"ok": True, "cwd": ws.get("cwd") or raw, "ensure": False,
            "sandbox": ws.get("sandbox") or {"engine": "path"}}


def _argv_list(args):
    """Require an array of strings. Iterating a command string would split it into characters."""
    raw = (args or {}).get("argv")
    if raw is None:
        return []
    return [str(a) for a in raw] if isinstance(raw, (list, tuple)) else None


def _argv_shape_error(ctx, args):
    raw = (args or {}).get("argv")
    if isinstance(raw, str) and raw.lstrip().startswith("["):
        return dict(ok=False, code="bad_request",
                    error='argv is a quoted string. Pass the array itself, e.g. {"argv":["git","status"]}. Nothing ran.')
    tpl = _msg_tpl(ctx).get("argv_must_be_list") or ""
    return {"ok": False, "code": "bad_request",
            "error": tpl or "Supply argv as an array of strings such as [\"git\",\"status\"]. A command string is invalid."}


_SHELLS = ("bash", "sh", "dash", "zsh", "ksh")


def _shell_wrapped(argv):
    """Detect nested shell calls that hide write operations from stage checks."""
    if not argv:
        return False
    head = argv[0]
    rest = argv[1:]
    if head == "env":
        cut = next((i for i, x in enumerate(rest)
                    if not x.startswith("-") and "=" not in x), None)
        if cut is None:
            return False
        head, rest = rest[cut], rest[cut + 1:]
    if head not in _SHELLS:
        return False
    return any(x == "-c" or (x.startswith("-") and "c" in x[1:]) for x in rest)


async def _tool_exec(ctx, args, session=None):
    """Pass argv directly to exec.run with timeout and cancellation support."""
    argv = _argv_list(args)
    if argv is None:
        return _argv_shape_error(ctx, args)
    if not argv:
        return {"ok": False, "error": _msg_tpl(ctx).get("argv_required") or "",
                "code": "bad_request"}
    if _shell_wrapped(argv):
        return {"ok": False,
                "error": _msg_tpl(ctx).get("shell_wrapper_forbidden") or "",
                "code": "shell_wrapper_forbidden"}
    cwd = _exec_cwd(ctx, (args or {}).get("cwd") or "", session)
    if cwd.get("ok") is False:
        return cwd
    cap = (args or {}).get("max_out_chars")
    if cap is not None and (type(cap) is not int or cap < 0):
        return {"ok": False, "code": "bad_request", "error": "max_out_chars must be a nonnegative integer."}
    return await ctx.api.acall("exec.run", {
        "argv": argv, "max_out_chars": cap if cap is not None else 0, "cancel": (session or {}).get("cancel"),
        "cwd": cwd.get("cwd") or "",
        "ensure_cwd": bool(cwd.get("ensure")),
        "sandbox": cwd.get("sandbox") or {"engine": "path"},
        "timeout": (args or {}).get("timeout") or 300}, caller=None)


async def execute(ctx, name, args, session=None):
    """Run a tool and leave persistence to the caller."""
    return await ctx.tools.execute(name, args, session=session)


def list_tools(ctx):
    """Return sanitized built-in tool descriptions."""
    return ctx.tools.list_tools()


def _exclusions(ctx, project):
    if not project:
        return []
    row = ctx.api.call("store.read", {"module": "agent/projects", "path": project + ".yaml"}, caller=None)
    disabled = ctx.api.call("projects.override_parts", {"rec": row.get("value")}, caller=None)["tools"]
    return [*disabled, "exec"] if "shell" in disabled and "exec" not in disabled else disabled


def _project_tool(ctx, args, session=None):
    project = (session or {}).get("project")
    if not project:
        return dict(ok=False, code="missing_project", error="Open the project before managing its tools.")
    disabled = _exclusions(ctx, project)
    if "exec" in disabled or ("catalog" in session and "exec" not in session["catalog"]):
        return dict(ok=False, code="no_tool", error="exec is unavailable in this session.")
    reserved = set(disabled) | _commands.RESERVED
    if isinstance(args.get("name"), str) and ctx.tools.has(args["name"]):
        reserved.add(args["name"])
    try:
        return _commands.change(ctx, project, args, reserved)
    except ValueError as exc:
        return dict(ok=False, code="project_tool", error=str(exc))


def _route_pick(ctx, payload):
    """Combine registered tools and apply project exclusions."""
    session = payload.get("session")
    builtin = ctx.tools.list_tools(session) if session is not None else ctx.tools.list_tools()
    disabled_names = _exclusions(ctx, payload.get("project"))
    if "exec" in disabled_names:
        disabled_names = [*disabled_names, "project_tool"]
    reserved = set(disabled_names) | _commands.RESERVED
    picked = _pure.pickp({"items": builtin, "disabled": disabled_names})
    for item in picked["items"]:
        if item["name"] == "exec":
            item["host"] = platform.system()
    _commands.expose(ctx, payload.get("project"), picked["items"], reserved)
    return picked


async def _route_execute(ctx, payload):
    """Check project exclusions and invoke the registered tool or its external placeholder."""
    name = payload.get("name")
    session = payload.get("session")
    disabled_names = _exclusions(ctx, (session or {}).get("project"))
    if name in set(disabled_names):
        tpl = _msg_tpl(ctx).get("tool_disabled") or ""
        raise ctx.ApiError(tpl.format(name=name) if tpl else "", code="no_tool", status=404)
    catalog = (session or {}).get("catalog") or {}
    selected = catalog.get(name, {})
    if selected.get("module") == "project_command":
        project = session.get("project")
        current = _commands.command((_commands.read(ctx) or {}).get(project, {}).get(name))
        if ("exec" in disabled_names or "exec" not in catalog or ctx.tools.has(name)
                or not current or current != selected.get("binding")):
            return dict(ok=False, code="stale_tool", error="No command ran. Select the current project tool again.")
        args = dict(payload.get("args") or {})
        extra = args.get("argv", [])
        if not isinstance(extra, list) or not all(isinstance(x, str) for x in extra):
            return _argv_shape_error(ctx, args)
        args["argv"] = current["argv"] + extra
        name, payload = "exec", dict(payload, name="exec", args=args)
    if not ctx.tools.has(name):
        raise ctx.ApiError("No registered tool named " + str(name), code="no_tool", status=404)
    return await ctx.tools.execute(name, payload.get("args"), session=session,
                                   defer=bool(payload.get("defer")))
