"""The checklist tool manages experience under editable category paths."""

import re

from hive_policy import checklist_sources, policy, skill_sources

from . import _contract as contract
from . import _flat, _schema

MODULE = "agent/todos"
STORE = "checklists.yaml"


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


def focus_field(row):
    if "focus" not in row or row["focus"] == "":
        return {}
    value = row["focus"]
    if not isinstance(value, str) or not value.strip() or value.splitlines() != [value]:
        raise ValueError(contract.text("library", "invalid_focus"))
    return dict(focus=value.strip())


def ordered_tree(items, *, prior=()):
    if not isinstance(items, list):
        raise ValueError(contract.text("library", "invalid_tree"))
    previous = {node["id"]: node for node in prior}
    children, keys = {}, set()
    for index, item in enumerate(items):
        if not isinstance(item, dict) or set(item) - {"id", "parent", "step", "receive", "focus"}:
            raise ValueError(contract.text("library", "node_fields", index=index))
        key, step, parent = item.get("id"), item.get("step"), item.get("parent", "")
        for name, value in (("id", key), ("step", step)):
            if not isinstance(value, str) or not value.strip():
                raise ValueError(contract.text("library", "node_value", index=index, name=name))
        if key in keys:
            raise ValueError(contract.text("library", "duplicate_id", index=index))
        if not isinstance(parent, str):
            raise ValueError(contract.text("library", "node_parent", index=index))
        keys.add(key)
        node = dict(id=key, parent=parent, step=step,
                    **focus_field(item if "focus" in item else previous.get(key, {})))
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
    prior = rows.get(key, {}).get("tree", [])
    tree = ordered_tree(item.get("tree", prior), prior=prior)
    ids = item.get("include", [])
    if not isinstance(ids, list) or any(not isinstance(k, str) or k not in rows for k in ids):
        raise ValueError(contract.text("library", "invalid_include"))
    if ids and key and "tree" not in item:
        raise ValueError(contract.text("library", "include_tree"))
    if len(set(ids)) != len(ids) or key in ids:
        raise ValueError(contract.text("library", "include_duplicates"))
    for source in ids:
        entry = rows[source]
        tree.append(dict(id=source, parent="", step=entry["step"], **focus_field(entry)))
        for step in ordered_tree(entry.get("tree", [])):
            parent = source + "/" + step["parent"] if step["parent"] else source
            tree.append(dict(step, id=source + "/" + step["id"], parent=parent,
                             receive=[source + "/" + ref if ref else source for ref in step.get("receive", [])]))
    return ordered_tree(tree)


def method_body(row):
    body = [row["path"], row["step"], ordered_tree(row.get("tree", [])), row["overview"]]
    if title := focus_field(row):
        body.append(title)
    return body


def matching_method(rows, method):
    """Compare the same complete executable contract used for revision checks."""
    body = method_body(method)
    return next((key for key, other in rows.items() if other["path"] == method["path"]
                 and method_body(other) == body), None)


def _version(ctx, value):
    """Select the digest prefix specified by the registered revision field."""
    digest = call(ctx, "codec.digest", text=encode(ctx, value))["hex"]
    pattern = ctx.tools.parameter("checklist", "revision")["pattern"]
    prefix = re.match(pattern.removesuffix("$"), digest)
    if not prefix or not prefix.group():
        raise ValueError(contract.text("library", "revision"))
    return prefix.group()


def revision(ctx, row):
    return _version(ctx, method_body(row))


def branch_revision(ctx, rows, path):
    members = sorted((key, revision(ctx, row)) for key, row in rows.items() if row["path"][:len(path)] == path)
    return _version(ctx, members)


def check_revision(args, expected):
    if args.get("revision") != expected:
        raise ValueError(contract.text("library", "revision"))


def situation(overview):
    if not isinstance(overview, str) or not overview.strip() or overview.splitlines() != [overview]:
        raise ValueError(contract.text("library", "missing_overview"))
    return overview.strip()


