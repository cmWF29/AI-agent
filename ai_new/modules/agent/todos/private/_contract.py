"""Bind one serial ticket to its demand snapshot, data and platform capabilities."""

from hive_policy import bind_messages, data_text, policy, policy_minimum
from contextlib import contextmanager
from contextvars import ContextVar
from string import Template


_active = ContextVar("todo_prompt_data")


@contextmanager
def bind(data, engine, execution, codec, clock):
    if not isinstance(data, dict) or not data.get("system"):
        raise ValueError("Missing agent/todos/prompts.yaml. Stage the matching module data before resuming.")
    if not isinstance(execution, dict) or not execution.get("transitions"):
        raise ValueError("Missing transitions in agent/todos/execution.yaml. Stage the matching module data.")
    storage = getattr(getattr(engine, "ctx", None), "storage", None)
    token = _active.set((data, engine.bind_internal(), execution, codec, clock, storage))
    try:
        with bind_messages(storage):
            yield
    finally:
        _active.reset(token)


def indexing_context():
    """Carry only the source projection, codec and clock into a journal worker."""
    data, _, execution, codec, clock, storage = _active.get()

    @contextmanager
    def projection():
        token = _active.set((data, None, execution, codec, clock, storage))
        try:
            with bind_messages(storage):
                yield
        finally:
            _active.reset(token)

    return projection


def section(name):
    active = _active.get(None)
    return (active[0] if active is not None else data_text("agent/todos", "prompts.yaml"))[name]


def template(group, key):
    return Template(section(group)[key])


def template_variables(spec):
    """Retain repeated bindings when comparing a template with its contract."""
    return sorted(m["named"] or m["braced"] for m in spec.pattern.finditer(spec.template)
                  if m["named"] or m["braced"])


def text(group, key, /, **values):
    return template(group, key).substitute(values)


def search_key(number=""):
    return text("search_guidance", "archive_prefix") + str(number)


def outcome(receipt):
    return None if receipt.get("outcome_unknown") else receipt.get("ok")


def publish_path(receipt):
    """Only a confirmed publish effect can associate a path with this delivery."""
    if receipt.get("name") == "publish" and outcome(receipt) is True:
        return receipt.get("file")
    return None


def status_fields(receipt):
    return {key: receipt[key] for key in ("ok", "outcome_unknown") if key in receipt}


def publication(receipt, body=None):
    """Use only the confirmed invocation and its matching public return. Never inspect arguments."""
    path = publish_path(receipt)
    if not path:
        return {}
    if not body or body.get("file") != path or outcome(body) is not True:
        body = {}
    result = dict(file=path)
    for key, kind in (("source", str), ("location", str), ("workspace_written", bool)):
        value = receipt.get(key, body.get(key))
        if type(value) is kind and value != "":
            result[key] = value
    return result


def result_attributes(receipt, body=None):
    """Project the tool's declared small public fields, independently of its archived text."""
    if outcome(receipt) is not True:
        return {}
    tool = receipt.get("name")
    recorded = receipt.get("attributes") or {}
    body = body if isinstance(body, dict) else {}
    attributes = {}
    scope = recorded.get("scope", body.get("scope"))
    if tool == "ticket_read_doc" and isinstance(scope, str) and scope:
        attributes["scope"] = scope
    for field in input_policy()["receipt_flags"].get(tool, ()):
        value = recorded.get(field, body.get(field))
        if type(value) is bool:
            attributes[field] = value
    return attributes


def evidence_fields(receipt):
    fields = status_fields(receipt)
    if published := publication(receipt):
        fields["publication"] = published
    if attributes := result_attributes(receipt):
        fields["attributes"] = attributes
    return fields


def result_fields(receipt):
    fields = evidence_fields(receipt)
    fields.update(fields.pop("publication", {}))
    fields.update({key: receipt[key] for key in ("operation", "process", "process_code") if key in receipt})
    return fields


def receipt_status(receipt):
    ok = outcome(receipt)
    if ok is None:
        return text("receipt", "unknown")
    return text("receipt", "returned") if ok else text("receipt", "failed")


def annotated(group, key, fields, /, **values):
    """Track substitutions by position, even if a value contains another field label."""
    spec = template(group, key)
    spans = []
    shift = 0
    for match in spec.pattern.finditer(spec.template):
        name = match["named"] or match["braced"]
        length = len(str(values[name])) if name else 1
        if name in fields:
            spans.append(dict(field=name, start=match.start() + shift, length=length))
        shift += length - len(match[0])
    return spec.substitute(values), spans


def input_block(origin, text):
    """Return the rendered assignment and its exact boundaries, including any trailing label."""
    rendered, [span] = annotated("user", "input", {"text"}, origin=origin, text=text)
    left = span["start"]
    return rendered, left, len(rendered) - left - span["length"]


def compose(ctx, payload):
    """Resolve literal fragments once. Substituted values never become templates."""
    groups, fragments = {"tools": [], "state": [], "guidance": []}, []
    for part in payload["parts"]:
        name, template = part["section"], part["template"]
        if not isinstance(template, str) or not template.strip():
            raise ValueError(f"Missing prompt {name}.{part['key']} in agent/todos/prompts.yaml")
        try:
            line = Template(template).substitute(payload["values"])
        except (KeyError, ValueError) as exc:
            raise ValueError(f"Check variables in prompts.yaml at {name}.{part['key']}: {exc}") from exc
        groups.setdefault(name, []).append(line)
        fragments.append(dict(section=name, key=part["key"], length=len(line)))
    return dict({key: "\n".join(lines) for key, lines in groups.items()}, fragments=fragments)


