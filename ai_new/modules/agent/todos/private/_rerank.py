"""A local, independent choice among already eligible vector candidates."""

import asyncio
from contextlib import contextmanager
from contextvars import ContextVar

from hive_policy import policy
from . import _contract as contract
from . import _journal


_inventory = ContextVar("decision_inventory", default=None)


@contextmanager
def inventory_snapshot():
    token = _inventory.set({})
    try:
        yield
    finally:
        _inventory.reset(token)


def remember_inventory(url, rows):
    snapshot = _inventory.get()
    if snapshot is not None:
        snapshot[url] = rows


def validate(template, values):
    if contract.template_variables(template) != sorted(values):
        raise ValueError("Invalid selector template")


def request(profile, kind, query, candidates):
    lines = [contract.codec().dumps(item, ensure_ascii=False, separators=(",", ":")) for item in candidates]
    template = contract.template("recall", "selector")
    values = dict(query=query, candidates="\n".join(lines), collection=contract.text("selector_collections", kind))
    validate(template, values)
    text = template.substitute(values)
    numbers = dict(type="array", maxItems=len(candidates), uniqueItems=True,
                   items=dict(type="integer", enum=[item["number"] for item in candidates]))
    fields = dict(requested_capability=dict(type="string"), selected=numbers)
    schema = dict(type="object", properties=fields, required=list(fields), additionalProperties=False)
    return dict(local_only=True, llm_profile=profile, messages=[dict(role="user", content=text)],
                response_format=dict(type="json_schema",
                                     json_schema=dict(name=kind + "_selection", strict=True, schema=schema)))


async def fit(ctx, profile, kind, query, candidates, trace):
    """Measure the longest next batch without splitting a candidate or the query."""
    lo, hi = 0, len(candidates)
    count = hi
    choice = None
    while lo < hi:
        try:
            payload = request(profile, kind, query, candidates[:count])
        except (KeyError, TypeError, ValueError) as exc:
            trace.update(template="recall.selector",
                         reason="missing_template" if isinstance(exc, KeyError) else "invalid_template")
            return None
        size = await ctx.api.acall("llm.input_size", payload, caller=None)
        used, capacity = size.get("input_tokens"), size.get("capacity")
        if (not size.get("ok") or type(used) is not int or type(capacity) is not int
                or capacity <= 0 or used <= 0):
            trace["reason"] = size.get("code") or "size_unavailable"
            return None
        trace["measurements"].append(dict(count=count, capacity=capacity, input_tokens=used,
                                          method=size.get("method")))
        if used <= capacity - contract.output_reserve(capacity):
            lo, choice = count, payload
        else:
            hi = count - 1
        count = (lo + hi + 1) // 2
    trace["fitted"] = lo
    if choice is None:
        trace["reason"] = "context_length_exceeded"
    return choice


def selection(result, schema, trace):
    if not isinstance(result, dict):
        trace["reason"] = "invalid_provider_response"
        return None
    usage = result.get("usage") or {}
    trace["usage"] = {k: v for k, v in usage.items() if type(v) is int}
    trace["finish"] = result.get("finish")
    raw = result.get("content")
    if result.get("ok") is False:
        trace["reason"] = result.get("code") or "provider_error"
        return None
    if not isinstance(raw, str) or result.get("finish") != "stop" or result.get("tool_calls"):
        trace["reason"] = "incomplete_response"
        return None
    try:
        codec = contract.codec()
        choice = codec.loads(raw, object_pairs_hook=codec.distinct_fields)
    except (ValueError, RecursionError):
        trace["reason"] = "invalid_json"
        return None
    if not isinstance(choice, dict) or choice.keys() != schema["properties"].keys():
        trace["reason"] = "invalid_selection"
        return None
    phrase, picks = choice["requested_capability"], choice["selected"]
    numbers = schema["properties"]["selected"]
    if (not isinstance(phrase, str) or not isinstance(picks, list)
            or len(picks) > numbers["maxItems"]
            or any(type(n) is not int or n not in numbers["items"]["enum"] for n in picks)
            or len(set(picks)) != len(picks)):
        trace["reason"] = "invalid_selection"
        return None
    # A malformed or mixed-channel reply may contain private text.
    if "<think>" not in phrase.casefold() and "</think>" not in phrase.casefold():
        phrase.encode("utf-8")
        trace.update(response=raw, requested_capability=phrase)
    trace.update(state="selected", selected=picks)
    return picks