def runnable(rows, audit):
    """Legacy entries remain available for inspection and repair, never partial runs."""
    ready = {}
    for key, row in rows.items():
        if all(focus_field(part) for part in (row, *row.get("tree", ()))):
            ready[key] = row
        else:
            audit.setdefault("missing_focus", []).append(key)
    return ready


def execution_steps(row):
    """Project the same ordered assignments for a Note and for dispatch."""
    plan = []
    for position, (part, _) in enumerate(steps(row), 1):
        if not part.get("focus"):
            raise ValueError(contract.text("library", "missing_focus", position=position))
        plan.append({key: part[key] for key in ("id", "parent", "focus", "receive") if key in part})
    return plan


def focus_fields(row):
    return dict(focus=[part["focus"] for part in execution_steps(row)])


def step_text(part):
    return (contract.text("library", "focus_step", focus=part["focus"], step=part["step"])
            if part.get("focus") else contract.text("library", "unassigned_step", step=part["step"]))


def note_fields(row):
    return dict(overview=situation(row["overview"]), **focus_fields(row))


def assign_focus(item, previous, tree):
    """Library fields bind to nodes. A flat save binds its column in execution order."""
    if not isinstance(item.get("focus"), list):
        return focus_field(item if "focus" in item else previous)
    titles = item["focus"]
    if len(titles) != len(tree) + 1:
        raise ValueError(contract.text("flat", "final_titles", total=len(tree)+1, count=len(titles)))
    for node, title in zip(execution_order(tree), titles[1:], strict=True):
        node.pop("focus", None)
        node.update(focus_field(dict(focus=title)))
    return focus_field(dict(focus=titles[0]))


def require_focus(root, tree):
    for position, part in enumerate((root, *execution_order(tree)), 1):
        if not part.get("focus"):
            raise ValueError(contract.text("library", "missing_focus", position=position))


def save(ctx, rows, item, ticket):
    path = prefix(item.get("path", []))
    step = item.get("step")
    overview = item.get("overview")
    key = item.get("checklist_id")
    if key is not None and (not isinstance(key, str) or key not in rows):
        raise ValueError(contract.text("library", "unknown_id"))
    if key is None and "revision" in item:
        raise ValueError(contract.text("library", "revision_without_id"))
    previous = rows.get(key, {})
    issues = []
    if not path:
        issues.append(contract.text("library", "missing_path"))
    try:
        overview = situation(overview)
    except ValueError as exc:
        issues.append(str(exc))
    if not isinstance(step, str) or not step.strip():
        issues.append(contract.text("library", "missing_step"))
    try:
        tree = compose(rows, item, key)
        title = assign_focus(item, previous, tree)
        require_focus(title, tree)
    except ValueError as exc:
        issues.append(str(exc))
    if issues:
        raise ValueError(" ".join(issues) + contract.text("library", "not_saved"))
    step = step.strip()

    method = dict(path=path, step=step, tree=tree, overview=overview, **title)
    if key is not None:
        existing = rows[key]
        if method_body(existing) == method_body(method):
            if item.get("revision") != revision(ctx, existing):
                raise ValueError(contract.text("library", "stale_identical"))
            return key
        check_revision(item, revision(ctx, existing))
    else:
        # A named or edited method need not have a content-derived ID.
        current = matching_method(rows, method)
        if current is not None:
            return current
        key = call(ctx, "codec.digest", text=encode(ctx, dict(method=method_body(method))))["hex"][:16]
        if key in rows:
            raise ValueError(contract.text("library", "already_present", item=key))
    rows[key] = dict(previous, **method, ticket=previous.get("ticket", ticket))
    if previous:
        rows[key]["updated_by"] = ticket
    return key


