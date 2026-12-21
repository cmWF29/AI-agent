import asyncio
from contextlib import contextmanager
from contextvars import ContextVar
import math
import re

from . import _context as window
from . import _contract as contract
from . import _content as content
from . import _dialogue as dialogue
from . import _format
from ._schema import synopsis
from . import _graph as graph
from . import _label_tree as checklists
from . import _tool_labels as labels


_query_tasks = ContextVar("hive_query_tasks", default=None)


@contextmanager
def query_batch():
    token = _query_tasks.set({})
    try:
        yield
    finally:
        _query_tasks.reset(token)


async def shared(key, operation, *args):
    tasks = _query_tasks.get()
    if tasks is None:
        return await operation(*args)
    if key not in tasks:
        tasks[key] = asyncio.create_task(operation(*args))
    return await tasks[key]


def query_text(scope, text):
    return text


def settings(ctx):
    cfg = ctx.cfg.get("todos") or {}
    model = cfg.get("embedding_model")
    if not model:
        return None
    endpoint = cfg.get("embedding_url", "http://127.0.0.1:11434/api/embed")
    match = re.fullmatch(r"http://(?:127\.0\.0\.1|localhost):([0-9]{1,5})/api/embed", endpoint or "")
    if not match or not 1 <= int(match[1]) <= 65535:
        raise graph.Gap("Set todos.embedding_url to a local Ollama /api/embed endpoint.")
    return endpoint, model


def encode(ctx, obj):
    return window.call(ctx, "codec.json_encode", value=obj)["text"]


async def embed(ctx, texts):
    endpoint, model = settings(ctx)
    cfg = ctx.cfg["todos"]
    request = dict(model=model, input=texts, truncate=False)
    if "embedding_context_length" in cfg:
        size = cfg["embedding_context_length"]
        if type(size) is not int or size < 1:
            raise graph.Gap("Set todos.embedding_context_length to a positive token count.")
        request["options"] = dict(num_ctx=size)
    track = getattr(getattr(ctx, "runtime", None), "embedding_call", None)
    if track:
        track(1)
    try:
        reply = await ctx.api.acall("net.request", dict(url=endpoint, method="POST",
            headers={"Content-Type": "application/json"}, timeout=cfg.get("embedding_timeout", 60),
            body=encode(ctx, request)), caller=None)
    finally:
        if track:
            track(-1)
    if not reply.get("ok") or reply.get("status", 200) != 200:
        detail = reply.get("error") or reply.get("text") or "Embedding service unavailable."
        raise graph.Gap(str(detail))
    obj = window.call(ctx, "codec.json_decode", text=reply["text"])["value"]
    vectors = obj.get("embeddings", [])
    if len(vectors) != len(texts):
        raise graph.Gap("Missing embedding rows.")
    return [unit(v) for v in vectors]


def unit(vector):
    if not isinstance(vector, list) or any(type(x) not in (int, float) for x in vector):
        raise graph.Gap("Expected a numeric embedding vector.")
    norm = math.sqrt(sum(x*x for x in vector))
    if not norm or not math.isfinite(norm):
        raise graph.Gap("Invalid embedding vector.")
    return [x/norm for x in vector]


async def fingerprint(ctx):
    """A mutable Ollama tag alone cannot identify a reusable embedding."""
    endpoint, model = settings(ctx)
    reply = await ctx.api.acall("net.request", dict(url=endpoint.rsplit("/", 1)[0] + "/tags",
        method="GET", timeout=ctx.cfg["todos"].get("embedding_timeout", 60)), caller=None)
    if reply.get("ok"):
        rows = window.call(ctx, "codec.json_decode", text=reply["text"])["value"]["models"]
        for row in rows:
            if row.get("name") in (model, model + ":latest") and row.get("digest"):
                return row["digest"]


def length_error(exc):
    return any(s in str(exc).lower() for s in ("context length", "input length", "too long", "token limit"))


async def full_query(ctx, scope, text, trace):
    pending = [text]
    total = None
    sizes = []
    while pending:
        part = pending.pop()
        try:
            text_part = query_text(scope, part)
            vector, = await shared(("embedding", text_part), embed, ctx, [text_part])
        except graph.Gap as exc:
            if len(part) < 2 or not length_error(exc):
                raise
            middle = len(part) // 2
            pending.extend((part[middle:], part[:middle]))
            continue
        if not pending and not sizes:
            return vector
        if total is None:
            total = [0.0] * len(vector)
        if len(vector) != len(total):
            raise graph.Gap("Embedding dimensions changed within a single Todo.")
        sizes.append(len(part))
        for i, value in enumerate(vector):
            total[i] += len(part) * value
    trace["query_segments"] = sizes
    return unit(total)


async def tool_queries(ctx, query, trace):
    length = trace.get("assignment_length", 0)
    if not 0 < length < len(query):
        return [await full_query(ctx, "tools", query, trace)]
    task = query[:length]
    try:
        texts = [query_text("tools", s) for s in (query, task)]
        full, assigned = await shared(("decision", *texts), embed, ctx, texts)
    except graph.Gap as exc:
        if not length_error(exc):
            raise
        full = await full_query(ctx, "tools", query, trace)
        assigned = await full_query(ctx, "tools", task, trace.setdefault("assignment", {}))
    if len(full) != len(assigned):
        raise graph.Gap("Embedding dimensions changed between the Todo and its assignment.")
    trace["query_method"] = "Best cosine across full input and assignment"
    return [full, assigned]


