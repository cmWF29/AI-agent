
from hive_policy import checklist_index_revision, policy, tool_parameters
import asyncio
from collections import Counter, deque
from contextlib import contextmanager, nullcontext
from contextvars import ContextVar
import math
import logging
import re

from . import _context as window
from ._context import encode
from . import _contract as contract
from . import _flat
from . import _journal
from . import _memory_text as literal
from . import _content as content
from . import _dialogue as dialogue
from . import _rerank
from ._schema import actions, deferred_operations, description, form_fields, operation_available, operation_choices, synopsis
from . import _graph as graph
from . import _label_tree as checklists
from . import _tool_labels as labels


QUERY_TIMINGS = ("query_ms", "index_ms", "embedding_ms", "inventory_ms")
_query_tasks = ContextVar("hive_query_tasks", default=None)
_triggers = ContextVar("hive_recall_triggers", default=())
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
def query_batch(fragments=()):
    token = _query_tasks.set({})
    anchor = _triggers.set(fragments)
    try:
        with _rerank.inventory_snapshot():
            yield "\n\n".join(row["query"] for row in fragments)
    finally:
        _triggers.reset(anchor)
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


def embedding_endpoint(ctx):
    """Both accepted loopback names share the same embedding service."""
    return settings(ctx)[0].replace("localhost", "127.0.0.1")


def _foreground(ctx):
    foreground = getattr(getattr(ctx, "runtime", None), "foreground_embedding", None)
    return foreground(embedding_endpoint(ctx)) if foreground else nullcontext()


async def _foreground_embed(ctx, texts):
    with _foreground(ctx):
        return await embed(ctx, texts)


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
            vector, = await shared(("embedding", text_part), _foreground_embed, ctx, [text_part])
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

    return await query_vector(ctx, scope, query, trace, identify)


async def vector_queries(ctx, query, scope, trace, journal=None):
    target, digest = await query_embedding(ctx, query, scope, trace)
    return vector_index(ctx, scope, trace, target, digest, journal)


async def memory_query(ctx, query, scope, trace, journal):
    target, digest = await query_embedding(ctx, query, scope, trace)
    return vector_index(ctx, scope, trace, target, digest, journal, snapshot=journal is None)


def vector_index(ctx, scope, trace, target, digest, journal, *, snapshot=False):
    trace["cache"] = dict(model_digest=digest, dimensions=len(target), backend="sqlite-vec", hits=0, indexed=0)
    if not digest:
        trace["cache"]["disabled"] = contract.text("vector_messages", "unknown_digest")
    return target, _vector_store(ctx, scope, trace, len(target), digest, journal, snapshot=snapshot)


def _vector_identity(ctx, scope, digest, journal):
    endpoint, model = settings(ctx)
    identity = [scope, endpoint, model, digest, ctx.cfg["todos"].get("embedding_context_length"), journal]
    if not isinstance(scope, str):
        if ctx.cfg.get("pc_route") in ("local", "relay"):
            identity[1] = "managed-pc"
        identity.append(content.memory_identity())
    return identity


def _vector_store(ctx, scope, trace, dimensions, digest, journal, *, snapshot=False):
    identity = _vector_identity(ctx, scope, digest, journal) if digest else None
    collection = scope if isinstance(scope, str) else "memory"
    private = _journal.is_private()
    if snapshot or private and collection == "memory":
        identity = None
    index = ctx.storage.vectors("agent/logs", collection, identity, dimensions)
    return index.detached() if private else index


class _Superseded(Exception):
    pass


async def index_documents(ctx, db, documents, cache, *, catalog=None, prefetched=None):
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
    pending = {k: v for k, v in (prefetched or {}).items() if k in missing}
    missing = [key for key in missing if key not in pending]
    for start in range(0, len(missing) or len(pending), policy.recall.index_page):
        new, pending = pending, {}
        for pos in range(start, min(start + policy.recall.index_page, len(missing)), policy.recall.embedding_batch):
            check_cancelled()
            batch = missing[pos:min(pos+policy.recall.embedding_batch, start+policy.recall.index_page)]
            rows = await shared(("documents", db.identity, tuple(batch)), _foreground_embed, ctx, [unique[v] for v in batch])
            for token, row in zip(batch, rows):
                if len(row) != db.dimensions:
                    raise graph.Gap(contract.text("vector_messages", "dimensions"))
                new[token] = row
        await verify_model(ctx, cache)
        if catalog and not db.transient and not db.private:
            if not ctx.storage.publish_checklists(catalog, db, new):
                raise _Superseded()
        else:
            db.update(new)
        if saved is not None:
            saved.update(new)
        cache["indexed"] += len(new)
    return keys


async def verify_model(ctx, cache):
    if cache["model_digest"] and await fingerprint(ctx) != cache["model_digest"]:
        raise graph.Gap(contract.text("vector_messages", "model_changed"))


def current_query(query):
    """Record the full primary query separately from its sources and from older per-source searches."""
    return dict(query=query, query_mode="combined", triggers=_triggers.get())


def assignment_clauses(query):
    """Return source spans, never rewritten queries or additional selector evidence."""
    cfg = policy.recall
    fragments = _triggers.get()
    if (not cfg.clause_candidates or len(query) > cfg.clause_trigger_chars or len(fragments) != 1
            or fragments[0].get("excerpted") or fragments[0]["origin"] != "assignment"
            or fragments[0]["query"] != query):
        return []
    spans = {}
    offset = 0
    for match in re.finditer(contract.input_policy()["recall_clause_boundary"], query):
        raw = query[offset:match.start()]
        start = offset + len(raw) - len(raw.lstrip())
        offset = match.end()
        part = raw.strip()
        if not part or part in spans:
            continue
        spans[part] = dict(start=start, end=start+len(part))
    if len(spans) <= 1:
        return []
    return [span for text, span in spans.items()
            if cfg.clause_min_chars <= len(text) <= cfg.clause_max_chars][:cfg.clause_count]


async def clause_vectors(ctx, query, scope, clauses):
    prefix = capability_prefix(ctx, scope)
    texts = [prefix + query[item["start"]:item["end"]] for item in clauses]
    vectors = []
    for start in range(0, len(texts), policy.recall.embedding_batch):
        check_cancelled()
        batch = texts[start:start+policy.recall.embedding_batch]
        vectors.extend(await shared(("clauses", tuple(batch)), _foreground_embed, ctx, batch))
    return vectors


async def dense_scores(ctx, query, documents, scope, trace, *, groups=None, clauses=None, catalog=None, detached=False):
    started = contract.now()
    target, index = await vector_queries(ctx, query, scope, trace)
    if clauses:
        try:
            vectors = await clause_vectors(ctx, query, scope, clauses)
            if any(len(vector) != len(target) for vector in vectors):
                raise graph.Gap(contract.text("vector_messages", "dimensions"))
        except _journal.WriteError:
            raise
        except Exception as exc:
            check_cancelled()
            trace["clause_error"] = str(exc) or type(exc).__name__
            clauses.clear()
    embedded = contract.now()
    trace["query_ms"] = round(1000 * (embedded - started))
    if detached and not index.private:
        index = index.detached()
    with index as db:
        keys = await index_documents(ctx, db, documents, trace["cache"], catalog=catalog)
        if groups:
            keys.update(db.centroids({k: [keys[a] for a in aliases] for k, aliases in groups.items()}))
        ids = db.known(set(keys.values()))
        selected = set(ids.values())
        scores = db.scores(target, selected)
        if clauses:
            try:
                for part, vector in zip(clauses, vectors, strict=True):
                    similarities = db.scores(vector, selected)
                    part["scores"] = {k: similarities[ids[v]] for k, v in keys.items()}
            except _journal.WriteError:
                raise
            except Exception as exc:
                trace["clause_error"] = str(exc) or type(exc).__name__
                clauses.clear()
        trace["index_ms"] = round(1000 * (contract.now() - embedded))
        return {k: scores[ids[v]] for k, v in keys.items()}


async def score_documents(ctx, query, documents, scope, trace, *, clauses=None, catalog=None):
    texts = {k: v.get("retrieval", v["text"]) for k, v in documents.items()}
    routes = {}
    groups = {}
    focus_routes = {}
    if scope == "checklists" and (clauses or trace.get("automatic")):
        for key, doc in documents.items():
            if (rich := doc.get("focus_text")) and rich != texts[key]:
                alias = f"{key}\0focus"
                texts[alias] = rich
                focus_routes[alias] = key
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
    # Only the revision from which these documents were built may publish them.
    # Supplied documents without a source snapshot can still be ranked privately.
    options = dict(catalog=catalog, detached=catalog is None) if scope == "checklists" else {}
    try:
        scores = await dense_scores(ctx, query, texts, scope, trace, groups=groups, clauses=clauses, **options)
    except _journal.WriteError:
        raise
    except Exception as exc:
        # A live search can still use the original cue if indexing the optional
        # view failed. Library sync must report failure to build either view.
        if not focus_routes or trace.get("automatic"):
            raise
        check_cancelled()
        trace["clause_error"] = str(exc) or type(exc).__name__
        clauses.clear()
        for alias in focus_routes:
            del texts[alias]
        focus_routes.clear()
        scores = await dense_scores(ctx, query, texts, scope, trace, **options)
    for alias in focus_routes:
        del scores[alias]
    for item in clauses or ():
        if scope == "checklists":
            item["focus_matches"] = set()
            for alias, key in focus_routes.items():
                value = item["scores"].pop(alias)
                if value > item["scores"][key]:
                    item["scores"][key] = value
                    item["focus_matches"].add(key)
        _match_routes(item["scores"], item, routes, texts, groups)
    return _match_routes(scores, trace, routes, texts, groups)


