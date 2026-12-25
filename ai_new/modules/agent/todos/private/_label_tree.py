"""The checklist tool manages experience under editable label paths."""

from hive_policy import policy
import re
from . import _contract
from ._pure import check_library_text

MODULE = "agent/todos"
STORE = "label-tree.yaml"


def encode(ctx, value):
    return call(ctx, "codec.json_encode", value=value)["text"]


def call(ctx, route, **args):
    return ctx.api.call(route, args, caller=None)


def read(ctx, path):
    result = call(ctx, "store.read", module=MODULE, path=path)
    if result.get("bad") or result.get("ok") is False:
        raise ValueError("Cannot read " + path + ". Nothing changed.")
    return result.get("value")


def prefix(value, field="path"):
    if not isinstance(value, list) or not all(isinstance(s, str) and s.strip() for s in value):
        raise ValueError(f"{field} must be a list of nonblank labels. No changes saved.")
    return [s.strip() for s in value]


def ordered_tree(items):
    if not isinstance(items, list):
        raise ValueError("tree must be a list of checklist steps. No changes saved.")
    children, keys = {}, set()
    for index, item in enumerate(items):
        if not isinstance(item, dict) or set(item) - {"id", "parent", "step", "receive"}:
            raise ValueError(f"tree[{index}] requires id, step and optional parent and receive. Put overview once at the top level. No changes saved.")
        key, step, parent = item.get("id"), item.get("step"), item.get("parent", "")
        for name, value in (("id", key), ("step", step)):
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"tree[{index}].{name} must be a nonblank string. No changes saved.")
        if key in keys:
            raise ValueError(f"tree[{index}].id duplicates an earlier node ID. No changes saved.")
        if not isinstance(parent, str):
            raise ValueError(f"tree[{index}].parent must be a string. Omit parent for direct children. No changes saved.")
        check_library_text(f"tree[{index}].step", step)
        keys.add(key)
        node = dict(id=key, parent=parent, step=step)
        refs = item.get("receive", [])
        if not isinstance(refs, list) or not all(isinstance(ref, str) for ref in refs) or len(set(refs)) != len(refs):
            raise ValueError(f"tree[{index}].receive must list distinct earlier step IDs. No changes saved.")
        if refs:
            node["receive"] = refs
        children.setdefault(parent, []).append(node)
    ordered = list(children.get("", []))
    for item in ordered:
        ordered.extend(children.get(item["id"], []))
    if len(ordered) != len(items):
        raise ValueError("Check missing parents and cycles. Every checklist step must descend from the root. No changes saved.")
    previous = {""}
    for node in walk(children):
        for ref in node.get("receive", []):
            if ref not in previous:
                raise ValueError(f"Step {node['id']} cannot receive {ref!r}. Choose an earlier step in depth-first order. No changes saved.")
        previous.add(node["id"])
    return ordered


def walk(children):
    pending = list(reversed(children.get("", [])))
    while pending:
        node = pending.pop()
        yield node
        pending.extend(reversed(children.get(node["id"], [])))


def compose(rows, item, key):
    tree = ordered_tree(item.get("tree", rows.get(key, {}).get("tree", [])))
    ids = item.get("include", [])
    if not isinstance(ids, list) or any(not isinstance(k, str) or k not in rows for k in ids):
        raise ValueError("Use include with a list of existing checklist IDs. No changes saved.")
    if ids and key and "tree" not in item:
        raise ValueError("Supply tree when combining into an existing checklist. Use [] to rebuild from include. No changes saved.")
    if len(set(ids)) != len(ids) or key in ids:
        raise ValueError("Each included checklist must be distinct from the target and the other sources. No changes saved.")
    for source in ids:
        entry = rows[source]
        tree.append(dict(id=source, parent="", step=entry["step"]))
        for step in ordered_tree(entry.get("tree", [])):
            parent = source + "/" + step["parent"] if step["parent"] else source
            tree.append(dict(id=source + "/" + step["id"], parent=parent, step=step["step"],
                             receive=[source + "/" + ref if ref else source for ref in step.get("receive", [])]))
    return ordered_tree(tree)


def tool_names(names):
    if not isinstance(names, list) or any(
            not isinstance(name, str) or not re.fullmatch(rf"[A-Za-z0-9_-]{{1,{policy.command.name_chars}}}", name)
            for name in names):
        raise ValueError("Supply tools as a list of exact tool names, without arguments. No changes saved.")
    return list(dict.fromkeys(names))


def revision(ctx, row):
    body = [row["path"], row["step"], ordered_tree(row.get("tree", []))]
    if row.get("overview"):
        body.append(row["overview"])
    if row.get("tools"):
        body.append(dict(tools=tool_names(row["tools"])))
    return call(ctx, "codec.digest", text=encode(ctx, body))["hex"][:16]


def branch_revision(ctx, rows, path):
    members = sorted((key, revision(ctx, row)) for key, row in rows.items() if row["path"][:len(path)] == path)
    return call(ctx, "codec.digest", text=encode(ctx, members))["hex"][:16]


