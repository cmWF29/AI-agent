"""Index tools by their model-authored label paths."""

from . import _context as window
from ._pure import check_library_text


def canonical(value):
    if isinstance(value, dict):
        return {k: canonical(value[k]) for k in sorted(value)}
    if isinstance(value, list):
        return [canonical(v) for v in value]
    return value


STORE = dict(module="agent/todos", path="tool-labels.yaml")


def register(ctx):
    if ctx.tools.has("tool_labels"):
        return
    ctx.tools.register("tool_labels",
        "Inspect tool signatures and shared label routes with show. Pending includes stale routes. "
        "Save replaces routes. Use revision from show for edits or removal. Find matches an exact name, label or path on active routes. "
        "Inspect a search by number. Evaluate explicitly shares its query, candidate and assessment within "
        "the project. Reviews lists those judgments. Revise appends a correction. No target tool runs.",
        [{"name": "action", "type": "string", "required": True,
          "variants": {"pending": {}, "show": dict(required=["name"]), "remove": dict(required=["name", "revision"]),
                       "open": dict(optional=["path"]), "find": dict(required=["query"]),
                       "inspect": dict(required=["search"]),
                       "evaluate": dict(required=["search", "candidate", "assessment"]),
                       "reviews": dict(optional=["candidate", "review"]),
                       "revise": dict(required=["review", "version", "assessment"]),
                       "save": dict(required=["name"], optional=["labels", "path", "paths", "revision"])}},
         dict(name="search", type="integer", desc="Search number from a result in this ticket."),
         dict(name="candidate", type="string", desc="Exact candidate from that search or a filter for reviews."),
         dict(name="assessment", type="string", desc="Your judgment and its basis. No automatic change to rankings."),
         dict(name="review", type="string", desc="Project review ID for history or correction."),
         dict(name="version", type="integer", desc="Current review version to revise."),
         dict(name="revision", type="string", desc="Current route revision from show. Omit when adding new routes."),
         {"name": "name", "type": "string", "desc": "Exact registered tool name for show, save or remove."},
         {"name": "labels", "type": "list", "items": {"type": "string"},
          "desc": "Independent single-label routes. Use labels, path, paths or any combination."},
         {"name": "path", "type": "list", "items": {"type": "string"},
          "desc": "Prefix to open, or one label path to save."},
         {"name": "paths", "type": "list", "items": {"type": "array", "items": {"type": "string"}},
          "desc": "Independent label paths. Open a path to browse the tool index."},
         {"name": "query", "type": "string", "desc": "Intent to recall for find."}],
        operate, module="todos", builtin=True)


def signature(ctx, tool):
    spec = {k: tool.get(k) for k in ("name", "module", "desc", "params")}
    if tool.get("result_reader"):
        spec["result_reader"] = tool["result_reader"]
    if "binding" in tool:
        spec["binding"] = tool["binding"]
    text = ctx.api.call("codec.json_encode", {"value": canonical(spec)}, caller=None)["text"]
    return ctx.api.call("codec.digest", {"text": text}, caller=None)["hex"]


def read(ctx):
    row = ctx.api.call("store.read", STORE, caller=None)
    if row.get("ok") is False or row.get("bad"):
        raise ValueError("Cannot read the tool label index: " + str(row.get("code")))
    return row.get("value")


def index_key(tool):
    if "binding" in tool:
        return "project/" + tool["binding"]["project"] + "/" + tool["name"]
    return tool["name"]


def active(ctx, tools, stored):
    rows = (stored or {}).get("tools", {})
    return {t["name"]: rows[key] for t in tools if (key := index_key(t)) in rows
            and isinstance(rows[key], dict) and rows[key].get("signature") == signature(ctx, t)}


def search_labels(row):
    return list(dict.fromkeys(label for path in routes(row) for label in path))


def ranked(query, rows):
    hits = []
    for name, row in sorted(rows.items()):
        aliases = [name, *search_labels(row), *(" / ".join(path) for path in routes(row))]
        if query.strip() in aliases:
            hits.append(dict(id=name, labels=row.get("labels", []), path=row.get("path", []),
                             paths=row.get("paths", [])))
    return hits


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
        hint = ", ".join(" / ".join(path) for path in hit.get("paths", []) + [hit["path"]] if path)
        result.append(dict(tool, desc=(tool.get("desc") or "") + " Recalled labels: "
                           + ", ".join(hit["labels"]) + ". Label path: " + hint))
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
    for label in row.get("labels", []):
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
        key = move.get("selected", title)
        if key in moves and moves[key] == move:
            return
        kind = "tool" if "selected" in move else "branch" if "open_path" in move else "control"
        while key in moves:
            key = kind + "/" + key
        choices.append(dict(choice=key, kind=kind, text=title))
        moves[key] = move

    def leaf(name, **route):
        tool = catalog[name]
        add(name + " — " + (tool.get("desc") or ""), selected=name, signature=signature(ctx, tool), **route)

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
            child = children(rows, route) if label in rows else None
            if child and not child["children"] and child["tools"] == [label]:
                leaf(label, browse_path=route)
            else:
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


