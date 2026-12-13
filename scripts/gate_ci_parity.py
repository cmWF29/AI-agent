#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CI 与本地门禁清单一致性自检。

四条判据：

1. CI 工作流显式调用的测试命令、门禁脚本和其它 Python/Shell 入口，本地仓库必须存在。
2. 本地规范清单（``scripts/run_tests.py`` 与 ``scripts/gate_*.py``）必须被 CI 调用；
   确属本地专属的项目必须登记在 ``docs/ci-parity-exceptions.md``，且每条都要有理由。
3. CI 与本地共同调用的 gate 脚本必须按内容 SHA-256 一致，防止 CI 引用旧副本或分叉副本。
4. 所有工作流 YAML 必须能被 ``yaml.safe_load`` 解析，且 ci.yml 的 static.matrix.gate
   为非空脚本清单；语法错误定位到 file:line:col，防止“自检绿、CI 死”。

用法：

    python scripts/gate_ci_parity.py
    python scripts/gate_ci_parity.py --root E:\\AI\\hive-ai

退出码：0 = 四条判据全绿；1 = 存在不一致；2 = 参数或仓库结构错误。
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
    r".*?理由\s*[:：]\s*(?P<reason>.+?)\s*$",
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
    """把工作流/命令里的路径统一成仓库相对 POSIX 路径。"""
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
    """从 .github/workflows/*.yml 提取显式脚本、测试模块和入口命令。"""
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
    """本地规范清单：统一测试入口 + 全部 gate_*.py。"""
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
    """解析并校验 docs/ci-parity-exceptions.md。"""
    doc_path = root / "docs" / "ci-parity-exceptions.md"
    errors: list[str] = []
    exceptions: dict[str, str] = {}

    if not doc_path.is_file():
        errors.append("缺少登记表：docs/ci-parity-exceptions.md")
        return exceptions, errors

    text = doc_path.read_text(encoding="utf-8")
    for match in EXCEPTION_RE.finditer(text):
        path = normalize_path(match.group("path"))
        reason = match.group("reason").strip()
        if path in exceptions:
            errors.append("例外重复登记：%s" % path)
        if len(reason) < 8:
            errors.append("例外理由过短（至少 8 个字符）：%s" % path)
        if path not in local_items:
            errors.append("例外指向不存在的本地清单项目：%s" % path)
        if path in ci_items:
            errors.append("例外已失效：%s 已被 CI 调用，不能再登记为本地专属" % path)
        exceptions[path] = reason

    for match in BULLET_WITH_SCRIPT_RE.finditer(text):
        line = match.group(0).strip()
        if not EXCEPTION_RE.match(line):
            errors.append("例外条目缺少合法的 `scripts/...py` 路径或「理由：」字段：%s" % line)

    return exceptions, errors


def validate_workflow_yaml(root: Path) -> list[str]:
    """判据④：工作流必须能被 yaml.safe_load 解析，ci.yml 的 static 矩阵必须非空。

    只做脚本名/hash 正则比对发现不了 YAML 载体本身损坏（曾出现“自检绿、CI 死”），
    因此这里真正解析语法，并把错误定位到具体 file:line:col；缺 ci.yml 或空矩阵一律红，
    不允许缺输入时静默通过。
    """
    workflows_dir = root / ".github" / "workflows"
    errors: list[str] = []
    if not workflows_dir.is_dir():
        return ["缺少工作流目录：.github/workflows/"]

    ci_path = workflows_dir / "ci.yml"
    if not ci_path.is_file():
        errors.append("缺少 CI 工作流：.github/workflows/ci.yml")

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
    """ci.yml 的 jobs.static.strategy.matrix.gate 必须是非空脚本清单。"""
    rel = ".github/workflows/ci.yml"
    if not isinstance(ci_doc, dict):
        return ["%s: 顶层必须是 YAML 映射" % rel]
    jobs = ci_doc.get("jobs")
    static = jobs.get("static") if isinstance(jobs, dict) else None
    strategy = static.get("strategy") if isinstance(static, dict) else None
    matrix = strategy.get("matrix") if isinstance(strategy, dict) else None
    gate = matrix.get("gate") if isinstance(matrix, dict) else None
    if gate is None:
        return ["%s: 缺少 jobs.static.strategy.matrix.gate 矩阵定义" % rel]
    if not isinstance(gate, list) or not gate:
        return ["%s: static.matrix.gate 必须是非空列表（空矩阵等于 CI 空跑）" % rel]
    errors: list[str] = []
    for index, item in enumerate(gate):
        script = item.get("script") if isinstance(item, dict) else None
        if not isinstance(script, str) or not script.strip():
            errors.append("%s: static.matrix.gate 第 %d 项缺少合法 script 字段"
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
                        "%s（CI sha256=%s） vs %s（本地 sha256=%s）"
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
    print("CI/本地一致性门禁：%s" % root)
    print("=" * 72)

    print("[%s] 判据① CI 项本地存在：CI 项 %d 个，缺失 %d 个"
          % ("PASS" if not result.ci_missing else "FAIL",
             len(result.ci_items), len(result.ci_missing)))
    if result.ci_missing:
        print("  CI 独有（CI 引用但本地缺失）：")
        for path in result.ci_missing:
            workflows = ", ".join(sorted(result.ci_items[path]))
            print("    - %s <- %s" % (path, workflows))

    print("[%s] 判据② 本地项均在 CI 或已登记本地专属：本地项 %d 个，未登记 %d 个"
          % ("PASS" if not result.local_only and not result.exception_errors else "FAIL",
             len(result.local_items), len(result.local_only)))
    if result.local_only:
        print("  本地独有（本地有但 CI 未调用且未登记例外）：")
        for path in result.local_only:
            print("    - %s" % path)
    if result.exception_errors:
        print("  例外登记表错误：")
        for error in result.exception_errors:
            print("    - %s" % error)

    print("[%s] 判据③ 共同 gate 脚本 hash 一致：共同路径 %d 个，不一致 %d 个"
          % ("PASS" if not result.hash_mismatches else "FAIL",
             result.common_gate_count, len(result.hash_mismatches)))
    if result.hash_mismatches:
        print("  hash 不一致：")
        for item in result.hash_mismatches:
            print("    - %s" % item)

    print("[%s] 判据④ 工作流 YAML 可解析且 ci.yml static 矩阵非空：错误 %d 个"
          % ("PASS" if not result.yaml_errors else "FAIL", len(result.yaml_errors)))
    if result.yaml_errors:
        print("  YAML 解析/矩阵错误：")
        for error in result.yaml_errors:
            print("    - %s" % error)

    print("=" * 72)
    if result.ok:
        print("结论：PASS（四条判据均满足）")
    else:
        print("结论：FAIL（存在 CI 独有 / 本地独有 / hash 不一致 / 例外登记错误 / YAML 解析或矩阵错误）")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="校验 CI 工作流与本地测试/门禁清单的一致性。",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="示例：python scripts/gate_ci_parity.py --root E:\\AI\\hive-ai",
    )
    parser.add_argument(
        "--root",
        default=str(Path(__file__).resolve().parents[1]),
        help="仓库根目录；默认为本脚本上一级目录。",
    )
    args = parser.parse_args(argv)

    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    root = Path(args.root).resolve()
    if not root.is_dir() or not (root / ".github" / "workflows").is_dir():
        print("错误：--root 不是包含 .github/workflows 的仓库根目录：%s" % root,
              file=sys.stderr)
        return 2

    result = evaluate(root)
    print_result(root, result)
    return 0 if result.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
