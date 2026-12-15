"""Text sources are immutable. Only the current Todo's index resolves names."""
from . import _graph as graph


def register(ctx):
    ctx.tools.register("context",
        "Inspect my running model, browse saved inputs and tool observations, read text by range, "
        "or continue this Todo in a fresh window. Named inputs can be shared explicitly.",
        [dict(name="action", type="string", required=True,
              desc="status, list, read, handoff (resume now), join (resume after delegated Todos)."),
         dict(name="source", type="string", desc="Exact name from list."),
         dict(name="offset", type="integer", desc="Zero-based character position."),
         dict(name="limit", type="integer", desc="Characters to return, or number of list entries."),
         dict(name="note", type="string", desc="Optional note for the next window. Same Todo and sources, no automatic replay.")],
        operate, module="todos", builtin=True)


def call(ctx, route, **payload):
    result = ctx.api.call(route, payload, caller=None)
    if result.get("ok") is False:
        raise graph.Gap(str(result.get("error") or route))
    return result


def describe(text):
    return dict(chars=len(text), lines=text.count("\n") + int(bool(text) and not text.endswith("\n")),
                bytes=len(text.encode("utf8")))


def signatures(tools):
    if not any(t["name"] == "tool_labels" for t in tools):
        return tools
    out = []
    matches = [t for t in tools if " Recalled labels:" in t.get("desc", "")]
    for t in tools:
        if t["name"] in ("context", "todo", "tool_labels") or matches == [t]:
            out.append(t)
        else:
            params = [{k: v for k, v in p.items() if k != "desc" or p.get("type") in ("list", "array")}
                      for p in t.get("params", [])]
            out.append(dict(t, desc="", params=params))
    return out


def archive(ctx, text):
    digest = call(ctx, "codec.digest", text=text, algorithm="sha256")["hex"]
    path = "context/" + digest + ".json"
    encoded = call(ctx, "codec.json_encode", value=dict(text=text))["text"]
    call(ctx, "store.write_text", module="agent/logs", path=path, text=encoded)
    return dict(digest=digest, **describe(text))


def resolve(ctx, entry):
    path = "context/" + entry["digest"] + ".json"
    raw = call(ctx, "store.read_text", module="agent/logs", path=path)["value"]
    text = call(ctx, "codec.json_decode", text=raw)["value"]["text"]
    if call(ctx, "codec.digest", text=text, algorithm="sha256")["hex"] != entry["digest"]:
        raise graph.Gap("The saved text does not match its source digest.")
    return text


def ref(key, entry):
    return dict(source=key, **{k: entry[k] for k in ("chars", "lines", "bytes")})


def addresses(rec, node):
    contacts = {graph.TOOL: "Tool execution"}
    for peer in graph.work_items(rec["todos"]):
        if peer["id"] != node["id"] and not peer.get("retired"):
            contacts[peer["id"]] = peer.get("alias", "")
    return dict(self=node["id"], creator=node.get("parent", ""), contacts=contacts)


def share(node, names):
    sources = node.get("sources", {})
    if names == ["*"]:
        return dict(sources)
    if not isinstance(names, list) or any(not isinstance(k, str) or k not in sources for k in names):
        raise graph.Gap("Select existing source names or ['*'] for the current snapshot.")
    return {k: sources[k] for k in names}


def shared_view(ctx, node, state):
    keys = node.get("shared", [])
    if not keys:
        return
    page = call(ctx, "config.get", key="sessions.context.tool_output_chars")["value"]
    index = node["sources"]
    names = [ref(k, index[k]) for k in keys]
    listing = call(ctx, "codec.json_encode", value=names)["text"]
    if page and len(listing) > page:
        key = "shared-index/" + str(len(keys))
        if key not in index:
            index[key] = archive(ctx, listing)
        state["shared"] = ref(key, index[key])
        return
    remaining = page - len(listing)
    for row in names:
        if not page or row["chars"] <= remaining:
            row["text"] = resolve(ctx, index[row["source"]])
            remaining -= row["chars"]
    state["shared"] = names


def correspondence(ctx, node, state):
    thread = node.get("inbox", [])
    if thread:
        text = call(ctx, "codec.json_encode", value=thread)["text"]
        page = call(ctx, "config.get", key="sessions.context.tool_output_chars")["value"]
        if page and len(text) > page:
            key = "mail/" + str(len(thread))
            node["sources"][key] = archive(ctx, text)
            state["mail"] = ref(key, node["sources"][key])
            latest = thread[-1]
            if len(latest["text"]) + len(latest.get("context", "")) <= page:
                state["latest_mail"] = latest
        else:
            state["mail"] = list(thread)
    for key in ("interrupted", "receipt", "feedback", "branches", "last_dispatch"):
        if node.get(key):
            state[key] = node[key]
    if node.get("recalls"):
        state["recalled"] = node["recalls"][-1]
    if node.get("recall"):
        state["question_tree"] = node["recall"].get("root", node["id"])
    if node.get("outputs"):
        state["execution_sources"] = [ref(k, v) for k, v in node["outputs"].items()]


