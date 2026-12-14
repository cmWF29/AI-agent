"""Ticket-bound patrol. Only the current leased Todo accepts an answer."""
from copy import deepcopy
import re
from threading import RLock

_LOCK = RLock()
_QUEUE = {"module": "agent/nodes", "path": "patrol.json"}


def _call(ctx, name, **args):
    result = ctx.api.call(name, args, caller=None)
    if result.get("ok") is False:
        failed = result.get("failed") or {}
        detail = failed.get("error") or failed.get("code") or result.get("error") or result.get("code")
        raise ctx.ApiError("Patrol failed at %s / %s: %s" % (name, failed.get("call"), detail),
                           code="patrol_transition", status=409)
    return result


def _read(ctx, key):
    return _call(ctx, "store.read", **key).get("value")


def _policy(ctx):
    return _read(ctx, dict(_QUEUE, path="patrol.yaml"))


def _save(ctx, key, old, new):
    _call(ctx, "store.cas", **key, expected=old, value=new, create=True)


def plan(policy, target, bank):
    spec = policy["targets"][target]
    tasks = []
    for role, tool in (("pm", "delegate"), (spec["role"], "edit"), ("tester", "review")):
        ids = list(policy["roles"][role])
        if role == spec["role"]:
            ids.insert(0, spec["question"])
        for q in ids:
            entry = bank[q]
            if not entry["ask"].strip() or not entry["raised_while"].strip():
                raise ValueError("Incomplete patrol question " + q)
            tasks.append(dict(role=role, tool="answer", question=q, ask=entry["ask"],
                              raised_while=entry["raised_while"]))
        tasks.append({"role": role, "tool": tool})
    tasks.append({"role": "tester", "tool": "submit"})
    for i, step in enumerate(tasks):
        step["id"] = "patrol/%s/%s" % (step["role"], step.get("question", step["tool"]))
        step["after"] = [tasks[i - 1]["id"]] if i else []
        if step["tool"] == "delegate":
            step["discipline"] = spec["role"]
    return tasks


def open_job(ctx, payload):
    rec = payload["rec"]
    spec = rec["meta"]["patrol"]
    policy = _policy(ctx)
    if (rec["project"] != policy["project"] or not isinstance(spec, dict)
            or spec.get("target") not in policy["targets"]
            or not re.fullmatch("[a-f0-9]{40}", str(spec.get("base")))):
        return {"ok": False, "code": "invalid_patrol_scope"}
    with _LOCK:
        old = _read(ctx, _QUEUE)
        jobs = deepcopy(old or {})
        tid = rec["id"]
        if tid not in jobs:
            rows = _read(ctx, dict(module="agent/todos", path="questions.yaml"))["questions"]
            bank = {q["id"]: q for q in rows}
            if len(bank) != len(rows):
                raise ValueError("Duplicate patrol question")
            jobs[tid] = dict(ticket=tid, project=rec["project"], goal=rec["goal"],
                             base=spec["base"], target=spec["target"], node=policy["node"],
                             sessions={"pm": rec["pm"]}, state="queued", history=[],
                             todos=plan(policy, spec["target"], bank), epoch=0)
            _save(ctx, _QUEUE, old, jobs)
    return {"ok": True, "ticket": tid}


def _project(ctx, job, now, path):
    key = {"module": "agent/logs", "path": path}
    row = _read(ctx, key)
    sid = job["sessions"]["pm"]
    if not row or row["ticket"] != job["ticket"] or row["role"] != "pm" or row["id"] != sid:
        raise ValueError("Patrol session mismatch")
    copy = deepcopy(row)
    history = job["history"]
    cursor = len(history)
    items = []
    for i, step in enumerate(job["todos"]):
        item = dict(step, text=step.get("ask", step["tool"]), status="pending")
        if i < cursor:
            item.update(status="done", result=history[i]["answer"])
        elif i == cursor:
            item.update(status="blocked" if job["state"] == "blocked" else "doing")
            if job.get("error"):
                item["error"] = job["error"]
        items.append(item)
    active = [items[cursor]["id"]] if cursor < len(items) else []
    states = [dict(id=n["id"], path=n["id"], desc=n["text"], terminal=i == len(items) - 1,
                   next=[x["id"] for x in items[i+1:i+2]]) for i, n in enumerate(items)]
    copy["meta"].update(patrol=history, stage=(active or [items[-1]["id"]])[0],
                        active=active, stages=states, flow={"id": "todo"}, role_state=job["state"],
                        machine=dict(initial=states[0]["id"], states=states, terminals=[states[-1]["id"]]))
    copy["todos"] = items
    copy["summary"] = job.get("error") or (history[-1]["answer"] if history else job["goal"])
    copy["status"] = "running" if job["state"] == "running" else "idle"
    copy["updated"] = now
    _save(ctx, key, row, copy)


