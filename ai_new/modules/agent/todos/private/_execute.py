"""Run isolated work nodes inside the session that owns the ticket."""
import asyncio
from copy import deepcopy

from . import _graph as graph
from . import _skills as skills
from . import _scheduler as scheduler
from . import _retrieval as retrieval
from . import _bootstrap as bootstrap
from . import _practice as practice
from . import _tool_labels as labels
from . import _context as window


def call(ctx, name, **args):
    result = ctx.api.call(name, args, caller=None)
    if isinstance(result, dict) and result.get("ok") is False:
        raise graph.Gap(str(result.get("error") or result.get("code") or name))
    return result


def read(ctx, module, path):
    return call(ctx, "store.read", module=module, path=path).get("value") or {}


def encode(ctx, value):
    return call(ctx, "codec.json_encode", value=value)["text"]


def function(name, description, properties, required):
    return {"type": "function", "function": dict(name=name, description=description,
            parameters=dict(type="object", properties=properties, required=required))}


def modes(rec):
    access = rec["meta"].get("tool_access")
    if access is None:
        return ["inspect", "answer", "workflow"]
    return ["inspect", "answer"] if access == "read" else ["answer"]


def decision_schema(available):
    identifier = dict(type="string")
    item = dict(type="object", required=["id", "task", "mode"], properties={
        "id": identifier, "task": dict(type="string", description="One bounded action, preserve exact paths."),
        "mode": dict(type="string", enum=available),
        "after": dict(type="array", items=identifier, description="Required work ids.")})
    return function("decide_work", "Choose work inside this ticket. No sessions are created.",
                    {"work": dict(type="array", items=item)}, ["work"])


def parse_call(ctx, response, expected):
    calls = response.get("tool_calls") or []
    if len(calls) != 1 or calls[0].get("function", {}).get("name") != expected:
        raise graph.Gap("Call only " + expected)
    args = calls[0]["function"].get("arguments")
    if isinstance(args, str):
        args = call(ctx, "codec.json_decode", text=args).get("value")
    if not isinstance(args, dict):
        raise graph.Gap("Provide an argument object for " + expected)
    return args


def ticket(ctx, rec, paths):
    path = paths["ticket_path"]
    row = read(ctx, "agent/tickets", path)
    if row.get("pm") != rec["id"] or row.get("id") != rec["ticket"]:
        raise graph.Gap("Verify the graph owner binding for " + rec["ticket"])
    if row.get("frozen") or row.get("status") == "closed":
        raise graph.Gap("Ticket frozen or closed")
    return path, row


async def demand(ctx, name, data):
    response = await ctx.runtime.apply_demand(dict(kind="demand", id=name, input=data))
    if not response.get("ok"):
        fail = response.get("failed") or response.get("result") or response
        raise graph.Gap(name + ": " + str(fail.get("error") or fail.get("code") or fail.get("call")))
    return response["result"]


async def stage_view(ctx, operation, files=None, **args):
    value = await demand(ctx, "todo-stage", dict(files=files or [],
                                               params=dict(operation=operation, **args)))
    if not value.get("ok"):
        raise graph.Gap(str(value.get("error") or value.get("code") or "Stage unavailable"))
    return value


async def permitted(ctx, rec, contract, stage, policy, inspect):
    available = (await demand(ctx, "position-tools", dict(project=rec["project"])))["items"]
    tools = (await stage_view(ctx, "select", contract=contract, active=[stage], items=available))["items"]
    return [t for t in tools if t["name"] not in policy["excluded_tools"]
            and (not inspect or t["name"] in policy["read_tools"])]


def scope(ctx, rec, node):
    nodes = rec["todos"]
    payload = dict(request=rec["meta"]["request"],
                   task=node["text"], inputs=graph.inputs(nodes, node))
    for item in payload["inputs"]:
        item.pop("todo", None)
        if "question" in item:
            item["question"] = dict(ask=item["question"]["ask"])
    if node.get("question"):
        payload["inputs"] = [i for i in payload["inputs"] if "question" not in i]
        payload["question"] = node["question"]
        assignment = next((n for n in nodes if n["kind"] == "result" and n["parent"] == node["parent"]), None)
        payload["task"] = assignment["text"] if assignment else payload["request"]
    if node["id"].startswith("todo/work/"):
        payload.pop("request")
    if node.get("focus"):
        payload["requested_finding_not_evidence"] = node["focus"]
    if node.get("error"):
        payload["previous_error"] = node["error"]
    return payload


async def ask(ctx, node, instruction, payload, schema=None):
    messages = [{"role": "user", "content": encode(ctx, dict(instruction=instruction, **payload))}]
    return await ask_messages(ctx, node, messages, schema)


async def ask_messages(ctx, node, messages, schema):
    schemas = [schema] if schema else []
    response = await model_reply(ctx, node, messages, schemas)
    if schema:
        return parse_call(ctx, response, schema["function"]["name"])
    text = str(response.get("content") or "").strip()
    if not text or response.get("finish") == "length":
        raise graph.Gap("Provide a complete answer to " + node["id"])
    return text


async def model_reply(ctx, node, messages, schemas):
    fingerprint = call(ctx, "codec.digest", text=encode(ctx, [messages, schemas]))["hex"]
    response = await demand(ctx, "llm-chat", dict(messages=messages, tools=schemas, temperature=0))
    node["last_response"] = scheduler.fingerprint(ctx, [response.get("content"),
           [c.get("function") for c in response.get("tool_calls") or []]], call, encode)
    names = [c["function"]["name"] for c in response.get("tool_calls") or []]
    node.setdefault("calls", []).append(dict(attempt=node["attempts"], input_sha256=fingerprint,
         tool=names[0] if names else "", usage=response.get("usage") or {}))
    if response.get("ok") is False:
        raise graph.Gap(str(response.get("error") or "Model request failed")[:360])
    return response


async def inspect_tool(ctx, rec, node, policy, contract, paths, payload):
    tools = await permitted(ctx, rec, contract, contract["initial"], policy, True)
    failures = node.get("failed_reads", [])
    allowed = {t["name"] for t in tools}
    menu = {name: scope for name, scope in policy["read_tools"].items() if name in allowed}
    request = rec["meta"]["request"]
    query = request + " " + payload["task"]
    matches = retrieval.ranked(query, [(key, desc, [key]) for key, desc in menu.items()])
    learned = labels.recall(ctx, tools, query, node)
    payload = dict(request=request, task=payload["task"],
                   matches=list(dict.fromkeys(h["id"] for h in learned + matches)))
    if learned:
        payload["selection_questions"] = learned
    if failures:
        payload["previous_error"] = failures[-1]["error"]
    if not menu:
        raise graph.Gap("No read tools available for " + node["id"])
    chooser = function("choose_tool", "Select one applicable read operation.",
                       {"name": dict(type="string", enum=[*menu, "NONE"])}, ["name"])
    choice = await ask(ctx, node, policy["selection"], dict(payload, available=menu), chooser)
    name = choice.get("name")
    if name not in menu:
        raise graph.Gap("No authorized match. Check the requested observation and available tools.")
    node["receipt"] = dict(tool=name, offered=list(menu))
    schemas = call(ctx, "react.schemas", tools=tools)
    schema = next(s for s in schemas if s["function"]["name"] == name)
    if name == "repo_read":
        schema = deepcopy(schema)
        schema["function"]["parameters"]["properties"].pop("cwd", None)
    arguments = dict(task=payload["task"], request=request, operation=name,
                     description=schema["function"].get("description"),
                     usage=policy.get("usage", {}).get(name))
    if failures:
        arguments.update(previous=failures[-1], correction=node.get("strategy"))
    args = await ask(ctx, node, policy["action"], arguments, schema)
    node["receipt"]["arguments"] = args
    props = schema["function"]["parameters"]
    if set(args) - set(props["properties"]) or set(props["required"]) - set(args):
        raise graph.Gap(f"Check the argument names and required fields of {name}")
    for field, value in (("ticket", rec["ticket"]), ("project", rec["project"]), ("id", rec["ticket"])):
        if field in args and args[field] != value:
            raise graph.Gap("Wrong " + field + " for this ticket")
    ticket(ctx, rec, paths)
    if name not in {t["name"] for t in await permitted(ctx, rec, contract, contract["initial"], policy, True)}:
        raise graph.Gap("Tool was disabled before execution")
    result = await ctx.api.acall("tools.execute", dict(name=name, args=args, session=rec, defer=True), caller=None)
    if result.get("deferred"):
        result = await demand(ctx, result["demand"], result["input"])
    node["receipt"].update(result_sha256=call(ctx, "codec.digest", text=encode(ctx, result))["hex"])
    while isinstance(result, dict):
        if result.get("ok") is False or result.get("exists") is False or result.get("code", 0) not in (None, 0, "ok"):
            reason = result.get("error") or result.get("code") or "Check the path"
            receipt = {k: v for k, v in result.items() if k not in ("seconds", "elapsed")}
            node["receipt"]["evidence"] = scheduler.fingerprint(ctx, receipt, call, encode)
            raise graph.Gap(f"{name} failed. " + str(reason)[:320])
        if not isinstance(result.get("result"), dict):
            break
        result = result["result"]
    body = encode(ctx, result)
    return dict(tool=name, arguments=args, observation=body[:4000], truncated=len(body) > 4000)


