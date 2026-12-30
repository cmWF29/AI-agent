"""A local, independent choice among already eligible vector candidates."""

import asyncio
import math
import re
from itertools import pairwise
from contextlib import contextmanager
from contextvars import ContextVar

from hive_policy import listener_slot, policy
from . import _contract as contract
from . import _content
from . import _journal
from . import _inputs


_inventory = ContextVar("decision_inventory", default=None)


def _slot(endpoint):
    return listener_slot(endpoint, policy.reranker.parallel)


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
    if (not isinstance(template.template, str) or not template.template.strip()
            or not template.is_valid() or contract.template_variables(template) != sorted(values)):
        raise ValueError("Invalid selector template")


def _template_failure(trace, path, exc):
    trace.update(state="unavailable", template=path,
                 reason="missing_template" if isinstance(exc, KeyError) else "invalid_template")


def selector_query(fragments, trace, *, sources=None, blocks=False):
    """Render the primary query with optional source citations for the chat selector."""
    def cited(origin, text):
        nonlocal key
        if sources is None or not text.strip():
            return text
        key = "recall.selector_source_id"
        source = contract.text("recall", "selector_source_id", number=len(sources) + 1)
        if not source.strip() or source in sources:
            raise ValueError("Invalid selector source reference")
        key = f"selector_source_types.{origin}"
        label = contract.template("selector_source_types", origin)
        validate(label, ())
        row = dict(origin=label.substitute({}), text=text)
        sources[source] = row
        key = "recall.selector_source"
        return contract.text("recall", "selector_source", source=source, origin=row["origin"], text=text)

    key = "recall.selector_source"
    try:
        if sources is not None:
            validate(contract.template("recall", "selector_source"), ("source", "origin", "text"))
            key = "recall.selector_source_id"
            validate(contract.template("recall", "selector_source_id"), ("number",))
        parts = []
        for fragment in fragments:
            origin, text = fragment["origin"], fragment["query"]
            if sources is not None and not blocks:
                parts.append("\n".join(cited(origin, line) for line in text.split("\n")))
            else:
                parts.append(cited(origin, text))
        return "\n\n".join(parts)
    except (KeyError, TypeError, ValueError) as exc:
        _template_failure(trace, key, exc)
        return None


def selection_limit(kind, count):
    limits = dict(tools=policy.recall.automatic_tools, notes=policy.recall.automatic_notes,
                  memory=policy.recall.automatic_memory)
    return min(count, limits[kind])


def use_ranker(ctx=None):
    selector = ctx.cfg["todos"].get("recall_selector") if ctx is not None else None
    return (selector.get("backend") if selector else policy.reranker.backend) == "reranker"


def _pieces(text, budget):
    """Lossless Unicode ranges. UTF-8 bytes bound the number of byte-fallback tokens."""
    if budget <= 0:
        raise ValueError("context_length_exceeded")
    offset = size = 0
    for index, char in enumerate(text):
        width = len(char.encode())
        if width > budget:
            raise ValueError("context_length_exceeded")
        if size + width > budget:
            yield offset, text[offset:index]
            offset, size = index, 0
        size += width
    yield offset, text[offset:]


