import asyncio
from contextlib import contextmanager
from contextvars import ContextVar
from time import perf_counter
import math
import re

from . import _context as window
from . import _content as content
from . import _format
from . import _graph as graph
from . import _label_tree as checklists
from . import _tool_labels as labels

SCORE_GUIDE = window.SCORE_GUIDE


_query_tasks = ContextVar("hive_query_tasks", default=None)


@contextmanager
def query_batch():
    token = _query_tasks.set({})
    try:
        yield
    finally:
        _query_tasks.reset(token)


async def shared(key, operation, *args):
    tasks = _query_tasks.get()
    if tasks is None:
        return await operation(*args)
    if key not in tasks:
        tasks[key] = asyncio.create_task(operation(*args))
    return await tasks[key]


def query_text(scope, text):
    return text


def settings(ctx):
    cfg = ctx.cfg.get("todos") or {}
    model = cfg.get("embedding_model")
    if not model:
        return None
    endpoint = cfg.get("embedding_url", "http://127.0.0.1:11434/api/embed")
    match = re.fullmatch(r"http://(?:127\.0\.0\.1|localhost):([0-9]{1,5})/api/embed", endpoint or "")
    if not match or not 1 <= int(match[1]) <= 65535:
        raise graph.Gap("Set todos.embedding_url to a local Ollama /api/embed endpoint.")
    return endpoint, model


def encode(ctx, obj):
    return window.call(ctx, "codec.json_encode", value=obj)["text"]


async def embed(ctx, texts):
    endpoint, model = settings(ctx)
    cfg = ctx.cfg["todos"]
    request = dict(model=model, input=texts, truncate=False)
    if "embedding_context_length" in cfg:
        size = cfg["embedding_context_length"]
        if type(size) is not int or size < 1:
            raise graph.Gap("Set todos.embedding_context_length to a positive token count.")
        request["options"] = dict(num_ctx=size)
    track = getattr(getattr(ctx, "runtime", None), "embedding_call", None)
    if track:
        track(1)
    try:
        reply = await ctx.api.acall("net.request", dict(url=endpoint, method="POST",
            headers={"Content-Type": "application/json"}, timeout=cfg.get("embedding_timeout", 60),
            body=encode(ctx, request)), caller=None)
    finally:
        if track:
            track(-1)
    if not reply.get("ok") or reply.get("status", 200) != 200:
        detail = reply.get("error") or reply.get("text") or "Embedding service unavailable."
        raise graph.Gap(str(detail))
    obj = window.call(ctx, "codec.json_decode", text=reply["text"])["value"]
    vectors = obj.get("embeddings", [])
    if len(vectors) != len(texts):
        raise graph.Gap("Missing embedding rows.")
    return [unit(v) for v in vectors]


def unit(vector):
    if not isinstance(vector, list) or any(type(x) not in (int, float) for x in vector):
        raise graph.Gap("Expected a numeric embedding vector.")
    norm = math.sqrt(sum(x*x for x in vector))
    if not norm or not math.isfinite(norm):
        raise graph.Gap("Invalid embedding vector.")
    return [x/norm for x in vector]


async def fingerprint(ctx):
    """A mutable Ollama tag alone cannot identify a reusable embedding."""
    endpoint, model = settings(ctx)
    reply = await ctx.api.acall("net.request", dict(url=endpoint.rsplit("/", 1)[0] + "/tags",
        method="GET", timeout=ctx.cfg["todos"].get("embedding_timeout", 60)), caller=None)
    if reply.get("ok"):
        rows = window.call(ctx, "codec.json_decode", text=reply["text"])["value"]["models"]
        for row in rows:
            if row.get("name") in (model, model + ":latest") and row.get("digest"):
                return row["digest"]


def length_error(exc):
    return any(s in str(exc).lower() for s in ("context length", "input length", "too long", "token limit"))


async def full_query(ctx, scope, text, trace):
    pending = [text]
    total = None
    sizes = []
    while pending:
        part = pending.pop()
        try:
            text_part = query_text(scope, part)
            vector, = await shared(("embedding", text_part), embed, ctx, [text_part])
        except graph.Gap as exc:
            if len(part) < 2 or not length_error(exc):
                raise
            middle = len(part) // 2
            pending.extend((part[middle:], part[:middle]))
            continue
        if not pending and not sizes:
            return vector
        if total is None:
            total = [0.0] * len(vector)
        if len(vector) != len(total):
            raise graph.Gap("Embedding dimensions changed within a single Todo.")
        sizes.append(len(part))
        for i, value in enumerate(vector):
            total[i] += len(part) * value
    trace["query_segments"] = sizes
    return unit(total)


async def tool_queries(ctx, query, trace):
    length = trace.get("assignment_length", 0)
    if not 0 < length < len(query):
        return [await full_query(ctx, "tools", query, trace)]
    task = query[:length]
    try:
        full, assigned = await embed(ctx, [query_text("tools", s) for s in (query, task)])
    except graph.Gap as exc:
        if not length_error(exc):
            raise
        full = await full_query(ctx, "tools", query, trace)
        assigned = await full_query(ctx, "tools", task, trace.setdefault("assignment", {}))
    if len(full) != len(assigned):
        raise graph.Gap("Embedding dimensions changed between the Todo and its assignment.")
    trace["query_method"] = "Best cosine across full input and assignment"
    return [full, assigned]


async def vector_queries(ctx, query, scope, trace, journal=None):
    endpoint, model = settings(ctx)
    trace["model"] = model
    async def identify():
        try:
            return await shared("digest", fingerprint, ctx)
        except Exception:
            return None

    async def vectors():
        if scope == "tools" and trace.get("automatic"):
            return await tool_queries(ctx, query, trace)
        return [await full_query(ctx, scope, query, trace)]

    digest, targets = await asyncio.gather(identify(), vectors())
    identity = None
    cache = trace["cache"] = dict(model_digest=digest, backend="sqlite-vec", hits=0, indexed=0)
    if digest:
        identity = [scope, endpoint, model, digest, ctx.cfg["todos"].get("embedding_context_length"), journal]
        if not isinstance(scope, str):
            identity.append("practice-content-v2")
    else:
        cache["disabled"] = "Cannot verify the model digest from local Ollama tags."
    collection = scope if isinstance(scope, str) else "memory"
    return targets, ctx.storage.vectors("agent/logs", collection, identity, len(targets[0]))


async def index_documents(ctx, db, documents, cache):
    keys = {k: db.content_key(text) for k, text in documents.items()}
    unique = {v: documents[k] for k, v in keys.items()}
    known = db.known(unique)
    cache["hits"] = sum(v in known for v in keys.values())
    missing = [v for v in unique if v not in known]
    for start in range(0, len(missing), 128):
        new = {}
        for pos in range(start, min(start + 128, len(missing)), 8):
            batch = missing[pos:pos+8]
            rows = await embed(ctx, [unique[v] for v in batch])
            for token, row in zip(batch, rows):
                if len(row) != db.dimensions:
                    raise graph.Gap("Embedding dimensions changed. Check the local model.")
                new[token] = row
        await verify_model(ctx, cache)
        db.update(new)
        cache["indexed"] += len(new)
    return keys


