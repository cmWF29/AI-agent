
from hive_policy import policy, tool_parameters
import asyncio
from contextlib import contextmanager
from contextvars import ContextVar
import math
import re

from . import _context as window
from ._context import encode
from . import _contract as contract
from . import _journal
from . import _content as content
from . import _dialogue as dialogue
from . import _summary
from . import _rerank
from ._schema import actions, description, operation_available, operation_choices, synopsis
from . import _graph as graph
from . import _label_tree as checklists
from . import _tool_labels as labels


QUERY_TIMINGS = ("query_ms", "index_ms", "embedding_ms", "inventory_ms")
_query_tasks = ContextVar("hive_query_tasks", default=None)
_assignment = ContextVar("hive_assignment", default=None)
_run_queries = ContextVar("hive_run_queries", default=None)
_selector_think = ContextVar("hive_selector_think", default=None)


@contextmanager
def branch_queries(selector_think):
    """A private checkpoint owns its selector setting and cannot borrow a live lease."""
    lease = _run_queries.set(None)
    option = _selector_think.set(selector_think)
    try:
        yield
    finally:
        _selector_think.reset(option)
        _run_queries.reset(lease)


@contextmanager
def run_queries(cancelled):
    token = _run_queries.set(({}, cancelled))
    try:
        yield
    finally:
        _run_queries.reset(token)


def check_cancelled():
    run = _run_queries.get()
    if run and run[1]():
        raise graph.Gap(contract.text("vector_messages", "stop"))


async def query_vector(ctx, scope, query, trace, identify):
    prefix = capability_prefix(ctx, scope)
    if prefix:
        trace["query_prefix"] = prefix
    run = _run_queries.get()
    key = (*settings(ctx), ctx.cfg["todos"].get("embedding_context_length"),
           prefix, contract.codec().digest(query)["hex"])
    cache = run[0] if run else {}
    check_cancelled()

    async def compute():
        start = contract.now()
        vector = await full_query(ctx, scope, query, trace)
        trace["embedding_ms"] = round((contract.now() - start) * 1000)
        return vector

    if key in cache:
        digest = await identify()
        if digest and cache[key][0] == digest:
            trace["query_reused"] = True
            return cache[key][1], digest
        vector = await compute()
    else:
        digest, vector = await asyncio.gather(identify(), compute())
    check_cancelled()
    if digest:
        cache[key] = (digest, vector)
    return vector, digest


@contextmanager
def query_batch(query="", assignment="", *, evidence=(), excerpt=None):
    token = _query_tasks.set({})
    prefix = assignment if assignment.strip() and query.startswith(assignment + "\n") else ""
    anchor = _assignment.set((query, prefix, evidence, excerpt))
    try:
        with _summary.snapshots(), _rerank.inventory_snapshot():
            yield
    finally:
        _assignment.reset(anchor)
        _query_tasks.reset(token)


async def shared(key, operation, *args):
    tasks = _query_tasks.get()
    if tasks is None:
        return await operation(*args)
    if key not in tasks:
        tasks[key] = asyncio.create_task(operation(*args))
    return await tasks[key]


def capability_prefix(ctx, scope):
    if scope not in ("tools", "checklists"):
        return ""
    return contract.section("capability_queries").get(ctx.cfg["todos"]["embedding_model"], "")


def settings(ctx):
    cfg = ctx.cfg.get("todos") or {}
    model = cfg.get("embedding_model")
    if not model:
        return None
    endpoint = cfg.get("embedding_url")
    match = re.fullmatch(r"http://(?:127\.0\.0\.1|localhost):([0-9]{1,5})/api/embed", endpoint or "")
    if not match or not 1 <= int(match[1]) <= 65535:
        raise graph.Gap(contract.text("vector_messages", "local"))
    return endpoint, model


async def embed(ctx, texts):
    endpoint, model = settings(ctx)
    cfg = ctx.cfg["todos"]
    request = dict(model=model, input=texts, truncate=False)
    if "embedding_keep_alive" in cfg:
        request["keep_alive"] = cfg["embedding_keep_alive"]
    layers = cfg.get("embedding_gpu_layers")
    if layers is not None:
        if type(layers) is not int or layers < 0:
            raise graph.Gap(contract.text("vector_messages", "layers"))
        request["options"] = dict(num_gpu=layers)
    if "embedding_context_length" in cfg:
        size = cfg["embedding_context_length"]
        if type(size) is not int or size < 1:
            raise graph.Gap(contract.text("vector_messages", "length"))
        request.setdefault("options", {})["num_ctx"] = size
    track = getattr(getattr(ctx, "runtime", None), "embedding_call", None)
    if track:
        track(1)
    try:
        reply = await ctx.api.acall("net.request", dict(url=endpoint, method="POST",
            headers={"Content-Type": "application/json"}, timeout=cfg.get("embedding_timeout", policy.defaults.todos.embedding_timeout),
            body=encode(ctx, request)), caller=None)
    finally:
        if track:
            track(-1)
    if not reply.get("ok") or reply.get("status", 200) != 200:
        detail = reply.get("error") or reply.get("text") or contract.text("vector_messages", "unavailable")
        raise graph.Gap(str(detail))
    obj = window.call(ctx, "codec.json_decode", text=reply["text"])["value"]
    vectors = obj.get("embeddings", [])
    if len(vectors) != len(texts):
        raise graph.Gap(contract.text("vector_messages", "missing"))
    return [unit(v) for v in vectors]


def unit(vector):
    if not isinstance(vector, list) or any(type(x) not in (int, float) for x in vector):
        raise graph.Gap(contract.text("vector_messages", "numeric"))
    norm = math.sqrt(sum(x*x for x in vector))
    if not norm or not math.isfinite(norm):
        raise graph.Gap(contract.text("vector_messages", "invalid"))
    return [x/norm for x in vector]


async def fingerprint(ctx):
    """A mutable Ollama tag alone cannot identify a reusable embedding."""
    endpoint, model = settings(ctx)
    reply = await ctx.api.acall("net.request", dict(url=endpoint.rsplit("/", 1)[0] + "/tags",
        method="GET", timeout=ctx.cfg["todos"].get("embedding_timeout", policy.defaults.todos.embedding_timeout)), caller=None)
    if reply.get("ok"):
        rows = window.call(ctx, "codec.json_decode", text=reply["text"])["value"]["models"]
        _rerank.remember_inventory(endpoint.rsplit("/", 1)[0] + "/tags", rows)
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
        check_cancelled()
        part = pending.pop()
        try:
            text_part = capability_prefix(ctx, scope) + part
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
            raise graph.Gap(contract.text("vector_messages", "changed_dimensions"))
        sizes.append(len(part))
        for i, value in enumerate(vector):
            total[i] += len(part) * value
    trace["query_segments"] = sizes
    return unit(total)


async def query_embedding(ctx, query, scope, trace):
    trace["model"] = settings(ctx)[1]
    async def identify():
        start = contract.now()
        try:
            return await shared(("digest", *settings(ctx)), fingerprint, ctx)
        except Exception:
            return None
        finally:
            trace["inventory_ms"] = round((contract.now() - start) * 1000)

    anchor = _assignment.get()
    if anchor and anchor[0] == query and anchor[1]:
        (target, digest), (task, other) = await asyncio.gather(
            query_vector(ctx, scope, query, trace, identify),
            query_vector(ctx, scope, anchor[1], {}, identify))
        if digest != other:
            raise graph.Gap(contract.text("vector_messages", "model_changed"))
        combined = [a + b for a, b in zip(task, target, strict=True)]
        if any(combined):
            target = unit(combined)
            trace["assignment_chars"] = len(anchor[1])
    else:
        target, digest = await query_vector(ctx, scope, query, trace, identify)
    return target, digest


async def vector_queries(ctx, query, scope, trace, journal=None):
    target, digest = await query_embedding(ctx, query, scope, trace)
    return vector_index(ctx, scope, trace, target, digest, journal)


async def memory_query(ctx, rec, query, scope, trace, journal):
    outcomes = await asyncio.gather(summary_snapshot(ctx, rec, trace), query_embedding(ctx, query, scope, trace),
                                    return_exceptions=True)
    for value in outcomes:
        if isinstance(value, BaseException):
            raise value
    summaries, (target, digest) = outcomes
    return summaries, vector_index(ctx, scope, trace, target, digest, journal)


def vector_index(ctx, scope, trace, target, digest, journal):
    endpoint, model = settings(ctx)
    identity = None
    cache = trace["cache"] = dict(model_digest=digest, backend="sqlite-vec", hits=0, indexed=0)
    if digest:
        identity = [scope, endpoint, model, digest, ctx.cfg["todos"].get("embedding_context_length"), journal]
        if not isinstance(scope, str):
            if ctx.cfg.get("pc_route") in ("local", "relay"):
                identity[1] = "managed-pc"
            identity.extend([_summary.identity(ctx), trace.get("summaries", {}).get("generation")])
    else:
        cache["disabled"] = contract.text("vector_messages", "unknown_digest")
    collection = scope if isinstance(scope, str) else "memory"
    private = _journal.is_private()
    if private and collection == "memory":
        identity = None
    index = ctx.storage.vectors("agent/logs", collection, identity, len(target))
    return target, index.detached() if private else index