def archive_turn(ctx, result):
    text = result.get("wire_text")
    if text:
        call(ctx, "store.write_text", module="agent/logs", path=result["wire_path"], text=text)


async def workflow(ctx, rec, node, policy, contract, paths, payload, limit):
    stage = node.get("stage") or contract["initial"]
    active = [stage]
    tools = await permitted(ctx, rec, contract, stage, policy, False)
    procedure = node["procedure"]
    if procedure.get("skill"):
        binding = read(ctx, "agent/todos", "bindings.yaml")
        disabled = read(ctx, "agent/projects", paths["project_path"]).get("overrides") or {}
        if (binding.get("project") != rec["project"] or procedure["skill"] not in binding.get("procedures", [])
                or procedure["skill"] in (disabled.get("skills") or [])):
            raise graph.Gap("The retrieved skill is no longer authorized for this project")
        tools = [t for t in tools if t["name"] in procedure["tools"]]
        payload.update(required=procedure["must_dos"], forbidden=procedure["forbidden"])
    block = (await stage_view(ctx, "select", contract=contract, active=active))["system"]
    tools = labels.prioritize(tools, labels.recall(ctx, tools, rec["meta"]["request"] + " " + node["text"], node))
    session = {k: rec[k] for k in ("id", "ticket", "project", "kind")}
    session.update(meta=dict(stage=stage, active=active), todos=rec["todos"])
    content = encode(ctx, dict(payload, previous=node.get("progress", [])))
    result = await ctx.api.acall("react.run", dict(
        session=session, messages=[dict(role="system", content=block), dict(role="user", content=content)],
        tools=tools, max_steps=limit, require_stage=True, stage_contract=contract,
        stage_active=active, stage_prev=stage, cancel={"id": rec["id"], "since": rec["updated"]}), caller=None)
    node.setdefault("calls", []).append(dict(attempt=node["attempts"], stage=stage,
                                               usage=result.get("usage") or {}))
    archive_turn(ctx, result)
    if result.get("failed") or result.get("cancelled") or not result.get("stage_approved"):
        raise graph.Gap(f"{stage} did not advance. Inspect the last tool observation before retrying.")
    final = result["stage"]
    listed = await demand(ctx, "ticket-files", {"id": rec["ticket"]})
    _, bound = ticket(ctx, rec, paths)
    check = await stage_view(ctx, "advance", contract=contract, active=active, prev=stage,
                 nxt=final,
                 called_tools=result.get("stage_actions"), commands=result.get("stage_commands"),
                 artifacts=result.get("stage_artifacts"), checked=result.get("checklist"),
                 todos=rec["todos"], verdict=result.get("verdict"), notes=bound.get("history"),
                 check_target_terminal=True, files=listed.get("items"))
    node["stage"] = final
    node.setdefault("progress", []).append(dict(stage=stage, to=check["stage"],
         tools=result.get("stage_actions"), summary=result.get("summary") or
         (result.get("last") or {}).get("content", "")))
    if final not in contract["terminals"]:
        return None
    return node["progress"]


async def perform(ctx, rec, node, policy, paths, limit):
    kind = node["kind"]
    if kind == "practice":
        return await practice.execute(ctx, rec, node, policy, paths, ask, function, call, demand, encode, ticket)
    meta = rec["meta"]
    series = meta.get("interview") or meta.get("retrieval", {}).get("series")
    if series:
        if kind == "question" and node["question"]["id"] in series["ids"] and not node["id"].startswith("todo/work/"):
            return await skills.inquire(ctx, rec, node, policy["bindings"], ask, function)
        if kind == "brief":
            return await skills.combine(ctx, rec, node, ask, function)
        if kind == "section":
            return await skills.read_section(ctx, rec, node, policy["bindings"], ask, function)
    if kind == "bootstrap":
        if "bootstrap" not in policy:
            raise graph.Gap("Learning is not enabled for this project.")
        return await bootstrap.execute(ctx, rec, node, policy, ask, function, call, encode)
    payload = scope(ctx, rec, node) if kind != "skill" else {}
    if kind in ("inspect", "workflow") and kind not in modes(rec):
        raise graph.Gap("This ticket no longer permits " + kind)
    if "bootstrap" in policy and kind == "question":
        schema = function("clarify", "Answer just this question in one sentence before planning.",
                          {"answer": dict(type="string")}, ["answer"])
        result = await ask(ctx, node, policy["question"],
                           dict(request=payload["request"], planning_question=node["question"]["ask"],
                                past_incident=node["question"]["raised_while"],
                                delivery=bootstrap.last(rec, "delivery"), subject=bootstrap.last(rec, "orient")), schema)
        return bootstrap.require(result, ["answer"])["answer"]
    if "retrieval" in rec["meta"] and kind == "question":
        question = node["question"]
        info = rec["meta"]["retrieval"].get("skill", {})
        sources = policy["bindings"].get("sources", {})
        facts = {s["source"]: len(sources.get(s["source"], [])) for s in info.get("steps", [])
                 if s.get("source")}
        return await ask(ctx, node, "Plan one check before work starts. The past incident is not a current result. "
                         "Use one future-tense sentence starting with 'I will'. Never assume a check has run.",
                         dict(past_incident=question["raised_while"], request=payload["request"],
                              current_source_counts=facts, question=question["ask"]))
    if "retrieval" in rec["meta"] and kind in ("decide", "skill"):
        return await skills.execute(ctx, rec, node, policy["bindings"], policy["records"],
                                    ask, function, encode, call)
    if kind == "question":
        prompt = payload.pop("question")
        payload.update(planning_question=prompt["ask"], past_incident=prompt["raised_while"])
        return await ask(ctx, node, policy["question"], payload)
    if kind == "decide":
        payload["inputs"] = [dict(question=i["question"]["ask"], answer=i["result"])
                             if "question" in i else i for i in payload["inputs"]]
        response = await ask(ctx, node, policy["decision"], payload, decision_schema(modes(rec)))
        return response.get("work")
    if kind == "review" and not any(n["kind"] in ("inspect", "workflow") for n in rec["todos"]):
        return await ask(ctx, node, policy["reasoning_review"], payload)
    if kind in ("inspect", "workflow"):
        procedure = node["procedure"]
        excluded = read(ctx, "agent/projects", paths["project_path"]).get("overrides") or {}
        contract = (await stage_view(ctx, "compile", states=procedure["states"],
                    checks=procedure.get("checks"), remove=excluded.get("states")))["contract"]
    if kind == "inspect":
        return await inspect_tool(ctx, rec, node, policy, contract, paths, payload)
    if kind == "workflow":
        return await workflow(ctx, rec, node, policy, contract, paths, payload, limit)
    return await ask(ctx, node, policy[kind], payload)


