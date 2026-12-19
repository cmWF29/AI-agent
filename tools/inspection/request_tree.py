"""Generate a standalone browser of direct-ticket requests captured during offline execution."""
import argparse
import asyncio
import hashlib
import json
from pathlib import Path

from request_replay import Ticket, load_store
from ai_new.modules.agent.todos.private import _label_tree, _recall


HERE = Path(__file__).resolve().parent


def todo(text, *tools):
    return dict(name="todo", args=dict(input=text, tools=list(tools)))


def call(tool, /, **args):
    entry = dict(name=tool, arguments=args)
    if tool == "done":
        return dict(name="todo", args=dict(tools=[entry]))
    return todo("Inspect the result of " + tool, entry)


def search(query, collection="tools"):
    return call("means", collection=collection, query=query)


def trace(group, title, *steps, **options):
    return dict(group=group, title=title, steps=steps, **options)


def paths(key):
    child = todo("B")
    memory = call("memory", query="C")
    done = call("done", input="A")
    back = call("done", input="B′")
    inner = call("done", input="C′")
    shell = call("shell", argv=["X"])
    batch = dict(calls=[child, todo("C")])
    recursive = "Call stack"
    yield trace(recursive, "Two siblings return in order", batch, back, inner, done)
    yield trace(recursive, "B assigns work before C runs", batch, todo("D"), call("done", input="D′"), back, inner, done)
    yield trace(recursive, "Sibling batches share no input", batch, back, inner, batch, back, inner, done)
    yield trace(recursive, "Child delivers to both destinations", child, call("done", input="B′", deliver=True), done)
    yield trace(recursive, "Todo → Memory → return twice", child, memory, inner, back, done)
    yield trace(recursive, "Multiple ordered tools", todo("B", *shell["args"]["tools"], *memory["args"]["tools"]), back, done)
    yield trace(recursive, "Ten child calls and returns",
                *(todo(str(i)) for i in range(1, 11)), *(call("done", input=str(i)) for i in range(10, -1, -1)))
    yield trace(recursive, "Root delivery", done)
    yield trace(recursive, "New input during Done", dict(done, incoming="A2"), done)
    yield trace(recursive, "New input during child", child, dict(back, incoming="A2"), done, done)
    yield trace("Todo", "Reject nested parameter", todo("B", dict(name="todo", arguments=child["args"])), done)
    yield trace("Todo", "Reject malformed second sibling", dict(calls=[shell, todo("")]), done)
    yield trace("Todo", "Both siblings match the same Note", dict(calls=[todo(key), todo(key)]), batch, back, inner, done)
    yield trace("Todo", "Note reviewed and proposal kept", todo(key), todo(key), back, done)
    yield trace("Todo", "Repeated match after resumption", todo(key), child, back, todo(key), child, back, done)
    yield trace("Todo", "Note followed by immediate return", todo(key), done)
    for view in ("input", "output", "exchange"):
        yield trace("Memory", view, shell, back, call("memory", number=1, view=view, offset=0, limit=60))
    yield trace("Memory", "Waiting caller · input", child, call("memory", number=1, view="input"))
    yield trace("Memory", "Waiting caller · output", child, call("memory", number=1, view="output"))
    yield trace("Memory", "Missing record", call("memory", number=99))
    yield trace("Memory", "Query and number together", call("memory", number=1, query="X"))
    yield trace("Memory", "Search after Shell", shell, shell, back, memory, memory, inner, done, ranking=["C"])
    yield trace("Memory", "Query with filter", shell, back, call("memory", query="C", before=2, tool="shell"))
    yield trace("Memory", "History eviction → read #1", *[step for x in "BCDEF" for step in (child, call("done", input=x * 3500))],
                call("memory", number=1, view="input"), capacity=4096)
    yield trace("Memory", "Large tool return", dict(shell, receipt=dict(ok=True, stdout="Z" * 16000)))
    yield trace("Memory", "Large first input", shell, input="X" * 18000, capacity=4096)
    yield trace("Means", "Full catalog", search("*"))
    yield trace("Means", "Tool ranking", search("Q"), search("Q"), ranking=["Q", "context"])
    yield trace("Means", "Embedding unavailable", search("Q"), ranking=["Q"], vector_error=True)
    yield trace("Means", "Checklist lookup", search(key, "checklists"))
    yield trace("Means", "Checklist ranking", search("Q", "checklists"), search("Q", "checklists"), ranking=["Q", key])
    yield trace("Means", "Unknown manual", search("X", "manual"))
    yield trace("Means", "New project tool → call", search("project_tool"),
                call("project_tool", action="save", name="x", description="X", argv=["X"]), search("x"), call("x"))
    yield trace("Means", "Tool failure", dict(shell, receipt=dict(ok=False, error="⟨error⟩", code="X")))
    yield trace("Means", "Host unavailable", dict(shell, unavailable=True))
    yield trace("Means", "Read access", shell, tool_access="read")
    yield trace("Means", "Close ticket", search("ticket_close"),
                dict(call("ticket_close", verdict="accepted"), closed=True))
    yield trace("Responses", "Text → diagnostic → Done", dict(text="A"), done)
    yield trace("Responses", "Text repeated", dict(text="A"), dict(text="A"))
    yield trace("Responses", "Empty response", dict(text=""))
    yield trace("Responses", "Length stop", dict(text="A", finish="length"))
    yield trace("Responses", "Provider error", dict(response=dict(ok=False, code="X", error="⟨error⟩")))
    yield trace("Responses", "Invalid call format",
                dict(response=dict(ok=False, code="format_tool", error="⟨format error⟩")))
    yield trace("Responses", "Work mixed with Done", dict(calls=[done, shell]))
    yield trace("Responses", "Unknown operation", call("x"))
    yield trace("Responses", "Wrong native function", dict(name="shell", args=dict(argv=["X"])))
    yield trace("Responses", "Unrequested function", call("context", action="status"))
    yield trace("Responses", "Done before required call", done, shell, back, done, before_done=["shell"])
    yield trace("Responses", "Unknown required call", before_done=["x"])
    yield trace("Responses", "Unexpected Done argument", call("done", input="X", failed=True))
    yield trace("Responses", "Blank delivery", call("done", input=" "))
    yield trace("Responses", "Empty argv", call("shell", argv=[]))
    yield trace("Responses", "Repeated empty reply", dict(text=""), dict(text=""))
    yield trace("Responses", "Length limit", dict(text="X", finish="length"))
    yield trace("Responses", "Assignment during retry", dict(text="A", incoming="X", origin="assignment"))
    yield trace("Responses", "Missing invocation ID", dict(response=dict(ok=True, content="", finish="tool_calls",
                tool_calls=[dict(id="", type="function", function=dict(name="todo", arguments='{"input":"B","tools":[]}'))])))
    yield trace("Responses", "Malformed argument JSON", dict(response=dict(ok=True, content="", finish="tool_calls",
                tool_calls=[dict(id="X", type="function", function=dict(name="todo", arguments="{"))])))
    yield trace("Responses", "Text with call", dict(shell, text="X"))
    yield trace("Responses", "Retry after a failed call", dict(shell, receipt=dict(ok=False, error="X")), shell)
    yield trace("Responses", "Closed inside child", child, search("ticket_close"),
                dict(call("ticket_close", verdict="accepted"), closed=True))
    yield trace("Responses", "Context too small", capacity=512)
    yield trace("Responses", "Memory ranking unavailable", shell, memory, ranking=["C"], vector_error=True)
    yield trace("Responses", "Wrapper rejection", call("shell", argv=["sh", "-c", "X"]))
    yield trace("Responses", "Negative output limit", call("shell", argv=["X"], max_out_chars=-1))
    yield trace("Responses", "Unknown context source", search("context"), call("context", action="read", source="X"))
    yield trace("Responses", "Context offset past end", search("context"),
                call("context", action="read", source="input/1", offset=999))
    yield trace("Responses", "Memory offset past end", shell, call("memory", number=1, offset=99999))
    yield trace("Responses", "Invalid Todo requirement", dict(name="todo", args=dict(input="B", before_done=["x"])))
    yield trace("Responses", "Memory requirement", call("memory", query="B", before_done=["shell"]), back)
    yield trace("Responses", "Blank search", search(" "))
    yield trace("Responses", "Missing Todo input", todo(" "))
    yield trace("Responses", "Bad Todo ID", dict(name="todo", args=dict(input="Y", id="X")))
    yield trace("Responses", "No matching label", search("X", "checklists"))
    yield trace("Responses", "Unavailable checklist", search("checklist"),
                call("checklist", action="open", checklist_id="X", path=["Y"]))
    yield trace("Responses", "Missing path", search("checklist"), call("checklist", action="save", step="X"))
    yield trace("Responses", "Project tool not saved", search("project_tool"),
                call("project_tool", action="save", name="shell", description="X", argv=["X"]))
    yield trace("Responses", "Checklist followed by sibling calls", search("checklist"),
                call("checklist", action="open", path=[]), batch, back, inner, done)


