"""Evidence-driven expansion with replay recovery."""
import re

from . import _graph as graph
from . import _retrieval as retrieval


def step(nodes, action, task, **fields):
    key = "todo/bootstrap/" + str(len(nodes)) + "/" + action
    nodes.append(graph.node(key, "bootstrap", task, [nodes[-1]["id"]] if nodes else [],
                            action=action, **fields))


def start(policy, bank):
    nodes = []
    step(nodes, "recall", "Recall relevant questions and previous experience")
    step(nodes, "delivery", "Identify the required result independently of the plan")
    step(nodes, "survey", "Inspect available capabilities")
    step(nodes, "orient", "Identify the subject before expanding the request")
    for key in policy["questions"]:
        nodes.extend(graph.clarify("todo", [key], bank, [nodes[-1]["id"]]))
    step(nodes, "understand", "Identify the objective and observable outcome")
    step(nodes, "learn", "Learn an independent method for the objective")
    step(nodes, "plan", "Plan from observed capabilities and the learned method")
    return nodes


def results(rec, action):
    return [n["result"] for n in rec["todos"] if n.get("action") == action and n["status"] == "done"]


def last(rec, action, default=None):
    rows = results(rec, action)
    return rows[-1] if rows else default


def records(rec):
    rows = []
    for n in rec["todos"]:
        if n.get("action") == "draft" and n["status"] == "done":
            if n["offset"] == 0:
                rows = []
            if len(rows) == n["offset"]:
                rows.extend(n["result"])
    return rows


def expand(nodes, plan, delivery, size):
    for item in plan:
        if item["action"] == "draft":
            step(nodes, "outline", item["task"])
            for offset in range(0, delivery["minimum"], size):
                count = min(size, delivery["minimum"] - offset)
                step(nodes, "draft", item["task"], offset=offset, count=count)
        else:
            step(nodes, item["action"], item["task"], start=item["start"])
    actions = [item["action"] for item in plan]
    if delivery["extension"] != "TEXT_REPLY" and "draft" in actions and "build" not in actions:
        step(nodes, "build", "Turn the draft records into the requested file using a reusable tool")
    step(nodes, "review", "Compare the receipts with the objective")


def recall(ctx, rec, policy, query, call):
    cfg = policy["bootstrap"]
    path = "experience/" + call(ctx, "codec.digest", text=rec["project"])["hex"] + ".yaml"
    memory = call(ctx, "store.read", module="agent/todos", path=path).get("value") or {}
    rows = memory.get("entries", {})
    docs = [(key, row["goal"] + " " + row.get("request", ""), []) for key, row in rows.items()]
    hits = retrieval.ranked(query, docs)[:2]
    bank = graph.questions(policy["records"])
    allowed = {row["id"] for row in policy["records"]
               if set(row.get("applies_to", [])) & {"bootstrap", "business", "quality"}}
    eligible = [(key, row["ask"], []) for key, row in bank.items() if key in allowed]
    related = retrieval.ranked(query, eligible)[:2]
    keys = list(dict.fromkeys(cfg["questions"] + [h["id"] for h in related]))
    return dict(questions=[bank[key] for key in keys], experience=[rows[h["id"]] for h in hits],
                matches=hits, memory=path)


def remember(ctx, rec, lesson, call):
    path = last(rec, "recall")["memory"]
    old = call(ctx, "store.read", module="agent/todos", path=path).get("value")
    entries = dict((old or {}).get("entries", {}))
    receipt = last(rec, "build", {})
    entries[rec["ticket"]] = dict(goal=last(rec, "understand")["goal"], lesson=lesson[:1800],
                                  request=rec["meta"]["request"][:500], candidate=receipt.get("candidate"),
                                  tool=receipt.get("tool"), source=receipt.get("source_sha256"),
                                  status="candidate", review=last(rec, "review")["satisfied"])
    call(ctx, "store.cas", module="agent/todos", path=path, expected=old, create=old is None,
         value=dict(entries=dict(list(entries.items())[-100:])))


