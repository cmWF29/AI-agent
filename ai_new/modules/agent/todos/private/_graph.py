"""One dependency graph for the ticket list, transitions and model inputs."""
from copy import deepcopy
from collections import deque
import re


TOOL = "tool"
TOOL_TODO = dict(id=TOOL, kind="tool_service", text="Tool", parent="")


class Gap(ValueError):
    """A recoverable omission in the current Todo."""


def questions(records):
    result = {}
    for entry in records:
        if entry.get("status") == "retired":
            continue
        key = entry["id"]
        if key in result or not all(str(entry.get(k) or "").strip() for k in ("ask", "raised_while")):
            raise Gap(f"{key} needs a unique ID, the original question and its background")
        result[key] = {k: entry[k] for k in ("id", "ask", "raised_while")}
        for field in ("tree", "path"):
            if field in entry:
                result[key][field] = deepcopy(entry[field])
    return result


def node(key, kind, label, after, **fields):
    return dict(id=key, kind=kind, text=label, parent=key.rpartition("/")[0],
                after=list(after), status="pending", attempts=0, **fields)


def clarify(prefix, ids, bank, after):
    if not ids or len(set(ids)) != len(ids):
        raise Gap(f"Check question IDs for {prefix}")
    tasks = []
    for key in ids:
        if key not in bank:
            raise Gap(f"Restore {key} before starting {prefix}")
        task = node(prefix + "/" + key, "question", bank[key]["ask"], after,
                    question=deepcopy(bank[key]))
        tasks.append(task)
        after = [task["id"]]
    return tasks


def start(policy, bank):
    initial = clarify("todo", policy["questions"], bank, [])
    initial.append(node("todo/decide", "decide", "Choose work and its dependencies",
                        [initial[-1]["id"]]))
    return initial


