"""One read-only Skill preview shared by the console and the Checklist tool."""

from . import _contract as contract
from . import _label_tree, _tool_labels


def request(markdown, tools):
    options = contract.skill_options()
    string = dict(type="string", pattern=r"\S")
    strings = dict(type="array", items=string)
    fields = dict(path=strings, overview=string, steps=strings, prerequisites=strings,
                  tools=dict(type="array", items=dict(type="string", enum=sorted(tools))))
    schema = dict(type="object", properties=fields, required=list(fields), additionalProperties=False)
    catalog = {name: tools[name].get("desc", "") for name in sorted(tools)}
    text = contract.text("skill", "source", tools=contract.codec().dumps(catalog, ensure_ascii=False),
                         markdown=markdown)
    return dict(local_only=True, llm_profile=options["profile"],
                messages=[dict(role="user", content=contract.text("skill", "system") + "\n\n" + text)],
                response_format=dict(type="json_schema",
                                     json_schema=dict(name="skill_preview", strict=True, schema=schema)))


def parse(ctx, response, tools, schema):
    codec = contract.codec()
    try:
        doc = codec.loads(response, object_pairs_hook=codec.distinct_fields)
    except (ValueError, TypeError, RecursionError):
        raise ValueError(contract.text("skill", "invalid")) from None
    if (not isinstance(doc, dict) or doc.keys() != schema["properties"].keys()
            or not isinstance(doc["overview"], str)
            or any(not isinstance(doc[k], list) or any(not isinstance(v, str) or not v.strip() for v in doc[k])
                   for k in ("steps", "path", "tools", "prerequisites"))
            or not doc["steps"]):
        raise ValueError(contract.text("skill", "invalid"))
    missing = set(doc["tools"]) - tools.keys()
    if missing:
        raise ValueError(contract.text("skill", "tools", names=", ".join(sorted(missing))))
    root, *steps = doc["steps"]
    tree = []
    for step in steps:
        tree.append(dict(id=str(len(tree) + 1), parent="", step=step, receive=[tree[-1]["id"] if tree else ""]))
    proposal = dict(path=doc["path"], overview=doc["overview"], step=root, tree=tree, tools=doc["tools"])
    _label_tree.save(ctx, {}, proposal, None)
    return dict(ok=True, proposal=proposal, prerequisites=doc["prerequisites"], saved=False)


async def preview(ctx, markdown, tools):
    if not isinstance(markdown, str) or not markdown.strip():
        raise ValueError(contract.text("skill", "missing"))
    payload = request(markdown, tools)
    size = await ctx.api.acall("llm.input_size", payload, caller=None)
    used, capacity = size.get("input_tokens"), size.get("capacity")
    if not size.get("ok") or type(used) is not int or type(capacity) is not int or min(used, capacity) <= 0:
        raise ValueError(contract.text("skill", "unavailable", reason=size.get("code") or "llm.input_size"))
    if used > capacity - contract.output_reserve(capacity):
        raise ValueError(contract.text("skill", "capacity"))
    result = await ctx.api.acall("llm.chat", dict(payload, local_think=contract.skill_options()["think"]), caller=None)
    if result.get("ok") is False or result.get("finish") != "stop" or result.get("tool_calls"):
        raise ValueError(contract.text("skill", "unavailable", reason=result.get("code") or result.get("finish")))
    return parse(ctx, result.get("content"), tools, payload["response_format"]["json_schema"]["schema"])


async def operate(ctx, args, session=None):
    if args.get("action") != "adapt":
        return _label_tree.operate(ctx, args, session)
    try:
        if set(args) - {"action", "markdown"}:
            raise ValueError(contract.text("skill", "missing"))
        return await preview(ctx, args.get("markdown"), _tool_labels.eligible(session or dict(catalog={})))
    except ValueError as exc:
        return dict(ok=False, code="skill_preview", error=str(exc), saved=False)