def context(rec, action):
    excerpts = []
    for obs in results(rec, "read")[-3:]:
        limit = 4400 if action == "draft" else 460
        excerpts.append(dict(obs, text=obs["text"][:limit], excerpted=len(obs["text"]) > limit))
    return dict(request=rec["meta"]["request"], delivery=last(rec, "delivery"),
                identity=last(rec, "orient"), objective=last(rec, "understand"),
                observations=excerpts, methods=[m[:1500] for m in results(rec, "learn")[-2:]],
                errors=[n["result"]["failure"] for n in rec["todos"]
                        if isinstance(n.get("result"), dict) and n["result"].get("failure")][-3:],
                last_review=last(rec, "review"), recovery=last(rec, "recover"))


def require(data, keys):
    if not isinstance(data, dict) or any(not isinstance(data.get(k), str) or not data[k].strip() for k in keys):
        raise graph.Gap("Supply nonempty text for " + ", ".join(keys))
    return {key: data[key].strip() for key in keys}


def data_schema(keys):
    return {key: dict(type="string") for key in keys}


async def host(ctx, rec, node, policy, job, call, encode):
    cfg = policy["binding"]
    if cfg["project"] != rec["project"] or rec["meta"].get("tool_access") is not None:
        raise graph.Gap("No project capability for this action")
    command = cfg["bootstrap"]["host"]
    job.update(ticket=rec["ticket"], project=rec["project"])
    job["input_sha256"] = call(ctx, "codec.digest", text=encode(ctx, job))["hex"]
    out = await ctx.api.acall("exec.run", dict(argv=command, stdin=encode(ctx, job), timeout=145), caller=None)
    if not out.get("ok") or out.get("code") or out.get("truncated"):
        raise graph.Gap("Host unavailable: " + str(out.get("err") or out.get("error"))[-400:])
    reply = call(ctx, "codec.json_decode", text=out["out"])["value"]
    if reply.get("input_sha256") != job["input_sha256"]:
        raise graph.Gap("Unmatched host receipt")
    if not reply["ok"]:
        raise graph.Gap(reply["error"])
    node["receipt"] = dict(tool=job["action"], input_sha256=job["input_sha256"])
    return reply["result"]


