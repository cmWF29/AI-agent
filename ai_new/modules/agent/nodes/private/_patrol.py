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


def plan(policy, target):
    spec = policy["targets"][target]
    tasks = []
    for role, tool in (("pm", "delegate"), (spec["role"], "edit"), ("tester", "review")):
        ids = list(policy["roles"][role])
        if role == spec["role"]:
            ids.insert(0, spec["question"])
        tasks.extend({"role": role, "tool": "answer", "question": q} for q in ids)
        tasks.append({"role": role, "tool": tool})
    tasks.append({"role": "tester", "tool": "submit"})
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
            jobs[tid] = dict(ticket=tid, project=rec["project"], goal=rec["goal"],
                             base=spec["base"], target=spec["target"], node=policy["node"],
                             sessions={"pm": rec["pm"]}, state="queued", history=[],
                             todos=plan(policy, spec["target"]), epoch=0)
            _save(ctx, _QUEUE, old, jobs)
    return {"ok": True, "ticket": tid}


def _project(ctx, job, role, now, path):
    sid = job["sessions"][role]
    key = {"module": "agent/logs", "path": path}
    row = _read(ctx, key)
    if not row or row["ticket"] != job["ticket"] or row["role"] != role:
        raise ValueError("Patrol session mismatch")
    copy = deepcopy(row)
    history = [h for h in job["history"] if h["role"] == role]
    copy["meta"]["patrol"] = history
    copy["summary"] = history[-1]["answer"]
    copy["status"] = "done"
    copy["updated"] = now
    _save(ctx, key, row, copy)


def _handoff(ctx, job, role, next_role, now):
    tid, project = job["ticket"], job["project"]
    sid = ""
    note = job["history"][-1]["answer"]
    if next_role:
        args = dict(kind="role", project=project, ticket=tid, role=next_role,
                    name=next_role + "-" + tid, task=job["goal"], intro=note,
                    meta={"patrol_target": job["target"]})
        sid = _call(ctx, "demand_engine.run", id="session-spawn", input=args)["result"]["id"]
        job["sessions"][next_role] = sid
    links = _call(ctx, "demand_engine.run", id="nodes-patrol-handoff", input=dict(
        ticket=tid, project=project, current=job["sessions"][role], next=sid,
        role=next_role, note=note, now=now))["result"]
    key = {"module": "agent/tickets", "path": links["ticket"]}
    row = links["original"]
    rec = deepcopy(links["bound"] if sid else row)
    _project(ctx, job, role, now, links["session"])
    for item in rec["roles"]:
        if item["session"] == job["sessions"][role]:
            item["status"] = "done"
    rec["history"].append(dict(at=now, event="patrol_" + role, text=note))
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
    if step["tool"] == "answer" and not report.get("ask"):
        raise ValueError("Missing question text")
    if step["tool"] == "submit" and not all(re.fullmatch("[0-9a-f]{40}", str(report.get(k)))
                                            for k in ("commit", "candidate")):
        raise ValueError("Missing submitted branch or merge commit")
    job["history"].append({**report, **step, "at": now, "session": job["sessions"][step["role"]]})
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
            if job["state"] != "blocked":
                step = job["history"][-1]
                if step["tool"] in ("delegate", "edit", "submit"):
                    following = job["todos"][len(job["history"]):]
                    _handoff(ctx, job, step["role"], following[0]["role"] if following else "", now)
        else:
            job = next((j for j in jobs.values() if j["state"] == "queued" or
                        (j["state"] == "running" and (j["worker"] == worker or j["until"] <= now))), None)
            if not job:
                return {"ok": True, "job": {}}
            job.update(state="running", worker=worker, until=now + 300, epoch=job["epoch"] + 1)
        _save(ctx, _QUEUE, old, jobs)
        return {"ok": True, "job": job if job["state"] == "running" else {}}
