"""Register, allowlist and execute tools and probe dependencies. Demands explicitly orchestrate writes."""
from __future__ import annotations

import re

from .private import _registry, _pure

# Shared placeholder for registered external tools awaiting a backend.
EXTERNAL_DEMAND = "tool-external-run"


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
                     "Execute a registered tool or report its external registration. Respect project exclusions.",
                     module="tools", internal=True)
    ctx.api.register("tools.pick", _route_pick,
                     "List available built-in and external tools subject to project exclusions.", module="tools")
    ctx.api.register("tools.list", _route_list,
                     "List tools and dependency readiness.", module="tools")
    ctx.api.register("tools.deps", _route_deps,
                     "Inspect dependencies and the installation plan without changes.", module="tools")
    ctx.api.register("tools.install_missing", _route_install_missing,
                     "Install missing Python packages and list other requirements for manual handling.", module="tools")
    ctx.api.register("tools.external_run", _route_external_run,
                     "Return registration and dependencies for an external tool without a backend.", module="tools")
    ctx.tools.register("shell",
        "Run one program directly without a shell. Do not use bash -c, sh -c, pipes or redirection.", [
        {"name": "argv", "type": "list", "items": {"type": "string"},
         "desc": 'Pass the executable and each argument as separate strings, e.g. ["git", "status", "--short"].',
         "required": True},
        {"name": "cwd", "type": "string", "desc": "Working directory inside the project workspace.", "required": False},
        {"name": "timeout", "type": "number", "desc": "Timeout in seconds. Defaults to 300.",
         "required": False}],
        _tool_shell, module="tools", kinds=None, deps={}, builtin=True)
    ctx.tools.register("repo_read",
        "Read repository files, including Markdown and source code, with pwd, ls, cat, sed -n, rg, grep, head, tail, wc, find or read-only git queries. "
        "Supply a pattern and a specific file or directory for rg and grep. No writes, installs or scripts.", [
        {"name": "argv", "type": "list", "items": {"type": "string"},
         "desc": 'Pass the command and each argument as separate strings, e.g. ["rg", "-n", "wire_load", "ai_new/modules"].',
         "required": True},
        {"name": "cwd", "type": "string", "desc": "Working directory inside the project workspace.", "required": False},
        {"name": "timeout", "type": "number", "desc": "Timeout in seconds. Defaults to 60.",
         "required": False}],
        _tool_repo_read, module="tools", kinds=None, deps={}, builtin=True)
    return ctx.tools


def start(ctx):
    """Merge external tools after built-ins. Preserve built-ins and skip disabled skills."""
    row = ctx.api.call("store.read", {
        "module": "agent_common/tools", "path": "tools.yaml"}, caller=None)
    skills = ctx.api.call("store.read", {
        "module": "agent/library", "path": "skills.yaml"}, caller=None)
    disabled = {sid for sid, rec in (skills.get("value") or {}).items()
                if isinstance(rec, dict) and rec.get("status") == "disabled"}
    for name, rec in (row.get("value") or {}).items():
        if not name or not isinstance(rec, dict) or ctx.tools.has(name):
            continue
        if rec.get("skill") in disabled:
            continue
        ctx.tools.register_demand(
            name, rec.get("desc") or "", rec.get("params") or [],
            demand=rec.get("demand") or EXTERNAL_DEMAND,
            module=rec.get("module") or "external",
            kinds=rec.get("kinds") or [], deps=rec.get("deps") or {}, builtin=False)


def register(ctx, name, desc, params, fn, module=None, kinds=None, deps=None):
    """Register a tool with optional session kinds and dependencies."""
    return ctx.tools.register(name, desc, params, fn, module=module,
                              kinds=kinds, deps=deps)


def _shell_cwd(ctx, raw, session):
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
    return {"ok": True, "cwd": ws.get("cwd") or raw, "ensure": True,
            "sandbox": ws.get("sandbox") or {"engine": "path"}}


_READ_CMDS = {"ls", "cat", "sed", "rg", "grep", "head", "tail", "wc", "find", "git", "pwd"}

