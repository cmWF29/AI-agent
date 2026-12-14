"""Check execution contracts independently of the generated inventory."""
import ast
import datetime
import hashlib
import json
from pathlib import Path
import base64
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
import sys

from ci_static import inspect_matrix, workflow

ROOT = Path(__file__).resolve().parents[1]
PACKET = ROOT / "docs/reports/2026-12-13-meta"
STATIC = "python3 scripts/ci_static.py ${{ matrix.gate.script }}"
CALLS = {
    "static": [STATIC],
    "governance": [
        "python3 scripts/gen_governance_registry.py --check",
        "python3 scripts/verify_governance.py --suite first --json --out /tmp/gov-first.json",
        "python3 scripts/verify_governance.py --suite all --json --out /tmp/gov-all.json",
        "python3 scripts/verify_governance.py --prove"],
    "coverage": ["python3 scripts/gate_skips.py",
                 "python3 scripts/gate_diff_coverage.py --data-file /tmp/allcov/.coverage"],
    "mutation": ["python3 scripts/gate_mutation_discrimination.py --sample 5"],
}


def workflow_errors():
    doc = workflow()
    events = doc.get("on", doc.get(True)) or {}
    jobs = doc["jobs"]
    errors = []
    if not {"push", "pull_request"} <= set(events):
        errors.append("event-missing")
    version = (ROOT / ".python-version").read_text().strip()
    if version != "%d.%d" % sys.version_info[:2]:
        errors.append("version-drift")
    for name, job in jobs.items():
        installs = [s["with"]["python-version"] for s in job["steps"]
                    if s.get("uses", "").startswith("actions/setup-python@")]
        if installs != [version]:
            errors.append("version-drift " + name)
    for name, commands in CALLS.items():
        job = jobs[name]
        steps = job["steps"]
        if "if" in job or job.get("continue-on-error"):
            errors.append("disabled-job " + name)
        if name == "static" and not any(s.get("uses", "").startswith("actions/checkout@")
                                        and s.get("with", {}).get("fetch-depth") == 0 for s in steps):
            errors.append("history-missing")
        for cmd in commands:
            if sum(s.get("run", "").strip() == cmd and not s.get("continue-on-error")
                   and not s.get("shell") and s.get("if") == ("always()" if cmd.endswith("--prove") else None)
                   for s in steps) != 1:
                errors.append("disabled-command " + cmd)
    coverage = "python scripts/gate_coverage.py --data-file /tmp/allcov/.coverage 2>&1 | tee /tmp/gatecov.log"
    if not any(s.get("run", "").strip().splitlines()[-1:] == [coverage] and "set -o pipefail" in s["run"].splitlines() and not s.get("if") and not s.get("continue-on-error")
               for s in jobs["coverage"]["steps"]):
        errors.append("disabled-command coverage")
    gates, problems = inspect_matrix(doc)
    errors.extend(problems)
    if {g["script"] for g in gates if g.get("range")} != {"gate_change_coupling.py", "gate_evidence_change.py"}:
        errors.append("range-drift")
    if any(e.startswith(("disabled-job static", "disabled-command " + STATIC)) for e in errors):
        errors.append("skipped-jobs " + ", ".join(g["script"] for g in gates))
    return errors


def review_errors(ids):
    review = json.loads((ROOT / "scripts/governance-review.json").read_text(encoding="utf8"))
    key = Ed25519PublicKey.from_public_bytes(base64.b64decode("WdbP6A7BXce3g+3v9vR0hHhZAMF1g82EnXUuMdVua0o="))
    try:
        sig = base64.b64decode(review.pop("signature"))
        key.verify(sig, json.dumps(review, sort_keys=True, ensure_ascii=False).encode())
    except (KeyError, InvalidSignature, ValueError):
        return ["invalid-review-signature"]
    source = ast.parse((ROOT / "scripts/verify_governance.py").read_text(encoding="utf8"))
    verifier = (ROOT / 'scripts/verify_governance.py').read_text(encoding='utf8')
    functions = {f.name.upper(): hashlib.sha256(ast.dump(f).encode()).hexdigest()
                 for f in source.body if isinstance(f, ast.FunctionDef)}
    errors = []
    if hashlib.sha256(verifier.encode()).hexdigest() != review.get("verifier_sha256"):
        errors.append("unapproved-verifier")
    dispatcher = (ROOT / "scripts/ci_static.py").read_text(encoding="utf8")
    if review.get("ci_static") != hashlib.sha256(dispatcher.encode()).hexdigest():
        errors.append("unapproved-dispatcher")
    declared, _ = inspect_matrix(workflow())
    actual = {g["script"]: g for g in declared}
    approved = review["static"]
    for script in sorted(approved.keys() | actual.keys()):
        if script not in actual:
            errors.append("missing-job " + script)
        elif json.dumps(approved.get(script), sort_keys=True) != json.dumps(actual[script], sort_keys=True):
            errors.append("unapproved-job " + script)
    if not review.get("reviewer") or not review.get("basis"):
        errors.append("missing-review")
    raw = (PACKET / "cases.tsv").read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != review["cases"]:
        errors.append("unapproved-cases")
    for cid in ids:
        if not functions.get(cid) or functions[cid] != review["functions"].get(cid):
            errors.append("unapproved-scenario " + cid)
    return errors


def check(doc, suite='all'):
    errors = workflow_errors()
    from local_governance_trace import collect
    try:
        if not collect()["ok"]:
            errors.append("local-dispatch-drift")
    except SystemExit as exc:
        # precheck rejects unsupported expansion before launching a local child.
        errors.append("local-dispatch-refused " + str(exc))
    today = datetime.date.today()
    for gate in doc["gates"]:
        if gate["exception"]:
            expires = gate["exception_expires"]
            if not expires or datetime.date.fromisoformat(expires) <= today:
                errors.append("expired-exception " + gate["id"])
    errors.extend(review_errors(set(doc["suites"][suite]) | {"G04"}))
    return errors
