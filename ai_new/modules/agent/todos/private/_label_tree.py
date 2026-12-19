"""The checklist tool manages experience under editable label paths."""
from ._pure import check_library_text

MODULE = "agent/todos"
STORE = "label-tree.yaml"
JOURNAL = "label-events"
ACTIONS = {
    "list": {},
    "open": dict(optional=["path", "checklist_id", "revision"]),
    "read": dict(required=["checklist_id", "revision", "index"]),
    "save": dict(required=["path", "overview", "step"], optional=["tree", "include", "checklist_id", "revision"]),
    "move": dict(required=["path", "destination", "revision"]),
    "remove": dict(required=["checklist_id", "revision"]),
    "history": dict(optional=["path", "source_ticket", "event_id"]),
}
FIELDS = {action: set(spec.get("required", []) + spec.get("optional", [])) for action, spec in ACTIONS.items()}


def register(ctx):
    ctx.api.register("todos.observe", record, "Append a passive history entry without starting work.",
                     module="todos", internal=True)
    if not ctx.tools.has("checklist"):
        ctx.tools.register("checklist",
            "Read and maintain reusable methods. Open a path for the full text or read one step by index. "
            "Open [] to browse labels. List returns editable records. Save one overview per method and a "
            "step for each idea. Edits require checklist_id and revision. Reading never starts work.",
            [dict(name="action", type="string", required=True, variants=ACTIONS),
             dict(name="path", type="list", items=dict(type="string"),
                  desc="Exact label path. Keep the checklist ID separate."),
             dict(name="checklist_id", type="string", desc="Method ID for open, read, revision or removal."),
             dict(name="index", type="integer", desc="Read one step. Start at 0 for the root. next holds the next todo.tools entry or null at the end."),
             dict(name="revision", type="string", desc="Method revision for read, edit or removal. Optional with open by ID. Only move uses branch_revision."),
             dict(name="destination", type="list", items=dict(type="string"), desc="New prefix for move."),
             dict(name="overview", type="string",
                  desc="For save, briefly describe when the whole method helps and what it achieves. "
                       "Hive uses this for retrieval and formats the Note. Keep the method itself in step fields."),
             dict(name="step", type="string", desc="The main idea of this method in plain text."),
             dict(name="tree", type="list", items=tree_schema(),
                  desc="Supporting ideas with id, step (plain text) and optional parent id. Omit parent for direct children. "
                       "Omit tree to retain steps on revision. [] clears them."),
             dict(name="include", type="list", items=dict(type="string"),
                  desc="On save, copy these checklist IDs as subtrees of the new tree. Originals stay independent."),
             dict(name="source_ticket", type="string", desc="Optional prior ticket for history."),
             dict(name="event_id", type="string", desc="Omit for a history index or supply one ID for its full record.")],
            operate, module="todos", builtin=True)


def encode(ctx, value):
    return call(ctx, "codec.json_encode", value=value)["text"]


def call(ctx, route, **args):
    return ctx.api.call(route, args, caller=None)


def read(ctx, path):
    result = call(ctx, "store.read", module=MODULE, path=path)
    if result.get("bad") or result.get("ok") is False:
        raise ValueError("Cannot read " + path)
    return result.get("value")


def prefix(value, field="path"):
    if not isinstance(value, list) or not all(isinstance(s, str) and s.strip() for s in value):
        raise ValueError(f"{field} must be a list of nonblank labels.")
    return [s.strip() for s in value]


def tree_schema():
    return dict(type="object", required=["id", "step"],
                properties={key: dict(type="string") for key in ("id", "parent", "step")})


def ordered_tree(items):
    if not isinstance(items, list):
        raise ValueError("tree must be a list of checklist steps.")
    children, keys = {}, set()
    for index, item in enumerate(items):
        if not isinstance(item, dict) or set(item) - {"id", "parent", "step"}:
            raise ValueError(f"tree[{index}] requires id, step and optional parent only. Put overview once at the top level.")
        key, step, parent = item.get("id"), item.get("step"), item.get("parent", "")
        for name, value in (("id", key), ("step", step)):
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"tree[{index}].{name} must be a nonblank string.")
        if key in keys:
            raise ValueError(f"tree[{index}].id duplicates an earlier node ID.")
        if not isinstance(parent, str):
            raise ValueError(f"tree[{index}].parent must be a string. Omit parent for direct children.")
        check_library_text(f"tree[{index}].step", step)
        keys.add(key)
        children.setdefault(parent, []).append(dict(id=key, parent=parent, step=step))
    ordered = list(children.get("", []))
    for item in ordered:
        ordered.extend(children.get(item["id"], []))
    if len(ordered) != len(items):
        raise ValueError("Check missing parents and cycles. Every checklist step must descend from the root.")
    return ordered