def expand(work, policy, bank, retrieve, nodes):
    if not isinstance(work, list) or not work:
        raise Gap("Return a nonempty list of work items")
    result, leaves, seen = [], [], set()
    answered = {n["question"]["id"]: n["id"] for n in nodes
                if n["kind"] == "question" and n["status"] == "done"}
    answered.update({key: key for key in list(answered.values())})
    for item in work:
        if not isinstance(item, dict):
            raise Gap("Each work item needs an id, task and mode")
        key, task, mode = (item.get(k) for k in ("id", "task", "mode"))
        if not isinstance(key, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", key) or key in seen:
            raise Gap("Supply unique work ids containing letters, digits, underscores or hyphens")
        seen.add(key)
        if mode not in ("inspect", "workflow", "answer") or not isinstance(task, str) or not task.strip():
            raise Gap(f"{key} needs a nonempty task and inspect, workflow or answer")
        needs = item.get("after", [])
        if not isinstance(needs, list) or any(not isinstance(k, str) for k in needs):
            raise Gap(f"{key} needs a list of work ids in after")
        prefix = "todo/work/" + key
        after = ["todo/decide"] + [answered.get(k, "todo/work/" + k + "/result") for k in needs]
        hit = retrieve(task, mode, policy)
        ids = hit["questions"]
        if ids:
            result.extend(clarify(prefix, ids, bank, after))
            after = [result[-1]["id"]]
        if mode != "answer":
            result.append(node(prefix + "/action", mode, task, after, procedure=hit))
            after = [result[-1]["id"]]
        result.append(node(prefix + "/result", "result", task, after, procedure=hit))
        leaves.append(result[-1]["id"])
    result.append(node("todo/review", "review", "Deliver the combined findings", leaves))
    return result


def tool_todo(nodes):
    for item in nodes:
        if item["id"] == TOOL:
            return item
    service = dict(TOOL_TODO, after=[], attempts=0, status="idle", requests=[], active=[])
    nodes.append(service)
    return service


def work_items(nodes):
    for item in nodes:
        if item.get("kind") == "tool_service":
            yield from item["requests"]
        else:
            yield item


def submit_tool(rec, caller, action, sources):
    service = tool_todo(rec["todos"])
    key = TOOL + "/" + rec["id"] + "/" + str(len(service["requests"]))
    request = dict(id=key, kind="tool_request", parent=caller["id"], after=[],
                   text=action["intent"], status="pending", attempts=0, sources=sources, shared=list(sources),
                   operation={k: action[k] for k in ("intent", "context", "call_id")},
                   handoff=dict(context=action["context"]) if action["context"] else {},
                   branches=[])
    service["requests"].append(request)
    caller.setdefault("branches", []).append(key)
    action["request"] = key


def available_dependency(dep, child):
    return dep["status"] == "done" or (
        dep["status"] == "waiting" and child["id"] in dep["transfer"]["wait"])


def ready(nodes):
    nodes = list(work_items(nodes))
    index = {n["id"]: n for n in nodes}
    if len(index) != len(nodes):
        raise Gap("Duplicate Todo id")
    waiting, successors = {}, {key: [] for key in index}
    for n in nodes:
        key = n["id"]
        waiting[key] = len(n["after"])
        for dep in n["after"]:
            if dep not in index:
                raise Gap(f"Missing dependency {dep} for {key}")
            successors[dep].append(key)
    queue = deque(k for k in waiting if not waiting[k])
    while queue:
        for child in successors[queue.popleft()]:
            waiting[child] -= 1
            if not waiting[child]:
                queue.append(child)
    if any(waiting.values()):
        raise Gap("Circular wait. Remove a dependency among " + ", ".join(k for k in waiting if waiting[k]))
    return [n for n in nodes if n["status"] == "pending"
            and all(available_dependency(index[k], n) for k in n["after"])]


def inputs(nodes, current):
    index = {x["id"]: x for x in nodes}
    pending = list(current.get("original_after", current["after"]))
    included = set()
    while pending:
        key = pending.pop()
        if key in included:
            continue
        dep = index[key]
        if dep["status"] != "done":
            raise Gap(f"Wait for {key}")
        if dep["kind"] != "worker":
            included.add(key)
        if dep["kind"] not in ("result", "brief"):
            pending.extend(dep.get("original_after", dep["after"]))
    if current["kind"] == "result":
        actions = {k for k in current["after"] if index[k]["kind"] in ("inspect", "workflow")}
        if actions:
            included = actions
    return [dict(todo=n["id"], **({"question": n["question"]} if "question" in n else {}),
                 result=n["result"]) for n in nodes if n["id"] in included and n["kind"] != "decide"]


def finish(nodes, key, attempt, result):
    nodes = list(work_items(nodes))
    n = next(t for t in nodes if t["id"] == key)
    if n["status"] != "doing" or n["attempts"] != attempt:
        raise Gap("Stale receipt for " + key)
    if n["kind"] in ("self_inquiry", "tool_request"):
        index = {t["id"]: t for t in nodes}
        for dep in n["after"]:
            if not available_dependency(index[dep], n):
                raise Gap("Wait for " + dep)
    else:
        inputs(nodes, n)
    if not result or (isinstance(result, str) and not result.strip()):
        raise Gap("Return a nonempty result for " + key)
    n.update(status="done", result=result)


def project(rec):
    nodes = rec["todos"]
    units = list(work_items(nodes))
    owners = {x["id"]: TOOL if x["kind"] == "tool_request" else x["id"] for x in units}
    for service in nodes:
        if service["kind"] == "tool_service":
            requests = service["requests"]
            service["attempts"] = sum(r["attempts"] for r in requests)
            service["active"] = [r["id"] for r in requests if r["status"] not in ("done", "rejected")]
            states = {r["status"] for r in requests}
            service["status"] = next((s for s in ("doing", "pending", "waiting", "blocked") if s in states), "idle")
    running = [x for x in units if x["status"] in ("doing", "blocked")]
    active = list(dict.fromkeys(owners[x["id"]] for x in running + ready(nodes)))
    stage = active[0] if active else next(x["id"] for x in reversed(nodes) if x["kind"] != "tool_service")
    children = {t["id"]: [] for t in nodes}
    for n in units:
        links = n["after"] or ([n["parent"]] if n.get("parent") in owners else [])
        for parent in links:
            source, destination = owners[parent], owners[n["id"]]
            if destination != source and destination not in children[source]:
                children[source].append(destination)
    states = [dict(id=t["id"], path=t["id"], desc=t["text"], cn=t["text"],
                   next=children[t["id"]], terminal=not children[t["id"]]) for t in nodes]
    meta = rec["meta"]
    meta.update(stage=stage, active=active, stages=states, flow={"id": "todo"},
                machine=dict(initial=nodes[0]["id"], states=states,
                             terminals=[n["id"] for n in states if n["terminal"]]))
    return rec