def check_revision(args, expected):
    if args.get("revision") != expected:
        raise ValueError("Missing or stale revision. Open the current path, review the entry and supply its revision. No changes saved.")


def situation(overview):
    lines = (overview or "").strip().splitlines()
    return lines[0].strip() if lines else ""


def save(ctx, rows, item, ticket):
    path = prefix(item.get("path", []))
    step = item.get("step")
    overview = item.get("overview")
    key = item.get("checklist_id")
    if key is not None and (not isinstance(key, str) or key not in rows):
        raise ValueError("Unknown checklist_id. Use list to read the current IDs. No changes saved.")
    if key is None and "revision" in item:
        raise ValueError("Provide checklist_id with revision. Omit both to add a new entry. No changes saved.")
    issues = []
    if not path:
        issues.append('Missing top-level "path". Supply the label path as a nonempty array, including on revisions.')
    if not isinstance(overview, str) or not overview.strip() or len(overview.splitlines()) != 1 or "\n" in overview or "\r" in overview:
        issues.append('Supply one nonblank top-level "overview" line describing only when the method applies. '
                      'Put the procedure in "step" and "tree". Hive formats the Note.')
    if not isinstance(step, str) or not step.strip():
        issues.append('Missing top-level "step". Set "step" to the root text alongside "path" and "tree". '
                      'An item named root inside "tree" is a child and cannot fill this field.')
    try:
        tree = compose(rows, item, key)
    except ValueError as exc:
        issues.append(str(exc))
    if issues:
        raise ValueError(" ".join(issues) + " No changes saved.")
    previous = rows.get(key, {})
    links = tool_names(item.get("tools", previous.get("tools", [])))
    for source in item.get("include", []):
        links.extend(tool_names(rows[source].get("tools", [])))
    links = list(dict.fromkeys(links))
    step = step.strip()
    check_library_text("path", path)
    check_library_text("step", step)
    overview = overview.strip()
    check_library_text("overview", overview)
    if key is not None:
        existing = rows[key]
        if (existing["path"] == path and existing["step"] == step
                    and existing.get("tree", []) == tree and existing.get("overview") == overview
                    and existing.get("tools", []) == links):
            if item.get("revision") != revision(ctx, existing):
                raise ValueError("Stale revision. The stored path, overview and steps already match this request. No write performed.")
        check_revision(item, revision(ctx, existing))
    if not key:
        key = call(ctx, "codec.digest", text=encode(ctx, [path, step]))["hex"][:16]
        if key in rows:
            existing = rows[key]
            if (existing["path"] == path and existing["step"] == step
                    and existing.get("tree", []) == tree and existing.get("overview") == overview
                    and existing.get("tools", []) == links):
                return key
            raise ValueError("Use checklist_id to revise the existing entry " + key + ". No changes saved.")
    rows[key] = dict(previous, path=path, overview=overview, step=step, tree=tree,
                     ticket=previous.get("ticket", ticket))
    if links:
        rows[key]["tools"] = links
    else:
        rows[key].pop("tools", None)
    if previous:
        rows[key]["updated_by"] = ticket
    return key


def snapshot(ctx):
    old = read(ctx, STORE)
    if not isinstance(old, dict) or not isinstance(old.get("checklists"), dict):
        raise ValueError("Missing agent/todos/label-tree.yaml checklists. Restore the catalog before editing. No changes saved.")
    rows = old["checklists"]
    return old, {key: {k: v for k, v in row.items() if k != "note"} for key, row in rows.items()}


def commit(ctx, old, rows):
    value = {k: v for k, v in (old or {}).items() if k not in ("initial", "questions")}
    result = call(ctx, "store.cas", module=MODULE, path=STORE, expected=old, value=dict(value, checklists=rows))
    if not result.get("ok"):
        raise ValueError("The checklists changed or the write failed. Read them again before revising. No changes saved.")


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
    yield dict(id="", parent=None, step=row["step"]), 0
    depths = {"": 0}
    for item in walk(children):
        depths[item["id"]] = depths[item["parent"]] + 1
        yield item, depths[item["id"]]


def read_call(key, version, index):
    return dict(name="checklist", arguments=dict(action="read", checklist_id=key, revision=version, step_index=index))


def read_step(ctx, rows, args):
    key, index = args.get("checklist_id"), args.get("step_index")
    if not isinstance(key, str) or key not in rows:
        raise ValueError("Unknown checklist_id. Search current methods with means or list the checklist library. No step read.")
    row = rows[key]
    version = revision(ctx, row)
    if args.get("revision") != version:
        raise ValueError("Missing or stale revision. Look up the current method and choose the step again. Step positions may have changed. No step read.")
    count = 1 + len(row.get("tree", []))
    if type(index) is not int or not 0 <= index < count:
        raise ValueError(f"Use an integer step_index from 0 through {count - 1} for this revision. No step read.")
    for position, (item, depth) in enumerate(steps(row)):
        if position == index:
            return dict(ok=True, checklist_id=key, revision=version, step_index=index, count=count,
                        step_id=item["id"], parent=item["parent"], depth=depth, text=item["step"],
                        receive=item.get("receive", []),
                        next=read_call(key, version, index + 1) if index + 1 < count else None)
    raise ValueError("The requested step is missing from the stored tree. No step read.")