async def execute(ctx, rec, node, policy, paths, limit):
    if node["kind"] == "tool_request":
        return await tool_turn(ctx, rec, node, policy, limit)
    if node["kind"] == "self_inquiry":
        return await inquiry_step(ctx, rec, node, policy, limit)
    if node.get("delegated_to"):
        return next(n["result"] for n in rec["todos"] if n["id"] == node["delegated_to"])
    if await scheduler.route(ctx, rec, node, policy, ask, function, call, encode):
        return None
    job = scheduler.task(node)
    job["attempts"] = node["attempts"]
    job["calls"] = node.setdefault("calls", [])
    if node.get("error") and not node.get("handoff_loop"):
        job["error"] = node["error"].split("\nRecovery:")[0]
        if node.get("strategy"):
            job["error"] += "\nRecovery: " + node["strategy"]
    value = await perform(ctx, rec, job, policy, paths, limit)
    if "job" in node and (job["kind"] == "inspect" or job.get("action") == "read"):
        field = "observation" if job["kind"] == "inspect" else "text"
        job["observation"] = value
        finding = await ask(ctx, node, policy["result"], dict(task=job["text"],
                            requested_finding_not_evidence=node["text"], evidence=value[field]))
        value = dict(value, **{field: finding}, summarized=True)
    return value


def publish(ctx, rec, node):
    now = call(ctx, "clock.now")["ts"]
    rec["updated"] = now
    if node.get("error"):
        text = node["error"]
    elif node["kind"] == "question":
        q = node["question"]
        answer = node["result"]
        text = "\n".join((q["raised_while"], q["ask"], answer if isinstance(answer, str) else encode(ctx, answer)))
    else:
        text = node["result"] if isinstance(node["result"], str) else encode(ctx, node["result"])
        if node["kind"] == "self_inquiry" and rec["meta"]["self_inquiry"].get("tree"):
            text = node["result"]["result"]
    rec["messages"].append(dict(role="assistant", kind="note", at=now,
                                content=node["id"] + "\n" + text, todo=node["id"]))
    rec["summary"] = text
    if node["kind"] == "review" and not node.get("error"):
        if not any(n["kind"] in ("inspect", "workflow") for n in rec["todos"]):
            rec["summary"] = "Reasoning only. No external observation.\n" + text


def inquiry_start(ctx, rec, policy, bank):
    if policy.get("inquiry_tree"):
        from . import _label_tree
        try:
            seeds = _label_tree.starting_questions(ctx, policy["questions"])
        except ValueError as exc:
            raise graph.Gap(f"Cannot open Q: {exc}") from exc
        rec["meta"]["self_inquiry"] = dict(seeds=seeds, tree=True)
        nodes = []
        for hit in seeds:
            materialize(nodes, None, hit, rec["meta"]["request"])
        if not nodes:
            nodes.append(dict(graph.node("inquiry/0", "self_inquiry", rec["meta"]["request"], []), parent=""))
        rec["todos"] = nodes
        return
    selected = policy["questions"]
    if not selected or any(key not in bank for key in selected):
        raise graph.Gap("Select an active self-inquiry question.")
    rec["meta"]["self_inquiry"] = dict(seeds=[bank[k] for k in selected], tree=False)
    rec["todos"] = [graph.node("inquiry/0", "self_inquiry", bank[selected[0]]["ask"], [],
                               agenda=[bank[k]["ask"] for k in selected])]


def handoff_receipt(ctx, source, attempt, args):
    data = [args.get("text"), args.get("context", ""), args.get("include_goal", False)]
    if "source" in args:
        data.extend([args["source"], args.get("offset", 0), args.get("limit")])
    return dict(source=source, attempt=attempt, digest=call(ctx, "codec.digest", text=encode(ctx, data))["hex"])


def inquiry_add(ctx, nodes, args):
    owner = next((n for n in graph.work_items(nodes) if n["id"] == args.get("source_node")), None)
    if (not owner or owner.get("kind") not in ("self_inquiry", "tool_request") or "agenda" in owner
            or owner["status"] != "doing" or owner["attempts"] != args.get("source_attempt")):
        return dict(ok=False, status=409, code="managed_todo",
                    error="Attach the addition to the running inquiry and its current attempt.")
    text = args.get("text")
    if not isinstance(text, str) or not text.strip():
        return dict(ok=False, status=400, code="text_required", error="Provide nonblank Todo text.")
    if not isinstance(args.get("context", ""), str) or type(args.get("include_goal", False)) is not bool:
        return dict(ok=False, status=400, code="invalid_handoff",
                    error="Supply context as text and include_goal as a boolean.")
    if "source" in args and not isinstance(args["source"], str):
        return dict(ok=False, error="Use a source name from context.")
    if ("offset" in args or "limit" in args) and "source" not in args:
        return dict(ok=False, error="Supply source with a range.")
    return dict(ok=True, changed=False, inquiry_add=handoff_receipt(ctx, owner["id"], owner["attempts"], args))


async def inquiry_tools(ctx, rec, policy):
    items = await practice.available(rec, policy, demand, ctx)
    if "todo" in items:
        todo = deepcopy(items["todo"])
        todo["desc"] = ("List work or add a Todo with the selected material. "
                        "The receipt identifies the creation. Waiting is a separate decision.")
        todo["params"] = [param for param in todo["params"] if param["name"] in ("action", "text")]
        todo["params"].extend([
            dict(name="source", type="string", desc="Optional named context source. The child reads it as input."),
            dict(name="offset", type="integer", desc="First character of the source to pass (zero-based)."),
            dict(name="limit", type="integer", desc="Number of characters to pass. Omit for all remaining text."),
            dict(name="context", type="string", desc="For add, the exact background, answers or evidence I choose "
                 "to pass to this child. Omit to send no background."),
            dict(name="include_goal", type="boolean", desc="For add, also pass my own goal. "
                 "Otherwise the child gets its task and only the context I provide.")])
        for param in todo["params"]:
            if param["name"] == "action":
                param["desc"] = "list or add"
        items["todo"] = todo
    return list(items.values())


def inquiry_receipts(ctx, node, messages, offered):
    receipts = []
    requests = {}
    for message in messages:
        for entry in message.get("tool_calls") or []:
            fn = entry["function"]
            if fn["name"] not in offered and fn["name"] != "report_blocked":
                raise graph.Gap("An unavailable tool was requested: " + fn["name"])
            if fn["name"] == "todo":
                args = parse_call(ctx, dict(tool_calls=[entry]), "todo")
                if set(args) - {"action", "text", "context", "include_goal", "source", "offset", "limit"}:
                    raise graph.Gap("Use action=add and the current Todo parameters. The session is bound automatically.")
                requests[entry["id"]] = args
        if message.get("role") != "tool" or message.get("name") != "todo":
            continue
        key = message["tool_call_id"]
        args = requests.pop(key, {})
        if args.get("action") != "add":
            continue
        result = call(ctx, "codec.json_decode", text=message["content"])["value"]
        if result.get("ok") is False:
            continue
        operation = result.get("inquiry_add")
        expected = handoff_receipt(ctx, node["id"], node["attempts"], args)
        if not result.get("ok") or operation != expected:
            raise graph.Gap("Missing or stale todo-write receipt for " + node["id"])
        receipts.append(dict(call_id=key, tool="todo", arguments=args, operation=dict(operation, text=args["text"])))
    if requests:
        raise graph.Gap("Missing Todo tool result.")
    return receipts