async def execute(ctx, rec, node, policy, ask, function, call, encode):
    cfg = policy["bootstrap"]
    action = node["action"]
    task = node["text"]
    text = context(rec, action)
    previous = node.get("error")
    if node.get("focus"):
        text["requested_finding_not_evidence"] = node["focus"]
    if previous:
        text["correction"] = previous
    if action == "recover":
        reason = text["last_review"]["evidence"]
        recalled = recall(ctx, rec, policy, reason + " " + text["request"], call)
        return await ask(ctx, node, policy["recovery"], dict(question=policy["bank"]["P.replay"],
                         evidence=text, repeated_plan=last(rec, "plan"), recalled=recalled))
    if action == "recall":
        return recall(ctx, rec, policy, text["request"], call)
    if action in ("survey", "read"):
        return await host(ctx, rec, node, policy, dict(action=action, task=task, start=node.get("start", 1)),
                          call, encode)
    if action == "learn":
        goal = text["delivery"] if not text["methods"] else task
        return await ask(ctx, node, cfg[action], dict(question=goal))
    if action == "answer":
        return await ask(ctx, node, policy["result"], dict(text, task=task))

    async def record(kind, inputs, fields):
        schema = function("record_" + kind, "Record this one decision.", fields, list(fields))
        return await ask(ctx, node, cfg[kind] + " Call record_" + kind + " once.", inputs, schema)

    if action == "delivery":
        fields = data_schema(["extension", "unit", "method"])
        inputs = dict(request=text["request"], question=graph.questions(policy["records"])["P.deliverable"]["ask"],
                      correction=previous)
        value = await record(action, inputs, dict(fields, minimum=dict(type="integer", minimum=1, maximum=100)))
        clean = require(value, fields)
        if not re.fullmatch(r"TEXT_REPLY|[a-zA-Z0-9]{1,12}", clean["extension"]):
            raise graph.Gap("Specify one file extension or TEXT_REPLY.")
        if type(value.get("minimum")) is not int or not 1 <= value["minimum"] <= 100:
            raise graph.Gap("Supply a supported unit count from 1 to 100.")
        return dict(clean, minimum=value["minimum"])
    if action == "orient":
        inventory = last(rec, "survey")
        answer = await record(action, dict(request=text["request"], inventory=inventory,
                             question=graph.questions(policy["records"])["P.subject-identity"],
                             correction=previous), data_schema(["path"]))
        path = require(answer, ["path"])["path"]
        if path == "NONE":
            return dict(scope="No project reference identified")
        if path not in inventory["paths"]:
            raise graph.Gap("Choose from the actual inventory")
        obs = await host(ctx, rec, node, policy, dict(action="read", task=path), call, encode)
        return dict(path=path, sha256=obs["sha256"], excerpt=obs["text"][:1300])
    if action == "understand":
        fields = data_schema(["goal", "criteria", "gap"])
        text.update(clarification=graph.inputs(rec["todos"], node) if "interview" in rec["meta"] else
                    [item for item in graph.inputs(rec["todos"], node) if "question" in item])
        value = await record(action, text, dict(fields, file=dict(type="boolean")))
        if not isinstance(value.get("file"), bool):
            raise graph.Gap("Is a real output file required?")
        return dict(require(value, fields), file=text["delivery"]["extension"] != "TEXT_REPLY")
    if action == "plan":
        query = encode(ctx, text["last_review"] or text["objective"])
        matches = recall(ctx, rec, policy, query, call)
        text.update(inventory=last(rec, "survey"), available=cfg["actions"],
                    recalled=matches, draft_size=len(records(rec)), output=last(rec, "build"))
        fields = dict(action=dict(type="string", enum=list(cfg["actions"])), task=dict(type="string"),
                      start=dict(type="integer", description="First line for a read, otherwise 1"))
        item = dict(type="object", properties=fields, required=["action", "task"])
        schema = dict(type="array", items=item, minItems=1)
        plan = (await record(action, text, dict(actions=schema))).get("actions")
        if not isinstance(plan, list) or not plan:
            raise graph.Gap("Return a nonempty action list")
        work = []
        observed = set()
        for row in plan:
            clean = require(row, ["action", "task"])
            if clean["action"] not in cfg["actions"]:
                raise graph.Gap("Select an available action.")
            start = row.get("start", 1)
            if clean["action"] == "read":
                if type(start) is not int or start < 1 or clean["task"] not in text["inventory"]["paths"]:
                    raise graph.Gap("Choose a listed file and a positive start line.")
                key = (clean["task"], start)
                if key in observed:
                    continue
                observed.add(key)
            work.append(dict(clean, start=start))
        if not work:
            raise graph.Gap("All proposed observations already exist. Use the receipts and take a new action.")
        if sum(item["action"] == "draft" for item in work) > 1:
            raise graph.Gap("Use one draft action for the whole output. The system partitions the records.")
        return work
    if action == "outline":
        count = text["delivery"]["minimum"]
        item = dict(type="array", items=dict(type="string"), minItems=count, maxItems=count)
        titles = (await record(action, dict(text, task=task), dict(titles=item))).get("titles")
        if not isinstance(titles, list) or len(titles) != count or not all(
                isinstance(s, str) and s.strip() for s in titles) or len({s.strip().casefold() for s in titles}) != count:
            raise graph.Gap(f"Return {count} distinct titles, one for every requested unit.")
        return titles
    if action == "draft":
        count = node["count"]
        start = node["offset"]
        titles = last(rec, "outline")[start:start+count]
        text.update(first=start+1, last=start+count, required_count=count, assigned_titles=titles)
        value = await record(action, text, dict(bodies=dict(type="array", items=dict(type="string"),
                             minItems=count, maxItems=count)))
        bodies = value.get("bodies")
        if not isinstance(bodies, list) or len(bodies) != count:
            raise graph.Gap(f"Return exactly {count} individual strings in the array.")
        return [require(dict(title=t, body=b), ["title", "body"]) for t, b in zip(titles, bodies)]
    if action == "build":
        rows = records(rec)
        if len(rows) < text["delivery"]["minimum"]:
            raise graph.Gap("Prepare the input records before building the tool.")
        fields = data_schema(["package", "filename", "name"])
        info = require(await record("library", dict(task=task, goal=text["objective"], delivery=text["delivery"],
                       methods=text["methods"], error=previous), fields), fields)
        if info["package"].casefold() == "none":
            info["package"] = "NONE"
        ext = text["delivery"]["extension"]
        if ext != "TEXT_REPLY" and not info["filename"].lower().endswith("." + ext.lower()):
            raise graph.Gap("Use the requested extension " + ext)
        api = await host(ctx, rec, node, policy, dict(action="library", package=info["package"]), call, encode)
        node["api"] = api
        prompt = dict(library=info, delivery=text["delivery"], example=rows[0], count=len(rows),
                      runtime_api=api, error=previous, prior_source=node.get("source"))
        template = "const target = (INITIALIZE);\nfor (const [index,item] of data.entries()) {\nEACH\n}\nreturn await (OUTPUT);"
        fields = dict(initialize=dict(type="string", description="Expression only, using lib"),
                      each=dict(type="string", description="Statements for one item on target"),
                      output=dict(type="string", description="Expression only, returning bytes from target"))
        slots = require(await record("build", dict(prompt, template=template), fields), fields)
        source = re.sub(r"INITIALIZE|EACH|OUTPUT", lambda m: slots[m[0].lower()].rstrip(";"), template)
        node.update(source=source, candidate=info)
        value = await host(ctx, rec, node, policy, dict(info, action=action, source=source, data=rows),
                           call, encode)
        if not value.get("bytes") or not value.get("path") or not value.get("sha256"):
            raise graph.Gap("Missing output receipt")
        return value
    if action == "review":
        receipt = last(rec, "build")
        if receipt:
            producing = next(i for i, n in reversed(list(enumerate(rec["todos"])))
                             if n.get("action") == "build" and n["status"] == "done")
            if any(n.get("action") in ("draft", "failure") for n in rec["todos"][producing+1:]):
                receipt = None
        text.update(output=receipt, answer=last(rec, "answer"), draft=records(rec),
                    question=graph.questions(policy["records"])["P.receipt-reuse"])
        if text["objective"]["file"] and not receipt:
            return dict(satisfied=False, evidence="Missing actual file. Draft records, then build.")
        if not receipt and not text["answer"]:
            return dict(satisfied=False, evidence="No delivered answer or output yet.")
        fields = dict(satisfied=dict(type="boolean"), evidence=dict(type="string", maxLength=600))
        value = await record(action, text, fields)
        require(value, ["evidence"])
        if not isinstance(value.get("satisfied"), bool):
            raise graph.Gap("Supply the observed outcome")
        return value
    if action == "remember":
        fields = data_schema(["question", "lesson"])
        summary = await record(action, dict(objective=text["objective"], review=text["last_review"],
                               errors=text["errors"], output=last(rec, "build")), fields)
        lesson = " ".join(require(summary, fields).values())
        return dict(lesson=lesson, review=text["last_review"], output=last(rec, "build"),
                    answer=last(rec, "answer"))
    raise graph.Gap("Unknown learning action")


