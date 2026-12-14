#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Check parity between CI and local verification.

Check four properties.

1. Every workflow entry point, test and script exists locally.
2. CI invokes scripts/run_tests.py and every gate_*.py unless a documented
      local exception gives a reason in docs/ci-parity-exceptions.md.
3. Shared gate scripts have matching SHA-256 content hashes.
4. All workflows parse successfully and the static gate matrix contains scripts.
      Report malformed YAML with the file, line and column.

Usage

    python scripts/gate_ci_parity.py
    python scripts/gate_ci_parity.py --root E:\\AI\\hive-ai

Exit with 0 for success, 1 for a mismatch or 2 for invalid arguments or repository layout.
"""
from __future__ import annotations

import argparse
import hashlib
import posixpath
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import yaml


GATE_LIKE_RE = re.compile(r"^(gate_.*\.py|audit_.*contract\.py)$")
SCRIPT_TOKEN_RE = re.compile(
    r"(?<![A-Za-z0-9_./-])scripts/[A-Za-z0-9_./-]+\.(?:py|sh)"
)
MATRIX_SCRIPT_RE = re.compile(r"script:\s*([A-Za-z0-9_.-]+\.py)")
PY_INVOKE_RE = re.compile(
    r"(?:^|[\s;&|])(?:python(?:3)?|py)\s+([A-Za-z0-9_./-]+\.py)"
)
UNITTEST_RE = re.compile(r"python(?:3)?\s+-m\s+unittest\s+([A-Za-z0-9_.-]+)")
EXCEPTION_RE = re.compile(
    r"^\s*[-*]\s*`(?P<path>scripts/[A-Za-z0-9_./-]+\.py)`"
    r".*?(?:Reason|理由)\s*[:：]\s*(?P<reason>.+?)\s*$",
    re.MULTILINE,
)
BULLET_WITH_SCRIPT_RE = re.compile(
    r"^\s*[-*]\s+.*?scripts/[A-Za-z0-9_./-]+\.py.*$",
    re.MULTILINE,
)


@dataclass(frozen=True)
class ParityResult:
    ci_items: dict[str, set[str]]
    local_items: dict[str, str | None]
    exceptions: dict[str, str]
    ci_missing: list[str]
    local_only: list[str]
    hash_mismatches: list[str]
    exception_errors: list[str]
    yaml_errors: list[str]
    common_gate_count: int

    @property
    def ok(self) -> bool:
        return not (
            self.ci_missing
            or self.local_only
            or self.hash_mismatches
            or self.exception_errors
            or self.yaml_errors
        )


def normalize_path(value: str) -> str:
    """Normalize workflow and command paths to repository-relative POSIX form."""
    value = value.replace("\\", "/").strip()
    value = posixpath.normpath(value)
    if value.startswith("./"):
        value = value[2:]
    return value


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def is_gate_like(path: str) -> bool:
    return bool(GATE_LIKE_RE.match(Path(path).name))


def extract_ci_items(root: Path) -> dict[str, set[str]]:
    """Read explicit scripts, test modules and entry points from the workflows."""
    workflows_dir = root / ".github" / "workflows"
    items: dict[str, set[str]] = {}

    def add(path: str, workflow: str) -> None:
        path = normalize_path(path)
        if not path or path == ".":
            return
        items.setdefault(path, set()).add(workflow)

    for workflow in sorted(workflows_dir.glob("*.yml")):
        text = workflow.read_text(encoding="utf-8")
        for match in SCRIPT_TOKEN_RE.finditer(text):
            add(match.group(0), workflow.name)
        for match in MATRIX_SCRIPT_RE.finditer(text):
            add("scripts/" + match.group(1), workflow.name)
        for match in PY_INVOKE_RE.finditer(text):
            add(match.group(1), workflow.name)
        for match in UNITTEST_RE.finditer(text):
            module = match.group(1)
            add("ai_new/modules/agent_test/private/%s.py" % module, workflow.name)

    return items


def discover_local_items(root: Path) -> dict[str, str | None]:
    """Collect the local test runner and gate scripts."""
    scripts_dir = root / "scripts"
    items: dict[str, str | None] = {}

    run_tests = scripts_dir / "run_tests.py"
    items["scripts/run_tests.py"] = (
        sha256_file(run_tests) if run_tests.is_file() else None
    )

    for path in sorted(scripts_dir.glob("gate_*.py")):
        if path.is_file():
            items["scripts/" + path.name] = sha256_file(path)

    return items


def parse_exceptions(root: Path, local_items: dict[str, str | None],
                     ci_items: dict[str, set[str]]) -> tuple[dict[str, str], list[str]]:
    """Parse and validate docs/ci-parity-exceptions.md."""
    doc_path = root / "docs" / "ci-parity-exceptions.md"
    errors: list[str] = []
    exceptions: dict[str, str] = {}

    if not doc_path.is_file():
        errors.append("Missing exception register at docs/ci-parity-exceptions.md")
        return exceptions, errors

    text = doc_path.read_text(encoding="utf-8")
    for match in EXCEPTION_RE.finditer(text):
        path = normalize_path(match.group("path"))
        reason = match.group("reason").strip()
        if path in exceptions:
            errors.append("Duplicate exception for %s" % path)
        if len(reason) < 8:
            errors.append("Explain the exception in at least eight characters for %s" % path)
        if path not in local_items:
            errors.append("Exception references an unknown local check %s" % path)
        if path in ci_items:
            errors.append("CI already invokes %s. Remove the expired exception." % path)
        exceptions[path] = reason

    for match in BULLET_WITH_SCRIPT_RE.finditer(text):
        line = match.group(0).strip()
        if not EXCEPTION_RE.match(line):
            errors.append("Expected a `scripts/...py` path and a Reason field in %s" % line)

    return exceptions, errors


def validate_workflow_yaml(root: Path) -> list[str]:
    """Require valid workflow YAML and a nonempty static gate matrix.

    A script name or a hash can match even when the workflow itself cannot run.
    Report syntax errors at the source. Missing ci.yml and an empty matrix are
    both failures.
    """
    workflows_dir = root / ".github" / "workflows"
    errors: list[str] = []
    if not workflows_dir.is_dir():
        return ["Missing workflow directory .github/workflows/"]

    ci_path = workflows_dir / "ci.yml"
    if not ci_path.is_file():
        errors.append("Missing workflow .github/workflows/ci.yml")

    ci_doc: object = None
    for workflow in sorted(workflows_dir.glob("*.yml")):
        rel = ".github/workflows/" + workflow.name
        try:
            doc = yaml.safe_load(workflow.read_text(encoding="utf-8"))
        except yaml.YAMLError as exc:
            mark = getattr(exc, "problem_mark", None)
            location = ("%s:%d:%d" % (rel, mark.line + 1, mark.column + 1)
                        if mark is not None else rel)
            problem = getattr(exc, "problem", None) or str(exc).splitlines()[0]
            errors.append("%s: %s" % (location, problem))
            continue
        if workflow.name == "ci.yml":
            ci_doc = doc

    if ci_doc is not None:
        errors.extend(_validate_static_matrix(ci_doc))
    return errors


def _validate_static_matrix(ci_doc: object) -> list[str]:
    """Require a nonempty script list at jobs.static.strategy.matrix.gate."""
    rel = ".github/workflows/ci.yml"
    if not isinstance(ci_doc, dict):
        return ["%s: expected a top-level YAML mapping" % rel]
    jobs = ci_doc.get("jobs")
    static = jobs.get("static") if isinstance(jobs, dict) else None
    strategy = static.get("strategy") if isinstance(static, dict) else None
    matrix = strategy.get("matrix") if isinstance(strategy, dict) else None
    gate = matrix.get("gate") if isinstance(matrix, dict) else None
    if gate is None:
        return ["%s: missing jobs.static.strategy.matrix.gate" % rel]
    if not isinstance(gate, list) or not gate:
        return ["%s: static.matrix.gate must list at least one check" % rel]
    errors: list[str] = []
    for index, item in enumerate(gate):
        script = item.get("script") if isinstance(item, dict) else None
        if not isinstance(script, str) or not script.strip():
            errors.append("%s: static.matrix.gate item %d needs a valid script field"
                          % (rel, index + 1))
    return errors


def evaluate(root: Path) -> ParityResult:
    ci_items = extract_ci_items(root)
    local_items = discover_local_items(root)
    exceptions, exception_errors = parse_exceptions(root, local_items, ci_items)
    yaml_errors = validate_workflow_yaml(root)

    ci_missing = sorted(path for path in ci_items if not (root / path).is_file())
    local_only = sorted(
        path for path in local_items
        if path not in ci_items and path not in exceptions
    )

    hash_mismatches: list[str] = []
    ci_gates_by_name: dict[str, list[tuple[str, str]]] = {}
    local_gates_by_name: dict[str, list[tuple[str, str]]] = {}

    for path in ci_items:
        if is_gate_like(path) and (root / path).is_file():
            ci_gates_by_name.setdefault(Path(path).name, []).append(
                (path, sha256_file(root / path))
            )
    for path, digest in local_items.items():
        if is_gate_like(path) and digest is not None:
            local_gates_by_name.setdefault(Path(path).name, []).append((path, digest))

    common_gate_count = 0
    for name in sorted(set(ci_gates_by_name) & set(local_gates_by_name)):
        local_copies = local_gates_by_name[name]
        ci_copies = ci_gates_by_name[name]
        common_gate_count += len({path for path, _ in ci_copies} & {path for path, _ in local_copies})
        for ci_path, ci_digest in ci_copies:
            for local_path, local_digest in local_copies:
                if ci_digest != local_digest:
                    hash_mismatches.append(
                        "%s (CI sha256=%s) vs %s (local sha256=%s)"
                        % (ci_path, ci_digest[:16], local_path, local_digest[:16])
                    )

    return ParityResult(
        ci_items=ci_items,
        local_items=local_items,
        exceptions=exceptions,
        ci_missing=ci_missing,
        local_only=local_only,
        hash_mismatches=hash_mismatches,
        exception_errors=exception_errors,
        yaml_errors=yaml_errors,
        common_gate_count=common_gate_count,
    )


def print_result(root: Path, result: ParityResult) -> None:
    print("CI parity for %s" % root)
    print("=" * 72)

    print("[%s] CI entry points on disk. Total %d, missing %d"
          % ("PASS" if not result.ci_missing else "FAIL",
             len(result.ci_items), len(result.ci_missing)))
    if result.ci_missing:
        print("  Referenced by CI but missing locally:")
        for path in result.ci_missing:
            workflows = ", ".join(sorted(result.ci_items[path]))
            print("    - %s <- %s" % (path, workflows))

    print("[%s] Local checks run by CI or registered as exceptions. Total %d, unregistered %d"
          % ("PASS" if not result.local_only and not result.exception_errors else "FAIL",
             len(result.local_items), len(result.local_only)))
    if result.local_only:
        print("  Local checks missing from CI and the exception register:")
        for path in result.local_only:
            print("    - %s" % path)
    if result.exception_errors:
        print("  Exception register errors:")
        for error in result.exception_errors:
            print("    - %s" % error)

    print("[%s] Shared gate hashes. Total %d, mismatches %d"
          % ("PASS" if not result.hash_mismatches else "FAIL",
             result.common_gate_count, len(result.hash_mismatches)))
    if result.hash_mismatches:
        print("  Hash mismatches:")
        for item in result.hash_mismatches:
            print("    - %s" % item)

    print("[%s] Workflow syntax and static matrix. Errors %d"
          % ("PASS" if not result.yaml_errors else "FAIL", len(result.yaml_errors)))
    if result.yaml_errors:
        print("  YAML or matrix errors:")
        for error in result.yaml_errors:
            print("    - %s" % error)

    print("=" * 72)
    if result.ok:
        print("PASS. All four parity checks passed.")
    else:
        print("FAIL. Resolve the reported scope, hash, exception or workflow errors.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Compare CI workflows with the local test and gate inventory.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Example: python scripts/gate_ci_parity.py --root .",
    )
    parser.add_argument(
        "--root",
        default=str(Path(__file__).resolve().parents[1]),
        help="Repository root. Defaults to the parent of the scripts directory.",
    )
    args = parser.parse_args(argv)

    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    root = Path(args.root).resolve()
    if not root.is_dir() or not (root / ".github" / "workflows").is_dir():
        print("Expected a repository root containing .github/workflows at %s" % root,
              file=sys.stderr)
        return 2

    result = evaluate(root)
    print_result(root, result)
    return 0 if result.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