def _match_routes(scores, trace, routes, texts, groups):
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


def nominations(rankings):
    """Take the next distinct candidate from each ranking in trigger order."""
    streams = [iter(rows) for rows in rankings]
    seen = set()
    while streams:
        previous = len(seen)
        for index, stream in enumerate(streams, 1):
            for key in stream:
                if key not in seen:
                    seen.add(key)
                    yield index, key
                    break
        if len(seen) == previous:
            break


def supplement(clauses, primary, ordered, trace):
    if not clauses or len(ordered) <= len(primary):
        return []
    seen = set(primary)
    full = {k: n for n, k in enumerate(ordered, 1)}
    rankings = []
    for part in clauses:
        scores = part["scores"]
        ranking = sorted(scores, key=lambda k: (-scores[k], k))[:policy.recall.candidates]
        part["positions"] = {k: n for n, k in enumerate(ranking, 1)}
        rankings.append([k for k in ranking if k not in seen])
    hits = []
    for source, key in nominations(rankings):
        part = clauses[source - 1]
        hit = dict(candidate=key, start=part["start"], end=part["end"],
                   clause_rank=part["positions"][key], full_rank=full[key],
                   cosine=round(part["scores"][key], policy.recall.score_decimals))
        if "focus_matches" in part:
            hit["matched_view"] = "cue_focus" if key in part["focus_matches"] else "cue"
        if key in part.get("matched_labels", {}):
            hit["matched_label"] = part["matched_labels"][key]
        if key in part.get("matched_centroids", ()):
            hit["matched_centroid"] = True
        hits.append(hit)
        if len(hits) >= policy.recall.clause_candidates:
            break
    if hits:
        trace["clause_hits"] = hits
    return hits


async def ranked(ctx, query, documents, scope, trace, *, revision=None):
    exact = query.strip()
    if exact in documents and not trace.get("automatic"):
        names = [exact]
        trace.update(population=len(documents), selected=names, ranking_kind="exact",
                     ranking=[dict(candidate=exact, rank=1, exact=True, **documents[exact]["origin"])])
        return names
    clauses = (assignment_clauses(query) if trace.get("automatic") and scope in ("tools", "checklists")
               and len(documents) > policy.recall.candidates else [])
    scores = {}
    if documents:
        try:
            if settings(ctx):
                scores = await score_documents(ctx, query, documents, scope, trace, clauses=clauses, catalog=revision)
            else:
                trace["vector_error"] = contract.text("vector_messages", "missing_model")
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            trace["vector_error"] = str(exc) or type(exc).__name__
    names, hits = sorted(scores, key=lambda k: (-scores[k], k)), []
    for rank, key in enumerate(names, 1):
        row = dict(candidate=key, rank=rank, vector_rank=rank,
                   cosine=round(scores[key], policy.recall.score_decimals), **documents[key]["origin"])
        if key in trace.get("matched_labels", {}):
            row["matched_label"] = trace["matched_labels"][key]
        if key in trace.get("matched_centroids", ()):
            row["matched_centroid"] = True
        hits.append(row)
    if trace.get("collection") == "practices":
        trace["passages"] = len(documents)
    if trace.get("automatic"):
        primary = names[:policy.recall.candidates]
        extra = supplement(clauses, primary, names, trace)
        if extra:
            nominated = {item["candidate"] for item in extra}
            rows = [dict(**item, vector_rank=item["full_rank"], **documents[item["candidate"]]["origin"])
                    for item in extra]
            hits = hits[:len(primary)] + rows + [hit for hit in hits[len(primary):] if hit["candidate"] not in nominated]
            for n, row in enumerate(hits, 1):
                row["rank"] = n
            names = [row["candidate"] for row in hits]
        trace["shortlist"] = names[:len(primary)+len(extra)]
    else:
        trace["selected"] = names[:policy.recall.checklists if scope == "checklists" else policy.recall.tools]
    trace.update(population=len(documents), ranking_kind="vector", ranking=hits)
    return names


def parameter_text(name, param):
    words = [name, param.get("desc") or param.get("description")]
    words.extend(option for option in param.get("enum", ()) if isinstance(option, str))
    for action, form in param.get("variants", {}).items():
        for group in form.get("alternatives", ((),)):
            words.append(" ".join([action, *form.get("required", ()), *group, *form.get("optional", ())]))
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
    parameters = [parameter_text(p["name"], p) for p in _flat.catalog_params(tool)]
    return dict(text=content.join([name, desc, *paths, *parameters]),
                origin=dict(signature=labels.signature(ctx, tool), paths=routes, description=desc))


def checklist_document(row):
    return content.join([*row["path"], checklists.situation(row["overview"])])


def checklist_focus_document(row):
    return content.join([checklist_document(row), *checklists.focus_fields(row)["focus"]])


def checklist_views(row, include_focus):
    doc = dict(text=checklist_document(row))
    if include_focus:
        doc["focus_text"] = checklist_focus_document(row)
    return doc


def _checklist_snapshot(ctx):
    raw, rows = checklists.snapshot(ctx)
    version = checklist_index_revision(raw)
    texts = {(key, view): text for key, row in checklists.runnable(rows, {}).items()
             for view, text in checklist_views(row, True).items()}
    return version, texts


def prune_checklists(ctx):
    stamp, texts = _checklist_snapshot(ctx)
    unique = {window.call(ctx, "codec.digest", text=t)["hex"]: t for t in set(texts.values())}
    profiles = ctx.storage.prune_checklists(stamp, list(unique))
    return stamp, unique, profiles


async def reconcile_checklists(ctx):
    """The catalog is authoritative. Never undo an edit because embedding is offline."""
    if _journal.is_private():
        return dict(index_status="private")
    try:
        stamp, unique, profiles = prune_checklists(ctx)
        if profiles is None:
            return dict(index_status="superseded")
        if not unique:
            return dict(index_status="ready", indexed=0, reused=0)
        if not settings(ctx) or not (digest := await fingerprint(ctx)):
            return dict(index_status="unavailable")
        identity = _vector_identity(ctx, "checklists", digest, None)
        dimensions = next((size for key, size in profiles if key == identity), None)
        prefetched = {}
        if not dimensions:
            key = next(iter(unique))
            first, = await _foreground_embed(ctx, [unique[key]])
            dimensions = len(first)
            prefetched[key] = first
        cache = dict(model_digest=digest, indexed=0)
        with ctx.storage.vectors("agent/logs", "checklists", identity, dimensions) as db:
            await index_documents(ctx, db, unique, cache, catalog=stamp, prefetched=prefetched)
        return dict(index_status="ready", indexed=cache["indexed"], reused=cache["hits"])
    except _Superseded:
        return dict(index_status="superseded")
    except Exception as exc:
        logging.getLogger(__name__).warning("Checklist index refresh pending (%s)", type(exc).__name__)
        return dict(index_status="unavailable")


async def suggest_tools(ctx, catalog, text, turn):
    audit = turn["tool_lookup"] = dict(state="unavailable", source=f"input/{turn['practice_id']}")
    if not text.strip():
        audit.update(current_query(text), state="no_query")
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
        audit.update(current_query(text), population=trace["population"], shortlist=trace["shortlist"])
        for key in ("clause_hits", "clause_error", "query_prefix"):
            if key in trace:
                audit[key] = trace[key]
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
        for item in descriptions:
            if operations := deferred_operations(catalog[item["name"]]):
                item["operations"] = operations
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


def rank_notes(primary, source, *, linked=None):
    """Round-robin nominations, sorted by each nominee's strongest similarity."""
    best, rankings = {}, []
    for origin, scores in ((source, primary), ("linked", linked)):
        if not scores:
            continue
        rankings.append(sorted(scores, key=lambda key: (-scores[key], key)))
        for key, score in scores.items():
            if key not in best or score > best[key][0]:
                best[key] = score, origin
    nominees = []
    for _, key in nominations(rankings):
        nominees.append(key)
        if len(nominees) == policy.recall.candidates:
            break
    ordered = sorted(nominees, key=lambda k: (-best[k][0], k))
    return [dict(id=k, source=best[k][1], cosine=round(best[k][0], policy.recall.score_decimals))
            for k in ordered]


def rejection_event(diagnostic, tools=()):
    if diagnostic.get("truncated") or diagnostic.get("intercepted") or "provider_input" in diagnostic:
        kind = "interrupted"
    elif diagnostic.get("format_error"):
        kind = "protocol"
    else:
        kind = "rejected"
    return dict(number=diagnostic["number"], kind=kind, tools=list(dict.fromkeys(tools)))


