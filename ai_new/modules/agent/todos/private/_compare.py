"""Re-sample one immutable model request without entering the ticket execution loop."""
from copy import deepcopy

from hive_policy import policy, provider_tools, resident_sampling

from . import _context, _contract, _format, _frames, _graph, _schema


def _field(body, edit, request=None):
    if "message" in edit:
        pos = edit["message"]
        if "tool" in edit or "parameter" in edit or not 0 <= pos < len(body["messages"]):
            raise ValueError("Choose one recorded message or tool description.")
        message = body["messages"][pos]
        if message["role"] not in ("user", "system") or not isinstance(message["content"], str):
            raise ValueError("Only system and user message text can change.")
        return message, "content"
    tools = (request or body).get("tools", [])
    matches = [t["function"] for t in tools if t["function"]["name"] == edit.get("tool")]
    if len(matches) != 1:
        raise ValueError("Select a tool offered in this recording.")
    field = matches[0]
    if edit.get("parameter"):
        field = field["parameters"]
        for key in edit["parameter"]:
            field = field["properties"][key]
    return field, "description"


def _check_sampling(codec, wire, body):
    expected = resident_sampling(policy.pc.decoder, body["tools"], body.get("think"),
                                 body["options"].get("temperature"))
    try:
        event = codec.loads(wire["response"].partition("\n")[0])
        decoder = event["decoder_request"]
    except (AttributeError, KeyError, TypeError, ValueError):
        decoder = None
    for source in (body["native"], decoder):
        if (not isinstance(source, dict) or any(type(source.get(key)) not in (int, float)
                                                or source[key] != value for key, value in expected.items())):
            raise ValueError("Recorded sampling settings are missing or differ from the current PC settings. "
                             "Rebuild the checkpoint or select a different target profile.")


def _request(ctx, payload, *, rebuild=False):
    wires = payload.get("wire") or []
    index = payload["exchange"]
    if not 0 <= index < len(wires):
        raise ValueError("No model request recorded at this position.")
    body = ctx.codec.loads(wires[index]["request"])
    if not isinstance(body, dict) or not body.get("messages"):
        raise ValueError("Select a recorded model request.")
    options = body.get("options")
    if not isinstance(options, dict):
        raise ValueError("Select a recorded PC request with its original provider options.")
    recorded = payload.get("recorded")
    if not isinstance(recorded, dict) or recorded.get("messages") != body["messages"]:
        raise ValueError("The provider request does not match the recorded model input.")
    request = dict(llm_profile="pc", messages=body["messages"])
    if "num_predict" in options:
        request["output_tokens"] = options["num_predict"]
    if "temperature" in options:
        request["temperature"] = options["temperature"]
    if body.get("format") and recorded.get("response_format") and "tools" not in body and "tools" not in recorded:
        if rebuild:
            # A retired recording can anchor a fresh preparation, never a model submission.
            return dict(llm_profile="pc", model=body["model"])
        raise ValueError("This recording predates native tool decisions. Rebuild the checkpoint.")
    def wire_tools(tools):
        # The archive precedes provider formatting. Check the original PC
        # encoding even when the sample will run on a different profile.
        return tools if "native" in body else provider_tools(tools, ctx.codec)

    if (not body.get("tools") or "format" in body or "response_format" in body
            or "response_format" in recorded or body["tools"] != wire_tools(recorded.get("tools"))):
        raise ValueError("The recorded native tool definitions do not match the archived request.")
    boundary = recorded.get("native_prefix_chars") if "native" in body else None
    tail_state = recorded.get("native_tail_state") if "native" in body else None
    if body.get("native_prefix_chars") != boundary or body.get("native_tail_state") != tail_state:
        raise ValueError("The recorded tool menu boundary does not match the archived request.")
    tail = recorded.get("native_tail_tools") if "native" in body else None
    if body.get("native_tail_tools") != tail:
        raise ValueError("Loaded tool placement does not match the archived request.")
    if rebuild:
        # Only the model anchors a rebuild. The fitted request supplies fresh tools and syntax.
        return dict(llm_profile="pc", model=body.get("model"))
    if "native" in body and (payload.get("target_profile") or "pc") == "pc":
        if (any(m.get("reasoning_blocks") for m in request["messages"])
                and recorded.get("reasoning_route") != _frames.reasoning_route(ctx, request)):
            raise ValueError("The private reasoning belongs to another model configuration. Rebuild the checkpoint.")
        _check_sampling(ctx.codec, wires[index], body)
    request["tools"] = deepcopy(recorded["tools"])
    names = payload.get("operation_names")
    if names is not None and names != [tool["function"]["name"] for tool in request["tools"]]:
        raise ValueError("This recording contains a retired control. Rebuild the checkpoint.")
    _schema.check_parameters(request["tools"])
    seen = set()
    for edit in payload["edits"]:
        field, key = _field(body, edit, request)
        if (id(field), key) in seen or field.get(key, "") != edit["original"]:
            raise ValueError("Prompt text changed or the same field was edited twice. Reopen the round.")
        seen.add((id(field), key))
        if edit["text"] == edit["original"]:
            continue
        if field is body["messages"][0]:
            # A free-form system replacement has no archived section spans.
            body.pop("native_prefix_chars", None)
            if body.pop("native_tail_state", None):
                body.pop("native_tail_tools", None)
        field[key] = edit["text"]
    if "native_prefix_chars" in body:
        request["native_prefix_chars"] = body["native_prefix_chars"]
        if "native_tail_state" in body:
            request["native_tail_state"] = body["native_tail_state"]
    if "native_tail_tools" in recorded and (not tail_state or "native_tail_state" in body):
        request["native_tail_tools"] = recorded["native_tail_tools"]
    body["tools"] = wire_tools(request["tools"])
    request["replay_request"] = body
    return request