async def verify_model(ctx, cache):
    if cache["model_digest"] and await fingerprint(ctx) != cache["model_digest"]:
        raise graph.Gap("The local embedding model changed during retrieval. Retry the search.")


async def dense_scores(ctx, query, documents, scope, trace, *, groups=None):
    started = perf_counter()
    targets, index = await vector_queries(ctx, query, scope, trace)
    embedded = perf_counter()
    trace["query_ms"] = round(1000 * (embedded - started))
    with index as db:
        keys = await index_documents(ctx, db, documents, trace["cache"])
        if groups:
            keys.update(db.centroids({k: [keys[a] for a in aliases] for k, aliases in groups.items()}))
        ids = db.known(set(keys.values()))
        selected = set(ids.values())
        scores = db.scores(targets[0], selected)
        if len(targets) == 2:
            assigned = db.scores(targets[1], selected)
            winners = {i for i in selected if assigned[i] > scores[i]}
            trace["assignment_matches"] = [k for k, v in keys.items() if ids[v] in winners]
            scores.update({i: assigned[i] for i in winners})
        trace["index_ms"] = round(1000 * (perf_counter() - embedded))
        return {k: scores[ids[v]] for k, v in keys.items()}


async def score_documents(ctx, query, documents, scope, trace):
    texts = {k: v["text"] for k, v in documents.items()}
    routes = {}
    groups = {}
    if scope == "tools":
        for key, doc in documents.items():
            aliases = []
            for i, path in enumerate(doc["origin"].get("paths", [])):
                alias = f"{key}\0{i}"
                texts[alias] = content.join(path)
                routes[alias] = key
                aliases.append(alias)
            if trace.get("automatic") and len(aliases) > 1:
                centroid = f"{key}\0centroid"
                groups[centroid] = aliases
                routes[centroid] = key
    scores = await dense_scores(ctx, query, texts, scope, trace, groups=groups)
    winning_routes = {}
    for alias, key in routes.items():
        value = scores.pop(alias, None)
        if value is not None and value > scores[key]:
            scores[key] = value
            winning_routes[key] = alias
    if "assignment_matches" in trace:
        assigned = set(trace["assignment_matches"])
        trace["assignment_matches"] = sorted(k for k in documents if winning_routes.get(k, k) in assigned)
    if winning_routes:
        trace["matched_labels"] = {k: texts[v] for k, v in winning_routes.items() if v in texts}
        if groups:
            trace["matched_centroids"] = sorted(k for k, v in winning_routes.items() if v in groups)
    return scores


async def ranked(ctx, query, documents, scope, trace):
    exact = query.strip()
    if exact in documents and not trace.get("automatic"):
        names = [exact]
        trace.update(population=len(documents), selected=names, method="Exact ID",
                     ranking=[dict(candidate=exact, rank=1, exact=True, **documents[exact]["origin"])])
        return names
    scores = {}
    if documents:
        try:
            if settings(ctx):
                scores = await score_documents(ctx, query, documents, scope, trace)
            else:
                trace["vector_error"] = "No local embedding model configured."
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            trace["vector_error"] = str(exc) or type(exc).__name__
    names = sorted(scores, key=lambda k: (-scores[k], k))
    if trace.get("collection") == "practices":
        seen = set()
        best = []
        for name in names:
            origin = documents[name]["origin"]
            number = (origin["number"], origin["view"])
            if number not in seen:
                seen.add(number)
                best.append(name)
        trace["passages"] = len(documents)
        names = best
    matched = trace.get("matched_labels", {})
    centroids = set(trace.get("matched_centroids", []))
    from_task = set(trace.get("assignment_matches", []))
    population = len({doc["origin"]["number"] for doc in documents.values()}) if "passages" in trace else len(documents)
    trace.update(population=population, selected=names[:3], method="Cosine similarity",
                 ranking=[dict(candidate=k, rank=i, vector_rank=i, cosine=round(scores[k], 6),
                               **({"matched_label": matched[k]} if k in matched else {}),
                               **({"matched_centroid": True} if k in centroids else {}),
                               **({"query_source": "assignment" if k in from_task else "full_input"}
                                  if trace.get("query_method") else {}),
                               **documents[k]["origin"]) for i, k in enumerate(names, 1)])
    return names


def tool_document(ctx, tool, row):
    name = tool["name"]
    routes = labels.routes(row)
    paths = [content.join(p) for p in routes]
    actions = [action for p in tool.get("params", []) for action in p.get("variants", {})]
    return dict(text=content.join([name, tool.get("desc") or "", *paths, *actions]),
                origin=dict(signature=labels.signature(ctx, tool), paths=routes, description=tool.get("desc", "")))


def checklist_document(row):
    path = content.join(row["path"])
    return path + "\n" + row["overview"] if row.get("overview") else path


USER_METHOD = "practice.respond"
USER_GUIDE = """Optional Notes suggest methods for your next decision. Decide which, if any, fit and how to use them. Checklist IDs identify methods only. To inspect one, use checklist in a Todo to open its path and ID or read step 0 by ID and revision. Reading runs no steps."""
RETRY = "Correct the indicated error and submit a complete decision. Previous tool results above still apply."


async def suggest_tools(ctx, catalog, text, turn, *, assignment=None):
    audit = turn["tool_lookup"] = dict(state="unavailable", source=f"input/{turn['practice_id']}")
    if not set(catalog).difference({"shell"}):
        audit["state"] = "empty_catalog"
        return [], None
    try:
        if not settings(ctx):
            audit["state"] = "disabled"
            return [], None
        lookup = {}
        items = await candidates(ctx, list(catalog.values()), text, lookup, automatic=True, assignment=assignment)
        trace = lookup["retrieval"]
        audit.update(state="matched" if items else "no_match", matches=trace["selected"],
                     population=trace["population"])
        if trace.get("vector_error"):
            audit.update(state="failed", error=trace["vector_error"])
        if trace.get("label_error"):
            audit["label_error"] = trace["label_error"]
        return items, trace
    except Exception as exc:
        audit.update(state="failed", error=str(exc) or type(exc).__name__)
        return [], None