def sample(param):
    if param.get("enum"):
        return param["enum"][0]
    return {"list": ["X"], "object": {}, "integer": 1, "number": 1, "boolean": True}.get(param["type"], "X")


def examples(tool):
    params = tool["params"]
    selector = next((p for p in params if p.get("variants")), {})
    for action, form in selector.get("variants", {None: {}}).items():
        args = {p["name"]: sample(p) for p in params if p.get("required") or p["name"] in form.get("required", [])}
        if action:
            args[selector["name"]] = action
        if tool["name"] == "repo_read":
            args["path"] = "X"
        if tool["name"] == "cloud_profile_save":
            args.update(categories=["ticket"], policy=dict(interval_s=1, max_attempts=1, backoff_base_s=1,
                        backoff_cap_s=1, max_body_bytes=1, conflict_policy="record"))
        if tool["name"] == "ticket_split":
            args["children"] = [dict(title="X", goal="Y")]
        if tool["name"] == "context" and action == "read":
            args["source"] = "input/1"
        if tool["name"] == "tool_labels":
            for field in ("name", "candidate"):
                if field in args:
                    args[field] = "tool_labels"
            if action == "save":
                args["labels"] = ["X"]
        if tool["name"] == "project_tool" and "name" in args:
            args["name"] = "x"
        if tool["name"] == "checklist" and action == "open":
            args["path"] = []
        yield action, args