def rejection_query(event):
    text = _rerank.event_text(event)
    if event["tools"]:
        text += contract.text("recall", "rejected_tools", names=", ".join(event["tools"]))
    return text


def input_receipts(frame, receipts):
    by_id = {r["invocation"]: r for r in receipts}
    if frame.get("step_method"):
        by_id.update((r["invocation"], r) for reply in frame.get("received", ()) for r in reply.get("evidence", ()))
    return by_id


def visible_checklist_hits(frame, receipts, mapping):
    """An explicit search pins only complete results shown in this request."""
    sources = {key: r for key, r in input_receipts(frame, receipts).items() if r.get("checklist_hits")}
    if not sources:
        return []
    hits = []
    for parts in (mapping["parts"], *mapping.get("message_parts", {}).values()):
        for part in parts:
            if part["kind"] not in ("result", "evidence") or part.get("archived"):
                continue
            key = part.get("invocation")
            receipt = sources.get(key)
            if not receipt or part["length"] - part["prefix"] - part.get("suffix", 0) != receipt["ref"]["chars"]:
                continue
            hits.extend(dict(invocation=key, id=name, revision=revision)
                        for name, revision in receipt["checklist_hits"].items())
            del sources[key]
    return hits


def triggers(frame, receipts, text, parts, *, ctx=None, rejection=None):
    """Read the entry, correction or immediate returns from the pre-fit input map."""
    fragments = []
    if rejection or frame.get("diagnostic") or not frame.get("previous"):
        if parts and parts[0]["kind"] == "input":
            fragments = [dict(origin="assignment", query=value)
                         for value in content.current_assignment(frame, text, parts[0]) if value.strip()]
        if rejection or frame.get("diagnostic"):
            event = rejection or rejection_event(frame["diagnostic"])
            fragments.append(dict(origin="rejection", query=rejection_query(event)))
        return fragments

    by_id = {item["invocation"]: item for item in receipts}
    seen = set()

    def append(origin, source, value):
        invocation = source["invocation"]
        if invocation not in seen and value.strip():
            seen.add(invocation)
            fragments.append(dict(origin=origin, invocation=invocation, query=value))

    # The map interleaves direct calls and child replies in submitted order.
    # Evidence within a child or step remains available to the main Todo only.
    offset = 0
    for part in parts:
        start, offset = offset, offset + part["length"]
        if part["kind"] not in ("done", "result") or "invocation" not in part:
            continue
        if part["kind"] == "done":
            start += part["prefix"]
            end = offset - part.get("suffix", 0)
            if part.get("authored_chars") is not None:
                end = min(end, start + part["authored_chars"])
            append("activity", part, text[start:end])
            continue
        receipt = by_id[part["invocation"]]
        if "step_returns" in receipt:
            for step in receipt["step_returns"]:
                append("activity", step, window.resolve(ctx, step["ref"])[:step.get("authored_chars")])
        elif "prefix" in part and not part.get("archived"):
            raw = text[start + part["prefix"]:offset - part.get("suffix", 0)]
            append("receipt", receipt, content.return_query(receipt, raw))
    return fragments


async def select_recall(ctx, kind, query, descriptions, audit):
    """Return ordered one-based positions. Only a successful selector may admit a match."""
    limit = policy.recall.candidates + len(audit.get("clause_hits", ()))
    candidates = [dict(number=n, **item) for n, item in enumerate(descriptions[:limit], 1)]
    trace = audit["rerank"] = dict(state="unavailable", shortlisted=len(candidates))
    if len(candidates) > policy.recall.candidates:
        trace["primary_count"] = policy.recall.candidates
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
    fragments = _triggers.get() or [dict(origin="assignment", query=query)]
    run = _run_queries.get()
    if override is None and _rerank.use_ranker(ctx):
        check_cancelled()
        cache = run[0].setdefault(("ranker", kind), {}) if run is not None else None
        start = 0
        trace["sources"] = []
        for i, fragment in enumerate(fragments, 1):
            end = start + len(fragment["query"])
            trace["sources"].append(dict(number=i, start=start, end=end,
                                         **{k: fragment[k] for k in ("origin", "invocation") if k in fragment}))
            start = end + len("\n\n")
        selected = await _rerank.rank_candidates(ctx, kind, query, candidates, trace, cache)
        check_cancelled()
        return selected
    if override is None and options.get("backend") != "chat":
        trace.update(reason="unknown_selector_backend")
        return None
    trace["backend"] = "chat"
    sources = {} if kind == "notes" else None
    def compact():
        sources.clear()
        return _rerank.selector_query(fragments, trace, sources=sources, blocks=True)

    query = _rerank.selector_query(fragments, trace, sources=sources)
    if query is None:
        return None
    if sources is not None and not sources:
        trace.update(state="no_sources", reason="no_sources")
        return []
    check_cancelled()
    cache = run[0].setdefault(("selector", kind), {}) if run is not None else None
    selected = await _rerank.choose(ctx, kind, query, candidates, options, trace, cache, sources=sources,
                                    fragments=fragments,
                                    compact=compact if sources and "\n" in query else None)
    check_cancelled()
    return selected


async def choose_notes(ctx, rows, audit, primary, *, clauses=None):
    # Nominate matching receipt routes alongside fresh triggers.
    # Their scores remain the actual query similarities. The selector may skip all.
    linked = audit.get("linked_candidates", ())
    pool = rank_notes(primary, audit["source"], linked={key: primary[key] for key in linked if key in primary})
    if clauses:
        extra = supplement(clauses, [item["id"] for item in pool],
                           sorted(primary, key=lambda k: (-primary[k], k)), audit)
        pool.extend(dict(id=item["candidate"], source=audit["source"], cosine=item["cosine"])
                    for item in extra)
    audit["shortlist"] = [dict(item, name=" / ".join(rows[item["id"]]["path"])) for item in pool]
    descriptions = []
    for item in audit["shortlist"]:
        row = rows[item["id"]]
        descriptions.append(dict(name=item["name"], situation=checklists.situation(row["overview"]),
                                 **checklists.focus_fields(row)))
    picks = await select_recall(ctx, "notes", audit["query"], descriptions, audit)
    if picks is None:
        raise graph.Gap(contract.text("recall", "selector_unavailable"))
    return [dict(pool[n - 1], method="reranked", candidate_number=n) for n in picks]


async def select_note(ctx, catalog, rows, todo, audit, source="todo", *, query="", rejection=None, revision=None):
    if rejection:
        source = "rejection"
        audit["rejection"] = dict(rejection, query=rejection_query(rejection))
    audit.update(current_query(query), source=source)
    if not query.strip():
        audit["state"] = "no_query"
        return []
    if settings(ctx):
        clauses = assignment_clauses(query) if not rejection and len(rows) > policy.recall.candidates else []
        documents = {k: checklist_views(row, clauses) for k, row in rows.items()}
        audit["population"] = len(documents)

        primary = await score_documents(ctx, query, documents, "checklists", audit,
                                        clauses=clauses, catalog=revision)
        return await choose_notes(ctx, rows, audit, primary, clauses=clauses)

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


async def label_note(ctx, catalog, args, turn, source="todo", *, query="", returned_tools=(),
                     rejection=None, prior=True, project=None, opened=()):
    audit = turn["note_lookup"] = dict(state="unavailable")
    if "checklist" not in catalog:
        return None
    audit["tools"] = [item["name"] for item in args.get("tools", [])]
    matches, inspected = [], []
    try:
        raw, rows = checklists.snapshot(ctx)
        rows = checklists.runnable(rows, audit)
        rows.pop(turn.get("active_checklist"), None)
        audit["state"] = "no_match"
        try:
            routes = labels.associations(ctx, catalog, labels.read(ctx), project=project)
        except ValueError as exc:
            routes = {}
            audit["label_error"] = str(exc)
        associations = {key: routes.get(tuple(row["path"]), []) for key, row in rows.items()}
        for binding in opened:
            key = binding["id"]
            row = rows.get(key)
            if row and checklists.revision(ctx, row) == binding["revision"]:
                inspected.append(dict(binding, source="opened", method="opened", path=row["path"],
                                      **checklists.note_fields(row)))
        if inspected:
            audit["opened"] = inspected
        linked = {}
        if returned_tools:
            audit["returned_tools"] = list(returned_tools)
            for key, names in associations.items():
                via = [name for name in returned_tools if name in names and name in catalog]
                if via:
                    linked[key] = via
            audit["linked_candidates"] = sorted(linked)
        excluded = rows.keys() & automatic_exclusions(turn, prior, "notes") - linked.keys()
        # An explicit inspection has its own binding and needs no automatic vote.
        available = {k: row for k, row in rows.items() if k not in excluded}
        for item in inspected:
            available.pop(item["id"], None)
        if excluded:
            audit["excluded_candidates"] = sorted(excluded)
        selected = await select_note(ctx, catalog, available, args, audit, source, query=query,
                                     revision=checklist_index_revision(raw) if raw is not None else None,
                                     rejection=rejection) if available else []
        for rank, candidate in enumerate(selected, 1):
            if candidate["id"] in linked:
                candidate = dict(candidate, via_tools=linked[candidate["id"]])
            row = rows[candidate["id"]]
            matches.append(dict(candidate, rank=rank, path=row["path"], revision=checklists.revision(ctx, row),
                                **checklists.note_fields(row)))
        if matches:
            audit.update(state="partial" if turn.get("note_error") else "selected", matches=matches)
    except _journal.WriteError:
        raise
    except Exception as exc:
        audit.update(state="partial" if matches else "failed", matches=matches)
        turn["note_error"] = str(exc) or type(exc).__name__
    matches = [*inspected, *matches]
    for match in matches:
        entry = rows[match["id"]]
        match["step_count"] = 1 + len(entry.get("tree", []))
        if tools := associations[match["id"]]:
            match["tools"] = list(tools)
    return matches or None


