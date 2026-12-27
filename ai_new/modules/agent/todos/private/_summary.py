"""Ticket-scoped compression for retrieval. The journal owns every source record."""

from hive_policy import policy
from contextlib import contextmanager
from contextvars import ContextVar

from . import _content as content
from . import _contract as contract
from . import _journal
from . import _graph as graph


MODULE = "agent/logs"
_snapshots = ContextVar("summary_snapshots", default=None)
SCHEMA = dict(type="object", properties=dict(task=dict(type="string"), outcome=dict(type="string")),
              required=["task", "outcome"], additionalProperties=False)


def excerpt_schema(sources=()):
    fields = dict(invocation=dict(type="string"), text=dict(type="string"))
    if sources:
        fields["invocation"]["enum"] = list(sources)
    item = dict(type="object", properties=fields, required=list(fields), additionalProperties=False)
    properties = dict(SCHEMA["properties"], excerpts=dict(type="array", items=item, uniqueItems=True))
    return dict(SCHEMA, properties=properties, required=list(properties))


def profile(ctx):
    name = (ctx.cfg.get("todos") or {}).get("summary_profile")
    return name.strip() if isinstance(name, str) and name.strip() else None


def local_options(ctx, name):
    if name == "pc" and ctx.cfg.get("pc_route") in ("local", "relay"):
        flag = ctx.cfg["todos"].get("summary_think")
        if type(flag) is bool:
            return dict(local_only=True, local_think=flag)
    return {}


@contextmanager
def snapshots():
    """Share one remote summary read across the views of this decision only."""
    token = _snapshots.set({})
    try:
        yield
    finally:
        _snapshots.reset(token)


def store_path(uid):
    return f"summaries/{uid}.yaml"


def _window():
    from . import _context
    return _context