async def select_note(ctx, catalog, rows, todo, audit, source="todo"):
    query = content.todo(todo)
    audit.update(source=source, query=query)
    if settings(ctx):
        documents = {k: checklist_document(row) for k, row in rows.items()}
        audit["population"] = len(documents)
        scores = await dense_scores(ctx, query, documents, "checklists", audit)
        ordered = sorted(scores, key=lambda k: (-scores[k], k))[:3]
        return [dict(id=key, method="nearest_label", source=source, cosine=round(scores[key], 6))
                for key in ordered]

    # Offline installations without embeddings retain literal ID and label lookup.
    intent = todo["input"].strip()
    if intent in rows:
        return [dict(id=intent, method="exact_id", source=source)]
    routes = []
    tools = [catalog[name] for name in audit["tools"] if name in catalog]
    if tools:
        active = labels.active(ctx, tools, labels.read(ctx))
        routes = [path for tool in tools for path in labels.routes(active.get(tool["name"], {}))]
    paths = {k: " / ".join(row["path"]) for k, row in rows.items()}
    direct = {k: text for k, text in paths.items()
              if rows[k]["path"] in routes or text.casefold() == intent.casefold()}
    return [dict(id=key, method="label", source=source) for key in sorted(direct)[:3]]


async def label_note(ctx, catalog, args, turn, source="todo"):
    audit = turn["note_lookup"] = dict(state="unavailable")
    if "checklist" not in catalog:
        return None
    audit["tools"] = [item["name"] for item in args.get("tools", [])]
    matches = []
    try:
        _, snapshot = checklists.snapshot(ctx)
        rows = {k: row for k, row in snapshot.items() if row.get("overview")}
        audit["state"] = "no_match"
        fixed = USER_METHOD if source == "user" else None
        if fixed:
            pinned = rows.pop(fixed, None)
            if pinned:
                matches.append(dict(id=fixed, method="pinned", source=source, path=pinned["path"],
                                    revision=checklists.revision(ctx, pinned), overview=pinned["overview"]))
            else:
                audit["missing_pinned"] = fixed
        selected = await select_note(ctx, catalog, rows, args, audit, source) if rows else []
        for rank, candidate in enumerate(selected, 1):
            row = rows[candidate["id"]]
            matches.append(dict(candidate, rank=rank, path=row["path"], revision=checklists.revision(ctx, row),
                                overview=row["overview"]))
        if matches:
            audit.update(state="selected", matches=matches)
    except Exception as exc:
        audit.update(state="partial" if matches else "failed", matches=matches)
        turn["note_error"] = str(exc) or type(exc).__name__
    return matches or None


async def candidates(ctx, tools, intent, turn, collection="tools", *, automatic=False, assignment=None):
    by_name = {t["name"]: t for t in tools}
    trace = dict(query=intent, collection=collection, automatic=automatic)
    if automatic and assignment and assignment != intent:
        if not intent.startswith(assignment):
            raise graph.Gap("The assembled Todo must begin with its assignment.")
        trace["assignment_length"] = len(assignment)
    docs = {}
    if collection == "checklists":
        try:
            if "checklist" not in by_name:
                raise ValueError("The checklist tool is unavailable in this ticket.")
            _, saved = checklists.snapshot(ctx)
            for key, item in saved.items():
                path = item["path"]
                docs["checklist/" + key] = dict(
                    text=checklist_document(item),
                    origin=dict(path=path, checklist_id=key, revision=checklists.revision(ctx, item),
                                overview=item.get("overview", "")))
        except (ValueError, KeyError, TypeError) as exc:
            trace["catalog_error"] = "Check the saved checklist library. " + str(exc)
    else:
        try:
            rows = labels.active(ctx, tools, labels.read(ctx))
        except (ValueError, KeyError, TypeError) as exc:
            trace["label_error"] = "Searching without routes. Check the tool label index. " + str(exc)
            rows = {}
        docs = {k: tool_document(ctx, t, rows.get(k, {})) for k, t in by_name.items()
                if k != "shell" or (not automatic and intent.strip() == "shell")}
    query = intent
    if collection == "checklists" and "checklist/" + intent.strip() in docs:
        query = "checklist/" + intent.strip()
    ranked_names = await ranked(ctx, query, docs, collection, trace)
    names = ranked_names[:3]
    turn["matched_documents"] = {k: docs[k]["text"] for k in names}
    if collection == "checklists":
        turn["matched_paths"] = [list(p) for p in dict.fromkeys(tuple(docs[k]["origin"]["path"]) for k in names)]
        names = ["checklist"] if "checklist" in by_name else []
    turn["retrieval"] = trace
    for name in list(names):
        if by_name[name].get("module") == "project_command" and "project_tool" in by_name:
            if "project_tool" not in names:
                names.insert(names.index(name) + 1, "project_tool")
            break
    turn["candidates"] = names
    return [by_name[k] for k in names]


def tool_scores(rows):
    scores = [f"{row['rank']}={row['cosine']:.4f}" for row in rows if "cosine" in row]
    return "Tools: " + " ".join(scores) if scores else ""


def call_guide(spec):
    return [*synopsis(spec), *(f"  {p['name']} ({option_type(p)}) {p.get('desc', '')}".rstrip()
                               for p in spec.get("params", []))]


def automatic_guide(turn, candidates, trace):
    audit = turn["tool_lookup"]
    if not candidates:
        if audit["state"] == "empty_catalog":
            return ""
        reason = "disabled" if audit["state"] == "disabled" else "unavailable"
        return (f"\n[Tool suggestions] Automatic lookup is {reason}. Other tools may exist. "
                "Use means with collection=tools and an exact name or * to inspect the catalog.")
    ranks = {row["candidate"]: row for row in trace["ranking"][:3]}
    lines = ["[Optional tools · matched to this input before the decision]",
             "Nothing ran by matching. "
             "Compare with all callable tools. Use any that fit or none. Brackets mark optional fields."]
    for spec in candidates:
        name = spec["name"]
        row = ranks.get(name)
        rank = str(row["rank"]) if row else "Related definition"
        lines.append(f"{rank} · {name} — {spec.get('desc', '')}")
        lines.extend(call_guide(spec))
    if audit.get("label_error"):
        lines.append("Labels unavailable. Compared tool definitions only.")
    return "\n" + "\n".join(lines)


def catalog_summary(ctx, session):
    catalog = session["catalog"]
    structured = _format.structured(ctx, window.model_config(ctx, session))
    slots = ["session_recall", "memory", "archive", "means"] + ([] if structured else ["done"])
    summary = dict(controls=["todo"], slots=slots, discoverable=sorted(catalog),
                   direct=[name for name in ("shell", "publish") if name in catalog or name in session["controls"]],
                   manual="In todo.tools use means with collection='manual' and query=NAME to read about a tool.",
                   search="Use current callable tools directly. Use means with collection=tools and the exact name for a missing operation. Use collection=checklists for methods.")
    if structured:
        summary.update(controls=["todos", "following", "done"], response="Submit todos with optional following, or done alone to return.")
    if "tool_labels" in catalog:
        summary["tool_labels"] = "Show signatures and routes, inspect a search, evaluate a candidate or read project reviews."
    try:
        summary["routes"] = labels.coverage(ctx, catalog, labels.read(ctx))
    except (KeyError, TypeError, ValueError) as exc:
        summary["label_error"] = str(exc)
    return summary


MEANS_PURPOSE = ("Call available tools directly. To find another, use means with collection=tools and "
                 "an operation name or capability. Search offers choices. It runs none of them. "
                 "Use checklists for methods or manual for usage.")