def snapshot(ctx):
    old = read(ctx, STORE)
    if (not isinstance(old, dict) or set(old) - {"checklists", "originals"}
            or not isinstance(old.get("checklists"), dict) or not isinstance(old.get("originals", {}), dict)):
        raise ValueError(contract.text("library", "invalid_catalog"))
    rows = {}
    fields = {"path", "overview", "focus", "step", "tree", "provenance", "ticket", "author", "updated_by",
              "source_sha256", "additional_sources"}
    for key, row in old["checklists"].items():
        if not isinstance(row, dict) or set(row) - fields or not {"path", "step"} <= row.keys():
            raise ValueError(contract.text("library", "invalid_catalog"))
        extra = row.get("additional_sources", [])
        if (not isinstance(extra, list) or (extra and not row.get("source_sha256"))
                or any(not isinstance(s, dict) or set(s) != {"provenance", "source_sha256"}
                       or not isinstance(s["provenance"], dict)
                       or not isinstance(s["provenance"].get("source"), str)
                       or not s["provenance"]["source"].strip() for s in extra)):
            raise ValueError(contract.text("library", "invalid_catalog"))
        digests = [s["source_sha256"] for s in skill_sources(row) if "source_sha256" in s]
        if (any(not isinstance(k, str) or k not in old.get("originals", {}) for k in digests)
                or len(set(digests)) != len(digests)):
            raise ValueError(contract.text("library", "invalid_catalog"))
        prefix(row["path"])
        situation(row.get("overview"))
        focus_field(row)
        ordered_tree(row.get("tree", []))
        rows[key] = dict(row)
    return old, rows


def commit(ctx, old, rows, *, additions=None):
    # Validate the final destinations together, before updating originals or storage.
    paths = {}
    for key, row in sorted(rows.items(), key=lambda pair: pair[1] != old["checklists"].get(pair[0])):
        peers = paths.setdefault(tuple(row["path"]), {})
        if peers and (other := matching_method(peers, row)) is not None:
            raise ValueError(contract.text("library", "already_present", item=other))
        peers[key] = row
    value = dict(checklists=rows)
    if originals := checklist_sources(rows, additions or {}, old.get("originals", {})):
        value["originals"] = originals
    result = call(ctx, "store.cas", module=MODULE, path=STORE, expected=old, value=value)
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


def execution_order(tree):
    children = {}
    for item in tree:
        children.setdefault(item["parent"], []).append(item)
    return walk(children)


def steps(row):
    yield dict(id="", parent=None, step=row["step"], **focus_field(row)), 0
    depths = {"": 0}
    for item in execution_order(ordered_tree(row.get("tree", []))):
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
                        receive=item.get("receive", []), **focus_field(item),
                        next=read_call(key, version, index + 1) if index + 1 < count else None)
    raise ValueError(contract.text("library", "step_missing"))


