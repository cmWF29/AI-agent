"""Prior project documents. Keep authored text separate from ticket practice."""

import re
import struct

from hive_policy import knowledge_path, knowledge_revision, policy, project_record_path

from . import _contract, _graph, _inputs, _journal, _recall, _rerank


MODULE = "agent/projects"


def text(key, **fields):
    return _contract.text("knowledge", key, **fields)


def read(ctx, project):
    result = ctx.api.call("store.read", dict(module=MODULE, path=knowledge_path(project)), caller=None)
    value = result.get("value")
    if (result.get("ok") is False or result.get("bad")
            or (result.get("exists") or value is not None) and
            (not isinstance(value, dict) or value.get("project") != project)):
        raise _graph.Gap(text("unavailable"))
    if value:
        sources = value.get("sources")
        if (not isinstance(sources, list) or type(value.get("width")) is not int or value["width"] < 1
                or type(value.get("version")) is not int or value["version"] < 1
                or any(not isinstance(row, dict) or not valid_name(row.get("name"))
                       or not isinstance(row.get("text"), str) or not row["text"].strip() for row in sources)
                or len({row["name"] for row in sources}) != len(sources)
                or not value.get("revision")):
            raise _graph.Gap(text("unavailable"))
    return value


def valid_name(name):
    return (isinstance(name, str) and name.isprintable() and name == name.strip()
            and not any(c in name for c in "/\\:") and name.lower().endswith((".txt", ".md")))


def segments(doc):
    width = doc["width"]
    for position, source in enumerate(doc["sources"], 1):
        body, line = source["text"], 1
        for page, start in enumerate(range(0, len(body), width), 1):
            raw = body[start:start + width]
            yield dict(name=source["name"], ref=text("reference", version=doc["version"],
                       number=position, page=page), start=start, end=start + len(raw),
                       first=line, last=line + raw[:-1].count("\n"), body=raw)
            line += raw.count("\n")


def searchable(row):
    return text("document", **row)


def reusable(ctx, old, digest, rows):
    if not old or not old.get("dimensions"):
        return {}
    size = old["dimensions"]
    store = _recall._vector_store(ctx, "knowledge", {}, size, digest, [old["project"], old["revision"]])
    store.existing = True
    try:
        with store as db:
            keys = {db.content_key(_recall.vector_key_text(ctx, row)): row for row in rows}
            return {keys[key]: struct.unpack(f"<{size}f", blob) for key, blob in db.embeddings(keys).items()}
    except Exception:
        # Missing index, changed embedding identity or corrupted cache. Rebuild
        # from the original text on import; never reuse a different identity.
        return {}


async def prepare(ctx, doc, old):
    # A new vector generation is publishable only after the entire import embeds.
    if not doc["sources"]:
        return None, {}
    digest = await _recall.fingerprint(ctx)
    if not digest:
        raise _graph.Gap(text("unavailable"))
    rows = dict.fromkeys(searchable(row) for row in segments(doc))
    vectors = reusable(ctx, old, digest, rows)
    rows = [row for row in rows if row not in vectors]
    batch = policy.recall.embedding_batch
    for start in range(0, len(rows), batch):
        chunk = rows[start:start + batch]
        vectors.update(zip(chunk, await _recall.embed(ctx, chunk), strict=True))
    await _recall.verify_model(ctx, {"model_digest": digest})
    doc["dimensions"] = len(next(iter(vectors.values())))
    return digest, vectors


def commit(ctx, record, old, doc, digest, vectors):
    project, revision = record["id"], doc["revision"]
    with ctx.storage.claim(MODULE, project) as acquired:
        current = ctx.api.call("store.read", dict(module=MODULE,
            path=project_record_path(ctx.cfg, project)), caller=None).get("value")
        if not acquired or current != record or current.get("archived") or read(ctx, project) != old:
            raise ValueError("Project or documents changed. Reload the library.")
        try:
            if vectors:
                dimensions = len(next(iter(vectors.values())))
                with _recall._vector_store(ctx, "knowledge", {}, dimensions, digest, [project, revision]) as db:
                    db.update({db.content_key(_recall.vector_key_text(ctx, key)): vector for key, vector in vectors.items()})
            result = ctx.api.call("store.cas", dict(module=MODULE, path=knowledge_path(project),
                                                   expected=old, value=doc), caller=None)
            if not result.get("ok"):
                raise ValueError("Document changes were not saved. Reload the library.")
        finally:
            # If a write failed, including indeterminate acknowledgements, retain
            # the generation named by storage. An unreadable record aborts pruning.
            live = read(ctx, project)
            keep = live["revision"] if live and live["sources"] else None
            ctx.storage.prune_knowledge(project, keep_revision=keep)