# Accept only recognized read-only switches. Report the rejected argument to the caller.
_SWITCH = {
    "ls": {"-a", "-A", "-l", "-h", "-1", "-d", "-t", "-r", "-S", "-F", "-p", "-i",
           "-n", "-s", "-u", "-g", "-G", "-v", "-R", "--color", "--colour"},
    "cat": {"-n", "-b", "-s", "-A", "-v", "-T", "-E", "-e", "-t", "-u"},
    "wc": {"-l", "-w", "-c", "-m", "-L"},
    "head": {"-q", "-v"},
    "tail": {"-q", "-v"},
    "pwd": {"-P", "-L"},
    "find": {"-empty", "-print", "-print0", "-depth", "-follow", "-L", "-H", "-P",
             "-d", "-not", "-and", "-or", "-true", "-false", "-quit", "-prune",
             "-mount", "-xdev"},
}
_VALUE = {
    "head": {"-n", "-c"},
    "tail": {"-n", "-c"},
    "find": {"-name", "-iname", "-path", "-ipath", "-type", "-maxdepth", "-mindepth",
             "-size", "-mtime", "-mmin", "-newer", "-perm", "-user", "-group",
             "-links", "-inum", "-regex", "-iregex"},
}
_GREP_SWITCH = {"-n", "-i", "-r", "-R", "-l", "-L", "-c", "-w", "-E", "-F", "-G",
                "-q", "-s", "-h", "-o", "-v", "-x", "-z", "-a", "-I", "-b", "-H",
                "-U", "-u", "--line-number", "--ignore-case", "--recursive",
                "--dereference-recursive", "--files-with-matches",
                "--files-without-match", "--count", "--word-regexp",
                "--extended-regexp", "--fixed-strings", "--basic-regexp", "--quiet",
                "--silent", "--no-messages", "--no-filename", "--with-filename",
                "--only-matching", "--invert-match", "--line-regexp", "--null-data",
                "--text", "--binary-files", "--hidden", "--no-ignore", "--color",
                "--colour", "--no-color", "--null"}
_GREP_VALUE = {"-e", "-m", "-A", "-B", "-C", "-f", "--include", "--exclude",
               "--exclude-dir", "--exclude-from", "-g", "--glob", "-t", "--type",
               "--label"}
_GIT_READ = {"log", "status", "diff", "show", "rev-parse", "grep", "ls-files", "branch"}
# Some git options can write files or run external programs even on read-only subcommands.
_GIT_DENY = ("--output", "--open-files-in-pager", "--ext-diff", "--textconv",
             "--upload-pack", "--receive-pack", "--exec", "-O")
_GIT_BRANCH_SWITCH = {"-a", "-r", "-v", "-vv", "-l", "--list", "--all", "--remotes",
                      "--show-current", "--verbose", "--no-color", "--no-column",
                      "--column"}
_GIT_BRANCH_VALUE = {"--contains", "--merged", "--no-merged", "--sort", "--points-at",
                     "--format"}


def _flag_shape_ok(cmd, rest, switches, values, allow_positional=True):
    """Validate allowed flags and collect positional arguments. Accept grouped switches and attached numeric values."""
    positional, end_of_flags, i = [], False, 0
    while i < len(rest):
        a = rest[i]
        if not end_of_flags and a == "--":
            end_of_flags, i = True, i + 1
            continue
        if not end_of_flags and a.startswith("-") and a != "-":
            name, eq, _ = a.partition("=")
            if name in switches:
                i += 1
                continue
            if name in values:
                i += 1 if eq else 2
                continue
            if re.fullmatch(r"-\d+", a):
                i += 1
                continue
            if len(a) > 2 and a[1] != "-" and all(("-" + c) in switches for c in a[1:]):
                i += 1
                continue
            if len(a) > 2 and a[1] != "-" and ("-" + a[1]) in values and a[2:].isdigit():
                i += 1
                continue
            return "%s does not accept argument %r" % (cmd, a), positional
        if not allow_positional:
            return "%s rejects positional argument %r. Branch creation, renaming and deletion are disabled." % (cmd, a), positional
        positional.append(a)
        i += 1
    return "", positional