async def candidates(ctx, tools, intent, turn, collection="tools", *, automatic=False):
    by_name = {t["name"]: t for t in tools}
    trace = dict(query=intent, collection=collection, automatic=automatic)
    docs = {}
    raw = None
    if collection == "checklists":
        try:
            if not operation_available("means", collection, by_name):
                raise ValueError(contract.text("candidates", "unavailable"))
            raw, saved = checklists.snapshot(ctx)
            for key, item in checklists.runnable(saved, trace).items():
                path = item["path"]
                docs["checklist/" + key] = dict(
                    **checklist_views(item, automatic),
                    origin=dict(path=path, checklist_id=key, revision=checklists.revision(ctx, item),
                                **checklists.note_fields(item)))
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
    await ranked(ctx, query, docs, collection, trace,
                 revision=checklist_index_revision(raw) if raw is not None else None)
    names = list(trace["shortlist" if automatic else "selected"])
    turn["matched_documents"] = {k: docs[k]["text"] for k in names}
    if collection == "checklists":
        turn["matched_paths"] = [list(p) for p in dict.fromkeys(tuple(docs[k]["origin"]["path"]) for k in names)]
        names = ["checklist"] if names and "checklist" in by_name else []
    turn["retrieval"] = trace
    turn["candidates"] = names
    return [by_name[k] for k in names]


def tool_facts(turn, operations):
    lookup = turn["tool_lookup"]
    search = next((spec for spec in operations if spec["name"] == "means"), None)
    flags = dict(tool_search=search is not None and "tools" in operation_choices("means", search)[1],
                 lookup_failed=lookup["state"] in ("disabled", "failed", "unavailable"),
                 label_error=bool(lookup.get("label_error")))
    values = dict(names="",
                  lookup_status=contract.text("tool_output", "lookup_disabled" if lookup["state"] == "disabled"
                                              else "lookup_unavailable"))
    return flags, values


def inspection_menu(rec, turn, offered, *, requested=()):
    """Bind search addresses to loaded readers without replaying results or selecting a rank."""
    inspect = "inspect" in actions(offered.get("tool_labels", {}))
    match = "match" in actions(offered.get("context", {}))
    if not inspect and not match:
        return
    previous = turn.get("previous_in_frame")
    prior = decision_record(rec, previous) if previous else {}
    sources = rec.get("sources", {})
    if inspect:
        guide = [offered["tool_labels"]["desc"]]
        for source, key in ((turn, "current_tool_search"), (prior, "previous_tool_search")):
            number = source.get("tool_lookup", {}).get("search")
            # Fitting reserves this decision's number before its final menu is saved.
            if number and (source is turn or f"search/{number}" in sources):
                guide.append(contract.text("disclosure", key, number=number))
        offered["tool_labels"] = dict(offered["tool_labels"], desc=" ".join(guide))

    # Loading a reader consumes the decision that showed the search receipt.
    # Use only its fitted, local result parts and the stored invocation bindings.
    choose_inspector = inspect and (not match or "tool_labels" in requested)
    reader, key = ("tool_labels", "ranked_search") if choose_inspector else ("context", "source_search")
    guide = [offered[reader]["desc"]]
    mapping = prior.get("input_map", {})
    seen = set()
    for parts in (mapping.get("parts", ()), *mapping.get("message_parts", {}).values()):
        for part in parts:
            if part.get("kind") != "result" or part.get("operation") != "means.tools":
                continue
            if part["invocation"] in seen:
                continue
            seen.add(part["invocation"])
            owner = decision_record(rec, part["number"])
            receipt = owner.get("observations", {}).get(part["invocation"], {})
            number = receipt.get("search")
            shown = receipt.get("offered") if receipt.get("lookup_contracts") else receipt.get("discovered")
            if shown and number and f"search/{number}" in sources:
                guide.append(contract.text("disclosure", key, number=number,
                                           invocation=part["invocation"], count=len(shown)))
    offered[reader] = dict(offered[reader], desc=" ".join(guide))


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
    if isinstance(kind, list):
        kind = "|".join(kind)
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
    if action is not None and "forms" in spec:
        forms = [form for form in spec["forms"] if action in form.get("enum", {}).get("action", ())]
        if not forms:
            raise graph.Gap(contract.text("search", "unknown_action", name=name, action=action,
                                          names=", ".join(actions(spec)) or "[]"))
        fields = set().union(*(form_fields(form) for form in forms))
        params = [dict(p, enum=[action]) if p["name"] == "action" else p for p in spec["params"]
                  if p.get("required") or p["name"] in fields]
        spec = dict(spec, forms=forms, params=params, returns=spec.get("returns", {}).get(action, spec.get("returns")))
    elif action is not None:
        selector = next((p for p in spec.get("params", []) if p.get("variants")), None)
        variants = selector["variants"] if selector else {}
        if action not in variants:
            raise graph.Gap(contract.text("search", "unknown_action", name=name, action=action,
                                          names=", ".join(variants) or "[]"))
        form = variants[action]
        fields = form_fields(form)
        restricted = dict(selector, variants={action: form})
        params = [restricted if p is selector else p for p in spec["params"]
                  if p is selector or p.get("required") or p["name"] in fields]
        spec = dict(spec, params=params)
    lines = [name.upper() + "(1)", contract.text("tool_output", "name"), "    " + name, contract.text("tool_output", "synopsis")]
    lines.extend("    " + line for line in synopsis(spec))
    if name == "means":
        lines.extend([contract.text("tool_output", "example"), contract.text("manual", "example_heading"), "    " + contract.text("manual", "example")])
    lines.extend([contract.text("tool_output", "description"), "    " + (description(spec, manual=True) or contract.text("manual", "missing_description")),
                  contract.text("tool_output", "options")])
    params = _flat.catalog_params(spec)
    if not params:
        lines.append(contract.text("manual", "empty_arguments"))
    for param in params:
        desc = param.get("desc") or (contract.text("manual", "variants") if param.get("variants") else "")
        lines.append(("    " + param["name"] + " (" + option_type(param) + ") " + desc).rstrip())
    lines.append(contract.text("tool_output", "exit_status"))
    if name == "todo":
        lines.append(contract.section("system")["rules"]["batch"])
    elif name == "done":
        lines.append(contract.text("manual", "done"))
    else:
        notes = spec.get("returns") or {}
        lines.append("    " + (notes.get("manual") or notes.get("summary") or contract.text("manual", "generic")))
    lines.extend([contract.text("tool_output", "diagnostics"),
                  contract.text("manual", "rejected")])
    if spec.get("result_reader"):
        lines.extend([contract.text("tool_output", "see_also"), "    " + spec["result_reader"] + "(1)"])
    return "\n".join(lines)


def tool_matches(ctx, query, matches, info, *, sources=None):
    """Bind the returned matches separately from ranking, guidance and paging metadata."""
    result = contract.ResultText()
    if info["matches"] and info["matches"][0].get("exact"):
        result.append(*contract.annotated("tool_matches", "exact", {"name"}, name=info["matches"][0]["candidate"]))
    else:
        result.append(contract.text("tool_matches", "ranking"))
        tools = {tool["name"]: tool for tool in matches}
        for hit in info["matches"]:
            item = contract.tool_reference(tools[hit["candidate"]])
            result.append(*contract.annotated("tool_matches", "ranked", {"item"}, rank=hit["rank"], item=item))
    if info.get("label_error"):
        error = info["label_error"]
        result.append(error, [dict(field="label_error", start=0, length=len(error))])
    if info.get("read"):
        result.append(info["read"])
    elif info.get("source"):
        result.append(contract.text("tool_output", "source", source=info["source"]))
    elif info.get("search"):
        result.append(contract.text("tool_matches", "number", number=info["search"]))
    if following := info.get("next"):
        operation = following["name"] + "." + following["arguments"]["action"]
        result.append(contract.text("tool_matches", "inspect", call=operation))
    if sources is not None:
        sources.extend(result.spans)
    return result.render()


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
    if operation and operation.startswith("memory."):
        notes = notes.get(operation.partition(".")[2], notes)
    if operation == "memory.read":
        if value.get("matched") is False:
            return ""
        if value.get("matched"):
            if value.get("next_offset") is None:
                return notes["complete"]
            return " ".join(([notes["partial"]] if value.get("partial_line") else []) + [notes["match"]])
        flags = [("window", value.get("window_limited")), ("more", value.get("next_offset") is not None),
                 ("earlier", value.get("offset", 0) > 0)]
        return " ".join(notes[k] for k, active in flags if active and k in notes)
    if operation == "memory.conversation":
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
        if (item["name"] == "checklist" and item["arguments"].get("action") == "adapt"
                and isinstance(value.get("proposal"), dict) and "tree" in value["proposal"]):
            proposal = value["proposal"]
            value = dict(value, proposal=_flat.proposal(dict(proposal, **checklists.focus_fields(proposal))))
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
    decision = {k: request[k] for k in ("messages", "tools", "native_prefix_chars") if k in request}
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