async def index_documents(ctx, db, documents, cache):
    keys = {k: db.content_key(text) for k, text in documents.items()}
    unique = {v: documents[k] for k, v in keys.items()}
    known = db.known(unique)
    cache["hits"] = sum(v in known for v in keys.values())
    missing = [v for v in unique if v not in known]
    private = _journal.private_vectors()
    saved = None
    if private is not None and cache.get("model_digest"):
        saved = private.setdefault((db.identity, cache["model_digest"]), {})
        reused = {k: saved[k] for k in missing if k in saved}
        if reused:
            db.update(reused)
            missing = [k for k in missing if k not in reused]
            cache["private_hits"] = len(reused)
    for start in range(0, len(missing), policy.recall.index_page):
        new = {}
        for pos in range(start, min(start + policy.recall.index_page, len(missing)), policy.recall.embedding_batch):
            check_cancelled()
            batch = missing[pos:min(pos+policy.recall.embedding_batch, start+policy.recall.index_page)]
            rows = await shared(("documents", db.identity, tuple(batch)), embed, ctx, [unique[v] for v in batch])
            for token, row in zip(batch, rows):
                if len(row) != db.dimensions:
                    raise graph.Gap(contract.text("vector_messages", "dimensions"))
                new[token] = row
        await verify_model(ctx, cache)
        db.update(new)
        if saved is not None:
            saved.update(new)
        cache["indexed"] += len(new)
    return keys


async def verify_model(ctx, cache):
    if cache["model_digest"] and await fingerprint(ctx) != cache["model_digest"]:
        raise graph.Gap(contract.text("vector_messages", "model_changed"))


async def dense_scores(ctx, query, documents, scope, trace, *, groups=None):
    started = contract.now()
    target, index = await vector_queries(ctx, query, scope, trace)
    embedded = contract.now()
    trace["query_ms"] = round(1000 * (embedded - started))
    with index as db:
        keys = await index_documents(ctx, db, documents, trace["cache"])
        if groups:
            keys.update(db.centroids({k: [keys[a] for a in aliases] for k, aliases in groups.items()}))
        ids = db.known(set(keys.values()))
        selected = set(ids.values())
        scores = db.scores(target, selected)
        trace["index_ms"] = round(1000 * (contract.now() - embedded))
        return {k: scores[ids[v]] for k, v in keys.items()}


async def score_documents(ctx, query, documents, scope, trace):
    texts = {k: v.get("retrieval", v["text"]) for k, v in documents.items()}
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
    if winning_routes:
        trace["matched_labels"] = {k: texts[v] for k, v in winning_routes.items() if v in texts}
        if groups:
            trace["matched_centroids"] = sorted(k for k, v in winning_routes.items() if v in groups)
    return scores


async def ranked(ctx, query, documents, scope, trace):
    exact = query.strip()
    if exact in documents and not trace.get("automatic"):
        names = [exact]
        trace.update(population=len(documents), selected=names, method=contract.text("ranking_labels", "exact"),
                     ranking=[dict(candidate=exact, rank=1, exact=True, **documents[exact]["origin"])])
        return names
    scores = {}
    if documents:
        try:
            if settings(ctx):
                scores = await score_documents(ctx, query, documents, scope, trace)
            else:
                trace["vector_error"] = contract.text("vector_messages", "missing_model")
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            trace["vector_error"] = str(exc) or type(exc).__name__
    names = sorted(scores, key=lambda k: (-scores[k], k))
    if trace.get("collection") == "practices":
        trace["passages"] = len(documents)
    matched = trace.get("matched_labels", {})
    centroids = set(trace.get("matched_centroids", []))
    if trace.get("automatic"):
        trace["shortlist"] = names[:policy.recall.candidates]
    else:
        trace["selected"] = names[:policy.recall.checklists if scope == "checklists" else policy.recall.tools]
    trace.update(population=len(documents), method=contract.text("ranking_labels", "vector"),
                 ranking=[dict(candidate=k, rank=i, vector_rank=i, cosine=round(scores[k], policy.recall.score_decimals),
                               **({"matched_label": matched[k]} if k in matched else {}),
                               **({"matched_centroid": True} if k in centroids else {}),
                               **documents[k]["origin"]) for i, k in enumerate(names, 1)])
    return names


def parameter_text(name, param):
    words = [name, param.get("desc") or param.get("description")]
    words.extend(option for option in param.get("enum", ()) if isinstance(option, str))
    for action, form in param.get("variants", {}).items():
        words.append(" ".join([action, *form.get("required", ()), *form.get("optional", ())]))
    for field, child in param.get("properties", {}).items():
        words.append(parameter_text(field, child))
    if param.get("items"):
        words.append(parameter_text("", param["items"]))
    return content.join(words)


def tool_document(ctx, tool, row):
    name = tool["name"]
    routes = labels.routes(row)
    paths = [content.join(p) for p in routes]
    desc = tool["binding"]["desc"] if "binding" in tool else tool.get("desc", "")
    parameters = [parameter_text(p["name"], p) for p in tool.get("params", [])]
    return dict(text=content.join([name, desc, *paths, *parameters]),
                origin=dict(signature=labels.signature(ctx, tool), paths=routes, description=desc))


def checklist_document(row):
    path = content.join(row["path"])
    return path + "\n" + checklists.situation(row["overview"])


async def suggest_tools(ctx, catalog, text, turn):
    audit = turn["tool_lookup"] = dict(state="unavailable", source=f"input/{turn['practice_id']}")
    if not text.strip():
        audit["state"] = "archived_input"
        return [], None
    if not catalog:
        audit["state"] = "empty_catalog"
        return [], None
    try:
        if not settings(ctx):
            audit["state"] = "disabled"
            return [], None
        lookup = {}
        await candidates(ctx, list(catalog.values()), text, lookup, automatic=True)
        trace = lookup["retrieval"]
        audit.update(query=text, population=trace["population"], shortlist=trace["shortlist"])
        trace["selected"] = audit["matches"] = []
        if "cache" in trace:
            audit["cache"] = dict(trace["cache"])
        if trace.get("label_error"):
            audit["label_error"] = trace["label_error"]
        if trace.get("vector_error"):
            audit.update(state="failed", error=trace["vector_error"])
            return [], trace
        pool = trace["ranking"][:len(trace["shortlist"])]
        descriptions = [dict(name=row["candidate"], description=row["description"],
                             **({"label": row["matched_label"]} if "matched_label" in row else {}))
                        for row in pool]
        picks = await select_recall(ctx, "tools", text, descriptions, audit)
        if picks is None:
            audit.update(state="failed", error=audit["rerank"]["reason"])
            return [], trace
        names = [pool[n - 1]["candidate"] for n in picks]
        trace["selected"] = names
        audit.update(state="matched" if names else "no_match", matches=names)
        return [catalog[name] for name in names], trace
    except _journal.WriteError:
        raise
    except Exception as exc:
        audit.update(state="failed", error=str(exc) or type(exc).__name__)
        return [], None


def rank_notes(primary, source, **events):
    best = {}
    for origin, scores in ((source, primary), *events.items()):
        for key, score in (scores or {}).items():
            if key not in best or score > best[key][0]:
                best[key] = score, origin
    ordered = sorted(best, key=lambda k: (-best[k][0], k))
    return [dict(id=k, source=best[k][1], cosine=round(best[k][0], policy.recall.score_decimals))
            for k in ordered[:policy.recall.candidates]]


def rejection_event(diagnostic, tools=()):
    if diagnostic.get("truncated") or "provider_input" in diagnostic:
        kind = "interrupted"
    elif diagnostic.get("schema_retry"):
        kind = "protocol"
    else:
        kind = "rejected"
    return dict(number=diagnostic["number"], kind=kind, tools=list(dict.fromkeys(tools)))


def rejection_query(event):
    if event["kind"] == "interrupted":
        text = contract.text("recall", "interrupted_query")
    else:
        text = contract.text("recall", "protocol_query" if event["kind"] == "protocol" else "rejection_query")
    if event["tools"]:
        text += contract.text("recall", "rejected_tools", names=", ".join(event["tools"]))
    return text


def selector_evidence(frame, receipts, text, parts):
    """Keep the current input order, including evidence supplied to a Checklist step."""
    if diagnostic := frame.get("diagnostic"):
        return [rejection_event(diagnostic)]
    by_id = {r["invocation"]: r for r in receipts}
    if frame.get("step_method"):
        by_id.update((r["invocation"], r) for reply in frame.get("received", ()) for r in reply.get("evidence", ()))
    if not by_id:
        return []
    rows = []
    offset = 0
    for part in parts:
        start, offset = offset, offset + part["length"]
        if part["kind"] not in ("result", "evidence") or "invocation" not in part:
            continue
        item = by_id[part["invocation"]]
        row = {key: item[key] for key in ("name", "invocation", "repeat_of") if key in item}
        row.update(contract.result_fields(item))
        if item.get("process") and "process_code" not in row:
            # Read only the explicit code from the original process receipt.
            try:
                value = contract.codec().loads(text[start + part["prefix"]:offset])
            except (ValueError, RecursionError):
                value = None
            if isinstance(value, dict) and type(value.get("code")) in (str, int):
                row["process_code"] = value["code"]
        rows.append(dict(row, delegated=part["kind"] == "evidence"))
    return rows