# Accept only print scripts for sed -n.
_SED_PRINT = re.compile(r"^(?:\d+(?:,\d+)?|\$)?p$|^/(?:[^/\\]|\\.)*/p$")
_SED_QUIET = {"-n", "--quiet", "--silent"}


def _sed_denied(rest):
    if not rest or rest[0] not in _SED_QUIET:
        return "Use sed -n with a print command only."
    if len(rest) < 2:
        return "Supply a print script such as sed -n '1,20p'."
    script = rest[1]
    if not _SED_PRINT.match(script) or any(ord(ch) < 32 for ch in script):
        return "Expected a print script such as 1,20p or /pattern/p. Received %r." % script
    for a in rest[2:]:
        if a.startswith("-"):
            return "sed -n accepts print commands only. Rejected argument %r." % a
    return ""


def _git_denied(rest):
    if not rest or rest[0].startswith("-"):
        return "Supply the git subcommand directly without leading options such as -c or -C."
    sub, args = rest[0], rest[1:]
    if sub not in _GIT_READ:
        return "Available read-only git subcommands: %s" % ",".join(sorted(_GIT_READ))
    if sub == "branch":
        err, _ = _flag_shape_ok("git branch", args, _GIT_BRANCH_SWITCH,
                                _GIT_BRANCH_VALUE, allow_positional=False)
        return err
    for a in args:
        hit = next((bad for bad in _GIT_DENY if a.startswith(bad)), "")
        if hit:
            return "git %s rejects %r because it can write files or launch a program." % (sub, a)
    return ""


def _repo_read_denied(argv):
    """Return an empty string for an allowed query or an explanation for a rejected one."""
    if not argv or argv[0] not in _READ_CMDS:
        return "Available read-only commands: %s" % ",".join(sorted(_READ_CMDS))
    cmd, rest = argv[0], argv[1:]
    if cmd in ("grep", "rg"):
        err, pos = _flag_shape_ok(cmd, rest, _GREP_SWITCH, _GREP_VALUE)
        if err:
            return err
        if len(pos) < 2:
            return "Supply both a search pattern and a specific directory or file. Root scans would include logs and messages."
        return ""
    if cmd == "sed":
        return _sed_denied(rest)
    if cmd == "find":
        err, _ = _flag_shape_ok(cmd, rest, _SWITCH["find"], _VALUE["find"])
        if err:
            return err + ". Use find with query predicates only. Deletion and execution are disabled."
        return ""
    if cmd == "git":
        return _git_denied(rest)
    err, _ = _flag_shape_ok(cmd, rest, _SWITCH.get(cmd, set()), _VALUE.get(cmd, set()))
    return err


def _repo_read_argv(argv):
    """Fall back to grep when rg is unavailable and remove unsupported flags."""
    if argv and argv[0] == "rg":
        rest, drop_next, skip = [], False, {"-n", "--line-number", "--hidden",
                                           "--no-ignore", "--no-messages"}
        val_opts = {"--glob", "-g", "--type", "-t", "--glob-case-insensitive"}
        for a in argv[1:]:
            if drop_next:
                drop_next = False
                continue
            if a in val_opts:
                drop_next = True
                continue
            if a.startswith("--glob=") or a.startswith("--type="):
                continue
            if a in skip or a.startswith("--color"):
                continue
            rest.append(a)
        return ["grep", "-rn"] + rest
    return argv


def _argv_list(args):
    """Require an array of strings. Iterating a command string would split it into characters."""
    raw = (args or {}).get("argv")
    if raw is None:
        return []
    return [str(a) for a in raw] if isinstance(raw, (list, tuple)) else None


def _argv_shape_error(ctx):
    tpl = _msg_tpl(ctx).get("argv_must_be_list") or ""
    return {"ok": False, "code": "bad_request",
            "error": tpl or "Supply argv as an array of strings such as [\"git\",\"status\"]. A command string is invalid."}


