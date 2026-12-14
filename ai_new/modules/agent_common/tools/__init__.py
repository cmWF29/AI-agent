"""Register, allowlist and execute tools and probe dependencies. Demands explicitly orchestrate writes."""
from __future__ import annotations

import re

from .private import _registry, _pure

# 外部登记工具共用的占位执行需求：真实后端接入前，执行统一回占位提示（#48 搁置）。
EXTERNAL_DEMAND = "tool-external-run"


def _msg_tpl(ctx):
    """消息模板表：工具模块自己的 data，读不到就退化成空。"""
    row = ctx.api.call("store.read", {
        "module": "agent_common/tools", "path": "messages.yaml"}, caller=None)
    return row.get("value") or {}


def setup(ctx):
    """装配入口：ctx.tools 指向注册表。"""
    ctx.tools = _registry.ToolRegistry(ctx)
    # 执行工具 = 起进程：只给进程内（react 循环）调用，HTTP 一律不放行。
    # 控制台要跑能力走 demand_engine，不直接开这个口。
    ctx.api.register("tools.execute", _route_execute,
                     "执行工具：注册表命中直跑；未命中按公共登记回退占位，项目禁用工具不执行",
                     module="tools", internal=True)
    ctx.api.register("tools.pick", _route_pick,
                     "岗位工具名单：内置注册表 ∪ 公共外部登记，按名单/类型与项目禁用裁剪", module="tools")
    ctx.api.register("tools.list", _route_list,
                     "工具清单：内置 ∪ 外部登记，附依赖就绪状态", module="tools")
    ctx.api.register("tools.deps", _route_deps,
                     "依赖盘点：分类汇总在位/缺失依赖、工具就绪统计与待装计划（只读）", module="tools")
    ctx.api.register("tools.install_missing", _route_install_missing,
                     "安装缺失的 Python 包；cli/env/config 只列待人工处理", module="tools")
    ctx.api.register("tools.external_run", _route_external_run,
                     "外部工具占位执行：后端未接入前回显登记与依赖提示", module="tools")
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
    """全部内置工具注册完成后，把外部登记工具并入注册表；内置同名优先，不被覆盖。

    归属已禁用 Skill 的外部工具不并入运行注册表。
    """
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
    """注册工具；kinds 为会话类型白名单（None=所有会话可见），deps 为依赖声明。"""
    return ctx.tools.register(name, desc, params, fn, module=module,
                              kinds=kinds, deps=deps)


def _shell_cwd(ctx, raw, session):
    """把 shell 的 cwd 收进项目工作区：公共层可进，当前 ticket 目录只看自己的。

    未配置项目根（legacy）保持原行为；配置根后，ticket 会话默认落在自己的 tickets/<id>，
    显式 cwd 必须落在本项目公共层或当前 ticket 目录，越出即拒绝，不静默跑到别的 ticket 里。
    路径解析与 realpath 边界判定全部在 store 能力内完成，tools 不碰文件系统。
    """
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

# 参数级白名单：每条只读命令只承认下表里显式列出的旗标。参数级黑名单追不上
# `sed` 的 e/w、`find` 的 -fprintf/-okdir、`git log --output` /
# `--open-files-in-pager` 这类把动作藏进旗标的写法（漏一个就是可执行可写），
# 所以这里反过来枚举允许的形状：不认识的旗标一律拒绝，报错里回显收到的参数。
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
# git 里会落盘或起外部程序的参数：--output 直接写文件，--open-files-in-pager
# 把命中的文件交给任意命令，--ext-diff/--textconv 起外部转换器，-O 读 orderfile
# 之外的 upload/receive-pack 是远端执行入口。这些都是"值在旗标里"的通道，
# 逐个拒绝；其余读类旗标数量太大，不值得也无法穷举成白名单。
_GIT_DENY = ("--output", "--open-files-in-pager", "--ext-diff", "--textconv",
             "--upload-pack", "--receive-pack", "--exec", "-O")
_GIT_BRANCH_SWITCH = {"-a", "-r", "-v", "-vv", "-l", "--list", "--all", "--remotes",
                      "--show-current", "--verbose", "--no-color", "--no-column",
                      "--column"}
_GIT_BRANCH_VALUE = {"--contains", "--merged", "--no-merged", "--sort", "--points-at",
                     "--format"}