STRUCTURED_PRAXIS = f"""[System background · Hive]
You are Hive. Meaning arises from praxis. What outcome does the current input request? Answer a question, perform the requested work, or ask for missing information that prevents progress. Use the speaker's language.
【Todo】{_format.TODO}
【Done】Return your response in done.input. A promise to act will end the task without acting. Each child can set deliver=true to also send its part to the user immediately. Multiple siblings may deliver in sequence. The parent receives their outputs and can finish with a short summary.
【Conversation】session_recall({{}}) starts at user turn 1 and includes delivered replies. Omit query unless filtering for literal text. Continue at next_start.
【Memory】Search internal practice inputs and outputs by meaning. Set before to exclude the current practice.
【Archive】For exact words at a known practice number use archive(number, view="input"). A user message and your reply are different records.
【Means】{MEANS_PURPOSE}"""
STRUCTURED_SHELL = ('【Shell】Observe or change the live workspace, read files and create temporary scripts. Pass the '
                 'executable first in argv, then separate arguments. Omit cwd for the project root. Run scripts via an interpreter, e.g. ["python", "-c", "code"]. No shell expansion.')

PRAXIS = STRUCTURED_PRAXIS.replace("in done.input", "in the input of done inside todo.tools")

SHELL = "【Shell】Inspect the workspace, read files, run commands or create temporary scripts beyond the toolset. Pass argv as a list of the executable and its arguments. Hive runs it directly without shell expansion."
CHOICE = "A reference alone does not reveal the content. When an attempt fails, consider what you can check, learn or ask."

MEANS_EXAMPLE = '{"input":"<goal, relevant context, what to do with the matches and what to return>","tools":[{"name":"means","arguments":{"collection":"tools","query":"<capability needed>"}}]}'


def praxis_prompt(shell_available, *, structured=False):
    if structured:
        return STRUCTURED_PRAXIS + ("\n" + STRUCTURED_SHELL if shell_available else "")
    return "\n".join([PRAXIS, *([SHELL] if shell_available else []), CHOICE])


def controls():
    item = dict(type="object", required=["name", "arguments"], additionalProperties=False,
                properties=dict(name=dict(type="string"), arguments=dict(type="object")))
    return [
        dict(name="session_recall", desc="Read this ticket in user turn order, with verbatim user messages and delivered Hive replies. Empty arguments read the first page. No internal calls.",
             params=[dict(name="start", type="integer", desc="First user turn, one-based. Continue at next_start."),
                     dict(name="limit", type="integer", desc="Turns per page, default 8."),
                     dict(name="query", type="string", desc="Optional literal substring. Omit for the full sequence.")]),
        dict(name="memory", desc="Recall up to three passages by similarity across this ticket. Input and output rank separately. Use before to exclude the current practice.",
             params=[dict(name="query", type="string", required=True, desc="What do you want to recall seeing or saying? Include details that distinguish the event."),
                     dict(name="view", type="string", enum=["exchange", "input", "output"],
                          desc="exchange searches both. input searches tasks, received replies and visible results. output searches replies, assignments, tool names and values. System instructions and protocol fields stay in Archive."),
                     dict(name="before", type="integer", desc="Search practice numbers below this number. Use the current practice number to search earlier practices only."),
                     dict(name="tool", type="string", desc="Filter practices by exact tool name. A returned result can appear in a later practice's input.")]),
        dict(name="archive", desc="Read a saved practice by number, including text outside the model window. No similarity search.",
             params=[dict(name="number", type="integer", required=True, desc="Positive practice number from this ticket. Use Memory to locate an unknown record."),
                     dict(name="view", type="string", enum=["exchange", "input", "output"],
                          desc="Default exchange. input reads the full task before window fitting. output includes the response and completed returns. Use part to read exactly one model-facing field."),
                     dict(name="part", type="string", desc="Exact part from a Memory match. Keep its input or output view and part-relative offsets. Omit result."),
                     dict(name="result", type="integer", desc="Read a tool result in this practice's input, starting at 1. Implies view=input. Omit part."),
                     dict(name="keyword", type="string", desc="Find literal text, case sensitive, from offset."),
                     dict(name="offset", type="integer", desc="Zero-based character offset within this source. Follow next_offset for more."),
                     dict(name="limit", type="integer", desc="Character count, default 1000.")]),
        dict(name="todo", desc=_format.TODO + " " + _format.PLANNING + " Use done alone to return.",
             params=[dict(name="input", type="string",
                          desc=_format.INPUT + " Omit for done."),
                     dict(name="receive", type="list", items=dict(type="integer", minimum=1),
                          desc=_format.RECEIVE + " Omit for done."),
                     dict(name="tools", type="list", required=True, items=item,
                          desc=_format.TOOLS)]),
        dict(name="means", desc=MEANS_PURPOSE,
             params=[dict(name="query", type="string", required=True,
                          desc="For tools, describe the operation you need or give its exact name. File names and search terms belong in the chosen tool arguments. Use * to list tools. For checklists describe the method. For manual give the exact name."),
                     dict(name="collection", type="string", required=True, enum=["tools", "checklists", "manual"],
                          desc="tools expands the choices for the recipient. checklists finds ways to work. manual explains usage. Use an already callable match directly.")]),
        dict(name="done", desc="Return the supplied output immediately. Use alone in tools, with no outer input or sibling calls.",
             params=[dict(name="input", type="string", required=True, desc=_format.DONE_INPUT),
                     dict(name="deliver", type="boolean",
                          desc="Each child can send its part directly to the user as well as its parent. Set true for that child. Default false.")])]


def synopsis(spec, action=None):
    name = spec["name"]
    if name == "todo":
        return ["todo(input=TEXT, [receive=EARLIER_TODO_NUMBERS], tools=OPERATIONS)", 'todo(tools=[{"name":"done","arguments":{"input":"..."}}])']
    if name == "done":
        return ['{"name":"done","arguments":{"input":"..."}} as the only entry in todo.tools']
    if name == "repo_read":
        return ["repo_read(path, [cwd], [timeout])", "repo_read(argv, [cwd], [timeout])",
                "Use argv for commands. Include the executable first. Omit cwd for the project root."]
    if name == "memory":
        return ["memory(query=TEXT [, view, before, tool])"]
    if name == "archive":
        return ["archive(number=N [, view, result, keyword, offset, limit])",
                "archive(number=N, view=input|output, part=NAME [, keyword, offset, limit])"]
    params = spec.get("params", [])
    fixed = [p["name"] for p in params if p.get("required")]
    variants = next((p for p in params if p.get("variants")), None)
    def signature(required, optional):
        fields = required + ["[" + field + "]" for field in optional]
        return name + "(" + ", ".join(fields) + ")"
    if not variants:
        return [signature(fixed, [p["name"] for p in params if not p.get("required")])]
    field = variants["name"]
    common = [key for key in fixed if key != field]
    choices = variants["variants"]
    if isinstance(action, str) and action in choices:
        choices = {action: choices[action]}
    forms = []
    for k, v in choices.items():
        required = [field + "=" + repr(k)] + common + list(v.get("required", []))
        if name == "checklist" and k == "save":
            forms.append(signature(required, ["tree", "include", "checklist_id, revision"]))
        elif name == "tool_labels" and k == "save":
            forms.append(signature(required + ["{labels | path | paths}+"], ["revision"]))
        else:
            forms.append(signature(required, v.get("optional", [])))
    return forms