async def local_digest(ctx, profile):
    llm = ctx.cfg.get("llm", {})
    cfg = llm.get("profiles", {}).get(profile, {})
    url = cfg.get("base_url", "").rstrip("/")
    if url not in {f"http://{host}:{port}/v1" for host in ("localhost", "127.0.0.1")
                   for port in llm.get("ollama_ports", ())}:
        return None
    try:
        endpoint = url.removesuffix("/v1") + "/api/tags"
        rows = (_inventory.get() or {}).get(endpoint)
        if rows is None:
            reply = await ctx.api.acall("net.request", dict(url=endpoint, method="GET",
                                       timeout=policy.tickets.model_probe_seconds), caller=None)
            if not reply.get("ok"):
                return None
            rows = contract.codec().loads(reply["text"])["models"]
        for row in rows:
            if row.get("name") in (cfg["model"], cfg["model"] + ":latest"):
                return row.get("digest")
    except Exception:
        return None


async def choose_batch(ctx, kind, query, candidates, options, trace, cache):
    """None means the selector was unavailable. An empty list is a valid decision."""
    trace.update(state="unavailable", measurements=[])
    started = contract.now()
    try:
        payload = await fit(ctx, options["profile"], kind, query, candidates, trace)
        if payload is None:
            return None
        _journal.require_owner()
        payload["local_think"] = options["think"]
        trace["request"] = payload
        schema = payload["response_format"]["json_schema"]["schema"]
        digest = None
        if cache is not None and cache.get("signature") == payload:
            digest = await local_digest(ctx, options["profile"])
            if digest and cache["digest"] == digest:
                trace.update(cache["selection"], reused=True)
                return trace["selected"]
        _journal.require_owner()
        if cache is not None and cache.get("signature") != payload:
            result, digest = await asyncio.gather(ctx.api.acall("llm.chat", payload, caller=None),
                                                  local_digest(ctx, options["profile"]))
        else:
            result = await ctx.api.acall("llm.chat", payload, caller=None)
        picks = selection(result, schema, trace)
        if digest and picks is not None:
            cache.update(signature=payload, digest=digest, selection={k: trace[k] for k in
                         ("response", "requested_capability", "selected", "state") if k in trace})
        return picks
    except _journal.WriteError:
        raise
    except Exception as exc:
        trace["reason"] = type(exc).__name__
        return None
    finally:
        trace["elapsed_ms"] = round((contract.now() - started) * 1000)


async def choose(ctx, kind, query, candidates, options, trace, cache=None):
    """Keep positions stable across batches. Never replace a failed choice with rank order."""
    started = contract.now()
    selected, batches, oversized = [], [], []
    while candidates:
        batch = {}
        picks = await choose_batch(ctx, kind, query, candidates, options, batch, cache)
        batches.append(batch)
        if picks is None:
            if batch.get("reason") == "context_length_exceeded" and batch.get("fitted") == 0:
                batch["candidate_number"] = candidates[0]["number"]
                oversized.append(batch["candidate_number"])
                candidates = candidates[1:]
                continue
            break
        selected.extend(picks)
        candidates = candidates[batch["fitted"]:]
    if len(batches) == 1:
        trace.update(batches[0])
    else:
        trace.update(batches=batches, elapsed_ms=round((contract.now() - started) * 1000))
    if oversized:
        trace["oversized"] = oversized
    if candidates or len(oversized) == len(batches):
        trace.update(state="unavailable", reason=batches[-1]["reason"])
        return None
    trace.update(state="selected", selected=selected)
    return selected
