#!/usr/bin/env python3
"""Check public facades and the aggregate private pure-function floor.

Read thresholds and globs from scripts/coverage.json. See ADR 0008 for the
adopted baseline. Total project coverage is informational under current settings.
The changed-line gate runs separately. Missing data, unreadable reports and
threshold failures exit with status 1.

python scripts/gate_coverage.py --data-file .coverage --config scripts/coverage.json
python scripts/gate_coverage.py --min-api-line 100 --min-api-branch 100
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from gate_semantics import problem  # noqa: E402

DEFAULT_CONFIG = ROOT / "scripts" / "coverage.json"
DEFAULT_DATA = ROOT / ".coverage"
OMIT = "*/agent_test/*,*/web/data/console/assets/*"


def _load_config(path: Path) -> dict:
    if not path.is_file():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001 - Broken configuration must fail explicitly.
        raise SystemExit("Cannot read coverage configuration %s: %s" % (path, exc))


def _report(data_file: Path, out_json: Path) -> dict:
    cmd = [sys.executable, "-m", "coverage", "json",
           "--data-file=%s" % data_file, "--omit=%s" % OMIT,
           "-o", str(out_json)]
    proc = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError((proc.stdout or "") + (proc.stderr or ""))
    return json.loads(out_json.read_text(encoding="utf-8"))


def _pct(num: int, den: int) -> float:
    return 100.0 * num / den if den else 100.0


def _rel(path: str) -> str:
    return path.replace(str(ROOT) + os.sep, "").replace(os.sep, "/")


def scope_totals(files: dict, globs: list[str]) -> dict:
    """Aggregate line and branch coverage for the selected globs."""
    row = {"files": 0, "lines": 0, "covered": 0, "branches": 0, "branches_covered": 0}
    for path, rec in files.items():
        rel = _rel(path)
        if "agent_test/" in rel or "/assets/" in rel:
            continue
        if not any(fnmatch.fnmatch(rel, g) for g in globs):
            continue
        s = rec.get("summary", {}) or {}
        row["files"] += 1
        row["lines"] += int(s.get("num_statements") or 0)
        row["covered"] += int(s.get("covered_lines") or 0)
        row["branches"] += int(s.get("num_branches") or 0)
        row["branches_covered"] += int(s.get("covered_branches") or 0)
    return row


def scope_gaps(files: dict, globs: list[str], limit: int = 40) -> list[tuple]:
    gaps = []
    for path, rec in files.items():
        rel = _rel(path)
        if "agent_test/" in rel or "/assets/" in rel:
            continue
        if not any(fnmatch.fnmatch(rel, g) for g in globs):
            continue
        s = rec.get("summary") or {}
        ml, mb = int(s.get("missing_lines") or 0), int(s.get("missing_branches") or 0)
        if ml or mb:
            gaps.append((ml + mb, rel, ml, mb))
    return sorted(gaps, reverse=True)[:limit]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-file", default=str(DEFAULT_DATA))
    ap.add_argument("--config", default=str(DEFAULT_CONFIG))
    ap.add_argument("--min-api-line", type=float)
    ap.add_argument("--min-api-branch", type=float)
    args = ap.parse_args(argv)

    cfg = _load_config(Path(args.config))
    globs = cfg.get("api_globs") or ["ai_new/modules/*/*/__init__.py"]
    min_api_line = (args.min_api_line if args.min_api_line is not None
                    else float(cfg.get("api_line", 100)))
    min_api_branch = (args.min_api_branch if args.min_api_branch is not None
                      else float(cfg.get("api_branch", 100)))

    data_file = Path(args.data_file)
    if not data_file.is_file():
        print(problem(
            "Coverage input %s is missing" % data_file,
            "Without measured coverage there is no evidence that the suite exercised "
            "the public API.",
            evidence=[str(data_file)],
            do="Collect branch coverage with python scripts/run_tests.py --coverage, then rerun this check.",
            forbid="Skipping the gate, reusing stale data or setting thresholds to zero."))
        return 1
    with tempfile.NamedTemporaryFile(prefix="hive-cov-", suffix=".json", delete=False) as tfh:
        out_json = Path(tfh.name)
    try:
        report = _report(data_file, out_json)
    except Exception as exc:  # noqa: BLE001
        print("Cannot read the coverage report: %s" % exc)
        return 1
    finally:
        out_json.unlink(missing_ok=True)

    files = report.get("files") or {}
    totals = report.get("totals") or {}
    api = scope_totals(files, globs)
    if api["files"] == 0:
        print("No public facade files matched %s. Check the measured paths and API globs." % globs)
        return 1
    api_line = _pct(api["covered"], api["lines"])
    api_branch = _pct(api["branches_covered"], api["branches"])

    total_line = _pct(int(totals.get("covered_lines") or 0), int(totals.get("num_statements") or 0))
    total_branch = _pct(int(totals.get("covered_branches") or 0), int(totals.get("num_branches") or 0))

    # ADR 0008 applies to pure functions and state machines.
    # Exercise them through public calls. Exclude private assembly and I/O.
    pure_globs = cfg.get("private_pure_globs") or []
    min_pure_line = float(cfg.get("private_pure_line") or 0)
    min_pure_branch = float(cfg.get("private_pure_branch") or 0)
    pure = scope_totals(files, pure_globs) if pure_globs else {
        "files": 0, "lines": 0, "covered": 0, "branches": 0, "branches_covered": 0}
    pure_line = _pct(pure["covered"], pure["lines"])
    pure_branch = _pct(pure["branches_covered"], pure["branches"])

    bad, pure_bad = [], []
    if api_line < min_api_line:
        bad.append("Public API lines %.1f%% < %.0f%%" % (api_line, min_api_line))
    if api["branches"] and api_branch < min_api_branch:
        bad.append("Public API branches %.1f%% < %.0f%%" % (api_branch, min_api_branch))
    if int(totals.get("num_branches") or 0) == 0:
        bad.append("Missing branch data. Start coverage with --branch.")
    if pure_globs and pure["files"] == 0:
        pure_bad.append("No private pure files matched %s" % pure_globs)
    if pure["lines"] and pure_line < min_pure_line:
        pure_bad.append("Private pure lines %.1f%% < %.0f%%" % (pure_line, min_pure_line))
    if pure["branches"] and pure_branch < min_pure_branch:
        pure_bad.append("Private pure branches %.1f%% < %.0f%%" % (pure_branch, min_pure_branch))

    print("Public API lines %.1f%% (minimum %.0f%%), branches %.1f%% (minimum %.0f%%), files %d"
          % (api_line, min_api_line, api_branch, min_api_branch, api["files"]))
    if pure_globs:
        print("Private pure lines %.1f%% (minimum %.0f%%), branches %.1f%% (minimum %.0f%%), files %d"
              % (pure_line, min_pure_line, pure_branch, min_pure_branch, pure["files"]))
    print("Overall, informational only. Lines %.1f%%, branches %.1f%%" % (total_line, total_branch))
    if pure_bad:
        gaps = scope_gaps(files, pure_globs)
        print(problem(
            "Private pure coverage failed. Lines %.1f%%, branches %.1f%%, required %.0f%% and %.0f%%"
            % (pure_line, pure_branch, min_pure_line, min_pure_branch),
            "Private state machines implement assignment, freezing, idempotency and concurrency. "
            "Exercise their branches through the module API. "
            "Full facade coverage alone can miss a transition.",
            evidence=pure_bad + ["%s lacks %d lines and %d branches" % (rel, ml, mb) for _, rel, ml, mb in gaps],
            do="Add an API case for the missing success, failure, concurrency, recovery or multi-node branch. "
               "Then run python scripts/run_tests.py --coverage.",
            forbid="Narrowing private_pure_globs, lowering thresholds, suppressing coverage, "
                   "moving logic to ignored files, calling private functions directly or substituting an expectation."))
        return 1
    if bad:
        gaps = scope_gaps(files, globs)
        print(problem(
            "Public API coverage failed. Lines %.1f%%, branches %.1f%%, required %.0f%% and %.0f%%"
            % (api_line, api_branch, min_api_line, min_api_branch),
            "The module facade exposes the external behavior. "
            "Verify each uncovered path through its public entry point. "
            "A missing branch may indicate a contract the suite never exercised.",
            evidence=bad + ["%s lacks %d lines and %d branches" % (rel, ml, mb) for _, rel, ml, mb in gaps],
            do="Add public behavior cases for success, failure, concurrency, recovery or multiple nodes. "
               "Then run python scripts/run_tests.py --coverage.",
            forbid="Narrowing api_globs, lowering thresholds, suppressing coverage, "
                   "testing private functions directly or counting an expectation as a measurement."))
        return 1
    print("Coverage meets the configured thresholds.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
