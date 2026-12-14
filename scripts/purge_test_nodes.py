"""Clean up E2E load tests by removing only e2e-node-* nodes, assignments, leases, backups and migration records.

Use control plane YAML and CAS locking conventions to replace the entire ledger atomically. Preserve
dev-node-1, dev-node-2 and their leases. Perform a dry run by default and write only with --apply.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import yaml

STATE = Path(__file__).resolve().parents[1] / "ai_new/modules/agent/nodes/data/registry.json"
PREFIX = "e2e-node-"


def purge(state: dict) -> tuple[dict, dict]:
    nodes = dict(state.get("nodes") or {})
    leases = dict(state.get("leases") or {})
    backups = dict(state.get("backups") or {})
    migrations = list(state.get("migrations") or [])

    doomed_nodes = [nid for nid in nodes if str(nid).startswith(PREFIX)]
    doomed_projects = [pid for pid, row in leases.items()
                       if str((row or {}).get("node") or "").startswith(PREFIX)]
    for nid in doomed_nodes:
        nodes.pop(nid, None)
    for pid in doomed_projects:
        leases.pop(pid, None)
        backups.pop(pid, None)
    kept_migrations = []
    dropped_mig = 0
    for m in migrations:
        row = m or {}
        if (str(row.get("from_node") or "").startswith(PREFIX)
                or str(row.get("to_node") or "").startswith(PREFIX)):
            dropped_mig += 1
            continue
        kept_migrations.append(row)
    state["nodes"] = nodes
    state["leases"] = leases
    state["backups"] = backups
    state["migrations"] = kept_migrations
    return state, {"nodes_removed": doomed_nodes, "projects_removed": doomed_projects,
                   "migrations_removed": dropped_mig,
                   "left_nodes": sorted(nodes), "left_leases": sorted(leases)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args(argv)
    state = yaml.safe_load(STATE.read_text()) or {}
    _, report = purge(state)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if args.apply:
        tmp = STATE.with_suffix(".json.tmp")
        tmp.write_text(yaml.safe_dump(state, allow_unicode=True, sort_keys=True))
        os.chmod(tmp, 0o600)
        os.replace(tmp, STATE)
        print("applied", STATE)
    else:
        print("dry-run（加 --apply 才落盘）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
