"""Maintain reusable questions and prepare trees only on explicit recall."""
from . import _execute as execution
from . import _graph as graph
from ._pure import check_library_text

MODULE = "agent/todos"
BANK = "label-tree.yaml"
JOURNAL = "label-events"


def register(ctx):
    ctx.api.register("todos.observe", record, "Append a passive history entry without selecting questions.",
                     module="todos", internal=True)
    if not ctx.tools.has("rag"):
        ctx.tools.register("rag",
            "Manage my question bank. Recall Q(x) as self-inquiry Todos. I choose x and may select branches. "
            "Open and list only inspect the bank.",
            [dict(name="action", type="string", required=True, desc="list, open, recall, save, move, remove or history."),
             dict(name="x", type="string", desc="Subject of recall. It can itself be a question, answer, judgment or tool."),
             dict(name="paths", type="list", items={"type": "array", "items": {"type": "string"}},
                  desc="For recall, several exact label paths instead of path."),
             dict(name="question_id", type="string", desc="Existing ID for revision or removal. Omit to add."),
             dict(name="path", type="list", items=dict(type="string"),
                  desc="Recall all trees at this exact path. Omit both path and paths to recall the current Q. "
                       "For save use an exact path. For open, move or history use a prefix. Open [] for root labels."),
             dict(name="initial", type="boolean",
                  desc="For save, include this tree in Q or exclude it. Omit to keep membership. New trees default to outside Q."),
             dict(name="destination", type="list", items=dict(type="string"), desc="New prefix for move."),
             dict(name="question", type="string", desc="Root question. Use {X} anywhere in a question or descendant for the supplied subject."),
             dict(name="tree", type="list", items=tree_schema(),
                  desc="Save all descendants together. Give each an id, question and optional parent id. "
                       "Omit parent for direct children. Omit tree to keep it on revision, [] to clear it."),
             dict(name="source_ticket", type="string", desc="Optional prior ticket for history."),
             dict(name="event_id", type="string",
                  desc="For history, omit for a compact index or supply one returned event_id for its full record.")],
            operate, module="todos", builtin=True)


def call(ctx, route, **args):
    return ctx.api.call(route, args, caller=None)


def read(ctx, path):
    result = call(ctx, "store.read", module=MODULE, path=path)
    if result.get("bad") or result.get("ok") is False:
        raise ValueError("Cannot read " + path)
    return result.get("value")


def prefix(value):
    if not isinstance(value, list) or not all(isinstance(s, str) and s.strip() for s in value):
        raise ValueError("Supply a list of nonblank labels.")
    return [s.strip() for s in value]


def tree_schema():
    return dict(type="object", required=["id", "question"],
                properties={key: dict(type="string") for key in ("id", "parent", "question")})


def ordered_tree(items):
    if not isinstance(items, list):
        raise ValueError("Supply a list of Todo nodes.")
    children, keys = {}, set()
    for index, item in enumerate(items):
        if not isinstance(item, dict) or set(item) - {"id", "parent", "question"}:
            raise ValueError("Use id, question and optionally parent for each Todo.")
        key, question, parent = item.get("id"), item.get("question"), item.get("parent", "")
        if (not all(isinstance(v, str) and v.strip() for v in (key, question))
                or not isinstance(parent, str) or key in keys):
            raise ValueError("Supply a unique nonblank id and question, and a string parent.")
        check_library_text(f"tree[{index}].question", question)
        keys.add(key)
        children.setdefault(parent, []).append(dict(id=key, parent=parent, question=question))
    ordered = list(children.get("", []))
    for item in ordered:
        ordered.extend(children.get(item["id"], []))
    if len(ordered) != len(items):
        raise ValueError("Check missing parents and cycles. Every Todo must descend from the root.")
    return ordered


def save(ctx, rows, item, ticket):
    path = prefix(item.get("path"))
    question = item.get("question")
    if not path or not isinstance(question, str) or not question.strip():
        raise ValueError("Supply a nonempty path and a nonblank question.")
    question = question.strip()
    check_library_text("path", path)
    check_library_text("question", question)
    key = item.get("question_id")
    if key and key not in rows:
        raise ValueError("Unknown question_id. Use list to read the current IDs.")
    if not key:
        key = call(ctx, "codec.digest", text=execution.encode(ctx, [path, question]))["hex"][:16]
        if key in rows:
            if rows[key]["path"] == path and rows[key]["question"] == question:
                if "tree" in item and ordered_tree(item["tree"]) != rows[key].get("tree", []):
                    raise ValueError("Use the existing question_id to replace its Todo tree.")
                return key
            raise ValueError("Use question_id to revise the existing entry " + key)
    tree = ordered_tree(item.get("tree", rows.get(key, {}).get("tree", [])))
    rows[key] = dict(path=path, question=question, ticket=ticket, tree=tree)
    return key


