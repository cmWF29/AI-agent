"""A local, independent choice among already eligible vector candidates."""

import asyncio
from contextlib import contextmanager
from contextvars import ContextVar

from hive_policy import policy
from . import _contract as contract
from . import _content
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


def event_text(row):
    if "number" in row:
        if row["kind"] == "interrupted":
            return contract.text("recall", "selector_interrupted", number=row["number"])
        return contract.text("recall", "selector_protocol" if row["kind"] == "protocol" else "selector_rejected", number=row["number"])
    label = _content.receipt_fact(row["invocation"], row)["receipt"]
    if row.get("repeat_of"):
        label += contract.text("recall", "selector_repeat", invocation=row["repeat_of"])
    return contract.text("recall", "selector_delegated" if row["delegated"] else "selector_direct", receipt=label)


def selector_query(query, assignment, evidence, trace, *, excerpt=None, sources=None, blocks=False):
    """Bind the current practice to the local selection only, before measuring or caching."""
    def cited(origin, text):
        if sources is None or not text.strip():
            return text
        source = contract.text("recall", "selector_source_id", number=len(sources) + 1)
        if not source.strip() or source in sources:
            raise ValueError("Invalid selector source reference")
        row = dict(origin=contract.text("selector_source_types", origin), text=text)
        sources[source] = row
        return contract.text("recall", "selector_source", source=source, origin=row["origin"], text=text)

    def authored(origin, text):
        if sources is None:
            return text
        if blocks:
            return cited(origin, text)
        return "\n".join(cited(origin, line) for line in text.split("\n"))

    try:
        if sources is not None:
            key = "recall.selector_source"
            validate(contract.template("recall", "selector_source"), ("source", "origin", "text"))
        parts = []
        if excerpt:
            key = "recall.selector_excerpt"
            access = contract.text("recall", "selector_archive" if excerpt["archive"] else "selector_no_archive")
            notice = contract.template("recall", "selector_excerpt")
            details = dict(chars=excerpt["chars"], access=access)
            validate(notice, details)
            parts.append(cited("excerpt", notice.substitute(details)))
        parts.append(authored("assignment", assignment or query))
        current = "\n".join(parts)
        if assignment:
            key = "recall.selector_context"
            activity = query.removeprefix(assignment + "\n")
            template = contract.template("recall", "selector_context")
            values = dict(assignment=current, activity=authored("activity", activity))
            validate(template, values)
            query = template.substitute(values)
        else:
            query = current
        if evidence:
            key = "recall.selector_evidence"
            records = contract.template("recall", "selector_evidence")
            events = [cited("rejection" if "number" in row else "delegated" if row["delegated"] else "receipt",
                            event_text(row)) for row in evidence]
            fields = dict(query=query, events="\n".join(events))
            validate(records, fields)
            query = records.substitute(fields)
    except (KeyError, TypeError, ValueError) as exc:
        trace.update(template=key, reason="missing_template" if isinstance(exc, KeyError) else "invalid_template")
        return None
    return query


def request(profile, kind, query, candidates, sources):
    lines = [contract.codec().dumps(item, ensure_ascii=False, separators=(",", ":")) for item in candidates]
    template = contract.template("recall", "selector_notes" if kind == "notes" else "selector")
    values = dict(query=query, candidates="\n".join(lines), collection=contract.text("selector_collections", kind))
    validate(template, values)
    text = template.substitute(values)
    if kind in ("tools", "notes") and contract.offline_commands():
        text = contract.section("system")["state"]["offline_commands"] + "\n" + text
    item = dict(type="integer", enum=[candidate["number"] for candidate in candidates])
    if kind == "notes":
        fields = dict(number=item, source=dict(type="string", enum=list(sources)))
        item = dict(type="object", properties=fields, required=list(fields), additionalProperties=False)
    selected = dict(type="array", maxItems=len(candidates), uniqueItems=True, items=item)
    fields = dict(requested_capability=dict(type="string"), selected=selected)
    schema = dict(type="object", properties=fields, required=list(fields), additionalProperties=False)
    return dict(local_only=True, llm_profile=profile, messages=[dict(role="user", content=text)],
                response_format=dict(type="json_schema",
                                     json_schema=dict(name=kind + "_selection", strict=True, schema=schema)))