async def select_recall(ctx, kind, query, descriptions, audit):
    """Return ordered one-based positions. Only a successful selector may admit a match."""
    candidates = [dict(number=n, **item)
                  for n, item in enumerate(descriptions[:policy.recall.candidates], 1)]
    trace = audit["rerank"] = dict(state="unavailable", shortlisted=len(candidates))
    if not candidates:
        trace.update(state="no_candidates", reason="no_candidates")
        return []
    options = ctx.cfg["todos"].get("recall_selector")
    if not options or not options["enabled"]:
        trace["reason"] = "not_configured" if not options else "disabled"
        return None
    override = _selector_think.get()
    if override is not None:
        options = dict(options, think=override)
    anchor = _assignment.get()
    if not anchor or anchor[0] != query:
        anchor = (query, "", (), None)
    sources = {} if kind == "notes" else None
    def compact():
        sources.clear()
        return _rerank.selector_query(anchor[0], anchor[1], anchor[2], trace, excerpt=anchor[3], sources=sources,
                                      blocks=True)

    query = _rerank.selector_query(query, anchor[1], anchor[2], trace, excerpt=anchor[3], sources=sources)
    if query is None:
        return None
    if sources is not None and not sources:
        trace.update(state="no_sources", reason="no_sources")
        return []
    check_cancelled()
    run = _run_queries.get()
    cache = run[0].setdefault(("selector", kind), {}) if run is not None else None
    selected = await _rerank.choose(ctx, kind, query, candidates, options, trace, cache, sources=sources,
                                    compact=compact if sources and "\n" in anchor[0] else None)
    check_cancelled()
    return selected


async def choose_notes(ctx, rows, audit, primary, **events):
    pool = rank_notes(primary, audit["source"], **events)
    audit["shortlist"] = [dict(item, name=" / ".join(rows[item["id"]]["path"])) for item in pool]
    descriptions = [dict(name=item["name"], situation=checklists.situation(rows[item["id"]]["overview"]))
                    for item in audit["shortlist"]]
    picks = await select_recall(ctx, "notes", audit["query"], descriptions, audit)
    if picks is None:
        raise graph.Gap(contract.text("recall", "selector_unavailable"))
    return [dict(pool[n - 1], method="reranked", candidate_number=n) for n in picks]


async def select_note(ctx, catalog, rows, todo, audit, source="todo", *, query=None, failed_tools=(), repeated_tools=(),
                      rejection=None):
    if query is None:
        query = content.todo(todo)
    audit.update(source=source, query=query)
    if not query.strip() and not failed_tools and not repeated_tools and not rejection:
        return []
    if settings(ctx):
        documents = {k: checklist_document(row) for k, row in rows.items()}
        audit["population"] = len(documents)

        async def score(text, trace):
            if not text.strip():
                return {}
            return await dense_scores(ctx, text, documents, "checklists", trace)

        events = {}
        for key, names in (("failure", failed_tools), ("repeat", repeated_tools)):
            if names:
                event = contract.text("recall", key + "_query", names=", ".join(names))
                events[key] = audit[key] = dict(query=event)
        if rejection:
            events["rejection"] = audit["rejection"] = dict(rejection, query=rejection_query(rejection))
        if not events:
            return await choose_notes(ctx, rows, audit, await score(query, audit))
        extra = [score(row["query"], row) for row in events.values()]
        primary, *others = await asyncio.gather(score(query, audit), *extra, return_exceptions=True)
        if isinstance(primary, BaseException):
            raise primary
        ranks = {}
        for key, result in zip(events, others):
            if isinstance(result, asyncio.CancelledError):
                raise result
            if isinstance(result, Exception):
                events[key]["error"] = str(result) or type(result).__name__
            else:
                ranks[key] = result
        return await choose_notes(ctx, rows, audit, primary, **ranks)

    audit["state"] = "disabled"
    return []


def automatic_exclusions(turn, prior, kind):
    policy = contract.input_policy()
    excluded = set()
    if not prior:
        excluded.update(policy["requires_prior_practice"][kind])
    if turn.get("file_count") == 0 and not turn.get("file_error"):
        excluded.update(policy["requires_ticket_files"][kind])
    return excluded


async def label_note(ctx, catalog, args, turn, source="todo", *, query=None, failed_tools=(), repeated_tools=(),
                     returned_tools=(), rejection=None, prior=True):
    audit = turn["note_lookup"] = dict(state="unavailable")
    if "checklist" not in catalog:
        return None
    audit["tools"] = [item["name"] for item in args.get("tools", [])]
    matches = []
    try:
        _, rows = checklists.snapshot(ctx)
        rows.pop(turn.get("active_checklist"), None)
        audit["state"] = "no_match"
        linked = {}
        if returned_tools:
            audit["returned_tools"] = list(returned_tools)
            for key, row in rows.items():
                via = [name for name in returned_tools if name in row.get("tools", ())]
                if via:
                    linked[key] = via
            audit["linked_candidates"] = sorted(linked)
        excluded = rows.keys() & automatic_exclusions(turn, prior, "notes") - linked.keys()
        for key in excluded:
            del rows[key]
        if excluded:
            audit["excluded_candidates"] = sorted(excluded)
        selected = await select_note(ctx, catalog, rows, args, audit, source, query=query,
                                     failed_tools=failed_tools, repeated_tools=repeated_tools, rejection=rejection) if rows else []
        errors = [audit[k]["error"] for k in ("failure", "repeat", "rejection") if audit.get(k, {}).get("error")]
        if errors:
            turn["note_error"] = " ".join(errors)
            audit["state"] = "partial"
        for rank, candidate in enumerate(selected, 1):
            if candidate["id"] in linked:
                candidate = dict(candidate, via_tools=linked[candidate["id"]])
            row = rows[candidate["id"]]
            matches.append(dict(candidate, rank=rank, path=row["path"], revision=checklists.revision(ctx, row),
                                overview=checklists.situation(row["overview"])))
        if matches:
            audit.update(state="partial" if turn.get("note_error") else "selected", matches=matches)
    except _journal.WriteError:
        raise
    except Exception as exc:
        audit.update(state="partial" if matches else "failed", matches=matches)
        turn["note_error"] = str(exc) or type(exc).__name__
    for match in matches:
        entry = rows[match["id"]]
        match["step_count"] = 1 + len(entry.get("tree", []))
        if entry.get("tools"):
            match["tools"] = checklists.tool_names(entry["tools"])
    return matches or None


async def candidates(ctx, tools, intent, turn, collection="tools", *, automatic=False):
    by_name = {t["name"]: t for t in tools}
    trace = dict(query=intent, collection=collection, automatic=automatic)
    docs = {}
    if collection == "checklists":
        try:
            if not operation_available("means", collection, by_name):
                raise ValueError(contract.text("candidates", "unavailable"))
            _, saved = checklists.snapshot(ctx)
            for key, item in saved.items():
                path = item["path"]
                docs["checklist/" + key] = dict(
                    text=checklist_document(item),
                    origin=dict(path=path, checklist_id=key, revision=checklists.revision(ctx, item),
                                overview=checklists.situation(item["overview"])))
        except (ValueError, KeyError, TypeError) as exc:
            trace["catalog_error"] = contract.text("candidates", "invalid_index", reason=str(exc))
    else:
        try:
            rows, stale = labels.route_status(ctx, tools, labels.read(ctx))
            if stale:
                trace["stale_routes"] = stale
        except (ValueError, KeyError, TypeError) as exc:
            trace["label_error"] = contract.text("candidates", "unlabelled", reason=str(exc))
            rows = {}
        docs = {k: tool_document(ctx, t, rows.get(k, {})) for k, t in by_name.items()}
    query = intent
    if collection == "checklists" and "checklist/" + intent.strip() in docs:
        query = "checklist/" + intent.strip()
    await ranked(ctx, query, docs, collection, trace)
    names = list(trace["shortlist" if automatic else "selected"])
    turn["matched_documents"] = {k: docs[k]["text"] for k in names}
    if collection == "checklists":
        turn["matched_paths"] = [list(p) for p in dict.fromkeys(tuple(docs[k]["origin"]["path"]) for k in names)]
        names = ["checklist"] if "checklist" in by_name else []
    turn["retrieval"] = trace
    for name in ([] if automatic else list(names)):
        manager = by_name[name].get("managed_by")
        if manager in by_name and manager not in names:
            names.insert(names.index(name) + 1, manager)
    turn["candidates"] = names
    return [by_name[k] for k in names]


def call_guide(spec):
    return [*synopsis(spec), *(f"  {p['name']} ({option_type(p)}) {p.get('desc', '')}".rstrip()
                               for p in spec.get("params", []))]


def matched_route(hit):
    if "matched_label" not in hit:
        return ""
    return contract.text("tool_matches", "route", label=contract.codec().dumps(hit["matched_label"], ensure_ascii=False))


