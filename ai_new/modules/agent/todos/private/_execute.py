"""Run isolated work nodes inside the session that owns the ticket."""
import asyncio
from copy import deepcopy

from . import _graph as graph
from . import _skills as skills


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


def decision_schema(roles, available):
    role_type = dict(type="string", enum=sorted(roles))
    item = dict(type="object", required=["role", "task", "mode"], properties={
        "role": role_type, "task": dict(type="string", description="One bounded action, preserve exact paths."),
        "mode": dict(type="string", enum=available),
        "after": dict(type="array", items=role_type, description="Earlier roles this task depends on.")})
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
        raise graph.Gap("Verify the PM binding for " + rec["ticket"])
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
    value = await demand(ctx, "todo-stage", dict(catalog=operation == "catalog", files=files or [],
                                               params=dict(operation=operation, **args)))
    if not value.get("ok"):
        raise graph.Gap(str(value.get("error") or value.get("code") or "Stage unavailable"))
    return value


async def catalog(ctx, paths):
    overrides = read(ctx, "agent/projects", paths["project_path"]).get("overrides")
    return (await stage_view(ctx, "catalog", overrides=overrides))["roles"]


async def permitted(ctx, rec, contract, stage, policy, inspect, role):
    available = (await demand(ctx, "position-tools", dict(project=rec["project"], role=role,
                      kind="pm" if role == "pm" else "role")))["items"]
    tools = (await stage_view(ctx, "select", contract=contract, active=[stage], items=available))["items"]
    return [t for t in tools if t["name"] not in policy["excluded_tools"]
            and (not inspect or t["name"] in policy["read_tools"])]


def scope(ctx, rec, node):
    nodes = rec["todos"]
    payload = dict(request=rec["meta"]["request"], todo=node["id"], discipline=node["role"],
                   task=node["text"], inputs=graph.inputs(nodes, node))
    if node.get("question"):
        payload["question"] = node["question"]
        assignment = next((n for n in nodes if n["kind"] == "result" and n["parent"] == node["parent"]), None)
        payload["task"] = assignment["text"] if assignment else payload["request"]
    if node["id"].startswith("pm/work/"):
        payload.pop("request")
    if node.get("error"):
        payload["previous_error"] = node["error"]
    return payload


async def ask(ctx, node, instruction, payload, schema=None):
    messages = [{"role": "user", "content": encode(ctx, dict(instruction=instruction, **payload))}]
    schemas = [schema] if schema else []
    fingerprint = call(ctx, "codec.digest", text=encode(ctx, [messages, schemas]))["hex"]
    response = await demand(ctx, "llm-chat", dict(messages=messages, tools=schemas, temperature=0))
    node.setdefault("calls", []).append(dict(attempt=node["attempts"], input_sha256=fingerprint,
         tool=schema["function"]["name"] if schema else "", usage=response.get("usage") or {}))
    if response.get("ok") is False:
        raise graph.Gap(str(response.get("error") or "Model request failed")[:360])
    if schema:
        return parse_call(ctx, response, schema["function"]["name"])
    text = str(response.get("content") or "").strip()
    if not text or response.get("finish") == "length":
        raise graph.Gap("Provide a complete answer to " + node["id"])
    return text


