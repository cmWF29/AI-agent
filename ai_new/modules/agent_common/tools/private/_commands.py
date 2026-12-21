import re


STORE = dict(module="agent_common/tools", path="project-commands.yaml")
RESERVED = {"memory", "todo", "means", "done", "session_recall", "archive", "publish", "practice"}


def read(ctx):
    row = ctx.api.call("store.read", STORE, caller=None)
    if row.get("bad") or row.get("ok") is False:
        raise ValueError("Cannot read project tool definitions.")
    return row.get("value")


def command(row):
    return {k: v for k, v in row.items() if k != "route"} if row else None


def definition(ctx, project, name, args):
    desc, argv = args.get("description"), args.get("argv")
    if not isinstance(desc, str) or not desc.strip():
        raise ValueError("Supply a nonblank description of the tool and its inputs.")
    if not isinstance(argv, list) or not argv or not all(isinstance(x, str) for x in argv) or not argv[0].strip():
        raise ValueError("Supply argv as a list of strings starting with an executable.")
    spec = dict(project=project, name=name, desc=desc.strip(), argv=argv)
    text = ctx.api.call("codec.json_encode", dict(value=spec), caller=None)["text"]
    spec["revision"] = ctx.api.call("codec.digest", dict(text=text), caller=None)["hex"]
    return spec


def change(ctx, project, args, reserved):
    name, action = args.get("name"), args.get("action")
    old = read(ctx)
    items = (old or {}).get(project, {})
    if action == "list":
        return dict(ok=True, names=sorted(items))
    if not isinstance(name, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", name):
        raise ValueError("Use a tool name of 1 to 64 letters, digits, hyphens or underscores.")
    current = command(items.get(name))
    if action == "show":
        return dict(ok=True, exists=current is not None, definition=current)
    if action not in ("save", "remove"):
        raise ValueError("Choose list, show, save or remove.")
    if action == "save" and name in reserved:
        raise ValueError("That name is reserved or unavailable in this project. Choose another name.")
    wanted = definition(ctx, project, name, args) if action == "save" else None
    while True:
        if current == wanted:
            return dict(ok=True, name=name, changed=False, definition=current)
        if args.get("revision") != (current or {}).get("revision"):
            return dict(ok=False, code="conflict", error="Use show to inspect the current revision before changing it.")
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
            return dict(ok=False, code=result.get("code"), error="The project tool change was not committed.")
        old = result["current"]
        items = (old or {}).get(project, {})
        current = command(items.get(name))


def expose(ctx, project, catalog, reserved):
    shell = next((t for t in catalog if t["name"] == "shell"), None)
    if not project or shell is None:
        return
    for name, spec in ((read(ctx) or {}).get(project) or {}).items():
        if name in reserved or ctx.tools.has(name):
            continue
        catalog.append(dict(name=name, module="project_command",
                            **({"returns": shell["returns"]} if shell.get("returns") else {}),
                            desc=f"Run {name} with Shell. Check code, out and err. "
                                 + f"Fixed argv: {spec['argv']!r}. Supply only extra arguments. "
                                 + "Saved description: " + spec["desc"],
                            binding=command(spec), **({"route": spec["route"]} if "route" in spec else {}),
                            params=[dict(name="argv", type="list", items=dict(type="string"),
                                         desc="Only the additional arguments, in order. Omit for none."),
                                    dict(name="cwd", type="string", desc="Omit for the default working directory. Explicit cwd must exist."),
                                    dict(name="timeout", type="number", desc="Timeout in seconds. Defaults to 300."),
                                    dict(name="max_out_chars", type="integer", desc="Characters retained per stream. Default 524288. Zero retains all in memory.")]))