def inquiry_dialogue(rec, node):
    turns = []
    for message in rec["messages"]:
        if message.get("todo") != node["id"]:
            continue
        if message.get("kind") in ("human", "assignment"):
            turns.append(dict(role="user", content=message["content"]))
        elif message.get("role") == "assistant" and message.get("kind") == "note":
            turns.append(dict(role="assistant", content=message["content"].removeprefix(node["id"] + "\n")))
    return turns


def intent_tools():
    names = dict(type="list", items=dict(type="string"))
    return [
        dict(name="delegate", desc="Create work, request tool execution, or send a message. Multiple calls can run together.",
             params=[
                 dict(name="intent", type="string", required=True, desc="Task, operation or message."),
                 dict(name="to", type="string", desc="Omit for new work. An ID sends mail. 'tool' requests execution, "
                      "including rag recall of Q(x) for a subject and optional paths you choose."),
                 dict(name="context", type="string", desc="Optional material."),
                 dict(name="sources", **names, desc="Named sources. ['*'] shares one snapshot."),
                 dict(name="alias", type="string", desc="Public name for new work."),
                 dict(name="wait", type="boolean", desc="Wait for this result. Otherwise continue independently."),
                 dict(name="wake", type="boolean", desc="For mail, request a turn at the destination.")]),
        dict(name="flow", desc="Choose this Todo's next state. Plain text is a draft. Call separately.",
             params=[
                 dict(name="action", type="string", required=True,
                      desc="continue, wait, finish or block. Supply the reason for block in result."),
                 dict(name="ids", **names, desc="For wait, IDs of work to collect."),
                 dict(name="mode", type="string", desc="For wait, any or all."),
                 dict(name="result", type="string", desc="Answer on finish, reason on block. Omit to use the draft."),
                 dict(name="sources", **names, desc="Share named sources with result readers on finish."),
                 dict(name="retire", type="boolean", desc="Close this address on finish.")])]


def navigation(ctx, tools, node, state):
    choices, moves = labels.disclose(ctx, tools, node.get("cursor", {}))
    state["level"] = choices
    state["route"] = node.get("cursor", {})
    schema = dict(name="navigate", desc="Open branches together or choose one leaf for execution.",
                  params=[dict(name="choice", type="string", desc="Displayed number."),
                          dict(name="choices", type="list", items=dict(type="string"), desc="Branch numbers."),
                          dict(name="width", type="integer", desc="Page size when opening unindexed tools."),
                          dict(name="return_raw", type="boolean",
                               desc="On execution, release the raw result to result readers without another turn.")])
    return [schema, *intent_tools()], moves


def plan_calls(ctx, rec, node, entries):
    jobs = []
    contacts = window.addresses(rec, node)["contacts"]
    for entry in entries:
        args = parse_call(ctx, dict(tool_calls=[entry]), "delegate")
        intent = args.get("intent")
        if (set(args) - {"intent", "context", "to", "sources", "alias", "wait", "wake"}
                or not isinstance(intent, str) or not intent.strip()
                or any(not isinstance(args.get(k, ""), str) for k in ("context", "to", "alias"))
                or any(type(args.get(k, False)) is not bool for k in ("wait", "wake"))):
            raise graph.Gap("Supply an intent, optional text, source names and boolean wait or wake.")
        target = args.get("to", "")
        if target and target not in contacts:
            raise graph.Gap("Choose an active address or omit to for new work.")
        if target and args.get("alias"):
            raise graph.Gap("Only new work takes an alias.")
        if "wake" in args and target in ("", graph.TOOL):
            raise graph.Gap("Wake applies only to direct mail.")
        jobs.append(dict(intent=intent, context=args.get("context", ""), call_id=entry["id"],
                         to=target, alias=args.get("alias", ""), wait=args.get("wait", False),
                         wake=args.get("wake", False), sources=window.share(node, args.get("sources", []))))
    return jobs


def navigate(ctx, node, entries, moves):
    args = parse_call(ctx, dict(tool_calls=entries), "navigate")
    keys = args.get("choices", [args.get("choice")])
    if (set(args) - {"choice", "choices", "width", "return_raw"} or not isinstance(keys, list) or not keys
            or "choice" in args and "choices" in args or any(str(k) not in moves for k in keys)):
        raise graph.Gap("Choose displayed branches or one displayed tool.")
    selected = [dict(moves[str(k)]) for k in keys]
    if all("open_path" in item for item in selected):
        return dict(result="", decision=dict(cursor=dict(paths=[item["open_path"] for item in selected])))
    if len(selected) != 1:
        raise graph.Gap("Open branches together or select one navigation control or tool.")
    decision = selected[0]
    if "width" in args:
        if type(args["width"]) is not int or args["width"] < 1 or "pending" not in decision.get("cursor", {}):
            raise graph.Gap("Supply a positive page size for the unindexed catalog.")
        decision["cursor"]["width"] = args["width"]
    if "return_raw" in args:
        if type(args["return_raw"]) is not bool or "selected" not in decision:
            raise graph.Gap("Use a boolean return_raw when choosing a tool.")
        decision["return_raw"] = args["return_raw"]
    return dict(result="", decision=decision)


def transition(ctx, node, entries, answer):
    args = parse_call(ctx, dict(tool_calls=entries), "flow")
    action = args.get("action")
    if action == "wait":
        ids = args.get("ids")
        mode = args.get("mode", "all")
        if (not isinstance(ids, list) or not ids or not all(isinstance(i, str) for i in ids)
                or mode not in ("all", "any") or set(args) - {"action", "ids", "mode"}):
            raise graph.Gap("Give Todo IDs and a wait mode of any or all.")
        return dict(result=answer, wait=ids, mode=mode)
    if action == "block" and not set(args) - {"action", "result"}:
        reason = args.get("result", answer or node.get("draft", ""))
        if not isinstance(reason, str) or not reason.strip():
            raise graph.Gap("Supply the reason for blocking.")
        return dict(result=reason, blocked=reason)
    if action == "continue" and len(args) == 1:
        return dict(result=answer, again=True)
    if action != "finish" or set(args) - {"action", "result", "sources", "retire"}:
        raise graph.Gap("Select continue, wait, finish or block.")
    if node.get("operation") and not node.get("receipt", {}).get("executed"):
        raise graph.Gap("This Tool request has no execution receipt. No completion recorded.")
    result = args.get("result", answer or node.get("draft", ""))
    if not isinstance(result, str) or type(args.get("retire", False)) is not bool:
        raise graph.Gap("Use a text result and a boolean retire flag.")
    return dict(result=result, finished=True, retire=args.get("retire", False),
                shared=window.share(node, args.get("sources", [])))


def control(ctx, rec, node, entries, answer, moves):
    if not entries:
        return dict(result=answer, again=True, feedback="Draft saved. Choose the next action through the available calls.")
    name = entries[0]["function"]["name"]
    if name == "flow":
        return transition(ctx, node, entries, answer)
    if name == "navigate" and moves is not None:
        return navigate(ctx, node, entries, moves)
    return dict(result=answer, intents=plan_calls(ctx, rec, node, entries))


def dispatch_view(ctx, node, state):
    page = call(ctx, "config.get", key="sessions.context.tool_output_chars")["value"]
    remaining = page
    results = []
    for item in reversed(node.get("outcomes", [])):
        key = item["source"]
        entry = node["sources"][key]
        row = {k: v for k, v in item.items() if k != "text"}
        if not page or entry["chars"] <= remaining:
            row["value"] = window.resolve(ctx, entry)
            remaining -= entry["chars"]
        else:
            row.update(window.ref(key, entry))
        results.append(row)
    if results:
        state["completed"] = list(reversed(results))
    if node.get("proposal"):
        state["unexecuted_request"] = node["proposal"]
        state["resume_action"] = "Use flow with action apply to submit this saved proposal."
    if node.get("draft"):
        text = node["draft"]
        if page and len(text) > page:
            key = "draft/" + str(node["attempts"])
            node["sources"][key] = window.archive(ctx, text)
            state["previous_draft"] = window.ref(key, node["sources"][key])
        else:
            state["previous_draft"] = text