async def inspect_tool(ctx, rec, node, policy, contract, paths, payload):
    tools = await permitted(ctx, rec, contract, contract["initial"], policy, True, node["role"])
    failures = node.get("failed_reads", [])
    allowed = {t["name"] for t in tools}
    tried = {e["tool"] for e in failures if "result_sha256" in e}
    menu = {name: scope for name, scope in policy["read_tools"].items() if name in allowed - tried}
    if failures:
        payload = dict(payload, previous_error=failures[-1]["error"])
    if not menu:
        raise graph.Gap("No read tools available for " + node["role"])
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
    arguments = dict(task=payload["task"])
    args = await ask(ctx, node, policy["action"], arguments, schema)
    node["receipt"]["arguments"] = args
    props = schema["function"]["parameters"]
    if set(args) - set(props["properties"]) or set(props["required"]) - set(args):
        raise graph.Gap(f"Check the argument names and required fields of {name}")
    for field, value in (("ticket", rec["ticket"]), ("project", rec["project"]), ("id", rec["ticket"])):
        if field in args and args[field] != value:
            raise graph.Gap("Wrong " + field + " for this ticket")
    ticket(ctx, rec, paths)
    if name not in {t["name"] for t in await permitted(ctx, rec, contract, contract["initial"], policy, True, node["role"])}:
        raise graph.Gap("Tool was disabled before execution")
    result = await ctx.api.acall("tools.execute", dict(name=name, args=args, session=rec, defer=True), caller=None)
    if result.get("deferred"):
        result = await demand(ctx, result["demand"], result["input"])
    node["receipt"].update(result_sha256=call(ctx, "codec.digest", text=encode(ctx, result))["hex"])
    while isinstance(result, dict):
        if result.get("ok") is False or result.get("exists") is False or result.get("code", 0) not in (None, 0, "ok"):
            reason = result.get("error") or result.get("code") or "Check the path"
            raise graph.Gap(f"{name} failed. " + str(reason)[:320])
        if not isinstance(result.get("result"), dict):
            break
        result = result["result"]
    body = encode(ctx, result)
    return dict(tool=name, arguments=args, observation=body[:4000], truncated=len(body) > 4000)