def tool_facts(turn, operations, suggested, trace, catalog=()):
    lookup = turn["tool_lookup"]
    ranks = {row["candidate"]: row for row in trace["ranking"] if row["candidate"] in suggested} if suggested else {}
    candidates = []
    visible = {tool["name"] for tool in operations}
    for name in suggested:
        if name not in visible:
            continue
        hit = ranks.get(name, {})
        rank = hit.get("rank", contract.text("tool_output", "related"))
        candidates.append(f"{rank} · {name}" + matched_route(hit))
    deferred = [desc for name, desc in contract.section("deferred_tools").items()
                if name in catalog and name not in visible]
    if candidates and "search" in lookup and "tool_labels" in catalog:
        key = "inspect" if "tool_labels" in visible else "deferred"
        candidates.append(contract.text("search_guidance", key, number=lookup["search"]))
    flags = dict(suggestions=bool(candidates),
                 lookup_failed=lookup["state"] in ("disabled", "failed", "unavailable"),
                 label_error=bool(lookup.get("label_error")))
    values = dict(names=" " + ", ".join(deferred) + "." if deferred else "",
                  suggestions="\n".join(candidates),
                  lookup_status=contract.text("tool_output", "lookup_disabled" if lookup["state"] == "disabled"
                                              else "lookup_unavailable"))
    return flags, values


def catalog_summary(ctx, session):
    catalog = session["catalog"]
    eligible = labels.eligible(session)
    direct = contract.direct_tools(eligible)
    summary = dict(controls=list(session["controls"]), discoverable=sorted(eligible.keys() - set(direct)),
                   direct=direct,
                   actions=[f"{tool['name']}.{action}" for tool in eligible.values() for action in actions(tool)],
                   manual=contract.text("catalog_summary", "manual"),
                   search=contract.text("catalog_summary", "tools"))
    if "tool_labels" in catalog:
        summary["tool_labels"] = contract.text("catalog_summary", "labels")
    try:
        summary["routes"] = labels.coverage(ctx, eligible, labels.read(ctx))
    except (KeyError, TypeError, ValueError) as exc:
        summary["label_error"] = str(exc)
    return summary


def controls(catalog=None):
    items = [dict(item, params=tool_parameters(item.get("params", []))) for item in contract.section("controls")]
    if catalog is not None:
        for item in items:
            if item["name"] in contract.completion_policy()["qualifiers"]:
                key, choices = operation_choices(item["name"], item, catalog)
                selector = next(p for p in item["params"] if p["name"] == key)
                if selector["enum"] != choices:
                    selector["enum"] = choices
                    help_text = contract.section("disclosure")["restricted"][item["name"]]
                    item["desc"] = help_text["desc"]
                    for param in item["params"]:
                        param["desc"] = help_text[param["name"]]
    return items


def option_type(param):
    kind = param.get("type") or "value"
    if kind in ("list", "array"):
        return contract.text("tool_output", "array", item=option_type(param.get("items") or {}))
    if kind == "object" and param.get("properties"):
        required = param.get("fields", param.get("required", []))
        fields = []
        for key, value in param["properties"].items():
            field = key + ": " + option_type(value)
            fields.append(field if key in required else "[" + field + "]")
        return contract.text("tool_output", "object", fields=", ".join(fields))
    choices = param.get("enum") or param.get("variants")
    return kind + (" " + "|".join(map(str, choices)) if choices else "")


def manual(spec, action=None):
    name = spec["name"]
    if action is not None:
        selector = next((p for p in spec.get("params", []) if p.get("variants")), None)
        variants = selector["variants"] if selector else {}
        if action not in variants:
            raise graph.Gap(contract.text("search", "unknown_action", name=name, action=action,
                                          names=", ".join(variants) or "[]"))
        form = variants[action]
        fields = {*form.get("required", []), *form.get("optional", [])}
        restricted = dict(selector, variants={action: form})
        params = [restricted if p is selector else p for p in spec["params"]
                  if p is selector or p.get("required") or p["name"] in fields]
        spec = dict(spec, params=params)
    lines = [name.upper() + "(1)", contract.text("tool_output", "name"), "    " + name, contract.text("tool_output", "synopsis")]
    lines.extend("    " + line for line in synopsis(spec))
    if name == "means":
        lines.extend([contract.text("tool_output", "example"), contract.text("manual", "example_heading"), "    " + contract.text("manual", "example")])
    lines.extend([contract.text("tool_output", "description"), "    " + (description(spec) or contract.text("manual", "missing_description")),
                  contract.text("tool_output", "options")])
    if not spec.get("params"):
        lines.append(contract.text("manual", "empty_arguments"))
    for param in spec.get("params", []):
        desc = param.get("desc") or (contract.text("manual", "variants") if param.get("variants") else "")
        lines.append(("    " + param["name"] + " (" + option_type(param) + ") " + desc).rstrip())
    lines.append(contract.text("tool_output", "exit_status"))
    if name == "todo":
        lines.append(contract.section("system")["rules"]["batch"])
    elif name == "done":
        lines.append(contract.text("manual", "done"))
    else:
        lines.append("    " + spec.get("returns", {}).get("summary", contract.text("manual", "generic")))
    lines.extend([contract.text("tool_output", "diagnostics"),
                  contract.text("manual", "rejected")])
    if spec.get("result_reader"):
        lines.extend([contract.text("tool_output", "see_also"), "    " + spec["result_reader"] + "(1)"])
    return "\n".join(lines)


def tool_matches(ctx, query, matches, info):
    lines = [contract.text("recall", "discovered")]
    if info.get("method") == contract.text("ranking_labels", "vector"):
        lines.append(contract.text("tool_matches", "ranking"))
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
        score = "" if "cosine" in hit else contract.text("tool_output", "exact")
        route = matched_route(hit)
        lines.append(contract.text("tool_output", "ranked", rank=hit["rank"], score=score, name=name,
                                   route=route, detail=description(tool)).rstrip(" —"))
        lines.extend(call_guide(tool))
    if info.get("label_error"):
        lines.append(info["label_error"])
    if info.get("next"):
        lines.append(contract.text("tool_matches", "inspect", call=encode(ctx, info["next"])))
    if info.get("read"):
        lines.append(info["read"])
    if info.get("source"):
        lines.append(contract.text("tool_output", "source", source=info["source"]))
    return "\n".join(lines)


def result_guidance(spec, operation, value):
    notes = (spec or {}).get("returns", {})
    if not notes or not isinstance(value, dict):
        return ""
    if operation == "publish":
        if value.get("source") == "workspace":
            return notes.get("copy", "")
        if value.get("source") in ("lines", "text"):
            return " ".join(notes[key] for key in ("literal", "counts") if key in notes)
        return ""
    if operation == "archive":
        if value.get("matched") is False:
            return ""
        if value.get("matched"):
            if value.get("next_offset") is None:
                return notes["complete"]
            return " ".join(([notes["partial"]] if value.get("partial_line") else []) + [notes["match"]])
        flags = [("window", value.get("window_limited")), ("more", value.get("next_offset") is not None),
                 ("earlier", value.get("offset", 0) > 0)]
        return " ".join(notes[k] for k, active in flags if active and k in notes)
    if operation == "session_recall":
        if value.get("turns"):
            return notes["selected"]
        if not value.get("matches"):
            return notes["related" if value.get("user_leads") else "empty"]
        return notes["more" if value.get("next_start") else "end"]
    data = value["result"] if isinstance(value.get("result"), dict) else value
    for key, present in (("missing", data.get("exists") is False),
                         ("unmatched", data.get("matched") is False), ("matched", data.get("matched") is True),
                         ("more", data.get("has_more", data.get("next_offset") is not None)),
                         ("truncated", _cut_output(data)), ("next", data.get("next"))):
        if present and key in notes:
            return notes[key]
    return notes.get(operation.partition(".")[2], notes.get("summary", ""))


def _cut_output(value):
    counts = value.get("dropped_chars")
    return value.get("truncated") or (isinstance(counts, dict)
                                      and any(type(n) is int and n > 0 for n in counts.values()))


def execution_counts(value):
    """Only the suffix after a stopped batch is known to have gone unattempted."""
    attempted = value.get("applied") or []
    planned = value.get("effects") or []
    counts = dict(succeeded=0, failed=0, not_run=0, unknown=0)
    failures = value.get("failed") if isinstance(value.get("failed"), list) else ()
    for index, row in enumerate(attempted):
        row = row if isinstance(row, dict) else {}
        step = planned[index] if index < len(planned) and isinstance(planned[index], dict) else {}
        if row.get("outcome_unknown"):
            counts["unknown"] += 1
        elif row.get("skipped"):
            counts["not_run"] += 1
        elif row.get("ok") is False or index in failures:
            counts["failed"] += 1
        elif (row.get("ok") is True and not row.get("conflict") and row.get("written") is not False
              and (step.get("kind") != "update" or row.get("written") is True)):
            counts["succeeded"] += 1
        else:
            counts["unknown"] += 1
    missing = len(planned) - len(attempted)
    if missing > 0:
        stopped = bool(attempted) and (len(attempted) - 1 in failures or
                                      isinstance(attempted[-1], dict) and attempted[-1].get("ok") is False)
        counts["not_run" if stopped else "unknown"] += missing
    return counts


