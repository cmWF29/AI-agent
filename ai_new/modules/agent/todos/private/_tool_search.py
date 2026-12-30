"""Catalog fingerprints and ticket-scoped search records."""

from hive_policy import policy

from . import _context as window
from . import _contract as contract


def canonical(value):
    if isinstance(value, dict):
        return {k: canonical(value[k]) for k in sorted(value)}
    if isinstance(value, list):
        return [canonical(v) for v in value]
    return value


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


def revision(ctx, row):
    if row is None:
        return None
    text = window.call(ctx, "codec.json_encode", value=canonical(row))["text"]
    return window.call(ctx, "codec.digest", text=text, algorithm="sha256")["hex"]


def ranked_entries(rows):
    fields = ("candidate", "rank", "vector_rank", "cosine", "number", "tool", "exact", "path", "revision",
              "overview", "focus", "checklist_id", "request", "status", "task", "query_source")
    return [{k: hit[k] for k in fields if k in hit} for hit in rows]


def record_search(ctx, session, trace, number, invocation):
    if type(number) is not int or number < 1 or f"search/{number}" in session["sources"]:
        raise ValueError(contract.text("search_guidance", "invalid_id"))
    trace.update(search=number, invocation=invocation, project=session["project"],
                 ticket=session["ticket"], session=session["id"])
    kind = trace["ranking_kind"]
    trace["method"] = contract.text("ranking_labels", kind)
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
        shown = ranking[:policy.recall.checklists if trace["collection"] == "checklists" else policy.recall.tools]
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
    for field in ("vector_error", "catalog_error"):
        if field in trace:
            info[field] = contract.text("search_guidance", field, reason=trace[field])
    return info


def inspect_search(ctx, session, number):
    if type(number) is not int or number < 1:
        raise ValueError(contract.text("search_guidance", "search_number"))
    source = session.get("sources", {}).get("search/" + str(number))
    if not source:
        raise ValueError(contract.text("search_guidance", "search_unknown"))
    text = window.resolve(ctx, source)
    trace = window.call(ctx, "codec.json_decode", text=text)["value"]
    if (trace.get("session") != session["id"] or trace.get("project") != session["project"]
            or trace.get("ticket") != session["ticket"] or trace.get("search") != number):
        raise ValueError(contract.text("search_guidance", "search_scope"))
    return dict(trace, digest=source["digest"])


def eligible(session):
    return {**session["catalog"], **session.get("controls", {})}