def worker_input(ctx, node, session, selected):
    action = node["operation"]
    name = selected["name"]
    session["format_tool"] = name
    session["sources"] = dict(node.get("sources", {}))
    session["sources"].update(node.get("outputs", {}))
    session["attempt"] = node["id"] + "/" + str(node["attempts"])
    material = dict(intent=action["intent"], context=action.get("context", ""), route=node.get("cursor", {}))
    window.correspondence(ctx, node, material)
    window.shared_view(ctx, node, material)
    dispatch_view(ctx, node, material)
    messages = [dict(role="system", content="Format and invoke the chosen tool once. "
                     "If inputs are missing, explain the gap to return to the Tool Todo."),
                dict(role="user", content=encode(ctx, material))]
    return messages, [selected]


async def inquiry_turn(ctx, rec, node, policy, state, limit):
    prompt = policy.get("inquiry_prompt", "")
    moves = None
    dialogue = inquiry_dialogue(rec, node)
    human = dialogue[-1]["content"] if dialogue and dialogue[-1]["role"] == "user" else None
    index = window.collect(ctx, rec, node, state, dialogue)
    state, dialogue = window.view(ctx, node, state, dialogue, index)
    state["addresses"] = window.addresses(rec, node)
    window.correspondence(ctx, node, state)
    window.shared_view(ctx, node, state)
    operation = node["operation"] if node["kind"] == "tool_request" else None
    formatting = bool(operation and operation.get("tool") and not node.get("receipt", {}).get("executed"))
    tools = await inquiry_tools(ctx, rec, policy) if operation else []
    session = {key: rec[key] for key in ("id", "ticket", "project", "kind")}
    session.update(sources=index, catalog={t["name"]: t for t in tools}, attempt=node["attempts"])
    session["capacity_tokens"] = (await window.status(ctx, session))["capacity_tokens"]
    session["meta"] = dict(todo_owner=True)
    session["messages"] = dialogue
    session["tool_bindings"] = dict(todo=dict(source_node=node["id"], source_attempt=node["attempts"],
                                              session=rec["id"]))
    dispatch = dict(event_id=[node["id"], node["attempts"]], continuing="resume" in node)
    inbox = node.get("inbox", [])
    unread = inbox[node.get("read_mail", 0):]
    session["inquiry_dispatch"] = dispatch
    if unread and not formatting:
        dispatch.update(continuing=False, mail=unread, input_role="todo")
    elif human is not None and not dispatch["continuing"]:
        session["inquiry_input"] = human
    elif node.get("parent"):
        session["inquiry_input"] = node["text"]
        dispatch["input_role"] = "todo"
    else:
        session["inquiry_input"] = rec["meta"]["request"]
    if operation:
        session["tool_request"] = node["id"]
        session["tool_owner"] = graph.TOOL
    if formatting:
        selected = labels.current_leaf(ctx, tools, operation)
        if selected is None:
            return dict(result="", reset=True, feedback="Tool unavailable or signature changed. No invocation.")
        messages, schemas = worker_input(ctx, node, session, selected)
        dialogue, limit = [], 1
    else:
        dispatch_view(ctx, node, state)
        if operation and not node.get("receipt", {}).get("executed"):
            schemas, moves = navigation(ctx, tools, node, state)
            if not moves:
                state["catalog"] = "No available tool."
        else:
            schemas = intent_tools()
        messages = [dict(role="system", content=(prompt + "\n" if prompt else "") + encode(ctx, state))]
    offered = [t["name"] for t in schemas]
    result = await ctx.api.acall("react.run", dict(session=session, messages=messages, continuation=dialogue, tools=schemas,
        max_steps=limit, cancel={"id": rec["id"], "since": rec["updated"]}), caller=None)
    history = result.get("new_messages") or []
    entries = [entry for m in history for entry in m.get("tool_calls") or []]
    node.setdefault("calls", []).append(dict(attempt=node["attempts"], offered=offered,
        tool=entries[0]["function"]["name"] if entries else "", tool_calls=entries, messages=history,
        dialogue_length=len(dialogue),
        input_sha256=scheduler.fingerprint(ctx, [messages + dialogue, schemas], call, encode), usage=result.get("usage")))
    archive_turn(ctx, result)
    window.remember(ctx, node, history)
    if not formatting:
        node["read_mail"] = len(inbox)
    if result.get("cancelled") and not session.get("tool_receipt"):
        raise graph.Gap("Inquiry cancelled.")
    last = result.get("last") or {}
    answer = (last.get("content") or "") if history and last.get("role") == "assistant" else ""
    if result.get("failed") and not session.get("tool_receipt"):
        if formatting and result["failed"].get("code") == "format_tool":
            return dict(result=answer, reset=True, feedback=result["failed"]["error"])
        raise graph.Gap(str(result["failed"]))
    if not formatting:
        if not entries and not answer.strip():
            raise graph.Gap("Empty model response. The Todo remains unfinished.")
        try:
            if node.get("deferred") and len(entries) == 1 and entries[0]["function"]["name"] == "flow":
                if parse_call(ctx, dict(tool_calls=entries), "flow") == {"action": "apply"}:
                    return dict(node["deferred"], applied=True)
            return control(ctx, rec, node, entries, answer, moves)
        except graph.Gap as exc:
            return dict(result=answer, feedback=str(exc), again=True)
    reply = history[-1] if history else {}
    if reply.get("role") != "tool" or reply.get("name") != operation["tool"]:
        raise graph.Gap("Missing bound worker receipt for " + operation["tool"])
    receipt = session.get("tool_receipt") or dict(owner=graph.TOOL, request=node["id"],
                                                  tool=operation["tool"], executed=False, ok=False)
    receipt.update(call_id=operation["call_id"], invocation=reply["tool_call_id"])
    node["receipt"] = receipt
    outputs = {k: v for k, v in session["sources"].items() if k.startswith("tool/" + session["attempt"] + "/")}
    outputs["receipt/" + str(node["attempts"])] = window.archive(ctx, reply["content"])
    node["sources"].update(outputs)
    node["outputs"] = outputs
    receipts = inquiry_receipts(ctx, node, history, offered)
    for r in receipts:
        args = r["arguments"]
        if "source" in args:
            text = await window.source_text(ctx, session, args["source"])
            r["source"] = window.archive(ctx, window.slice_text(text, args))
    raw = operation.get("return_raw", False) and receipt["executed"]
    value = dict(result=reply["content"], receipts=receipts, transfer=session.get("transfer"),
                 receipt=receipt, finished=raw, shared=outputs if raw else {})
    batch = session.get("rag_recall")
    if batch is not None:
        if (not receipt["executed"] or not receipt["ok"] or operation["tool"] != "rag"
                or receipt["request"] != node["id"] or len(entries) != 1
                or entries[0].get("id") != receipt["invocation"]
                or batch["request"] != node["id"] or batch["attempt"] != session["attempt"]):
            raise graph.Gap("Recall must match the current rag invocation.")
        value["recall"] = dict(batch, source=window.archive(ctx, batch["x"]))
    return value


async def tool_turn(ctx, rec, request, policy, limit):
    service = graph.tool_todo(rec["todos"])
    if not any(r["id"] == request["id"] and r["attempts"] == request["attempts"] for r in service["requests"]):
        raise graph.Gap("Tool request is missing from the owning session.")
    state = dict(current=request["text"], **request.get("handoff", {}))
    return await inquiry_turn(ctx, rec, request, policy, state, limit)