def collect(ctx, rec, node, state, dialogue):
    index = node.setdefault("sources", {})
    for key, text in state.items():
        if key not in index:
            index[key] = archive(ctx, text)
    for i, turn in enumerate(dialogue):
        key = turn["role"] + "/" + str(i)
        if key not in index:
            index[key] = archive(ctx, turn["content"])
    for outcome in node.get("outcomes", []):
        key = outcome["source"]
        if key not in index:
            if "text" in outcome:
                text = outcome["text"]
            else:
                child = next(n for n in graph.work_items(rec["todos"]) if "result/" + n["id"] == key)
                text = child.get("error") or child["result"]["result"]
            index[key] = archive(ctx, text)
    return index


def remember(ctx, node, messages):
    for i, m in enumerate(messages):
        if not m.get("content") and not m.get("tool_calls"):
            continue
        key = "step/%s/%s" % (node["attempts"], i)
        text = m["content"]
        if m.get("tool_calls"):
            text = call(ctx, "codec.json_encode", value=dict(content=text, calls=m["tool_calls"]))["text"]
        node["sources"][key] = archive(ctx, text)


def view(ctx, node, state, dialogue, index):
    page = call(ctx, "config.get", key="sessions.context.tool_output_chars")["value"]
    data = {key: ref(key, index[key]) if page and len(text) > page else text for key, text in state.items()}
    if node.get("source"):
        data["input"] = ref("input", index["input"])
    if node.get("recall", {}).get("interpolated") is False:
        if not page or index["input"]["chars"] <= page:
            data["input"] = resolve(ctx, index["input"])
    elif "trigger" in node.get("recall", {}):
        hit = node["recall"]
        data["trigger"] = dict(hit["trigger"])
        if not page or index["input"]["chars"] <= page:
            data["trigger"]["text"] = resolve(ctx, index["input"])
    question = node.get("seed") or node.get("recall")
    if question and "path" in question:
        data["self_inquiry"] = data.pop("current")
        data["question_path"] = question["path"]
        subject = "input" if "recall" in node else "goal"
        if subject in data:
            data["X"] = data.pop(subject)
    if "resume" in node:
        data["resume"] = dict(node["resume"])
        for i in reversed(range(len(dialogue))):
            if dialogue[i]["role"] == "user":
                key = "user/" + str(i)
                data["resume"]["latest_request"] = ref(key, index[key])
                break
        if node.get("fresh_window"):
            return data, []
    if page:
        remaining = page
        for i in reversed(range(len(dialogue))):
            remaining -= len(dialogue[i]["content"])
            if remaining < 0:
                key = dialogue[i]["role"] + "/" + str(i)
                data["history"] = dict(turns=len(dialogue), saved=i+1, last_saved=ref(key, index[key]))
                dialogue = dialogue[i+1:]
                break
    return data, dialogue


def suspend(nodes, node, transfer, wait=None):
    targets = list(dict.fromkeys(node.get("branches", []) if wait is None else wait))
    index = {n["id"]: n for n in graph.work_items(nodes)}
    if any(key not in index or key == node["id"] for key in targets):
        raise graph.Gap("Wait for existing Todo IDs other than this Todo.")
    request = dict(wait=targets, note=transfer.get("note", ""), mode=transfer.get("mode", "all"))
    waits = {k: n["transfer"] for k, n in index.items() if n.get("transfer") and not n.get("incoming")}
    waits[node["id"]] = request
    while waits:
        released = []
        for key, spec in waits.items():
            test = any if spec.get("mode") == "any" else all
            if not spec["wait"] or test(t not in waits for t in spec["wait"]):
                released.append(key)
        if not released:
            raise graph.Gap("Circular wait: " + ", ".join(waits))
        for key in released:
            del waits[key]
    node.update(status="waiting", transfer=request)


def retire(node):
    node["retired"] = True
    for key in ("shared", "sources", "source", "outputs", "handoff", "draft", "proposal", "outcomes"):
        node.pop(key, None)