def compose(rows, item, key):
    tree = ordered_tree(item.get("tree", rows.get(key, {}).get("tree", [])))
    ids = item.get("include", [])
    if not isinstance(ids, list) or any(not isinstance(k, str) or k not in rows for k in ids):
        raise ValueError("Use include with a list of existing checklist IDs.")
    if ids and key and "tree" not in item:
        raise ValueError("Supply tree when combining into an existing checklist. Use [] to rebuild from include.")
    if len(set(ids)) != len(ids) or key in ids:
        raise ValueError("Each included checklist must be distinct from the target and the other sources.")
    for source in ids:
        entry = rows[source]
        tree.append(dict(id=source, parent="", step=entry["step"]))
        for step in ordered_tree(entry.get("tree", [])):
            parent = source + "/" + step["parent"] if step["parent"] else source
            tree.append(dict(id=source + "/" + step["id"], parent=parent, step=step["step"]))
    return ordered_tree(tree)


def revision(ctx, row):
    body = [row["path"], row["step"], ordered_tree(row.get("tree", []))]
    if row.get("overview"):
        body.append(row["overview"])
    return call(ctx, "codec.digest", text=encode(ctx, body))["hex"][:16]


def branch_revision(ctx, rows, path):
    members = sorted((key, revision(ctx, row)) for key, row in rows.items() if row["path"][:len(path)] == path)
    return call(ctx, "codec.digest", text=encode(ctx, members))["hex"][:16]


def check_revision(args, expected):
    if args.get("revision") != expected:
        raise ValueError("Missing or stale revision. Open the current path, review the entry and supply its revision. No changes saved.")


def save(ctx, rows, item, ticket):
    path = prefix(item.get("path", []))
    step = item.get("step")
    overview = item.get("overview")
    key = item.get("checklist_id")
    if key is not None and (not isinstance(key, str) or key not in rows):
        raise ValueError("Unknown checklist_id. Use list to read the current IDs.")
    if key is None and "revision" in item:
        raise ValueError("Provide checklist_id with revision. Omit both to add a new entry.")
    issues = []
    if not path:
        issues.append('Missing top-level "path". Supply the label path as a nonempty array, including on revisions.')
    if not isinstance(overview, str) or not overview.strip():
        issues.append('Supply one nonblank top-level "overview" describing when the whole method helps '
                      'and what it achieves. Put each part of the method in its own "step". Hive formats the Note.')
    if not isinstance(step, str) or not step.strip():
        issues.append('Missing top-level "step". Set "step" to the root text alongside "path" and "tree". '
                      'An item named root inside "tree" is a child and cannot fill this field.')
    try:
        tree = compose(rows, item, key)
    except ValueError as exc:
        issues.append(str(exc))
    if issues:
        raise ValueError(" ".join(issues))
    step = step.strip()
    check_library_text("path", path)
    check_library_text("step", step)
    overview = overview.strip()
    check_library_text("overview", overview)
    if key is not None:
        existing = rows[key]
        if (existing["path"] == path and existing["step"] == step
                    and existing.get("tree", []) == tree and existing.get("overview") == overview):
            if item.get("revision") != revision(ctx, existing):
                raise ValueError("Stale revision. The stored path, overview and steps already match this request. No write performed.")
        check_revision(item, revision(ctx, existing))
    if not key:
        key = call(ctx, "codec.digest", text=encode(ctx, [path, step]))["hex"][:16]
        if key in rows:
            existing = rows[key]
            if (existing["path"] == path and existing["step"] == step
                    and existing.get("tree", []) == tree and existing.get("overview") == overview):
                return key
            raise ValueError("Use checklist_id to revise the existing entry " + key)
    previous = rows.get(key, {})
    rows[key] = dict(previous, path=path, overview=overview, step=step, tree=tree,
                     ticket=previous.get("ticket", ticket))
    if previous:
        rows[key]["updated_by"] = ticket
    return key


def migrate(old, templates):
    entries = {}
    for key, row in (old or {}).get("questions", {}).items():
        root = dict(row)
        root["step"] = root.pop("question")
        converted = []
        for step in root.get("tree", []):
            item = dict(step)
            item["step"] = item.pop("question")
            converted.append(item)
        root["tree"] = ordered_tree(converted)
        entries[key] = root
    for key, template in templates.items():
        path = prefix(template["path"])
        if not old or not any(row["path"] == path for row in entries.values()):
            entry = dict(path=path, overview=template["overview"], step=template["step"],
                         tree=ordered_tree(template.get("tree", [])))
            entries.setdefault(key, entry)
    return dict({k: v for k, v in (old or {}).items() if k not in ("initial", "questions")}, checklists=entries)