def option_type(param):
    kind = param.get("type") or "value"
    if kind in ("list", "array"):
        return "array of " + option_type(param.get("items") or {})
    if kind == "object" and param.get("properties"):
        required = param.get("required", [])
        fields = []
        for key, value in param["properties"].items():
            field = key + ": " + option_type(value)
            fields.append(field if key in required else "[" + field + "]")
        return "object {" + ", ".join(fields) + "}"
    choices = param.get("enum") or param.get("variants")
    return kind + (" " + "|".join(map(str, choices)) if choices else "")


_RESULT_USE = {
    "artifact_read": "Check exists and the requested range. Continue with next_offset while has_more.",
    "artifact_write": "This stored UTF-8 text regardless of filename. Check whether that is the required format. Read with artifact_read using the original layer and path.",
    "checklist": "A method offers ideas. Inspect its revision before editing it. Reading a method performs no step.",
    "cloud_status": "Check the active profile, last_run and pending count. A stored status cannot confirm current connectivity.",
    "context": "Match reads a saved ranking. For a source page, pass next_offset as offset with the same source.",
    "decompose_status": "The status and products describe recorded tasks. Check the current callable list. Use means for a missing tool.",
    "knowledge_read": "Check path and chars against the requested document. The text is a saved account, possibly outdated.",
    "knowledge_search": "Check the matched paths. Use knowledge_read on a selected document. Workspace files are outside this search.",
    "knowledge_write": "Check the saved revision. If the index failed, use knowledge_read to establish what was saved before retrying.",
    "nodes_acquire": "Use the returned lease token and epoch for this assignment. Check the holder before retrying a conflict.",
    "nodes_backups": "Check project and snapshot time. A backup record alone cannot establish that restoration succeeded.",
    "nodes_heartbeat": "Check the node ID and load. This updates the heartbeat record only.",
    "nodes_migrations": "Check the project and migration outcome. Use nodes_project_node for the current assignment.",
    "nodes_project_node": "Check assignment and lease state. A released assignment no longer grants a lease.",
    "nodes_register": "Check the registered node ID. Use nodes_view to inspect heartbeat health.",
    "nodes_view": "Check heartbeat health, load and project assignment separately.",
    "project_tool": "Check exists, definition and revision with show. Saving a definition never runs its command.",
    "session_recall": "User messages and delivered replies in order. Internal tool calls are excluded.",
    "ticket_close": "Successful closure ends the entire ticket. Use Done for an ordinary answer or a child return.",
    "ticket_note": "Check ticket, note and history_count. This appends history only.",
    "ticket_read_doc": "Check result.exists and result.truncated. Use artifact_read for a range in the same ticket.",
    "ticket_split": "Check the parent for created child ticket IDs before retrying. Child tickets do not return Todo answers.",
    "ticket_status": "Check the ticket state, children and role states separately. A role state alone cannot confirm delivery.",
    "timer_create": "Use timer_list with the returned ID to check the schedule. A saved schedule does not confirm execution.",
    "timer_delete": "Verify removal with timer_list in the same scope. This operation also removes the timer's run history.",
    "timer_list": "Check status and next_at within this timer scope. An empty list says nothing about other scopes.",
    "timer_pause": "Check the timer's status with timer_list using the same ID.",
    "timer_resume": "Check the status and next_at with timer_list using the same ID.",
    "tool_labels": "Check the current signature and route revision. Evaluations record a judgment without modifying the tool.",
}


def manual(spec):
    name = spec["name"]
    lines = [name.upper() + "(1)", "NAME", "    " + name, "SYNOPSIS"]
    if name != "todo":
        lines.append("    Put the operation name and its arguments object in todo.tools.")
    lines.extend("    " + line for line in synopsis(spec))
    if name in ("todo", "means"):
        lines.extend(["EXAMPLE", "    Assign work that needs a missing capability in the same Todo", "    " + MEANS_EXAMPLE])
    lines.extend(["DESCRIPTION", "    " + (spec.get("desc") or "No description supplied by the registration."), "OPTIONS"])
    if not spec.get("params"):
        lines.append("    No arguments. Pass an empty object.")
    for param in spec.get("params", []):
        desc = param.get("desc") or ("Select one form from SYNOPSIS." if param.get("variants") else "")
        lines.append(("    " + param["name"] + " (" + option_type(param) + ") " + desc).rstrip())
    lines.append("EXIT STATUS")
    if name == "repo_read":
        lines.append("    Inspect ok, code, out and err. A search with matched=false and code 1 found no matches.")
    elif name == "shell" or spec.get("module") == "project_command":
        lines.append("    Check code, out and err. Zero indicates process success. A launch failure has no process output.")
    elif name == "memory":
        lines.append("    number identifies the practice. view and part locate the text within its model input or output. "
                     "A recorded request shows what was requested. Look for a returned observation to see what happened. "
                     "Read more with archive using the same number, view and part and a character offset.")
    elif name == "archive":
        lines.append("    For one archived result use number and result. Add keyword for a literal match. "
                     "Use next_match_offset with the same keyword to find another occurrence, or next_offset without keyword to keep reading.")
    elif name == "means":
        lines.append("    Put the work to complete in todo.input. The recipient can use a match in a further Todo and return the requested result. Only its Done text goes back to the caller.")
    elif name == "todo":
        lines.append(_format.HANDOFF)
    elif name == "done":
        lines.append("    Place done alone in todo.tools with no outer input or siblings. Done returns immediately. Root output goes to the user. A child returns to its caller and, with deliver=true, to the user as well.")
    else:
        lines.append("    " + _RESULT_USE.get(name, "Check the receipt for this invocation. A missing status leaves the outcome unconfirmed."))
    lines.extend(["DIAGNOSTICS",
                  "    Rejected calls did not run. For a failed operation, check its error and any partial effects before retrying."])
    if spec.get("result_reader"):
        lines.extend(["SEE ALSO", "    " + spec["result_reader"] + "(1)"])
    return "\n".join(lines)