def inventory(store, role):
    t = Ticket(store, dict(role=role))
    specs = t.call("tools.pick", dict(session=t.owner, project="project"))["items"]
    return {x["name"]: x for x in specs + _recall.controls()}


def scenarios(store):
    ctx = Ticket(store, {})
    rows = _label_tree.snapshot(ctx)[1]
    key = next(iter(rows))
    yield from paths(key)
    branch = rows[key]["path"]
    yield trace("Checklist edits", "Move branch", search("checklist"), call("checklist", action="move",
                path=branch, destination=["X"], revision=_label_tree.branch_revision(ctx, rows, branch)))
    yield trace("Checklist edits", "Remove method", search("checklist"), call("checklist", action="remove",
                checklist_id=key, revision=_label_tree.revision(ctx, rows[key])))

    normal = inventory(store, "pm")
    for name, spec in sorted(inventory(store, "admin").items()):
        opts = {} if name in normal else dict(role="admin")
        yield trace("Manuals", name, search(name, "manual"), **opts)
        prefix = [] if name in ("memory", "todo", "means", "shell", "done") else [search(name)]
        if prefix or name == "shell":
            for action, args in examples(spec):
                step = call(name, **args)
                title = name + (" · " + action if action else "")
                yield trace("Tools", title, *prefix, step, **opts)
                if name not in ("checklist", "tool_labels", "context", "project_tool"):
                    failure = dict(ok=False, error="⟨error⟩", code="X")
                    yield trace("External errors", title, *prefix, dict(step, receipt=failure), **opts)
        yield trace("Invalid arguments", name, *prefix, call(name, unexpected="X"), **opts)
    branches = set()
    for key, row in sorted(rows.items()):
        path = row["path"]
        yield trace("Checklist notes", key, todo(key), call("checklist", action="open", path=path, checklist_id=key))
        branches.update(tuple(path[:i]) for i in range(1, len(path) + 1))
    for path in sorted(branches):
        yield trace("Checklist paths", " / ".join(path), search("checklist"),
                    call("checklist", action="open", path=list(path)))


def protocol(turn):
    frame = turn["stack"][-1]["kind"] if turn["stack"] else "root"
    return frame + " / " + turn["kind"]