def snapshot(ctx):
    old = read(ctx, STORE)
    if "checklists" in (old or {}):
        rows = old["checklists"]
    else:
        templates = read(ctx, "checklist-templates.yaml")
        if not isinstance(templates, dict) or not isinstance(templates.get("checklists"), dict):
            raise ValueError("Install checklist-templates.yaml alongside execution.yaml before opening the catalog.")
        seeds = dict(templates["checklists"])
        if not old:
            seeds.update(templates.get("fresh", {}))
        rows = migrate(old, seeds)["checklists"]
    return old, {key: {k: v for k, v in row.items() if k != "note"} for key, row in rows.items()}


def commit(ctx, old, rows):
    value = {k: v for k, v in (old or {}).items() if k not in ("initial", "questions")}
    result = call(ctx, "store.cas", module=MODULE, path=STORE, expected=old, value=dict(value, checklists=rows))
    if not result.get("ok"):
        raise ValueError("The checklists changed or the write failed. Read them again before revising.")


def branch(rows, path):
    children, leaves = [], {}
    for key, row in rows.items():
        if row["path"][:len(path)] != path:
            continue
        if row["path"] == path:
            leaves[key] = row["step"]
        else:
            child = row["path"][len(path)]
            if child not in children:
                children.append(child)
    return children, leaves


def steps(row):
    children = {}
    for item in ordered_tree(row.get("tree", [])):
        children.setdefault(item["parent"], []).append(item)
    stack = [(dict(id="", parent=None, step=row["step"]), 0)]
    while stack:
        item, depth = stack.pop()
        yield item, depth
        stack.extend((child, depth + 1) for child in reversed(children.get(item["id"], [])))


def read_call(key, version, index):
    return dict(name="checklist", arguments=dict(action="read", checklist_id=key, revision=version, index=index))


def read_step(ctx, rows, args):
    key, index = args.get("checklist_id"), args.get("index")
    if not isinstance(key, str) or key not in rows:
        raise ValueError("Unknown checklist_id. Search current methods with means or list the checklist library.")
    row = rows[key]
    version = revision(ctx, row)
    if args.get("revision") != version:
        raise ValueError("Missing or stale revision. Look up the current method and choose the step again. Step positions may have changed.")
    count = 1 + len(row.get("tree", []))
    if type(index) is not int or not 0 <= index < count:
        raise ValueError(f"Use an integer index from 0 through {count - 1} for this revision.")
    for position, (item, depth) in enumerate(steps(row)):
        if position == index:
            return dict(ok=True, checklist_id=key, revision=version, index=index, count=count,
                        step_id=item["id"], parent=item["parent"], depth=depth, text=item["step"],
                        next=read_call(key, version, index + 1) if index + 1 < count else None)
    raise ValueError("The requested step is missing from the stored tree.")


def open_branch(ctx, rows, path, key=None, version=None):
    children, leaves = branch(rows, path)
    if path and not children and not leaves:
        parent = path[:-1]
        while parent and not any(row["path"][:len(parent)] == parent for row in rows.values()):
            parent.pop()
        index = len(parent)
        return dict(ok=False, code="unknown_label", path=path, matched=parent,
                    error=f"No checklist label at path[{index}] {path[index]!r}. "
                          f"Open {parent!r} to inspect the available labels.",
                    labels=branch(rows, parent)[0], checklists={}, trees={})
    if version is not None and key is None:
        raise ValueError("Supply a checklist_id with a method revision or omit revision to browse the path.")
    if key is not None:
        if not isinstance(key, str) or key not in leaves:
            raise ValueError("Unknown checklist_id at this path. Open the path without an ID to see its entries.")
        if version is not None and version != revision(ctx, rows[key]):
            raise ValueError("The method changed. Open its path without a revision to review the current text.")
        leaves = {key: leaves[key]}
    lines = [" / ".join(path) or "Checklist library"]
    if key is None:
        lines.append("Branch revision " + branch_revision(ctx, rows, path))
        if children:
            lines.append("Further labels: " + ", ".join(children))
    for entry, root in leaves.items():
        row = rows[entry]
        lines.extend(["", "Method " + entry + " (revision " + revision(ctx, row) + ")"])
        if row.get("overview"):
            lines.append(row["overview"])
        if any("{X}" in step for step in (root, *(item["step"] for item in row.get("tree", [])))):
            lines.append("Here {X} stands for the subject you choose to examine.")
        for part, depth in steps(row):
            lines.append(("  " * (depth - 1) + "- " if depth else "") + part["step"])
    return dict(ok=True, text="\n".join(lines), read_revisions={k: revision(ctx, rows[k]) for k in leaves})


