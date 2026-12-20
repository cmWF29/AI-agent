"""Run the independent acceptance manifest without loading live ticket data."""
import argparse
from pathlib import Path
import sys
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent / "private"


def checks():
    path = HERE.parent / "data/checks.yaml"
    rows = yaml.safe_load(path.read_text(encoding="utf-8"))["checks"]
    seen = set()
    for row in rows:
        for key in ("id", "module", "title", "kind", "expect", "on_failure", "forbidden_fix"):
            if not isinstance(row.get(key), str) or not row[key].strip():
                raise ValueError(f"{path}: missing {key} in {row.get('id')}")
        if row["id"] in seen:
            raise ValueError(f"{path}: duplicate check {row['id']}")
        seen.add(row["id"])
    return [row for row in rows if row.get("enabled", True)]


def test_names(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from test_names(item)
        else:
            yield item.id().rsplit(".", 1)[-1]


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", action="append")
    ids = parser.parse_args(argv).only
    for path in (ROOT, HERE):
        if str(path) not in sys.path:
            sys.path.insert(0, str(path))
    available = {row["id"]: row for row in checks()}
    selected = ids or list(available)
    if not selected or len(set(selected)) != len(selected) or set(selected) - available.keys():
        print("Select distinct enabled checks from", ", ".join(available))
        return 2
    failures = []
    count = 0
    skipped = 0
    for key in selected:
        row = available[key]
        print(f"\n[{key}] {row['title']}", flush=True)
        suite = unittest.defaultTestLoader.loadTestsFromName(row["module"])
        names = set(test_names(suite))
        missing = {case["test"] for case in row.get("cases", [])} - names
        if not names or missing:
            print(f"Empty suite or missing cases in {row['module']}: {sorted(missing)}")
        else:
            result = unittest.TextTestRunner(verbosity=1).run(suite)
            count += result.testsRun
            skipped += len(result.skipped)
            if result.wasSuccessful() and result.testsRun > len(result.skipped):
                continue
        failures.append(key)
        print("Affected demands", ", ".join(row["demands"]) or row["module"])
        print("Expected", row["expect"])
        print(row["on_failure"], row["forbidden_fix"])
        print("Repeat with python test_start.py --only", key)
    print(f"{len(selected)} checks, {count} cases, {skipped} skipped, failed {failures}")
    return int(bool(failures))