async def manage(ctx, record, change, check):
    if not record:
        raise ValueError("Select a project to manage its documents.")
    project = record["id"]
    try:
        old = read(ctx, project)
        # Storage verifies the project, revision and every source together.
        # Owner-side edits compare its digest without serializing every book.
        revision = check(ctx, change, [record, (old or {}).get("revision")])
        sources = list((old or {}).get("sources", ()))
        if not change:
            rows = [dict(name=s["name"], chars=len(s["text"]),
                         ref=text("reference", version=old["version"], number=i, page=1))
                    for i, s in enumerate(sources, 1)]
            return dict(revision=revision, result=dict(sources=rows, archived=bool(record.get("archived"))))
        action = change["action"]
        if action == "search":
            query = (change.get("query") or "").strip()
            if not query:
                raise ValueError("Enter a query or reference.")
            return dict(revision=revision, result=dict(content=await lookup(ctx, old, query)))
        name = change.get("name") or ""
        if not valid_name(name):
            raise ValueError("Use a plain .txt or .md file name without a path.")
        index = next((i for i, row in enumerate(sources) if row["name"] == name), len(sources))
        if action == "remove" and index < len(sources):
            sources.pop(index)
        elif action == "save" and (change.get("text") or "").strip():
            sources[index:index + 1] = [dict(name=name, text=change["text"])]
        else:
            raise ValueError("Import nonempty UTF-8 text or remove a current document.")
        doc = dict(project=project, version=(old or {}).get("version", 0) + 1,
                   sources=sources, width=policy.recall.knowledge_chars)
        doc["revision"] = knowledge_revision(project, doc["version"], sources, doc["width"])
        digest, vectors = await prepare(ctx, doc, old)
        commit(ctx, record, old, doc, digest, vectors)
        return dict(revision=revision, result=dict(saved=True))
    except _graph.Gap as exc:
        raise ValueError(str(exc)) from exc


async def select(ctx, doc, query, audit):
    project, revision = doc["project"], doc["revision"]
    audit.update(query=query, version=doc["version"], state="unavailable")
    try:
        target, index = await _recall.vector_queries(ctx, query, "knowledge", audit, journal=[project, revision])
    except _journal.WriteError:
        raise
    except Exception as exc:
        raise _graph.Gap(text("unavailable")) from exc
    rows = list(segments(doc))
    try:
        index.existing = not _journal.is_private()
        with index as db:
            if _journal.is_private():
                await _recall.index_documents(ctx, db, {i: searchable(row) for i, row in enumerate(rows)}, audit["cache"])
            keys = [db.content_key(_recall.vector_key_text(ctx, searchable(row))) for row in rows]
            known = db.known(keys)
            audit["cache"]["hits"] = len(known)
            scores = db.scores(target, set(known.values()))
            ranked = sorted(range(len(rows)), key=lambda i: -scores[known[keys[i]]])
            choices = [rows[i] for i in ranked[:policy.recall.candidates]]
            audit["candidates"] = [row["ref"] for row in choices]
    except _journal.WriteError:
        raise
    except Exception as exc:
        raise _graph.Gap(text("index")) from exc
    audit["rerank"] = {}
    selected = await _rerank.rerank_documents(ctx, query, [searchable(row) for row in choices], audit["rerank"])
    heads = ctx.api.call("store.read_heads", dict(module=MODULE, requests=[dict(path=knowledge_path(project))],
                                                fields=["revision"]), caller=None)
    if (selected is None or not heads.get("items")
            or heads["items"][0]["fields"].get("revision") != revision):
        raise _graph.Gap(text("unavailable"))
    audit.update(state="ranked", selected=selected)
    return [choices[n - 1] for n in selected]


async def automatic(ctx, project, query, turn):
    if not project or not query:
        return []
    try:
        doc = read(ctx, project)
        if not doc or not doc["sources"]:
            return []
        audit = turn["knowledge_lookup"] = {}
        selected = await select(ctx, doc, query, audit)
        return selected[:policy.recall.automatic_knowledge]
    except _journal.WriteError:
        raise
    except Exception:
        turn.setdefault("knowledge_lookup", {}).update(state="unavailable")
        return []


def render(rows, *, evidence=None):
    """Bind each returned body to its position in this response before adding reader instructions."""
    result = text("begin")
    for row in rows:
        quote, [span] = _contract.annotated("knowledge", "quote", {"body"}, **row)
        if evidence is not None:
            evidence["matched"] = True
            evidence.setdefault("sources", []).append(dict(
                ref=row["ref"], name=row["name"], start=len(result) + span["start"], length=span["length"]))
        result += quote
    return result + text("end")


def quotes(focus, messages, mapped):
    if rows := focus.get("knowledge"):
        _inputs.insert_reference(messages, mapped, "knowledge_quote", render(rows).rstrip("\n"))


async def lookup(ctx, doc, query, *, evidence=None):
    if not doc or not doc["sources"]:
        if evidence is not None:
            evidence["matched"] = False
        return text("empty")
    if query == "*":
        return "\n".join(text("source", name=row["name"],
                              ref=text("reference", version=doc["version"], number=i, page=1))
                         for i, row in enumerate(doc["sources"], 1))
    if re.fullmatch(_contract.section("knowledge")["reference_pattern"], query):
        current = None
        for row in segments(doc):
            if current:
                return render([current], evidence=evidence) + (text("next", ref=row["ref"]) if row["name"] == current["name"] else "")
            if row["ref"] == query:
                current = row
        if current:
            return render([current], evidence=evidence)
        raise _graph.Gap(text("stale"))
    selected = await select(ctx, doc, query, {})
    if evidence is not None:
        evidence["matched"] = bool(selected)
    return render(selected, evidence=evidence) if selected else text("no_match")