def public_result(item, value, *, publish_failed=False):
    """Keep the submitted coordinate and operation outcome, never the internal write plan."""
    if item["name"] == "ticket_read_doc":
        body = value["result"] if isinstance(value.get("result"), dict) else value
        if value.get("ok") is not False:
            return body
        result = {key: body[key] for key in ("code", "error", "status") if key in body}
        result.update(ok=False, scope="ticket")
        result.update({k: v for k, v in item["arguments"].items() if k in ("path", "pattern")})
        return result
    applied = isinstance(value, contract.Applied)
    if not publish_failed and not applied:
        return value
    fields = contract.input_policy()["receipt_fields"].get(item["name"], ("ok", "code", "status", "error"))
    result = {key: value[key] for key in fields if key in value}
    if publish_failed:
        result.update(ok=False, path=item["arguments"]["path"])
        if applied or value.get("scope"):
            result["scope"] = "ticket" if applied else value["scope"]
        result["error"] = value.get("error") or contract.text("invoke", "publish_failure")
        if not applied and value.get("workspace"):
            result["workspace"] = value["workspace"]
        if not applied and value.get("ok") is not False:
            result["outcome_unknown"] = True
    if applied:
        progress = execution_counts(value)
        if progress["failed"] or progress["unknown"] or not progress["succeeded"]:
            result["ok"] = False
        if result.get("ok") is False:
            result["execution"] = progress
            failed = next((row for row in value.get("applied", ())
                           if isinstance(row, dict) and row.get("ok") is False), {})
            for key in ("code", "errno"):
                if key in failed or key in value:
                    result[key] = failed.get(key, value.get(key))
            if progress["unknown"] or value.get("outcome_unknown"):
                result["outcome_unknown"] = True
            error = (failed.get("strerror") or value.get("strerror") or failed.get("reason")
                     or failed.get("error") or value.get("error"))
            if error:
                result["error"] = error
    return contract.Applied(result) if applied else result


def _failure_guidance(spec, value):
    notes = (spec or {}).get("returns", {})
    if isinstance(value, contract.Applied) and value.get("outcome_unknown"):
        return contract.text("failure_guidance", "unknown")
    progress = value.get("execution") if isinstance(value, contract.Applied) else None
    if isinstance(progress, dict) and "succeeded" in progress:
        if progress["succeeded"] and progress.get("failed"):
            return contract.text("failure_guidance", "partial")
        if progress.get("failed"):
            return notes.get("write_failure") or contract.text("failure_guidance", "failed")
        if progress.get("not_run") and not progress["succeeded"] and not progress.get("unknown"):
            return contract.text("failure_guidance", "not_run")
        return contract.text("failure_guidance", "unknown")
    code = value.get("code")
    if value.get("killed"):
        return notes.get("interrupted") or notes.get("failure")
    if code in ("spawn_failed", "cwd_outside", "cwd_unavailable", "workspace_unavailable"):
        return notes.get("host") or notes.get("failure")
    if code == "conflict":
        return notes.get("conflict") or notes.get("failure")
    return notes.get("failure") or (notes.get("summary") if type(code) is int else None)


def _checklist_id_hint(item, value):
    return (item.get("name") == "checklist" and isinstance(value, dict)
            and value.get("code") == "unknown_label" and value.get("checklist_id")
            and value.get("error"))


def failure_details(ctx, item, spec, value):
    if _checklist_id_hint(item, value):
        return ""
    data = value if isinstance(value, dict) else {}
    lines = []
    if (spec or {}).get("managed_by") == "project_tool":
        lines.append(contract.text("project_command", "inspect", command=item["name"]))
    elif item["name"] == "project_tool" and data.get("code") == "conflict":
        lines.append(contract.text("project_command", "revise", command=item["arguments"]["name"]))
    hint = _failure_guidance(spec, data)
    if hint:
        lines.append(hint)
    if _cut_output(data) and (spec or {}).get("returns", {}).get("truncated"):
        lines.append(spec["returns"]["truncated"])
    if spec and not isinstance(data, contract.Applied) and type(data.get("code")) is not int:
        lines.extend(contract.text("tool_output", "usage", form=form) for form in synopsis(spec, item["arguments"].get("action")))
        lines.append(contract.text("observation", "manual", name=item["name"]))
    return "\n".join(lines)


def observation(ctx, item, value, ok):
    if ok and isinstance(value, dict):
        fields = contract.input_policy()["receipt_fields"].get(item["name"])
        if fields:
            return encode(ctx, {key: value[key] for key in fields if key in value})
    if not ok and _checklist_id_hint(item, value):
        return value["error"]
    if (ok and item["name"] == "project_tool" and item["arguments"].get("action") == "save"
            and isinstance(value, dict) and isinstance(value.get("definition"), dict)):
        return encode(ctx, dict(name=value["name"], changed=value["changed"],
                                revision=value["definition"]["revision"]))
    if (ok and item["name"] == "checklist" and item["arguments"].get("action") in ("open", "run")
            and isinstance(value, dict) and isinstance(value.get("text"), str)):
        return value["text"]
    if not ok:
        if not isinstance(value, dict):
            value = dict(ok=False, error=value)
        error = value.get("error")
        if isinstance(error, str) and error and any(
                isinstance(value.get(k), str) and value[k].strip().endswith(error) for k in ("err", "out")):
            value = {k: v for k, v in value.items() if k != "error"}
        if not any(value.get(k) for k in ("error", "code", "out", "err")):
            value = dict(value, error=contract.text("observation", "failed"))
    return value if isinstance(value, str) else encode(ctx, value)


def record(ctx, turn, request):
    decision = {k: request[k] for k in ("messages", "tools", "response_format") if k in request}
    turn["input_ref"] = window.archive(ctx, encode(ctx, decision))


def entries(rec, *, include_waiting=False, number=None):
    turns = rec.get("practices", [])
    if type(number) is int and hasattr(turns, "get"):
        turn = turns.get(number)
        turns = [turn] if turn else []
    return {t["practice_id"]: t for t in turns
            if t.get("input_ref") and t.get("status") != "doing"
            and ("dispatch" not in t or "returned" in t["dispatch"]
                 or t.get("status") in ("failed", "interrupted")
                 or (include_waiting and t.get("status") == "waiting"))}


def material(ctx, turn):
    prompt = window.resolve(ctx, turn["input_ref"])
    original = window.call(ctx, "codec.json_decode", text=prompt)["value"]
    output = [{k: m[k] for k in ("role", "content", "tool_calls", "name", "tool_call_id") if k in m}
              for m in turn["messages"]]
    if turn.get("dispatch", {}).get("returned"):
        for receipt in turn["dispatch"].get("returns", []):
            output.append(dict(role="tool", name="done", content=window.resolve(ctx, receipt["ref"]),
                               tool_call_id=receipt["invocation"]))
    return dict(number=turn["practice_id"], node=turn["id"], status=turn["status"],
                output=output, error=turn.get("error", ""), input=original)


def render(ctx, rec, turn, view, include_schemas=False):
    if view != "input":
        row = material(ctx, turn)
        return transcript(ctx, row, include_schemas, view)
    number = turn["practice_id"]
    source = rec.get("sources", {}).get(f"input/{number}")
    if not source:
        raise graph.Gap(contract.text("context_messages", "source_missing"))
    return window.resolve(ctx, source)


def transcript(ctx, row, include_schemas=False, view="exchange"):
    lines = [contract.text("tool_output", "practice", number=row["number"], node=row["node"], status=row["status"])]
    if row["error"] and view != "input":
        lines.append(str(row["error"]))
    for kind, heading, messages in (("input", contract.text("tool_output", "input"), row["input"]["messages"]),
                                    ("output", contract.text("tool_output", "output"), row["output"])):
        if view != "exchange" and view != kind:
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
        lines.extend([contract.text("tool_output", "stored_definitions"), encode(ctx, row["input"].get("response_format") or row["input"]["tools"])])
    return "\n".join(lines)


