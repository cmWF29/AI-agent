
from hive_policy import module_text, policy, renderer_binding
import re


STORE = dict(module="agent_common/tools", path="project-commands.yaml")
SHARED = "*"
COMMAND_FIELDS = ("project", "name", "desc", "argv", "workspace_files", "requires_args", "revision")
RESERVED = {"memory", "todo", "means", "done", "publish"}


def read(ctx):
    row = ctx.api.call("store.read", STORE, caller=None)
    if row.get("bad") or row.get("ok") is False:
        raise ValueError(module_text("agent_common/tools", "read_commands"))
    return row.get("value")


def available(rows, project):
    if not project:
        return {}
    rows = rows or {}
    return {**rows.get(project, {}), **rows.get(SHARED, {})}


def command(row):
    return {key: row[key] for key in COMMAND_FIELDS if key in row} if row else None


def activity(row):
    return row.get("activity") or dict(calls=0, ok_count=0, by_code={})


def snapshot(row):
    if not row:
        return dict(exists=False, definition=None)
    return dict(exists=True, definition=command(row), activity=activity(row))


def record(ctx, binding, result):
    project, name = binding["project"], binding["name"]
    code = result.get("code")
    if type(code) not in (int, str):
        code = "no_code"
    old = read(ctx)
    while True:
        items = (old or {}).get(project, {})
        row = items.get(name)
        if command(row) != binding:
            return
        prior = activity(row)
        counts = dict(prior["by_code"])
        counts[str(code)] = counts.get(str(code), 0) + 1
        updated = dict(calls=prior["calls"] + 1, ok_count=prior["ok_count"] + int(result.get("ok") is True),
                       by_code=counts, last_code=code)
        changes = {**old, project: {**items, name: dict(binding, activity=updated)}}
        saved = ctx.api.call("store.cas", dict(STORE, expected=old, value=changes), caller=None)
        if saved.get("ok"):
            return
        if not saved.get("conflict"):
            raise ValueError(module_text("agent_common/tools", "record_failed"))
        old = saved["current"]


def definition(ctx, project, name, args):
    desc, argv = args.get("description"), args.get("argv")
    if not isinstance(desc, str) or not desc.strip():
        raise ValueError(module_text("agent_common/tools", "missing_description"))
    if not isinstance(argv, list) or not argv or not all(isinstance(x, str) for x in argv) or not argv[0].strip():
        raise ValueError(module_text("agent_common/tools", "missing_prefix"))
    spec = dict(project=project, name=name, desc=desc.strip(), argv=argv)
    if type(args.get("workspace_files", False)) is not bool:
        raise ValueError(module_text("agent_common/tools", "invalid_workspace_files"))
    if args.get("workspace_files"):
        spec["workspace_files"] = True
    if type(args.get("requires_args", False)) is not bool:
        raise ValueError(module_text("agent_common/tools", "invalid_requires_args"))
    if args.get("requires_args"):
        spec["requires_args"] = True
    text = ctx.api.call("codec.json_encode", dict(value=command(spec)), caller=None)["text"]
    spec["revision"] = ctx.api.call("codec.digest", dict(text=text), caller=None)["hex"]
    return spec


def change(ctx, project, args, reserved):
    name, action = args.get("name"), args.get("action")
    old = read(ctx)
    visible = available(old, project)
    if action == "list":
        return dict(ok=True, names=sorted(set(visible) - reserved))
    if not isinstance(name, str) or not re.fullmatch(rf"[A-Za-z0-9_-]{{1,{policy.command.name_chars}}}", name):
        raise ValueError(module_text("agent_common/tools", "invalid_name", limit=policy.command.name_chars))
    if action == "show":
        return dict(ok=True, **snapshot(visible.get(name) if name not in reserved else None))
    if action not in ("save", "remove"):
        raise ValueError(module_text("agent_common/tools", "unknown_action"))
    if action == "save" and name in reserved:
        raise ValueError(module_text("agent_common/tools", "reserved_name"))
    scope = args.get("scope", "project")
    if scope not in ("project", "shared"):
        raise ValueError(module_text("agent_common/tools", "invalid_scope"))
    if scope == "shared":
        project = SHARED
    wanted = definition(ctx, project, name, args) if action == "save" else None
    while True:
        if project != SHARED and name in (old or {}).get(SHARED, {}):
            raise ValueError(module_text("agent_common/tools", "shared_command"))
        if project == SHARED and wanted and any(name in group for key, group in (old or {}).items() if key != SHARED):
            raise ValueError(module_text("agent_common/tools", "shared_conflict"))
        items = (old or {}).get(project, {})
        current = command(items.get(name))
        if current == wanted:
            return dict(ok=True, name=name, changed=False, definition=current)
        if args.get("revision") != (current or {}).get("revision"):
            return dict(ok=False, code="conflict", **snapshot(items.get(name)),
                        error=module_text("agent_common/tools", "revision_mismatch"))
        updated = dict(items)
        if wanted is None:
            updated.pop(name)
        else:
            updated[name] = wanted
        changes = dict(old or {})
        if updated:
            changes[project] = updated
        else:
            changes.pop(project, None)
        result = ctx.api.call("store.cas", dict(STORE, expected=old, value=changes), caller=None)
        if result.get("ok"):
            return dict(ok=True, name=name, changed=True, definition=wanted)
        if not result.get("conflict"):
            return dict(ok=False, code=result.get("code"), error=module_text("agent_common/tools", "save_failed"))
        old = result["current"]


def parameters(runner, requires_args=False):
    """The saved prefix is fixed. Only extra arguments and process options are public."""
    argv = next(p for p in runner["params"] if p["name"] == "argv")
    if requires_args:
        extra = dict(argv, desc=module_text("agent_common/tools", "required_extra_arguments"))
    else:
        extra = dict(name="argv", type=argv["type"], items=argv["items"],
                     desc=module_text("agent_common/tools", "extra_arguments"))
    return [extra, *(p for p in runner["params"] if p["name"] != "argv")]


def image_parameters(runner, image):
    return [image["argv"], *(p for p in runner["params"] if p["name"] != "argv")]


def public_tool(name, spec, runner):
    """Build the registered command contract for discovery and dispatch."""
    image = renderer_binding(spec)
    if image is not None and not image:
        return None
    return dict(name=name, module="project_command", process=runner["process"],
                activity=activity(spec),
                **({"returns": runner["returns"]} if runner.get("returns") else {}),
                desc=image["description"] if image else spec["desc"], binding=command(spec),
                params=image_parameters(runner, image) if image else parameters(runner, spec.get("requires_args", False)))


def expose(ctx, project, catalog, reserved):
    runner = next((t for t in catalog if t["name"] == "exec"), None)
    if not project or runner is None:
        return
    manager = {"managed_by": "project_tool"} if any(t["name"] == "project_tool" for t in catalog) else {}
    for name, spec in available(read(ctx), project).items():
        if name in reserved or ctx.tools.has(name):
            continue
        if tool := public_tool(name, spec, runner):
            catalog.append(dict(tool, **manager))