async def vector_queries(ctx, query, scope, trace, journal=None):
    endpoint, model = settings(ctx)
    trace["model"] = model
    async def identify():
        try:
            return await shared("digest", fingerprint, ctx)
        except Exception:
            return None

    async def vectors():
        if scope == "tools" and trace.get("automatic"):
            return await tool_queries(ctx, query, trace)
        if scope == "checklists" and trace.get("assignment_length"):
            # Share the Tools batch, but rank Notes only against the complete frame.
            full, _ = await tool_queries(ctx, query, trace)
            trace["query_method"] = "Full input"
            return [full]
        return [await full_query(ctx, scope, query, trace)]

    digest, targets = await asyncio.gather(identify(), vectors())
    identity = None
    cache = trace["cache"] = dict(model_digest=digest, backend="sqlite-vec", hits=0, indexed=0)
    if digest:
        identity = [scope, endpoint, model, digest, ctx.cfg["todos"].get("embedding_context_length"), journal]
        if not isinstance(scope, str):
            identity.append("practice-content-v3")
    else:
        cache["disabled"] = "Cannot verify the model digest from local Ollama tags."
    collection = scope if isinstance(scope, str) else "memory"
    return targets, ctx.storage.vectors("agent/logs", collection, identity, len(targets[0]))


async def index_documents(ctx, db, documents, cache):
    keys = {k: db.content_key(text) for k, text in documents.items()}
    unique = {v: documents[k] for k, v in keys.items()}
    known = db.known(unique)
    cache["hits"] = sum(v in known for v in keys.values())
    missing = [v for v in unique if v not in known]
    for start in range(0, len(missing), 128):
        new = {}
        for pos in range(start, min(start + 128, len(missing)), 8):
            batch = missing[pos:pos+8]
            rows = await embed(ctx, [unique[v] for v in batch])
            for token, row in zip(batch, rows):
                if len(row) != db.dimensions:
                    raise graph.Gap("Embedding dimensions changed. Check the local model.")
                new[token] = row
        await verify_model(ctx, cache)
        db.update(new)
        cache["indexed"] += len(new)
    return keys


async def verify_model(ctx, cache):
    if cache["model_digest"] and await fingerprint(ctx) != cache["model_digest"]:
        raise graph.Gap("The local embedding model changed during retrieval. Retry the search.")


async def dense_scores(ctx, query, documents, scope, trace, *, groups=None):
    started = contract.now()
    targets, index = await vector_queries(ctx, query, scope, trace)
    embedded = contract.now()
    trace["query_ms"] = round(1000 * (embedded - started))
    with index as db:
        keys = await index_documents(ctx, db, documents, trace["cache"])
        if groups:
            keys.update(db.centroids({k: [keys[a] for a in aliases] for k, aliases in groups.items()}))
        ids = db.known(set(keys.values()))
        selected = set(ids.values())
        scores = db.scores(targets[0], selected)
        if len(targets) == 2:
            assigned = db.scores(targets[1], selected)
            winners = {i for i in selected if assigned[i] > scores[i]}
            trace["assignment_matches"] = [k for k, v in keys.items() if ids[v] in winners]
            scores.update({i: assigned[i] for i in winners})
        trace["index_ms"] = round(1000 * (contract.now() - embedded))
        return {k: scores[ids[v]] for k, v in keys.items()}


async def score_documents(ctx, query, documents, scope, trace):
    texts = {k: v["text"] for k, v in documents.items()}
    routes = {}
    groups = {}
    if scope == "tools":
        for key, doc in documents.items():
            aliases = []
            for i, path in enumerate(doc["origin"].get("paths", [])):
                alias = f"{key}\0{i}"
                texts[alias] = content.join(path)
                routes[alias] = key
                aliases.append(alias)
            if trace.get("automatic") and len(aliases) > 1:
                centroid = f"{key}\0centroid"
                groups[centroid] = aliases
                routes[centroid] = key
    scores = await dense_scores(ctx, query, texts, scope, trace, groups=groups)
    winning_routes = {}
    for alias, key in routes.items():
        value = scores.pop(alias, None)
        if value is not None and value > scores[key]:
            scores[key] = value
            winning_routes[key] = alias
    if "assignment_matches" in trace:
        assigned = set(trace["assignment_matches"])
        trace["assignment_matches"] = sorted(k for k in documents if winning_routes.get(k, k) in assigned)
    if winning_routes:
        trace["matched_labels"] = {k: texts[v] for k, v in winning_routes.items() if v in texts}
        if groups:
            trace["matched_centroids"] = sorted(k for k, v in winning_routes.items() if v in groups)
    return scores


async def ranked(ctx, query, documents, scope, trace):
    exact = query.strip()
    if exact in documents and not trace.get("automatic"):
        names = [exact]
        trace.update(population=len(documents), selected=names, method="Exact ID",
                     ranking=[dict(candidate=exact, rank=1, exact=True, **documents[exact]["origin"])])
        return names
    scores = {}
    if documents:
        try:
            if settings(ctx):
                scores = await score_documents(ctx, query, documents, scope, trace)
            else:
                trace["vector_error"] = "No local embedding model configured."
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            trace["vector_error"] = str(exc) or type(exc).__name__
    names = sorted(scores, key=lambda k: (-scores[k], k))
    if trace.get("collection") == "practices":
        trace["passages"] = len(documents)
    matched = trace.get("matched_labels", {})
    centroids = set(trace.get("matched_centroids", []))
    from_task = set(trace.get("assignment_matches", []))
    trace.update(population=len(documents), selected=names[:3], method="Cosine similarity",
                 ranking=[dict(candidate=k, rank=i, vector_rank=i, cosine=round(scores[k], 6),
                               **({"matched_label": matched[k]} if k in matched else {}),
                               **({"matched_centroid": True} if k in centroids else {}),
                               **({"query_source": "assignment" if k in from_task else "full_input"}
                                  if trace.get("query_method") else {}),
                               **documents[k]["origin"]) for i, k in enumerate(names, 1)])
    return names


