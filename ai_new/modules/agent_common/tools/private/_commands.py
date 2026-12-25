
from hive_policy import policy
import re


STORE = dict(module="agent_common/tools", path="project-commands.yaml")
SHARED = "*"
RESERVED = {"memory", "todo", "means", "done", "session_recall", "archive", "publish"}


def read(ctx):
    row = ctx.api.call("store.read", STORE, caller=None)
    if row.get("bad") or row.get("ok") is False:
        raise ValueError("Cannot read project tool definitions.")
    return row.get("value")


def available(rows, project):
    if not project:
        return {}
    rows = rows or {}
    return {**rows.get(project, {}), **rows.get(SHARED, {})}


def command(row):
    return {k: v for k, v in row.items() if k not in ("route", "activity")} if row else None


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
        changes = {**old, project: {**items, name: dict(row, activity=updated)}}
        saved = ctx.api.call("store.cas", dict(STORE, expected=old, value=changes), caller=None)
        if saved.get("ok"):
            return
        if not saved.get("conflict"):
            raise ValueError("Could not record the command outcome.")
        old = saved["current"]


def definition(ctx, project, name, args):
    desc, argv = args.get("description"), args.get("argv")
    if not isinstance(desc, str) or not desc.strip():
        raise ValueError("Supply a nonblank description of the tool and its inputs. No command saved.")
    if not isinstance(argv, list) or not argv or not all(isinstance(x, str) for x in argv) or not argv[0].strip():
        raise ValueError("Supply argv as a list of strings starting with an executable. No command saved.")
    spec = dict(project=project, name=name, desc=desc.strip(), argv=argv)
    if type(args.get("workspace_files", False)) is not bool:
        raise ValueError("workspace_files must be true or false. No command saved.")
    if args.get("workspace_files"):
        spec["workspace_files"] = True
    text = ctx.api.call("codec.json_encode", dict(value=spec), caller=None)["text"]
    spec["revision"] = ctx.api.call("codec.digest", dict(text=text), caller=None)["hex"]
    return spec


def change(ctx, project, args, reserved):
    name, action = args.get("name"), args.get("action")
    old = read(ctx)
    visible = available(old, project)
    if action == "list":
        return dict(ok=True, names=sorted(set(visible) - reserved))
    if not isinstance(name, str) or not re.fullmatch(rf"[A-Za-z0-9_-]{{1,{policy.command.name_chars}}}", name):
        raise ValueError(f"Use a tool name of 1 to {policy.command.name_chars} letters, digits, hyphens or underscores. No command saved.")
    if action == "show":
        return dict(ok=True, **snapshot(visible.get(name) if name not in reserved else None))
    if action not in ("save", "remove"):
        raise ValueError("Choose list, show, save or remove. No change made.")
    if action == "save" and name in reserved:
        raise ValueError("That name is reserved or unavailable in this project. Choose another name. No command saved.")
    scope = args.get("scope", "project")
    if scope not in ("project", "shared"):
        raise ValueError("Choose project or shared scope. No change made.")
    if scope == "shared":
        project = SHARED
    wanted = definition(ctx, project, name, args) if action == "save" else None
    while True:
        if project != SHARED and name in (old or {}).get(SHARED, {}):
            raise ValueError("This command is shared. Inspect it before editing with scope=shared. No change made.")
        if project == SHARED and wanted and any(name in group for key, group in (old or {}).items() if key != SHARED):
            raise ValueError("A project already owns this name. Choose an unused shared name. No command saved.")
        items = (old or {}).get(project, {})
        current = command(items.get(name))
        if current == wanted:
            return dict(ok=True, name=name, changed=False, definition=current)
        if args.get("revision") != (current or {}).get("revision"):
            return dict(ok=False, code="conflict", **snapshot(items.get(name)),
                        error="Revision mismatch. No change was saved. Compare the current definition with your proposed edit.")
        updated = dict(items)
        if wanted is None:
            updated.pop(name)
        else:
            prior_route = items.get(name, {}).get("route")
            updated[name] = dict(wanted, route=prior_route) if prior_route else wanted
        changes = dict(old or {})
        if updated:
            changes[project] = updated
        else:
            changes.pop(project, None)
        result = ctx.api.call("store.cas", dict(STORE, expected=old, value=changes), caller=None)
        if result.get("ok"):
            return dict(ok=True, name=name, changed=True, definition=wanted)
        if not result.get("conflict"):
            return dict(ok=False, code=result.get("code"), error="The project tool change was not committed.")
        old = result["current"]


def expose(ctx, project, catalog, reserved):
    runner = next((t for t in catalog if t["name"] == "exec"), None)
    if not project or runner is None:
        return
    manager = {"managed_by": "project_tool"} if any(t["name"] == "project_tool" for t in catalog) else {}
    for name, spec in available(read(ctx), project).items():
        if name in reserved or ctx.tools.has(name):
            continue
        catalog.append(dict(name=name, module="project_command", process=runner["process"], **manager,
                            activity=activity(spec),
                            **({"returns": runner["returns"]} if runner.get("returns") else {}),
                            desc=spec["desc"],
                            binding=command(spec), **({"route": spec["route"]} if "route" in spec else {}),
                            params=[dict(name="argv", type="list", items=dict(type="string"),
                                         desc="Extra arguments in order, passed literally to the saved executable. Omit for none."),
                                    *(p for p in runner["params"] if p["name"] != "argv")]))