def _handoff(ctx, job, now):
    effect = dict(kind="demand", id="nodes-patrol-handoff", input=dict(
        ticket=job["ticket"], project=job["project"], current=job["sessions"]["pm"]))
    links = _call(ctx, "runtime.apply", effect=effect)["applied"][0]["result"]
    key = {"module": "agent/tickets", "path": links["ticket"]}
    row = links["original"]
    if row["pm"] != job["sessions"]["pm"] or row.get("frozen") or row["status"] == "closed":
        raise ValueError("Patrol requires its active PM ticket")
    _project(ctx, job, now, links["session"])
    step = job["history"][-1] if job["history"] else {}
    if job["state"] != "blocked" and step.get("tool") not in ("delegate", "edit", "submit"):
        return
    note = job.get("error") or step["answer"]
    rec = deepcopy(row)
    rec["history"].append(dict(at=now, event="patrol_" + job["state"] if job.get("error")
                               else "patrol_" + step["role"], text=note))
    rec["summary"] = note
    rec["updated"] = now
    rec["meta"]["patrol"]["state"] = job["state"]
    _save(ctx, key, row, rec)


def accept(job, report, worker, now):
    if (job.get("worker") != worker or job["state"] != "running"
            or job["until"] <= now or report.get("epoch") != job["epoch"]
            or report.get("index") != len(job["history"])):
        raise ValueError("Stale worker or Todo")
    step = job["todos"][len(job["history"])]
    if report.get("error"):
        job.update(state="blocked", error=str(report["error"])[:800])
        return
    answer = report.get("answer")
    if (not isinstance(answer, str) or not answer.strip() or len(answer) > 1800
            or report.get("tool") != step["tool"]
            or not re.fullmatch("[0-9a-f]{64}", str(report.get("prompt_sha256")))):
        raise ValueError("Missing answer, prompt fingerprint or expected tool")
    if step["tool"] == "answer" and any(report.get(k) != step[k] for k in ("ask", "raised_while")):
        raise ValueError("Use the pinned question and its original background")
    if step["tool"] == "delegate" and report.get("discipline") != step["discipline"]:
        raise ValueError("Choose the discipline authorized for this target")
    if step["tool"] == "submit" and not all(re.fullmatch("[0-9a-f]{40}", str(report.get(k)))
                                            for k in ("commit", "candidate")):
        raise ValueError("Missing submitted branch or merge commit")
    job["history"].append({**report, **step, "at": now, "session": job["sessions"]["pm"]})
    job["until"] = now + 300
    if len(job["history"]) == len(job["todos"]):
        job["state"] = "awaiting_review"


def control(ctx, payload):
    with _LOCK:
        old = _read(ctx, _QUEUE)
        jobs = deepcopy(old or {})
        job = jobs.get(payload.get("ticket"))
        if not job:
            return {"ok": False, "code": "unknown_patrol"}
        if payload.get("retry"):
            index = len(job["history"])
            if (payload["retry"] is not True or job["state"] != "blocked"
                    or job["epoch"] != payload.get("epoch") or job["todos"][index]["tool"] != "edit"):
                return {"ok": False, "code": "retry_requires_current_blocked_edit"}
            job.setdefault("retries", []).append(dict(epoch=job["epoch"], index=index,
                                                     reason=job.pop("error"), at=_call(ctx, "clock.now")["ts"]))
            job.update(state="queued", worker="", until=0)
            _save(ctx, _QUEUE, old, jobs)
        job.pop("worker", None)
        job.pop("until", None)
        return {"ok": True, "job": job}


def exchange(ctx, payload):
    worker = payload.get("worker")
    if not worker or payload.get("node") != _policy(ctx)["node"]:
        return {"ok": False, "code": "invalid_patrol_worker"}
    with _LOCK:
        now = _call(ctx, "clock.now")["ts"]
        old = _read(ctx, _QUEUE)
        jobs = deepcopy(old or {})
        report = payload.get("report") or {}
        if report:
            job = jobs.get(report.get("ticket"))
            if not job:
                return {"ok": False, "code": "unknown_patrol"}
            if job.get("worker") == worker and report.get("epoch") == job["epoch"]:
                if report.get("index", -1) < len(job["history"]):
                    return {"ok": True, "job": job if job["state"] == "running" else {}}
            try:
                accept(job, report, worker, now)
            except ValueError as error:
                return {"ok": False, "code": "patrol_rejected", "detail": str(error)}
            _handoff(ctx, job, now)
        else:
            job = next((j for j in jobs.values() if j["state"] == "queued" or
                        (j["state"] == "running" and (j["worker"] == worker or j["until"] <= now))), None)
            if not job:
                return {"ok": True, "job": {}}
            job.update(state="running", worker=worker, until=now + 300, epoch=job["epoch"] + 1)
        _save(ctx, _QUEUE, old, jobs)
        return {"ok": True, "job": job if job["state"] == "running" else {}}