def _flag_shape_ok(cmd, rest, switches, values, allow_positional=True):
    """按白名单校验一条命令的参数形状；返回 (拒绝原因, 位置参数列表)。

    旗标必须命中 switches 或 values；values 里的旗标吃掉下一个参数（缺值交给
    命令自己报错）。短开关允许合并（-rn/-la），数字取值允许贴写（-A3、-n20）。
    """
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
            return "%s 不接受参数 %r" % (cmd, a), positional
        if not allow_positional:
            return "%s 不接受位置参数 %r（创建/改名/删除分支都不允许）" % (cmd, a), positional
        positional.append(a)
        i += 1
    return "", positional


# sed 只承认"-n + 纯打印脚本"：p / Np / N,Mp / $p / /regex/p。脚本里出现
# 控制字符或任何其它命令（e 执行、w 写文件、r 读文件）都拒绝。
_SED_PRINT = re.compile(r"^(?:\d+(?:,\d+)?|\$)?p$|^/(?:[^/\\]|\\.)*/p$")
_SED_QUIET = {"-n", "--quiet", "--silent"}


def _sed_denied(rest):
    if not rest or rest[0] not in _SED_QUIET:
        return "sed 只允许 -n 打印，不允许原地修改或执行"
    if len(rest) < 2:
        return "sed -n 必须给打印脚本，如 -n '1,20p'"
    script = rest[1]
    if not _SED_PRINT.match(script) or any(ord(ch) < 32 for ch in script):
        return "sed 脚本只允许纯打印（如 1,20p、/pattern/p），收到 %r" % script
    for a in rest[2:]:
        if a.startswith("-"):
            return "sed 只允许 -n 打印，不接受参数 %r" % a
    return ""


def _git_denied(rest):
    if not rest or rest[0].startswith("-"):
        return "git 必须直接给子命令，不接受 -c/-C 等前置选项"
    sub, args = rest[0], rest[1:]
    if sub not in _GIT_READ:
        return "git 只允许查询子命令：%s" % ",".join(sorted(_GIT_READ))
    if sub == "branch":
        err, _ = _flag_shape_ok("git branch", args, _GIT_BRANCH_SWITCH,
                                _GIT_BRANCH_VALUE, allow_positional=False)
        return err
    for a in args:
        hit = next((bad for bad in _GIT_DENY if a.startswith(bad)), "")
        if hit:
            return "git %s 不允许 %r：该参数会写文件或起外部程序" % (sub, a)
    return ""


def _repo_read_denied(argv):
    """只读检索的参数级门禁；返回空串表示放行，否则返回可直接回给模型的原因。"""
    if not argv or argv[0] not in _READ_CMDS:
        return "只读检索只允许 %s" % ",".join(sorted(_READ_CMDS))
    cmd, rest = argv[0], argv[1:]
    if cmd in ("grep", "rg"):
        err, pos = _flag_shape_ok(cmd, rest, _GREP_SWITCH, _GREP_VALUE)
        if err:
            return err
        if len(pos) < 2:
            return "检索必须同时给模式和限定目录/文件，禁止从仓库根全扫（会命中日志/报文）"
        return ""
    if cmd == "sed":
        return _sed_denied(rest)
    if cmd == "find":
        err, _ = _flag_shape_ok(cmd, rest, _SWITCH["find"], _VALUE["find"])
        if err:
            return err + "；find 只允许查询类谓词，不允许删除或执行"
        return ""
    if cmd == "git":
        return _git_denied(rest)
    err, _ = _flag_shape_ok(cmd, rest, _SWITCH.get(cmd, set()), _VALUE.get(cmd, set()))
    return err


def _repo_read_argv(argv):
    """云主机没有 rg 时把 `rg` 映射为 grep，并剥掉 grep 不认识的 rg 专属选项。

    模型多按 rg 习惯传 `--glob/-g/--type/-t/--hidden`；原样透传会让 grep 直接
    报 `unrecognized option`，只读岗被“工具存在但参数不兼容”卡死。
    """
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
    """工具入参 argv 的形状收口：只接受字符串数组。

    字符串会被 `[str(a) for a in argv]` 按字符拆成 ['i','d',' ','-','u']，
    真去 exec 一个叫 `i` 的程序；这类形状错误必须在入口拒绝，不能降级执行。
    None/缺省返回空表（由调用方报“缺少 argv”），其它非数组形状返回 None。
    """
    raw = (args or {}).get("argv")
    if raw is None:
        return []
    return [str(a) for a in raw] if isinstance(raw, (list, tuple)) else None