def open_branch(ctx, rows, path, key=None, version=None):
    children, leaves = branch(rows, path)
    if path and not children and not leaves:
        if len(path) == 1 and path[0] in rows and key is None and version is None:
            error = _contract.text("diagnostics", "checklist_path_id", method_id=encode(ctx, path[0]))
            return dict(ok=False, code="unknown_label", path=path, matched=[], checklist_id=path[0],
                        error=error, labels=[], checklists={}, trees=[])
        parent = path[:-1]
        while parent and not any(row["path"][:len(parent)] == parent for row in rows.values()):
            parent.pop()
        index = len(parent)
        return dict(ok=False, code="unknown_label", path=path, matched=parent,
                    error=_contract.text("diagnostics", "checklist_label",
                                         index=index, label=repr(path[index]), parent=repr(parent)),
                    labels=branch(rows, parent)[0], checklists={}, trees=[])
    if version is not None and key is None:
        raise ValueError("Supply a checklist_id with a method revision or omit revision to browse the path. Nothing changed.")
    if key is not None:
        if not isinstance(key, str) or key not in leaves:
            raise ValueError("Unknown checklist_id at this path. Open the path without an ID to see its entries. Nothing changed.")
        if version is not None and version != revision(ctx, rows[key]):
            raise ValueError("The method changed. Open its path without a revision to review the current text. Nothing changed.")
        leaves = {key: leaves[key]}
    lines = [" / ".join(path) or "Checklist library"]
    if key is None:
        lines.append("Branch revision " + branch_revision(ctx, rows, path))
        if children:
            lines.append("Further labels: " + ", ".join(children))
    for entry, root in leaves.items():
        row = rows[entry]
        lines.extend(["", "Method " + entry + " (revision " + revision(ctx, row) + ")"])
        if row.get("tools"):
            lines.append("Linked tools: " + ", ".join(row["tools"]))
        if row.get("overview"):
            lines.append(row["overview"])
        if any("{X}" in step for step in (root, *(item["step"] for item in row.get("tree", [])))):
            lines.append("Here {X} stands for the subject you choose to examine.")
        for part, depth in steps(row):
            prefix_text = "  " * (depth - 1) + "- " if depth else ""
            if row.get("tree"):
                prefix_text += "[id=" + encode(ctx, part["id"])
                if part.get("receive"):
                    prefix_text += " receive=" + encode(ctx, part["receive"])
                prefix_text += "] "
            lines.append(prefix_text + part["step"])
    return dict(ok=True, text="\n".join(lines), read_revisions={k: revision(ctx, rows[k]) for k in leaves})


def operate(ctx, args, session=None):
    try:
        action = args.get("action")
        variants = ctx.tools.variants("checklist", "action")
        if not isinstance(action, str) or action not in variants:
            raise ValueError("Choose a checklist action from " + ", ".join(variants) + ". No changes saved.")
        bound = session or {}
        supplied = {key for key, source in (("id", "ticket"), ("ticket", "ticket"),
                                             ("session", "id"), ("role", "role"))
                    if bound.get(source) and args.get(key) == bound[source]}
        spec = variants[action]
        fields = set(spec.get("required", []) + spec.get("optional", []))
        extra = set(args) - supplied - {"action"} - fields
        if extra:
            hint = " Use save with checklist_id to revise an entry." if "checklist_id" in extra else ""
            if action == "save" and "note" in extra:
                hint = " Supply one overview for the whole tree. Hive formats the Note."
            raise ValueError(f"{action} does not accept {sorted(extra)}. Fields: {sorted(fields)}." + hint + " No changes saved.")
        path = prefix(args.get("path", []))
        old, rows = snapshot(ctx)
        if action == "list":
            return dict(ok=True, checklists={k: dict(path=v["path"], overview=v.get("overview", ""), tools=v.get("tools", [])) for k, v in rows.items()},
                        revisions={k: revision(ctx, v) for k, v in rows.items()})
        if action == "run":
            key = args.get("checklist_id")
            if not isinstance(key, str) or key not in rows:
                raise ValueError("Unknown checklist_id. Use a current Note index instead or call checklist(action=\"list\") for IDs. No steps ran.")
            row = rows[key]
            version = revision(ctx, row)
            if args.get("revision", version) != version:
                raise ValueError("Stale Checklist revision. Open the current method before choosing again. No steps ran.")
            return dict(ok=True, checklist_id=key, revision=version, path=row["path"],
                        steps=[part for part, _ in steps(row)])
        if action == "open":
            key = args.get("checklist_id")
            if "path" not in args and isinstance(key, str) and key in rows:
                path = rows[key]["path"]
            return open_branch(ctx, rows, path, key, args.get("revision"))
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
                raise ValueError("Supply an existing branch and a nonempty destination prefix. Nothing changed.")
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
                        path=saved["path"], tools=saved.get("tools", []), child_steps=len(saved.get("tree", [])))
        return dict(ok=True, ids=keys)
    except ValueError as exc:
        return dict(ok=False, code="label_tree", error=str(exc))
