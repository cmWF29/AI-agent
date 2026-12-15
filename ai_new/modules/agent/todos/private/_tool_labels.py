"""Keep model-authored tool questions separate from executable definitions."""
import re

from . import _retrieval as retrieval
from . import _scheduler as scheduler
from ._pure import check_library_text


STORE = dict(module="agent/todos", path="tool-labels.yaml")


def register(ctx):
    if ctx.tools.has("tool_labels"):
        return
    ctx.tools.register("tool_labels",
        "Use show to see a tool's full description and parameters. Maintain reusable labels and a Todo tree of "
        "questions. This edits the index only. It does not invoke the tools being studied.",
        [{"name": "action", "type": "string", "required": True,
          "desc": "pending lists unindexed tools. show reads one. save replaces its routes. "
                  "open lists a prefix. find searches the index. remove drops a tool's routes."},
         {"name": "name", "type": "string", "desc": "Exact registered tool name for show, save or remove."},
         {"name": "labels", "type": "list", "items": {"type": "string"},
          "desc": "Independent single-label routes. Use labels, path, paths or any combination."},
         {"name": "path", "type": "list", "items": {"type": "string"},
          "desc": "Prefix to open, or one route of self-questions to save."},
         {"name": "paths", "type": "list", "items": {"type": "array", "items": {"type": "string"}},
          "desc": "Independent label paths. Open a path to browse the tool index."},
         {"name": "query", "type": "string", "desc": "Intent to recall for find."}],
        operate, module="todos", builtin=True)


def signature(ctx, tool):
    spec = {k: tool.get(k) for k in ("name", "module", "desc", "params")}
    text = ctx.api.call("codec.json_encode", {"value": scheduler.canonical(spec)}, caller=None)["text"]
    return ctx.api.call("codec.digest", {"text": text}, caller=None)["hex"]


def read(ctx):
    row = ctx.api.call("store.read", STORE, caller=None)
    if row.get("ok") is False or row.get("bad"):
        raise ValueError("Cannot read the tool label index: " + str(row.get("code")))
    return row.get("value")


def active(ctx, tools, stored):
    rows = (stored or {}).get("tools", {})
    return {t["name"]: rows[t["name"]] for t in tools
            if t["name"] in rows and rows[t["name"]]["signature"] == signature(ctx, t)}


def ranked(query, rows):
    documents = [(name, " ".join([name, *row["labels"]]), [name, *row["labels"]])
                 for name, row in rows.items()]
    hits = retrieval.ranked(query, documents)
    if not retrieval.terms(query):
        for name, _, triggers in sorted(documents):
            found = [t for t in triggers if re.search(r"(?<!\w)" + re.escape(t) + r"(?!\w)", query, re.I)]
            if found:
                hits.append(dict(id=name, score=4.0, terms=[], triggers=found))
    return [dict(hit, labels=rows[hit["id"]]["labels"], path=rows[hit["id"]]["path"]) for hit in hits]


def recall(ctx, tools, query, node=None):
    if not tools or not query:
        return []
    rows = active(ctx, tools, read(ctx))
    hits = ranked(query, rows)
    if hits and node is not None:
        node.setdefault("tool_recall", []).append(dict(attempt=node.get("attempts"), hits=hits))
    return hits


def prioritize(tools, hits):
    if not hits:
        return tools
    by_name = {t["name"]: t for t in tools}
    result = []
    for hit in hits:
        tool = by_name.pop(hit["id"])
        hint = " / ".join(hit["path"])
        result.append(dict(tool, desc=(tool.get("desc") or "") + " Recalled labels: "
                           + ", ".join(hit["labels"]) + ". Selection questions: " + hint))
    return result + list(by_name.values())


def recall_session(ctx, payload):
    messages = payload.get("messages") or []
    query = next((m.get("content") for m in reversed(messages) if m.get("role") == "user"), "")
    tools = payload.get("tools") or []
    hits = recall(ctx, tools, query)
    return dict(items=prioritize(tools, hits), hits=hits)


def strings(values):
    if not isinstance(values, list) or not all(isinstance(s, str) and s.strip() for s in values):
        raise ValueError("Use a list of nonblank strings.")
    return [s.strip() for s in values]


def routes(row):
    paths = list(row.get("paths", []))
    if row.get("path"):
        paths.append(row["path"])
    for label in row["labels"]:
        paths.append([label])
    return paths


def children(rows, prefix):
    branches, leaves = {}, []
    for name, row in rows.items():
        for path in routes(row):
            if path[:len(prefix)] != prefix:
                continue
            if len(path) == len(prefix):
                if name not in leaves:
                    leaves.append(name)
            else:
                label = path[len(prefix)]
                branches[label] = branches.get(label, 0) + 1
    return dict(ok=True, path=prefix, children=branches, tools=leaves)


