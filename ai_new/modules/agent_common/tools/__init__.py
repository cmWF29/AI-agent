"""工具模块：注册、白名单、执行、依赖就绪探测。无业务；落盘由需求显式编排。"""
from __future__ import annotations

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
    ctx.api.register("tools.execute", _route_execute,
                     "执行工具：注册表命中直跑；未命中按公共登记回退占位，项目禁用工具不执行", module="tools")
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
    ctx.tools.register("shell", "在运行环境执行命令：argv 数组直传、不经 shell；"
                                "用于拉取资源、跑随包脚本与自验。", [
        {"name": "argv", "type": "list",
         "desc": "命令与参数数组，如 [\"python\",\"-m\",\"pip\",\"install\",\"x\"]",
         "required": True},
        {"name": "cwd", "type": "string", "desc": "工作目录（可选）", "required": False},
        {"name": "timeout", "type": "number", "desc": "超时秒（可选，默认 300）",
         "required": False}],
        _tool_shell, module="tools", kinds=["role"], deps={}, builtin=True)
    ctx.tools.register("repo_read", "只读检索源码：argv 直传，仅允许 ls/cat/sed -n/rg/grep/head/tail/wc/find/git 查询；"
                                "禁止写、删、改、安装与执行脚本。", [
        {"name": "argv", "type": "list",
         "desc": "命令与参数数组，如 ['rg','-n','wire_load','ai_new/modules']",
         "required": True},
        {"name": "cwd", "type": "string", "desc": "工作目录（可选）", "required": False},
        {"name": "timeout", "type": "number", "desc": "超时秒（可选，默认 60）",
         "required": False}],
        _tool_repo_read, module="tools", kinds=["role"], deps={}, builtin=True)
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
_GIT_READ = {"log", "status", "diff", "show", "rev-parse", "grep", "ls-files", "branch"}


def _repo_read_denied(argv):
    """只读命令白名单；参数里出现写/删/改动作直接拒绝，避免只读岗越界。"""
    if not argv or argv[0] not in _READ_CMDS:
        return "只读检索只允许 %s" % ",".join(sorted(_READ_CMDS))
    cmd = argv[0]
    if cmd in ("grep", "rg") and len([a for a in argv[1:] if not a.startswith("-")]) < 2:
        return "检索必须同时给模式和限定目录/文件，禁止从仓库根全扫（会命中日志/报文）"
    if cmd == "sed" and any(a.startswith("-i") or a == "--in-place" for a in argv[1:]):
        return "sed 只允许 -n 打印，不允许原地修改"
    if cmd == "find" and any(a in ("-delete", "-exec", "-execdir", "-ok") for a in argv[1:]):
        return "find 只允许查询，不允许删除或执行"
    if cmd == "git" and (len(argv) < 2 or argv[1] not in _GIT_READ):
        return "git 只允许查询子命令：%s" % ",".join(sorted(_GIT_READ))
    return ""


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


async def _tool_repo_read(ctx, args, session=None):
    """只读源码检索：复用 shell 的 cwd 收敛与进程通道，命令面收窄到查询。"""
    argv = _repo_read_argv([str(a) for a in (args or {}).get("argv") or []])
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
    argv = [str(a) for a in (args or {}).get("argv") or []]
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
    """岗位工具名单：内置注册表 ∪ 公共外部登记，按名单交集/会话类型与项目禁用裁剪。"""
    builtin = ctx.tools.list_tools()
    external, disabled, disabled_names = _project_external(ctx, payload.get("project"))
    merged = _pure.merge({"builtin": builtin, "external": external,
                          "disabled": disabled})
    return _pure.pickp({"items": merged["items"],
                        "tools": payload.get("tools") or [],
                        "kind": payload.get("kind"),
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