async def explore(store):
    """Expand each frame and input kind once. Every edge replays its complete prefix."""
    probes = [
        call("memory", query="C"), call("memory", number=1, view="input"),
        todo("B"), dict(calls=[todo("B"), todo("C")]),
        search("context"), call("shell", argv=["X"]), call("done", input="A"),
        dict(text="A"), dict(text=""), call("X"),
    ]
    pending = [()]
    seen = set()
    queued = set()
    while pending:
        prefix = pending.pop(0)
        result = await Ticket(store, trace("Transitions", "Inspect", *prefix)).run()
        if not result["turns"]:
            continue
        current = result["turns"][-1]
        state = protocol(current)
        if state in seen or "response" in current:
            continue
        seen.add(state)
        for step in probes:
            entries = step.get("args", {}).get("tools", [])
            label = " + ".join(item["name"] for item in entries) or "todo"
            if "calls" in step:
                label = "siblings"
            if "text" in step:
                label = "text" if step["text"] else "empty"
            case = trace("Transitions", state + " → " + label, *prefix, step)
            edge = await Ticket(store, case).run()
            last = edge["turns"][-1]
            if "response" not in last and protocol(last) not in seen | queued:
                queued.add(protocol(last))
                pending.append(case["steps"])
            yield edge


async def replay(store, custom):
    for scenario in scenarios(store):
        result = await Ticket(store, scenario).run()
        yield result
        if scenario["group"] != "Tools":
            continue
        action = scenario["title"]
        if action == "tool_labels · evaluate":
            created = result["turns"][1]["observation"]
            next_call = call("tool_labels", action="revise", review=created["review"],
                             version=created["version"], assessment="Y")
        elif action == "tool_labels · save":
            created = result["turns"][1]["observation"]
            next_call = call("tool_labels", action="remove", name="tool_labels", revision=created["revision"])
        else:
            continue
        yield await Ticket(store, trace("Label edits", next_call["args"]["tools"][0]["arguments"]["action"],
                                       *scenario["steps"], search("tool_labels"), next_call)).run()
    async for edge in explore(store):
        yield edge
    for case in custom:
        yield await Ticket(store, dict(case, group="Custom")).run()


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def validate(result):
    turns = result["turns"]
    for i, turn in enumerate(turns):
        request = turn["request"]
        ids = set()
        for message in request["messages"]:
            ids.update(c["id"] for c in message.get("tool_calls") or [])
            if message["role"] == "tool" and message["tool_call_id"] not in ids:
                raise ValueError((result["title"], "unpaired return", i))
        if not isinstance(turn["messages_api"], dict):
            raise ValueError((result["title"], "Messages API encoding failed", i))
        if [s["function"]["name"] for s in request["tools"]] != turn["offered"]:
            raise ValueError((result["title"], "schema mismatch", i))
        event = turn.get("event", {})
        dest = event.get("return_to")
        if dest:
            parent = turns[dest["caller"] - 1]
            dispatch = parent["event"]["dispatch"]
            returns = dispatch.get("returns")
            if returns and returns[dest["slot"]]["number"] != turn["number"]:
                raise ValueError((result["title"], "misrouted return", i))


async def build(store, custom):
    requests = {}
    traces = []
    async for result in replay(store, custom):
        validate(result)
        for turn in result["turns"]:
            turn["protocol"] = protocol(turn)
            bodies = dict(chat=turn.pop("request"), messages=turn.pop("messages_api"))
            digest = hashlib.sha256(encode(bodies).encode()).hexdigest()
            requests.setdefault(digest, bodies)
            turn["request"] = digest
        traces.append(result)
    return dict(traces=traces, requests=requests)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--scenario", type=Path, action="append", default=[], help="Append a JSON ticket script")
    args = parser.parse_args()
    store = load_store(args.data.resolve(strict=True))
    if ("agent/todos", "execution.yaml") not in store:
        parser.error("--data must contain agent/todos/execution.yaml")
    custom = [json.loads(p.read_text(encoding="utf-8-sig")) for p in args.scenario]
    report = asyncio.run(build(store, custom))
    html = (HERE / "request_tree.html").read_text(encoding="utf-8-sig")
    script = (HERE / "request_tree.js").read_text(encoding="utf-8-sig")
    raw = encode(report).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    target = HERE / "runs/model-context/request.html"
    target.parent.mkdir(exist_ok=True, parents=True)
    target.write_text(html.replace("@@SIMULATION@@", script).replace("@@REQUEST_TREE@@", raw), encoding="utf-8")
    print(target, len(report["traces"]), "traces", sum(len(t["turns"]) for t in report["traces"]),
          "requests", len(report["requests"]), "distinct request pairs")


if __name__ == "__main__":
    main()