def memory_documents(ctx, rec, turns, view, filters, *, summaries=None, snapshot=False, automatic=False):
    """One compressed record per practice. Raw inputs and receipts stay in Archive."""
    docs = {}
    uid = _summary.uid_for(rec)
    if summaries is None:
        summaries = _summary.read_rows(ctx, uid)
    for turn in turns:
        number = turn["practice_id"]
        if not turn.get("input_ref") or turn.get("status") in ("doing", "rejected"):
            continue
        if number >= filters.get("before", number + 1):
            continue
        tool = filters.get("tool")
        if tool and tool != turn.get("tool") and tool not in turn.get("executed", []):
            continue
        records = window.digests(ctx, rec["id"], turn, uid, summaries=summaries)
        for side in ("input", "output"):
            if view not in (side, "exchange") or not records[side]:
                continue
            summarized = side == "output" and records["summarized"]
            text = records["summary"] if summarized else records[side]
            origin = dict(number=number, view=side, part="digest", offset=0,
                          limit=len(text), chars=len(text), status=turn["status"],
                          operation=turn.get("operation", ""))
            if side == "input":
                origin.update(records["source"])
            else:
                origin.update(origin="model_output", calls_only=records["calls_only"])
            if summarized:
                origin.update(origin="model_summary", source_origin=records["source"].get("origin", "model_output"),
                              summary_profile=records["summary_profile"], summarized_at=records["summarized_at"])
                if snapshot:
                    origin["tool_record"] = content.tool_record(turn, records["effects"])
                    if automatic:
                        origin["summary_outcome"] = records["summary_outcome"]
                        origin["summary_excerpts"] = records["summary_excerpts"]
                    if records["decision"]:
                        origin["recorded_decision"] = records["decision"]
            if snapshot:
                origin.update(window.passage_source(turn, origin))
            if (number == filters.get("exclude_assignment") and side == "input"
                    and origin["origin"] in ("user_input", "todo_assignment", "input")):
                continue
            key = f"practice/{number}/{side}/digest/0"
            retrieval = records["retrieval"][side]
            if summarized:
                retrieval = content.join((retrieval, records["summary_retrieval"]))
            docs[key] = dict(text=text, origin=origin, retrieval=retrieval)
    return docs


async def sync_memory(ctx, rec, db, cache, *, summaries=None):
    log = rec["practices"].log
    cursor = db.cursor()
    changes = log.changes("practice", cursor)
    # A pending summary can be filled by another lookup without appending to the journal.
    if cursor:
        for number, row in (summaries or {}).items():
            if number not in changes and row.get("refreshed_at_revision", 0) >= cursor:
                changes.update(log.read("practice", number))
    cache.update(revision=log.revision, changed=len(changes))
    docs = memory_documents(ctx, rec, changes.values(), "exchange", {}, summaries=summaries)
    keys = await index_documents(ctx, db, {k: v.get("retrieval", v["text"]) for k, v in docs.items()}, cache)
    if cursor == log.revision and not changes:
        return
    rows = []
    for key, doc in docs.items():
        origin = doc["origin"]
        owner = origin["number"]
        turn = changes[str(owner)]
        operations = [turn.get("tool"), *turn.get("executed", [])]
        rows.append((key, owner, keys[key], origin["view"], True, operations, origin))
    db.update({}, expected=cursor, revision=log.revision, owners=list(map(int, changes)), passages=rows)


async def summary_snapshot(ctx, rec, trace):
    """History leads and automatic Memory use the same summaries in this request."""
    async def snapshot():
        info = {}
        rows = await _summary.ensure(ctx, rec, info)
        return rows, info
    key = _summary.snapshot_key(_summary.uid_for(rec))
    rows, info = await shared(("summaries", key), snapshot)
    # A saved explicit search is readable by the model. Only private round
    # diagnostics receive the independent generation, even on a shared lookup.
    if not trace.get("automatic") and "summaries" in info:
        stats = info["summaries"]
        trace["summaries"] = {k: v for k, v in stats.items() if k not in ("request", "response")}
        if "request" in stats and trace.get("issuer"):
            turn = decision_record(rec, trace["issuer"])
            audit = turn.setdefault("memory_lookup", {}).setdefault("summaries", {})
            audit.setdefault("explicit", []).append(dict(stats, invocation=trace["invocation"]))
    else:
        trace.update(info)
    return rows


async def search_memory(ctx, rec, args, view, trace):
    scope = [rec["project"], rec["ticket"], rec["id"]]
    query = args["query"]
    turns = rec.get("practices")
    if not hasattr(turns, "log"):
        summaries = await summary_snapshot(ctx, rec, trace)
        docs = memory_documents(ctx, rec, turns, view, args, summaries=summaries, snapshot=True,
                                automatic=trace.get("automatic"))
        await ranked(ctx, query, docs, scope, trace)
        for row in trace["ranking"]:
            row["text"] = docs[row["candidate"]]["text"]
        return
    trace.update(population=0, selected=[], method=contract.text("ranking_labels", "vector"), ranking=[])
    try:
        if not settings(ctx):
            raise graph.Gap(contract.text("vector_messages", "missing_model"))
        started = contract.now()
        summaries, (target, index) = await memory_query(ctx, rec, query, scope, trace, turns.log.uid)
        embedded = contract.now()
        trace["query_ms"] = round(1000 * (embedded - started))
        trace["journal"] = dict(id=turns.log.uid, revision=turns.log.revision)
        with index as db:
            await sync_memory(ctx, rec, db, trace["cache"], summaries=summaries)
            exact = "" if trace.get("automatic") else query.strip()
            count, hits = db.ranking(target, view, args, exact, turns.log.revision)
        trace["index_ms"] = round(1000 * (contract.now() - embedded))
        trace.update(passages=count, population=len(hits), selected=[row[0] for row in hits[:policy.recall.archive]])
        for i, (key, score, origin) in enumerate(hits, 1):
            row = dict(candidate=key, rank=i, **origin)
            if score is None:
                trace.update(method=contract.text("ranking_labels", "exact"), population=count)
                trace.pop("passages", None)
                row["exact"] = True
            else:
                row.update(vector_rank=i, cosine=round(score, policy.recall.score_decimals))
            trace["ranking"].append(row)
    except Exception as exc:
        trace["vector_error"] = str(exc) or type(exc).__name__


async def browse_memory(ctx, rec, args, view, trace):
    """List latest whole practices without asking the embedding index for a query."""
    summaries = await summary_snapshot(ctx, rec, trace)
    docs = memory_documents(ctx, rec, rec.get("practices") or [], view, args, summaries=summaries, snapshot=True)
    grouped = {}
    for key, doc in docs.items():
        origin = doc["origin"]
        grouped.setdefault(origin["number"], []).append((key, doc))
    numbers = sorted(grouped)
    selected, count = [], 0
    for number in reversed(numbers):
        rows = grouped[number]
        rows.sort(key=lambda item: 0 if item[1]["origin"]["view"] == "input" else 1)
        if selected and count + len(rows) > policy.recall.memory_list:
            break
        selected.insert(0, number)
        count += len(rows)
        if count >= policy.recall.memory_list:
            break
    chosen = [item for number in selected for item in grouped[number]]
    ranking = []
    for rank, (key, doc) in enumerate(chosen, 1):
        origin = doc["origin"]
        row = dict(origin, candidate=key, rank=rank, text=doc["text"], exact=True)
        ranking.append(row)
    trace.update(collection="practices", method=contract.text("ranking_labels", "listing"), population=len(docs), selected=selected,
                 ranking=ranking)
    if selected and numbers and selected[0] > numbers[0]:
        trace["next_before"] = selected[0]


def matching_lines(raw, term, start, limit):
    """Pack whole matching lines. A cursor inside a long line continues its unread suffix."""
    if not isinstance(term, str) or not term:
        raise ValueError(contract.text("read_passage", "keyword"))
    page = dict(chars=len(raw), keyword=term, searched_from=start, matched=False,
                offset=start, next_offset=None)
    chunks = []
    cursor = raw.rfind("\n", 0, start) + 1
    while cursor < len(raw) and start < len(raw):
        hit = raw.find(term, cursor)
        if hit < 0:
            break
        left = max(start, cursor, raw.rfind("\n", cursor, hit) + 1)
        newline = raw.find("\n", hit + len(term) - 1)
        end = len(raw) if newline < 0 else newline + 1
        if not chunks:
            page.update(matched=True, offset=left, match_offset=hit)
        if end - left > limit:
            if not chunks:
                chunks.append(raw[left:left+limit])
                page["partial_line"] = True
                left += limit
            page["next_offset"] = left
            break
        chunks.append(raw[left:end])
        limit -= end - left
        cursor = end
    if not chunks:
        page["observation"] = contract.text("read_passage", "no_match")
    return dict(page, text="".join(chunks))


def read_passage(raw, args, *, page_size=None):
    start = window.number(args, "offset", 0, 0)
    default = max(1, len(raw)) if "keyword" in args else policy.recall.page_chars
    limit = window.number(args, "limit", default, 1)
    if page_size is not None:
        limit = min(limit, page_size)
    if start > len(raw):
        raise ValueError(contract.text("read_passage", "offset", offset=start, value=len(raw)))
    if "keyword" in args:
        return matching_lines(raw, args["keyword"], start, limit)
    end = min(len(raw), start + limit)
    return dict(chars=len(raw), text=raw[start:end], offset=start, next_offset=end if end < len(raw) else None)


def prior_user_leads(ctx, rows, trace, start=1):
    """Reuse the same passage scores. Only the first input of a user turn can qualify."""
    by_number = {r["practice"]: r for r in rows[start-1:-1]}
    leads, seen = [], set()
    for hit in trace.get("ranking", []):
        if (hit.get("view") != "input" or "cosine" not in hit
                or hit.get("origin", "user_input") != "user_input"):
            continue
        row = by_number.get(hit["number"])
        if row is None or row["practice"] in seen:
            continue
        passage = window.candidate(ctx, hit, trace)
        if passage.get("origin") != "user_input" or not passage.get("text"):
            continue
        seen.add(row["practice"])
        leads.append(dict(turn=row["turn"], practice=row["practice"], user=passage["text"],
                          partial=passage["text"] != row["user"], cosine=hit["cosine"]))
        if passage.get("observed_at"):
            leads[-1]["observed_at"] = passage["observed_at"]
        if row["user"] == rows[-1]["user"]:
            leads[-1]["same_as_current"] = True
        if len(leads) == policy.recall.prior_turns:
            break
    return leads