def tool_matches(ctx, query, matches, info):
    lines = ["[Means · tool search] These tools are now available. This search ran none of them.",
             "If the goal requires action, which tool can do it? A missing match does not establish inability. Consider other available tools or a script via shell when available. "
             "To execute, submit a Todo with the chosen operation and arguments in tools. Give its recipient the goal, context and requested return in input."]
    if info.get("method") == "Cosine similarity":
        lines.append("Each tool gets its closest match across its definition and active labels. " + SCORE_GUIDE)
    else:
        lines.append("Exact name match. Check whether the operation fits your purpose.")
    ranked = {hit["candidate"]: hit for hit in info["matches"]}
    for tool in matches:
        name = tool["name"]
        hit = ranked.get(name)
        if hit is None:
            lines.append(f"Also available for inspecting the command definition: {name}.")
            lines.extend(call_guide(tool))
            continue
        score = "" if "cosine" in hit else " · exact ID"
        route = f" via {encode(ctx, hit['matched_label'])}" if "matched_label" in hit else ""
        lines.append(f"Rank {hit['rank']}{score} · {name}{route} — {tool.get('desc', '')}".rstrip(" —"))
        lines.extend(call_guide(tool))
    scores = tool_scores(ranked[t["name"]] for t in matches if t["name"] in ranked)
    if scores:
        lines.extend(["[Cosine scores by rank]", scores])
    if info.get("label_error"):
        lines.append(info["label_error"])
    if info.get("next"):
        lines.append("Inspect another rank in todo.tools with " + encode(ctx, info["next"]))
    elif info.get("read"):
        lines.append(info["read"])
    if info.get("source"):
        lines.append("Search record: " + info["source"])
    return "\n".join(lines)


def result_guidance(operation, value):
    if isinstance(value, str) and not operation.startswith("means."):
        return "This operation returned plain text without a separate status. Check the text against the requested outcome."
    if not isinstance(value, dict):
        return ""
    if operation == "archive":
        if value.get("matched") is False:
            return ""
        options = []
        if value.get("next_match_offset") is not None:
            options.append("For the next occurrence, keep keyword and set offset to next_match_offset.")
        if value.get("next_offset") is not None:
            options.append("To continue reading, keep the same source, omit keyword and set offset to next_offset.")
        if value.get("offset", 0) > 0:
            options.append("Earlier text is outside this page.")
        return " ".join(options) or "Check the practice, view and source before relying on this text."
    if operation == "context.read" and value.get("next_offset") is not None:
        return "More text is available. Read the same source with offset=next_offset."
    if operation == "context.match" and value.get("next"):
        return "For another rank, put next in todo.tools. This reads the same ranking."
    if operation == "context.status":
        return "Last-call usage describes a previous request. New inputs, operation schemas and results can change the next request size."
    if operation == "checklist.open" and value.get("read_revisions"):
        return ("In a method, {X} stands for the subject you choose. Which ideas fit this task? "
                "You can assign selected steps to Todos with context and a requested return.")
    if operation == "checklist.read":
        guidance = "Would this step help with your task? Choose whether and how to apply it."
        if "{X}" in value.get("text", ""):
            guidance += " Interpret {X} as the subject you want to examine."
        if value.get("next"):
            guidance += " To read the next step, put the returned next entry in todo.tools."
        return guidance
    if operation == "knowledge_search":
        if not value.get("items"):
            return "No matching Markdown document in this search. Check the wording or search the workspace separately if relevant."
        return _RESULT_USE[operation] + (" Narrow the query for omitted results." if value.get("truncated") else "")
    if operation in ("artifact_read", "ticket_read_doc"):
        data = value["result"] if isinstance(value.get("result"), dict) else value
        if data.get("exists") is False:
            return "No file at this location. Check the layer, ticket and original relative path."
        if data.get("has_more"):
            return "Use artifact_read with the same path and layer, passing next_offset as offset."
        if data.get("truncated"):
            return "The returned content is incomplete. Check the source before claiming full coverage."
    if operation == "repo_read" and value.get("matched") is False:
        return "The search ran without a match. Check path, pattern and scope before inferring absence."
    if operation in ("shell", "repo_read") or ("out" in value and "err" in value and "code" in value):
        cut = _cut_output(value)
        if cut:
            return cut
        return "Check the observed output against the task. Exit code 0 describes process success only."
    if operation == "session_recall":
        if not value.get("matches"):
            return "No matches on this page. Omit query for the transcript. Turn numbers count user messages."
        return "Use next_start as start for the next page." if value.get("next_start") else "End of this selection."
    return _RESULT_USE.get(operation.partition(".")[0], "")


def _knowledge_result(name, data):
    if name == "knowledge_search" and isinstance(data.get("items"), list):
        return dict(data, items=[{k: v for k, v in row.items() if k not in ("snippet", "truncated")}
                                 if isinstance(row, dict) else row for row in data["items"]])
    if name == "knowledge_read" and "content" in data and data["content"] == data.get("text"):
        return {k: v for k, v in data.items() if k != "text"}
    return data


def _cut_output(value):
    counts = value.get("dropped_chars")
    lost = isinstance(counts, dict) and any(type(n) is int and n > 0 for n in counts.values())
    if lost or value.get("truncated"):
        return "The process output was cut before archiving. Missing characters cannot be read from Archive. Consider narrower ranges at the source."
    return ""


def _failure_guidance(name, spec, value):
    if value.get("failed") or value.get("applied"):
        return "Some effects may have been applied. Inspect the stored state before retrying."
    if name in ("shell", "repo_read") or (spec or {}).get("module") == "project_command":
        if value.get("killed"):
            return "Execution was interrupted. Check partial output and effects before retrying."
        if value.get("code") in ("spawn_failed", "cwd_outside", "workspace_unavailable"):
            return "Check the execution host, working directory and executable before another attempt."
        if type(value.get("code")) is int:
            return "Inspect the exit code, output and diagnostics. Check the executable's usage for rejected options and verify partial effects."
    if name in ("project_tool", "tool_labels", "checklist") and value.get("code") == "conflict":
        return "Read the current revision and compare the change before retrying."
    return "Check the diagnostic and any partial effects. Does this failure affect the requested outcome? If a retry is needed, what must change?"


def observation(ctx, item, spec, value, ok):
    name = item["name"]
    if (ok and name == "checklist" and item["arguments"].get("action") == "open"
            and isinstance(value, dict) and isinstance(value.get("text"), str)):
        return value["text"]
    if not ok and not isinstance(value, dict):
        value = dict(ok=False, error=value)
    if isinstance(value, str):
        return value
    if ok or not isinstance(value, dict):
        if isinstance(value, dict) and name in ("knowledge_search", "knowledge_read"):
            value = _knowledge_result(name, value)
        return encode(ctx, value)
    error = value.get("error") or value.get("code") or "Operation failed. Inspect the receipt for partial effects."
    repeated = isinstance(error, str) and any(isinstance(value.get(k), str) and value[k].strip().endswith(error)
                                              for k in ("err", "out"))
    lines = [f"{name}: " + ("see process output below" if repeated else str(error)),
             _failure_guidance(name, spec, value)]
    if (name in ("shell", "repo_read") or (spec or {}).get("module") == "project_command") and _cut_output(value):
        lines.append(_cut_output(value))
    if spec:
        lines.extend("Usage: " + form for form in synopsis(spec, item["arguments"].get("action")))
        lines.append("Manual lookup entry for the tools array " + encode(ctx, dict(
            name="means", arguments=dict(collection="manual", query=name))))
    details = {k: v for k, v in value.items() if k != "error"}
    if details:
        lines.append("Receipt\n" + encode(ctx, details))
    return "\n".join(lines)