def supplied_questions(ctx, selected):
    records = (read(ctx, "questions.yaml") or {}).get("questions", [])
    bank = graph.questions(row for row in records if row.get("id") in selected)
    if len(set(selected)) != len(selected):
        raise ValueError("Supply distinct initial question IDs.")
    supplied = {}
    for key in selected:
        if key not in bank:
            raise ValueError("Missing initial question " + key)
        seed = bank[key]
        path = prefix(seed.get("path", [key]))
        if not path:
            raise ValueError("Supply a nonempty label path for " + key)
        check_library_text("path", path)
        check_library_text("question", seed["ask"])
        supplied[key] = dict(path=path, question=seed["ask"], tree=ordered_tree(seed.get("tree", [])))
    return supplied


def starting_questions(ctx, selected):
    """Install the supplied roots once. Later edits and removals belong to the live bank."""
    old = read(ctx, BANK)
    while "initial" not in (old or {}):
        rows = supplied_questions(ctx, selected)
        rows.update((old or {}).get("questions", {}))
        snapshot = dict(old or {}, questions=rows, initial=list(selected))
        hits = prepare(ctx, rows, selected)
        result = call(ctx, "store.cas", module=MODULE, path=BANK, expected=old, value=snapshot)
        if result.get("ok"):
            return hits
        if not result.get("conflict"):
            raise ValueError("Cannot initialize the question bank. Check " + BANK)
        old = result["current"]
    return prepare(ctx, old["questions"], initial_ids(old))


def initial_ids(snapshot):
    ids = snapshot.get("initial", [])
    rows = snapshot.get("questions", {})
    if (not isinstance(ids, list) or any(not isinstance(k, str) or k not in rows for k in ids)
            or len(set(ids)) != len(ids)):
        raise ValueError("Each initial ID must name a distinct question in " + BANK)
    return list(ids)


def commit(ctx, old, rows, initial):
    value = dict(old or {}, questions=rows)
    if "initial" in value or initial:
        value["initial"] = initial
    result = call(ctx, "store.cas", module=MODULE, path=BANK, expected=old, value=value)
    if not result.get("ok"):
        raise ValueError("The tree changed or the write failed. Read it again before revising.")


def branch(rows, path):
    children, leaves = [], {}
    for key, row in rows.items():
        if row["path"][:len(path)] != path:
            continue
        if row["path"] == path:
            leaves[key] = row["question"]
        else:
            child = row["path"][len(path)]
            if child not in children:
                children.append(child)
    return children, leaves


def history(ctx, path, ticket, event_id=None):
    entries = []
    paths = call(ctx, "store.glob", module=MODULE, root=".", pattern=JOURNAL + "-*.jsonl")
    for filename in paths["items"]:
        data = call(ctx, "store.read_text", module=MODULE, path=filename).get("value") or ""
        for number, line in enumerate(data.splitlines(), 1):
            key = filename[len(JOURNAL) + 1:-6] + "/" + str(number)
            if event_id and event_id != key:
                continue
            row = call(ctx, "codec.json_decode", text=line).get("value") or {}
            if ticket and ticket != row.get("ticket"):
                continue
            routes = row.get("requested_paths", [h["path"] for h in row.get("hits", [])])
            if path and not any(route[:len(path)] == path for route in routes):
                continue
            if event_id:
                return [dict(row, event_id=key)]
            entries.append(dict(event_id=key, ticket=row.get("ticket"), role=row.get("role"),
                                tool=row.get("tool"), paths=routes,
                                error=row.get("error")))
    return entries


