"""The checklist tool manages experience under editable label paths."""

from hive_policy import policy
import re
from . import _contract as contract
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
        raise ValueError(contract.text("library", "read", path=path))
    return result.get("value")


def prefix(value, field="path"):
    if not isinstance(value, list) or not all(isinstance(s, str) and s.strip() for s in value):
        raise ValueError(contract.text("library", "invalid_path", field=field))
    return [s.strip() for s in value]


def ordered_tree(items):
    if not isinstance(items, list):
        raise ValueError(contract.text("library", "invalid_tree"))
    children, keys = {}, set()
    for index, item in enumerate(items):
        if not isinstance(item, dict) or set(item) - {"id", "parent", "step", "receive"}:
            raise ValueError(contract.text("library", "node_fields", index=index))
        key, step, parent = item.get("id"), item.get("step"), item.get("parent", "")
        for name, value in (("id", key), ("step", step)):
            if not isinstance(value, str) or not value.strip():
                raise ValueError(contract.text("library", "node_value", index=index, name=name))
        if key in keys:
            raise ValueError(contract.text("library", "duplicate_id", index=index))
        if not isinstance(parent, str):
            raise ValueError(contract.text("library", "node_parent", index=index))
        check_library_text(f"tree[{index}].step", step)
        keys.add(key)
        node = dict(id=key, parent=parent, step=step)
        refs = item.get("receive", [])
        if not isinstance(refs, list) or not all(isinstance(ref, str) for ref in refs) or len(set(refs)) != len(refs):
            raise ValueError(contract.text("library", "receive_ids", index=index))
        if refs:
            node["receive"] = refs
        children.setdefault(parent, []).append(node)
    ordered = list(children.get("", []))
    for item in ordered:
        ordered.extend(children.get(item["id"], []))
    if len(ordered) != len(items):
        raise ValueError(contract.text("library", "tree_cycle"))
    previous = {""}
    for node in walk(children):
        for ref in node.get("receive", []):
            if ref not in previous:
                raise ValueError(contract.text("library", "receive_order", node_id=node["id"], ref=repr(ref)))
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
        raise ValueError(contract.text("library", "invalid_include"))
    if ids and key and "tree" not in item:
        raise ValueError(contract.text("library", "include_tree"))
    if len(set(ids)) != len(ids) or key in ids:
        raise ValueError(contract.text("library", "include_duplicates"))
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
        raise ValueError(contract.text("library", "invalid_tools"))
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
        raise ValueError(contract.text("library", "revision"))


def situation(overview):
    lines = (overview or "").strip().splitlines()
    return lines[0].strip() if lines else ""


def save(ctx, rows, item, ticket):
    path = prefix(item.get("path", []))
    step = item.get("step")
    overview = item.get("overview")
    key = item.get("checklist_id")
    if key is not None and (not isinstance(key, str) or key not in rows):
        raise ValueError(contract.text("library", "unknown_id"))
    if key is None and "revision" in item:
        raise ValueError(contract.text("library", "revision_without_id"))
    issues = []
    if not path:
        issues.append(contract.text("library", "missing_path"))
    if not isinstance(overview, str) or not overview.strip() or len(overview.splitlines()) != 1 or "\n" in overview or "\r" in overview:
        issues.append(contract.text("library", "missing_overview"))
    if not isinstance(step, str) or not step.strip():
        issues.append(contract.text("library", "missing_step"))
    try:
        tree = compose(rows, item, key)
    except ValueError as exc:
        issues.append(str(exc))
    if issues:
        raise ValueError(" ".join(issues) + contract.text("library", "not_saved"))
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
                raise ValueError(contract.text("library", "stale_identical"))
        check_revision(item, revision(ctx, existing))
    if not key:
        key = call(ctx, "codec.digest", text=encode(ctx, [path, step]))["hex"][:16]
        if key in rows:
            existing = rows[key]
            if (existing["path"] == path and existing["step"] == step
                    and existing.get("tree", []) == tree and existing.get("overview") == overview
                    and existing.get("tools", []) == links):
                return key
            raise ValueError(contract.text("library", "already_present", item=key))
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
        raise ValueError(contract.text("library", "catalog_missing"))
    rows = old["checklists"]
    return old, {key: {k: v for k, v in row.items() if k != "note"} for key, row in rows.items()}


def commit(ctx, old, rows):
    value = {k: v for k, v in (old or {}).items() if k not in ("initial", "questions")}
    result = call(ctx, "store.cas", module=MODULE, path=STORE, expected=old, value=dict(value, checklists=rows))
    if not result.get("ok"):
        raise ValueError(contract.text("library", "commit_conflict"))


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
        raise ValueError(contract.text("library", "missing_method"))
    row = rows[key]
    version = revision(ctx, row)
    if args.get("revision") != version:
        raise ValueError(contract.text("library", "stale_step"))
    count = 1 + len(row.get("tree", []))
    if type(index) is not int or not 0 <= index < count:
        raise ValueError(contract.text("library", "step_index", last=count - 1))
    for position, (item, depth) in enumerate(steps(row)):
        if position == index:
            return dict(ok=True, checklist_id=key, revision=version, step_index=index, count=count,
                        step_id=item["id"], parent=item["parent"], depth=depth, text=item["step"],
                        receive=item.get("receive", []),
                        next=read_call(key, version, index + 1) if index + 1 < count else None)
    raise ValueError(contract.text("library", "step_missing"))