def assemble(facts, values):
    data, engine = _active.get()[:2]
    result = engine.run_callable("todo-prompt", dict(facts=facts, values=values, text=data["system"]))
    if not result.get("ok"):
        raise ValueError(f"todo-prompt could not compose the model request: {result.get('failed', result)}")
    return result["result"]


def codec():
    return _active.get()[3]


def offline_commands():
    """Resolve the same active workspace as exec.run, after branch activation."""
    storage = _active.get()[5]
    return bool(storage and storage.checkpoint_root())


def recall_object(result, schema, trace, invalid):
    """Decode a complete selection before applying its field constraints."""
    if not isinstance(result, dict) or type(result.get("ok")) is not bool:
        trace["reason"] = "invalid_provider_response"
        return None
    if not result["ok"]:
        trace["reason"] = "provider_error"
        return None
    raw = result.get("content")
    if result.get("finish") != "stop" or result.get("tool_calls") not in (None, []) or not isinstance(raw, str):
        trace["reason"] = "incomplete_response"
        return None
    try:
        decoder = codec()
        record = decoder.loads(raw, object_pairs_hook=decoder.distinct_fields)
    except (ValueError, RecursionError):
        trace["reason"] = "invalid_json"
        return None
    if (not isinstance(record, dict) or not set(schema["required"]) <= record.keys()
            or record.keys() - schema["properties"].keys()):
        trace["reason"] = invalid
        return None
    return record


def fingerprint(value):
    service = codec()
    return service.digest(service.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")))["hex"]


def public_recall_text(value):
    """Check decoded text so escaped channel delimiters cannot enter retrieval records."""
    if not isinstance(value, str):
        return False
    channel = value.casefold()
    if "<think>" in channel or "</think>" in channel:
        return False
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def now():
    return _active.get()[4].monotonic()["ts"]


def timestamp():
    return _active.get()[4].now()["ts"]


def iso(ts):
    return _active.get()[4].iso_value(ts) if ts is not None else None


def direct_tools(catalog):
    return [name for name in _active.get()[2]["direct_tools"] if name in catalog]


def tool_purpose(name):
    """The shared directory purpose, when one exists independently of the description."""
    return (section("deferred_tools").get(name)
            or section("directory")["briefs"].get(name))


def tool_reference(spec):
    """One short, literal capability reference for the prompt and search receipts."""
    name = spec["name"]
    purpose = tool_purpose(name)
    if not purpose and (description := spec.get("binding", {}).get("desc") or spec.get("desc")):
        # Keep an author's description quoted and use its first line only.
        line = description.strip().partition("\n")[0].partition(". ")[0]
        purpose = " ".join(line.split())
        if len(purpose) > policy.recall.inline_chars:
            purpose = text("directory", "shortened", text=purpose[:policy.recall.inline_chars])
        purpose = codec().dumps(purpose, ensure_ascii=False)
    return text("directory", "item", name=name, purpose=purpose) if purpose else name


def delivery_hooks(frame):
    if frame.get("caller") or frame.get("reflection") or frame.get("delivery_hook"):
        return ()
    names = _active.get()[2]["hooks"]["before_delivery"]
    if not isinstance(names, list) or not all(isinstance(v, str) and v.strip() for v in names):
        raise ValueError("execution.yaml hooks.before_delivery requires a list of installed Skill IDs.")
    return names


def transitions():
    return _active.get()[2]["transitions"]


def completion_policy():
    active = _active.get(None)
    return (active[2] if active is not None else data_text("agent/todos", "execution.yaml"))["completion"]


def input_policy():
    active = _active.get(None)
    return (active[2] if active is not None else data_text("agent/todos", "execution.yaml"))["model_input"]


class Applied(dict):
    """Only a recorded runtime.apply call can mark a result as an internal batch."""


async def run(name, inputs):
    """Propagate the step's actual receipt including any partial output on failure."""
    envelope = await _active.get()[1].arun_callable(name, inputs)
    value = envelope.get("result")
    applied = False
    if (envelope.get("calls") or [None])[-1] == "demand_engine.run" and isinstance(value, dict):
        applied = (value.get("calls") or [None])[-1] == "runtime.apply"
        value = value.get("result", value)
    if not envelope.get("ok"):
        failed = envelope.get("failed") or envelope
        value = dict(value) if isinstance(value, dict) else {}
        value["ok"] = False
        value.setdefault("error", failed.get("error") or failed.get("code") or name)
    return Applied(value) if applied and isinstance(value, dict) else value


def output_reserve(capacity):
    if not capacity:
        return 0
    floor = policy_minimum("context.output_reserve")
    return min(policy.context.output_reserve, max(floor, capacity // policy.context.reserve_divisor))


async def measure(ctx, payload, *, budget=None, counts=None):
    """Verify a pressured resident estimate before changing the proposed input."""
    size = await ctx.api.acall("llm.input_size", payload, caller=None)
    key = size.get("local_count_key")
    if not key or size.get("exact"):
        return size
    if counts and key in counts:
        return counts[key]
    if budget is None:
        budget = size["capacity"] - output_reserve(size["capacity"])
    if size["input_tokens"] <= budget:
        return size
    return await verify_count(ctx, payload, size, counts=counts)


async def verify_count(ctx, payload, size, *, counts=None):
    """Use the same local verification for pressured candidates and the final decision."""
    key = size.get("local_count_key")
    if not key or size.get("exact") or counts and counts.get("tokenizer_unavailable"):
        return size
    checked = await ctx.api.acall("llm.input_size", dict(payload, verify_local_count=key), caller=None)
    if checked.get("exact") and checked.get("local_count_key") == key:
        if counts is not None:
            counts[key] = checked
        return checked
    if counts is not None:
        counts["tokenizer_unavailable"] = True
    return size
