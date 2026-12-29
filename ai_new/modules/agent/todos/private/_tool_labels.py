"""Index tools by their model-authored label paths."""

from hive_policy import policy

from . import _context as window
from . import _contract as contract
from . import _flat
from . import _journal


def canonical(value):
    if isinstance(value, dict):
        return {k: canonical(value[k]) for k in sorted(value)}
    if isinstance(value, list):
        return [canonical(v) for v in value]
    return value


STORE = dict(module="agent/todos", path="tool-labels.yaml")


def signature_data(tool):
    spec = {k: tool.get(k) for k in ("name", "module", "desc", "params")}
    if tool.get("mcp"):
        spec["mcp"] = tool["mcp"]
    if "forms" in tool:
        spec["forms"] = tool["forms"]
    if tool.get("result_reader"):
        spec["result_reader"] = tool["result_reader"]
    if "binding" in tool:
        spec["binding"] = tool["binding"]
    return canonical(spec)


def signature(ctx, tool):
    text = ctx.api.call("codec.json_encode", {"value": signature_data(tool)}, caller=None)["text"]
    return ctx.api.call("codec.digest", {"text": text}, caller=None)["hex"]


def read(ctx):
    row = ctx.api.call("store.read", STORE, caller=None)
    if row.get("ok") is False or row.get("bad"):
        raise ValueError(contract.text("routes", "read", code=row.get("code")))
    return row.get("value")


def route(tool, stored):
    if "binding" in tool:
        return tool.get("route")
    return (stored or {}).get("tools", {}).get(tool["name"])


def route_status(ctx, tools, stored):
    current, stale = {}, {}
    for tool in tools:
        row = route(tool, stored)
        if row is None:
            continue
        recorded = row.get("signature") if isinstance(row, dict) else None
        expected = signature(ctx, tool)
        if recorded == expected:
            current[tool["name"]] = row
        else:
            stale[tool["name"]] = dict(stored=recorded, current=expected)
    return current, stale


def active(ctx, tools, stored):
    return route_status(ctx, tools, stored)[0]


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


def strings(values):
    if not isinstance(values, list) or not all(isinstance(s, str) and s.strip() for s in values):
        raise ValueError(contract.text("routes", "invalid_labels"))
    return [s.strip() for s in values]


def routes(row):
    paths = list(row.get("paths", []))
    if row.get("path"):
        paths.append(row["path"])
    for label in row.get("labels", []):
        paths.append([label])
    return paths


def associations(ctx, catalog, stored, *, project=None):
    """Index complete active paths. Excluded registrations can be named but never granted."""
    specs = dict(catalog)
    if project or (stored or {}).get("tools", {}).keys() - specs.keys():
        for tool in ctx.tools.label_references(project, include_mcp=not _journal.is_private()):
            specs.setdefault(tool["name"], tool)
    index = {}
    for name, row in sorted(active(ctx, specs.values(), stored).items()):
        for path in routes(row):
            if isinstance(path, list) and path and all(isinstance(s, str) and s.strip() for s in path):
                names = index.setdefault(tuple(path), [])
                if name not in names:
                    names.append(name)
    return index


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


def revision(ctx, row):
    if row is None:
        return None
    text = window.call(ctx, "codec.json_encode", value=canonical(row))["text"]
    return window.call(ctx, "codec.digest", text=text, algorithm="sha256")["hex"]


def coverage(ctx, catalog, stored):
    active_names, stale = route_status(ctx, catalog.values(), stored)
    pending = [k for k in catalog if k not in active_names]
    report = dict(total=len(catalog), learned=len(active_names), pending=pending, stale=list(stale))
    if stale:
        report["stale_routes"] = stale
    return report


def ranked_entries(rows):
    fields = ("candidate", "rank", "vector_rank", "cosine", "number", "tool", "exact", "path", "revision",
              "overview", "focus", "checklist_id", "request", "status", "task",
              "matched_label", "matched_centroid", "query_source")
    return [{k: hit[k] for k in fields if k in hit} for hit in rows]


