"""Register and execute tools with the selected project's bindings and exclusions."""
from __future__ import annotations

from hive_policy import module_text, policy, project_record_path, renderer_binding, valid_image_arguments

import platform
import re

from .private import _registry, _pure, _commands, _mcp

# exec.run uses zero for full streams. An omitted field requests its internal cap.
_RETAIN_FULL_STREAM = 0


def setup(ctx):
    """Expose the tool registry on the context."""
    ctx.tools = _registry.ToolRegistry(ctx)
    # Only the in-process agent can execute this route. Console actions use demand_engine.
    ctx.api.register("tools.execute", _route_execute,
                     "Execute a registered tool. Respect project exclusions.",
                     module="tools", internal=True)
    ctx.api.register("tools.pick", _route_pick,
                     "List available built-in and project tools subject to project exclusions.", module="tools")
    ctx.api.register("tools.manage_command", _manage_command, module="tools", internal=True)
    ctx.tools.install("agent_common/tools", exec=_tool_exec, fetch_url=_fetch_url, project_tool=_project_tool)
    return ctx.tools


def _exec_cwd(ctx, raw, session):
    """Resolve cwd in the configured project root or the default ticket workspace."""
    session = session or {}
    project = session.get("project") or ""
    if not project:
        return {"ok": True, "cwd": raw or "", "ensure": False}
    ws = ctx.api.call("projects.workspace", {
        "id": project, "ticket": session.get("ticket") or "",
        "cwd": raw or ""}, caller=None)
    if not ws.get("ok"):
        return {"ok": False, "code": ws.get("code") or "workspace_unavailable",
                "error": module_text("agent_common/tools", "workspace_unavailable", error=ws.get("error") or "")}
    if not ws.get("cwd"):
        return {"ok": True, "cwd": raw or "", "ensure": False,
                "sandbox": {"engine": "path"}}
    if not ws.get("cwd_allowed") or ws.get("cwd_other_ticket"):
        return {"ok": False, "code": "cwd_outside",
                "error": module_text("agent_common/tools", "cwd_outside", path=raw)}
    return {"ok": True, "cwd": ws["cwd"], "ensure": ws.get("cwd_default") is True,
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
                    error=module_text("agent_common/tools", "argv_quoted"))
    return {"ok": False, "code": "bad_request",
            "error": module_text("agent_common/tools", "argv_must_be_list")}


async def _tool_exec(ctx, args, session=None):
    """Pass argv directly to exec.run with timeout and cancellation support."""
    argv = _argv_list(args)
    if argv is None:
        return _argv_shape_error(ctx, args)
    if not argv:
        return {"ok": False, "error": module_text("agent_common/tools", "argv_required"),
                "code": "bad_request"}
    cwd = _exec_cwd(ctx, (args or {}).get("cwd") or "", session)
    if cwd.get("ok") is False:
        return cwd
    cap = (args or {}).get("max_out_chars")
    if cap is None:
        cap = _RETAIN_FULL_STREAM
    elif type(cap) is not int or cap < _RETAIN_FULL_STREAM:
        return {"ok": False, "code": "bad_request", "error": module_text("agent_common/tools", "invalid_limit")}
    return await ctx.api.acall("exec.run", {
        "argv": argv, "max_out_chars": cap, "cancel": (session or {}).get("cancel"),
        "cwd": cwd.get("cwd") or "",
        "ensure_cwd": bool(cwd.get("ensure")),
        "sandbox": cwd.get("sandbox") or {"engine": "path"},
        "timeout": (args or {}).get("timeout") or policy.command.timeout_seconds}, caller=None)


async def _fetch_url(ctx, args, session=None):
    if session and "catalog" in session and "exec" not in session["catalog"]:
        return dict(ok=False, code="no_tool", error=module_text("agent_common/tools", "tool_disabled", name="exec"))
    url = args.get("url")
    parameter = ctx.tools.parameter("fetch_url", "url")
    if (set(args) != {"url"} or not isinstance(url, str)
            or not re.fullmatch(parameter["pattern"], url)):
        return dict(ok=False, code="bad_request",
                    error=module_text("agent_common/tools", "invalid_url", usage=parameter["desc"]))
    argv = ["curl", "--disable", "--globoff", "--proto", "=http,https",
            "--proto-redir", "=http,https", "--fail", "--silent", "--show-error",
            "--location", "--", url]
    return await _tool_exec(ctx, {"argv": argv}, session)


async def execute(ctx, name, args, session=None):
    """Run a tool and leave persistence to the caller."""
    return await ctx.tools.execute(name, args, session=session)


def list_tools(ctx):
    """Return sanitized built-in tool descriptions."""
    return ctx.tools.list_tools()