def tool_document(ctx, tool, row):
    name = tool["name"]
    routes = labels.routes(row)
    paths = [content.join(p) for p in routes]
    actions = [action for p in tool.get("params", []) for action in p.get("variants", {})]
    return dict(text=content.join([name, tool.get("desc") or "", *paths, *actions]),
                origin=dict(signature=labels.signature(ctx, tool), paths=routes, description=tool.get("desc", "")))


def checklist_document(row):
    path = content.join(row["path"])
    cue = (row.get("overview") or "").strip().partition("\n")[0].rstrip()
    return path + "\n" + cue if cue else path


async def suggest_tools(ctx, catalog, text, turn, *, assignment=None):
    audit = turn["tool_lookup"] = dict(state="unavailable", source=f"input/{turn['practice_id']}")
    if not set(catalog).difference({"shell"}):
        audit["state"] = "empty_catalog"
        return [], None
    try:
        if not settings(ctx):
            audit["state"] = "disabled"
            return [], None
        lookup = {}
        items = await candidates(ctx, list(catalog.values()), text, lookup, automatic=True, assignment=assignment)
        trace = lookup["retrieval"]
        audit.update(state="matched" if items else "no_match", matches=trace["selected"],
                     population=trace["population"])
        if trace.get("vector_error"):
            audit.update(state="failed", error=trace["vector_error"])
        if trace.get("label_error"):
            audit["label_error"] = trace["label_error"]
        return items, trace
    except Exception as exc:
        audit.update(state="failed", error=str(exc) or type(exc).__name__)
        return [], None


async def select_note(ctx, catalog, rows, todo, audit, source="todo", *, query=None):
    if query is None:
        query = content.todo(todo)
    if todo["input"] and query != todo["input"] and query.startswith(todo["input"]):
        audit["assignment_length"] = len(todo["input"])
    audit.update(source=source, query=query)
    if settings(ctx):
        documents = {k: checklist_document(row) for k, row in rows.items()}
        audit["population"] = len(documents)
        scores = await dense_scores(ctx, query, documents, "checklists", audit)
        ordered = sorted(scores, key=lambda k: (-scores[k], k))[:3]
        return [dict(id=key, method="nearest_label", source=source, cosine=round(scores[key], 6))
                for key in ordered]

    # Offline installations without embeddings retain literal ID and label lookup.
    intent = todo["input"].strip()
    if intent in rows:
        return [dict(id=intent, method="exact_id", source=source)]
    routes = []
    tools = [catalog[name] for name in audit["tools"] if name in catalog]
    if tools:
        active = labels.active(ctx, tools, labels.read(ctx))
        routes = [path for tool in tools for path in labels.routes(active.get(tool["name"], {}))]
    paths = {k: " / ".join(row["path"]) for k, row in rows.items()}
    direct = {k: text for k, text in paths.items()
              if rows[k]["path"] in routes or text.casefold() == intent.casefold()}
    return [dict(id=key, method="label", source=source) for key in sorted(direct)[:3]]


async def label_note(ctx, catalog, args, turn, source="todo", *, query=None):
    audit = turn["note_lookup"] = dict(state="unavailable")
    if "checklist" not in catalog:
        return None
    audit["tools"] = [item["name"] for item in args.get("tools", [])]
    matches = []
    try:
        _, snapshot = checklists.snapshot(ctx)
        rows = {k: row for k, row in snapshot.items() if row.get("overview")}
        audit["state"] = "no_match"
        fixed = contract.text("recall", "pinned_user_method") if source == "user" else None
        if fixed:
            pinned = rows.pop(fixed, None)
            if pinned:
                matches.append(dict(id=fixed, method="pinned", source=source, path=pinned["path"],
                                    revision=checklists.revision(ctx, pinned), overview=pinned["overview"]))
            else:
                audit["missing_pinned"] = fixed
        selected = await select_note(ctx, catalog, rows, args, audit, source, query=query) if rows else []
        for rank, candidate in enumerate(selected, 1):
            row = rows[candidate["id"]]
            matches.append(dict(candidate, rank=rank, path=row["path"], revision=checklists.revision(ctx, row),
                                overview=row["overview"]))
        if matches:
            audit.update(state="selected", matches=matches)
    except Exception as exc:
        audit.update(state="partial" if matches else "failed", matches=matches)
        turn["note_error"] = str(exc) or type(exc).__name__
    return matches or None


async def candidates(ctx, tools, intent, turn, collection="tools", *, automatic=False, assignment=None):
    by_name = {t["name"]: t for t in tools}
    trace = dict(query=intent, collection=collection, automatic=automatic)
    if automatic and assignment and assignment != intent:
        if not intent.startswith(assignment):
            raise graph.Gap(contract.text("candidates", "empty_query"))
        trace["assignment_length"] = len(assignment)
    docs = {}
    if collection == "checklists":
        try:
            if "checklist" not in by_name:
                raise ValueError(contract.text("candidates", "unavailable"))
            _, saved = checklists.snapshot(ctx)
            for key, item in saved.items():
                path = item["path"]
                docs["checklist/" + key] = dict(
                    text=checklist_document(item),
                    origin=dict(path=path, checklist_id=key, revision=checklists.revision(ctx, item),
                                overview=item.get("overview", "")))
        except (ValueError, KeyError, TypeError) as exc:
            trace["catalog_error"] = contract.text("candidates", "invalid_index") + str(exc)
    else:
        try:
            rows = labels.active(ctx, tools, labels.read(ctx))
        except (ValueError, KeyError, TypeError) as exc:
            trace["label_error"] = contract.text("candidates", "unlabelled") + str(exc)
            rows = {}
        docs = {k: tool_document(ctx, t, rows.get(k, {})) for k, t in by_name.items()
                if k != "shell" or (not automatic and intent.strip() == "shell")}
    query = intent
    if collection == "checklists" and "checklist/" + intent.strip() in docs:
        query = "checklist/" + intent.strip()
    ranked_names = await ranked(ctx, query, docs, collection, trace)
    names = ranked_names[:3]
    turn["matched_documents"] = {k: docs[k]["text"] for k in names}
    if collection == "checklists":
        turn["matched_paths"] = [list(p) for p in dict.fromkeys(tuple(docs[k]["origin"]["path"]) for k in names)]
        names = ["checklist"] if "checklist" in by_name else []
    turn["retrieval"] = trace
    for name in list(names):
        if by_name[name].get("module") == "project_command" and "project_tool" in by_name:
            if "project_tool" not in names:
                names.insert(names.index(name) + 1, "project_tool")
            break
    turn["candidates"] = names
    return [by_name[k] for k in names]


