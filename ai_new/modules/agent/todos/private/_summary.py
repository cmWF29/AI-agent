"""Ticket-scoped model interpretations. The input digest always belongs to its speaker."""

from hive_policy import policy
from contextlib import contextmanager
from contextvars import ContextVar

from . import _content as content
from . import _contract as contract
from . import _journal
from . import _graph as graph


MODULE = "agent/logs"
_snapshots = ContextVar("summary_snapshots", default=None)
SCHEMA = dict(type="object", properties=dict(durable=dict(type="boolean"), task=dict(type="string"),
                                             outcome=dict(type="string")),
              required=["durable", "task", "outcome"], additionalProperties=False)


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
    labels = contract.section("user")
    key = dict(format="authored-input-and-decoded-decision", digest_chars=policy.recall.digest_chars,
               memory_labels=contract.section("memory_labels"),
               input_labels={k: labels[k] for k in ("root", "legacy_root", "child", "input", "end", "field")})
    if name:
        llm = ctx.cfg.get("llm") or {}
        config = llm if name == "default" else llm.get("profiles", {}).get(name, {})
        if name == "pc" and ctx.cfg.get("pc_route") in ("local", "relay"):
            config = {k: v for k, v in config.items() if k not in ("base_url", "timeout")}
            key["managed_pc"] = True
            key["thinking"] = local_options(ctx, name).get(
                "local_think", llm.get("ollama_reasoning_effort", {}).get(config.get("model")))
        key["material"] = "mapped-receipts"
        key.update(profile=name, model_config=config, templates=contract.section("summary"), schema=SCHEMA,
                   chars=policy.recall.summary_chars, material=policy.recall.summary_material,
                   receipt=policy.recall.summary_receipt_chars)
    return fingerprint(key)


def material(turn, parts, records):
    return content.material(turn, parts, records, policy.recall.summary_material, policy.recall.summary_receipt_chars)


def _read(ctx, uid):
    private = _journal.private_vectors()
    if private is not None:
        return private.get(("summary", uid))
    row = _window().call(ctx, "store.read", module=MODULE, path=store_path(uid))
    return row.get("value") if isinstance(row, dict) else None


def _matches(value, signature):
    return (isinstance(value, dict) and value.get("signature") == signature
            and isinstance(value.get("rows"), dict) and type(value.get("revision")) is int)


def read_rows(ctx, uid):
    if not uid or not profile(ctx):
        return {}
    cache = _snapshots.get()
    if cache is not None and uid in cache:
        return cache[uid]
    value = _read(ctx, uid)
    return value["rows"] if _matches(value, identity(ctx)) else {}


def uid_for(rec):
    if _journal.is_private():
        return rec["id"]
    return getattr(getattr(rec.get("practices"), "log", None), "uid", None)


def parse(ctx, text, limit):
    """Only an explicit boolean can decide whether the model wants a summary."""
    raw = text.strip()
    if raw.startswith("```json") and raw.endswith("```"):
        raw = raw.removeprefix("```json").removesuffix("```").strip()
    try:
        record = contract.codec().loads(raw)
    except (ValueError, RecursionError):
        return None
    if not isinstance(record, dict) or set(record) != SCHEMA["properties"].keys():
        return None
    durable, task, outcome = record["durable"], record["task"], record["outcome"]
    if type(durable) is not bool or not isinstance(task, str) or not isinstance(outcome, str):
        return None
    if not durable:
        return False, "", ""
    task = content.clip(content.compact(task), limit)
    outcome = content.clip(content.compact(outcome), limit)
    if not (task or outcome):
        return None
    try:
        (task + outcome).encode("utf-8")
    except UnicodeEncodeError:
        return None
    return True, task, outcome


def describe(item):
    if not item["durable"]:
        return ""
    return "\n".join(contract.text("summary", label, **{key: item[key]})
                     for key, label in (("task", "purpose"), ("outcome", "outcome")) if item[key])


