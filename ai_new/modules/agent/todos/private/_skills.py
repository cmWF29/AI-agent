"""Execute a pinned skill as ordinary nodes of the ticket graph."""
import re

from . import _graph as graph
from . import _retrieval as retrieval


def load_plan(rec, library, records, cfg, bank, policy=None):
    meta = rec["meta"]
    request = meta.get("skill_request")
    if not isinstance(request, dict):
        raise graph.Gap("Supply an object for the skills request")
    allowed = request.get("allow")
    if not isinstance(allowed, list) or not all(isinstance(x, str) for x in allowed):
        raise graph.Gap("Supply a list of permitted skills")
    if cfg.get("project") != rec["project"]:
        cfg = {}
    permitted = [name for name in allowed if name in cfg.get("enabled", [])]
    series = cfg.get("inquiry")
    evidence = evidence_rows(cfg)
    hit = retrieval.retrieve(meta["request"], library, records, permitted, series, evidence.get("file"))
    meta["retrieval"] = hit or {"candidates": []}
    if hit and series is not None:
        query = " ".join([meta["request"], hit["skill"]["id"], str(evidence.get("file", "")),
                          str(evidence.get("requirement", {}).get("what", "")), str(evidence.get("scope", ""))])
        selected = retrieval.select_series(query, series, policy or {}, records, hit["skill"])
        retrieval.expand_series(rec["todos"], hit, bank, selected)
    elif hit:
        retrieval.add_questions(rec["todos"], hit, bank)


def brief(rec):
    key = rec["meta"]["retrieval"]["series"]["brief"]
    summary = next(n["result"] for n in rec["todos"] if n["id"] == key and n["status"] == "done")
    return {k: excerpt(v, 550) for k, v in summary.items()}


def step_tools(cfg):
    return cfg.get("step_tools", cfg.get("tools", []))


def evidence_rows(cfg):
    sources = cfg.get("sources", {})
    rows = sources.get("chapters", [])
    if len(rows) == 1 and isinstance(rows[0].get("evidence"), dict):
        return rows[0]["evidence"]
    return dict(inventory={k: len(v) for k, v in sources.items()},
                first_sample=str(next((rows[0] for rows in sources.values() if rows), ""))[:1400],
                step_tools=step_tools(cfg))


def grounded(value, field):
    text = value.get(field)
    if not isinstance(text, str) or not text.strip():
        raise graph.Gap("Supply a concrete answer or an explicit gap for " + field)
    text = text.strip()
    if re.match(r"(?i)^(?:(?:i|we) (?:will|shall|plan to)|call record_|todo\b)", text):
        raise graph.Gap("Give a present finding or an explicit evidence gap for " + field)
    return text


def excerpt(text, size):
    return text if len(text) <= size else text[:size] + " [excerpt]"


async def inquire(ctx, rec, node, cfg, ask, function):
    question = node["question"]
    raw = evidence_rows(cfg)
    evidence = {k: v for k, v in raw.items() if k != "questions"}
    payload = dict(evidence=evidence, request=rec["meta"]["request"], question=question)
    if "interview" in rec["meta"]:
        payload["observations"] = {n["action"]: n["result"] for n in rec["todos"]
                                   if n.get("action") in ("delivery", "orient") and n["status"] == "done"}
    if question.get("when"):
        key, expected = question["when"]
        parent = next(n for n in rec["todos"] if n.get("question", {}).get("id") == key)
        prior = parent["result"]
        if prior["decision"] == ("no" if expected else "yes"):
            return dict(decision="not_applicable", finding=f"Condition {key} is {prior['decision']}.",
                        basis=parent["id"])
        payload["condition"] = dict(question=parent["text"], result=prior)
    if node.get("error"):
        payload["correction"] = "Reconsider the current evidence. Return one finding, its basis and a decision."
    choices = {"unknown": "I lack the required evidence.",
               "not_applicable": "This topic does not apply to this assignment."}
    if question.get("kind") == "bool":
        choices.update(yes="My answer is yes.", no="My answer is no.")
    else:
        choices.update(answered="I can answer, even if my finding is negative or hypothetical.")
    payload.update(decision_values=choices, answer_now=question["ask"])
    fields = dict(finding=dict(type="string"), basis=dict(type="string"), decision=dict(type="string", enum=list(choices)))
    schema = function("answer_question", "Answer this one question from the current evidence.", fields, list(fields))
    instruction = (
        "You are reviewing the current assignment. Answer the question yourself. Do not look for a "
        "question-answering function in the code. Describe a hypothetical counterexample if asked. "
        "Keep static deductions separate from observed tests. Short English sentences. Select one status "
        "from the supplied definitions.")
    result = await ask(ctx, node, instruction, payload, schema)
    if result.get("decision") not in choices:
        raise graph.Gap("Use one of " + ", ".join(choices))
    return dict(decision=result["decision"], finding=grounded(result, "finding"),
                basis=grounded(result, "basis"))