def disclose(ctx, tools, cursor):
    catalog = {t["name"]: t for t in tools}
    rows = active(ctx, tools, read(ctx))
    choices, moves = [], {}

    def add(title, **move):
        key = str(len(choices) + 1)
        choices.append(dict(choice=key, text=title))
        moves[key] = move

    def leaf(name):
        tool = catalog[name]
        add(name + " — " + (tool.get("desc") or ""), selected=name, signature=signature(ctx, tool))

    if "pending" in cursor:
        missing = sorted(name for name in catalog if name not in rows)
        start = cursor["pending"]
        width = cursor.get("width")
        if width is None:
            budget = ctx.api.call("config.get", {"key": "sessions.context.tool_output_chars"}, caller=None)["value"]
            width, used = 0, 0
            for name in missing[start:]:
                used += len(name) + len(catalog[name].get("desc") or "")
                if width and budget and used > budget:
                    break
                width += 1
            width = max(width, 1)
        for name in missing[start:start + width]:
            leaf(name)
        if start + width < len(missing):
            add("Next", cursor=dict(pending=start + width, width=width))
        if start:
            add("Previous", cursor=dict(pending=max(0, start - width), width=width))
        add("Root", cursor={})
        return choices, moves
    for path in cursor.get("paths", [cursor.get("path", [])]):
        level = children(rows, path)
        for label in level["children"]:
            route = path + [label]
            add(" / ".join(route), open_path=route)
        for name in level["tools"]:
            leaf(name)
        if path:
            add("Back from " + " / ".join(path), cursor=dict(path=path[:-1]))
        elif len(rows) < len(catalog):
            add("Unindexed tools", cursor=dict(pending=0))
    if cursor and "pending" not in cursor:
        add("Root", cursor={})
    return choices, moves


def current_leaf(ctx, tools, action):
    tool = next((t for t in tools if t["name"] == action["tool"]), None)
    if not tool or signature(ctx, tool) != action.get("signature"):
        return None
    return tool


def update(ctx, old, name, entry):
    previous = (old or {}).get("tools", {}).get(name)
    while True:
        rows = dict((old or {}).get("tools", {}))
        if rows.get(name) != previous:
            return dict(ok=False, code="conflict", error="Read the changed tool with show before revising it.")
        if entry is None:
            rows.pop(name, None)
        else:
            rows[name] = entry
        result = ctx.api.call("store.cas", dict(STORE, expected=old, value=dict(tools=rows)), caller=None)
        if not result.get("conflict"):
            if not result.get("ok"):
                return dict(ok=False, code=result.get("code"), error="Tool label update failed.")
            return dict(ok=True, name=name, changed=entry != previous)
        old = result["current"]


def operate(ctx, args, session=None):
    session = session or {}
    items = ctx.api.call("tools.pick", dict(project=session.get("project")), caller=None)["items"]
    if "catalog" in session:
        items = [session["catalog"][item["name"]] for item in items if item["name"] in session["catalog"]]
    catalog = {t["name"]: t for t in items}
    action, name = args.get("action"), args.get("name")
    try:
        old = read(ctx)
        if action in ("pending", "open", "find"):
            rows = active(ctx, items, old)
            if action == "pending":
                return dict(ok=True, total=len(items), learned=len(rows),
                            pending=[key for key in catalog if key not in rows])
            if action == "open":
                return children(rows, strings(args.get("path", [])))
            return dict(ok=True, hits=ranked(strings([args.get("query")])[0], rows))
        missing = [key for key in ("action", "name") if not args.get(key)]
        if missing:
            raise ValueError("Supply action and the registered tool name.")
        if not isinstance(name, str) or name not in catalog:
            raise ValueError("Unknown or unavailable name " + str(name) + ". Check the current project catalog.")
        tool = catalog[name]
        if action == "show":
            return dict(ok=True, tool=tool, learned=active(ctx, [tool], old).get(name))
        if action == "remove":
            return update(ctx, old, name, None)
        if action != "save":
            raise ValueError("Choose pending, show, save, open, find or remove.")
        labels = strings(args.get("labels", []))
        path = strings(args.get("path", []))
        paths = args.get("paths", [])
        if not isinstance(paths, list):
            raise ValueError("Supply a list of label paths.")
        paths = [strings(route) for route in paths]
        if not (labels or path or paths) or any(not route for route in paths):
            raise ValueError("Supply at least one nonempty route in labels, path or paths.")
        for field, value in (("labels", labels), ("path", path), ("paths", paths)):
            check_library_text(field, value)
        entry = dict(signature=signature(ctx, tool), labels=list(dict.fromkeys(labels)), path=path, paths=paths,
                     ticket=session.get("ticket"))
        return update(ctx, old, name, entry)
    except ValueError as exc:
        return dict(ok=False, code="tool_labels", error=str(exc))