def history(ctx, path, ticket, event_id=None):
    entries = []
    paths = call(ctx, "store.glob", module=MODULE, root=".", pattern=JOURNAL + "-*.jsonl")
    for filename in paths["items"]:
        data = call(ctx, "store.read_text", module=MODULE, path=filename).get("value") or ""
        for number, line in enumerate(data.splitlines(), 1):
            key = filename[len(JOURNAL) + 1:-6] + "/" + str(number)
            if event_id and event_id != key:
                continue
            row = call(ctx, "codec.json_decode", text=line).get("value") or {}
            if ticket and ticket != row.get("ticket"):
                continue
            routes = row.get("requested_paths", [h["path"] for h in row.get("hits", [])])
            if path and not any(route[:len(path)] == path for route in routes):
                continue
            if event_id:
                return [dict(row, event_id=key)]
            entries.append(dict(event_id=key, ticket=row.get("ticket"), role=row.get("role"),
                                tool=row.get("tool"), paths=routes,
                                error=row.get("error")))
    return entries


def operate(ctx, args, session=None):
    try:
        action = args.get("action")
        if not isinstance(action, str) or action not in FIELDS:
            raise ValueError("Choose a checklist action from " + ", ".join(FIELDS) + ".")
        bound = session or {}
        supplied = {key for key, source in (("id", "ticket"), ("ticket", "ticket"),
                                             ("session", "id"), ("role", "role"))
                    if bound.get(source) and args.get(key) == bound[source]}
        extra = set(args) - supplied - {"action"} - FIELDS[action]
        if extra:
            hint = " Use save with checklist_id to revise an entry." if "checklist_id" in extra else ""
            if action == "save" and "note" in extra:
                hint = " Supply one overview for the whole tree. Hive formats the Note."
            raise ValueError(f"{action} does not accept {sorted(extra)}. Fields: {sorted(FIELDS[action])}." + hint)
        path = prefix(args.get("path", []))
        if action == "history":
            records = history(ctx, path, args.get("source_ticket"), args.get("event_id"))
            if args.get("event_id") and not records:
                return dict(ok=False, code="missing_event", error="Read history for the available event IDs.")
            return dict(ok=True, observations=records)
        old, rows = snapshot(ctx)
        if action == "list":
            return dict(ok=True, checklists=rows, revisions={k: revision(ctx, v) for k, v in rows.items()})
        if action == "open":
            return open_branch(ctx, rows, path, args.get("checklist_id"), args.get("revision"))
        if action == "read":
            return read_step(ctx, rows, args)
        if action == "save":
            previous = dict(rows)
            keys = [save(ctx, rows, args, (session or {}).get("ticket"))]
        elif action == "move":
            dest = prefix(args.get("destination"), "destination")
            check_library_text("destination", dest)
            keys = [k for k, v in rows.items() if v["path"][:len(path)] == path]
            if not keys or not path or not dest:
                raise ValueError("Supply an existing branch and a nonempty destination prefix.")
            check_revision(args, branch_revision(ctx, rows, path))
            for key in keys:
                rows[key] = dict(rows[key], path=dest + rows[key]["path"][len(path):])
        elif action == "remove":
            key = args.get("checklist_id")
            if not isinstance(key, str) or not key:
                raise ValueError("Missing checklist_id. Remove requires the target ID and its entry revision. Nothing changed.")
            if key not in rows:
                return dict(ok=False, code="absent_checklist", checklist_id=key, present=False, changed=False,
                            error="The requested ID is absent. Nothing was removed. Check the prior receipt or open the path to inspect its current contents.")
            keys = [key]
            check_revision(args, revision(ctx, rows[key]))
            del rows[key]
        commit(ctx, old, rows)
        if action == "save":
            saved = rows[keys[0]]
            prior = previous.get(keys[0])
            change = "created" if prior is None else "unchanged" if prior == saved else "updated"
            return dict(ok=True, change=change, ids=keys, revision=revision(ctx, saved),
                        path=saved["path"], child_steps=len(saved.get("tree", [])))
        return dict(ok=True, ids=keys)
    except ValueError as exc:
        return dict(ok=False, code="label_tree", error=str(exc))


async def record(ctx, payload):
    event = dict(payload["event"])
    try:
        session = str(event.get("session") or event.get("ticket") or "unbound")
        key = call(ctx, "codec.digest", text=session)["hex"][:16]
        row = dict(event, error="")
        paths = []
        for fn in event.get("requests") or []:
            if fn.get("name") != "checklist":
                continue
            raw = fn.get("arguments")
            args = call(ctx, "codec.json_decode", text=raw).get("value") if isinstance(raw, str) else raw
            if isinstance(args, dict) and isinstance(args.get("path"), list):
                paths.append(args["path"])
        if paths:
            row["requested_paths"] = paths
        effect = dict(kind="append_text", module=MODULE, path=JOURNAL + "-" + key + ".jsonl",
                      text=encode(ctx, row) + "\n")
        applied = ctx.runtime.apply(dict(effect=[effect])).get("applied") or []
        if not applied or applied[0].get("ok") is False:
            raise ValueError("The journal append did not complete.")
    except Exception as exc:
        return dict(error="Observation write failed: " + str(exc))
    return dict(error="")