def prior_practices(rec, turn, args):
    """Limit retrieval by decision and frame ancestry, independently of the query text."""
    number = turn["practice_id"]
    args["before"] = min(number, args.get("before", number))
    args["exclude_assignment"] = assignment_number(rec, turn)


def assignment_number(rec, turn):
    """The frame's first practice owns its original input, independent of the latest receipt."""
    while True:
        first = turn.get("memory_lookup", {}).get("exclude_assignment")
        previous = turn.get("previous_in_frame")
        if first or not previous or previous >= turn["practice_id"]:
            return first or turn["practice_id"]
        turn = decision_record(rec, previous)


def decision_record(rec, number):
    turns = rec.get("practices", [])
    if hasattr(turns, "get"):
        return turns.get(number, dict(practice_id=number))
    return next((t for t in reversed(turns) if t["practice_id"] == number), dict(practice_id=number))


def memory_scope(source):
    if source.get("caller"):
        return contract.text("recall", "memory_step" if source.get("active_checklist") else "memory_child",
                             method=source.get("active_checklist"), caller=source["caller"])
    if source.get("input_kind") == "reflection" or source.get("active_checklist"):
        return contract.text("recall", "memory_reflection")
    return contract.text("recall", "memory_root" if source.get("input_kind") else "memory_unknown")


def automatic_quote(ctx, rec, passage, source, record, present):
    """Resolve a ranked key against the same journal or private fork."""
    if passage.get("part") != "digest" or not source.get("input_ref"):
        return None
    if passage["view"] == "input":
        parts = record.get("parts") if record.get("turn") is source else None
        if parts is None:
            parts = window.experience(ctx, rec["id"], source)
        spans = list(content.authored_inputs(source, parts))
        if not spans:
            return None
        text = content.join(value for _, value in spans)
        return dict(passage, text=text, chars=len(text), limit=len(text),
                    excerpt=any(part.get("excerpt") for part, _ in spans))
    effects = record.get("effects") if record.get("turn") is source else None
    if effects is None:
        effects = list(window.receipt_facts(ctx, source))
    if effects:
        rows = [row for row in effects if row["invocation"] not in present]
        if not rows:
            return None
        text = content.join(row["receipt"] for row in rows)
        originals = content.join(
            contract.text("recall", "memory_result", receipt=row["receipt"], number=passage["number"],
                          invocation=row["invocation"]) if row["archived"] else row["receipt"] for row in rows)
        hit = dict(passage, origin="tool_receipt", matched_origin=passage["origin"], tool_record=originals,
                   text=text, chars=len(text), limit=len(text), observations=[row["invocation"] for row in rows])
        hit.pop("summary_outcome", None)
        public = {row["invocation"]: row["text"] for row in rows if row["ok"] is True and row["text"]}
        excerpts = [item for item in hit.pop("summary_excerpts", ())
                    if item["text"] in public.get(item["invocation"], "")]
        if excerpts:
            hit["summary_excerpts"] = excerpts
        else:
            for key in ("summary_profile", "summarized_at", "source_origin"):
                hit.pop(key, None)
        return hit
    # A native call can carry commentary. A successful read of old material
    # does not make that commentary a new standalone assistant reply.
    if source.get("observations"):
        return None
    text = content.join(reply for reply, _ in content.submitted_decisions(source) if isinstance(reply, str))
    if not text:
        return None
    if len(text) > policy.recall.digest_chars and passage.get("summary_outcome"):
        text = passage.pop("summary_outcome")
        return dict(passage, text=text, chars=len(text), limit=len(text), source_origin="model_output")
    passage = {k: v for k, v in passage.items() if k not in ("summary_outcome", "summary_profile",
                                                             "summarized_at", "source_origin")}
    return dict(passage, origin="model_output", matched_origin=passage["origin"],
                text=text, chars=len(text), limit=len(text), tool_record=content.tool_record(source))


async def active_memory(ctx, rec, turn, query, *, parts=()):
    number = turn["practice_id"]
    filters = dict(query=query)
    prior_practices(rec, turn, filters)
    audit = turn["memory_lookup"] = dict(before=number, exclude_assignment=filters["exclude_assignment"],
                                         state="no_history", shown=[])
    if not rec.get("practices"):
        return []
    if not query.strip():
        audit["state"] = "no_query"
        return []
    trace = dict(collection="practices", session=rec["id"], automatic=True)
    audit["query"] = query
    try:
        if not settings(ctx):
            audit["state"] = "disabled"
            return []
        await search_memory(ctx, rec, filters, "exchange", trace)
        for field in ("query_ms", "index_ms", "embedding_ms", "inventory_ms", "cache", "summaries", "passages", "journal", "assignment_chars"):
            if field in trace:
                audit[field] = trace[field]
        if trace.get("vector_error"):
            raise graph.Gap(trace["vector_error"])
        seen, candidates, descriptions, record = set(), [], [], {}
        visible = {part.get("number") for part in parts if part["kind"] in ("result", "assignment", "done", "received")}
        visible.update(link["source"] for link in turn.get("dependencies", ()) if link["kind"] == "return")
        present = {part["invocation"] for part in parts if part["kind"] in ("result", "evidence") and part.get("invocation")}
        audit["ranked"] = len(trace["ranking"])
        audit["candidates"] = []
        for hit in trace["ranking"]:
            row = {k: hit[k] for k in ("rank", "number", "view", "origin", "cosine") if k in hit}
            audit["candidates"].append(row)
            if hit["view"] == "output" and hit["number"] in visible:
                row["excluded"] = "returning_batch"
                continue
            if hit["view"] == "output" and hit.get("status") not in (None, "done"):
                row["excluded"] = "unfinished"
                audit["omitted_submissions"] = audit.get("omitted_submissions", 0) + 1
                continue
            try:
                digest = window.candidate(ctx, hit, trace, record=record)
                source = record.get("turn") if record.get("number") == str(hit["number"]) else None
                source = source or decision_record(rec, hit["number"])
                if hit.get("origin") == "model_summary" and digest["origin"] == "model_output":
                    row.update(origin=digest["origin"], stale_summary=True)
                if digest.get("calls_only", hit.get("calls_only")) and not source.get("observations"):
                    row["excluded"] = "submission_only"
                    audit["omitted_submissions"] = audit.get("omitted_submissions", 0) + 1
                    continue
                passage = automatic_quote(ctx, rec, digest, source, record, present)
            except (graph.Gap, KeyError) as exc:
                row.update(excluded="unavailable", error=str(exc))
                continue
            if not passage:
                if hit["view"] == "output" and source.get("observations"):
                    row["excluded"] = "returned_receipt" if any(content.own_receipts(source)) else "history_read"
                else:
                    row["excluded"] = "missing_source"
                continue
            text = passage.get("text", "")
            identity = hit.get("candidate") or (
                hit.get("number"), hit.get("view"), passage.get("origin"),
                passage.get("source_origin"), passage.get("summary_profile"),
                passage.get("summarized_at"))
            if not text.strip() or identity in seen:
                row["excluded"] = "duplicate" if identity in seen else "empty"
                continue
            seen.add(identity)
            stamp = window.observation_time(source, hit["view"])
            current = turn.get("started_at")
            if stamp is not None:
                passage["observed_at"] = contract.iso(stamp)
                if current is not None and current >= stamp:
                    passage["elapsed_seconds"] = int(current) - int(stamp)
            position = row["position"] = len(candidates) + 1
            passage.update(position=position, scope=memory_scope(source),
                           status=hit.get("status") or contract.text("memory_labels", "unknown"))
            # Keep the numbered preview bounded. The selected quotation uses the original source.
            preview = dict(description=content.clip(text, policy.recall.digest_chars),
                           origin=passage["origin"], scope=passage["scope"],
                           observed_at=passage.get("observed_at") or contract.text("recall", "memory_time_unknown"))
            if passage.get("summary_excerpts"):
                preview["receipt_excerpts"] = passage["summary_excerpts"]
            if passage.get("tool_record") and passage["origin"] != "tool_receipt":
                preview["tool_record"] = passage["tool_record"]
            descriptions.append(preview)
            candidates.append(passage)
            if len(candidates) >= policy.recall.candidates:
                break
        if not candidates:
            missing = any(r.get("excluded") in ("missing_source", "unavailable") for r in audit["candidates"])
            audit.update(state="unavailable" if missing else "no_new_text", selected=0)
            return []
        selected = await select_recall(ctx, "memory", query, descriptions, audit)
        if not selected:
            audit.update(state="selection_unavailable" if selected is None else "none_selected", selected=0)
            return []
        matches = [candidates[position - 1] for position in selected]
        audit.update(state="matched", selected=len(matches))
        return matches
    except _journal.WriteError:
        raise
    except Exception as exc:
        audit.update(state="unavailable", error=str(exc) or type(exc).__name__)
        return []