def record_search(ctx, session, trace, number, invocation):
    if type(number) is not int or number < 1 or f"search/{number}" in session["sources"]:
        raise ValueError(contract.text("search_guidance", "invalid_id"))
    trace.update(search=number, invocation=invocation, project=session["project"],
                 ticket=session["ticket"], session=session["id"])
    kind = trace["ranking_kind"]
    trace["method"] = (contract.text("routes", "exact") if trace["collection"] == "routes"
                       else contract.text("ranking_labels", kind))
    key = "search/" + str(number)
    # A saved search is itself readable by the model. Keep provider diagnostics on the turn.
    if "vector_error" in trace:
        trace = dict(trace, vector_error=contract.text("vector_messages", "unavailable"))
    session["sources"][key] = window.archive(ctx, window.call(ctx, "codec.json_encode", value=trace)["text"])
    session["search_source"] = key
    ranking = trace["ranking"]
    if trace["collection"] == "practices":
        shown = ranking if kind == "listing" else ranking[:policy.recall.archive]
    else:
        shown = ranking if trace["collection"] == "routes" else ranking[:policy.recall.checklists if trace["collection"] == "checklists" else policy.recall.tools]
    info = dict(search=number, collection=trace["collection"], population=trace["population"],
                method=trace["method"], ranked=len(ranking), more_ranked=len(ranking) > len(shown),
                matches=ranked_entries(shown))
    if trace["collection"] == "practices":
        record = {}
        info["matches"] = [dict(window.candidate(ctx, hit, trace, record=record), index=index)
                           for index, hit in enumerate(shown, 1)]
    if shown and trace["collection"] in ("practices", "checklists", "tools"):
        info["guidance"] = window.search_guidance(trace["collection"], kind)
    elif not shown:
        key_name = "empty_" + trace["collection"]
        if key_name not in contract.section("search_guidance"):
            key_name = "fallback"
        info["guidance"] = contract.text("search_guidance", key_name)
    if "context" in session["catalog"]:
        info["source"] = key
        if info["more_ranked"]:
            info["next"] = window.match_call(key, len(shown) + 1)
            info["read"] = contract.text("search_guidance", "next_rank", source=key,
                                         total=len(ranking), shown=len(shown))
    elif info["more_ranked"] and "tool_labels" in session["catalog"] and type(number) is int:
        info["read"] = contract.text("search_guidance", "inspect", number=number)
    for field in ("vector_error", "catalog_error", "label_error"):
        if field in trace:
            info[field] = contract.text("search_guidance", field, reason=trace[field])
    return info


def inspect_search(ctx, session, number):
    if type(number) is not int or number < 1:
        raise ValueError(contract.text("routes", "search_number"))
    source = session.get("sources", {}).get("search/" + str(number))
    if not source:
        raise ValueError(contract.text("routes", "search_unknown"))
    text = window.resolve(ctx, source)
    trace = window.call(ctx, "codec.json_decode", text=text)["value"]
    if (trace.get("session") != session["id"] or trace.get("project") != session["project"]
            or trace.get("ticket") != session["ticket"] or trace.get("search") != number):
        raise ValueError(contract.text("routes", "search_scope"))
    return dict(trace, digest=source["digest"])


def review_numbers(rows):
    numbers = {}
    for key, row in rows.items():
        number = row.get("index") if isinstance(row, dict) else None
        if type(number) is not int or number < 1 or number in numbers:
            raise ValueError(contract.text("routes", "review_index"))
        numbers[number] = key
    return numbers


def review_record(row, *, latest=False):
    origin = {k: v for k, v in row["origin"].items() if k not in ("digest", "signature", "revision")}
    result = dict(review=row["index"], version=len(row["history"]), origin=origin)
    result["latest" if latest else "history"] = row["history"][-1] if latest else row["history"]
    return result


def _checked_reviews(old):
    if old is not None and not isinstance(old, dict):
        raise ValueError(contract.text("routes", "review_read"))
    rows = dict(old or {})
    numbers = review_numbers(rows)
    for key, row in rows.items():
        history, origin = row.get("history"), row.get("origin")
        if (not isinstance(key, str) or not isinstance(origin, dict) or "candidate" not in origin
                or not isinstance(history, list) or not history
                or any(not isinstance(event, dict) or not isinstance(event.get("assessment"), str)
                       for event in history)):
            raise ValueError(contract.text("routes", "review_read"))
    return rows, numbers