def open_branch(ctx, rows, path, key=None, version=None):
    children, leaves = branch(rows, path)
    if path and not children and not leaves:
        if len(path) == 1 and path[0] in rows and key is None and version is None:
            error = contract.text("diagnostics", "checklist_path_id", method_id=encode(ctx, path[0]))
            return dict(ok=False, code="unknown_label", path=path, matched=[], checklist_id=path[0],
                        error=error, labels=[], checklists={}, trees=[])
        parent = path[:-1]
        while parent and not any(row["path"][:len(parent)] == parent for row in rows.values()):
            parent.pop()
        index = len(parent)
        return dict(ok=False, code="unknown_label", path=path, matched=parent,
                    error=contract.text("diagnostics", "checklist_label",
                                         index=index, label=repr(path[index]), parent=repr(parent)),
                    labels=branch(rows, parent)[0], checklists={}, trees=[])
    if version is not None and key is None:
        raise ValueError(contract.text("library", "browse_revision"))
    if key is not None:
        if not isinstance(key, str) or key not in leaves:
            raise ValueError(contract.text("library", "path_id"))
        if version is not None and version != revision(ctx, rows[key]):
            raise ValueError(contract.text("library", "path_stale"))
        leaves = {key: leaves[key]}
    lines = [" / ".join(path) or contract.text("library", "root")]
    if key is None:
        lines.append(contract.text("library", "branch", revision=branch_revision(ctx, rows, path)))
        if children:
            lines.append(contract.text("library", "labels", labels=", ".join(children)))
    for entry, root in leaves.items():
        row = rows[entry]
        lines.extend(["", contract.text("library", "method", entry=entry, revision=revision(ctx, row))])
        if row.get("tools"):
            lines.append(contract.text("library", "linked", tools=", ".join(row["tools"])))
        if row.get("overview"):
            lines.append(row["overview"])
        if any("{X}" in step for step in (root, *(item["step"] for item in row.get("tree", [])))):
            lines.append(contract.text("library", "placeholder"))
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
            raise ValueError(contract.text("library", "action", actions=", ".join(variants)))
        bound = session or {}
        supplied = {key for key, source in (("id", "ticket"), ("ticket", "ticket"),
                                             ("session", "id"), ("role", "role"))
                    if bound.get(source) and args.get(key) == bound[source]}
        spec = variants[action]
        fields = set(spec.get("required", []) + spec.get("optional", []))
        extra = set(args) - supplied - {"action"} - fields
        if extra:
            hint = contract.text("library", "save_hint") if "checklist_id" in extra else ""
            if action == "save" and "note" in extra:
                hint = contract.text("library", "overview_hint")
            raise ValueError(contract.text("library", "unexpected_fields", action=action, extra=sorted(extra), fields=sorted(fields), hint=hint))
        path = prefix(args.get("path", []))
        old, rows = snapshot(ctx)
        if action == "list":
            return dict(ok=True, checklists={k: dict(path=v["path"], overview=v.get("overview", ""), tools=v.get("tools", [])) for k, v in rows.items()},
                        revisions={k: revision(ctx, v) for k, v in rows.items()})
        if action == "run":
            key = args.get("checklist_id")
            if not isinstance(key, str) or key not in rows:
                raise ValueError(contract.text("library", "run_unknown"))
            row = rows[key]
            version = revision(ctx, row)
            if args.get("revision", version) != version:
                raise ValueError(contract.text("library", "run_stale"))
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
                raise ValueError(contract.text("library", "move_path"))
            check_revision(args, branch_revision(ctx, rows, path))
            for key in keys:
                rows[key] = dict(rows[key], path=dest + rows[key]["path"][len(path):])
        elif action == "remove":
            key = args.get("checklist_id")
            if not isinstance(key, str) or not key:
                raise ValueError(contract.text("library", "remove_target"))
            if key not in rows:
                return dict(ok=False, code="absent_checklist", checklist_id=key, present=False, changed=False,
                            error=contract.text("library", "remove_missing"))
            keys = [key]
            check_revision(args, revision(ctx, rows[key]))
            del rows[key]
        commit(ctx, old, rows)
        if action == "save":
            saved = rows[keys[0]]
            prior = previous.get(keys[0])
            change = "created" if prior is None else "unchanged" if prior == saved else "updated"
            return dict(ok=True, change=change, ids=keys, revision=revision(ctx, saved),
                        path=saved["path"], tools=saved.get("tools", []), child_steps=len(saved.get("tree", [])),
                        overview=saved["overview"], step=saved["step"], tree=saved.get("tree", []))
        return dict(ok=True, ids=keys)
    except ValueError as exc:
        return dict(ok=False, code="label_tree", error=str(exc))