async def read_section(ctx, rec, node, cfg, ask, function):
    fields = dict(findings=dict(type="string"), unresolved=dict(type="string"))
    schema = function("read_section", "Identify behavior and missing context.", fields, list(fields))
    section = cfg["inquiry"]["sections"][node["ordinal"]]
    result = await ask(ctx, node, "Trace the supplied section. Cite exact symbols, conditions and exceptions. "
                       "Identify calls whose behavior needs another section or an experiment. This is static evidence.",
                       dict(request=rec["meta"]["request"], section=section, correction=node.get("error", "")), schema)
    return {key: grounded(result, key) for key in fields}


async def combine(ctx, rec, node, ask, function):
    index = {n["id"]: n for n in rec["todos"]}
    items = [index[key] for key in node["members"]]
    rows = [dict(id=t["id"], question=excerpt(t["text"], 180),
                 result={k: excerpt(v, 270) for k, v in t["result"].items()}) for t in items]
    fields = dict(findings=dict(type="string"), unresolved=dict(type="string"))
    schema = function("combine_answers", "Keep concrete constraints and uncertainties.", fields, list(fields))
    result = await ask(ctx, node,
        "Summarize only these replies for the next decision. Keep the relevant controls, counterexamples, "
        "missing checks and limitations. Keep unknowns open. Omit unrelated examples. Do not invent results. "
        "Use under 280 characters in English per field.",
        dict(replies=rows, correction=node.get("error", "")), schema)
    return {key: grounded(result, key) for key in fields}


def bound(meta, cfg):
    hit = meta["retrieval"]
    if not hit.get("skill"):
        raise graph.Gap("No matching procedure. Clarify the goal or install an appropriate skill.")
    name = hit["skill"]["id"]
    if name not in cfg.get("enabled", []) or name not in meta["skill_request"]["allow"]:
        raise graph.Gap("Operator has not enabled skill " + name)
    return hit["skill"]


def expand(meta, cfg):
    skill = bound(meta, cfg)
    tools = set(step_tools(cfg))
    if meta.get("tool_access") == "none":
        tools &= {"compose"}
    if meta.get("tool_access") == "read":
        tools -= {"stage_questions", "render_pptx", "export_xlsx"}
    minimum = meta["skill_request"].get("minimum", 1)
    if not isinstance(minimum, int) or isinstance(minimum, bool) or minimum < 1:
        raise graph.Gap("Supply a positive integer minimum.")
    sizes = {k: len(v) for k, v in cfg.get("sources", {}).items()}
    if skill["id"] == "presentations" and sizes.get("chapters", 0) < minimum:
        raise graph.Gap("The source pack does not cover the requested slide count.")
    return retrieval.compile_steps(meta["retrieval"], sizes, tools)


def select(rec, step):
    return [n for n in rec["todos"] if n.get("step") == step and n["status"] == "done"]


def required_text(value, key):
    text = value.get(key)
    if not isinstance(text, str) or not text.strip():
        raise graph.Gap("Return a nonempty string for " + key)
    return text.strip()