def tool_scores(rows):
    scores = [f"{row['rank']}={row['cosine']:.4f}" for row in rows if "cosine" in row]
    return "Tools: " + " ".join(scores) if scores else ""


def call_guide(spec):
    return [*synopsis(spec), *(f"  {p['name']} ({option_type(p)}) {p.get('desc', '')}".rstrip()
                               for p in spec.get("params", []))]


def tool_facts(turn, operations, suggested, trace, structured):
    lookup = turn["tool_lookup"]
    ranks = {row["candidate"]: row["rank"] for row in trace["ranking"][:3]} if suggested else {}
    direct, candidates = [], []
    for spec in operations:
        name = spec["name"]
        if name in suggested:
            rank = ranks.get(name, "Related definition")
            candidates.append(f"{rank} · {name} — {spec.get('desc', '')}")
            candidates.extend(call_guide(spec))
        elif structured and name != "done":
            direct.extend(synopsis(spec))
    flags = dict(signatures=bool(direct), suggestions=bool(candidates),
                 lookup_failed=not candidates and lookup["state"] != "empty_catalog",
                 label_error=bool(lookup.get("label_error")))
    values = dict(names=", ".join(s["name"] for s in operations if s["name"] != "done"),
                  signatures="\n".join(direct), suggestions="\n".join(candidates),
                  lookup_status="disabled" if lookup["state"] == "disabled" else "unavailable")
    return flags, values


def catalog_summary(ctx, session):
    catalog = session["catalog"]
    structured = _format.structured(ctx, window.model_config(ctx, session))
    slots = ["session_recall", "memory", "archive", "means"] + ([] if structured else ["done"])
    summary = dict(controls=["todo"], slots=slots, discoverable=sorted(catalog),
                   direct=[name for name in ("shell", "publish") if name in catalog or name in session["controls"]],
                   manual=contract.text("catalog_summary", "manual"),
                   search=contract.text("catalog_summary", "tools"))
    if structured:
        summary.update(controls=["todos", "following", "done"], response=contract.text("catalog_summary", "submit"))
    if "tool_labels" in catalog:
        summary["tool_labels"] = contract.text("catalog_summary", "labels")
    try:
        summary["routes"] = labels.coverage(ctx, catalog, labels.read(ctx))
    except (KeyError, TypeError, ValueError) as exc:
        summary["label_error"] = str(exc)
    return summary


def controls():
    return contract.section("controls")


def option_type(param):
    kind = param.get("type") or "value"
    if kind in ("list", "array"):
        return "array of " + option_type(param.get("items") or {})
    if kind == "object" and param.get("properties"):
        required = param.get("required", [])
        fields = []
        for key, value in param["properties"].items():
            field = key + ": " + option_type(value)
            fields.append(field if key in required else "[" + field + "]")
        return "object {" + ", ".join(fields) + "}"
    choices = param.get("enum") or param.get("variants")
    return kind + (" " + "|".join(map(str, choices)) if choices else "")


def manual(spec):
    name = spec["name"]
    lines = [name.upper() + "(1)", "NAME", "    " + name, "SYNOPSIS"]
    if name != "todo":
        lines.append(contract.text("manual", "put_call"))
    lines.extend("    " + line for line in synopsis(spec))
    if name in ("todo", "means"):
        lines.extend(["EXAMPLE", contract.text("manual", "example_heading"), "    " + contract.text("manual", "example")])
    lines.extend(["DESCRIPTION", "    " + (spec.get("desc") or contract.text("manual", "missing_description")), "OPTIONS"])
    if not spec.get("params"):
        lines.append(contract.text("manual", "empty_arguments"))
    for param in spec.get("params", []):
        desc = param.get("desc") or (contract.text("manual", "variants") if param.get("variants") else "")
        lines.append(("    " + param["name"] + " (" + option_type(param) + ") " + desc).rstrip())
    lines.append("EXIT STATUS")
    if name == "repo_read":
        lines.append(contract.text("manual", "repository"))
    elif name == "shell" or spec.get("module") == "project_command":
        lines.append(contract.text("manual", "process"))
    elif name == "memory":
        lines.append(contract.text("manual", "memory"))
    elif name == "archive":
        lines.append(contract.text("manual", "archive"))
    elif name == "means":
        lines.append(contract.text("manual", "means"))
    elif name == "todo":
        lines.append(contract.section("system")["rules"]["batch"])
    elif name == "done":
        lines.append(contract.text("manual", "done"))
    else:
        lines.append("    " + contract.section("result_use").get(name, contract.text("manual", "generic")))
    lines.extend(["DIAGNOSTICS",
                  contract.text("manual", "rejected")])
    if spec.get("result_reader"):
        lines.extend(["SEE ALSO", "    " + spec["result_reader"] + "(1)"])
    return "\n".join(lines)