def record(ctx, turn, messages, schemas, response_format=None):
    request = dict(messages=messages, tools=schemas)
    if response_format:
        request["response_format"] = response_format
    turn["input_ref"] = window.archive(ctx, encode(ctx, request))


def entries(rec, *, include_waiting=False, number=None):
    turns = rec.get("practices", [])
    if type(number) is int and hasattr(turns, "get"):
        turn = turns.get(number)
        turns = [turn, turns.get(turn["request"])] if turn and turn.get("request", number) != number else [turn]
        turns = filter(None, turns)
    return {t["practice_id"]: t for t in turns
            if t.get("input_ref") and t.get("status") != "doing"
            and ("dispatch" not in t or "returned" in t["dispatch"]
                 or (include_waiting and t.get("status") == "waiting"))}


def material(ctx, turn):
    prompt = window.resolve(ctx, turn["input_ref"])
    original = window.call(ctx, "codec.json_decode", text=prompt)["value"]
    output = [{k: m[k] for k in ("role", "content", "tool_calls", "name", "tool_call_id") if k in m}
              for m in turn["messages"]]
    if turn.get("exchange_ref"):
        output = window.call(ctx, "codec.json_decode", text=window.resolve(ctx, turn["exchange_ref"]))["value"]
    elif turn.get("dispatch", {}).get("result"):
        ref = turn["dispatch"]["result"]
        output.append(dict(role="tool", name=turn["tool"], tool_call_id=turn["dispatch"].get("invocation"),
                           content=window.resolve(ctx, ref)))
    if turn.get("dispatch", {}).get("returned"):
        for receipt in turn["dispatch"].get("returns", []):
            output.append(dict(role="tool", name="done", content=window.resolve(ctx, receipt["ref"]),
                               tool_call_id=receipt["invocation"]))
    return dict(number=turn["practice_id"], node=turn["id"], status=turn["status"],
                output=output, error=turn.get("error", ""), input=original)


def render(ctx, rec, turn, view, include_schemas=False):
    if view != "input":
        row = material(ctx, turn)
        if include_schemas:
            key = (turn.get("receipt") or {}).get("source")
            if key and key in rec["sources"] and row["output"] and row["output"][-1]["role"] == "tool":
                row["output"][-1]["content"] = window.resolve(ctx, rec["sources"][key])
        elif view == "exchange" and "window" in turn:
            row["input"]["messages"] = [m for m in row["input"]["messages"] if m["role"] == "user"]
        return transcript(ctx, row, include_schemas, view)
    number = turn["practice_id"]
    sources = rec.get("sources", {})
    kind = turn.get("input_kind")
    keys = (sources.by_message.get(str(number), []) if hasattr(sources, "by_message") else
            [k for k in sources if k.startswith("message/") and k.endswith(f"/{number}")])
    if not keys and f"input/{number}" in sources:
        keys = [f"input/{number}"]
        if kind == "child" and f"evidence/{number}" in sources:
            keys.append(f"evidence/{number}")
    if not keys or not all(k in sources for k in keys):
        return transcript(ctx, material(ctx, turn), view=view)
    return "\n".join(window.resolve(ctx, sources[k]) for k in keys)


def transcript(ctx, row, include_schemas=False, view="exchange"):
    lines = [f"Practice {row['number']} ({row['node']}, {row['status']})"]
    if row["error"] and view != "input":
        lines.append(str(row["error"]))
    for heading, messages in (("Input", row["input"]["messages"]), ("Output", row["output"])):
        if view != "exchange" and view != heading.lower():
            continue
        lines.append(heading)
        for message in messages:
            if view == "input" and message.get("role") == "system":
                continue
            identity = {k: message[k] for k in ("role", "name", "tool_call_id") if k in message}
            lines.append(encode(ctx, identity))
            if message.get("tool_calls"):
                lines.append(encode(ctx, {"tool_calls": message["tool_calls"]}))
            content = message.get("content")
            if not content:
                continue
            if message.get("role") == "tool" and isinstance(content, str):
                obj = ctx.api.call("codec.json_decode", dict(text=content), caller=None).get("value")
                if isinstance(obj, dict) and isinstance(obj.get("out"), str):
                    lines.append(encode(ctx, {k: v for k, v in obj.items() if k != "out"}))
                    content = obj["out"]
            lines.append(content if isinstance(content, str) else encode(ctx, content))
    if include_schemas and view == "exchange":
        lines.extend(["Tool definitions saved for this practice before provider formatting. "
                      "Availability may have changed.", encode(ctx, row["input"].get("response_format") or row["input"]["tools"])])
    return "\n".join(lines)


def passages(text):
    start = 0
    while start < len(text):
        end = min(start + 1800, len(text))
        if end < len(text):
            boundary = text.rfind("\n", start + 900, end)
            if boundary >= 0:
                end = boundary + 1
        yield start, text[start:end]
        if end == len(text):
            break
        start = end - 96


def memory_documents(ctx, rec, turns, view, filters):
    docs = {}
    for turn in turns:
        number = turn["practice_id"]
        if not turn.get("input_ref") or turn.get("status") == "doing":
            continue
        if number >= filters.get("before", number + 1):
            continue
        tool = filters.get("tool")
        if tool and tool != turn.get("tool") and tool not in turn.get("executed", []):
            continue
        for side, parts in window.experience(ctx, rec["id"], turn).items():
            if view not in (side, "exchange"):
                continue
            for part, text in parts.items():
                for offset, fragment, clean in content.evidence(turn, side, part, text, passages):
                    origin = dict(number=number, view=side, part=part, offset=offset,
                                  limit=len(fragment), chars=len(text), status=turn["status"],
                                  operation=turn.get("operation", ""))
                    key = f"practice/{number}/{side}/{part}/{offset}"
                    docs[key] = dict(text=clean, original=fragment, origin=origin)
    return docs


async def sync_memory(ctx, rec, db, cache):
    log = rec["practices"].log
    cursor = db.cursor()
    changes = log.changes("practice", cursor)
    cache.update(revision=log.revision, changed=len(changes))
    docs = memory_documents(ctx, rec, changes.values(), "exchange", {})
    keys = await index_documents(ctx, db, {k: v["text"] for k, v in docs.items()}, cache)
    if cursor == log.revision:
        return
    rows = []
    for key, doc in docs.items():
        origin = doc["origin"]
        owner = origin["number"]
        turn = changes[str(owner)]
        operations = [turn.get("tool"), *turn.get("executed", [])]
        rows.append((key, owner, keys[key], origin["view"], True, operations, origin))
    db.update({}, expected=cursor, revision=log.revision, owners=list(map(int, changes)), passages=rows)