def revision(ctx, row):
    if row is None:
        return None
    text = window.call(ctx, "codec.json_encode", value=canonical(row))["text"]
    return window.call(ctx, "codec.digest", text=text, algorithm="sha256")["hex"]


def coverage(ctx, catalog, stored):
    active_names = active(ctx, catalog.values(), stored)
    rows = (stored or {}).get("tools", {})
    pending = [k for k in catalog if k not in active_names]
    stale = [k for k in pending if index_key(catalog[k]) in rows]
    return dict(total=len(catalog), learned=len(active_names), pending=pending, stale=stale)


def record_search(ctx, session, trace, number, invocation):
    if type(number) is not int or number < 1 or f"search/{number}" in session["sources"]:
        raise ValueError("Search IDs must be unused positive numbers. No ranking was overwritten.")
    trace.update(search=number, invocation=invocation, project=session["project"],
                 ticket=session["ticket"], session=session["id"])
    key = "search/" + str(number)
    session["sources"][key] = window.archive(ctx, window.call(ctx, "codec.json_encode", value=trace)["text"])
    session["search_source"] = key
    fields = ("candidate", "rank", "vector_rank", "cosine", "number", "tool", "exact", "path", "revision", "overview", "checklist_id",
              "request", "status", "task", "matched_label", "matched_centroid", "query_source")
    ranking = trace["ranking"]
    shown = ranking if trace["collection"] == "routes" else ranking[:3]
    info = dict(search=number, collection=trace["collection"], population=trace["population"],
                method=trace["method"], ranked=len(ranking), more_ranked=len(ranking) > len(shown),
                matches=[{k: hit[k] for k in fields if k in hit} for hit in shown])
    if trace["collection"] == "practices":
        info["matches"] = [window.candidate(ctx, hit, trace) for hit in shown]
    if shown and trace["collection"] in ("practices", "checklists", "tools"):
        info["guidance"] = window.search_guidance(trace["collection"], trace["method"])
    elif not shown:
        info["guidance"] = {
            "practices": "This search returned no passage. Check diagnostics, query, view, before and tool. "
                         "Memory covers only this ticket's model inputs and outputs. Use archive for a known practice number.",
            "tools": "No operation was selected or run. Use means with collection=tools and query=* to inspect available names.",
            "checklists": "No method was selected. If checklist is available, open path=[] to browse the library.",
            "routes": "No exact active route matched. Inspect pending routes or search by capability using means.",
        }.get(trace["collection"], "Check the search scope and any diagnostics.")
    if "context" in session["catalog"]:
        info["source"] = key
        if info["more_ranked"]:
            info["next"] = window.match_call(key, len(shown) + 1)
            info["read"] = "Use next in todo.tools to inspect another rank without rerunning the search."
    elif info["more_ranked"] and "tool_labels" in session["catalog"] and type(number) is int:
        info["read"] = (f"Use tool_labels in Todo tools with action='inspect' and search={number} for the full ranking. "
                        "If unavailable, find tool_labels with means.")
    for field in ("vector_error", "catalog_error", "label_error"):
        if field in trace:
            info[field] = {"vector_error": f"Vector search failed: {trace[field]} Missing matches do not establish absence. Check the local index and embedding service or read by identifier.",
                           "catalog_error": "Check the saved checklist library.",
                           "label_error": "Searching without tool routes. Check the label index."}[field]
    return info


def inspect_search(ctx, session, number):
    if type(number) is not int or number < 1:
        raise ValueError("Use a positive search number from a search result.")
    source = session.get("sources", {}).get("search/" + str(number))
    if not source:
        raise ValueError("No record for this search. Use a search number in this ticket.")
    text = window.resolve(ctx, source)
    trace = window.call(ctx, "codec.json_decode", text=text)["value"]
    if (trace.get("session") != session["id"] or trace.get("project") != session["project"]
            or trace.get("ticket") != session["ticket"] or trace.get("search") != number):
        raise ValueError("The saved search belongs to another scope.")
    return dict(trace, digest=source["digest"])