def open_branch(ctx, rows, path, key=None, version=None):
    children, leaves = branch(rows, path)
    if path and not children and not leaves:
        if len(path) == 1 and path[0] in rows and key is None and version is None:
            error = contract.text("diagnostics", "checklist_path_id", method_id=encode(ctx, path[0]))
            return dict(ok=False, code="unknown_checklist", path=path, matched=[], checklist_id=path[0],
                        error=error, labels=[], checklists={}, trees=[])
        parent = path[:-1]
        while parent and not any(row["path"][:len(parent)] == parent for row in rows.values()):
            parent.pop()
        index = len(parent)
        return dict(ok=False, code="unknown_checklist", path=path, matched=parent,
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
    result = []
    result.append(" / ".join(path) or contract.text("library", "root"))
    if key is None:
        result.append(contract.text("library", "branch", revision=branch_revision(ctx, rows, path)))
        if children:
            result.append(contract.text("library", "labels", labels=", ".join(children)))
    for entry, root in leaves.items():
        row = rows[entry]
        result.append("")
        result.append(contract.text("library", "method", entry=entry, revision=revision(ctx, row)))
        result.append(row["overview"])
        if any("{X}" in step for step in (root, *(item["step"] for item in row.get("tree", [])))):
            result.append(contract.text("library", "placeholder"))
        for part, depth in steps(row):
            prefix_text = "  " * (depth - 1) + "- " if depth else ""
            if row.get("tree"):
                prefix_text += "[id=" + encode(ctx, part["id"])
                if part.get("receive"):
                    prefix_text += " receive=" + encode(ctx, part["receive"])
                prefix_text += "] "
            result.append(prefix_text + step_text(part))
    return dict(ok=True, text="\n".join(result),
                read_revisions={k: revision(ctx, rows[k]) for k in leaves})


def list_page(ctx, rows, args):
    """Page whole addresses in label order. Even an oversized address must advance."""
    field = ctx.tools.parameter("checklist", "offset")
    offset = args.get(field["name"], field["minimum"])
    if type(offset) is not int or offset < field["minimum"]:
        raise ValueError(contract.text("number", "integer", item_key=field["name"], minimum=field["minimum"]))
    page = {}
    remaining = policy.recall.page_chars
    for key in sorted(rows, key=lambda k: (rows[k]["path"], k))[offset:]:
        entry = dict(path=rows[key]["path"], revision=revision(ctx, rows[key]))
        size = len(encode(ctx, {key: entry}))
        if page and size > remaining:
            break
        page[key] = entry
        remaining -= size
    end = offset + len(page)
    return dict(ok=True, total=len(rows), offset=offset, count=len(page), checklists=page,
                next_offset=end if end < len(rows) else None)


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
        fields = _schema.form_fields(spec)
        extra = set(args) - supplied - {"action"} - fields
        if extra:
            hint = contract.text("library", "save_hint") if "checklist_id" in extra else ""
            raise ValueError(contract.text("library", "unexpected_fields", action=action, extra=sorted(extra), fields=sorted(fields), hint=hint))
        path = prefix(args.get("path", []))
        old, rows = snapshot(ctx)
        if action == "list":
            return list_page(ctx, rows, args)
        key = args.get("checklist_id")
        if action == "run" or (action == "open" and "path" not in args and "checklist_id" in args):
            if not isinstance(key, str) or key not in rows:
                offered = contract.method_indices(bound.get("checklist_indices", ()))
                raise ValueError(contract.text("library", "run_unknown", indices=offered))
        if action == "run":
            row = rows[key]
            version = revision(ctx, row)
            if args.get("revision", version) != version:
                raise ValueError(contract.text("library", "run_stale"))
            if any(not isinstance(args.get(k), str) or not args[k].strip() for k in spec["required"]):
                raise ValueError(contract.text("repair", "run_assignment"))
            return dict(ok=True, checklist_id=key, revision=version, path=row["path"],
                        steps=execution_steps(row))
        if action == "open":
            if "path" not in args and isinstance(key, str) and key in rows:
                path = rows[key]["path"]
            return open_branch(ctx, rows, path, key, args.get("revision"))
        if action == "read":
            return read_step(ctx, rows, args)
        if action == "save":
            previous = dict(rows)
            keys = [save(ctx, rows, _flat.checklist(args), (session or {}).get("ticket"))]
        elif action == "move":
            dest = prefix(args.get("destination"), "destination")
            keys = [k for k, v in rows.items() if v["path"][:len(path)] == path]
            if not keys or not path or not dest:
                raise ValueError(contract.text("library", "move_path"))
            check_revision(args, branch_revision(ctx, rows, path))
            for key in keys:
                require_focus(rows[key], ordered_tree(rows[key].get("tree", [])))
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
        if action != "save" or rows != previous:
            commit(ctx, old, rows)
        if action == "save":
            saved = rows[keys[0]]
            prior = previous.get(keys[0])
            change = "created" if prior is None else "unchanged" if prior == saved else "updated"
            return dict(ok=True, change=change, ids=keys, revision=revision(ctx, saved),
                        path=saved["path"], child_steps=len(saved.get("tree", [])),
                        overview=saved["overview"], step=saved["step"], tree=saved.get("tree", []),
                        **focus_field(saved))
        return dict(ok=True, ids=keys)
    except ValueError as exc:
        return dict(ok=False, code="checklists", error=str(exc))