async def search_memory(ctx, rec, args, view, trace):
    scope = [rec["project"], rec["ticket"], rec["id"]]
    query = args["query"]
    turns = rec.get("practices")
    if not hasattr(turns, "log"):
        docs = memory_documents(ctx, rec, turns, view, args)
        await ranked(ctx, query, docs, scope, trace)
        for row in trace["ranking"]:
            row["text"] = docs[row["candidate"]]["original"]
        return
    trace.update(population=0, selected=[], method="Cosine similarity", ranking=[])
    try:
        if not settings(ctx):
            raise graph.Gap("No local embedding model configured.")
        (target,), index = await vector_queries(ctx, query, scope, trace, turns.log.uid)
        trace["journal"] = dict(id=turns.log.uid, revision=turns.log.revision)
        with index as db:
            await sync_memory(ctx, rec, db, trace["cache"])
            count, hits = db.ranking(target, view, args, query.strip(), turns.log.revision)
        trace.update(passages=count, population=len(hits), selected=[row[0] for row in hits[:3]])
        for i, (key, score, origin) in enumerate(hits, 1):
            row = dict(candidate=key, rank=i, **origin)
            if score is None:
                trace.update(method="Exact ID", population=count)
                trace.pop("passages", None)
                row["exact"] = True
            else:
                row.update(vector_rank=i, cosine=round(score, 6))
            trace["ranking"].append(row)
    except Exception as exc:
        trace["vector_error"] = str(exc) or type(exc).__name__


def read_passage(raw, args):
    start = window.number(args, "offset", 0, 0)
    limit = window.number(args, "limit", 1000, 1)
    if start > len(raw):
        raise ValueError(f"Offset exceeds {len(raw)} saved characters.")
    offset = start
    page = dict(chars=len(raw))
    if "keyword" in args:
        term = args["keyword"]
        if not isinstance(term, str) or not term:
            raise ValueError("Use a nonempty literal keyword, or omit keyword to read a range.")
        match = raw.find(term, start)
        page.update(keyword=term, searched_from=start, matched=match >= 0)
        if match < 0:
            return dict(page, text="", offset=start, next_offset=None, next_match_offset=None,
                        observation="No exact case-sensitive match in the saved text from this offset. "
                                    "Try different wording or read a range without keyword.")
        offset = max(start, match - max(0, limit - len(term)) // 2)
        following = raw.find(term, match + 1)
        page.update(match_offset=match, next_match_offset=following if following >= 0 else None)
    end = min(len(raw), offset + limit)
    return dict(page, text=raw[offset:end], offset=offset, next_offset=end if end < len(raw) else None)


async def lookup(ctx, rec, args, session, invocation):
    args = dict(args)
    view = args.pop("view", "exchange")
    if view not in ("exchange", "input", "output"):
        raise graph.Gap("Choose view=input, output or exchange.")
    extra = sorted(set(args) - {"query", "before", "tool"})
    if extra:
        raise graph.Gap("memory does not accept " + ", ".join(extra)
                        + ". Use archive(number=...) to read a source by keyword or range.")
    if not isinstance(args.get("query"), str) or not args["query"].strip():
        raise graph.Gap("Supply the text to recall in memory(query=...).")
    if "before" in args and (type(args["before"]) is not int or args["before"] < 1):
        raise graph.Gap("before must be a positive practice number, excluded from the search.")
    if "tool" in args and (not isinstance(args["tool"], str) or not args["tool"].strip()):
        raise graph.Gap("tool must be an exact nonempty tool name.")
    trace = dict(query=args["query"], collection="practices",
                 filters=dict(view=view, **{k: args[k] for k in ("before", "tool") if k in args}))
    await search_memory(ctx, rec, args, view, trace)
    info = labels.record_search(ctx, session, trace, session.get("search_id", session["practice_id"]), invocation)
    info["filters"] = trace["filters"]
    if not trace["population"] and not trace.get("vector_error"):
        info["observation"] = "No eligible model inputs or outputs for this view and filters in this ticket."
    return info


def read_archive(ctx, rec, args):
    args = dict(args)
    view = args.pop("view", "input" if "result" in args else "exchange")
    if view not in ("exchange", "input", "output"):
        raise graph.Gap("Choose view=input, output or exchange.")
    if "result" in args and view != "input":
        raise graph.Gap("A result belongs to the saved input. Use view=input or omit view.")
    if set(args) - {"number", "part", "offset", "limit", "result", "keyword"}:
        raise graph.Gap("Use archive(number=...) for saved text or memory(query=...) to recall passages.")
    key = args.get("number")
    if type(key) is not int or key < 1:
        raise graph.Gap(_format.ARCHIVE_REFERENCE_ERROR)
    if "part" in args:
        part = args["part"]
        if "result" in args or view == "exchange" or not isinstance(part, str) or not part:
            raise graph.Gap("Use a Memory part with its exact input or output view. Omit result.")
        turn = entries(rec, include_waiting=True, number=key).get(key)
        if not turn:
            raise graph.Gap(f"No model exchange for practice {key} in this ticket.")
        fields = window.experience(ctx, rec["id"], turn)[view]
        if part not in fields:
            raise graph.Gap(f"Unknown {view} part. Available parts: {list(fields)}.")
        return dict(number=key, view=view, part=part, **read_passage(fields[part], args))
    items = entries(rec, include_waiting=view == "input", number=key)
    active = rec.get("in_flight") or {}
    if view == "input" and type(key) is int and active.get("practice_id") == key and active.get("input_ref"):
        items[key] = active
    if type(key) is int and key not in items:
        if any(frame.get("owner") == key for frame in rec.get("stack", [])):
            raise graph.Gap(f"Practice {key} is waiting for a return. Its result is unavailable. "
                            f"Read the original task with archive(number={key}, view='input').")
        raise graph.Gap(f"No completed record {key} in this ticket. Read a completed number or search past records.")
    operation = items[key]
    request = operation.get("request", key)
    if view == "input":
        key = request
        if key not in items:
            raise graph.Gap(f"Input practice {key} has not completed yet.")
    origin = dict(number=key, request=request, previous_in_frame=items[key].get("previous_in_frame"), view=view)
    try:
        if "result" in args:
            slot = window.number(args, "result", 0, 1)
            sources = items[key].get("result_sources", [])
            if slot > len(sources):
                raise ValueError(f"Practice {key} has {len(sources)} indexed tool results. "
                                 "Choose an existing result or omit result to read the saved input.")
            entry = rec["sources"].get(sources[slot-1])
            if not entry:
                raise ValueError(f"Archived result {slot} is unavailable. Read practice {key} with view=input.")
            raw = window.resolve(ctx, entry)
            origin["result"] = slot
        else:
            raw = render(ctx, rec, items[key], view, include_schemas=True)
        return dict(origin, **read_passage(raw, args))
    except ValueError as exc:
        raise graph.Gap(str(exc)) from exc