async def inquiry_step(ctx, rec, node, policy, limit):
    inquiry = rec["meta"]["self_inquiry"]
    state = dict(goal=rec["meta"]["request"], current=node["text"])
    if inquiry.get("tree"):
        if "handoff" in node:
            state = dict(current=node["text"], **node.get("handoff", {}))
        return await inquiry_turn(ctx, rec, node, policy, state, limit)
    state["agenda"] = node["agenda"]
    messages = [dict(role="system", content=policy["inquiry_format"] + "\n" + encode(ctx, state))]
    fields = dict(result=dict(type="string"), todos=dict(type="array", items=dict(type="string")))
    schema = function("self_inquiry", "Return your current result and your updated TodoList.", fields, list(fields))
    value = await ask_messages(ctx, node, messages, schema)
    if not isinstance(value.get("result"), str) or not isinstance(value.get("todos"), list) or any(
            not isinstance(q, str) or not q.strip() for q in value["todos"]):
        raise graph.Gap("Return a result string and an array of nonempty Todo strings.")
    return value


def attach(nodes, owner, text, **fields):
    child = graph.node("inquiry/" + str(len(nodes)), "self_inquiry", text, [], **fields)
    child["parent"] = owner["id"]
    nodes.append(child)
    owner.setdefault("branches", []).append(child["id"])
    return child


def materialize(nodes, owner, hit, x, *, source=None, recall=None):
    members = {}
    origin = {key: hit[key] for key in ("id", "path", "revision")}
    for item in [dict(id="", parent=None, question=hit["question"]), *hit["tree"]]:
        parent = members[item["parent"]] if item["parent"] is not None else owner
        text = item["question"].replace("{X}", x)
        if parent is None:
            child = graph.node("inquiry/" + str(len(nodes)), "self_inquiry", text, [])
            child["parent"] = ""
            nodes.append(child)
        else:
            child = attach(nodes, parent, text)
        if item["id"] == "":
            child["alias"] = " / ".join(hit["path"])
        members[item["id"]] = child
        lineage = dict(origin, member=item["id"], root=members[""]["id"],
                       interpolated="{X}" in item["question"])
        if recall is None:
            child["seed"] = lineage
        else:
            child.update(handoff={}, source=source, sources=dict(input=source),
                         recall=dict(lineage, **recall))
    return members[""]["id"]


def commit_recall(rec, owner, value):
    batch = value.pop("recall")
    receipt = value["receipt"]
    roots = []
    for hit in batch["hits"]:
        provenance = dict(request=batch["request"], invocation=receipt["invocation"], attempt=owner["attempts"])
        root = materialize(rec["todos"], owner, hit, batch["x"],
                           source=batch["source"], recall=provenance)
        roots.append(root)
    receipt["created"] = roots
    owner["receipt"] = receipt


def dispatch_request(rec, owner, action):
    nodes = rec["todos"]
    handoff = dict(context=action["context"]) if action["context"] else {}
    selected = action["sources"]
    sources = {"shared/" + k: v for k, v in selected.items()}
    target = action["to"]
    if target == graph.TOOL:
        graph.submit_tool(rec, owner, action, sources)
        return action["request"]
    if target:
        recipient = next((n for n in graph.work_items(nodes) if n["id"] == target), None)
        if not recipient or recipient.get("retired"):
            raise graph.Gap("Address is no longer active: " + target)
        inbox = recipient.setdefault("inbox", [])
        names = {"mail/" + str(len(inbox)) + "/" + k: v for k, v in selected.items()}
        recipient.setdefault("sources", {}).update(names)
        inbox.append(dict(sender=owner["id"], request=action["call_id"], text=action["intent"],
                          context=action["context"], sources=list(names)))
        if action["wake"]:
            recipient["incoming"] = True
        return target
    child = attach(nodes, owner, action["intent"], handoff=handoff, alias=action["alias"],
                   request_id=action["call_id"], sources=sources, shared=list(sources))
    return child["id"]


def expand(rec, owner, value):
    if value.get("recall"):
        commit_recall(rec, owner, value)
    if value.get("intents"):
        sent = []
        for action in value["intents"]:
            key = dispatch_request(rec, owner, action)
            sent.append(dict(call_id=action["call_id"], target=key, wait=action["wait"]))
        owner["last_dispatch"] = sent
        value["wait"] = [item["target"] for item in sent if item["wait"]]



def bind_additions(rec, owner, receipts):
    for receipt in receipts:
        args = receipt["arguments"]
        handoff = {}
        if args.get("context"):
            handoff["context"] = args["context"]
        if args.get("include_goal"):
            handoff["goal"] = (owner.get("handoff", {}).get("goal", owner["text"]) if "handoff" in owner
                               else rec["meta"]["request"])
        child = attach(rec["todos"], owner, args["text"], handoff=handoff)
        if receipt.get("source"):
            child.update(source=receipt["source"], sources={"input": receipt["source"]})
        receipt["target"] = child["id"]


def accept_tree(rec, node, value):
    nodes = rec["todos"]
    decision = value.get("decision")
    if value.get("reset"):
        for key in ("tool", "signature", "return_raw"):
            node["operation"].pop(key, None)
    if decision:
        if "selected" in decision:
            node["operation"].update(tool=decision["selected"], signature=decision["signature"],
                                     return_raw=decision.get("return_raw", False))
        else:
            node["cursor"] = decision["cursor"]
    if value.get("applied") or value.get("finished") or decision or value.get("intents"):
        node.pop("proposal", None)
        node.pop("deferred", None)
    node.pop("feedback", None)
    node.pop("interrupted", None)
    node.pop("resume", None)
    node.pop("fresh_window", None)
    if value.get("feedback"):
        node["feedback"] = value["feedback"]
    expand(rec, node, value)
    bind_additions(rec, node, value.get("receipts", []))
    if value.get("blocked"):
        node.update(status="blocked", error=value["blocked"])
        return
    if value.get("receipt") and not value["receipt"]["executed"]:
        node["status"] = "rejected"
        return
    if value.get("finished"):
        if value.get("retire") and not node.get("incoming"):
            window.retire(node)
        return
    if value.get("result"):
        node["draft"] = value["result"]
    transfer = value.get("transfer")
    if transfer and transfer.get("action") == "handoff":
        node["fresh_window"] = True
        window.resume(node, note=transfer["note"])
    elif transfer and transfer.get("action") == "join":
        window.suspend(nodes, node, transfer)
    elif value.get("wait"):
        window.suspend(nodes, node, value, value["wait"])
    else:
        window.resume(node)


def inquiry_accept(rec, node, value):
    nodes = rec["todos"]
    graph.finish(nodes, node["id"], node["attempts"], value)
    if rec["meta"]["self_inquiry"].get("tree"):
        if value.get("intents") or value.get("wait"):
            affected = {node["id"], *(job["to"] for job in value.get("intents", []))}
            originals = {n["id"]: n for n in graph.work_items(nodes) if n["id"] in affected}
            copies = {key: deepcopy(item) for key, item in originals.items()}
            service = graph.tool_todo(nodes)
            requests = [copies.get(r["id"], r) for r in service["requests"]]
            staged = dict(rec, todos=[dict(service, requests=requests) if n is service else
                                      copies.get(n["id"], n) for n in nodes])
            current = copies[node["id"]]
            try:
                accept_tree(staged, current, current["result"])
            except graph.Gap as exc:
                node["feedback"] = str(exc)
                window.resume(node)
                return
            for key, original in originals.items():
                original.clear()
                original.update(copies[key])
            nodes.extend(staged["todos"][len(nodes):])
            service["requests"].extend(requests[len(service["requests"]):])
            return
        return accept_tree(rec, node, value)
    tasks = value["todos"]
    if not tasks:
        return
    if any(n is not node and n["agenda"] == node["agenda"] and n.get("result") == value for n in nodes):
        node.update(status="blocked", error="Repeated identical agenda, result and next TodoList.")
        return
    item = graph.node("inquiry/" + str(len(nodes)), "self_inquiry", tasks[0], [node["id"]], agenda=tasks)
    nodes.append(item)


