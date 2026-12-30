"""One read-only Skill preview shared by the console and the Checklist tool."""

from . import _contract as contract
from . import _content, _label_tree, _recall, _tool_labels


async def suggestions(ctx, markdown, tools, stored):
    """Query the same complete path vectors used by explicit tool search."""
    active = _tool_labels.active(ctx, tools.values(), stored)
    documents = {tuple(path): dict(text=_content.join(path), origin={})
                 for row in active.values() for path in _tool_labels.routes(row) if path}
    trace = {}
    await _recall.ranked(ctx, markdown, documents, "tools", trace)
    return trace["selected"]


def request(markdown, paths):
    options = contract.skill_options()
    string = dict(type="string", pattern=r"\S")
    strings = dict(type="array", items=string)
    fields = dict(path=strings, overview=string, steps=strings, focus=strings, prerequisites=strings)
    schema = dict(type="object", properties=fields, required=list(fields), additionalProperties=False)
    parts = [contract.text("skill", "system")]
    if paths:
        rendered = contract.codec().dumps(paths, ensure_ascii=False, separators=(",", ":"))
        parts.append(contract.text("skill", "paths", paths=rendered))
    parts.append(contract.text("skill", "source", markdown=markdown))
    return dict(local_only=True, llm_profile=options["profile"], local_think=options["think"],
                messages=[dict(role="user", content="\n\n".join(parts))],
                response_format=dict(type="json_schema",
                                     json_schema=dict(name="skill_preview", strict=True, schema=schema)))


def parse(ctx, response, schema):
    codec = contract.codec()
    try:
        doc = codec.loads(response, object_pairs_hook=codec.distinct_fields)
    except (ValueError, TypeError, RecursionError):
        raise ValueError(contract.text("skill", "invalid")) from None
    if (not isinstance(doc, dict) or doc.keys() != schema["properties"].keys()
            or not isinstance(doc["overview"], str)
            or any(not isinstance(doc[k], list) or any(not isinstance(v, str) or not v.strip() for v in doc[k])
                   for k in ("steps", "focus", "path", "prerequisites"))
            or not doc["steps"] or len(doc["steps"]) != len(doc["focus"])
            or any(title.splitlines() != [title] for title in doc["focus"])):
        raise ValueError(contract.text("skill", "invalid"))
    root, *steps = doc["steps"]
    tree = []
    for step in steps:
        tree.append(dict(id=str(len(tree) + 1), parent="", step=step, receive=[tree[-1]["id"] if tree else ""]))
    proposal = dict(path=_label_tree.prefix(doc["path"]), overview=doc["overview"], step=root, tree=tree,
                    **_label_tree.assign_focus(doc, {}, tree))
    _label_tree.save(ctx, {}, proposal, None)
    return dict(ok=True, proposal=proposal, prerequisites=doc["prerequisites"], saved=False)


async def fits(ctx, payload):
    size = await ctx.api.acall("llm.input_size", payload, caller=None)
    used, capacity = size.get("input_tokens"), size.get("capacity")
    if not size.get("ok") or type(used) is not int or type(capacity) is not int or min(used, capacity) <= 0:
        raise ValueError(contract.text("skill", "unavailable", reason=size.get("code") or "llm.input_size"))
    return used <= capacity - contract.output_reserve(capacity)


async def preview(ctx, markdown, tools, stored):
    if not isinstance(markdown, str) or not markdown.strip():
        raise ValueError(contract.text("skill", "missing"))
    payload = request(markdown, [])
    if not await fits(ctx, payload):
        raise ValueError(contract.text("skill", "capacity"))
    paths = await suggestions(ctx, markdown, tools, stored)
    kept = []
    for path in paths:
        candidate = request(markdown, [*kept, path])
        if await fits(ctx, candidate):
            kept.append(path)
            payload = candidate
    result = await ctx.api.acall("llm.chat", payload, caller=None)
    if result.get("ok") is False or result.get("finish") != "stop" or result.get("tool_calls"):
        raise ValueError(contract.text("skill", "unavailable", reason=result.get("code") or result.get("finish")))
    return parse(ctx, result.get("content"), payload["response_format"]["json_schema"]["schema"])


async def operate(ctx, args, session=None):
    if args.get("action") != "adapt":
        result = _label_tree.operate(ctx, args, session)
        if result.get("ok") and args.get("action") in ("save", "move", "remove"):
            result.update(await _recall.reconcile_checklists(ctx))
        return result
    try:
        if set(args) - {"action", "markdown"}:
            raise ValueError(contract.text("skill", "missing"))
        return await preview(ctx, args.get("markdown"), _tool_labels.eligible(session or dict(catalog={})),
                             _tool_labels.read(ctx))
    except ValueError as exc:
        return dict(ok=False, code="skill_preview", error=str(exc), saved=False)