async def request(ctx, profile_name, turn, material_text, stats):
    system = contract.text("summary", "system", chars=policy.recall.summary_chars)
    user = contract.text("summary", "user", number=str(turn["practice_id"]),
                         status=turn["status"], material=material_text)
    payload = dict(llm_profile=profile_name,
                   **local_options(ctx, profile_name),
                   response_format=dict(type="json_schema", json_schema=dict(schema=SCHEMA)),
                   messages=[dict(role="system", content=system), dict(role="user", content=user)])
    _journal.require_owner()
    start = contract.now()
    stats["calls"] += 1
    try:
        result = await ctx.api.acall("llm.chat", payload, caller=None)
    except Exception:
        return None
    finally:
        stats["request_ms"].append(round((contract.now() - start) * 1000))
    if not isinstance(result, dict):
        return None
    usage = result.get("usage") or {}
    if usage:
        stats["reported_usage"].append({k: usage[k] for k in ("prompt_tokens", "completion_tokens",
                                          "total_tokens", "cache_hit_tokens", "cache_miss_tokens")
                                        if type(usage.get(k)) is int})
    if result.get("ok") is False or not isinstance(result.get("content"), str):
        return None
    return parse(ctx, result["content"], policy.recall.summary_chars)


def _save(ctx, uid, old, value):
    private = _journal.private_vectors()
    if private is not None:
        private["summary", uid] = value
        return True
    for _ in range(policy.recall.summary_attempts):
        _journal.require_owner()
        result = ctx.api.call("store.cas", dict(module=MODULE, path=store_path(uid),
                                               expected=old, value=value), caller=None)
        if result.get("ok"):
            return True
        if not result.get("conflict"):
            return False
        old = result.get("current")
        if not _matches(old, value["signature"]) or old["revision"] > value["revision"]:
            return False
        if old["revision"] == value["revision"]:
            # A concurrently saved interpretation is already referenced by the other reader.
            return old == value
    return False


def _changes(log, rec, cached, retry):
    if log is None:
        # Each branch owns its material, including any practice rewritten after a child returns.
        return {str(t["practice_id"]): t for t in rec["practices"]}
    previous = cached["revision"] if cached else 0
    changes = {} if previous == log.revision else log.changes("practice", previous)
    for key in retry - changes.keys():
        changes.update(log.read("practice", key))
    return changes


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
    cached = old if _matches(old, signature) and old["revision"] <= revision else None
    rows = dict(cached["rows"]) if cached else {}
    stats = dict(profile=name, generated=0, cached=0, failed=0, calls=0, request_ms=[], reported_usage=[])
    retry = {key for key, row in rows.items() if row.get("error")}
    changes = _changes(log, rec, cached, retry)
    for number, turn in changes.items():
        if not turn.get("input_ref") or turn.get("status") != "done":
            rows.pop(number, None)
            continue
        parts = _window().experience(ctx, rec["id"], turn)
        records = content.digests(turn, parts, policy.recall.digest_chars)
        body = material(turn, parts, records)
        key = fingerprint(body)
        if number not in retry and rows.get(number, {}).get("hash") == key:
            continue
        result = await request(ctx, name, turn, body, stats)
        if result is None:
            stats["failed"] += 1
            rows[number] = dict(hash=key, error="unavailable")
            continue
        durable, task, outcome = result
        rows[number] = dict(hash=key, durable=durable, task=task, outcome=outcome,
                            profile=name, generated_at=contract.iso(contract.timestamp()))
        stats["generated"] += 1
    generation = cached["generation"] if cached else contract.timestamp()
    value = dict(signature=signature, generation=generation, revision=revision, rows=rows)
    if old != value and not _save(ctx, uid, old, value):
        raise graph.Gap(contract.text("journal_errors", "summary"))
    if (cache := _snapshots.get()) is not None:
        cache[uid] = rows
    stats["generation"] = generation
    stats["inference_ms"] = sum(stats.pop("request_ms"))
    stats["cached"] = len(rows) - stats["calls"]
    stats["elapsed_ms"] = round((contract.now() - start) * 1000)
    if stats["failed"]:
        # Failed revisions must never advance the cursor of the successful vector index.
        stats["fallback"] = fingerprint(sorted(key for key, item in rows.items() if item.get("error")))
    if trace is not None:
        trace["summaries"] = stats
    return rows