def operate(ctx, args, session=None):
    try:
        old = read(ctx, BANK)
        rows = dict((old or {}).get("questions", {}))
        initial = initial_ids(old or {})
        action = args.get("action")
        path = prefix(args.get("path", []))
        if action == "list":
            return dict(ok=True, questions=rows, initial=initial)
        if action == "open":
            children, leaves = branch(rows, path)
            return dict(ok=True, labels=children, questions=leaves,
                        trees={k: rows[k].get("tree", []) for k in leaves})
        if action == "recall":
            return recall(ctx, rows, args, session or {}, initial)
        if action == "history":
            records = history(ctx, path, args.get("source_ticket"), args.get("event_id"))
            if args.get("event_id") and not records:
                return dict(ok=False, code="missing_event", error="Read history for the available event IDs.")
            return dict(ok=True, observations=records)
        if action == "save":
            keys = [save(ctx, rows, args, (session or {}).get("ticket"))]
            if "initial" in args:
                if type(args["initial"]) is not bool:
                    raise ValueError("Supply true or false for initial.")
                if args["initial"] and keys[0] not in initial:
                    initial.append(keys[0])
                elif not args["initial"] and keys[0] in initial:
                    initial.remove(keys[0])
        elif action == "move":
            dest = prefix(args.get("destination"))
            check_library_text("destination", dest)
            keys = [k for k, v in rows.items() if v["path"][:len(path)] == path]
            if not keys or not path or not dest:
                raise ValueError("Supply an existing branch and a nonempty destination prefix.")
            for key in keys:
                rows[key] = dict(rows[key], path=dest + rows[key]["path"][len(path):])
        elif action == "remove" and args.get("question_id") in rows:
            keys = [args["question_id"]]
            del rows[keys[0]]
            if keys[0] in initial:
                initial.remove(keys[0])
        else:
            raise ValueError("Use list, open, recall, history, save, move or remove.")
        commit(ctx, old, rows, initial)
        return dict(ok=True, ids=keys)
    except ValueError as exc:
        return dict(ok=False, code="label_tree", error=str(exc))


def selection(rows, args, initial):
    if "path" not in args and "paths" not in args:
        if not initial:
            raise ValueError("Q is empty. Choose a path or save a question with initial=true.")
        return initial
    if "path" in args and "paths" in args:
        raise ValueError("Choose one path or a list of paths.")
    paths = args["paths"] if "paths" in args else [args["path"]]
    if not isinstance(paths, list) or not paths:
        raise ValueError("Supply one or more exact label paths.")
    selected = []
    for path in dict.fromkeys(tuple(prefix(path)) for path in paths):
        _, leaves = branch(rows, list(path))
        if not leaves:
            raise ValueError("No questions at " + str(list(path)) + ". Use open to inspect the branch. Nothing scheduled.")
        selected.extend(leaves)
    return selected


def prepare(ctx, rows, selected):
    hits = []
    for key in selected:
        question = rows[key].get("question")
        if not isinstance(question, str) or not question.strip():
            raise ValueError(f"Repair the empty root question {key}. Nothing scheduled.")
        tree = ordered_tree(rows[key].get("tree", []))
        revision = call(ctx, "codec.digest", text=execution.encode(ctx, [question, tree]))["hex"]
        hits.append(dict(id=key, path=rows[key]["path"], question=question, tree=tree, revision=revision))
    return hits


def recall(ctx, rows, args, session, initial):
    request = session.get("tool_request")
    if not request or not session.get("attempt") or session.get("format_tool") != "rag":
        raise ValueError("Recall requires an active Tool Todo. Use open to inspect a path.")
    x = args.get("x")
    if not isinstance(x, str):
        raise ValueError("Supply the subject as x. No question trees were scheduled.")
    hits = prepare(ctx, rows, selection(rows, args, initial))
    batch = dict(request=request, attempt=session["attempt"], x=x, hits=hits)
    return dict(ok=True, prepared=[hit["id"] for hit in hits],
                nodes=sum(1 + len(hit["tree"]) for hit in hits),
                session_patch=dict(rag_recall=batch))


async def record(ctx, payload):
    event = dict(payload["event"])
    try:
        session = str(event.get("session") or event.get("ticket") or "unbound")
        key = call(ctx, "codec.digest", text=session)["hex"][:16]
        row = dict(event, decisions=[], hits=[], error="")
        if event.get("tool") == "rag":
            raw = event.get("arguments")
            args = call(ctx, "codec.json_decode", text=raw).get("value") if isinstance(raw, str) else raw
            if isinstance(args, dict) and args.get("action") == "recall":
                paths = args.get("paths", [args.get("path")])
                if isinstance(paths, list):
                    row["requested_paths"] = [p for p in paths if isinstance(p, list)]
        effect = dict(kind="append_text", module=MODULE, path=JOURNAL + "-" + key + ".jsonl",
                      text=execution.encode(ctx, row) + "\n")
        applied = ctx.runtime.apply(dict(effect=[effect])).get("applied") or []
        if not applied or applied[0].get("ok") is False:
            raise ValueError("The journal append did not complete.")
    except Exception as exc:
        return dict(error="Observation write failed: " + str(exc))
    return dict(error="")
