"""Versioned Skill catalog, including stored structured methods and their original sources."""

import re

from hive_policy import checklist_sources, skill_sources

from . import _contract as contract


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
    if row.get("native"):
        return [row["path"], row["overview"], row["source_sha256"], sorted(row.get("resources", {}).items())]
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
    pattern = ctx.tools.parameter("skill", "revision")["pattern"]
    prefix = re.match(pattern.removesuffix("$"), digest)
    if not prefix or not prefix.group():
        raise ValueError(contract.text("library", "revision"))
    return prefix.group()


def revision(ctx, row):
    return _version(ctx, method_body(row))


def check_revision(args, expected):
    if args.get("revision") != expected:
        raise ValueError(contract.text("library", "revision"))


def situation(overview):
    if not isinstance(overview, str) or not overview.strip() or overview.splitlines() != [overview]:
        raise ValueError(contract.text("library", "missing_overview"))
    return overview.strip()


def runnable(rows, audit):
    """Skill discovery requires a name and description, never an execution tree."""
    return rows.copy()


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
    return old, validate_catalog(old)


def validate_catalog(old):
    """A committed catalog must pass the very same checks as the next read."""
    if (not isinstance(old, dict) or set(old) - {"checklists", "originals"}
            or not isinstance(old.get("checklists"), dict) or not isinstance(old.get("originals", {}), dict)):
        raise ValueError(contract.text("library", "invalid_catalog"))
    rows = {}
    fields = {"path", "overview", "focus", "step", "tree", "provenance", "ticket", "author", "updated_by",
              "source_sha256", "additional_sources", "native", "resources"}
    for key, row in old["checklists"].items():
        if not isinstance(row, dict) or set(row) - fields or not {"path", "overview"} <= row.keys():
            raise ValueError(contract.text("library", "invalid_catalog"))
        if row.get("native"):
            if (row["native"] is not True or not row.get("source_sha256")
                    or not isinstance(row.get("resources", {}), dict)
                    or any(not isinstance(x, str) or x not in old.get("originals", {})
                           for x in row.get("resources", {}).values())):
                raise ValueError(contract.text("library", "invalid_catalog"))
        elif not isinstance(row.get("step"), str):
            raise ValueError(contract.text("library", "invalid_catalog"))
        extra = row.get("additional_sources", [])
        if (not isinstance(extra, list) or (extra and not row.get("source_sha256"))
                or any(not isinstance(s, dict) or set(s) != {"provenance", "source_sha256"}
                       or not isinstance(s["provenance"], dict)
                       or not (row.get("native") and s["provenance"] == {}
                               or isinstance(s["provenance"].get("source"), str)
                               and s["provenance"]["source"].strip()) for s in extra)):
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
    return rows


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
    validate_catalog(value)
    result = call(ctx, "store.cas", module=MODULE, path=STORE, expected=old, value=value)
    if not result.get("ok"):
        raise ValueError(contract.text("library", "commit_conflict"))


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