async def workflow(ctx, rec, node, policy, contract, paths, payload, limit):
    if node["attempts"] > limit:
        raise graph.Gap("Stage budget reached. Inspect the transition receipts.")
    stage = node.get("stage") or contract["initial"]
    active = [stage]
    tools = await permitted(ctx, rec, contract, stage, policy, False, node["role"])
    block = (await stage_view(ctx, "select", contract=contract, active=active))["system"]
    session = {k: rec[k] for k in ("id", "ticket", "project", "kind")}
    session.update(role=node["role"], meta=dict(stage=stage, active=active), todos=rec["todos"])
    content = encode(ctx, dict(payload, previous=node.get("progress", [])))
    result = await ctx.api.acall("react.run", dict(
        session=session, messages=[dict(role="system", content=block), dict(role="user", content=content)],
        tools=tools, max_steps=limit, require_stage=True, stage_contract=contract,
        stage_active=active, stage_prev=stage, cancel={"id": rec["id"], "since": rec["updated"]}), caller=None)
    node.setdefault("calls", []).append(dict(attempt=node["attempts"], stage=stage,
                                               usage=result.get("usage") or {}))
    if result.get("failed") or result.get("cancelled") or not result.get("stage_approved"):
        raise graph.Gap(f"{stage} did not advance. Inspect the last tool observation before retrying.")
    final = result["stage"]
    listed = await demand(ctx, "ticket-files", {"id": rec["ticket"]})
    _, bound = ticket(ctx, rec, paths)
    check = await stage_view(ctx, "advance", contract=contract, active=active, prev=stage,
                 nxt=final, role=node["role"], roles=bound.get("roles", []),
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


async def execute(ctx, rec, node, policy, roles, paths, limit):
    kind = node["kind"]
    payload = scope(ctx, rec, node) if kind != "skill" else {}
    if kind in ("inspect", "workflow") and kind not in modes(rec):
        raise graph.Gap("This ticket no longer permits " + kind)
    if node["role"] not in roles:
        raise graph.Gap("Unavailable discipline " + node["role"])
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
    if kind == "decide":
        response = await ask(ctx, node, policy["decision"], payload, decision_schema(roles, modes(rec)))
        return response.get("work")
    if kind == "review" and not any(n["kind"] in ("inspect", "workflow") for n in rec["todos"]):
        return await ask(ctx, node, policy["reasoning_review"], payload)
    if kind == "inspect":
        return await inspect_tool(ctx, rec, node, policy, roles[node["role"]], paths, payload)
    if kind == "workflow":
        return await workflow(ctx, rec, node, policy, roles[node["role"]], paths, payload, limit)
    return await ask(ctx, node, policy[kind], payload)


def publish(ctx, rec, node):
    now = call(ctx, "clock.now")["ts"]
    rec["updated"] = now
    if node.get("error"):
        text = node["error"]
    elif node["kind"] == "question":
        q = node["question"]
        text = "\n".join((q["raised_while"], q["ask"], node["result"]))
    else:
        text = node["result"] if isinstance(node["result"], str) else encode(ctx, node["result"])
    rec["messages"].append(dict(role="assistant", kind="note", at=now,
                                content=node["id"] + "\n" + text, todo=node["id"]))
    rec["summary"] = text
    if node["kind"] == "review" and not node.get("error"):
        evidence = [n["result"] for n in rec["todos"] if n["kind"] == "inspect"]
        if evidence:
            rec["summary"] = "Tool evidence\n" + encode(ctx, evidence) + "\nPM review\n" + text
        elif not any(n["kind"] == "workflow" for n in rec["todos"]):
            rec["summary"] = "Reasoning only. No external observation.\n" + text


def begin(rec, policy, bank):
    meta = rec["meta"]
    messages = [m["content"] if m["kind"] == "human" else
                f'Requested discipline {m["discipline"]}, stage {m["requested_stage"]}: {m["content"]}'
                for m in rec["messages"] if m.get("kind") in ("human", "assignment") and m.get("content")]
    if len(messages) > meta.get("human_count", 0):
        meta["human_count"] = len(messages)
        meta["request"] = "\n".join([meta["request"], *messages[meta.get("applied", 0):]])
        meta["applied"] = len(messages)
        if rec.get("todos"):
            meta.setdefault("previous_plans", []).append(rec.pop("todos"))
        meta.pop("blocked", None)
    if not rec.get("todos"):
        rec["todos"] = graph.start(policy, bank)
        if meta.get("skill_request") is not None:
            skills.load_plan(rec, policy["library"], policy["records"], policy["bindings"], bank)
    for n in rec["todos"]:
        if n["status"] == "doing":
            if n["kind"] == "workflow" or n.get("tool") in ("render_pptx", "export_xlsx"):
                n.update(status="blocked", error="Interrupted action. Reconcile receipts before retrying.")
            else:
                n["status"] = "pending"
    return rec


def save(ctx, path, before, rec):
    graph.project(rec)
    rec["updated"] = call(ctx, "clock.now")["ts"]
    call(ctx, "store.cas", module="agent/logs", path=path, expected=before, value=rec)
    return deepcopy(rec)


def accept(ctx, rec, node, value, policy, bank, roles):
    retrieved = "retrieval" in rec["meta"]
    if isinstance(value, Exception):
        if (retrieved and node.get("tool", "decision") in ("compose", "decision")
                and node["attempts"] < policy["library"]["max_attempts"]):
            node.update(status="pending", error=str(value)[:350])
            return
        if (node["kind"] == "inspect" and node.get("receipt") and isinstance(value, graph.Gap)
                and node["attempts"] < policy["read_attempts"]):
            node.setdefault("failed_reads", []).append(dict(node.pop("receipt"), error=str(value)[:320]))
            node.update(status="pending")
            return
        raise graph.Gap(str(value) or type(value).__name__)
    if retrieved and node["kind"] == "decide":
        children = skills.expand(rec["meta"], policy["bindings"])
        graph.ready(rec["todos"] + children)
        rec["todos"].extend(children)
    elif node["kind"] == "decide":
        try:
            if isinstance(value, list) and len(value) <= policy["work_limit"]:
                unique = [item for i, item in enumerate(value) if item not in value[:i]]
                if len(unique) != len(value):
                    node["proposed"] = value
                    value = unique
            children = graph.expand(value, policy, bank, roles)
            for item in value:
                if item["mode"] not in modes(rec):
                    raise graph.Gap("This ticket allows only " + ", ".join(modes(rec)))
                if item["role"] == "pm" and item["mode"] == "workflow":
                    raise graph.Gap("PM can answer or inspect. Use answer for explanations without tools.")
            graph.ready(rec["todos"] + children)
        except graph.Gap as exc:
            if node["attempts"] >= policy["decision_attempts"]:
                raise
            node.setdefault("rejected", []).append(dict(plan=value, reason=str(exc)))
            node.update(status="pending", error=str(exc))
            return
        rec["todos"].extend(children)
    if node["kind"] == "workflow" and value is None:
        node["status"] = "pending"
        return
    graph.finish(rec["todos"], node["id"], node["attempts"], value)
    node.pop("error", None)


def status(rec):
    nodes = rec["todos"]
    blocked = next((x for x in nodes if x["status"] == "blocked"), None)
    meta = rec["meta"]
    if blocked:
        rec["summary"] = "\n".join(x["id"] + ": " + x["error"] for x in nodes if x["status"] == "blocked")
        meta.update(role_state="blocked", blocked=dict(reason="todo_blocked",
                    stage=blocked["id"], missing=[blocked["error"]]))
    elif all(x["status"] == "done" for x in nodes):
        meta["role_state"] = "completed"
        meta.pop("blocked", None)
    else:
        meta["role_state"] = "working"
    rec["status"] = "running" if meta["role_state"] == "working" else "idle"


async def run_ticket(ctx, payload):
    paths = payload
    path = payload["path"]
    before = read(ctx, "agent/logs", path)
    meta = before.get("meta") or {}
    if not (meta.get("todo_owner") and before.get("kind") == "pm" and before.get("id") == payload["id"]):
        raise graph.Gap("Run Todo work from its bound PM session")
    if meta.get("patrol_target"):
        return {"ok": True, "rec": before}
    ticket(ctx, before, paths)
    policy = read(ctx, "agent/todos", "execution.yaml")
    records = read(ctx, "agent/todos", "questions.yaml")["questions"]
    bank = graph.questions(records)
    if meta.get("skill_request") is not None:
        library = read(ctx, "agent/todos", "skills.yaml")
        policy = dict(policy, records=records, library=library,
                      bindings=read(ctx, "agent/todos", "bindings.yaml"))
        if not all(isinstance(library.get(k), int) and 1 <= library[k] <= 64
                   for k in ("max_attempts", "max_parallel", "question_limit")):
            raise graph.Gap("Restore bounded skill execution settings")
    rec = begin(deepcopy(before), policy, bank)
    if rec == before and not graph.ready(rec["todos"]):
        return {"ok": True, "rec": rec}
    roles = await catalog(ctx, paths)
    if not roles or "pm" not in roles:
        raise graph.Gap("Restore a usable PM state machine")
    while True:
        ready = graph.ready(rec["todos"])
        if not ready:
            break
        ticket(ctx, rec, paths)
        writes = [n for n in ready if n["kind"] == "workflow"]
        batch = writes[:1] if writes else ready
        if "retrieval" in rec["meta"]:
            batch = batch[:policy["library"]["max_parallel"]]
        for n in batch:
            n.update(status="doing", attempts=n["attempts"] + 1)
        rec["status"] = "running"
        rec["meta"]["role_state"] = "working"
        before = save(ctx, path, before, rec)
        results = await asyncio.gather(*(execute(ctx, rec, n, policy, roles, payload, payload["max_steps"])
                                         for n in batch), return_exceptions=True)
        ticket(ctx, rec, paths)
        for n, value in zip(batch, results):
            try:
                accept(ctx, rec, n, value, policy, bank, roles)
            except graph.Gap as exc:
                n.update(status="blocked", error=str(exc)[:540])
            if n["status"] != "pending":
                publish(ctx, rec, n)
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
            text=f"PM Todo {current}. " + rec["summary"][:1600]))
    return {"ok": True, "rec": rec}