def fingerprint(value):
    codec = contract.codec()
    return codec.digest(codec.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")))["hex"]


def identity(ctx):
    """One opaque configuration key for the summary file and the vector index."""
    name = profile(ctx)
    key = dict(format="authored-input-and-recorded-receipt-scope", digest_chars=policy.recall.digest_chars,
               receipt_flags=contract.input_policy()["receipt_flags"],
               material=policy.recall.summary_material, memory_labels=contract.section("memory_labels"))
    if name:
        llm = ctx.cfg.get("llm") or {}
        config = llm if name == "default" else llm.get("profiles", {}).get(name, {})
        if name == "pc" and ctx.cfg.get("pc_route") in ("local", "relay"):
            config = {k: v for k, v in config.items() if k not in ("base_url", "timeout")}
            key["managed_pc"] = True
            key["thinking"] = local_options(ctx, name).get(
                "local_think", llm.get("ollama_reasoning_effort", {}).get(config.get("model")))
        key["projection"] = "owned-and-received-observations"
        key["response"] = "public-json-with-receipt-excerpts"
        key.update(profile=name, model_config=config, templates=contract.section("summary"), schema=SCHEMA,
                   excerpt_schema=excerpt_schema(),
                   chars=policy.recall.summary_chars,
                   receipt=policy.recall.summary_receipt_chars)
    return fingerprint(key)


def material(turn, parts, records, *, ctx=None, sources=None):
    effects = records.get("effects")
    if effects is None:
        effects = list(_window().receipt_facts(ctx, turn)) if ctx is not None else ()
        if effects:
            records = content.digests(turn, parts, policy.recall.digest_chars, effects=effects)
    return content.material(turn, parts, records, policy.recall.summary_material, policy.recall.summary_receipt_chars,
                            effects, sources=sources)


def projection(ctx, turn, parts, records):
    sources = {}
    text = material(turn, parts, records, ctx=ctx, sources=sources)
    key = fingerprint(dict(practice=turn["practice_id"], status=turn["status"], text=text, sources=sources))
    return dict(text=text, sources=sources, hash=key)


def _read(ctx, uid):
    private = _journal.private_vectors()
    if private is not None:
        return private.get(("summary", uid))
    row = _window().call(ctx, "store.read", module=MODULE, path=store_path(uid))
    return row.get("value") if isinstance(row, dict) else None


def _matches(value, signature):
    return (isinstance(value, dict) and value.get("signature") == signature
            and isinstance(value.get("rows"), dict) and type(value.get("revision")) is int
            and isinstance(value.get("pending"), list) and type(value.get("pending_first")) is bool)


def snapshot_key(uid):
    """Use the journal identity or the private branch's Archive owner for request-local sharing."""
    if _journal.is_private():
        return uid, _journal.archive_id() or id(_journal.private_vectors())
    return uid


def read_rows(ctx, uid):
    if not uid or not profile(ctx):
        return {}
    cache = _snapshots.get()
    key = snapshot_key(uid)
    if cache is not None and key in cache:
        return cache[key]
    value = _read(ctx, uid)
    return value["rows"] if _matches(value, identity(ctx)) else {}


def uid_for(rec):
    if _journal.is_private():
        return rec["id"]
    return getattr(getattr(rec.get("practices"), "log", None), "uid", None)


def fields(record):
    """Check both decoded fields before normalizing whitespace."""
    task, outcome = record.get("task"), record.get("outcome")
    for value in (task, outcome):
        if not isinstance(value, str) or len(value) > policy.recall.summary_chars:
            return None
        if not contract.public_recall_text(value):
            return None
    task, outcome = content.compact(task), content.compact(outcome)
    if not (task or outcome):
        return None
    return task, outcome


def describe(task, outcome):
    return "\n".join(contract.text("summary", label, **{key: value})
                     for key, label, value in (("task", "purpose", task), ("outcome", "outcome", outcome)) if value)


def bind_excerpts(items, sources):
    """Map the model's choices to the actual public source, without caching receipt bytes."""
    if not isinstance(items, list):
        return None
    locations = []
    remaining = policy.recall.summary_chars
    for item in items:
        if not isinstance(item, dict) or item.keys() != {"invocation", "text"}:
            return None
        invocation, text = item["invocation"], item["text"]
        if (not isinstance(invocation, str) or invocation not in sources
                or not contract.public_recall_text(text) or not text.strip()):
            return None
        remaining -= len(text)
        source = sources[invocation]
        start = source["public"].find(text)
        if remaining < 0 or start < 0 or text not in source["visible"]:
            return None
        entry = dict(invocation=invocation, start=start, length=len(text))
        if entry in locations:
            return None
        locations.append(entry)
    return locations


def read_excerpts(item, sources):
    """Revalidate cached offsets against the same practice's current, bounded material."""
    locations = item.get("excerpts", [])
    if not isinstance(locations, list) or bool(sources) != ("excerpts" in item):
        return None
    excerpts = []
    for entry in locations:
        if not isinstance(entry, dict) or entry.keys() != {"invocation", "start", "length"}:
            return None
        invocation, start, length = entry["invocation"], entry["start"], entry["length"]
        if (not isinstance(invocation, str) or invocation not in sources
                or type(start) is not int or type(length) is not int):
            return None
        excerpts.append(dict(invocation=invocation, text=sources[invocation]["public"][start:start + length]))
    if sources and fingerprint(excerpts) != item.get("excerpt_hash"):
        return None
    return excerpts if bind_excerpts(excerpts, sources) == locations else None


async def request(ctx, profile_name, turn, projected, stats):
    sources = projected["sources"]
    system = contract.text("summary", "system", chars=policy.recall.summary_chars)
    if sources:
        system += "\n" + contract.text("summary", "excerpts", chars=policy.recall.summary_chars)
    user = contract.text("summary", "user", number=str(turn["practice_id"]),
                         status=turn["status"], material=projected["text"])
    response_schema = excerpt_schema(sources) if sources else SCHEMA
    payload = dict(llm_profile=profile_name,
                   **local_options(ctx, profile_name),
                   response_format=dict(type="json_schema", json_schema=dict(schema=response_schema)),
                   messages=[dict(role="system", content=system), dict(role="user", content=user)])
    _journal.require_owner()
    start = contract.now()
    stats["calls"] += 1
    stats["request"] = payload
    event = _journal.recall_event("summary")
    try:
        result = await ctx.api.acall("llm.chat", payload, caller=None)
    except _journal.WriteError:
        raise
    except Exception:
        stats["reason"] = "provider_error"
        return None
    finally:
        stats["request_ms"].append(round((contract.now() - start) * 1000))
    usage = _journal.reported_usage(result)
    if usage:
        stats["reported_usage"].append(usage)
        event["usage"] = usage
    record = contract.recall_object(result, response_schema, stats, "invalid_summary")
    if record is None:
        return None
    answer = fields(record)
    if answer is None:
        stats["reason"] = "invalid_summary"
        return None
    row = dict(task=answer[0], outcome=answer[1])
    if sources:
        locations = bind_excerpts(record["excerpts"], sources)
        if locations is None:
            stats["reason"] = "invalid_excerpts"
            return None
        row["excerpts"] = locations
        row["excerpt_hash"] = fingerprint(record["excerpts"])
    stats["response"] = result["content"]
    event["state"] = "answered"
    return row


def _save(ctx, uid, old, value, log, attempted):
    private = _journal.private_vectors()
    if private is not None:
        private["summary", uid] = value
        return value
    for _ in range(policy.recall.summary_attempts):
        _journal.require_owner()
        result = ctx.api.call("store.cas", dict(module=MODULE, path=store_path(uid),
                                               expected=old, value=value), caller=None)
        if result.get("ok"):
            return value
        if not result.get("conflict"):
            return None
        old = result.get("current")
        if not _matches(old, value["signature"]) or old["revision"] > value["revision"]:
            return None
        if old["revision"] == value["revision"]:
            # A concurrently saved interpretation is already referenced by the other reader.
            return old
        # Preserve a competing lookup's completed work unless the source changed after it read the journal.
        changed = log.changes("practice", old["revision"])
        carried = {key: item for key, item in old["rows"].items()
                   if key not in changed and isinstance(item, dict) and not item.get("error")}
        rows = dict(value["rows"], **carried)
        # Keep the writer's rotation for unchanged pending work. Our own failed attempt stays last.
        remaining = dict.fromkeys(key for key in value["pending"] if key not in carried)
        pending = []
        for key in old["pending"]:
            if key in changed:
                continue
            if key in remaining and key != attempted:
                pending.append(key)
                del remaining[key]
                if key in old["rows"]:
                    rows[key] = old["rows"][key]
            elif key in rows and not rows[key].get("error"):
                rows[key] = dict(rows[key], refreshed_at_revision=value["revision"])
        pending.extend(remaining)
        value = dict(value, generation=old["generation"], rows=rows,
                     pending=pending, pending_first=value["pending_first"] and bool(pending))
    return None


def _changes(log, rec, cached):
    if log is None:
        # Each branch owns its material, including any practice rewritten after a child returns.
        return {str(t["practice_id"]): t for t in rec["practices"]}
    previous = cached["revision"] if cached else 0
    return {} if previous == log.revision else log.changes("practice", previous)


def _practice_material(ctx, rec, turn):
    parts = _window().experience(ctx, rec["id"], turn)
    records = content.digests(turn, parts, policy.recall.digest_chars)
    return projection(ctx, turn, parts, records)


async def ensure(ctx, rec, trace=None):
    """Refresh the materialized summaries once per retrieval batch."""
    uid = uid_for(rec)
    name = profile(ctx)
    if not name or not uid:
        return {}
    start = contract.now()
    log = getattr(rec.get("practices"), "log", None)
    revision = log.revision if log is not None else len(rec["practices"])
    signature = identity(ctx)
    old = _read(ctx, uid)
    if isinstance(old, dict) and type(old.get("revision")) is int and old["revision"] > revision:
        raise graph.Gap(contract.text("journal_errors", "summary"))
    cached = old if _matches(old, signature) else None
    rows = {key: row for key, row in cached["rows"].items() if isinstance(row, dict)} if cached else {}
    stats = dict(profile=name, generated=0, cached=0, failed=0, calls=0, request_ms=[], reported_usage=[])
    pending = dict.fromkeys(cached["pending"]) if cached else {}
    changes = _changes(log, rec, cached)
    if log is None:
        rows = {key: row for key, row in rows.items() if key in changes}
        pending = dict.fromkeys(key for key in pending if key in changes)
    fresh = []
    for number, turn in changes.items():
        if not turn.get("input_ref") or turn.get("status") != "done":
            rows.pop(number, None)
            pending.pop(number, None)
            continue
        if number in pending:
            # A pending practice keeps its place. Its material is read afresh when dispatched.
            if log is not None:
                rows.pop(number, None)
            continue
        if number in rows:
            if rows[number].get("hash") == _practice_material(ctx, rec, turn)["hash"]:
                continue
        rows.pop(number, None)
        fresh.append(number)
    fresh.sort(key=int, reverse=True)
    queue = dict.fromkeys([*pending, *fresh])
    # Alternate only while both groups compete. The unserved arrivals keep their order at the tail.
    newest = bool(fresh) and not (cached and pending and cached["pending_first"])
    number = fresh[0] if newest else next(iter(queue), None)
    stats["cached"] = sum(not item.get("error") for item in rows.values())
    if number is not None:
        del queue[number]
        turn = changes.get(number) or log.read("practice", number)[number]
        stats["practice"] = turn["practice_id"]
        body = _practice_material(ctx, rec, turn)
        key = body["hash"]
        result = await request(ctx, name, turn, body, stats)
        if result is None:
            stats["failed"] += 1
            rows[number] = dict(hash=key, error=stats["reason"])
            queue[number] = None
        else:
            rows[number] = dict(result, hash=key,
                                profile=name, generated_at=contract.iso(contract.timestamp()))
            if number in pending:
                rows[number]["refreshed_at_revision"] = revision
            stats["generated"] += 1
    generation = cached["generation"] if cached else contract.timestamp()
    value = dict(signature=signature, generation=generation, revision=revision, rows=rows, pending=list(queue),
                 pending_first=newest and bool(pending))
    if old != value:
        saved = _save(ctx, uid, old, value, log, number)
        if saved is None:
            raise graph.Gap(contract.text("journal_errors", "summary"))
        if saved is not value:
            stats["concurrent"] = True
            rows, generation, queue = saved["rows"], saved["generation"], saved["pending"]
    if (cache := _snapshots.get()) is not None:
        cache[snapshot_key(uid)] = rows
    stats["generation"] = generation
    stats["inference_ms"] = sum(stats.pop("request_ms"))
    stats["pending"] = len(queue)
    stats["elapsed_ms"] = round((contract.now() - start) * 1000)
    if queue:
        stats["fallback"] = len(queue)
    if trace is not None:
        trace["summaries"] = stats
    return rows