async def conversation(ctx, rec, args, *, session=None):
    page = dialogue.recall(rec, args)
    if not page.get("query", "").strip() or page["start"] >= page["current_turn"]:
        return page
    rows = dialogue.turns(rec)
    trace = dict(collection="practices", session=rec["id"])
    if session:
        trace.update(issuer=session["practice_id"], invocation=session["invocation_id"])
    filters = dict(query=page["query"], before=rows[-1]["practice"])
    try:
        await search_memory(ctx, rec, filters, "input", trace)
        if trace.get("vector_error"):
            page["related_error"] = contract.text("vector_messages", "unavailable")
            return page
        leads = prior_user_leads(ctx, rows, trace, page["start"])
        exact = {row["turn"] for row in page["matches"]}
        page["user_leads"] = [r for r in leads if r["turn"] not in exact]
    except Exception:
        page["related_error"] = contract.text("vector_messages", "unavailable")
    return page


async def lookup(ctx, rec, args, session, invocation):
    args = dict(args)
    view = args.pop("view", "exchange")
    if view not in ("exchange", "input", "output"):
        raise graph.Gap(contract.text("lookup", "view"))
    extra = sorted(set(args) - {"query", "before", "tool"})
    if extra:
        raise graph.Gap(contract.text("lookup", "unknown_fields", fields=", ".join(extra)))
    query = args.get("query", "")
    if query is None:
        query = ""
    if not isinstance(query, str):
        raise graph.Gap(contract.text("lookup", "query"))
    if "before" in args and (type(args["before"]) is not int or args["before"] < 1):
        raise graph.Gap(contract.text("lookup", "before"))
    if "tool" in args and (not isinstance(args["tool"], str) or not args["tool"].strip()):
        raise graph.Gap(contract.text("lookup", "tool"))
    number = session["practice_id"]
    prior_practices(rec, decision_record(rec, number), args)
    args["query"] = query
    trace = dict(query=query, collection="practices", session=rec["id"], issuer=number, invocation=invocation,
                 filters=dict(view=view, **{k: args[k] for k in ("before", "tool", "exclude_assignment") if k in args}))
    if query.strip():
        await search_memory(ctx, rec, args, view, trace)
    else:
        await browse_memory(ctx, rec, args, view, trace)
    trace.pop("issuer")
    info = labels.record_search(ctx, session, trace, session.get("search_id", session["practice_id"]), invocation)
    info["filters"] = trace["filters"]
    if trace.get("next_before"):
        info["next_before"] = trace["next_before"]
        info["read"] = contract.text("lookup", "more", before=trace["next_before"])
    if query.strip() and "meta" in rec and view != "output" and not trace.get("vector_error"):
        try:
            leads = prior_user_leads(ctx, dialogue.turns(rec), trace)
            if leads:
                info["user_leads"] = leads
        except Exception:
            info["related_error"] = contract.text("vector_messages", "unavailable")
    if not trace.get("population") and not trace.get("vector_error"):
        info["observation"] = contract.text("lookup", "no_match" if query.strip() else "no_records")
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
            indexed = dialogue.indexed(turn.get("memory_lookup", {}).get("shown", ()))
            if indexed:
                scope["read_candidates"] = dict(name="session_recall", arguments=dict(turns=indexed))
        return scope
    return {}


def bind_memory(ctx, turn, item, session):
    """Freeze the practice address before a child runs or a later page is requested."""
    if item["name"] != "archive" or not {"search", "index"}.intersection(item["arguments"]):
        return item
    args = dict(item["arguments"])
    index = args.pop("index", None)
    if type(index) is not int or index < 1 or {"number", "part", "result"}.intersection(args):
        raise graph.Gap(contract.text("read_archive", "bad_index"))
    if "search" in args:
        search = args.pop("search")
        try:
            trace = labels.inspect_search(ctx, session, search)
        except (KeyError, ValueError, graph.Gap) as exc:
            raise graph.Gap(contract.text("read_archive", "missing_search", search=search)) from exc
        if trace.get("collection") != "practices":
            raise graph.Gap(contract.text("read_archive", "missing_search", search=search))
        rows = trace.get("ranking", [])
        field = "rank"
    else:
        rows = turn.get("memory_lookup", {}).get("shown", [])
        field = "index"
    if index > len(rows) or rows[index - 1].get(field) != index:
        raise graph.Gap(contract.text("read_archive", "bad_index"))
    number = rows[index - 1].get("number")
    if type(number) is not int or not 0 < number < turn["practice_id"]:
        raise graph.Gap(contract.text("read_archive", "stale_index"))
    reference = {k: v for k, v in item["arguments"].items() if k in ("search", "index")}
    return dict(item, arguments=dict(args, number=number), memory_reference=reference)


async def archive_page(ctx, rec, args, session, *, assignment=None):
    if "number" not in args and assignment is not None:
        if args.get("view", "input") != "input" or args.keys() - {"keyword", "view", "limit", "offset"}:
            raise graph.Gap(contract.text("read_archive", "number"))
        origin, raw = dict(view="input", source="current_assignment"), assignment
    else:
        origin, raw = archive_source(ctx, rec, args)
        if (args.get("view") == "input" and not {"result", "part"}.intersection(args)
                and raw == assignment and "practice_id" in session
                and args["number"] == assignment_number(rec, decision_record(rec, session["practice_id"]))):
            origin["source"] = "current_assignment"
    capacity = window.model_config(ctx, session).get("context_length")
    if not capacity:
        return archive_result(origin, raw, args)
    # Leave room for the caller, current operations and other receipts.
    budget = (capacity - contract.output_reserve(capacity)) // policy.context.archive_divisor
    length = capacity
    previous = None
    shrinking = False
    while length:
        page = archive_result(origin, raw, args, page_size=length)
        if not page["text"] or await window.block_fits(ctx, dict(session, capacity_tokens=capacity),
                                                       encode(ctx, page), budget=budget):
            if page["next_offset"] is None:
                return page
            if shrinking:
                return dict(page, window_limited=True)
            if "keyword" not in args:
                if length < args.get("limit", policy.recall.page_chars):
                    page["window_limited"] = True
                return page
            if length >= min(args.get("limit", len(raw)), len(raw)):
                return page
            previous = page
            length += length
            continue
        if previous is not None:
            return dict(previous, window_limited=True)
        shrinking = True
        length //= 2
    raise graph.Gap(contract.text("read_archive", "capacity"))


def archive_result(origin, raw, args, *, page_size=None):
    try:
        return dict(origin, **read_passage(raw, args, page_size=page_size))
    except ValueError as exc:
        raise graph.Gap(str(exc)) from exc


def archive_source(ctx, rec, args):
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
        receipt = (turn.get("observations") or {}).get(part) if view == "output" else None
        if (isinstance(receipt, dict) and receipt.get("number", key) == key
                and receipt.get("invocation", part) == part and receipt.get("ref")):
            return dict(number=key, view=view, part=part, source_practice_status=turn["status"],
                        origin="tool_receipt", invocation=part,
                        receipt_status=contract.receipt_status(receipt)), window.resolve(ctx, receipt["ref"])
        parts = window.experience(ctx, rec["id"], turn)
        fields = parts[view]
        if part == "digest":
            records = window.digests_from(ctx, None, turn, parts)
            value = records[view]
            if not value:
                raise graph.Gap(contract.text("read_archive", "unknown_part", view=view, number=key,
                                              part=encode(ctx, part), value=list(fields)))
            origin = dict(number=key, view=view, source_practice_status=turn.get("status"), part=part,
                          **archive_scope(rec, turn, view))
            if view == "output":
                origin.update(origin="model_output", tool_record=content.tool_record(turn, records["effects"]))
            return origin, value
        if part not in fields:
            raise graph.Gap(contract.text("read_archive", "unknown_part", view=view, number=key,
                                              part=encode(ctx, part), value=list(fields)))
        return dict(number=key, view=view, source_practice_status=turn.get("status"), part=part,
                    **archive_scope(rec, turn, view)), fields[part]
    items = entries(rec, include_waiting=True, number=key)
    active = rec.get("in_flight") or {}
    if view == "input" and type(key) is int and active.get("practice_id") == key and active.get("input_ref"):
        items[key] = active
    if type(key) is int and key not in items:
        if any(frame.get("owner") == key for frame in rec.get("stack", [])):
            raise graph.Gap(contract.text("read_archive", "waiting", item_key=key, item_key1=key))
        raise graph.Gap(contract.text("read_archive", "unknown_number", item_key=key))
    origin = dict(number=key, source_practice_status=items[key].get("status"), request=key,
                  previous_in_frame=items[key].get("previous_in_frame"), view=view)
    for field in ("started_at", "responded_at"):
        if items[key].get(field) is not None:
            origin[field] = contract.iso(items[key][field])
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
        return origin, raw
    except ValueError as exc:
        raise graph.Gap(str(exc)) from exc