def reviews(ctx, session, args):
    project = session.get("project")
    if not project or not session.get("ticket") or not session.get("practice_id"):
        raise ValueError(contract.text("routes", "review_ticket"))
    store = dict(module="agent/todos", path="reviews/" + revision(ctx, project) + ".yaml")
    data = window.call(ctx, "store.read", **store)
    if data.get("bad"):
        raise ValueError(contract.text("routes", "review_read"))
    old = data.get("value")
    if old is None and data.get("exists"):
        raise ValueError(contract.text("routes", "review_read"))
    rows, numbers = _checked_reviews(old)
    action, candidate = args["action"], args.get("candidate")
    index = args.get("review")
    key = numbers.get(index) if type(index) is int else None
    if action == "reviews":
        if "review" in args and "candidate" in args:
            raise ValueError(contract.text("routes", "review_filter"))
        if "review" in args:
            if not isinstance(key, str) or key not in rows:
                raise ValueError(contract.text("routes", "review_number"))
            return dict(ok=True, **review_record(rows[key]))
        return dict(ok=True, reviews=[review_record(rows[k], latest=True) for _, k in sorted(numbers.items())
                                      if candidate is None or rows[k]["origin"]["candidate"] == candidate])
    assessment = args.get("assessment")
    if not isinstance(assessment, str) or not assessment.strip():
        raise ValueError(contract.text("routes", "review_fields"))
    if action == "evaluate":
        trace = inspect_search(ctx, session, args.get("search"))
        if trace["collection"] == "practices":
            raise ValueError(contract.text("search_guidance", "private_memory"))
        hit = next((h for h in trace["ranking"] if h["candidate"] == candidate), None)
        if not hit:
            raise ValueError(contract.text("routes", "review_candidate"))
        key = revision(ctx, [trace["digest"], candidate])
        if key in rows:
            raise ValueError(contract.text("routes", "evaluated", review=rows[key]["index"]))
        origin = {k: trace[k] for k in ("project", "ticket", "session", "search", "invocation", "digest",
                                        "collection", "query", "population", "method")}
        origin["selected"] = candidate in trace["selected"]
        if "offered" in trace:
            origin["offered"] = trace["offered"]
        origin = dict(origin, **hit)
    elif not isinstance(key, str) or key not in rows or type(args.get("version")) is not int or (
            args["version"] != len(rows[key]["history"])):
        raise ValueError(contract.text("routes", "review_revision"))
    event = dict(ticket=session["ticket"], session=session["id"], practice=session["practice_id"],
                 invocation=session.get("invocation_id"), assessment=assessment, at=window.call(ctx, "clock.now")["ts"])
    original = rows.get(key)
    for _ in range(policy.nodes.cas_retries):
        if action == "evaluate":
            if key in rows:
                raise ValueError(contract.text("routes", "evaluated", review=rows[key]["index"]))
            rows[key] = dict(origin=origin, history=[], index=max(numbers, default=0) + 1)
        elif numbers.get(index) != key or rows.get(key) != original:
            raise ValueError(contract.text("routes", "review_revision"))
        history = rows[key]["history"] + [event]
        rows[key] = dict(rows[key], history=history)
        result = ctx.api.call("store.cas", dict(store, expected=old, value=rows), caller=None)
        if result.get("ok"):
            return dict(ok=True, review=rows[key]["index"], version=len(history))
        if not result.get("conflict") or not isinstance(result.get("current"), dict):
            break
        old = result["current"]
        rows, numbers = _checked_reviews(old)
    raise ValueError(contract.text("routes", "review_conflict"))


def update_command_route(ctx, tool, previous, entry):
    store = dict(module="agent_common/tools", path="project-commands.yaml")
    project, name = tool["binding"]["project"], tool["name"]
    old = ctx.api.call("store.read", store, caller=None).get("value")
    while True:
        commands = (old or {}).get(project, {})
        current = commands.get(name)
        if not current or current.get("revision") != tool["binding"]["revision"] or current.get("route") != previous:
            return dict(ok=False, code="conflict", error=contract.text("routes", "changed"))
        command = dict(current)
        if entry is None:
            command.pop("route", None)
        else:
            command["route"] = entry
        value = {**old, project: {**commands, name: command}}
        result = ctx.api.call("store.cas", dict(store, expected=old, value=value), caller=None)
        if result.get("ok"):
            return dict(ok=True, name=name, changed=entry != previous, revision=revision(ctx, entry))
        if not result.get("conflict"):
            return dict(ok=False, code=result.get("code"), error=contract.text("routes", "command_failed"))
        old = result["current"]


def route_snapshot(ctx, tool, stored):
    prior = route(tool, stored)
    current = active(ctx, [tool], stored).get(tool["name"])
    return dict(name=tool["name"], revision=revision(ctx, prior), learned=current,
                stale=prior if current is None else None, signature=signature(ctx, tool),
                guidance=(contract.text("routes", "add") if prior is None
                          else contract.text("routes", "replace")))


