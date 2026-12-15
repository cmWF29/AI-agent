"""A worker is a Todo. A waiting Todo consumes no execution capacity."""
import asyncio
from collections import deque
from copy import deepcopy
from threading import Lock

from . import _graph as graph
from . import _retrieval as retrieval


_lock = Lock()
_queue = deque()
_running = set()


async def pooled(limit, operation, *args):
    token = object()
    with _lock:
        _queue.append(token)
    try:
        while True:
            with _lock:
                if _queue[0] is token and len(_running) < limit:
                    _queue.popleft()
                    _running.add(token)
                    break
            await asyncio.sleep(.01)
        return await operation(*args)
    finally:
        with _lock:
            if token in _running:
                _running.remove(token)
            else:
                _queue.remove(token)


def canonical(value):
    if isinstance(value, dict):
        return {k: canonical(value[k]) for k in sorted(value)}
    if isinstance(value, list):
        return [canonical(v) for v in value]
    return value


def fingerprint(ctx, value, call, encode):
    return call(ctx, "codec.digest", text=encode(ctx, canonical(value)))["hex"]


def repeated(node, digest):
    previous = node.get("fingerprint")
    node["fingerprint"] = digest
    return previous == digest


def task(node):
    return node.get("job", node)


def exclusive(node):
    job = task(node)
    return (job["kind"] in ("workflow", "practice") or job.get("action") == "build"
            or job.get("tool") in ("render_pptx", "export_xlsx"))


def dispatch(nodes, parent):
    job = deepcopy(task(parent))
    focus = parent["dispatch"]["focus"]
    key = "worker/" + str(len(nodes))
    for k in ("dispatch", "calls", "attempts", "result", "error", "receipt", "delegated_to"):
        job.pop(k, None)
    job["assigned"] = True
    if job["kind"] == "inspect" or job.get("action") == "read":
        job["focus"] = focus
    child = graph.node(key, "worker", focus, parent["after"], job=job, owner=parent["id"])
    child["parent"] = parent["id"]
    shadow = dict(parent, after=[key])
    graph.ready([shadow if n is parent else n for n in nodes] + [child])
    parent.update(original_after=parent["after"], after=[key], delegated_to=key, status="pending")
    nodes.insert(nodes.index(parent), child)


def recover(node, digest, reason):
    if node.get("healing") == digest and node.get("strategy"):
        raise graph.Gap("Unchanged replay after recovery " + digest[:14] + ". " + reason)
    node.update(healing=digest, status="pending", needs_recovery=True, error=reason)


async def route(ctx, rec, node, policy, ask, function, call, encode):
    job = task(node)
    task_name = job.get("action") or job.get("tool") or job["kind"]
    bank = policy["bank"]
    if node.get("needs_recovery"):
        query = node["error"] + " " + job["text"]
        excluded = {n["question"]["id"] for n in rec["todos"] if n.get("question") and
                    isinstance(n.get("result"), dict) and n["result"].get("decision") == "not_applicable"}
        excluded.update(q["id"] for q in policy.get("records", []) if q.get("target_file"))
        matches = retrieval.ranked(query, [(k, q["ask"], []) for k, q in bank.items()
                                           if k != "P.replay" and k not in excluded])
        payload = dict(question=bank["P.replay"], failure=node["error"], task=job["text"],
                       related=[bank[h["id"]] for h in matches[:2]], previous=(job.get("failed_reads") or node.get("rejected", []))[-1:])
        if job.get("tool") == "compose" and job.get("rejected"):
            node["strategy"] = "Correct the rejected field only. Preserve the current subject and observations."
            job["strategy"] = node["strategy"]
        elif node.get("handoff_loop"):
            node["strategy"] = bank["P.replay"]["ask"] + " Execute the original assignment here."
            node["recalled"] = payload
        else:
            node["strategy"] = await ask(ctx, node, policy["recovery"], payload)
            job["strategy"] = node["strategy"]
        node["needs_recovery"] = False
        if node.get("handoff_loop"):
            node["dispatch"] = dict(delegate=False, focus=node["strategy"], question=bank["P.delegate"])
    if node.get("dispatch"):
        return False
    question = bank["P.delegate"]
    payload = dict(question=question, operation=task_name, task=job["text"],
                   assigned=bool(job.get("assigned")), objective=rec["meta"]["request"],
                   allowed=rec["meta"].get("tool_access") or "project",
                   stage=job.get("stage"))
    schema = function("choose_executor", "Decide who should perform this single Todo.",
                      dict(executor=dict(type="string", enum=["self", "worker"],
                           description="self executes here. worker delegates a separable observation."),
                           focus=dict(type="string", description="Brief reason or exact question.")),
                      ["executor", "focus"])
    instruction = policy["dispatch"] if not job.get("assigned") else policy["assigned"]
    choice = await ask(ctx, node, instruction, payload, schema)
    if choice.get("executor") not in ("self", "worker") or not isinstance(choice.get("focus"), str) or not choice["focus"].strip():
        raise graph.Gap("Choose self or worker and give a nonempty focus")
    focus = choice["focus"].strip()
    node["dispatch"] = dict(delegate=choice["executor"] == "worker", focus=focus, question=question)
    if choice["executor"] == "worker":
        digest = fingerprint(ctx, [task_name, job["id"], job["text"], job["after"],
                                  job.get("stage"), job.get("progress")], call, encode)
        node["dispatch"]["fingerprint"] = digest
        ancestors = {n["id"]: n for n in rec["todos"]}
        cursor = node
        while cursor.get("owner"):
            cursor = ancestors[cursor["owner"]]
            if cursor["dispatch"]["fingerprint"] == digest:
                node["handoff_loop"] = True
                recover(node, digest, "Identical delegation. Resolve the assigned question locally.")
                break
        return True
    return False