def target(ctx, payload, request):
    profile = payload.get("target_profile") or "pc"
    if profile == "pc":
        return
    config = _context.model_config(ctx, dict(llm_profile=profile))
    if not config.get("model") or not config.get("base_url"):
        raise ValueError("The selected model profile is not configured.")
    if "messages" in request:
        if _frames.requires_reasoning(ctx, config) and any(m.get("tool_calls") for m in request["messages"]):
            raise ValueError("The target requires its own tool reasoning. Rebuild the checkpoint.")
        for message in request["messages"]:
            message.pop("reasoning_blocks", None)
    # The target supplies sampling options. Retain the fitted layout for
    # profiles sharing a decoder. Only the native adapter puts it on the wire.
    request.pop("model", None)
    request.pop("replay_request", None)
    request.pop("output_tokens", None)
    request.pop("temperature", None)
    request["llm_profile"] = profile


async def layout_budget(ctx, request, turn, candidate=None):
    """Check the proposed rendering before committing a replay edit or a receipt layout."""
    profile = request.get("llm_profile", "pc")
    measure = dict(messages=request["messages"] if candidate is None else candidate,
                   tools=request["tools"], llm_profile=profile)
    if "native_prefix_chars" in request:
        measure["native_prefix_chars"] = request["native_prefix_chars"]
        if "native_tail_state" in request:
            measure["native_tail_state"] = request["native_tail_state"]
    if "native_tail_tools" in request:
        measure["native_tail_tools"] = request["native_tail_tools"]
    size = await ctx.api.acall("llm.input_size", measure, caller=None)
    # A target may share the resident or declare a smaller generation limit.
    local = bool(size.get("local_count_key"))
    bounded = local or "max_output_tokens" in size
    if candidate is None and not bounded and "replay_request" not in request:
        return None
    size = await _contract.verify_count(ctx, measure, size)
    window = (turn or {}).get("window") or {}
    capacity = size.get("capacity")
    if not capacity and profile == "pc":
        capacity = window.get("capacity") or request.get("replay_request", {}).get("options", {}).get("num_ctx")
    if not capacity:
        capacity = _context.model_config(ctx, measure).get("context_length")
    if not size.get("ok") or not capacity:
        return _contract.text("fit", "measure")
    used = size.get("input_tokens")
    if used is None:
        used = _context.estimate(ctx.codec.dumps(measure, ensure_ascii=False))
    reserve = _contract.output_reserve(capacity)
    if capacity - used < reserve:
        return _contract.text("fit", "replay_reserve", used=used, capacity=capacity, reserve=reserve)
    available = capacity - used
    available = min(available, size.get("max_output_tokens", available))
    if bounded or "output_tokens" in request or "replay_request" in request:
        available = request["output_tokens"] = min(request.get("output_tokens", available), available)
        if "replay_request" in request:
            request["replay_request"]["options"]["num_predict"] = available
    if turn is not None:
        turn["window"] = dict(window, capacity=capacity, reserved=reserve, input_tokens=used,
                              output_tokens=available, exact=size.get("exact", False))
        if size.get("method"):
            turn["window"]["method"] = size["method"]
        else:
            turn["window"].pop("method", None)
    return None


async def edit_budget(ctx, request, turn=None):
    """An edited PC replay must fit without dropping any of the selected changes."""
    if reason := await layout_budget(ctx, request, turn):
        raise ValueError(reason)


def _preview(result, request, pending_operations=()):
    calls = result.get("tool_calls") or []
    text = result.get("content") or ""
    finish = result.get("finish") or ""
    display = dict(text=text, finish=finish, calls=calls, repairs=[], usage=result.get("usage"),
                   inference=(result.get("wire") or {}).get("inference"))
    if result.get("ok") is False or finish not in ("stop", "tool_calls"):
        return dict(display, verdict="Incomplete", diagnostic=result.get("error") or finish)
    turn = {}
    try:
        operations, reply = _format.decision(result, request, turn)
        if operations:
            done, _, _ = _frames.schedule(operations)
            if done:
                _frames.check_completion(pending_operations)
            display.update(verdict="Proposed", calls=operations)
        else:
            _frames.check_completion(pending_operations)
            display.update(verdict="Reply", text=reply)
    except _graph.Gap as exc:
        display.update(verdict="Rejected", diagnostic=str(exc))
    display["repairs"] = turn.get("format_repairs", [])
    return display


async def sample(ctx, payload):
    with ctx.resident_counts():
        try:
            with _contract.bind(payload["prompts"], ctx.demand_engine, payload["execution"], ctx.codec, ctx.clock):
                request = _request(ctx, payload)
                target(ctx, payload, request)
                if "replay_request" not in request or any(edit["text"] != edit["original"] for edit in payload["edits"]):
                    await edit_budget(ctx, request)
        except (KeyError, TypeError, ValueError, IndexError, _graph.Gap) as exc:
            raise ctx.ApiError(f"Cannot replay this prompt. {exc}", code="bad_replay", status=400) from exc
        result = await ctx.api.acall("llm.chat", request, caller=None)
    with _contract.bind(payload["prompts"], ctx.demand_engine, payload["execution"], ctx.codec, ctx.clock):
        sample = _preview(result, request, payload.get("pending_operations"))
        sample["target_profile"] = request["llm_profile"]
        wire = (result.get("wire") or {}).get("request")
        if wire:
            sample["request"] = ctx.codec.loads(wire)
        return sample