def update(ctx, old, tool, entry, expected):
    name = tool["name"]
    previous = route(tool, old)
    if expected != revision(ctx, previous):
        return dict(ok=False, code="conflict", error=contract.text("routes", "conflict"),
                    **route_snapshot(ctx, tool, old))
    if "binding" in tool:
        return update_command_route(ctx, tool, previous, entry)
    while True:
        rows = dict((old or {}).get("tools", {}))
        if rows.get(name) != previous:
            return dict(ok=False, code="conflict", error=contract.text("routes", "stale"))
        if entry is None:
            rows.pop(name, None)
        else:
            rows[name] = entry
        result = ctx.api.call("store.cas", dict(STORE, expected=old, value=dict(tools=rows)), caller=None)
        if not result.get("conflict"):
            if not result.get("ok"):
                return dict(ok=False, code=result.get("code"), error=contract.text("routes", "update_failed"))
            return dict(ok=True, name=tool["name"], changed=entry != previous, revision=revision(ctx, entry))
        old = result["current"]


def eligible(session):
    return {**session["catalog"], **session.get("controls", {})}


def operate(ctx, args, session=None):
    session = session or {}
    if "catalog" in session:
        items = list(eligible(session).values())
    else:
        items = ctx.api.call("tools.pick", dict(project=session.get("project")), caller=None)["items"]
    catalog = {t["name"]: t for t in items}
    action, name = args.get("action"), args.get("name")
    try:
        if action == "inspect":
            trace = inspect_search(ctx, session, args.get("search"))
            if trace["collection"] == "practices":
                fields = ("rank", "number", "origin", "view", "part", "status", "observed_at")
                if args.get("full"):
                    fields += ("offset", "limit", "chars", "cosine", "exact", "vector_rank")
                matches = [dict({k: hit[k] for k in fields if k in hit}, index=hit["rank"])
                           for hit in trace["ranking"]]
                return dict(ok=True, search=trace["search"], query=trace.get("query", ""),
                            collection=trace["collection"], ranking=matches, method=trace["method"],
                            read=contract.text("search_guidance", "memory_index", search=trace["search"]))
            if trace["collection"] == "tools" and not args.get("full"):
                return dict(ok=True, search=trace["search"], query=trace.get("query", ""),
                            collection=trace["collection"], ranking=ranked_entries(trace["ranking"]),
                            method=trace["method"])
            keys = ("search", "query", "collection", "ranking", "ranked", "project", "session", "ticket", "digest")
            result = {key: trace.pop(key) for key in keys if key in trace}
            return dict(ok=True, **result, details=trace)
        if action in ("evaluate", "reviews", "revise"):
            return reviews(ctx, session, args)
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
                             selected=[h["id"] for h in hits], ranking_kind="exact")
                out.update(record_search(ctx, session, trace, session.get("search_id", session["practice_id"]), session["invocation_id"]))
            return out
        missing = [key for key in ("action", "name") if not args.get(key)]
        if missing:
            raise ValueError(contract.text("routes", "required"))
        if not isinstance(name, str) or name not in catalog:
            return dict(ok=False, code="tool_labels", tools=sorted(catalog),
                        error=contract.text("routes", "unknown", name=name))
        tool = catalog[name]
        if action == "show":
            snapshot = route_snapshot(ctx, tool, old)
            if args.get("full"):
                snapshot["tool"] = (dict(tool, params=_flat.catalog_params(tool),
                                         input_schema=_flat.parameters(tool["input_schema"]))
                                    if tool.get("mcp") else tool)
            return dict(ok=True, **snapshot)
        if action == "remove":
            return update(ctx, old, tool, None, args.get("revision"))
        if action != "save":
            raise ValueError(contract.text("routes", "action"))
        labels = strings(args.get("labels", []))
        path = strings(args.get("path", []))
        if "paths" in args:
            raise ValueError(contract.text("flat", "routes"))
        paths = [strings(route) for route in _flat.routes(args)]
        if not (labels or path or paths) or any(not route for route in paths):
            raise ValueError(contract.text("routes", "missing"))
        entry = dict(signature=signature(ctx, tool), labels=list(dict.fromkeys(labels)), path=path, paths=paths,
                     ticket=session.get("ticket"))
        return update(ctx, old, tool, entry, args.get("revision"))
    except ValueError as exc:
        return dict(ok=False, code="tool_labels", error=str(exc))
