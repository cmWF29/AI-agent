"""Re-sample one immutable model request without entering the ticket execution loop."""
from copy import deepcopy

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
    if not tools and request and request.get("response_format"):
        tools = request["response_format"]["json_schema"]["schema"].get("x-hive-tools", [])
    matches = [t["function"] for t in tools if t["function"]["name"] == edit.get("tool")]
    if len(matches) != 1:
        raise ValueError("Select a tool offered in this recording.")
    field = matches[0]
    if edit.get("parameter"):
        field = field["parameters"]
        for key in edit["parameter"]:
            field = field["properties"][key]
    return field, "description"


def _request(ctx, payload):
    wires = payload.get("wire") or []
    index = payload["exchange"]
    if not 0 <= index < len(wires):
        raise ValueError("No model request recorded at this position.")
    body = ctx.codec.loads(wires[index]["request"])
    if not isinstance(body, dict) or not body.get("messages"):
        raise ValueError("Select a recorded model request.")
    request = dict(llm_profile="pc", messages=body["messages"])
    options = body.get("options")
    if isinstance(options, dict):
        if "num_predict" in options:
            request["output_tokens"] = options["num_predict"]
        if "temperature" in options:
            request["temperature"] = options["temperature"]
    recorded = payload.get("recorded")
    archived_format = deepcopy(recorded.get("response_format")) if isinstance(recorded, dict) else None
    if body.get("tools"):
        request["tools"] = deepcopy(body["tools"])
    elif archived_format:
        request["response_format"] = archived_format
    elif body.get("response_format"):
        request["response_format"] = deepcopy(body["response_format"])
    elif body.get("format"):
        schema = deepcopy(body["format"])
        for branch in schema.get("anyOf", ()):
            notes = branch.get("properties", {}).get("note_responses")
            if notes and any("description" in field for field in notes.get("properties", {}).values()):
                notes["x-hive-public-descriptions"] = True
        request["response_format"] = dict(type="json_schema", json_schema=dict(schema=schema))
    else:
        raise ValueError("This recording has no supported decision format.")
    if "response_format" in request:
        schema = request["response_format"]["json_schema"]["schema"]
        for branch in schema.get("anyOf", ()):
            notes = branch.get("properties", {}).get("note_responses")
            if notes and any(field.get("type") != "object" for field in notes["properties"].values()):
                raise ValueError("Recorded Note responses must use structured choices.")
    seen = set()
    for edit in payload["edits"]:
        field, key = _field(body, edit, request)
        if (id(field), key) in seen or field.get(key, "") != edit["original"]:
            raise ValueError("Prompt text changed or the same field was edited twice. Reopen the round.")
        seen.add((id(field), key))
        field[key] = edit["text"]
    if isinstance(options, dict):
        body = dict(body, messages=request["messages"])
        if request.get("tools"):
            body["tools"] = request["tools"]
        request["replay_request"] = body
    return request


def target(ctx, payload, request):
    profile = payload.get("target_profile") or "pc"
    if profile == "pc":
        return
    if not (request.get("tools") or request.get("response_format")):
        raise ValueError("This recording has no recorded decision contract.")
    config = _context.model_config(ctx, dict(llm_profile=profile))
    if not config.get("model") or not config.get("base_url"):
        raise ValueError("The selected model profile is not configured.")
    # Retain the messages and native contracts, not the source provider's sampling options.
    request.pop("replay_request")
    request.pop("output_tokens", None)
    request.pop("temperature", None)
    request["llm_profile"] = profile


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
        tools = request.get("tools")
        if not tools:
            turn["decision_mode"] = "json_schema"
            schema = request["response_format"]["json_schema"]["schema"]
            tools = _schema.correction_tools(schema)
            for variant in schema.get("anyOf", ()):
                responses = variant.get("properties", {}).get("note_responses")
                if responses:
                    turn["note_response_indices"] = list(responses["required"])
                    break
        operations, reply = _format.decision(result, tools, turn)
        if "note_responses" in turn:
            display["note_responses"] = turn["note_responses"]
        if not operations:
            _frames.check_completion(pending_operations)
            return dict(display, verdict="Reply", text=reply, repairs=turn.get("format_repairs", []))
        done, _, _ = _frames.schedule(operations)
        if done:
            _frames.check_completion(pending_operations)
        display.update(calls=operations, repairs=turn.get("format_repairs", []))
        return dict(display, verdict="Proposed")
    except _graph.Gap as exc:
        return dict(display, verdict="Rejected", diagnostic=str(exc))


async def sample(ctx, payload):
    try:
        request = _request(ctx, payload)
        target(ctx, payload, request)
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
