"""One matrix job, with event provenance and the exact child argv on stderr."""
from collections import Counter
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys

import yaml
from lib.gitdiff import plan_ci_range

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/ci.yml"


class WorkflowLoader(yaml.SafeLoader):
    """Ambiguous workflow keys must never silently hide a job or a condition."""

    def construct_mapping(self, node, deep=False):
        mapping = super().construct_mapping(node, deep)
        if len(node.value) != len(mapping):
            raise ValueError("duplicate-workflow-key at line %s" % (node.start_mark.line + 1))
        return mapping


def workflow(path=WORKFLOW):
    return yaml.load(path.read_text(encoding="utf8"), Loader=WorkflowLoader)


def inspect_matrix(doc):
    """Only the reviewed one-axis matrix is executable. Reject every other expansion."""
    matrix_doc = doc["jobs"]["static"]["strategy"]["matrix"]
    if not isinstance(matrix_doc, dict) or not isinstance(matrix_doc.get("gate"), list):
        raise ValueError("invalid-static-matrix")
    rows = matrix_doc["gate"]
    if not rows or any(not isinstance(row, dict) or not isinstance(row.get("script"), str)
                       or not row["script"] for row in rows):
        raise ValueError("invalid-static-gate")
    errors = []
    for key, value in matrix_doc.items():
        if key == "gate":
            continue
        errors.append("unsupported-static-matrix " + str(key))
        if key == "exclude" and isinstance(value, list):
            for clause in value:
                if not isinstance(clause, dict):
                    continue
                target = clause.get("gate")
                if isinstance(target, dict):
                    for row in rows:
                        if all(row.get(k) == v for k, v in target.items()):
                            errors.append("excluded-job " + row["script"])
                else:
                    errors.append("unverified-exclusion " + json.dumps(clause, ensure_ascii=False))
    for script, count in Counter(row["script"] for row in rows).items():
        if count != 1:
            errors.append("duplicate-job %s x%d" % (script, count))
    return rows, errors


def matrix(path=WORKFLOW):
    rows, errors = inspect_matrix(workflow(path))
    if errors:
        raise ValueError("; ".join(errors))
    return rows


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def main(script):
    version = (ROOT / ".python-version").read_text().strip()
    if version != "%d.%d" % sys.version_info[:2]:
        print("version-drift", file=sys.stderr)
        return 2
    gate, = [row for row in matrix() if row["script"] == script]
    if Path(script).name != script or not script.endswith(".py"):
        return 2
    cmd = [sys.executable, "-B", "scripts/" + script, *shlex.split(gate.get("args", ""))]
    if gate.get("range"):
        payload = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf8"))
        head = os.environ["GITHUB_SHA"]
        event = os.environ["GITHUB_EVENT_NAME"]
        if git("rev-parse", "HEAD") != head or (event == "push" and payload.get("after") != head):
            print("head-mismatch", file=sys.stderr)
            return 2
        payload["head_sha"] = head
        scope = plan_ci_range(ROOT, {"event_name": event, "payload": payload},
                              shallow=git("rev-parse", "--is-shallow-repository") != "false")
        print(json.dumps(scope), file=sys.stderr)
        if not scope["ok"]:
            return 2
        cmd.extend(["--base", scope["base"], "--head", scope["head"]])
    print(json.dumps({"argv": cmd}), file=sys.stderr, flush=True)
    return subprocess.call(cmd, cwd=ROOT)


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1]))
    except (OSError, KeyError, ValueError, subprocess.CalledProcessError) as exc:
        print(exc, file=sys.stderr)
        sys.exit(2)