def resume(node, **data):
    if "result" in node:
        node.setdefault("past_results", []).append(node.pop("result"))
    node.update(status="pending", resume=data)


def wake(nodes):
    by_key = {n["id"]: n for n in graph.work_items(nodes)}
    for n in by_key.values():
        if n.get("retired") or n["status"] == "doing":
            continue
        if n.pop("incoming", False):
            if n.get("transfer"):
                n["interrupted"] = n.pop("transfer")
            if n["status"] not in ("blocked", "rejected"):
                resume(n, mail=True)
    for n in by_key.values():
        transfer = n.get("transfer")
        if not transfer:
            continue
        children = [by_key[k] for k in transfer["wait"]]
        ready = [c for c in children if c["status"] in ("blocked", "done", "rejected")]
        if len(ready) != len(children) and (transfer.get("mode") != "any" or not ready):
            continue
        n.pop("transfer")
        results = []
        for child in ready:
            key = "result/" + child["id"] + "/" + str(child["attempts"])
            value = child.get("result") or {}
            row = dict(source=key, responder=child["id"], status=child["status"])
            if child.get("operation"):
                receipt = child.get("receipt", value.get("receipt", {}))
                row.update(call_id=child["operation"]["call_id"], executed=receipt.get("executed", False),
                           ok=receipt.get("ok", False))
                if receipt.get("created"):
                    row["created"] = receipt["created"]
                if value.get("receipts"):
                    row["created"] = [r["target"] for r in value["receipts"] if "target" in r]
            for name, entry in value.get("shared", {}).items():
                n.setdefault("sources", {})[key + "/" + name] = entry
                row.setdefault("shared", []).append(key + "/" + name)
            results.append(row)
            text = child.get("error") or value.get("result", "")
            n.setdefault("outcomes", []).append(dict(row, task=child["text"], text=text))
        resume(n, note=transfer["note"], results=results)


def number(args, key, default, minimum):
    n = args.get(key, default)
    if type(n) is not int or n < minimum:
        raise ValueError(f"{key} must be an integer >= {minimum}.")
    return n


def slice_text(text, args):
    start = number(args, "offset", 0, 0)
    if start > len(text):
        raise ValueError("Offset exceeds the source length.")
    return text[start:start + number(args, "limit", max(1, len(text)), 1)]


async def source_text(ctx, session, key):
    index = session["sources"]
    if key in index:
        return resolve(ctx, index[key])
    raise ValueError("Unknown source. Use context list for this Todo's available names.")


async def status(ctx, session):
    cfg = ctx.cfg.get("llm") or {}
    model = cfg.get("model")
    window = cfg.get("context_length")
    base = str(cfg.get("base_url") or "").rstrip("/")
    if base in ("http://127.0.0.1:11434/v1", "http://localhost:11434/v1"):
        reply = await ctx.api.acall("net.request", dict(url=base[:-3] + "/api/ps", method="GET"), caller=None)
        if reply.get("ok"):
            data = ctx.api.call("codec.json_decode", dict(text=reply["text"]), caller=None).get("value") or {}
            window = next((m.get("context_length") for m in data.get("models", []) if m.get("name") == model), window)
    usage = session.get("last_usage") or {}
    used = usage.get("total_tokens")
    return dict(ok=True, model=model, capacity_tokens=window, last_call=usage or None,
                remaining_at_last_completion=window-used if isinstance(window, int) and used else None)


async def operate(ctx, args, session=None):
    if not session or "sources" not in session:
        return dict(ok=False, error="Open a Todo inquiry to access its named sources.")
    action = args.get("action")
    try:
        if action == "status":
            return await status(ctx, session)
        if action in ("handoff", "join"):
            note = args.get("note", "")
            if not isinstance(note, str):
                raise ValueError("The optional note must be text.")
            return dict(ok=True, resume=action, note=note)
        offset = number(args, "offset", 0, 0)
        limit = number(args, "limit", 20 if action == "list" else 1000, 1)
        if action == "list":
            rows = [ref(k, v) for k, v in session["sources"].items()]
            return dict(ok=True, total=len(rows), items=rows[offset:offset+limit])
        if action != "read":
            raise ValueError("Choose status, list, read, handoff or join.")
        key = args.get("source")
        text = await source_text(ctx, session, key)
        out = dict(ok=True, source=key, **describe(text))
        page = slice_text(text, dict(offset=offset, limit=limit))
        end = offset + len(page)
        out.update(offset=offset, text=page, next_offset=end if end < len(text) else None)
        return out
    except (KeyError, TypeError, ValueError) as exc:
        return dict(ok=False, error=str(exc), code="context")
