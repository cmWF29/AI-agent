"""One dependency graph for the ticket list, transitions and model inputs."""
from copy import deepcopy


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
    return result


def node(key, kind, label, after, role="pm", **fields):
    return dict(id=key, kind=kind, text=label, role=role, parent=key.rpartition("/")[0],
                after=list(after), status="pending", attempts=0, **fields)


def clarify(prefix, role, ids, bank, after):
    if not ids or len(set(ids)) != len(ids):
        raise Gap(f"Check question IDs for {role}")
    tasks = []
    for key in ids:
        if key not in bank:
            raise Gap(f"Restore {key} before starting {role}")
        task = node(prefix + "/" + key, "question", bank[key]["ask"], after, role,
                    question=deepcopy(bank[key]))
        tasks.append(task)
        after = [task["id"]]
    return tasks


def start(policy, bank):
    initial = clarify("pm", "pm", policy["roles"]["pm"], bank, [])
    initial.append(node("pm/decide", "decide", "Choose work and its dependencies",
                        [initial[-1]["id"]]))
    return initial


def expand(work, policy, bank, allowed):
    if not isinstance(work, list) or not work or len(work) > policy["work_limit"]:
        raise Gap("Return a bounded list of independent work items")
    result, leaves, seen = [], [], {}
    for assignment in work:
        if not isinstance(assignment, dict):
            raise Gap("Each work item needs a role, task and mode")
        role = assignment.get("role")
        mode = assignment.get("mode")
        task = assignment.get("task")
        if not isinstance(role, str) or role not in allowed:
            raise Gap(f"Choose an enabled discipline, invalid selection {role}")
        if mode not in ("inspect", "workflow", "answer") or not isinstance(task, str) or not task.strip():
            raise Gap(f"{role} needs a nonempty task and inspect, workflow or answer")
        needs = assignment.get("after") or []
        if not isinstance(needs, list) or any(not isinstance(r, str) or r not in seen for r in needs):
            raise Gap(f"{role} can only depend on previously listed work")
        prefix = "pm/work/" + role
        if role in seen:
            prefix += "/" + str(len(seen[role]) + 1)
        after = ["pm/decide"] + [key for r in needs for key in seen[r]]
        clarification = []
        if role != "pm":
            ids = policy["roles"].get(role, policy["default"])
            clarification = clarify(prefix, role, ids, bank, after)
            result.extend(clarification)
            after = [clarification[-1]["id"]]
        if mode != "answer":
            action = node(prefix + "/action", mode, task, after, role)
            result.append(action)
            after = [action["id"]]
        result.append(node(prefix + "/result", "result", task, after, role))
        leaves.append(result[-1]["id"])
        seen.setdefault(role, []).append(leaves[-1])
    result.append(node("pm/review", "review", "Reconcile the results against the request", leaves))
    return result


def ready(nodes):
    index = {}
    for n in nodes:
        if n["id"] in index:
            raise Gap("Duplicate Todo " + n["id"])
        if any(k not in index for k in n["after"]):
            raise Gap("Missing or circular dependency for " + n["id"])
        index[n["id"]] = n
    return [n for n in nodes if n["status"] == "pending"
            and all(index[k]["status"] == "done" for k in n["after"])]


def inputs(nodes, current):
    index = {x["id"]: x for x in nodes}
    pending = list(current["after"])
    included = set()
    while pending:
        key = pending.pop()
        if key in included:
            continue
        dep = index[key]
        if dep["status"] != "done":
            raise Gap(f"Wait for {key}")
        included.add(key)
        if dep["kind"] != "result":
            pending.extend(dep["after"])
    if current["kind"] == "result":
        actions = {k for k in current["after"] if index[k]["kind"] in ("inspect", "workflow")}
        if actions:
            included = actions
    if current["kind"] == "review":
        included.update(n["id"] for n in nodes if n["kind"] == "inspect" and n["status"] == "done")
    return [dict(todo=n["id"], **({"question": n["question"]} if "question" in n else {}),
                 result=n["result"]) for n in nodes if n["id"] in included and n["kind"] != "decide"]


def finish(nodes, key, attempt, result):
    n = next(t for t in nodes if t["id"] == key)
    if n["status"] != "doing" or n["attempts"] != attempt:
        raise Gap("Stale receipt for " + key)
    inputs(nodes, n)
    if not result or (isinstance(result, str) and not result.strip()):
        raise Gap("Return a nonempty result for " + key)
    n.update(status="done", result=result)


def project(rec):
    nodes = rec["todos"]
    active = [x["id"] for x in nodes if x["status"] in ("doing", "blocked")]
    active += [x["id"] for x in ready(nodes)]
    stage = active[0] if active else nodes[-1]["id"]
    children = {t["id"]: [] for t in nodes}
    for n in nodes:
        for parent in n["after"]:
            children[parent].append(n["id"])
    states = [dict(id=t["id"], path=t["id"], desc=t["text"], cn=t["text"],
                   next=children[t["id"]], terminal=not children[t["id"]]) for t in nodes]
    meta = rec["meta"]
    meta.update(stage=stage, active=active, stages=states, flow={"id": "todo"},
                machine=dict(initial=nodes[0]["id"], states=states,
                             terminals=[n["id"] for n in states if n["terminal"]]))
    return rec