async def fit(ctx, profile, kind, query, candidates, trace, sources):
    """Measure the longest next batch without splitting a candidate or the query."""
    lo, hi = 0, len(candidates)
    count = hi
    choice = None
    while lo < hi:
        try:
            payload = request(profile, kind, query, candidates[:count], sources)
        except (KeyError, TypeError, ValueError) as exc:
            trace.update(template="recall.selector_notes" if kind == "notes" else "recall.selector",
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


def positions(picks, spec, trace, sources):
    """Check positions independently of the model's judgment about each source."""
    if not isinstance(picks, list) or len(picks) > spec["maxItems"]:
        return None
    item = spec["items"]
    if sources is None:
        numbers = picks
    else:
        if not all(isinstance(entry, dict) for entry in picks):
            return None
        numbers = [entry.get("number") for entry in picks]
        item = item["properties"]["number"]
    if any(type(n) is not int or n not in item["enum"] for n in numbers) or len(set(numbers)) != len(numbers):
        return None
    if sources is None:
        return numbers
    accepted, cited, unresolved = [], {}, []
    for entry in picks:
        n, source = entry["number"], entry.get("source")
        if entry.keys() != {"number", "source"} or not isinstance(source, str) or source not in sources:
            unresolved.append(n)
            continue
        accepted.append(n)
        cited.setdefault(source, dict(sources[source], candidates=[]))["candidates"].append(n)
    if cited:
        trace["cited_sources"] = cited
    if unresolved:
        trace["unresolved_sources"] = unresolved
    return accepted


def selection(result, schema, trace, sources):
    choice = contract.recall_object(result, schema, trace, "invalid_selection")
    if isinstance(result, dict) and result.get("finish") in ("stop", "length", "tool_calls", "intercepted"):
        trace["finish"] = result["finish"]
    if choice is None:
        if trace["reason"] == "provider_error":
            code = result.get("code")
            if isinstance(code, str) and code.isascii() and code.isidentifier():
                trace["reason"] = code
        return None
    phrase = choice["requested_capability"]
    picks = None
    if contract.public_recall_text(phrase):
        picks = positions(choice["selected"], schema["properties"]["selected"], trace, sources)
    if picks is None:
        trace["reason"] = "invalid_selection"
        return None
    trace.update(state="selected", selected=picks, requested_capability=phrase)
    if "unresolved_sources" not in trace:
        trace["response"] = result["content"]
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


async def choose_batch(ctx, kind, query, candidates, options, trace, cache, sources):
    """None means the selector was unavailable. An empty list is a valid decision."""
    trace.update(state="unavailable", measurements=[])
    started = contract.now()
    try:
        payload = await fit(ctx, options["profile"], kind, query, candidates, trace, sources)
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
                _journal.recall_event(kind, "reused")
                return trace["selected"]
        _journal.require_owner()
        event = _journal.recall_event(kind)
        if cache is not None and cache.get("signature") != payload:
            result, digest = await asyncio.gather(ctx.api.acall("llm.chat", payload, caller=None),
                                                  local_digest(ctx, options["profile"]))
        else:
            result = await ctx.api.acall("llm.chat", payload, caller=None)
        trace["usage"] = _journal.reported_usage(result)
        if trace["usage"]:
            event["usage"] = trace["usage"]
        picks = selection(result, schema, trace, sources)
        if picks is not None:
            event["state"] = "answered"
        if digest and picks is not None and "unresolved_sources" not in trace:
            cache.update(signature=payload, digest=digest, selection={k: trace[k] for k in
                         ("response", "requested_capability", "selected", "state", "cited_sources") if k in trace})
        return picks
    except _journal.WriteError:
        raise
    except Exception as exc:
        trace["reason"] = type(exc).__name__
        return None
    finally:
        trace["elapsed_ms"] = round((contract.now() - started) * 1000)


async def choose(ctx, kind, query, candidates, options, trace, cache=None, *, sources=None, compact=None):
    """Keep positions stable across batches. Never replace a failed choice with rank order."""
    started = contract.now()
    selected, batches, oversized = [], [], []
    while candidates:
        batch = {}
        picks = await choose_batch(ctx, kind, query, candidates, options, batch, cache, sources)
        if compact and not batches and batch.get("fitted") == 0:
            # No generation ran. Refit with the same literal material and fewer source labels.
            trace["line_measurements"] = batch["measurements"]
            query = compact()
            if query is None:
                return None
            compact = None
            continue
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