def tool_matches(ctx, query, matches, info):
    lines = [contract.text("recall", "discovered")]
    if info.get("method") == "Cosine similarity":
        lines.append(contract.text("tool_matches", "ranking") + contract.section("system")["rules"]["scores"])
    else:
        lines.append(contract.text("tool_matches", "exact"))
    ranked = {hit["candidate"]: hit for hit in info["matches"]}
    for tool in matches:
        name = tool["name"]
        hit = ranked.get(name)
        if hit is None:
            lines.append(contract.text("tool_matches", "available", item_name=name))
            lines.extend(call_guide(tool))
            continue
        score = "" if "cosine" in hit else " · exact ID"
        route = f" via {encode(ctx, hit['matched_label'])}" if "matched_label" in hit else ""
        lines.append(f"Rank {hit['rank']}{score} · {name}{route} — {tool.get('desc', '')}".rstrip(" —"))
        lines.extend(call_guide(tool))
    scores = tool_scores(ranked[t["name"]] for t in matches if t["name"] in ranked)
    if scores:
        lines.extend([contract.text("tool_matches", "scores"), scores])
    if info.get("label_error"):
        lines.append(info["label_error"])
    if info.get("next"):
        lines.append(contract.text("tool_matches", "inspect") + encode(ctx, info["next"]))
    if info.get("read"):
        lines.append(info["read"])
    if info.get("source"):
        lines.append("Search record: " + info["source"])
    return "\n".join(lines)


def result_guidance(operation, value):
    if isinstance(value, str) and not operation.startswith("means."):
        return contract.text("result_guidance", "plain_text")
    if not isinstance(value, dict):
        return ""
    if operation == "archive":
        if value.get("matched") is False:
            return ""
        options = []
        if value.get("next_match_offset") is not None:
            options.append(contract.text("result_guidance", "archive_match"))
        if value.get("next_offset") is not None:
            options.append(contract.text("result_guidance", "archive_next"))
        if value.get("offset", 0) > 0:
            options.append(contract.text("result_guidance", "archive_before"))
        return " ".join(options) or contract.text("result_guidance", "archive_scope")
    if operation == "context.read" and value.get("next_offset") is not None:
        return contract.text("result_guidance", "context_read")
    if operation == "context.match" and value.get("next"):
        return contract.text("result_guidance", "context_match")
    if operation == "context.status":
        return contract.text("result_guidance", "context_status")
    if operation == "checklist.open" and value.get("read_revisions"):
        return (contract.text("result_guidance", "checklist_open"))
    if operation == "checklist.read":
        guidance = contract.text("result_guidance", "checklist_read")
        if "{X}" in value.get("text", ""):
            guidance += contract.text("result_guidance", "checklist_subject")
        if value.get("next"):
            guidance += contract.text("result_guidance", "checklist_next")
        return guidance
    if operation in ("artifact_read", "ticket_read_doc"):
        data = value["result"] if isinstance(value.get("result"), dict) else value
        if data.get("exists") is False:
            return contract.text("result_guidance", "missing_path")
        if data.get("has_more"):
            return contract.text("result_guidance", "artifact_read")
        if data.get("truncated"):
            return contract.text("result_guidance", "content")
    if operation == "repo_read" and value.get("matched") is False:
        return contract.text("result_guidance", "search_absence")
    if operation in ("shell", "repo_read") or ("out" in value and "err" in value and "code" in value):
        cut = _cut_output(value)
        if cut:
            return cut
        return contract.text("result_guidance", "process_success")
    if operation == "session_recall":
        if value.get("turns"):
            return contract.text("result_guidance", "selected_turns")
        if value.get("user_leads") and not value.get("matches"):
            return contract.text("result_guidance", "transcript_related")
        if not value.get("matches"):
            return contract.text("result_guidance", "transcript_empty")
        return contract.text("result_guidance", "transcript_next") if value.get("next_start") else contract.text("result_guidance", "transcript_end")
    return contract.section("result_use").get(operation.partition(".")[0], "")


def _cut_output(value):
    counts = value.get("dropped_chars")
    lost = isinstance(counts, dict) and any(type(n) is int and n > 0 for n in counts.values())
    if lost or value.get("truncated"):
        return contract.text("cut_output", "truncated")
    return ""


def _failure_guidance(name, spec, value):
    if value.get("failed") or value.get("applied"):
        return contract.text("failure_guidance", "partial")
    if name in ("shell", "repo_read") or (spec or {}).get("module") == "project_command":
        if value.get("killed"):
            return contract.text("failure_guidance", "interrupted")
        if value.get("code") in ("spawn_failed", "cwd_outside", "workspace_unavailable"):
            return contract.text("failure_guidance", "host")
        if type(value.get("code")) is int:
            return contract.text("failure_guidance", "exit_code")
    if name in ("project_tool", "tool_labels", "checklist") and value.get("code") == "conflict":
        return contract.text("failure_guidance", "revision")
    return contract.text("failure_guidance", "diagnostic")


def observation(ctx, item, spec, value, ok):
    name = item["name"]
    if (ok and name == "checklist" and item["arguments"].get("action") == "open"
            and isinstance(value, dict) and isinstance(value.get("text"), str)):
        return value["text"]
    if not ok and not isinstance(value, dict):
        value = dict(ok=False, error=value)
    if isinstance(value, str):
        return value
    if ok or not isinstance(value, dict):
        return encode(ctx, value)
    error = value.get("error") or value.get("code") or contract.text("observation", "failed")
    repeated = isinstance(error, str) and any(isinstance(value.get(k), str) and value[k].strip().endswith(error)
                                              for k in ("err", "out"))
    lines = [f"{name}: " + (contract.text("observation", "process_output") if repeated else str(error)),
             _failure_guidance(name, spec, value)]
    if (name in ("shell", "repo_read") or (spec or {}).get("module") == "project_command") and _cut_output(value):
        lines.append(_cut_output(value))
    if spec:
        lines.extend("Usage: " + form for form in synopsis(spec, item["arguments"].get("action")))
        lines.append(contract.text("observation", "manual") + encode(ctx, dict(
            name="means", arguments=dict(collection="manual", query=name))))
    details = {k: v for k, v in value.items() if k != "error"}
    if details:
        lines.append("Receipt\n" + encode(ctx, details))
    return "\n".join(lines)