def _score_batches(query, documents, prefix, suffix):
    """Split only the original text. Charge the full instruction on every pair."""
    limit = policy.reranker.request_pair_bytes
    template = policy.reranker.template_tokens
    available = policy.reranker.context_tokens - template - len(prefix.encode()) - len(suffix.encode())
    longest = max(len(doc.encode()) for doc in documents)
    query_room = max(available // 2, available - longest)
    queries = {}
    for offset, fragment in _pieces(query, query_room):
        queries.setdefault(fragment, []).append([offset, offset + len(fragment)])
    grouped = {}
    for n, doc in enumerate(documents, 1):
        grouped.setdefault(doc, []).append(n)
    for fragment, ranges in queries.items():
        wire_query = prefix + fragment + suffix
        room = available - len(fragment.encode())
        unique = {}
        for doc, indices in grouped.items():
            for start, part in _pieces(doc, room):
                unique.setdefault(part, []).extend(dict(number=n, start=start, end=start+len(part)) for n in indices)
        overhead = template + len(wire_query.encode())
        batch = None
        for part, positions in unique.items():
            cost = overhead + len(part.encode())
            if batch is not None and batch["pair_bytes"] + cost > limit:
                yield batch
                batch = None
            if batch is None:
                batch = dict(request=dict(query=wire_query, documents=[]), query_ranges=ranges,
                             document_ranges=[], pair_bytes=cost)
            else:
                batch["pair_bytes"] += cost
            batch["request"]["documents"].append(part)
            batch["document_ranges"].append(positions)
        if batch is not None:
            yield batch


def _scores(reply, count):
    rows = reply.get("results") if isinstance(reply, dict) else None
    if not isinstance(rows, list) or len(rows) != count:
        raise ValueError("incomplete_ranking")
    scores = {}
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("invalid_ranking")
        index, score = row.get("index"), row.get("relevance_score")
        if (type(index) is not int or not 0 <= index < count or index in scores
                or type(score) not in (int, float) or not math.isfinite(score) or not 0 <= score <= 1):
            raise ValueError("invalid_ranking")
        scores[index] = score
    return scores


async def rerank_documents(ctx, query, documents, audit, *, kind="knowledge", cache=None):
    """Return one-based positions, an empty match, or None for unavailable evidence."""
    started = contract.now()
    endpoint = ctx.cfg["todos"].get("reranker_url")
    threshold = policy.reranker.threshold
    expected_model = policy.reranker_model.derived_sha256
    audit.update(backend="reranker", state="unavailable", threshold=threshold, batches=[], document_count=len(documents),
                 model=policy.reranker_model.filename, expected_model_sha256=expected_model)
    if not documents or not query.strip():
        audit.update(state="selected", selected=[], scores=[])
        return []
    if not endpoint or not re.fullmatch(r"http://(?:127\.0\.0\.1|localhost):[0-9]{1,5}" +
                                         re.escape(policy.reranker_model.path), endpoint):
        audit["reason"] = "no_local_reranker"
        return None
    ranked = {}
    recorded = {}
    batch = None
    try:
        path = f"reranker_instructions.{kind}"
        try:
            criterion = contract.template("reranker_instructions", kind)
            validate(criterion, ())
            instruction = audit["instruction"] = criterion.substitute({})
            path = "recall.reranker_query"
            prompt = contract.template("recall", "reranker_query")
            validate(prompt, ("instruction", "query"))
            fixed, [slot] = contract.annotated("recall", "reranker_query", {"query"},
                                               instruction=instruction, query="")
            position = slot["start"]
        except (KeyError, TypeError, ValueError) as exc:
            _template_failure(audit, path, exc)
            return None
        for batch in _score_batches(query, documents, fixed[:position], fixed[position:]):
            _journal.require_owner()
            audit["batches"].append(batch)
            payload = batch["request"]
            body = contract.codec().dumps(payload, ensure_ascii=False, separators=(",", ":"))
            key = (endpoint, expected_model, contract.codec().digest(body)["hex"])
            if cache is not None and key in cache:
                _journal.recall_event(kind, "reused")
                batch.update(response=cache[key]["response"], reused=True)
                values = cache[key]["values"]
            else:
                queued = contract.now()
                async with _slot(endpoint):
                    _journal.require_owner()
                    sent = contract.now()
                    batch["queued_ms"] = round((sent - queued) * 1000)
                    event = _journal.recall_event(kind)
                    try:
                        reply = await ctx.api.acall("net.request", dict(
                            url=endpoint, method="POST", headers={"Content-Type": "application/json"},
                            timeout=policy.reranker.timeout_seconds, body=body), caller=None)
                    finally:
                        batch["request_ms"] = round((contract.now() - sent) * 1000)
                batch.update(response=reply.get("text", ""), status=reply.get("status"))
                if not reply.get("ok") or reply.get("status") != 200:
                    batch.update({k: reply[k] for k in ("code", "error") if k in reply})
                    raise ValueError("reranker_unavailable")
                result = contract.codec().loads(batch["response"])
                if not isinstance(result, dict) or result.get("model") != expected_model:
                    raise ValueError("reranker_model_mismatch")
                values = _scores(result, len(payload["documents"]))
                event["state"] = "answered"
                if usage := _journal.reported_usage(result):
                    event["usage"] = batch["usage"] = usage
            if cache is not None:
                recorded[key] = dict(response=batch["response"], values=values)
            for index, score in values.items():
                for item in batch["document_ranges"][index]:
                    n = item["number"]
                    ranked[n] = max(score, ranked.get(n, score))
            batch["state"] = "selected"
    except _journal.WriteError:
        raise
    except Exception as exc:
        audit["reason"] = str(exc) if type(exc) is ValueError else type(exc).__name__
        if batch is not None:
            batch.update(state="unavailable", reason=audit["reason"])
        return None
    finally:
        audit["elapsed_ms"] = round((contract.now() - started) * 1000)
    if cache is not None:
        cache.clear()
        cache.update(recorded)
    selected = sorted((n for n in ranked if ranked[n] >= threshold), key=lambda n: (-ranked[n], n))
    audit.update(state="selected", selected=selected, scores=[dict(number=n, score=ranked[n]) for n in sorted(ranked)])
    return selected


def _candidate_text(kind, row, capabilities):
    if kind == "notes":
        return _content.join([row["name"], row["situation"], *row.get("focus", ())])
    if kind == "tools":
        name = row["name"]
        description = capabilities.get(name, row["description"])
        return _content.join(dict.fromkeys((name, contract.tool_purpose(name), description)))
    header = contract.text("recall", "selector_memory_record", practice=row["practice"],
                           origin=_inputs.memory_origin(row), scope=row["scope"])
    parts = [header]
    if "offset" in row:
        label = "user_excerpt" if row["origin"] == "user_input" else "memory_range"
        parts.append(contract.text("recall", label, offset=row["offset"], chars=row["chars"]))
    parts.append(row["description"])
    return _content.join(parts)


def _sentence_ranges(text):
    """Partition one candidate only for scoring. Whitespace stays with its source."""
    settings = contract.input_policy()
    boundary = re.compile("(?:" + "|".join(settings["memory_sentence_boundaries"]) + ")+")
    abbreviation = re.compile(settings["memory_abbreviation"])
    edges = [0]
    for match in boundary.finditer(text):
        end = match.end()
        if match.group().strip() == "." and "\n" not in match.group() and abbreviation.search(text[:end].rstrip()):
            continue
        if text[edges[-1]:end].strip():
            edges.append(end)
        elif len(edges) > 1:
            edges[-1] = end
    if text[edges[-1]:].strip():
        edges.append(len(text))
    else:
        edges[-1] = len(text)
    sentences = len(edges) - 1
    groups = min(sentences, policy.recall.memory_sentence_groups)
    if groups > 1:
        for i in range(groups):
            yield edges[i * sentences // groups], edges[(i + 1) * sentences // groups]


def _memory_mmr(candidates, scores, limit, trace):
    """Diversify competing qualified passages without another model or index read."""
    weight = policy.recall.memory_relevance_weight
    if len(scores) <= limit or weight == 1:
        return list(scores)[:limit]
    # Full-text hits may have no cached embedding. Use the same lexical measure
    # for all contenders, excluding practice numbers and selector headings.
    features = {}
    for candidate in candidates:
        number = candidate["number"]
        if number in scores:
            text = " ".join(candidate["description"].split())
            features[number] = set(pairwise(text)) or {text}
    overlap = dict.fromkeys(scores, 0)
    chosen = []
    steps = []
    trace["mmr"] = dict(relevance_weight=weight, steps=steps)

    def marginal(n):
        return weight * scores[n] - (1 - weight) * overlap[n]

    while len(chosen) < limit:
        # Insertion order breaks ties by descending relevance, then original rank.
        best = max(overlap, key=marginal)
        steps.append(dict(number=best, relevance=scores[best], overlap=overlap[best], score=marginal(best)))
        chosen.append(best)
        del overlap[best]
        if len(chosen) < limit:
            left = features[best]
            for number in overlap:
                right = features[number]
                common = len(left & right)
                similarity = common / (len(left) + len(right) - common)
                overlap[number] = max(overlap[number], similarity)
    return chosen


async def rank_candidates(ctx, kind, query, candidates, trace, cache):
    capabilities = contract.section("selector_capabilities") if kind == "tools" else {}
    documents = [_candidate_text(kind, row, capabilities) for row in candidates]
    mapping = [dict(number=row["number"]) for row in candidates]
    if kind == "memory":
        for row in candidates:
            if row["origin"] == "tool_receipt":
                continue
            body = row["description"]
            offset = row.get("offset", 0)
            for start, end in _sentence_ranges(body):
                part = dict(row, description=body[start:end], offset=offset + start,
                            chars=row.get("chars", len(body)))
                documents.append(_candidate_text(kind, part, capabilities))
                mapping.append(dict(number=row["number"], start=offset + start, end=offset + end))
    if kind == "tools":
        for row in candidates:
            for operation, hint in row.get("operations", {}).items():
                documents.append(capabilities.get(operation, hint or operation))
                mapping.append(dict(number=row["number"], operation=operation))
    trace["documents"] = mapping
    ranked = await rerank_documents(ctx, query, documents, trace, kind=kind, cache=cache)
    if ranked is None:
        return None
    trace["ranked_documents"] = ranked
    limit = trace["limit"] = selection_limit(kind, len(candidates))
    # Documents are score-ordered. The first match supplies its owner's best score.
    owners = {}
    for n in ranked:
        owners.setdefault(mapping[n-1]["number"], n)
    if kind == "memory":
        scores = {row["number"]: row["score"] for row in trace["scores"]}
        qualified = {owner: scores[n] for owner, n in owners.items()}
        selected = _memory_mmr(candidates, qualified, limit, trace)
    else:
        selected = list(owners)[:limit]
    trace["selected"] = selected
    if kind == "tools":
        trace["operations"] = [mapping[n-1]["operation"] for n in ranked
                               if "operation" in mapping[n-1] and mapping[n-1]["number"] in selected]
    return selected


def request(profile, kind, query, candidates, sources, *, trace=None):
    lines = [contract.codec().dumps(item, ensure_ascii=False, separators=(",", ":")) for item in candidates]
    key = "selector_notes" if kind == "notes" else "selector_memory" if kind == "memory" else "selector"
    limit = selection_limit(kind, len(candidates))
    operations = [op for row in candidates for op in row.get("operations", ())] if kind == "tools" else []
    path = f"selector_collections.{kind}"
    try:
        criterion = contract.template("selector_collections", kind)
        validate(criterion, ())
        collection = criterion.substitute({})
        if operations:
            path = "recall.selector_operations"
            extra = contract.template("recall", "selector_operations")
            validate(extra, ())
            collection += "\n" + extra.substitute({})
        path = "recall." + key
        template = contract.template("recall", key)
        values = dict(query=query, candidates="\n".join(lines), collection=collection, limit=limit)
        validate(template, values)
        text = template.substitute(values)
    except (KeyError, TypeError, ValueError) as exc:
        if trace is None:
            raise
        _template_failure(trace, path, exc)
        return None
    item = dict(type="integer", enum=[candidate["number"] for candidate in candidates])
    if kind == "notes":
        fields = dict(number=item, source=dict(type="string", enum=list(sources)))
        item = dict(type="object", properties=fields, required=list(fields), additionalProperties=False)
    selected = dict(type="array", maxItems=limit, uniqueItems=True, items=item)
    fields = dict(selected=selected)
    if operations:
        fields["operations"] = dict(type="array", uniqueItems=True, maxItems=len(operations),
                                    items=dict(type="string", enum=operations))
    schema = dict(type="object", properties=fields, required=["selected"], additionalProperties=False)
    return dict(local_only=True, llm_profile=profile, messages=[dict(role="user", content=text)],
                response_format=dict(type="json_schema",
                                     json_schema=dict(name=kind + "_selection", strict=True, schema=schema)))


async def measure(ctx, payload):
    return await contract.measure(ctx, payload, counts=_inventory.get())


async def fit(ctx, options, kind, query, candidates, trace, sources, *, whole=False):
    """Measure the longest next batch without splitting a candidate or the query."""
    lo, hi = 0, len(candidates)
    count = hi
    choice = None
    while lo < hi:
        payload = request(options["profile"], kind, query, candidates[:count], sources, trace=trace)
        if payload is None:
            return None
        payload["local_think"] = options["think"]
        size = await measure(ctx, payload)
        used, capacity = size.get("input_tokens"), size.get("capacity")
        if (not size.get("ok") or type(used) is not int or type(capacity) is not int
                or capacity <= 0 or used <= 0):
            trace["reason"] = size.get("code") or "size_unavailable"
            return None
        trace["measurements"].append(dict(count=count, capacity=capacity, input_tokens=used,
                                          method=size.get("method")))
        if used <= capacity - contract.output_reserve(capacity):
            lo, choice = count, payload
        elif whole:
            break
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
        if (entry.keys() != {"number", "source"} or not isinstance(source, str) or source not in sources
                or ("candidates" in sources[source] and n not in sources[source]["candidates"])):
            unresolved.append(n)
            continue
        accepted.append(n)
        cited.setdefault(source, dict(sources[source], candidates=[]))["candidates"].append(n)
    if cited:
        trace["cited_sources"] = cited
    if unresolved:
        trace["unresolved_sources"] = unresolved
    return accepted


def _operations(values, candidates, picks, trace):
    """A qualified operation can only extend its own selected candidate on this page."""
    owners = {op: row["number"] for row in candidates for op in row.get("operations", ())}
    accepted = []
    for position, op in enumerate(values, 1):
        if not isinstance(op, str) or op not in owners:
            reason = "unknown_operation"
        elif owners[op] not in picks:
            reason = "unselected_tool"
        elif op in accepted:
            reason = "duplicate_operation"
        else:
            accepted.append(op)
            continue
        trace.setdefault("unresolved_operations", []).append(dict(position=position, reason=reason))
    trace["operations"] = accepted


def selection(result, schema, trace, sources, candidates):
    choice = contract.recall_object(result, schema, trace, "invalid_selection")
    if isinstance(result, dict) and result.get("finish") in ("stop", "length", "tool_calls", "intercepted"):
        trace["finish"] = result["finish"]
    if choice is None:
        if trace["reason"] == "provider_error":
            code = result.get("code")
            if isinstance(code, str) and code.isascii() and code.isidentifier():
                trace["reason"] = code
        return None
    picks = positions(choice["selected"], schema["properties"]["selected"], trace, sources)
    if picks is None or not isinstance(choice.get("operations", []), list):
        trace["reason"] = "invalid_selection"
        return None
    if "operations" in choice:
        _operations(choice["operations"], candidates, picks, trace)
    trace.update(state="selected", selected=picks)
    if "unresolved_sources" not in trace and "unresolved_operations" not in trace:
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


async def choose_batch(ctx, kind, query, candidates, options, trace, cache, sources, *, whole=False):
    """None means the selector was unavailable. An empty list is a valid decision."""
    trace.update(state="unavailable", measurements=[])
    started = contract.now()
    try:
        payload = await fit(ctx, options, kind, query, candidates, trace, sources, whole=whole)
        if payload is None:
            return None
        _journal.require_owner()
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
        picks = selection(result, schema, trace, sources, candidates[:trace["fitted"]])
        if picks is not None:
            event["state"] = "answered"
        if digest and picks is not None and "response" in trace:
            cache.update(signature=payload, digest=digest, selection={k: trace[k] for k in
                         ("response", "selected", "state", "cited_sources", "operations") if k in trace})
        return picks
    except _journal.WriteError:
        raise
    except Exception as exc:
        trace["reason"] = type(exc).__name__
        return None
    finally:
        trace["elapsed_ms"] = round((contract.now() - started) * 1000)


def _range(row, start, end):
    return dict(fragment=row["fragment"], start=start, end=end)


def _split(ranges):
    if len(ranges) > 1:
        mid = len(ranges) // 2
        return ranges[:mid], ranges[mid:]
    row, = ranges
    start, end = row["start"], row["end"]
    if end > start + 1:
        mid = (start + end) // 2
        return [_range(row, start, mid)], [_range(row, mid, end)]


def _range_id(row, trace, sources=()):
    try:
        template = contract.template("recall", "selector_range_id")
        fields = dict(fragment=row["fragment"], start=row["start"], end=row["end"])
        validate(template, fields)
        key = template.substitute(fields)
        if not key.strip() or key in sources:
            raise ValueError("Invalid selector source reference")
        return key
    except (KeyError, TypeError, ValueError) as exc:
        _template_failure(trace, "recall.selector_range_id", exc)


def _page(fragments, ranges, notes, trace):
    sources = {} if notes else None
    parts = []
    for row in ranges:
        fragment = fragments[row["fragment"] - 1]
        text = fragment["query"]
        value = text[row["start"]:row["end"]]
        if len(value) != len(text):
            try:
                template = contract.template("recall", "selector_range")
                fields = dict(length=len(text), fragment=row["fragment"], start=row["start"], end=row["end"])
                validate(template, fields)
                parts.append(template.substitute(fields))
            except (KeyError, TypeError, ValueError) as exc:
                _template_failure(trace, "recall.selector_range", exc)
                return None, None
        if notes and value.strip():
            origin = contract.text("selector_source_types", fragment["origin"])
            key = _range_id(row, trace, sources)
            if key is None:
                return None, None
            sources[key] = dict(origin=origin, text=value)
            value = contract.text("recall", "selector_source", source=key, **sources[key])
        parts.append(value)
    return "\n\n".join(parts), sources


def _citations(batches, eligible):
    cited = {}
    for batch in batches:
        for key, row in batch.get("cited_sources", {}).items():
            for number in row["candidates"]:
                if number in eligible:
                    current = cited.setdefault(key, dict(row, candidates=[]))
                    if number not in current["candidates"]:
                        current["candidates"].append(number)
    return cited


async def _compare_pages(ctx, kind, contenders, options, final, cache, batches, fragments, ranges):
    """Fit all provisional decisions together. Only fitting, never inference, may repeat."""
    eligible = {row["number"] for row in contenders}
    sources = _citations(batches, eligible) if kind == "notes" else None
    evidence, pages = {}, []
    for number, batch in enumerate(batches, 1):
        picks = [n for n in batch.get("selected", ()) if n in eligible]
        if not picks:
            continue
        keys = []
        if sources is not None:
            for key, row in batch["cited_sources"].items():
                if key not in sources:
                    continue
                evidence[key] = row["text"]
                keys.append(key)
        else:
            for row in batch.get("trigger_ranges", ranges):
                key = _range_id(row, final)
                if key is None:
                    return None
                fragment = fragments[row["fragment"] - 1]
                text = fragment["query"]
                evidence[key] = text[row["start"]:row["end"]]
                keys.append(key)
        pages.append(dict(page=number, selected=picks, sources=keys))
    encode = contract.codec().dumps
    width = max(map(len, evidence.values()))
    attempts = []
    while width:
        excerpts = {}
        for key, text in evidence.items():
            row = dict(text=text) if len(text) <= width else dict(
                chars=len(text), head=text[:(width+1)//2], tail=text[len(text)-width//2:])
            if sources is not None:
                row.update(origin=sources[key]["origin"], candidates=sources[key]["candidates"])
            excerpts[key] = row
        final.clear()
        final.update(comparison=True, excerpt_chars=width)
        fields = dict(pages=encode(pages, ensure_ascii=False), evidence=encode(excerpts, ensure_ascii=False))
        try:
            template = contract.template("recall", "selector_merge")
            validate(template, fields)
            query = template.substitute(fields)
        except (KeyError, TypeError, ValueError) as exc:
            _template_failure(final, "recall.selector_merge", exc)
            return None
        picks = await choose_batch(ctx, kind, query, contenders, options, final, cache, sources, whole=True)
        attempts.extend(final["measurements"])
        final["measurements"] = list(attempts)
        if final.get("fitted") != 0:
            return picks
        width = width // 2


async def choose(ctx, kind, query, candidates, options, trace, cache=None, *, sources=None, compact=None,
                 fragments=()):
    """Keep positions stable across batches. Never replace a failed choice with rank order."""
    started = contract.now()
    pool = candidates
    limit = selection_limit(kind, len(pool))
    trace["limit"] = limit
    selected, batches, oversized = [], [], []
    ranges = [dict(fragment=i, start=0, end=len(row["query"]))
              for i, row in enumerate(fragments, 1)]
    pending = [(candidates, None)]
    splittable = {}
    while pending:
        candidates, page = pending.pop()
        if oversized:
            candidates = [row for row in candidates if row["number"] not in oversized]
            if not candidates:
                continue
        batch = {}
        if page is None:
            material, refs = query, sources
        else:
            batch["trigger_ranges"] = page
            material, refs = _page(fragments, page, sources is not None, batch)
            if material is None:
                batches.append(batch)
                selected = None
                break
            if refs is not None and not refs:
                continue
        picks = await choose_batch(ctx, kind, material, candidates, options, batch, cache, refs)
        if "primary_count" in trace and "omitted_supplemental" not in trace:
            # Extra nominations can use spare room in the first call only.
            # Under pressure carry forward just the ordinary primary queue.
            keep = max(trace["primary_count"], batch.get("fitted", 0))
            trace["omitted_supplemental"] = len(pool) - keep
            pool = candidates = pool[:keep]
            if "fitted" not in batch and "request" not in batch:
                # If sizing the extended request failed, try the original
                # candidates alone. Never retry a submitted selector call.
                trace["supplemental_sizing_failure"] = batch
                pending.append((candidates, page))
                continue
        if compact and not batches and page is None and batch.get("fitted") == 0:
            # No generation ran. Refit with the same literal material and fewer source labels.
            trace["line_measurements"] = batch["measurements"]
            query = compact()
            if query is None:
                return None
            compact = None
            pending.append((candidates, None))
            continue
        if batch.get("fitted") == 0 and batch.get("reason") == "context_length_exceeded":
            number = candidates[0]["number"]
            current = page or ranges
            key = number, current[0]["fragment"] if len(current) == 1 else None
            if key not in splittable and current:
                # A single range needs room for its own source label and some actual content.
                probe = dict(measurements=[])
                tiny = None if sources is None else dict(list(sources.items())[:1])
                sample = ""
                if len(current) == 1:
                    row, = current
                    start = row["start"]
                    sample, tiny = _page(fragments, [_range(row, start, start+1)], sources is not None, probe)
                    if sample is None:
                        batches.append(probe)
                        selected = None
                        break
                payload = await fit(ctx, options, kind, sample, candidates[:1], probe, tiny, whole=True)
                if payload is None and probe.get("fitted") != 0:
                    batches.append(probe)
                    selected = None
                    break
                splittable[key] = bool(payload)
            if splittable.get(key) and (halves := _split(current)):
                trace.setdefault("trigger_measurements", []).append(batch)
                pending.extend((candidates, half) for half in reversed(halves))
                continue
            batch["candidate_number"] = number
            oversized.append(number)
            batches.append(batch)
            if number in selected:
                selected.remove(number)
            if len(candidates) > 1:
                pending.append((candidates[1:], page))
            continue
        batches.append(batch)
        if picks is None:
            selected = None
            break
        selected.extend(n for n in picks if n not in selected)
        if rest := candidates[batch["fitted"]:]:
            pending.append((rest, page))
    if selected is not None and len(selected) > limit:
        # Compare the model's picks once. Never fill the budget from earlier pages by position.
        by_number = {row["number"]: row for row in pool}
        contenders = [by_number[n] for n in selected]
        final = dict(comparison=True)
        if trace.get("trigger_measurements"):
            selected = await _compare_pages(ctx, kind, contenders, options, final, cache, batches, fragments, ranges)
        else:
            selected = await choose_batch(ctx, kind, query, contenders, options, final, cache, sources, whole=True)
        batches.append(final)
    if len(batches) == 1:
        trace.update(batches[0])
    else:
        trace.update(batches=batches, elapsed_ms=round((contract.now() - started) * 1000))
    if oversized:
        trace["oversized"] = oversized
    if selected is None or len(oversized) == len(pool):
        trace.update(state="unavailable", reason=batches[-1]["reason"])
        if "template" in batches[-1]:
            trace["template"] = batches[-1]["template"]
        return None
    # Keep provisional pages in diagnostics. Only the deciding answers grant forms or citations.
    deciding = batches[-1:] if batches[-1].get("comparison") else batches
    if len(batches) > 1 and sources is not None:
        cited = _citations(deciding, selected)
        if cited:
            trace["cited_sources"] = cited
    if len(batches) > 1 and kind == "tools":
        eligible = {op for row in pool if row["number"] in selected for op in row.get("operations", ())}
        trace["operations"] = list(dict.fromkeys(op for batch in deciding
                                                 for op in batch.get("operations", ()) if op in eligible))
    trace.update(state="selected", selected=selected)
    return selected
