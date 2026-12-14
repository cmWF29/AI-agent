"""Execute a pinned skill as ordinary nodes of the PM graph."""
import re

from . import _graph as graph
from . import _retrieval as retrieval


def load_plan(rec, library, records, cfg, bank):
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
    hit = retrieval.retrieve(meta["request"], library, records, permitted)
    meta["retrieval"] = hit or {"candidates": []}
    if hit:
        retrieval.add_questions(rec["todos"], hit, bank)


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
    tools = set(cfg.get("tools", []))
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
    if not isinstance(text, str) or not text.strip() or len(text) > 1200:
        raise graph.Gap("Return a short nonempty string for " + key)
    return text.strip()


def validated(value, step):
    row = {field: required_text(value, field) for field in step["fields"]}
    if "ask" in row and (not row["ask"].endswith("?") or len(row["ask"]) > 220):
        raise graph.Gap("Return one concise question ending with a question mark.")
    if "ask" in row and row["ask"].lower().startswith("did "):
        raise graph.Gap("Use present tense. Ask what to verify before acting on the next case.")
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
             and t["parent"].startswith("pm/skill/")]
    answers = [dict(question=t["question"]["ask"], answer=t["result"]) for t in tasks]
    payload = dict(request=rec["meta"]["request"], clarifications=answers)
    if node.get("error"):
        payload["correction"] = node["error"]
    if step.get("each"):
        key = "incidents" if name == "question-bank" else "chapters"
        payload["source"] = cfg["sources"][key][i]
        previous = select(rec, step["each"])
        if previous[0]["tool"] == "compose":
            payload["previous"] = previous[i]["result"]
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
        payload["focus"] = "Use source.evidence as your only factual basis. Do not discuss review instructions."
    return payload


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
        fields = dict(skill=dict(type="string", enum=[skill["id"], "defer"]), goal=dict(type="string"))
        choice = function("choose_procedure", "Confirm the applicable procedure and bounded goal.", fields, list(fields))
        args = await ask(ctx, node, "Call choose_procedure once. Apply the planned checks to the goal. Select the retrieved skill or defer if incompatible.",
                         dict(request=meta["request"], procedure=skill["description"], id=skill["id"],
                              inputs=graph.inputs(rec["todos"], node)), choice)
        if args.get("skill") == "defer":
            raise graph.Gap("Review the proposed procedure: " + required_text(args, "goal"))
        if args.get("skill") != skill["id"]:
            raise graph.Gap("Select the retrieved skill by its exact ID.")
        return dict(skill=skill["id"], goal=required_text(args, "goal"))
    tool = node["tool"]
    step = next(s for s in skill["steps"] if s["id"] == node["step"])
    if tool != step["tool"] or tool not in cfg["tools"]:
        raise graph.Gap("This operation is no longer enabled")
    if tool != "source_pack":
        for task in rec["todos"]:
            if task.get("tool") == "source_pack" and task["status"] == "done":
                key = next(s["source"] for s in skill["steps"] if s["id"] == task["step"])
                if call(ctx, "codec.digest", text=encode(ctx, cfg["sources"][key]))["hex"] != task["result"]["sha256"]:
                    raise graph.Gap("Source changed. Review and restart the skill.")
    if tool == "source_pack":
        rows = cfg["sources"][step["source"]]
        return dict(count=len(rows), constraints=[t["result"] for t in rec["todos"] if t.get("question")],
                    sha256=call(ctx, "codec.digest", text=encode(ctx, rows))["hex"])
    if tool == "compose":
        payload = context(rec, node, step, cfg)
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
        value = validated(answer, step)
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