async def _tool_repo_read(ctx, args, session=None):
    """Use the common workspace and process facilities for read-only queries."""
    raw = _argv_list(args)
    if raw is None:
        return _argv_shape_error(ctx)
    argv = _repo_read_argv(raw)
    deny = _repo_read_denied(argv)
    if deny:
        return {"ok": False, "error": deny, "code": "readonly_denied"}
    cwd = _shell_cwd(ctx, (args or {}).get("cwd") or "", session)
    if cwd.get("ok") is False:
        return cwd
    out = await ctx.api.acall("exec.run", {
        "argv": argv,
        "cwd": cwd.get("cwd") or "",
        "ensure_cwd": bool(cwd.get("ensure")),
        "sandbox": cwd.get("sandbox") or {"engine": "path"},
        "timeout": (args or {}).get("timeout") or 60}, caller=None)
    # Exit 1 means no matches for grep and rg.
    if (argv and argv[0] == "grep" and (out or {}).get("code") == 1
            and not str((out or {}).get("err") or "").strip()):
        return {"ok": True, "code": 0, "out": "", "err": "", "seconds": out.get("seconds")}
    return out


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


async def _tool_shell(ctx, args, session=None):
    """Pass argv directly to exec.run with timeout and cancellation support."""
    argv = _argv_list(args)
    if argv is None:
        return _argv_shape_error(ctx)
    if not argv:
        return {"ok": False, "error": _msg_tpl(ctx).get("argv_required") or "",
                "code": "bad_request"}
    if _shell_wrapped(argv):
        return {"ok": False,
                "error": _msg_tpl(ctx).get("shell_wrapper_forbidden") or "",
                "code": "shell_wrapper_forbidden"}
    cwd = _shell_cwd(ctx, (args or {}).get("cwd") or "", session)
    if cwd.get("ok") is False:
        return cwd
    return await ctx.api.acall("exec.run", {
        "argv": argv,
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


def _project_external(ctx, project):
    """Read external registrations, disabled skills and project tool exclusions."""
    ext = ctx.api.call("store.read", {"module": "agent_common/tools",
                                      "path": "tools.yaml"}, caller=None)
    sk = ctx.api.call("store.read", {"module": "agent/library",
                                    "path": "skills.yaml"}, caller=None)
    disabled = ctx.api.call("library.disabled_skills",
                            {"skills": (sk.get("value") or {})}, caller=None)
    disabled_names = []
    if project:
        row = ctx.api.call("store.read", {"module": "agent/projects",
                                          "path": project + ".yaml"}, caller=None)
        ov = ctx.api.call("projects.override_parts", {"rec": row.get("value")}, caller=None)
        disabled_names = ov.get("tools") or []
    return ext.get("value") or {}, disabled.get("ids") or [], disabled_names


def _route_pick(ctx, payload):
    """Combine registered tools and apply project exclusions."""
    builtin = ctx.tools.list_tools()
    external, disabled, disabled_names = _project_external(ctx, payload.get("project"))
    merged = _pure.merge({"builtin": builtin, "external": external,
                          "disabled": disabled})
    return _pure.pickp({"items": merged["items"],
                        "disabled": disabled_names})


async def _route_execute(ctx, payload):
    """Check project exclusions and invoke the registered tool or its external placeholder."""
    name = payload.get("name")
    session = payload.get("session")
    external, _, disabled_names = _project_external(ctx, (session or {}).get("project"))
    if name in set(disabled_names):
        tpl = _msg_tpl(ctx).get("tool_disabled") or ""
        raise ctx.ApiError(tpl.format(name=name) if tpl else "", code="no_tool", status=404)
    record = None
    if ctx.tools.has(name):
        record = next((t for t in ctx.tools.list_tools() if t["name"] == name), None)
    else:
        record = external.get(name)
    if record is not None:
        ready = ctx.api.call("host.readiness", {"tool": record}, caller=None)
        if not ready.get("ready"):
            tpl = _msg_tpl(ctx).get("tool_unavailable") or "Missing tool dependencies on this node"
            raise ctx.ApiError(tpl.format(name=name) if tpl else tpl,
                               code="tool_unavailable", status=503,
                               payload={"tool": name, "missing": ready.get("missing")})
    if ctx.tools.has(name):
        return await ctx.tools.execute(name, payload.get("args"), session=session,
                                       defer=bool(payload.get("defer")))
    rec = external.get(name)
    if not isinstance(rec, dict):
        tpl = _msg_tpl(ctx).get("tool_missing") or ""
        raise ctx.ApiError(tpl.format(name=name) if tpl else "", code="no_tool", status=404)
    args = dict(payload.get("args") or {})
    args.pop("tool", None)
    return _pure.external_pending({"tool": name, "args": args, "rec": rec,
                                   "tpl": _msg_tpl(ctx)})


def _collect_snapshot(ctx, tools):
    """Check commands, packages, environment and configuration through host and config."""
    snap = {"cli": {}, "pip": {}, "env": {}, "config": {}}
    for t in tools:
        deps = t.get("deps") or {}
        for cmd in deps.get("cli") or []:
            if cmd and cmd not in snap["cli"]:
                r = ctx.api.call("host.which", {"name": cmd}, caller=None)
                snap["cli"][cmd] = bool(r.get("found"))
        for pkg in deps.get("pip") or []:
            if pkg and pkg not in snap["pip"]:
                r = ctx.api.call("host.importable", {"name": pkg}, caller=None)
                snap["pip"][pkg] = bool(r.get("importable"))
        for var in deps.get("env") or []:
            if var and var not in snap["env"]:
                r = ctx.api.call("host.env", {"name": var}, caller=None)
                snap["env"][var] = r.get("value")
        for key in deps.get("config") or []:
            if key and key not in snap["config"]:
                r = ctx.api.call("config.get", {"key": key}, caller=None)
                snap["config"][key] = r.get("value")
    return snap


def _route_external_run(ctx, payload):
    """Describe the external registration without running a command."""
    name = payload.get("tool") or ""
    args = dict(payload.get("args") or {})
    args.pop("tool", None)  # The registered name is separate from business arguments.
    row = ctx.api.call("store.read", {
        "module": "agent_common/tools", "path": "tools.yaml"}, caller=None)
    rec = (row.get("value") or {}).get(name) or {}
    return _pure.external_pending({"tool": name, "args": args, "rec": rec,
                                    "tpl": _msg_tpl(ctx)})


def _route_list(ctx, payload):
    """Combine built-ins and active external tools, filter by source and report readiness."""
    builtin = ctx.tools.list_tools()
    merged = _pure.merge({"builtin": builtin,
                          "external": (payload or {}).get("external") or {},
                          "disabled": (payload or {}).get("disabled") or []})
    items = _pure.scope(merged["items"], (payload or {}).get("scope"))
    snapshot = _collect_snapshot(ctx, items)
    return _pure.listing({"tools": items, "snapshot": snapshot,
                          "disabled_names": (payload or {}).get("disabled_names") or [],
                          "tpl": _msg_tpl(ctx)})


def _route_deps(ctx, payload):
    """Report dependency status for the installation scope without changing it."""
    builtin = ctx.tools.list_tools()
    merged = _pure.merge({"builtin": builtin,
                          "external": (payload or {}).get("external") or {},
                          "disabled": (payload or {}).get("disabled") or []})
    snapshot = _collect_snapshot(ctx, merged["items"])
    return _pure.deps_report({"tools": merged["items"], "snapshot": snapshot})


async def _route_install_missing(ctx, payload):
    """Install missing pip dependencies through exec.run. Report other prerequisites for manual action."""
    builtin = ctx.tools.list_tools()
    merged = _pure.merge({"builtin": builtin,
                          "external": (payload or {}).get("external") or {},
                          "disabled": (payload or {}).get("disabled") or []})
    snapshot = _collect_snapshot(ctx, merged["items"])
    plan = _pure.install_plan({"tools": merged["items"], "snapshot": snapshot})
    installs = []
    if plan["pip"]:
        exe = ctx.api.call("host.executable", {}, caller=None).get("path") or "python"
        for pkg in plan["pip"]:
            r = await ctx.api.acall("exec.run",
                             {"argv": [exe, "-m", "pip", "install", pkg],
                              "timeout": 300}, caller=None)
            installs.append({"pkg": pkg, "ok": bool(r.get("ok")),
                             "error": r.get("error") or ""})
    return {"plan": plan, "installs": installs,
            "ready": plan["ready"] and all(x["ok"] for x in installs)}