def resume_inquiry(rec, messages):
    meta = rec["meta"]
    nodes = {n["id"]: n for n in graph.work_items(rec["todos"])}
    consumed = meta.get("human_count", 0)
    applied = meta.pop("applied", 0)
    if applied and meta.get("previous_plans"):
        suffix = "\n" + "\n".join(messages[:applied])
        meta["request"] = meta["request"].removesuffix(suffix)
    count = 0
    for message in rec["messages"]:
        if message.get("kind") not in ("human", "assignment") or not message.get("content"):
            continue
        count += 1
        if count <= consumed:
            continue
        if not message.get("todo"):
            key = "inquiry/" + str(len(rec["todos"]))
            item = graph.node(key, "self_inquiry", message["content"], [], handoff={})
            item["parent"] = ""
            rec["todos"].append(item)
            nodes[key] = item
            message["todo"] = key
        if message["todo"] not in nodes:
            raise graph.Gap("Unknown Todo address: " + str(message["todo"]))
        node = nodes[message["todo"]]
        if node.get("retired") or node["id"] == graph.TOOL:
            raise graph.Gap("Address an active Todo. Delegate execution requests to tool.")
        if node.get("transfer"):
            node["interrupted"] = node.pop("transfer")
        for key in ("known", "replays", "resume", "fresh_window", "inspect_name"):
            node.pop(key, None)
        if node.get("operation"):
            previous = (node.get("result") or {}).get("receipt")
            if previous:
                node.setdefault("receipt", previous)
            if not node.get("receipt", {}).get("executed"):
                node["operation"].pop("tool", None)
        if "result" in node:
            node.setdefault("past_results", []).append(node.pop("result"))
        node.pop("error", None)
        node["status"] = "pending"
    meta["human_count"] = count
    meta.pop("blocked", None)


def begin(ctx, rec, policy, bank):
    meta = rec["meta"]
    messages = [m["content"]
                for m in rec["messages"] if m.get("kind") in ("human", "assignment") and m.get("content")]
    if (policy.get("self_inquiry") and policy.get("inquiry_tree") and meta.get("self_inquiry", {}).get("tree")
            and rec.get("todos") and len(messages) > meta.get("human_count", 0)):
        resume_inquiry(rec, messages)
    elif len(messages) > meta.get("human_count", 0):
        meta["human_count"] = len(messages)
        meta["request"] = "\n".join([meta["request"], *messages[meta.get("applied", 0):]])
        meta["applied"] = len(messages)
        if rec.get("todos"):
            meta.setdefault("previous_plans", []).append(rec.pop("todos"))
        meta.pop("blocked", None)
    if policy.get("self_inquiry"):
        if not rec.get("todos"):
            inquiry_start(ctx, rec, policy, bank)
        elif any(n["kind"] not in ("self_inquiry", "tool_service") for n in rec["todos"]):
            raise graph.Gap("This session uses a paused bank. Start a fresh inquiry.")
        if meta.get("self_inquiry", {}).get("tree"):
            graph.tool_todo(rec["todos"])
            for item in graph.work_items(rec["todos"]):
                if item.get("operation") and (item.get("result") or {}).get("receipt"):
                    item.setdefault("receipt", item["result"]["receipt"])
        for n in graph.work_items(rec["todos"]):
            if n["status"] == "doing":
                if n.get("operation", {}).get("tool") and not n.get("receipt", {}).get("executed"):
                    n.update(status="blocked", error="Interrupted tool operation. Reconcile its receipt before retrying.")
                else:
                    n["status"] = "pending"
        window.wake(rec["todos"])
        return rec
    if not rec.get("todos"):
        hit = retrieval.topics(meta["request"], policy)
        meta["topics"] = hit
        policy = dict(policy, questions=list(dict.fromkeys(policy["questions"] + hit["questions"])))
        rec["todos"] = bootstrap.start(policy, bank) if "bootstrap" in policy else graph.start(policy, bank)
        if meta.get("skill_request") is not None:
            skills.load_plan(rec, policy["library"], policy["records"], policy["bindings"], bank, policy)
        elif policy.get("bindings", {}).get("inquiry"):
            retrieval.ordinary_series(rec, policy, bank, policy["bindings"]["inquiry"])
    for n in rec["todos"]:
        if n["status"] == "doing":
            if scheduler.exclusive(n) and not n.get("delegated_to"):
                n.update(status="blocked", error="Interrupted action. Reconcile receipts before retrying.")
            else:
                n["status"] = "pending"
    return rec


def save(ctx, path, before, rec):
    graph.project(rec)
    rec["updated"] = call(ctx, "clock.now")["ts"]
    call(ctx, "store.cas", module="agent/logs", path=path, expected=before, value=rec)
    return deepcopy(rec)


def accept(ctx, rec, node, value, policy, bank):
    if node["kind"] in ("self_inquiry", "tool_request"):
        if isinstance(value, Exception):
            raise graph.Gap(str(value) or type(value).__name__)
        return inquiry_accept(rec, node, value)
    def digest(data):
        return scheduler.fingerprint(ctx, data, call, encode)

    job = scheduler.task(node)
    retrieved = "retrieval" in rec["meta"]
    if isinstance(value, Exception):
        reason = str(value)[:1100] or type(value).__name__
        if job["kind"] == "inspect" and job.get("receipt") and isinstance(value, graph.Gap):
            receipt = job.pop("receipt")
            job.setdefault("failed_reads", []).append(dict(receipt, error=reason[:320]))
            signature = digest([receipt["tool"], receipt.get("arguments"), receipt.get("evidence"), reason])
            if scheduler.repeated(node, signature):
                scheduler.recover(node, signature, reason)
            else:
                node.update(status="pending", error=reason)
            return
        if (job["kind"] == "bootstrap" or job["kind"] == "decide" or
                (("series" in rec["meta"].get("retrieval", {}) or "interview" in rec["meta"])
                 and job["kind"] in ("question", "brief", "section", "practice")) or
                (retrieved and job.get("tool") == "compose")) and isinstance(value, graph.Gap):
            signature = digest([job["text"], job.get("action"), job.get("source"),
                                job.get("receipt"), job.get("last_response"), reason])
            if scheduler.repeated(node, signature):
                scheduler.recover(node, signature, reason)
            else:
                node.update(status="pending", error=reason)
            return
        raise graph.Gap(reason)
    if node.get("needs_recovery"):
        return
    if node["dispatch"]["delegate"] and not node.get("delegated_to"):
        scheduler.dispatch(rec["todos"], node)
        return
    if job["kind"] == "workflow" and value is None:
        node["status"] = "pending"
        node.pop("dispatch", None)
        return
    if node.get("delegated_to"):
        child = next(n for n in rec["todos"] if n["id"] == node["delegated_to"])
        for field in ("receipt", "source", "candidate", "api", "progress", "stage"):
            if field in child["job"]:
                job[field] = child["job"][field]
    if node["kind"] == "bootstrap":
        if "bootstrap" not in policy:
            raise graph.Gap("Learning was disabled. Check the project binding.")
        return bootstrap.accept(ctx, rec, node, value, policy, call, digest)
    if retrieved and node["kind"] == "decide":
        children = skills.expand(rec["meta"], policy["bindings"])
        graph.ready(rec["todos"] + children)
        rec["todos"].extend(children)
        if rec["meta"]["retrieval"].get("series") and rec["meta"].get("tool_access") in (None, "read"):
            practice.add(rec["todos"], node["id"])
    elif node["kind"] == "practice" and value.get("status") in ("returned", "failed"):
        practice.add(rec["todos"], node["id"])
    elif node["kind"] == "decide":
        try:
            children = graph.expand(value, policy, bank, retrieval.procedure, rec["todos"])
            for item in value:
                if item["mode"] not in modes(rec):
                    raise graph.Gap("This ticket allows only " + ", ".join(modes(rec)))
            graph.ready(rec["todos"] + children)
        except graph.Gap as exc:
            if node.pop("delegated_to", None):
                node["after"] = node.pop("original_after")
                node.pop("dispatch", None)
            node.setdefault("rejected", []).append(dict(plan=value, reason=str(exc)))
            signature = digest([value, str(exc), modes(rec)])
            if scheduler.repeated(node, signature):
                scheduler.recover(node, signature, str(exc))
            else:
                node.update(status="pending", error=str(exc))
            return
        rec["todos"].extend(children)
    graph.finish(rec["todos"], node["id"], node["attempts"], value)
    node.pop("error", None)