def record(ctx, turn, messages, schemas, response_format=None):
    request = dict(messages=messages, tools=schemas)
    if response_format:
        request["response_format"] = response_format
    turn["input_ref"] = window.archive(ctx, encode(ctx, request))


def entries(rec, *, include_waiting=False, number=None):
    turns = rec.get("practices", [])
    if type(number) is int and hasattr(turns, "get"):
        turn = turns.get(number)
        turns = [turn, turns.get(turn["request"])] if turn and turn.get("request", number) != number else [turn]
        turns = filter(None, turns)
    return {t["practice_id"]: t for t in turns
            if t.get("input_ref") and t.get("status") != "doing"
            and ("dispatch" not in t or "returned" in t["dispatch"]
                 or (include_waiting and t.get("status") == "waiting"))}


def material(ctx, turn):
    prompt = window.resolve(ctx, turn["input_ref"])
    original = window.call(ctx, "codec.json_decode", text=prompt)["value"]
    output = [{k: m[k] for k in ("role", "content", "tool_calls", "name", "tool_call_id") if k in m}
              for m in turn["messages"]]
    if turn.get("exchange_ref"):
        output = window.call(ctx, "codec.json_decode", text=window.resolve(ctx, turn["exchange_ref"]))["value"]
    elif turn.get("dispatch", {}).get("result"):
        ref = turn["dispatch"]["result"]
        output.append(dict(role="tool", name=turn["tool"], tool_call_id=turn["dispatch"].get("invocation"),
                           content=window.resolve(ctx, ref)))
    if turn.get("dispatch", {}).get("returned"):
        for receipt in turn["dispatch"].get("returns", []):
            output.append(dict(role="tool", name="done", content=window.resolve(ctx, receipt["ref"]),
                               tool_call_id=receipt["invocation"]))
    return dict(number=turn["practice_id"], node=turn["id"], status=turn["status"],
                output=output, error=turn.get("error", ""), input=original)


def render(ctx, rec, turn, view, include_schemas=False):
    if view != "input":
        row = material(ctx, turn)
        if include_schemas:
            key = (turn.get("receipt") or {}).get("source")
            if key and key in rec["sources"] and row["output"] and row["output"][-1]["role"] == "tool":
                row["output"][-1]["content"] = window.resolve(ctx, rec["sources"][key])
        elif view == "exchange" and "window" in turn:
            row["input"]["messages"] = [m for m in row["input"]["messages"] if m["role"] == "user"]
        return transcript(ctx, row, include_schemas, view)
    number = turn["practice_id"]
    sources = rec.get("sources", {})
    kind = turn.get("input_kind")
    keys = (sources.by_message.get(str(number), []) if hasattr(sources, "by_message") else
            [k for k in sources if k.startswith("message/") and k.endswith(f"/{number}")])
    if not keys and f"input/{number}" in sources:
        keys = [f"input/{number}"]
        if kind == "child" and f"evidence/{number}" in sources:
            keys.append(f"evidence/{number}")
    if not keys or not all(k in sources for k in keys):
        return transcript(ctx, material(ctx, turn), view=view)
    return "\n".join(window.resolve(ctx, sources[k]) for k in keys)


def transcript(ctx, row, include_schemas=False, view="exchange"):
    lines = [f"Practice {row['number']} ({row['node']}, {row['status']})"]
    if row["error"] and view != "input":
        lines.append(str(row["error"]))
    for heading, messages in (("Input", row["input"]["messages"]), ("Output", row["output"])):
        if view != "exchange" and view != heading.lower():
            continue
        lines.append(heading)
        for message in messages:
            if view == "input" and message.get("role") == "system":
                continue
            identity = {k: message[k] for k in ("role", "name", "tool_call_id") if k in message}
            lines.append(encode(ctx, identity))
            if message.get("tool_calls"):
                lines.append(encode(ctx, {"tool_calls": message["tool_calls"]}))
            content = message.get("content")
            if not content:
                continue
            if message.get("role") == "tool" and isinstance(content, str):
                obj = ctx.api.call("codec.json_decode", dict(text=content), caller=None).get("value")
                if isinstance(obj, dict) and isinstance(obj.get("out"), str):
                    lines.append(encode(ctx, {k: v for k, v in obj.items() if k != "out"}))
                    content = obj["out"]
            lines.append(content if isinstance(content, str) else encode(ctx, content))
    if include_schemas and view == "exchange":
        lines.extend(["Tool definitions saved for this practice before provider formatting. "
                      "Availability may have changed.", encode(ctx, row["input"].get("response_format") or row["input"]["tools"])])
    return "\n".join(lines)


def passages(text):
    start = 0
    while start < len(text):
        end = min(start + 1800, len(text))
        if end < len(text):
            boundary = text.rfind("\n", start + 900, end)
            if boundary >= 0:
                end = boundary + 1
        yield start, text[start:end]
        if end == len(text):
            break
        start = end - 96


def memory_documents(ctx, rec, turns, view, filters):
    docs = {}
    for turn in turns:
        number = turn["practice_id"]
        if not turn.get("input_ref") or turn.get("status") == "doing":
            continue
        if number >= filters.get("before", number + 1):
            continue
        tool = filters.get("tool")
        if tool and tool != turn.get("tool") and tool not in turn.get("executed", []):
            continue
        for side, parts in window.experience(ctx, rec["id"], turn).items():
            if view not in (side, "exchange"):
                continue
            for part, text in parts.items():
                for offset, fragment, clean in content.evidence(turn, side, part, text, passages):
                    origin = dict(number=number, view=side, part=part, offset=offset,
                                  limit=len(fragment), chars=len(text), status=turn["status"],
                                  operation=turn.get("operation", ""))
                    origin.update(window.passage_source(turn, origin))
                    key = f"practice/{number}/{side}/{part}/{offset}"
                    docs[key] = dict(text=clean, original=fragment, origin=origin)
    return docs


