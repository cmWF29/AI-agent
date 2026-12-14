# -*- coding: utf-8 -*-
"""Group pending fresh-queue.json items by module family in stable batches of up to six.

Write <ai-root>/batch-plan.json with {batch_size, total_pending, batches:[{batch,family,ids}]}.
The coordinator only groups and dispatches batches. This script makes no semantic judgments.
"""
import io
import json
import os
import sys
import tempfile
from collections import OrderedDict
from pathlib import Path

from _demand_common import prepare, selftest_ok  # noqa: E402

USAGE = """usage: make_batches.py [--root PATH] [--ai-root PATH] [--selftest]"""
BATCH = 6


def family_of(did, mods):
    if did.startswith("view-") or did in ("views-index", "views-list"):
        return "view"
    if did.startswith("nodes-") or did in ("node-bind", "node-configure", "deploy-topology"):
        return "nodes"
    if did.startswith("archive-"):
        return "archive"
    if did.startswith("artifacts-"):
        return "artifacts"
    if did.startswith("auth-"):
        return "auth"
    if did.startswith("channel-") or did == "web-chat-reply":
        return "channel"
    if did.startswith("session-") or did == "message-wire" \
            or did.startswith("role-session-") or did == "react-run":
        return "session"
    if did.startswith("ticket-"):
        return "ticket"
    if did.startswith("cloud-"):
        return "cloud"
    if did.startswith("knowledge-"):
        return "knowledge"
    if did.startswith("library-") or did.startswith("position-") \
            or did.startswith("skill-") or did == "skills-list":
        return "library"
    if did.startswith("project-") or did.startswith("projects-"):
        return "project"
    if did.startswith("secretary-"):
        return "secretary"
    if did.startswith("timer-"):
        return "timer"
    if did.startswith("decompose-"):
        return "decompose"
    if did.startswith("ops-"):
        return "ops"
    if did.startswith("health-"):
        return "health"
    if did.startswith("trace-"):
        return "trace"
    if did.startswith("todo-"):
        return "todo"
    if did.startswith("tools-") or did == "tool-external-run":
        return "tools"
    if did.startswith("code-docs") or did.startswith("demands-") \
            or did.startswith("console-") or did == "click-machine":
        return "demand_engine"
    if did.startswith("llm-"):
        return "llm"
    if did.startswith("sandbox-"):
        return "sandbox"
    if did.startswith("web-"):
        return "web"
    if did in ("logs-index", "runtime-params", "api-notify"):
        return "common-misc"
    return "other"


def main(root, ai_root):
    qjson = os.path.join(str(ai_root), "fresh-queue.json")
    out = os.path.join(str(ai_root), "batch-plan.json")
    rows = json.load(io.open(qjson, encoding="utf-8"))
    pending = [r for r in rows if r.get("status") == "pending"]

    groups = OrderedDict()
    for r in pending:
        groups.setdefault(family_of(r["demand"], r.get("modules") or []), []).append(r["demand"])

    batches = []
    remainders = []
    for fam, ids in groups.items():
        i = 0
        while i < len(ids):
            chunk = ids[i:i + BATCH]
            if len(chunk) == BATCH:
                batches.append({"batch": len(batches) + 1, "family": fam, "ids": chunk})
                i += BATCH
            else:
                remainders.append((fam, chunk))
                break

    # Greedily combine leftovers up to six items. Keep smaller batches when needed.
    cur, cur_fam = [], []
    for fam, ids in remainders:
        if len(cur) + len(ids) <= BATCH:
            cur.extend(ids)
            cur_fam.append(fam)
        else:
            if cur:
                batches.append({"batch": len(batches) + 1,
                                "family": "+".join(cur_fam), "ids": cur})
            cur, cur_fam = list(ids), [fam]
    if cur:
        batches.append({"batch": len(batches) + 1,
                        "family": "+".join(cur_fam), "ids": cur})

    plan = {"batch_size": BATCH, "total_pending": len(pending), "batches": batches}
    json.dump(plan, io.open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("pending=%d batches=%d -> %s" % (len(pending), len(batches), out))
    for b in batches:
        print("B%02d [%-16s] %s" % (b["batch"], b["family"], ", ".join(b["ids"])))


def selftest(root: Path, ai_root: Path) -> int:
    with tempfile.TemporaryDirectory(prefix="d10-make-batches-") as td:
        work = Path(td)
        rows = [{"demand": "cloud-%02d" % i, "status": "pending", "modules": []} for i in range(7)]
        (work / "fresh-queue.json").write_text(json.dumps(rows), encoding="utf-8", newline="\n")
        main(root, work)
        plan = json.loads((work / "batch-plan.json").read_text(encoding="utf-8"))
        assert plan["total_pending"] == 7 and len(plan["batches"]) == 2, plan
        assert sum(len(b["ids"]) for b in plan["batches"]) == 7
    return selftest_ok("make_batches", "split seven items consistently into six and one")


def cli(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    _args, root, ai_root = prepare(argv, USAGE, selftest)
    main(root, ai_root)
    return 0


if __name__ == "__main__":
    sys.exit(cli())