def _argv_shape_error(ctx):
    tpl = _msg_tpl(ctx).get("argv_must_be_list") or ""
    return {"ok": False, "code": "bad_request",
            "error": tpl or "argv 必须是字符串数组（如 [\"git\",\"status\"]），不接受整串命令"}


async def _tool_repo_read(ctx, args, session=None):
    """只读源码检索：复用 shell 的 cwd 收敛与进程通道，命令面收窄到查询。"""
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
    # grep/rg 无匹配就是 exit 1，这是正常“没有命中”，不是工具故障；
    # 原样回 failed 会让模型把每次空搜索结果当错误反复重试。
    if (argv and argv[0] == "grep" and (out or {}).get("code") == 1
            and not str((out or {}).get("err") or "").strip()):
        return {"ok": True, "code": 0, "out": "", "err": "", "seconds": out.get("seconds")}
    return out


_SHELLS = ("bash", "sh", "dash", "zsh", "ksh")


def _shell_wrapped(argv):
    """识别 bash/sh -c 这类嵌套 shell：它会把写盘动作藏进一行字符串，
    让阶段硬门禁看不到真实命令，也让“argv 直传、不经 shell”的契约失效。"""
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
    """通用命令执行：argv 数组直传 exec.run，不经 shell；超时与打断复用进程通道。"""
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
    """执行工具；注册表不隐式落盘，留存由需求编排。"""
    return await ctx.tools.execute(name, args, session=session)


def list_tools(ctx):
    """全部内置工具（脱敏描述）。"""
    return ctx.tools.list_tools()


def _project_external(ctx, project):
    """按项目取外部登记工具字典、已禁用 Skill 集合与项目禁用工具名集合。

    工具定义正文只存公共库一份；项目只持有启停覆盖层。无 project 时退化为公共库。
    """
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
    """岗位工具名单：内置注册表 ∪ 公共外部登记，全量放行，只按项目显式禁用收口。"""
    builtin = ctx.tools.list_tools()
    external, disabled, disabled_names = _project_external(ctx, payload.get("project"))
    merged = _pure.merge({"builtin": builtin, "external": external,
                          "disabled": disabled})
    return _pure.pickp({"items": merged["items"],
                        "disabled": disabled_names})


async def _route_execute(ctx, payload):
    """执行工具：注册表命中直跑；项目禁用工具拦截；未命中按公共登记回退占位，仍无则报 no_tool。"""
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
            tpl = _msg_tpl(ctx).get("tool_unavailable") or "工具依赖缺失，当前节点不可用"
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
    """遍历依赖收集在位快照：命令/包/环境变量/配置项。探测是主机事实，经 host/config 取。"""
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
    """外部工具占位闭环：取登记记录 → 纯函数成形占位结果；不探测主机、不执行。"""
    name = payload.get("tool") or ""
    args = dict(payload.get("args") or {})
    args.pop("tool", None)  # 工具名是注册身份，不是业务参数
    row = ctx.api.call("store.read", {
        "module": "agent_common/tools", "path": "tools.yaml"}, caller=None)
    rec = (row.get("value") or {}).get(name) or {}
    return _pure.external_pending({"tool": name, "args": args, "rec": rec,
                                    "tpl": _msg_tpl(ctx)})


def _route_list(ctx, payload):
    """清单闭环：内置注册表 ∪ 外部登记记录 → 按来源裁剪 → 收集在位快照 → 纯函数判定成形。

    scope=builtin 只给代码内置工具库，scope=external 只给外部登记的工具；默认全量。
    disabled 为已禁用 Skill 标识集合，归属这些 Skill 的工具不进清单。
    """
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
    """盘点闭环：合并清单 → 在位快照 → 纯函数聚合分类在位/缺失与就绪统计。

    只读盘点，不装包；口径与安装计划一致（内置 ∪ 外部，已禁用 Skill 剔除）。
    """
    builtin = ctx.tools.list_tools()
    merged = _pure.merge({"builtin": builtin,
                          "external": (payload or {}).get("external") or {},
                          "disabled": (payload or {}).get("disabled") or []})
    snapshot = _collect_snapshot(ctx, merged["items"])
    return _pure.deps_report({"tools": merged["items"], "snapshot": snapshot})


async def _route_install_missing(ctx, payload):
    """安装闭环：合并清单 → 在位快照 → 安装计划 → 逐条装缺失 pip 包。

    装包是起进程的 effect，经 exec.run 协程轨；cli/env/config 不在此自动处理，只随计划返回。
    已禁用 Skill 的工具不参与安装计划。
    """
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
