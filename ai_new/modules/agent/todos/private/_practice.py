"""Project tools on the same dependency graph as the interview and its decisions."""
from . import _graph as graph
from . import _retrieval as retrieval
from . import _skills as skills
from . import _tool_labels as labels


def add(nodes, after):
    item = graph.node("todo/practice/" + str(len(nodes)), "practice",
                      "Use a project tool for a missing observation or explain what remains unknown.", [after])
    for other in nodes:
        if after in other["after"]:
            other["after"] = [item["id"] if k == after else k for k in other["after"]]
    nodes.insert(next(i for i, n in enumerate(nodes) if n["id"] == after) + 1, item)
    graph.ready(nodes)


async def available(rec, policy, demand, ctx):
    access = rec["meta"].get("tool_access")
    if access not in (None, "read"):
        return {}
    items = (await demand(ctx, "position-tools", dict(project=rec["project"])))["items"]
    return {item["name"]: item for item in items if access is None or item["name"] in policy["read_tools"]}


def request_context(rec, cfg):
    src = skills.evidence_rows(cfg)
    summary = skills.brief(rec)
    history = [n["result"] for n in rec["todos"] if n["kind"] == "practice" and n["status"] == "done"]
    focus = {k: src[k] for k in ("file", "scope", "requirement", "observations", "assignment", "partial") if k in src}
    if src.get("code"):
        focus["source_excerpt"] = skills.excerpt(src["code"], 1500)
    return dict(objective=rec["meta"]["request"], target=focus, interview=summary,
                prior_calls=len(history), last=history[-1] if history else None)


def tool_result(value, encode, ctx):
    raw = encode(ctx, value)
    ok, truncated = isinstance(value, dict), len(raw) > 2400
    code = None
    while isinstance(value, dict):
        if code in (None, 0, "ok"):
            code = value.get("code", code)
        ok = ok and value.get("ok", True) and code in (None, 0, "ok")
        truncated = truncated or bool(value.get("truncated"))
        value = value.get("result")
    return dict(status="returned" if ok else "failed", code=code, output=skills.excerpt(raw, 2400),
                truncated=truncated)


async def execute(ctx, rec, node, policy, paths, ask, function, call, demand, encode, ticket):
    cfg = policy["bindings"]
    items = await available(rec, policy, demand, ctx)
    if not items:
        return dict(status="unavailable", reason="No project tools are available for this ticket.")
    info = request_context(rec, cfg)
    query = info["objective"] + " " + str(info["interview"]) + " " + str(info["target"])
    ranking = retrieval.ranked(query, [(k, k + " " + v.get("desc", ""), [k]) for k, v in items.items()])
    learned = labels.recall(ctx, list(items.values()), query, node)
    if learned:
        info["selection_questions"] = learned
    names = list(dict.fromkeys([h["id"] for h in learned + ranking] + list(items)))
    options = dict(operation=dict(type="string", enum=names + ["finish"]),
                   purpose=dict(type="string"))
    schema = function("choose_observation", "Choose a registered tool or finish this evidence collection.",
                      options, list(options))
    prompt = dict(info, available=names, correction=node.get("error", ""),
                  examples={k: skills.excerpt(items[k].get("desc", ""), 165) for k in names[:6]})
    choice = await ask(ctx, node, policy["evidence_selection"], prompt, schema)
    name = choice.get("operation")
    purpose = skills.required_text(choice, "purpose")
    if name == "finish":
        return dict(status="finished", reason=purpose)
    if name not in items:
        raise graph.Gap("Select an available project tool.")
    schema = next(s for s in call(ctx, "react.schemas", tools=[items[name]]) if s["function"]["name"] == name)
    tool = schema["function"]
    spec = tool["parameters"]
    bound_workspace = name in ("repo_read", "shell") and cfg.get("workspace")
    if bound_workspace:
        spec = dict(spec, properties={k: v for k, v in spec["properties"].items() if k != "cwd"},
                    required=[k for k in spec.get("required", []) if k != "cwd"])
        schema = dict(schema, function=dict(tool, parameters=spec))
    payload = dict(info, purpose=purpose, operation=name, description=tool.get("description"),
                   parameters=spec, project=rec["project"], ticket=rec["ticket"],
                   usage=policy.get("usage", {}).get(name))
    if bound_workspace:
        payload["workspace"] = "The runner sets the repository root. Use relative paths."
    if name == "repo_read" and info["target"].get("file"):
        payload["read_target"] = dict(argv=["cat", info["target"]["file"]])
    args = await ask(ctx, node, policy["evidence_action"], payload, schema)
    if set(args) - spec["properties"].keys() or set(spec.get("required", [])) - args.keys():
        raise graph.Gap("Supply exactly the registered parameters for " + name)
    for key in ("ticket", "project"):
        if key in args and args[key] != rec[key]:
            raise graph.Gap("Keep the current " + key + " for " + name)
    if bound_workspace:
        args["cwd"] = bound_workspace
    identity = dict(tool=name, arguments=args)
    signature = call(ctx, "codec.digest", text=encode(ctx, identity))["hex"]
    if info["last"] and info["last"].get("input_sha256") == signature:
        raise graph.Gap("Same tool and arguments. Inspect the last result, change the probe or finish with a gap.")
    if name not in await available(rec, policy, demand, ctx):
        raise graph.Gap("The project disabled " + name + " before execution.")
    ticket(ctx, rec, paths)
    result = await ctx.api.acall("tools.execute", dict(name=name, args=args, session=rec, defer=True), caller=None)
    if result.get("deferred"):
        result = await demand(ctx, result["demand"], result["input"])
    digest = call(ctx, "codec.digest", text=encode(ctx, result))["hex"]
    node["receipt"] = dict(identity, input_sha256=signature, result_sha256=digest)
    return dict(node["receipt"], purpose=purpose, **tool_result(result, encode, ctx))