def accept(ctx, rec, node, value, policy, call, digest):
    cfg = policy["bootstrap"]
    nodes = rec["todos"]
    action = node["action"]
    if isinstance(value, Exception):
        raise graph.Gap(str(value))
    if action == "remember":
        remember(ctx, rec, value["lesson"], call)
    graph.finish(nodes, node["id"], node["attempts"], value)
    node.pop("error", None)
    if action == "plan":
        expand(nodes, value, last(rec, "delivery"), cfg["batch_size"])
    elif action == "review":
        if value["satisfied"]:
            step(nodes, "remember", "Record reusable experience for later retrieval")
            return
        start = max(i for i, n in enumerate(nodes) if n.get("action") == "plan")
        observations = [[n["action"], n.get("result"), n.get("receipt"), n.get("source")]
                        for n in nodes[start:] if n.get("action")]
        signature = digest([last(rec, "understand"), observations])
        node["fingerprint"] = signature
        prior = [n for n in nodes[:-1] if n.get("action") == "review"]
        if prior and prior[-1].get("fingerprint") == signature:
            if prior[-1].get("recovery_requested"):
                raise graph.Gap("Unchanged replay after recovery " + signature[:14] + ". " + value["evidence"])
            node["recovery_requested"] = True
            step(nodes, "recover", "Recall alternatives for the repeated action and evidence")
        else:
            step(nodes, "plan", "Replan from the latest observations and remaining gap")
    elif action == "recover":
        step(nodes, "plan", "Try the recovered approach")