async def sync_memory(ctx, rec, db, cache):
    log = rec["practices"].log
    cursor = db.cursor()
    changes = log.changes("practice", cursor)
    cache.update(revision=log.revision, changed=len(changes))
    docs = memory_documents(ctx, rec, changes.values(), "exchange", {})
    keys = await index_documents(ctx, db, {k: v["text"] for k, v in docs.items()}, cache)
    if cursor == log.revision:
        return
    rows = []
    for key, doc in docs.items():
        origin = doc["origin"]
        owner = origin["number"]
        turn = changes[str(owner)]
        operations = [turn.get("tool"), *turn.get("executed", [])]
        rows.append((key, owner, keys[key], origin["view"], True, operations, origin))
    db.update({}, expected=cursor, revision=log.revision, owners=list(map(int, changes)), passages=rows)


async def search_memory(ctx, rec, args, view, trace):
    scope = [rec["project"], rec["ticket"], rec["id"]]
    query = args["query"]
    turns = rec.get("practices")
    if not hasattr(turns, "log"):
        docs = memory_documents(ctx, rec, turns, view, args)
        await ranked(ctx, query, docs, scope, trace)
        for row in trace["ranking"]:
            row["text"] = docs[row["candidate"]]["original"]
        return
    trace.update(population=0, selected=[], method="Cosine similarity", ranking=[])
    try:
        if not settings(ctx):
            raise graph.Gap("No local embedding model configured.")
        (target,), index = await vector_queries(ctx, query, scope, trace, turns.log.uid)
        trace["journal"] = dict(id=turns.log.uid, revision=turns.log.revision)
        with index as db:
            await sync_memory(ctx, rec, db, trace["cache"])
            count, hits = db.ranking(target, view, args, query.strip(), turns.log.revision)
        trace.update(passages=count, population=len(hits), selected=[row[0] for row in hits[:3]])
        for i, (key, score, origin) in enumerate(hits, 1):
            row = dict(candidate=key, rank=i, **origin)
            if score is None:
                trace.update(method="Exact ID", population=count)
                trace.pop("passages", None)
                row["exact"] = True
            else:
                row.update(vector_rank=i, cosine=round(score, 6))
            trace["ranking"].append(row)
    except Exception as exc:
        trace["vector_error"] = str(exc) or type(exc).__name__