def _passage_end(raw, start, width, boundaries):
    """Prefer the last break of the strongest kind in the latter half of the window."""
    stop = start + width
    if stop >= len(raw):
        return len(raw)
    if width > 1 and raw[stop - 1:stop + 1] == "\r\n":
        stop -= 1
    for pattern in boundaries:
        end = max((match.end() for match in pattern.finditer(raw, start, stop + 1)), default=start)
        if end - start >= width - width // 2:
            return end
    return stop


def _source_ranges(raw):
    """Bisect passage positions before filtering blanks or reusing known vectors."""
    width = policy.recall.digest_chars
    if len(raw) <= width:
        yield 0, raw
        return
    # Let a boundary inspect the next character, but never consume it as part of the passage.
    boundaries = [re.compile(rf"(?:{pattern})(?!\Z)")
                  for pattern in contract.input_policy()["memory_passage_boundaries"]]
    offsets = [0, _passage_end(raw, 0, width, boundaries)]
    yield 0, raw[:offsets[1]]
    while offsets[-1] < len(raw):
        offsets.append(_passage_end(raw, offsets[-1], width, boundaries))
    last = len(offsets) - 2
    intervals = deque([(0, last)])
    yield offsets[last], raw[offsets[last]:]
    while intervals:
        first, end = intervals.popleft()
        mid = (first + end) // 2
        if first < mid:
            yield offsets[mid], raw[offsets[mid]:offsets[mid + 1]]
            intervals.extend(((first, mid), (mid, end)))


async def stage_input(ctx, rec, turn):
    """Warm the current user field. Keep its completion frontier independent of cache residency."""
    raw = content.user_message(turn)
    log = getattr(rec.get("practices"), "log", None)
    defer = getattr(ctx.runtime, "defer_index", None)
    if len(raw) <= policy.recall.digest_chars or log is None or not defer or _journal.is_private():
        return
    trace = turn.get("memory_lookup", {})
    caches = (turn.get(lookup, {}).get("cache", {}) for lookup in ("memory_lookup", "tool_lookup", "note_lookup"))
    cache = next((c for c in caches if c.get("model_digest") and c.get("dimensions")), None)
    if not cache:
        return
    digest = cache["model_digest"]
    _journal.require_owner()
    try:
        scope = [rec["project"], rec["ticket"], rec["id"]]
        index = _vector_store(ctx, scope, trace, cache["dimensions"], digest, log.uid)
        with index as db:
            if db.disabled:
                return
            cursor, _, saved = db.progress(include_staging=True)
            staging = dict(owner=turn["practice_id"], digest=db.content_key(raw), cursor=cursor, count=0)
            if saved and saved["owner"] == staging["owner"] and saved["digest"] == staging["digest"]:
                staging["count"] = saved["count"]
            pieces = {db.content_key(piece): (piece, []) for _, piece in _source_ranges(raw) if piece.strip()}
            remaining = {k: pieces[k] for k in list(pieces)[staging["count"]:]}
            if remaining:
                page = _pending_page(ctx, db, None, digest, remaining, {}, staging=staging)
                defer(rec["id"], page, identity=db.identity, staging=True, endpoint=embedding_endpoint(ctx))
    except _journal.WriteError:
        raise
    except Exception as exc:
        turn.setdefault("memory_lookup", {}).setdefault("cache", {})["range_failure"] = True
        logging.getLogger(__name__).warning("Memory staging paused for %s (%s)", rec["id"], type(exc).__name__)


def memory_documents(ctx, rec, turns, view, filters, *, snapshot=False, browse=False, log=None):
    """Index immutable, nonoverlapping ranges. Keep record identity separate from content hashes."""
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
        for source in window.memory_sources(ctx, rec["id"], turn, view, sources=rec.get("sources"), log=log):
            side, part = source["view"], source["part"]
            stamp = window.observation_time(turn, side)
            if not literal.matches(source["origin"], stamp, filters):
                continue
            if side == "input" and number == filters.get("exclude_assignment"):
                continue
            body = source.pop("body")
            retrieval = source.pop("retrieval", None)
            # A compact operation/status row is atomic. Large public fields have their own sources.
            ranges = [(0, body)] if retrieval else _source_ranges(body)
            for offset, piece in ranges:
                if not piece.strip():
                    continue
                origin = dict(source, number=number, offset=offset, limit=len(piece), chars=len(body),
                              source_time=stamp, status=turn["status"])
                origin.setdefault("operation", turn.get("operation", ""))
                if len(piece) < len(body):
                    origin["excerpt"] = True
                if snapshot:
                    origin.update(window.passage_source(turn, origin))
                key = f"practice/{number}/{side}/{part}/{offset}"
                docs[key] = dict(text=piece, origin=origin, retrieval=retrieval or piece)
                if browse:
                    break
    return docs


def _pending_page(ctx, db, revision, digest, remaining, pending, *, staging=None):
    """A finite snapshot. The queue owns no live frame, journal, lease or model call."""
    def profile():
        return settings(ctx), ctx.cfg["todos"].get("embedding_context_length")

    original = profile()
    batches = deque(remaining)

    async def prepare(stopped):
        if stopped() or profile() != original:
            return False
        size = min(len(batches), policy.recall.background_embedding_batch, policy.recall.embedding_batch)
        batch = [batches.popleft() for _ in range(size)]
        # Another page may have finished the same content since this snapshot was taken.
        digests = {key[1] if isinstance(key, tuple) else key: key for key in batch}
        known = db.existing_known(digests)
        if stopped() or profile() != original:
            return False
        missing = [token for token in digests if token not in known]
        vectors = {}
        if missing:
            embeddings = await embed(ctx, [remaining[digests[token]][0] for token in missing])
            if stopped() or profile() != original:
                return False
            await verify_model(ctx, dict(model_digest=digest))
            if stopped() or profile() != original:
                return False
            # Content is immutable across journal revisions. Even a superseded binding
            # can safely pass this batch to the newer snapshot of the same index.
            vectors = dict(zip(missing, embeddings, strict=True))
        if staging:
            staging["count"] += len(batch)
        if vectors or staging:
            db.resume(vectors, staging=staging)
        return batch

    async def page(stopped):
        nonlocal pending
        try:
            batch = await prepare(stopped)
        except Exception:
            # An embed can fail while another lookup replaces this snapshot.
            # Keep the incident separate from a stale publication cursor.
            if not stopped() and profile() == original:
                db.range_failed()
            raise
        if not batch:
            return False
        if revision is None:
            return bool(batches)
        rows = [row for token in batch for row in remaining[token][1]]
        after = pending.copy()
        for owner, used in Counter(str(row[1]) for row in rows).items():
            after[owner] = _advance(after[owner], used)
            if not after[owner]:
                del after[owner]
        if stopped() or profile() != original:
            return False
        db.resume({}, expected=revision, revision=revision,
                  expected_pending=pending, pending=after, passages=rows)
        pending = after
        return bool(pending)

    return page


async def _range_batch(ctx, db, ranges, cache, *, background, completed):
    """Live decisions use ready ranges. Detached and synchronous callers advance one batch."""
    keys = {k: db.content_key(value) for k, value in ranges.items()}
    known = set(db.known(keys.values()))
    processed = {keys[k] for k in completed if k in keys}
    private = _journal.private_vectors()
    if private is not None and cache.get("model_digest"):
        saved = private.get((db.identity, cache["model_digest"]), {})
        reused = {k: saved[k] for k in set(keys.values()) - known if k in saved}
        db.update(reused)
        known.update(reused)
    hits = cache["hits"] + sum(token in known for token in keys.values())
    missing = dict.fromkeys(token for token in keys.values() if token not in known and token not in processed)
    selected = set() if background else set(list(missing)[:policy.recall.embedding_batch])
    if selected:
        try:
            await index_documents(ctx, db, {k: ranges[k] for k, token in keys.items() if token in selected}, cache)
        except graph.Gap:
            check_cancelled()
            cache["range_failure"] = True
        else:
            known.update(selected)
    cache["hits"] = hits
    return keys, known | processed


def _frontier(intervals):
    """Store a contiguous pending suffix as a count. Record gaps only while outstanding."""
    if len(intervals) == 1 and intervals[0][1] == 1:
        return intervals[0][0]
    return dict(count=sum(hi-lo+1 for hi, lo in intervals), intervals=intervals)


def _advance(value, used):
    if isinstance(value, int):
        return value - used
    if used == value["count"]:
        return 0
    for i, (hi, lo) in enumerate(value["intervals"]):
        if used <= hi - lo:
            return _frontier([[hi-used, lo], *value["intervals"][i+1:]])
        used -= hi - lo + 1
    raise ValueError(contract.text("vector_messages", "lookup_failed"))