def reviews(ctx, session, args):
    project = session.get("project")
    if not project or not session.get("ticket") or not session.get("practice_id"):
        raise ValueError("Open a project ticket to review a recall.")
    store = dict(module="agent/todos", path="reviews/" + revision(ctx, project) + ".yaml")
    data = window.call(ctx, "store.read", **store)
    if data.get("bad"):
        raise ValueError("Cannot read recall reviews for this project. Nothing changed.")
    old = data.get("value")
    rows = dict(old or {})
    action, candidate = args["action"], args.get("candidate")
    key = args.get("review")
    if action == "reviews":
        if "review" in args and "candidate" in args:
            raise ValueError("Use review for one history or candidate to filter the list.")
        if "review" in args:
            if not isinstance(key, str) or key not in rows:
                raise ValueError("Unknown project review. Use reviews without a review ID.")
            return dict(ok=True, review=key, version=len(rows[key]["history"]), **rows[key])
        return dict(ok=True, reviews=[dict(review=k, version=len(row["history"]), latest=row["history"][-1],
                                           origin=row["origin"])
                                      for k, row in rows.items() if candidate is None or row["origin"]["candidate"] == candidate])
    assessment = args.get("assessment")
    if not isinstance(assessment, str) or not assessment.strip():
        raise ValueError("Supply the assessment and its basis as nonblank text.")
    if action == "evaluate":
        trace = inspect_search(ctx, session, args.get("search"))
        hit = next((h for h in trace["ranking"] if h["candidate"] == candidate), None)
        if not hit:
            raise ValueError("Use an exact candidate from inspect for this search. No evaluation saved.")
        key = revision(ctx, [trace["digest"], candidate])
        if key in rows:
            raise ValueError(f"Already evaluated. Read reviews with review={key} and revise its latest version.")
        origin = {k: trace[k] for k in ("project", "ticket", "session", "search", "invocation", "digest",
                                        "collection", "query", "population", "method")}
        origin["selected"] = candidate in trace["selected"]
        if "offered" in trace:
            origin["offered"] = trace["offered"]
        rows[key] = dict(origin=dict(origin, **hit), history=[])
    elif not isinstance(key, str) or key not in rows or type(args.get("version")) is not int or (
            args["version"] != len(rows[key]["history"])):
        raise ValueError("Read reviews for the current project review ID and version before revising.")
    event = dict(ticket=session["ticket"], session=session["id"], practice=session["practice_id"],
                 invocation=session.get("invocation_id"), assessment=assessment, at=window.call(ctx, "clock.now")["ts"])
    history = rows[key]["history"] + [event]
    rows[key] = dict(rows[key], history=history)
    result = ctx.api.call("store.cas", dict(store, expected=old, value=rows), caller=None)
    if not result.get("ok"):
        raise ValueError("The review changed or its write failed. Read reviews before retrying.")
    return dict(ok=True, review=key, version=len(history))


def update(ctx, old, tool, entry, expected):
    name = index_key(tool)
    previous = (old or {}).get("tools", {}).get(name)
    if expected != revision(ctx, previous):
        raise ValueError("Missing or stale route revision. Use show and review the saved paths before editing.")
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
            return dict(ok=True, name=tool["name"], changed=entry != previous, revision=revision(ctx, entry))
        old = result["current"]


def operate(ctx, args, session=None):
    session = session or {}
    if "catalog" in session:
        items = list(session["catalog"].values())
    else:
        items = ctx.api.call("tools.pick", dict(project=session.get("project")), caller=None)["items"]
    catalog = {t["name"]: t for t in items}
    action, name = args.get("action"), args.get("name")
    try:
        if action == "inspect":
            return dict(ok=True, **inspect_search(ctx, session, args.get("search")))
        if action in ("evaluate", "reviews", "revise"):
            return reviews(ctx, session, args)
        if isinstance(name, str) and name in session.get("controls", {}):
            if action == "show":
                return dict(ok=True, kind="control", tool=session["controls"][name], indexable=False)
            raise ValueError("Controls are always offered and do not have editable tool routes.")
        old = read(ctx)
        if action == "pending":
            return dict(ok=True, **coverage(ctx, catalog, old))
        if action in ("open", "find"):
            rows = active(ctx, items, old)
            if action == "open":
                return children(rows, strings(args.get("path", [])))
            query = strings([args.get("query")])[0]
            hits = ranked(query, rows)
            out = dict(ok=True, hits=hits)
            if session.get("practice_id") and session.get("invocation_id"):
                ranking = [dict(candidate=hit["id"], rank=i, exact=True,
                                paths=routes(rows[hit["id"]]), signature=rows[hit["id"]]["signature"])
                           for i, hit in enumerate(hits, 1)]
                trace = dict(collection="routes", query=query, population=len(rows), ranking=ranking,
                             selected=[h["id"] for h in hits], method="Exact active name, label or path.")
                out.update(record_search(ctx, session, trace, session.get("search_id", session["practice_id"]), session["invocation_id"]))
            return out
        missing = [key for key in ("action", "name") if not args.get(key)]
        if missing:
            raise ValueError("Supply action and the registered tool name.")
        if not isinstance(name, str) or name not in catalog:
            raise ValueError("Unknown or unavailable name " + str(name) + ". Check the current project catalog.")
        tool = catalog[name]
        if action == "show":
            prior = (old or {}).get("tools", {}).get(index_key(tool))
            current = active(ctx, [tool], old).get(name)
            return dict(ok=True, tool=tool, learned=current, stale=prior if current is None else None,
                        revision=revision(ctx, prior), signature=signature(ctx, tool))
        if action == "remove":
            return update(ctx, old, tool, None, args.get("revision"))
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
        return update(ctx, old, tool, entry, args.get("revision"))
    except ValueError as exc:
        return dict(ok=False, code="tool_labels", error=str(exc))