def read_passage(raw, args):
    start = window.number(args, "offset", 0, 0)
    limit = window.number(args, "limit", 1000, 1)
    if start > len(raw):
        raise ValueError(contract.text("read_passage", "offset", value=len(raw)))
    offset = start
    page = dict(chars=len(raw))
    if "keyword" in args:
        term = args["keyword"]
        if not isinstance(term, str) or not term:
            raise ValueError(contract.text("read_passage", "keyword"))
        match = raw.find(term, start)
        page.update(keyword=term, searched_from=start, matched=match >= 0)
        if match < 0:
            return dict(page, text="", offset=start, next_offset=None, next_match_offset=None,
                        observation=contract.text("read_passage", "no_match"))
        offset = max(start, match - max(0, limit - len(term)) // 2)
        following = raw.find(term, match + 1)
        page.update(match_offset=match, next_match_offset=following if following >= 0 else None)
    end = min(len(raw), offset + limit)
    return dict(page, text=raw[offset:end], offset=offset, next_offset=end if end < len(raw) else None)


def prior_user_leads(ctx, rows, trace, start=1):
    """Reuse the same passage scores. Only the first input of a user turn can qualify."""
    by_number = {r["practice"]: r for r in rows[start-1:-1]}
    leads, seen = [], set()
    for hit in trace.get("ranking", []):
        if (hit.get("view") != "input" or "cosine" not in hit
                or hit.get("origin", "user_input") != "user_input"):
            continue
        row = by_number.get(hit["number"])
        if row is None or row["user"] in seen:
            continue
        passage = window.candidate(ctx, hit, trace)
        if passage.get("origin") != "user_input" or not passage.get("text"):
            continue
        seen.add(row["user"])
        leads.append(dict(turn=row["turn"], practice=row["practice"], user=passage["text"],
                          partial=passage["text"] != row["user"], cosine=hit["cosine"]))
        if row["user"] == rows[-1]["user"]:
            leads[-1]["same_as_current"] = True
        if len(leads) == 3:
            break
    return leads


async def conversation_index(ctx, rec, turn, query):
    if turn["input_kind"] not in ("user", "child") or rec.get("meta", {}).get("request_number", 1) <= 1:
        return {}
    rows = dialogue.turns(rec)
    if len(rows) < 2:
        return {}
    trace = dict(collection="practices", session=rec["id"])
    filters = dict(query=query, before=rows[-1]["practice"])
    note = dict(count=len(rows)-1, turns=[])
    try:
        await search_memory(ctx, rec, filters, "input", trace)
        if trace.get("vector_error"):
            note["error"] = trace["vector_error"]
        else:
            for lead in prior_user_leads(ctx, rows, trace):
                note["turns"].append(dict(turn=lead["turn"], cosine=lead["cosine"]))
    except Exception as exc:
        note["error"] = str(exc) or type(exc).__name__
    return note


async def conversation(ctx, rec, args):
    page = dialogue.recall(rec, args)
    if not page.get("query", "").strip() or page["start"] >= page["current_turn"]:
        return page
    rows = dialogue.turns(rec)
    trace = dict(collection="practices", session=rec["id"])
    filters = dict(query=page["query"], before=rows[-1]["practice"])
    try:
        await search_memory(ctx, rec, filters, "input", trace)
        if trace.get("vector_error"):
            page["related_error"] = trace["vector_error"]
            return page
        leads = prior_user_leads(ctx, rows, trace, page["start"])
        exact = {row["turn"] for row in page["matches"]}
        page["user_leads"] = [r for r in leads if r["turn"] not in exact]
    except Exception as exc:
        page["related_error"] = str(exc) or type(exc).__name__
    return page


async def lookup(ctx, rec, args, session, invocation):
    args = dict(args)
    view = args.pop("view", "exchange")
    if view not in ("exchange", "input", "output"):
        raise graph.Gap(contract.text("lookup", "view"))
    extra = sorted(set(args) - {"query", "before", "tool"})
    if extra:
        raise graph.Gap(contract.text("lookup", "unknown_fields") + ", ".join(extra)
                        + contract.text("lookup", "use_archive"))
    if not isinstance(args.get("query"), str) or not args["query"].strip():
        raise graph.Gap(contract.text("lookup", "query"))
    if "before" in args and (type(args["before"]) is not int or args["before"] < 1):
        raise graph.Gap(contract.text("lookup", "before"))
    if "tool" in args and (not isinstance(args["tool"], str) or not args["tool"].strip()):
        raise graph.Gap(contract.text("lookup", "tool"))
    trace = dict(query=args["query"], collection="practices",
                 filters=dict(view=view, **{k: args[k] for k in ("before", "tool") if k in args}))
    await search_memory(ctx, rec, args, view, trace)
    info = labels.record_search(ctx, session, trace, session.get("search_id", session["practice_id"]), invocation)
    info["filters"] = trace["filters"]
    if "meta" in rec and view != "output" and not trace.get("vector_error"):
        try:
            leads = prior_user_leads(ctx, dialogue.turns(rec), trace)
            if leads:
                info["user_leads"] = leads
        except Exception as exc:
            info["related_error"] = str(exc) or type(exc).__name__
    if not trace["population"] and not trace.get("vector_error"):
        info["observation"] = contract.text("lookup", "no_match")
    return info


def archive_scope(rec, turn, view):
    if turn.get("input_kind") != "user" or view == "output":
        return {}
    rows = dialogue.turns(rec)
    number = turn["practice_id"]
    for row in reversed(rows):
        if row["practice"] != number:
            continue
        current = row is rows[-1]
        scope = dict(user_turn=row["turn"], current_turn=len(rows),
                     scope=contract.text("read_archive", "current" if current else "earlier"))
        if current:
            indexed = turn.get("conversation_index", {}).get("turns", [])
            if indexed:
                scope["read_candidates"] = dict(name="session_recall",
                                                arguments=dict(turns=[r["turn"] for r in indexed]))
        return scope
    return {}


def read_archive(ctx, rec, args):
    args = dict(args)
    view = args.pop("view", "input" if "result" in args else "exchange")
    if view not in ("exchange", "input", "output"):
        raise graph.Gap(contract.text("read_archive", "view"))
    if "result" in args and view != "input":
        raise graph.Gap(contract.text("read_archive", "result_source"))
    if set(args) - {"number", "part", "offset", "limit", "result", "keyword"}:
        raise graph.Gap(contract.text("read_archive", "number"))
    key = args.get("number")
    if type(key) is not int or key < 1:
        raise graph.Gap(contract.text("diagnostics", "archive_reference"))
    if "part" in args:
        part = args["part"]
        if "result" in args or view == "exchange" or not isinstance(part, str) or not part:
            raise graph.Gap(contract.text("read_archive", "part"))
        turn = entries(rec, include_waiting=True, number=key).get(key)
        if not turn:
            raise graph.Gap(contract.text("read_archive", "no_exchange", item_key=key))
        fields = window.experience(ctx, rec["id"], turn)[view]
        if part not in fields:
            raise graph.Gap(contract.text("read_archive", "unknown_part", view=view, number=key,
                                              part=encode(ctx, part), value=list(fields)))
        return dict(number=key, view=view, part=part, **archive_scope(rec, turn, view),
                    **read_passage(fields[part], args))
    items = entries(rec, include_waiting=True, number=key)
    active = rec.get("in_flight") or {}
    if view == "input" and type(key) is int and active.get("practice_id") == key and active.get("input_ref"):
        items[key] = active
    if type(key) is int and key not in items:
        if any(frame.get("owner") == key for frame in rec.get("stack", [])):
            raise graph.Gap(contract.text("read_archive", "waiting", item_key=key, item_key1=key))
        raise graph.Gap(contract.text("read_archive", "unknown_number", item_key=key))
    operation = items[key]
    request = operation.get("request", key)
    if view == "input":
        key = request
        if key not in items:
            raise graph.Gap(contract.text("read_archive", "no_output", item_key=key))
    origin = dict(number=key, request=request, previous_in_frame=items[key].get("previous_in_frame"), view=view)
    try:
        if "result" in args:
            slot = window.number(args, "result", 0, 1)
            sources = items[key].get("result_sources", [])
            if slot > len(sources):
                raise ValueError(contract.text("read_archive", "slot", item_key=key, value=len(sources)))
            entry = rec["sources"].get(sources[slot-1])
            if not entry:
                raise ValueError(contract.text("read_archive", "missing_result", slot=slot, item_key=key))
            raw = window.resolve(ctx, entry)
            origin["result"] = slot
        else:
            raw = render(ctx, rec, items[key], view, include_schemas=True)
            origin.update(archive_scope(rec, items[key], view))
        return dict(origin, **read_passage(raw, args))
    except ValueError as exc:
        raise graph.Gap(str(exc)) from exc