def validated(value, step):
    row = {field: required_text(value, field) for field in step["fields"]}
    if "ask" in row and not row["ask"].endswith("?"):
        raise graph.Gap("End the question in ask with a question mark. Keep the same subject and evidence.")
    if step["id"] == "slide":
        row["title"] = row["title"].rstrip(".")
        for k, limit in (("title", 55), ("lead", 153), ("detail", 280)):
            if len(row[k]) > limit or "\n" in row[k]:
                raise graph.Gap(f"Shorten {k} to {limit} characters on one line.")
    if any(re.search(r"[\u3400-\u9fff]", x) for x in row.values()):
        raise graph.Gap("Use English throughout.")
    return row


async def repair_slide(ctx, node, answer, ask, function):
    for key, limit, count in (("title", 55, 4), ("lead", 153, 12), ("detail", 280, 24)):
        text = required_text(answer, key)
        if len(text) <= limit and "\n" not in text:
            continue
        schema = function("summarize", "Write a much shorter summary of the input.",
                          {"summary": dict(type="string")}, ["summary"])
        node.setdefault("revisions", []).append({key: text})
        words = max(3, count // node["attempts"])
        result = await ask(ctx, node, f"Call summarize once. Write a {words}-word summary. "
                           "Use plain English. Keep only the main fact.", {"original": text}, schema)
        answer[key] = required_text(result, "summary")


def context(rec, node, step, cfg):
    i = node["ordinal"]
    name = rec["meta"]["retrieval"]["skill"]["id"]
    tasks = [t for t in rec["todos"] if t.get("question") and t["status"] == "done"
             and t["parent"].startswith("todo/skill/")]
    answers = [dict(question=t["question"]["ask"], answer=t["result"]) for t in tasks]
    payload = dict(request=rec["meta"]["request"], clarifications=answers)
    if node.get("error"):
        payload["correction"] = node["error"]
        if node.get("rejected"):
            payload["previous_answer"] = node["rejected"][-1]
    if step.get("each"):
        key = "incidents" if name == "question-bank" else "chapters"
        payload["source"] = cfg["sources"][key][i]
        if "series" in rec["meta"]["retrieval"] and key == "chapters" and isinstance(payload["source"].get("evidence"), dict):
            payload["source"] = dict(payload["source"], evidence={
                k: v for k, v in payload["source"]["evidence"].items() if k != "questions"})
        previous = select(rec, step["each"])
        if previous[0]["tool"] == "compose":
            payload["previous"] = previous[i]["result"]
            if "series" in rec["meta"]["retrieval"] and any(
                    s.get("answer_fields") and s["id"] == step["each"]
                    for s in rec["meta"]["retrieval"]["skill"]["steps"]):
                payload["previous"] = brief(rec)
        if key == "incidents":
            payload = {k: v for k, v in payload.items() if k in ("source", "previous", "correction")}
            payload["incident"] = payload.pop("source")["background"]
            if "previous" in payload:
                payload["previous"] = {"ask": payload["previous"]["ask"]}
    if step.get("from"):
        previous = select(rec, step["from"])[0]
        payload["evidence"] = previous["result"]
        if previous["tool"] == "web_search":
            payload.pop("clarifications")
            payload["query"] = rec["meta"]["skill_request"]["public_query"]
        if previous["tool"] == "source_pack":
            payload["sample"] = cfg["sources"]["rows"][:4]
    if "source" in payload:
        payload.pop("request")
        payload.pop("clarifications")
        payload["focus"] = "Use the supplied source and actual tool outputs. Distinguish proposed checks from observed results."
    if "series" in rec["meta"]["retrieval"]:
        payload.pop("clarifications", None)
        payload["interview"] = brief(rec)
        payload["tool_evidence"] = observations(rec)
    return payload


def observations(rec):
    results = [n["result"] for n in rec["todos"] if n["kind"] == "practice" and n["status"] == "done"]
    calls = [r for r in results if r.get("result_sha256")]
    window = calls[-8:]
    limit = max(240, 2400 // max(1, len(window)))
    return dict(count=len(calls), omitted=len(calls)-len(window),
                recent=[dict(tool=r["tool"], arguments=excerpt(str(r["arguments"]), 220),
                 status=r["status"], code=r.get("code"), digest=r["result_sha256"], output=excerpt(r["output"], limit),
                 truncated=r["truncated"] or len(r["output"]) > limit) for r in window],
                conclusion=results[-1].get("reason", "") if results else "")


def proposals(rec, cfg, records):
    sources = cfg["sources"]["incidents"]
    drafts, reviews = select(rec, "draft"), select(rec, "critique")
    if len(drafts) != len(sources) or len(reviews) != len(sources):
        raise graph.Gap("Reconcile all incident receipts before proposing changes.")
    additions = []
    seen = {q["id"] for q in records}
    texts = {q["ask"].casefold() for q in records}
    for source, draft, review in zip(sources, drafts, reviews):
        item = dict(draft["result"], ask=review["result"]["ask"], id=source["id"],
                    applies_to=source["domains"], refs=source["refs"], raised_while=source["background"])
        if item["id"] in seen or item["ask"].casefold() in texts:
            raise graph.Gap("Reconcile a duplicate question: " + item["id"])
        seen.add(item["id"])
        texts.add(item["ask"].casefold())
        additions.append(item)
    graph.questions(records + additions)
    nearby = {}
    documents = [(q["id"], q["ask"] + " " + q["raised_while"], []) for q in records]
    for item in additions:
        nearby[item["id"]] = retrieval.ranked(item["ask"], documents)[:2]
    return dict(status="awaiting_review", questions=additions, ticket=rec["ticket"], similar=nearby)


def facts(rec, cfg, tool):
    if tool == "web_search":
        query = rec["meta"]["skill_request"].get("public_query")
        if not isinstance(query, str) or not 1 <= len(query.strip()) <= 200:
            raise graph.Gap("Supply the exact public search query.")
        return dict(query=query)
    if tool == "export_xlsx":
        return dict(rows=cfg["sources"]["rows"], purpose=select(rec, "purpose")[0]["result"])
    if tool == "render_pptx":
        rows = select(rec, "slide")
        sources = cfg["sources"]["chapters"]
        if len(rows) != len(sources) or len({n["result"]["title"].casefold() for n in rows}) != len(rows):
            raise graph.Gap("Require one distinct slide title per source unit.")
        slides = [dict(n["result"], section=s["section"], citation=s["citation"])
                  for n, s in zip(rows, sources)]
        return dict(slides=slides, title=cfg["title"], subtitle=cfg["subtitle"])
    raise graph.Gap("Unknown bound tool " + tool)


def exact_title(payload):
    def words(text):
        return re.findall(r"\w+", text.casefold())
    key = words(payload["query"])
    return next((r for r in payload["evidence"]["items"] if key and words(r["title"]) == key), None)


async def execute(ctx, rec, node, cfg, records, ask, function, encode, call):
    meta = rec["meta"]
    skill = bound(meta, cfg)
    if cfg.get("project") != rec["project"]:
        raise graph.Gap("The skill bindings belong to a different project.")
    if node["kind"] == "decide":
        inputs = brief(rec) if "series" in meta["retrieval"] else graph.inputs(rec["todos"], node)
        fields = dict(skill=dict(type="string", enum=[skill["id"], "defer"]), goal=dict(type="string"))
        choice = function("choose_procedure", "Confirm the applicable procedure and bounded goal.", fields, list(fields))
        args = await ask(ctx, node, "Call choose_procedure once. Apply the planned checks to the goal. Select the retrieved skill or defer if incompatible.",
                         dict(request=meta["request"], procedure=skill["description"], id=skill["id"],
                              inputs=inputs), choice)
        if args.get("skill") == "defer":
            raise graph.Gap("Review the proposed procedure: " + required_text(args, "goal"))
        if args.get("skill") != skill["id"]:
            raise graph.Gap("Select the retrieved skill by its exact ID.")
        return dict(skill=skill["id"], goal=required_text(args, "goal"))
    tool = node["tool"]
    step = next(s for s in skill["steps"] if s["id"] == node["step"])
    if tool != step["tool"] or tool not in step_tools(cfg):
        raise graph.Gap("This operation is no longer enabled")
    if tool != "source_pack":
        for task in rec["todos"]:
            if task.get("tool") == "source_pack" and task["status"] == "done":
                key = next(s["source"] for s in skill["steps"] if s["id"] == task["step"])
                if call(ctx, "codec.digest", text=encode(ctx, cfg["sources"][key]))["hex"] != task["result"]["sha256"]:
                    raise graph.Gap("Source changed. Review and restart the skill.")
    if tool == "source_pack":
        rows = cfg["sources"][step["source"]]
        constraints = ([brief(rec)] if "series" in meta["retrieval"] else
                       [t["result"] for t in rec["todos"] if t.get("question")])
        return dict(count=len(rows), constraints=constraints,
                    sha256=call(ctx, "codec.digest", text=encode(ctx, rows))["hex"])
    if tool == "compose":
        payload = context(rec, node, step, cfg)
        if step.get("answer_fields") and "series" in meta["retrieval"]:
            answers = {n["question"]["id"]: n["result"] for n in rec["todos"] if n.get("question")}
            if not payload["tool_evidence"]["count"] and not cfg["inquiry"].get("sections"):
                return {field: "{decision}: {finding} ({basis})".format(**answers[step["answer_fields"][field]])
                        for field in step["fields"]}
            payload["reassess"] = {field: dict(question=q["ask"], prior=answers[q["id"]])
                                   for field, key in step["answer_fields"].items()
                                   for q in records if q["id"] == key}
        if step["id"] == "synthesis":
            match = exact_title(payload)
            if match:
                schema = function("record_limit", "State what the metadata cannot establish.",
                                  {"limitation": dict(type="string")}, ["limitation"])
                response = await ask(ctx, node, skill["exact_match_instruction"] + " Call record_limit.",
                                     dict(metadata=match), schema)
                return dict(title=match["title"], url=match["url"], exact_title_match=True,
                            limitation=required_text(response, "limitation"))
        schema = function("record_" + step["id"], "Return all fields for this one task.",
                          {k: dict(type="string") for k in step["fields"]}, step["fields"])
        answer = await ask(ctx, node, step["instruction"] + " Call record_" + step["id"] + " exactly once.", payload, schema)
        if step["id"] == "slide":
            await repair_slide(ctx, node, answer, ask, function)
        try:
            value = validated(answer, step)
        except graph.Gap:
            node.setdefault("rejected", []).append(answer)
            raise
        if step["id"] == "investigate":
            return dict(reported_input=meta["request"], verified=False, **value)
        if step["id"] == "synthesis" and value["url"] not in [r["url"] for r in payload["evidence"]["items"]]:
            raise graph.Gap("Cite a URL from the supplied results exactly.")
        return value
    if tool == "stage_questions":
        return proposals(rec, cfg, records)
    command = cfg.get("commands", {}).get(tool)
    if not command or not isinstance(command, list):
        raise graph.Gap("Configure the operator binding for " + tool)
    data = dict(facts(rec, cfg, tool), ticket=rec["ticket"], project=rec["project"])
    raw = encode(ctx, data)
    data["input_sha256"] = call(ctx, "codec.digest", text=raw)["hex"]
    out = await ctx.api.acall("exec.run", dict(argv=command, stdin=encode(ctx, data), timeout=240), caller=None)
    if not out.get("ok") or out.get("truncated") or out.get("code") != 0:
        raise graph.Gap(tool + " failed: " + str(out.get("err") or out.get("error") or out.get("out"))[-440:])
    result = call(ctx, "codec.json_decode", text=out["out"])["value"]
    if result.get("input_sha256") != data["input_sha256"] or not result.get("ok"):
        raise graph.Gap("Missing or mismatched tool receipt")
    if tool == "web_search":
        if not isinstance(result.get("items"), list) or not result["items"] or not all(
                isinstance(item, dict) and str(item.get("url", "")).startswith("https://")
                and item.get("title") for item in result["items"]):
            raise graph.Gap("No search results. Revise the public query.")
    elif result.get("count") != len(data.get("rows") or data.get("slides")) or not (
            re.fullmatch("[0-9a-f]{64}", str(result.get("sha256"))) and result.get("path")):
        raise graph.Gap("Verify the exported record count and digest.")
    node["receipt"] = dict(tool=tool, input_sha256=data["input_sha256"])
    return result