def _ordered_ranges(db, docs, resuming, positions=None):
    """Stable coordinates count from the end, independent of cache residency."""
    owners = {}
    for key, doc in docs.items():
        if doc["origin"].get("excerpt"):
            owner = str(doc["origin"]["number"])
            owners.setdefault(owner, {}).setdefault(db.content_key(doc["text"]), []).append(key)
    entries = {}
    for owner, keyed in owners.items():
        offsets = [k for group in keyed.values() for k in group]
        size = len(offsets)
        if positions is not None:
            positions.update((key, size-i) for i, key in enumerate(offsets))
        if owner in resuming:
            pending = resuming[owner]
            offsets = (offsets[-pending:] if isinstance(pending, int) else
                       [key for hi, lo in pending["intervals"] for key in offsets[size-hi:size-lo+1]])
        entries.update({k: docs[k]["text"] for k in offsets})
    return entries


def _processed(ctx, db, rec, log, cursor, changes, docs, resuming, pending, staging):
    """Recover exact completed source positions without storing a history of evicted vectors."""
    completed = set()
    if staging and (turn := changes.get(str(staging["owner"]))):
        raw = content.user_message(turn)
        if raw and db.content_key(raw) == staging["digest"]:
            tokens = {}
            for key, doc in docs.items():
                origin = doc["origin"]
                if origin["number"] == staging["owner"] and origin["origin"] == "user_input":
                    tokens.setdefault(db.content_key(doc["text"]), []).append(key)
            for group in list(tokens.values())[:staging["count"]]:
                completed.update(group)
    if log and cursor and db.evicted:
        # The previous published journal is authoritative even after cache eviction.
        previous = ctx.storage.journal("agent/logs", dict(id=log.uid, revision=cursor))
        for owner in changes.keys() - resuming.keys():
            old = previous.read("practice", owner)
            if not old:
                continue
            original = memory_documents(ctx, rec, old.values(), "exchange", {}, log=previous)
            unprocessed = _ordered_ranges(db, original, pending) if owner in pending else {}
            for key, doc in original.items():
                if key not in unprocessed and key in docs and doc["retrieval"] == docs[key]["retrieval"]:
                    completed.add(key)
    return completed


async def sync_memory(ctx, rec, db, cache, *, view="exchange", filters=None, automatic=False):
    while True:
        result = await _sync_page(ctx, rec, db, cache, view=view, filters=filters, automatic=automatic)
        if result is not _PROGRESS_CHANGED:
            return result
        cache["concurrent"] = True


_PROGRESS_CHANGED = object()


async def _sync_page(ctx, rec, db, cache, *, view, filters, automatic):
    turns = rec["practices"]
    log = getattr(turns, "log", None)
    revision = log.revision if log is not None else 0
    cursor, unfinished, failure, staging = db.progress(include_failure=True, include_staging=True)
    resuming = {}
    if not automatic or log is None or db.private or db.transient:
        failure = None
    if failure:
        cache["range_failure"] = True
    if log is None:
        # A checkpoint owns a detached prefix. Rebuild its transient passage mapping
        # from that prefix only, reusing vectors from this branch across decisions.
        changes = {str(turn["practice_id"]): turn for turn in turns}
        docs = memory_documents(ctx, rec, turns, view, filters or {}, snapshot=True)
    else:
        changes = log.changes("practice", cursor)
        for owner in unfinished:
            if owner not in changes:
                changes.update(log.read("practice", owner))
                resuming[owner] = unfinished[owner]
        cache.update(revision=revision, changed=len(changes))
        if cursor == revision and not changes and not failure:
            return
        docs = memory_documents(ctx, rec, changes.values(), "exchange", {})
    positions = {}
    ranges = _ordered_ranges(db, docs, resuming, positions)
    completed = _processed(ctx, db, rec, log, cursor, changes, docs, resuming, unfinished, staging)
    short = {k: v.get("retrieval", v["text"]) for k, v in docs.items()
             if not v["origin"].get("excerpt") and str(v["origin"]["number"]) not in resuming}
    reused = {k: db.content_key(short.pop(k)) for k in completed if k in short}
    keys = await index_documents(ctx, db, short, cache)
    keys.update(reused)
    defer = getattr(getattr(ctx, "runtime", None), "defer_index", None)
    if db.private or db.transient or log is None:
        defer = None
    if ranges:
        background = cache.get("concurrent") or defer and _run_queries.get() is not None
        tokens, known = await _range_batch(ctx, db, ranges, cache, background=background, completed=completed)
        keys.update(tokens)
    intervals, remaining = {}, {}
    rows = []
    for key in keys:
        doc = docs[key]
        origin = doc["origin"]
        owner = origin["number"]
        turn = changes[str(owner)]
        operations = [turn.get("tool"), *turn.get("executed", [])]
        row = (key, owner, keys[key], origin["view"], True, operations, origin)
        if key in ranges and keys[key] not in known:
            groups = intervals.setdefault(str(owner), [])
            position = positions[key]
            if groups and groups[-1][1] == position + 1:
                groups[-1][1] = position
            else:
                groups.append([position, position])
            remaining.setdefault((owner, keys[key]), (ranges[key], []))[1].append(row)
        else:
            rows.append(row)
    pending = {k: _frontier(v) for k, v in intervals.items()}
    # Rebuild only a genuinely changed owner. A resumed suffix must not erase its completed prefix.
    if db.update({}, expected=cursor, revision=revision, owners=[int(k) for k in changes if k not in resuming],
                 passages=rows, expected_pending=unfinished, pending=pending, observe_progress=True,
                 seen_failure=failure, expected_staging=staging):
        return _PROGRESS_CHANGED
    if pending:
        counts = {k: v if isinstance(v, int) else v["count"] for k, v in pending.items()}
        cache.update(pending_ranges=sum(counts.values()), pending_owners=counts)
    if log is None:
        return docs
    if defer and (pending or unfinished):
        page = _pending_page(ctx, db, log.revision, cache["model_digest"], remaining, pending) if pending else None
        defer(rec["id"], page, identity=db.identity, endpoint=embedding_endpoint(ctx))


async def search_memory(ctx, rec, args, view, trace):
    scope = [rec["project"], rec["ticket"], rec["id"]]
    query = args["query"]
    log = getattr(rec.get("practices"), "log", None)
    revision = log.revision if log is not None else 0
    trace.update(population=0, selected=[], ranking_kind="vector", ranking=[])
    try:
        if not settings(ctx):
            raise graph.Gap(contract.text("vector_messages", "missing_model"))
        started = contract.now()
        # Reserve the gap between query and fresh short-record embeddings.
        # Selection and main inference run outside this scope.
        with _foreground(ctx):
            target, index = await memory_query(ctx, query, scope, trace, log.uid if log is not None else None)
            embedded = contract.now()
            trace["query_ms"] = round(1000 * (embedded - started))
            if log is not None:
                trace["journal"] = dict(id=log.uid, revision=revision)
            with index as db:
                if db.disabled:
                    trace["cache"]["hot_unavailable"] = True
                    raise graph.Gap(contract.text("lookup", "partial"))
                docs = await sync_memory(ctx, rec, db, trace["cache"], view=view,
                                         filters=args, automatic=trace.get("automatic"))
                automatic = trace.get("automatic")
                exact = "" if automatic else query.strip()
                take = max(policy.recall.index_page, policy.recall.candidates, policy.recall.archive)
                page = dict(args, _take=take, _skip=args.get("offset", 0))
                if automatic and (db.transient or db.private):
                    page.pop("_take")
                count, hits = db.ranking(target, view, page, exact, revision)
                if not automatic and hits:
                    db.warm([key for key, _, _ in hits[:policy.recall.archive]], revision)
                trace["cache"]["evicted"] = db.evicted
        trace["index_ms"] = round(1000 * (contract.now() - embedded))
        trace.update(passages=count, population=count)
        for i, (key, score, origin) in enumerate(hits, 1):
            row = dict(candidate=key, rank=i, **origin)
            if docs is not None:
                row["text"] = docs[key]["text"]
            if score is None:
                trace.update(ranking_kind="exact", population=count)
                trace.pop("passages", None)
                row["exact"] = True
            else:
                row.update(vector_rank=i, cosine=round(score, policy.recall.score_decimals))
            trace["ranking"].append(row)
        trace["selected"] = [row["candidate"] for row in trace["ranking"][:policy.recall.archive]]
        if automatic:
            def further():
                # Only page deeper if deduplication or current receipts exhausted this page.
                skip = len(hits)
                while skip < count:
                    _, more = db.ranking(target, view, dict(page, _skip=skip), revision=revision)
                    if not more:
                        break
                    for key, score, origin in more:
                        skip += 1
                        yield dict(origin, candidate=key, vector_rank=skip, cosine=round(score, policy.recall.score_decimals))
            return db, revision, further
    except _journal.WriteError:
        raise
    except graph.Gap as exc:
        trace.update(vector_error=str(exc), memory_failure="unavailable")
    except Exception as exc:
        logging.getLogger(__name__).exception("Memory lookup failed at journal revision %s", revision)
        trace.update(vector_error=contract.text("vector_messages", "lookup_failed"),
                     memory_failure="index" if isinstance(exc, ValueError) else "internal")