def status(rec):
    nodes = list(graph.work_items(rec["todos"]))
    blocked = next((x for x in nodes if x["status"] == "blocked"), None)
    meta = rec["meta"]
    if meta.get("self_inquiry", {}).get("tree") and any(n["status"] in ("pending", "doing") for n in nodes):
        meta.update(role_state="working")
        meta.pop("blocked", None)
    elif blocked:
        rec["summary"] = "\n".join(x["id"] + ": " + x["error"] for x in nodes if x["status"] == "blocked")
        meta.update(role_state="blocked", blocked=dict(reason="todo_blocked",
                    stage=blocked["id"], missing=[blocked["error"]]))
    elif all(x["status"] in ("done", "rejected") for x in nodes):
        meta["role_state"] = "completed"
        meta.pop("blocked", None)
    else:
        meta["role_state"] = "working"
    rec["status"] = "running" if meta["role_state"] == "working" else "idle"


async def run_tree(ctx, payload, policy, bank, rec, before):
    path = payload["path"]
    active, queue = {}, {}
    try:
        while True:
            for n in graph.ready(rec["todos"]):
                queue.setdefault(n["id"], n)
            batch = list(queue.values())[:policy["workers"] - len(active)]
            if batch:
                ticket(ctx, rec, payload)
                for n in batch:
                    queue.pop(n["id"])
                    n.update(status="doing", attempts=n["attempts"] + 1)
                rec["status"] = "running"
                rec["meta"]["role_state"] = "working"
                before = save(ctx, path, before, rec)
                for n in batch:
                    local = deepcopy(n)
                    task = asyncio.create_task(scheduler.pooled(
                        policy["workers"], execute, ctx, before, local, policy, payload, payload["max_steps"]))
                    active[task] = (n, local)
            if not active:
                return before
            finished, _ = await asyncio.wait(active, return_when=asyncio.FIRST_COMPLETED)
            ticket(ctx, rec, payload)
            for task in finished:
                n, local = active.pop(task)
                if n["attempts"] != local["attempts"] or n["status"] != "doing":
                    raise graph.Gap("Stale attempt for " + n["id"])
                n.setdefault("sources", {}).update(local.get("sources", {}))
                for key in ("calls", "receipt", "outputs", "read_mail"):
                    if key in local:
                        n[key] = local[key]
                value = task.exception() or task.result()
                try:
                    accept(ctx, rec, n, value, policy, bank)
                except graph.Gap as exc:
                    n.update(status="blocked", error=str(exc))
                if n["status"] in ("done", "blocked") and not n.get("operation"):
                    publish(ctx, rec, n)
                window.wake(rec["todos"])
            status(rec)
            before = save(ctx, path, before, rec)
    finally:
        for task in active:
            task.cancel()
        if active:
            await asyncio.gather(*active, return_exceptions=True)


async def run_ticket(ctx, payload):
    paths = payload
    path = payload["path"]
    before = read(ctx, "agent/logs", path)
    meta = before.get("meta") or {}
    if not (meta.get("todo_owner") and before.get("kind") == "pm" and before.get("id") == payload["id"]):
        raise graph.Gap("Run Todo work from its bound owner session")
    ticket(ctx, before, paths)
    policy = read(ctx, "agent/todos", "execution.yaml")
    inquiry_tree = policy.get("self_inquiry") and policy.get("inquiry_tree")
    records = [] if inquiry_tree else read(ctx, "agent/todos", "questions.yaml")["questions"]
    bank = graph.questions(records)
    policy = dict(policy, bank=bank)
    if type(policy["workers"]) is not int or policy["workers"] < 1:
        raise graph.Gap("Configure a positive worker pool size")
    binding = read(ctx, "agent/todos", "bindings.yaml")
    if binding.get("project") == before["project"] and binding.get("inquiry"):
        policy = dict(policy, records=records, bindings=binding)
    if meta.get("skill_request") is None and meta.get("tool_access") is None:
        if binding.get("project") == before["project"] and binding.get("procedures"):
            disabled = read(ctx, "agent/projects", paths["project_path"]).get("overrides") or {}
            policy["procedures"] = dict(policy["procedures"])
            retrieval.installed(policy, read(ctx, "agent/library", "skills.yaml"),
                                binding["procedures"], disabled.get("skills") or [])
        if binding.get("project") == before["project"] and binding.get("bootstrap", {}).get("host"):
            policy = dict(policy, records=records, binding=binding,
                          bootstrap=read(ctx, "agent/todos", "bootstrap.yaml"))
    if meta.get("skill_request") is not None:
        library = read(ctx, "agent/todos", "skills.yaml")
        policy = dict(policy, records=records, library=library,
                      bindings=binding)
        if not all(isinstance(library.get(k), int) and 1 <= library[k] <= 64
                   for k in ("max_parallel", "question_limit")):
            raise graph.Gap("Restore bounded skill execution settings")
    rec = begin(ctx, deepcopy(before), policy, bank)
    series = rec["meta"].get("interview") or rec["meta"].get("retrieval", {}).get("series")
    if series:
        if binding.get("project") != rec["project"]:
            raise graph.Gap("Restore the project that owns the question series.")
        revision = scheduler.fingerprint(ctx, [skills.evidence_rows(binding), binding.get("inquiry")], call, encode)
        if series.setdefault("revision", revision) != revision:
            raise graph.Gap("Evidence or question series changed. Reopen the interview with a fresh assignment.")
    if rec == before and not graph.ready(rec["todos"]):
        return {"ok": True, "rec": rec}
    tree = rec["meta"].get("self_inquiry", {}).get("tree")
    if tree:
        before = await run_tree(ctx, payload, policy, bank, rec, before)
    while not tree:
        ready = graph.ready(rec["todos"])
        if not ready:
            break
        ticket(ctx, rec, paths)
        writes = [n for n in ready if scheduler.exclusive(n)]
        batch = writes[:1] if writes else ready[:policy["workers"]]
        if "retrieval" in rec["meta"]:
            batch = batch[:policy["library"]["max_parallel"]]
        for n in batch:
            n.update(status="doing", attempts=n["attempts"] + 1)
        rec["status"] = "running"
        rec["meta"]["role_state"] = "working"
        before = save(ctx, path, before, rec)
        results = await asyncio.gather(*(scheduler.pooled(policy["workers"], execute, ctx, rec, n, policy, payload, payload["max_steps"])
                                         for n in batch), return_exceptions=True)
        ticket(ctx, rec, paths)
        for n, value in zip(batch, results):
            try:
                accept(ctx, rec, n, value, policy, bank)
            except graph.Gap as exc:
                n.update(status="blocked", error=str(exc)[:540])
            if (n["status"] != "pending" and not n.get("transfer")
                    and not n.get("operation") and not n.get("reply_to")):
                publish(ctx, rec, n)
        window.wake(rec["todos"])
        status(rec)
        before = save(ctx, path, before, rec)
        if not graph.ready(rec["todos"]):
            break
    status(rec)
    if before != rec:
        save(ctx, path, before, rec)
    current = rec["meta"]["role_state"]
    if current in ("blocked", "completed"):
        await demand(ctx, "ticket-note", dict(id=rec["ticket"],
            text=f"Todo {current}. " + rec["summary"][:1600]))
    return {"ok": True, "rec": rec}
