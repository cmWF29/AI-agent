"""Submit a bounded Hive inspection batch or reconcile its receipts over HTTPS."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from getpass import getpass
import json
import os
from pathlib import Path
import re
import ssl
import subprocess
import urllib.error
import urllib.request

import yaml

ROOT = Path(__file__).resolve().parents[1]


def command(args, token):
    context = ssl.create_default_context(cafile=args.cert)
    if not args.url.startswith("https://") or not token:
        raise ValueError("Provide an HTTPS URL and a Hive operator token")

    def run(name, **inputs):
        req = urllib.request.Request(args.url.rstrip("/") + "/api/rpc/demand_engine/run",
                                     json.dumps(dict(id=name, input=inputs)).encode(),
                                     headers={"Content-Type": "application/json"})
        req.add_unredirected_header("X-Auth-Token", token)
        try:
            with urllib.request.urlopen(req, context=context, timeout=60) as response:
                reply = yaml.safe_load(response.read())
        except urllib.error.HTTPError as error:
            raise RuntimeError(f"{name} failed with HTTP {error.code}") from error
        if not reply.get("ok") or not reply["result"].get("ok"):
            raise RuntimeError(f"{name} failed. Inspect the Hive demand trace.")
        return reply["result"]["result"]

    return run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("submit", "status", "retry"))
    parser.add_argument("--url", required=True)
    parser.add_argument("--cert")
    parser.add_argument("--revision", default="HEAD")
    parser.add_argument("--ticket")
    parser.add_argument("--epoch", type=int)
    args = parser.parse_args()
    run = command(args, os.environ.get("HIVE_OPERATOR_TOKEN") or getpass("Hive operator token: "))
    if args.action == "retry":
        if not args.ticket or not args.epoch:
            parser.error("Retry requires the blocked ticket and epoch")
        result = run("nodes-patrol-control", ticket=args.ticket, retry=True, epoch=args.epoch)
        print(args.ticket, result["job"]["state"])
        return 0
    if args.revision != "HEAD" and not re.fullmatch("[a-f0-9]{7,40}", args.revision):
        parser.error("Use HEAD or a commit ID")

    def git(*values):
        return subprocess.check_output(["git", *values], cwd=ROOT).decode().strip()

    base = git("rev-parse", "--verify", args.revision + "^{commit}")
    policy = yaml.safe_load(git("show", base + ":ai_new/modules/agent/nodes/data/patrol.yaml"))
    specs = yaml.safe_load(git("show", base + ":scripts/patrol_targets.yaml"))
    project = policy["project"]
    ids = {f"patrol-{base[:10]}-{name}": name for name in specs}

    def send(message):
        target = ids[message]
        goal = f"Inspect {target} at {base[:10]}. " + specs[target]["task"]
        result = run("secretary-intake", project=project, msg_id=message, text=goal,
                     fields={"patrol": {"target": target, "base": base}})
        if result["entry"]["text"] != goal:
            raise RuntimeError(f"Message ID collision: {message}")
        print(message, "new" if result["created"] else "replay")

    if args.action == "submit":
        if git("rev-parse", "HEAD") != base:
            parser.error("Submit only the revision deployed on both nodes")
        with ThreadPoolExecutor(max_workers=len(ids)) as pool:
            list(pool.map(send, ids))
        return 0

    rows = run("secretary-index", project=project)["rows"]
    tickets = set()
    complete = True
    for message, target in ids.items():
        matches = [row for row in rows if row["msg_id"] == message]
        if len(matches) != 1 or matches[0]["status"] != "merged":
            print(message, "expected one merged receipt", [row["status"] for row in matches])
            complete = False
            continue
        tid = matches[0]["merged_ticket"]
        if not tid or tid in tickets:
            raise ValueError(f"Missing or repeated ticket for {message}")
        tickets.add(tid)
        job = run("nodes-patrol-control", ticket=tid)["job"]
        if job["base"] != base or job["target"] != target:
            raise ValueError(f"Scope mismatch for {tid}")
        history = job["history"]
        last = history[-1] if history else {}
        print(tid, target, job["state"], f"{len(history)}/{len(job['todos'])}",
              "epoch", job["epoch"], job.get("error", ""), last.get("commit", ""), last.get("candidate", ""))
        if job["state"] != "awaiting_review" or len(history) != len(job["todos"]):
            complete = False
    return 0 if complete else 1


if __name__ == "__main__":
    raise SystemExit(main())