async def browse_memory(ctx, rec, args, view, trace):
    """List latest whole practices without asking the embedding index for a query."""
    docs = memory_documents(ctx, rec, rec.get("practices") or [], view, args, snapshot=True, browse=True)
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
    trace.update(collection="practices", ranking_kind="listing", population=len(docs), selected=selected,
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
        previous = content.previous_practice(turn)
        if not previous or previous >= turn["practice_id"]:
            return first or turn["practice_id"]
        if first and first < turn["practice_id"]:
            return first
        turn = decision_record(rec, previous)


def decision_record(rec, number):
    turns = rec.get("practices", [])
    if hasattr(turns, "get"):
        return turns.get(number, dict(practice_id=number))
    return next((t for t in reversed(turns) if t["practice_id"] == number), dict(practice_id=number))


def memory_scope(source):
    if source.get("caller"):
        return contract.text("recall", "memory_step" if source.get("active_checklist") else "memory_child",
                             caller=source["caller"]), False
    if source.get("input_kind") == "reflection" or source.get("active_checklist"):
        return contract.text("recall", "memory_reflection"), False
    root = bool(source.get("input_kind"))
    return contract.text("recall", "memory_root" if root else "memory_unknown"), root


def automatic_quote(passage, source, present, assignments):
    """The vector hit, selector passage and final quote must refer to the same original."""
    hit = dict(passage)
    kind = hit["origin"]
    if kind == "todo_assignment":
        brief = source.get("destination")
        step = source.get("todo", {}).get("role") == "step"
        if not step and brief and brief in assignments:
            return None
    if kind == "tool_receipt":
        invocation = hit["invocation"]
        if invocation in present:
            return None
        hit["observations"] = [invocation]
        hit["tool_record"] = content.join((hit.pop("caption", ""), hit["text"]))
    return hit


def _step_source(turn, brief, instruction):
    todo = turn["todo"]
    return brief, turn["active_checklist"], todo["goal"], todo["index"], instruction


def _new_range(seen, hit, source=None):
    """Only the same source can overlap. Text equality says nothing about authorship."""
    key = source or (hit["number"], hit["view"], hit["part"])
    start = hit.get("offset", 0)
    end = start + hit.get("limit", len(hit["text"]))
    intervals = seen.setdefault(key, [])
    if any(left < end and start < right for left, right in intervals):
        return False
    intervals.append((start, end))
    return True


def _memory_nominations(ranking, considered, further=None):
    """Alternate raw rank with unseen ranked origins, then unseen practice sides."""
    ranked, origins, distinct = enumerate(ranking), enumerate(ranking), enumerate(ranking)
    represented, sides = set(), set()
    stream = ranked
    while True:
        for index, hit in stream:
            if index in considered:
                continue
            origin = hit.get("origin")
            if not isinstance(origin, str) or not origin.strip():
                origin = None
            if stream is origins and (not origin or origin in represented):
                continue
            source = hit["number"], hit["view"]
            if stream is distinct and source in sides:
                continue
            row = considered[index] = _nomination(hit)
            yield hit, row
            if "position" in row:
                if origin:
                    represented.add(origin)
                sides.add(source)
                stream = origins if stream is ranked else ranked
                break
        else:
            if stream is ranked:
                if further:
                    known = {row["candidate"] for row in ranking}
                    for hit in further():
                        if hit["candidate"] in known:
                            continue
                        hit["rank"] = len(ranking) + 1
                        row = considered[len(ranking)] = _nomination(hit)
                        ranking.append(hit)
                        yield hit, row
                return
            stream = distinct if stream is origins else ranked


def _nomination(hit):
    return {k: hit[k] for k in ("rank", "number", "view", "origin", "cosine", "trigger", "vector_rank",
                                "lexical_rank", "part", "offset", "limit", "chars", "invocation") if k in hit}


async def _reheat(ctx, rec, page, trace, matches, audit):
    """Readmit only selected cold passages. Do not replay an old owner's full embedding workload."""
    db, revision, _ = page
    if db.private or db.transient:
        return
    keys = [f"practice/{r['number']}/{r['view']}/{r['part']}/{r['offset']}" for r in matches]
    audit["reheated"] = db.warm(keys, revision)
    cache = trace["cache"]
    if not cache.get("evicted") or audit["reheated"] == len(keys):
        return
    cold = {row["candidate"]: row for row in trace["ranking"]
            if "lexical_rank" in row and "vector_rank" not in row}
    passages, values = [], {}
    for key in reversed(keys):
        row = cold.get(key)
        if not row or str(row["number"]) in cache.get("pending_owners", {}):
            continue
        turn = decision_record(rec, row["number"])
        origin = {field: row[field] for field in ("number", "view", "part", "origin", "offset", "limit",
                                                   "chars", "source_time", "excerpt")}
        origin.update(status=turn["status"], operation=turn.get("operation", ""))
        token = db.content_key(row["text"])
        values[token] = row["text"]
        operations = [turn.get("tool"), *turn.get("executed", [])]
        passages.append((key, row["number"], token, row["view"], True, operations, origin))
    if passages:
        known = db.existing_known(values)
        missing = [token for token in values if token not in known]
        vectors = {}
        if missing:
            embeddings = await _foreground_embed(ctx, [values[t] for t in missing])
            await verify_model(ctx, cache)
            vectors = dict(zip(missing, embeddings, strict=True))
        audit["promoted"] = db.promote(vectors, passages, revision)


async def active_memory(ctx, rec, turn, query, *, parts=(), current_text=""):
    number = turn["practice_id"]
    filters = dict(query=query)
    prior_practices(rec, turn, filters)
    audit = turn["memory_lookup"] = dict(before=number, exclude_assignment=filters["exclude_assignment"],
                                         state="no_history", shown=[])
    if not rec.get("practices"):
        return []
    audit.update(current_query(query))
    if not query.strip():
        audit["state"] = "no_query"
        return []
    trace = dict(collection="practices", session=rec["id"], automatic=True)
    try:
        page = await search_memory(ctx, rec, filters, "exchange", trace)
        try:
            literal.hybrid(ctx, rec, filters, trace, _source_ranges)
        except _journal.WriteError:
            raise
        except Exception as exc:
            logging.getLogger(__name__).exception("Full text retrieval failed")
            trace["fulltext"] = dict(error=type(exc).__name__)
        for field in (*QUERY_TIMINGS, "cache", "passages", "journal", "memory_failure", "vector_error", "fulltext"):
            if field in trace:
                audit[field] = trace[field]
        if trace.get("vector_error"):
            audit["error"] = trace["vector_error"]
            if trace["fulltext"].get("error"):
                raise graph.Gap(trace["vector_error"])
        seen, candidates, descriptions, record = {}, [], [], {}
        returning = {part["number"] for part in parts if part["kind"] in ("done", "received") and part.get("number")}
        returning.update(number for part in parts if part["kind"] in ("result", "evidence")
                         for number in part.get("step_practices", ()))
        assignments = {part["invocation"] for part in parts if part["kind"] == "assignment" and part.get("invocation")}
        assignments.update(part["assignment_source"] for part in parts
                           if part["kind"] == "input" and part.get("assignment_source") and not part.get("excerpt"))
        if (parts and parts[0].get("assignment_source") in assignments and not parts[0].get("excerpt")
                and turn.get("active_checklist") and turn.get("todo", {}).get("role") == "step"):
            instruction = content.entry_trigger(current_text, parts[0], step=True)
            seen[_step_source(turn, parts[0]["assignment_source"], instruction)] = [(0, len(instruction))]
        present = {part["invocation"] for part in parts if part["kind"] in ("result", "evidence") and part.get("invocation")}
        audit["ranked"] = len(trace["ranking"])
        considered = {}
        for hit, row in _memory_nominations(trace["ranking"], considered, page[2] if page else None):
            if hit.get("origin") == "model_output" and hit["number"] in returning:
                row["excluded"] = "returning_batch"
                continue
            if hit["view"] == "output" and hit.get("status") not in (None, "done"):
                row["excluded"] = "unfinished"
                audit["omitted_submissions"] = audit.get("omitted_submissions", 0) + 1
                continue
            try:
                original = window.candidate(ctx, hit, trace, record=record)
                source = record.get("turn") if record.get("number") == str(hit["number"]) else None
                source = source or decision_record(rec, hit["number"])
                passage = automatic_quote(original, source, present, assignments)
            except (graph.Gap, KeyError) as exc:
                row.update(excluded="unavailable", error=str(exc))
                continue
            if passage and passage["part"] == "user_input" and (raw := content.user_message(source)):
                start = passage["offset"]
                if (len(raw) != passage["chars"] or start < 0 or start + passage["limit"] > len(raw)
                        or raw[start:start + passage["limit"]] != passage["text"]):
                    row["excluded"] = "missing_source"
                    continue
            if not passage:
                row["excluded"] = "returned_receipt" if hit["view"] == "output" else "returning_batch"
                continue
            text = passage["text"]
            step = None
            if (passage["origin"] == "todo_assignment" and source.get("active_checklist")
                    and source.get("todo", {}).get("role") == "step"):
                brief = next((p.get("assignment_source") for p in source["input_map"]["parts"]
                              if p["kind"] == "input"), None)
                if brief:
                    # A step may span several hits. Compare its complete question before testing overlap.
                    instruction = text
                    if passage.get("excerpt"):
                        key = passage["view"], passage["part"]
                        instruction = record.get("bodies", {}).get(key) if record.get("turn") is source else None
                        if instruction is None:
                            original = window.memory_sources(ctx, rec["id"], source, "input", sources=rec.get("sources"))
                            instruction = next((item["body"] for item in original if item["part"] == passage["part"]), None)
                            if instruction is None:
                                row["excluded"] = "missing_source"
                                continue
                    step = _step_source(source, brief, instruction)
            if not text.strip() or not _new_range(seen, passage, step):
                row["excluded"] = "duplicate" if text.strip() else "empty"
                continue
            stamp = window.observation_time(source, hit["view"])
            current = turn.get("started_at")
            if stamp is not None:
                passage["observed_at"] = contract.iso(stamp)
                if current is not None and current >= stamp:
                    passage["elapsed_seconds"] = int(current) - int(stamp)
            position = row["position"] = len(candidates) + 1
            scope, root = memory_scope(source)
            passage.update(position=position, scope=scope, root_scope=root,
                           status=hit.get("status") or source.get("status") or contract.text("memory_labels", "unknown"))
            preview = dict(origin=passage["origin"], practice=hit["number"], scope=passage["scope"],
                           description=passage.get("tool_record", text))
            if passage.get("excerpt") or ("limit" in passage and "chars" in passage
                                          and passage["limit"] < passage["chars"]):
                passage["excerpt"] = True
                preview.update(offset=hit["offset"], chars=hit["chars"])
            descriptions.append(preview)
            candidates.append(passage)
            if len(candidates) >= policy.recall.candidates:
                break
        audit["ranked"] = len(trace["ranking"])
        audit["candidates"] = [considered[index] for index in sorted(considered)]
        if not candidates:
            missing = any(r.get("excluded") in ("missing_source", "unavailable") for r in audit["candidates"])
            audit.update(state="unavailable" if missing else "no_new_text", selected=0)
            return []
        selected = await select_recall(ctx, "memory", query, descriptions, audit)
        if not selected:
            audit.update(state="selection_unavailable" if selected is None else "none_selected", selected=0)
            return []
        matches = [candidates[position - 1] for position in selected]
        if page:
            try:
                await _reheat(ctx, rec, page, trace, matches, audit)
            except _journal.WriteError:
                raise
            except Exception as exc:
                audit["warm_error"] = type(exc).__name__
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
        if pending := trace.get("cache", {}).get("pending_ranges"):
            page["indexing"] = contract.text("recall", "pending_ranges", count=pending)
        if trace.get("vector_error"):
            page["related_error"] = contract.text("vector_messages", "unavailable")
            return page
        leads = prior_user_leads(ctx, rows, trace, page["start"])
        exact = {row["turn"] for row in page["matches"]}
        page["user_leads"] = [r for r in leads if r["turn"] not in exact]
    except _journal.WriteError:
        raise
    except Exception:
        page["related_error"] = contract.text("vector_messages", "unavailable")
    return page


async def find_memory(ctx, rec, args, session):
    """Literal originals span range boundaries and do not require a vector or selector."""
    args = dict(args)
    if not isinstance(args.get("query"), str) or not args["query"]:
        raise graph.Gap(contract.text("lookup", "query"))
    scope = {k: args[k] for k in ("source", "since", "until") if k in args}
    literal.filters(ctx, args)
    try:
        prior_practices(rec, decision_record(rec, session["practice_id"]), args)
        scope.update(before=args["before"], exclude_assignment=args["exclude_assignment"])
        info = literal.lookup(ctx, rec, args, _source_ranges, automatic=False)
    except _journal.WriteError:
        raise
    except Exception as exc:
        logging.getLogger(__name__).exception("Literal Memory lookup incomplete")
        raise graph.Gap(contract.text("lookup", "text_failed")) from exc
    for hit in info["matches"]:
        hit["observed_at"] = contract.iso(hit.pop("source_time"))
    offset = args.get("offset", 0)
    end = offset + len(info["matches"])
    info.update(offset=offset, next_offset=end if end < info["total"] else None,
                filters=scope, query=args["query"], guidance=contract.text("lookup", "find_scope"))
    return info


async def lookup(ctx, rec, args, session, invocation):
    args = dict(args)
    view = args.pop("view", "exchange")
    if view not in ("exchange", "input", "output"):
        raise graph.Gap(contract.text("lookup", "view"))
    extra = sorted(set(args) - {"query", "before", "tool", "source", "since", "until", "offset"})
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
                 filters=dict(view=view, **{k: v for k, v in args.items() if k != "query"}))
    literal.filters(ctx, args)
    if query.strip():
        await search_memory(ctx, rec, args, view, trace)
    else:
        await browse_memory(ctx, rec, args, view, trace)
    trace.pop("issuer")
    info = labels.record_search(ctx, session, trace, session.get("search_id", session["practice_id"]), invocation)
    info["filters"] = trace["filters"]
    if query.strip() and "passages" in trace:
        end = args.get("offset", 0) + len(info["matches"])
        info["population"] = trace["passages"]
        info["next_offset"] = end if end < info["population"] else None
    if pending := trace.get("cache", {}).get("pending_ranges"):
        info["indexing"] = contract.text("recall", "pending_ranges", count=pending)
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
    if trace.get("vector_error") or any(trace.get("cache", {}).get(k)
                                      for k in ("pending_ranges", "range_failure", "evicted")):
        info["observation"] = contract.text("lookup", "partial")
    elif not trace.get("ranking") and trace.get("passages"):
        info["observation"] = contract.text("lookup", "end")
    elif not trace.get("population"):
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
                scope["earlier_user_turns"] = indexed
        return scope
    return {}


