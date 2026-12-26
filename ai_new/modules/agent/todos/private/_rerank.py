"""A local, independent choice among already eligible vector candidates."""

from . import _contract as contract
from . import _journal
from . import _label_tree as checklists


def request(profile, query, candidates, limit):
    lines = [contract.codec().dumps(item, ensure_ascii=False, separators=(",", ":")) for item in candidates]
    template = contract.template("recall", "note_rerank")
    values = dict(query=query, candidates="\n".join(lines), selected=limit)
    if not isinstance(template.template, str) or set(template.get_identifiers()) != values.keys():
        raise ValueError("recall.note_rerank")
    text = template.substitute(values)
    numbers = dict(type="array", maxItems=limit, uniqueItems=True,
                   items=dict(type="integer", enum=[item["number"] for item in candidates]))
    fields = dict(requested_capability=dict(type="string"), selected=numbers)
    schema = dict(type="object", properties=fields, required=list(fields), additionalProperties=False)
    return dict(local_only=True, llm_profile=profile, messages=[dict(role="user", content=text)],
                response_format=dict(type="json_schema",
                                     json_schema=dict(name="note_selection", strict=True, schema=schema)))


async def fit(ctx, profile, query, candidates, limit, trace):
    """Drop only whole trailing items. Never shorten the query or split a description."""
    lo, hi = 0, len(candidates)
    count = hi
    choice = None
    while lo < hi:
        try:
            payload = request(profile, query, candidates[:count], min(limit, count))
        except (KeyError, TypeError, ValueError) as exc:
            trace.update(template="recall.note_rerank",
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
    trace["omitted"] = len(candidates) - lo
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


async def choose(ctx, query, rows, ids, limit, options, trace):
    """None means the selector was unavailable. An empty list is a valid decision."""
    trace.update(state="fallback", candidates=ids, measurements=[])
    started = contract.now()
    try:
        candidates = [dict(number=i, name=" / ".join(rows[key]["path"]),
                           description=checklists.situation(rows[key]["overview"]))
                      for i, key in enumerate(ids, 1)]
        payload = await fit(ctx, options["profile"], query, candidates, limit, trace)
        if payload is None:
            return None
        _journal.require_owner()
        payload["local_think"] = options["think"]
        trace["request"] = payload
        result = await ctx.api.acall("llm.chat", payload, caller=None)
        picks = selection(result, payload["response_format"]["json_schema"]["schema"], trace)
        return None if picks is None else [ids[n - 1] for n in picks]
    except _journal.WriteError:
        raise
    except Exception as exc:
        trace["reason"] = type(exc).__name__
        return None
    finally:
        trace["elapsed_ms"] = round((contract.now() - started) * 1000)