def _exclusions(ctx, project):
    if not project:
        return []
    row = ctx.api.call("store.read", dict(module="agent/projects", path=project_record_path(ctx.cfg, project)), caller=None)
    if row.get("ok") is False:
        raise ctx.ApiError(row["error"], code=row["code"], status=row["status"])
    disabled = ctx.api.call("projects.override_parts", {"rec": row.get("value")}, caller=None)["tools"]
    if "shell" in disabled or "exec" in disabled:
        return [*disabled, "exec", "project_tool", "fetch_url"]
    return disabled


def _project_tool(ctx, args, session=None):
    project = (session or {}).get("project")
    if not project:
        return dict(ok=False, code="missing_project", error=module_text("agent_common/tools", "project_required"))
    disabled = _exclusions(ctx, project)
    if "exec" in disabled or ("catalog" in session and "exec" not in session["catalog"]):
        return dict(ok=False, code="no_tool", error=module_text("agent_common/tools", "exec_unavailable"))
    reserved = set(disabled) | _commands.RESERVED
    if isinstance(args.get("name"), str) and ctx.tools.has(args["name"]):
        reserved.add(args["name"])
    try:
        return _commands.change(ctx, project, args, reserved)
    except ValueError as exc:
        return dict(ok=False, code="project_tool", error=str(exc))


def _manage_command(ctx, payload):
    """Reuse the saved-command handler without dispatching or returning executable bindings."""
    project = payload["project"]
    if not ctx.cfg["server"]["auth"].get("enabled") or "project_tool" in _exclusions(ctx, project):
        return dict(ok=False, code="unavailable", error="Command registration is unavailable.")
    args = dict(payload["command"], name=payload["name"], revision=payload.get("revision"),
                action="remove" if payload["remove"] else "save")
    result = _project_tool(ctx, args, session=dict(project=project))
    if not result.get("ok"):
        return dict(ok=False, code=result["code"], error=result["error"])
    return dict(changed=result["changed"])


def _route_pick(ctx, payload):
    """Combine registered tools and apply project exclusions."""
    session = payload.get("session")
    builtin = ctx.tools.list_tools(session) if session is not None else ctx.tools.list_tools()
    disabled_names = _exclusions(ctx, payload.get("project"))
    reserved = set(disabled_names) | _commands.RESERVED
    picked = _pure.pickp({"items": builtin, "disabled": disabled_names})
    for item in picked["items"]:
        if item["name"] == "exec":
            item["host"] = platform.system()
            if session and session.get("project") and session.get("ticket"):
                location = _exec_cwd(ctx, "", session)
                if location.get("ok") and location.get("cwd"):
                    item["workspace"] = (location.get("sandbox") or {}).get("cwd") or location["cwd"]
    _commands.expose(ctx, payload.get("project"), picked["items"], reserved)
    _mcp.expose(ctx, payload.get("project"), picked["items"], reserved)
    return picked


async def _route_execute(ctx, payload):
    """Check project exclusions and invoke the registered tool or its external placeholder."""
    name = payload.get("name")
    session = payload.get("session")
    disabled_names = _exclusions(ctx, (session or {}).get("project"))
    if name in set(disabled_names):
        raise ctx.ApiError(module_text("agent_common/tools", "tool_disabled", name=name), code="no_tool", status=404)
    catalog = (session or {}).get("catalog") or {}
    selected = catalog.get(name, {})
    if selected.get("module") == "mcp" and selected.get("name") == name:
        return await _mcp.execute(ctx, session["project"], selected, payload["args"])
    if selected.get("module") == "project_command":
        project = session.get("project")
        current = _commands.command(_commands.available(_commands.read(ctx), project).get(name))
        if ("exec" in disabled_names or "exec" not in catalog or ctx.tools.has(name)
                or not current or current != selected.get("binding")):
            return dict(ok=False, code="stale_tool", error=module_text("agent_common/tools", "stale_command"))
        args = dict(payload.get("args") or {})
        extra = args.get("argv", [])
        if not isinstance(extra, list) or not all(isinstance(x, str) for x in extra):
            return _argv_shape_error(ctx, args)
        image = renderer_binding(current)
        if image is not None:
            if not image:
                return dict(ok=False, code="stale_tool", error=module_text("agent_common/tools", "stale_command"))
            if not valid_image_arguments(extra):
                return dict(ok=False, code="bad_request", error=module_text("agent_common/tools", "renderer_input"))
        elif current.get("requires_args"):
            limit = ctx.tools.parameter("exec", "argv")["minItems"]
            if len(extra) < limit:
                return dict(ok=False, code="bad_request",
                            error=module_text("agent_common/tools", "missing_extra_arguments", limit=limit))
        args["argv"] = current["argv"] + extra
        result = await ctx.tools.execute("exec", args, session=session)
        try:
            _commands.record(ctx, current, result)
        except Exception:
            return dict(result, activity_warning=module_text("agent_common/tools", "record_warning"))
        return result
    if not ctx.tools.has(name):
        raise ctx.ApiError(module_text("agent_common/tools", "no_registration", name=name), code="no_tool", status=404)
    return await ctx.tools.execute(name, payload.get("args"), session=session,
                                   defer=bool(payload.get("defer")))