def bind_memory(ctx, turn, item, session):
    """Freeze the practice address before a child runs or a later page is requested."""
    if (item["name"] != "memory" or item["arguments"].get("action") != "read"
            or not {"search", "index"}.intersection(item["arguments"])):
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
    row = rows[index - 1]
    number = row.get("number")
    if type(number) is not int or not 0 < number < turn["practice_id"]:
        raise graph.Gap(contract.text("read_archive", "stale_index"))
    # Both a visible quote and a saved search rank identify a specific original.
    if row.get("view") not in ("input", "output"):
        raise graph.Gap(contract.text("read_archive", "stale_index"))
    args.setdefault("view", row["view"])
    if (args.get("view") == row.get("view") and row.get("part") and
            (row["part"] in ("user_input", "todo_assignment", "model_output") or row.get("invocation"))):
        args["part"] = row["part"]
    reference = {k: v for k, v in item["arguments"].items() if k in ("search", "index", "view")}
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
        if view == "input" and part == "user_input" and (message := content.user_message(turn)):
            return dict(number=key, view=view, part=part, source_practice_status=turn["status"],
                        origin="user_input", **archive_scope(rec, turn, view)), message
        if view == "output" and "/public/" in part:
            fields = literal.public_tool_fields(ctx, turn, part)
            if part in fields:
                return dict(number=key, view=view, part=part, source_practice_status=turn["status"],
                            origin="tool_receipt", **archive_scope(rec, turn, view)), fields[part]
        receipt = (turn.get("observations") or {}).get(part) if view == "output" else None
        if (isinstance(receipt, dict) and receipt.get("number", key) == key
                and receipt.get("invocation", part) == part and receipt.get("ref")):
            return dict(number=key, view=view, part=part, source_practice_status=turn["status"],
                        origin="tool_receipt", invocation=part,
                        receipt_status=contract.receipt_status(receipt)), window.resolve(ctx, receipt["ref"])
        if (part in ("user_input", "todo_assignment", "model_output")
                or any(part.startswith(key + "/") for key, _ in content.recorded_receipts(turn))):
            for item in window.memory_sources(ctx, rec["id"], turn, view, sources=rec.get("sources")):
                if item["part"] == part:
                    origin = dict(number=key, view=view, part=part, source_practice_status=turn["status"],
                                  origin=item["origin"], **archive_scope(rec, turn, view))
                    if invocation := item.get("invocation"):
                        origin["invocation"] = invocation
                    return origin, item["body"]
        parts = window.experience(ctx, rec["id"], turn)
        fields = parts[view]
        if part == "digest":
            effects = list(window.receipt_facts(ctx, turn))
            records = content.digests(turn, parts, policy.recall.digest_chars, effects=effects)
            value = records[view]
            if not value:
                raise graph.Gap(contract.text("read_archive", "unknown_part", view=view, number=key,
                                              part=encode(ctx, part), value=list(fields)))
            origin = dict(number=key, view=view, source_practice_status=turn.get("status"), part=part,
                          **archive_scope(rec, turn, view))
            if view == "output":
                origin.update(origin="model_output", tool_record=content.tool_record(turn, effects))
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
