#!/usr/bin/env python3
"""三方依赖机械比对。

三路输入：
1. 代码实际 import 的第三方包；
2. 需求 yaml 中 ``Q.dep.*`` 答案块声明的依赖；
3. requirements*.txt / pyproject.toml / 依赖 lock 文件中的清单条目。

判定：
- undeclared：代码使用，但需求答案块未声明；
- missing：需求声明，但依赖清单没有；
- redundant：依赖清单有，但代码没有 import（只提示，不判红）；
- conflict：Python 版本区间与运行时下限冲突。

退出码：undeclared / missing / conflict 任一非零时为 1；redundant 不影响退出码。
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import re
import sys
import tempfile
import tomllib
import warnings
from dataclasses import dataclass, field
from importlib import metadata
from pathlib import Path
from typing import Iterable

DEFAULT_RUNTIME_MIN = (3, 13, 0)
DEMAND_DIR_REL = Path("ai_new/modules/agent_common/demand_engine/data/demands")
EXCLUDE_DIRS = {
    ".git",
    "__pycache__",
    ".venv",
    "venv",
    "node_modules",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "build",
    "dist",
    ".cov-tmp",
    "_archive",
    "data",
}
# 需求与清单本身可能位于 data/ 目录；代码扫描排除运行时 data，但需求/清单发现不能排除。
NON_DATA_EXCLUDE_DIRS = EXCLUDE_DIRS - {"data"}
KNOWN_LOCK_NAMES = {
    "poetry.lock",
    "pipfile.lock",
    "uv.lock",
    "pdm.lock",
    "conda-lock.yml",
}
FAMILY_DEP_KEYS = {
    "runtime",
    "toolchain",
    "lib",
    "system",
    "external",
    "boundary",
}
NON_PACKAGE_WORDS = {
    "python",
    "windows",
    "linux",
    "macos",
    "adr",
    "lock",
    "requirements",
    "pyproject",
    "txt",
    "yaml",
    "yml",
    "json",
    "http",
    "https",
    "s3",
    "webdav",
    "pip",
    "uv",
    "poetry",
    "pdm",
    "msvc",
    "mingw",
    "gcc",
    "clang",
    "node",
    "npm",
    "docker",
    "kubernetes",
    "api",
    "url",
    "uri",
    "sql",
    "db",
    "tcp",
    "udp",
    "tls",
    "ssl",
    "ssh",
    "git",
    "github",
    "timeout",
    "retry",
    "degrade",
    "idempotency",
}
IMPORT_TO_DIST = {
    "yaml": "pyyaml",
    "pil": "pillow",
    "cv2": "opencv-python",
    "sklearn": "scikit-learn",
    "dateutil": "python-dateutil",
    "bs4": "beautifulsoup4",
    "dotenv": "python-dotenv",
    "crypto": "pycryptodome",
    "backports-zoneinfo": "backports-zoneinfo",
}
DEP_KEY_RE = re.compile(
    r"^\s*(?:['\"])?Q\.dep\.([A-Za-z0-9_.-]+)(?:['\"])?\s*:\s*(.*?)\s*$"
)
PACKAGE_SPEC_RE = re.compile(
    r"(?<![A-Za-z0-9_.-])([A-Za-z0-9][A-Za-z0-9._-]{1,})"
    r"(?:\s*(===|==|!=|~=|>=|<=|>|<)\s*([A-Za-z0-9][A-Za-z0-9.+!_-]*))?"
)
PYTHON_SPEC_RE = re.compile(
    r"(?<![A-Za-z0-9_.-])(>=|<=|==|!=|~=|>|<)\s*(\d+(?:\.\d+){0,2})(?![A-Za-z0-9._-])"
)
REQUIREMENT_RE = re.compile(
    r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)\s*(?:\[[^\]]+\])?\s*([<>=!~].*)?$"
)
VERSION_RE = re.compile(r"(\d+)(?:\.(\d+))?(?:\.(\d+))?")


@dataclass(frozen=True)
class SourceItem:
    package: str
    path: Path
    line: int
    kind: str
    detail: str = ""
    specs: tuple[tuple[str, tuple[int, ...]], ...] = ()


@dataclass(frozen=True)
class Finding:
    category: str
    package: str
    path: Path
    line: int
    message: str


@dataclass
class ScanResult:
    root: Path
    code_imports: list[SourceItem] = field(default_factory=list)
    demand_blocks: list[SourceItem] = field(default_factory=list)
    demand_deps: list[SourceItem] = field(default_factory=list)
    demand_files: int = 0
    manifest_entries: list[SourceItem] = field(default_factory=list)
    python_constraints: list[SourceItem] = field(default_factory=list)
    findings: dict[str, list[Finding]] = field(default_factory=dict)
    parse_errors: list[str] = field(default_factory=list)

    @property
    def counts(self) -> dict[str, int]:
        return {key: len(self.findings.get(key, [])) for key in ("undeclared", "missing", "redundant", "conflict")}


def normalize_name(name: str) -> str:
    """按 PEP 503 归一化包名；同时兼容 import 根模块名。"""
    name = name.strip().strip("'\"")
    name = re.split(r"[<>=!~;\[\s]", name, maxsplit=1)[0]
    return re.sub(r"[-_.]+", "-", name).lower()


def parse_version_tuple(value: str) -> tuple[int, ...]:
    match = VERSION_RE.search(value)
    if not match:
        return (0,)
    return tuple(int(part or 0) for part in match.groups())


def display_path(root: Path, path: Path) -> str:
    try:
        return str(path.relative_to(root))
    except ValueError:
        return str(path)


def strip_yaml_comment(line: str) -> str:
    quote: str | None = None
    escaped = False
    for index, char in enumerate(line):
        if quote:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = None
        else:
            if char in ("'", '"'):
                quote = char
            elif char == "#" and (index == 0 or line[index - 1].isspace()):
                return line[:index].rstrip()
    return line.rstrip()


def unquote_scalar(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
        return value[1:-1]
    return value


def walk_files(
    root: Path,
    suffix: str | tuple[str, ...] | None = None,
    exclude_dirs: set[str] | None = None,
) -> Iterable[Path]:
    excluded = EXCLUDE_DIRS if exclude_dirs is None else exclude_dirs
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(name for name in dirnames if name not in excluded)
        for filename in sorted(filenames):
            if suffix is None or filename.lower().endswith(suffix):
                yield Path(dirpath) / filename


def build_installed_module_map() -> dict[str, str]:
    try:
        distributions = metadata.packages_distributions()
    except Exception:
        return {}
    result: dict[str, str] = {}
    for distribution, modules in distributions.items():
        dist_name = normalize_name(distribution)
        for module in modules:
            result.setdefault(normalize_name(module), dist_name)
    return result


def build_local_module_names(root: Path) -> set[str]:
    names = {path.stem for path in walk_files(root, ".py")}
    for dirpath, dirnames, _ in os.walk(root):
        dirnames[:] = sorted(name for name in dirnames if name not in EXCLUDE_DIRS)
        names.update(dirnames)
    return names


def collect_code_imports(
    root: Path,
    installed_map: dict[str, str],
    local_names: set[str],
) -> list[SourceItem]:
    items: list[SourceItem] = []
    for path in walk_files(root, ".py"):
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", SyntaxWarning)
                tree = ast.parse(path.read_bytes(), filename=str(path))
        except SyntaxError as exc:
            items.append(
                SourceItem(
                    package="",
                    path=path,
                    line=exc.lineno or 1,
                    kind="parse_error",
                    detail=f"{path}:{exc.lineno or 1} SyntaxError: {exc.msg}",
                )
            )
            continue
        for node in ast.walk(tree):
            imports: list[tuple[str, int]] = []
            if isinstance(node, ast.Import):
                imports.extend((alias.name, node.lineno) for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                if node.level or not node.module:
                    continue
                imports.append((node.module, node.lineno))
            for module, line in imports:
                root_module = module.split(".", 1)[0]
                if root_module in sys.stdlib_module_names:
                    continue
                if root_module in local_names:
                    continue
                normalized_module = normalize_name(module)
                normalized_root = normalize_name(root_module)
                package = (
                    IMPORT_TO_DIST.get(normalized_module)
                    or installed_map.get(normalized_module)
                    or IMPORT_TO_DIST.get(normalized_root)
                    or installed_map.get(normalized_root)
                    or normalized_root
                )
                items.append(
                    SourceItem(
                        package=package,
                        path=path,
                        line=line,
                        kind="code",
                        detail=f"import {module}",
                    )
                )
    return items


def find_demand_files(root: Path) -> list[Path]:
    exact_dir = root / DEMAND_DIR_REL
    if exact_dir.is_dir():
        return sorted(path for path in exact_dir.glob("*.yaml") if path.is_file())
    files: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(name for name in dirnames if name not in NON_DATA_EXCLUDE_DIRS)
        if Path(dirpath).name == "demands":
            files.extend(
                Path(dirpath) / name
                for name in sorted(filenames)
                if name.lower().endswith((".yaml", ".yml"))
            )
    return sorted(set(files))


def extract_block_value(lines: list[str], key_index: int, key_indent: int) -> tuple[str, int]:
    for index in range(key_index + 1, len(lines)):
        raw = lines[index]
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        indent = len(raw) - len(raw.expandtabs(4).lstrip(" "))
        if indent <= key_indent:
            break
        match = re.match(r"^\s+value\s*:\s*(.*?)\s*$", raw)
        if match:
            value = match.group(1).strip()
            if value in {"|", "|-", "|+", ">", ">-", ">+"}:
                collected: list[str] = []
                block_indent = indent
                for later in lines[index + 1 :]:
                    if not later.strip():
                        collected.append("")
                        continue
                    later_indent = len(later) - len(later.expandtabs(4).lstrip(" "))
                    if later_indent <= block_indent:
                        break
                    collected.append(later.strip())
                return " ".join(part for part in collected if part), index + 1
            return value, index + 1
    return "", key_index + 1


def extract_package_specs(text: str) -> list[tuple[str, str]]:
    result: list[tuple[str, str]] = []
    for match in PACKAGE_SPEC_RE.finditer(text):
        name = match.group(1)
        operator = match.group(2)
        version = match.group(3)
        if name.lower() in NON_PACKAGE_WORDS:
            continue
        if not operator or not version or not re.search(r"\d", version):
            continue
        result.append((normalize_name(name), f"{operator}{version}"))
    return result


def extract_python_constraints(text: str) -> tuple[tuple[str, tuple[int, ...]], ...]:
    return tuple(
        (match.group(1), parse_version_tuple(match.group(2)))
        for match in PYTHON_SPEC_RE.finditer(text)
    )


def collect_demand_declarations(root: Path, manifest_names: set[str]) -> tuple[list[SourceItem], list[SourceItem], list[SourceItem]]:
    blocks: list[SourceItem] = []
    deps: list[SourceItem] = []
    constraints: list[SourceItem] = []
    for path in find_demand_files(root):
        text = path.read_text(encoding="utf-8", errors="replace")
        lines = text.splitlines()
        for index, line in enumerate(lines):
            match = DEP_KEY_RE.match(line)
            if not match:
                continue
            suffix = match.group(1)
            q_key = f"Q.dep.{suffix}"
            inline = match.group(2).strip()
            key_indent = len(line.expandtabs(4)) - len(line.expandtabs(4).lstrip(" "))
            value_line = index + 1
            if inline:
                value = unquote_scalar(strip_yaml_comment(inline))
            else:
                value, value_line = extract_block_value(lines, index, key_indent)
                value = unquote_scalar(strip_yaml_comment(value))
            if not value:
                continue
            blocks.append(SourceItem("demand-block", path, index + 1, "demand_block", f"{q_key}: {value[:160]}"))
            if suffix == "runtime":
                specs = extract_python_constraints(value)
                if specs:
                    constraints.append(
                        SourceItem("python", path, index + 1, "python_constraint", value[:160], specs)
                    )
            candidates: dict[str, str] = {}
            if suffix not in FAMILY_DEP_KEYS and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", suffix):
                candidates[normalize_name(suffix)] = value[:120]
            for package, spec in extract_package_specs(value):
                candidates.setdefault(package, spec)
            if not candidates and manifest_names:
                lowered = value.lower()
                for package in sorted(manifest_names):
                    if re.search(r"(?<![A-Za-z0-9_.-])" + re.escape(package) + r"(?![A-Za-z0-9_.-])", lowered):
                        candidates[package] = "mentioned-in-demand"
            for package, detail in candidates.items():
                deps.append(SourceItem(package, path, index + 1, "demand", f"{q_key}: {detail}"))
    return blocks, deps, constraints


def find_manifest_files(root: Path) -> list[Path]:
    result: set[Path] = set()
    for path in walk_files(root, exclude_dirs=NON_DATA_EXCLUDE_DIRS):
        name = path.name.lower()
        if name.startswith("requirements") and name.endswith(".txt"):
            result.add(path)
        elif name == "pyproject.toml":
            result.add(path)
        elif name in KNOWN_LOCK_NAMES:
            result.add(path)
    return sorted(result)


def locate_manifest_line(text: str, package: str) -> int:
    patterns = (
        rf'(?im)^\s*["\']?{re.escape(package)}["\']?\s*[:=]',
        rf'(?im)["\']{re.escape(package)}["\']',
    )
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return text.count("\n", 0, match.start()) + 1
    return 1


def parse_requirements_txt(path: Path) -> list[SourceItem]:
    items: list[SourceItem] = []
    for line_number, raw_line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        line = strip_yaml_comment(raw_line).strip()
        if not line or line.startswith("-"):
            continue
        match = REQUIREMENT_RE.match(line)
        if not match:
            continue
        package = normalize_name(match.group(1))
        spec = (match.group(2) or "").strip() or "unpinned"
        items.append(SourceItem(package, path, line_number, "manifest", spec))
    return items


def parse_pyproject(path: Path) -> tuple[list[SourceItem], list[SourceItem]]:
    text = path.read_text(encoding="utf-8", errors="replace")
    data = tomllib.loads(text)
    entries: list[SourceItem] = []
    constraints: list[SourceItem] = []
    project = data.get("project", {})
    dependency_strings: list[tuple[str, str]] = []
    dependency_strings.extend((item, "project.dependencies") for item in project.get("dependencies", []))
    for group, values in project.get("optional-dependencies", {}).items():
        dependency_strings.extend((item, f"project.optional-dependencies.{group}") for item in values)
    poetry = data.get("tool", {}).get("poetry", {}).get("dependencies", {})
    for name, value in poetry.items():
        if isinstance(value, dict):
            spec = str(value.get("version", "unpinned"))
        else:
            spec = str(value)
        dependency_strings.append((f"{name}{spec}", "tool.poetry.dependencies"))
    pdm = data.get("tool", {}).get("pdm", {}).get("dependencies", [])
    if isinstance(pdm, dict):
        for name, value in pdm.items():
            dependency_strings.append((f"{name}{value if isinstance(value, str) else ''}", "tool.pdm.dependencies"))
    else:
        dependency_strings.extend((item, "tool.pdm.dependencies") for item in pdm)
    for dependency, source in dependency_strings:
        match = REQUIREMENT_RE.match(dependency.strip())
        if not match:
            continue
        package = normalize_name(match.group(1))
        spec = (match.group(2) or "").strip() or "unpinned"
        entries.append(SourceItem(package, path, locate_manifest_line(text, package), "manifest", f"{source}: {spec}"))
    requires_python = project.get("requires-python")
    if requires_python:
        specs = extract_python_constraints(str(requires_python))
        constraints.append(
            SourceItem("python", path, locate_manifest_line(text, "requires-python"), "python_constraint", str(requires_python), specs)
        )
    return entries, constraints


def parse_lock_file(path: Path) -> list[SourceItem]:
    text = path.read_text(encoding="utf-8", errors="replace")
    entries: list[SourceItem] = []
    if path.name.lower() == "pipfile.lock":
        data = json.loads(text)
        for section in ("default", "develop"):
            for package, metadata_value in data.get(section, {}).items():
                version = metadata_value.get("version", "unpinned") if isinstance(metadata_value, dict) else "unpinned"
                entries.append(SourceItem(normalize_name(package), path, locate_manifest_line(text, package), "manifest", version))
        return entries
    data = tomllib.loads(text)
    for package in data.get("package", []):
        name = str(package.get("name", ""))
        if not name:
            continue
        version = str(package.get("version", "unpinned"))
        entries.append(SourceItem(normalize_name(name), path, locate_manifest_line(text, name), "manifest", version))
    return entries


def collect_manifest_entries(root: Path) -> tuple[list[SourceItem], list[SourceItem]]:
    entries: list[SourceItem] = []
    constraints: list[SourceItem] = []
    for path in find_manifest_files(root):
        name = path.name.lower()
        if name.startswith("requirements") and name.endswith(".txt"):
            entries.extend(parse_requirements_txt(path))
        elif name == "pyproject.toml":
            manifest_entries, python_constraints = parse_pyproject(path)
            entries.extend(manifest_entries)
            constraints.extend(python_constraints)
        elif name in KNOWN_LOCK_NAMES:
            try:
                entries.extend(parse_lock_file(path))
            except (json.JSONDecodeError, tomllib.TOMLDecodeError, OSError) as exc:
                entries.append(SourceItem("", path, 1, "parse_error", f"lock parse error: {exc}"))
    return entries, constraints


def python_constraint_conflict(specs: tuple[tuple[str, tuple[int, ...]], ...], runtime_min: tuple[int, ...]) -> bool:
    runtime_min = tuple(runtime_min) + (0,) * max(0, 3 - len(runtime_min))
    lower = runtime_min
    lower_strict = False
    upper: tuple[int, ...] | None = None
    upper_strict = False
    for operator, version in specs:
        if operator == ">=":
            if version > lower:
                lower, lower_strict = version, False
        elif operator == ">":
            if version >= lower:
                lower, lower_strict = version, True
        elif operator == "<=":
            if upper is None or version < upper:
                upper, upper_strict = version, False
        elif operator == "<":
            if upper is None or version <= upper:
                upper, upper_strict = version, True
        elif operator == "==":
            if version < runtime_min:
                return True
        elif operator == "~=":
            if len(version) >= 3:
                compatible_upper = (version[0], version[1] + 1, 0)
                compatible_lower = version
            else:
                compatible_upper = (version[0] + 1, 0, 0)
                compatible_lower = version
            if upper is None or compatible_upper < upper:
                upper, upper_strict = compatible_upper, True
            if compatible_lower > lower:
                lower, lower_strict = compatible_lower, False
        if upper is not None and upper < lower:
            return True
        if upper is not None and upper == lower and (upper_strict or lower_strict):
            return True
    return upper is not None and upper < runtime_min


def scan_root(root: Path, runtime_min: tuple[int, ...] = DEFAULT_RUNTIME_MIN) -> ScanResult:
    root = Path(root).resolve()
    result = ScanResult(root=root)
    installed_map = build_installed_module_map()
    local_names = build_local_module_names(root)
    result.code_imports = collect_code_imports(root, installed_map, local_names)
    result.manifest_entries, result.python_constraints = collect_manifest_entries(root)
    manifest_names = {item.package for item in result.manifest_entries if item.kind == "manifest" and item.package}
    result.demand_blocks, result.demand_deps, demand_constraints = collect_demand_declarations(root, manifest_names)
    result.demand_files = len(find_demand_files(root))
    result.python_constraints.extend(demand_constraints)
    result.parse_errors = [item.detail for item in result.code_imports if item.kind == "parse_error"]
    result.parse_errors.extend(item.detail for item in result.manifest_entries if item.kind == "parse_error")

    code_by_package: dict[str, list[SourceItem]] = {}
    demand_by_package: dict[str, list[SourceItem]] = {}
    manifest_by_package: dict[str, list[SourceItem]] = {}
    for item in result.code_imports:
        if item.kind == "code":
            code_by_package.setdefault(item.package, []).append(item)
    for item in result.demand_deps:
        demand_by_package.setdefault(item.package, []).append(item)
    for item in result.manifest_entries:
        if item.kind == "manifest":
            manifest_by_package.setdefault(item.package, []).append(item)

    findings: dict[str, list[Finding]] = {
        "undeclared": [],
        "missing": [],
        "redundant": [],
        "conflict": [],
    }
    for package, items in code_by_package.items():
        if package not in demand_by_package:
            for item in items:
                findings["undeclared"].append(
                    Finding("undeclared", package, item.path, item.line, f"code import {item.detail} 未在 Q.dep.* 声明")
                )
    for package, items in demand_by_package.items():
        if package not in manifest_by_package:
            for item in items:
                findings["missing"].append(
                    Finding("missing", package, item.path, item.line, f"需求声明 {item.detail}，依赖清单缺失")
                )
    for package, items in manifest_by_package.items():
        if package not in code_by_package:
            for item in items:
                findings["redundant"].append(
                    Finding("redundant", package, item.path, item.line, f"清单条目 {item.detail} 未被代码 import")
                )
    for item in result.python_constraints:
        if python_constraint_conflict(item.specs, runtime_min):
            findings["conflict"].append(
                Finding("conflict", "python", item.path, item.line, f"版本区间 {item.detail} 与运行时下限 {'.'.join(map(str, runtime_min))} 冲突")
            )
    for category in findings:
        findings[category].sort(key=lambda finding: (str(finding.path), finding.line, finding.package, finding.message))
    result.findings = findings
    return result


def render_report(result: ScanResult) -> str:
    counts = result.counts
    lines = [
        f"scan_deps root={result.root}",
        "sources: "
        f"code_imports={len([i for i in result.code_imports if i.kind == 'code'])} "
        f"demand_files={result.demand_files} "
        f"demand_answer_blocks={len(result.demand_blocks)} "
        f"demand_dependencies={len(result.demand_deps)} "
        f"manifest_entries={len([i for i in result.manifest_entries if i.kind == 'manifest'])} "
        f"python_constraints={len(result.python_constraints)}",
        "counts: "
        f"undeclared={counts['undeclared']} "
        f"missing={counts['missing']} "
        f"redundant={counts['redundant']} "
        f"conflict={counts['conflict']}",
    ]
    for category in ("undeclared", "missing", "redundant", "conflict"):
        lines.append(f"[{category}] ({counts[category]})")
        category_findings = result.findings.get(category, [])
        if not category_findings:
            lines.append("  (none)")
            continue
        for finding in category_findings:
            lines.append(
                f"  {display_path(result.root, finding.path)}:{finding.line} "
                f"{category} package={finding.package} {finding.message}"
            )
    if result.parse_errors:
        lines.append("[parse_errors]")
        lines.extend(f"  {error}" for error in result.parse_errors)
    return "\n".join(lines)


def run_selftest() -> int:
    with tempfile.TemporaryDirectory(prefix="scan_deps_selftest_") as temporary:
        root = Path(temporary)
        (root / "src").mkdir()
        (root / "data" / "demands").mkdir(parents=True)
        (root / "src" / "app.py").write_text(
            "import used_pkg\nimport undeclared_pkg\n",
            encoding="utf-8",
            newline="\n",
        )
        (root / "data" / "demands" / "dep.yaml").write_text(
            "answers:\n"
            "  Q.dep.used_pkg:\n"
            "    value: \"used_pkg>=1.0\"\n"
            "    verified_by: expect:1\n"
            "  Q.dep.declared_only_pkg:\n"
            "    value: \"declared_only_pkg>=2.0\"\n"
            "    verified_by: expect:1\n"
            "  Q.dep.runtime:\n"
            "    value: \"Python >=3.10,<3.13\"\n"
            "    verified_by: expect:1\n",
            encoding="utf-8",
            newline="\n",
        )
        (root / "requirements.txt").write_text(
            "used_pkg==1.2.3\nunused_pkg==4.5.6\n",
            encoding="utf-8",
            newline="\n",
        )
        result = scan_root(root, DEFAULT_RUNTIME_MIN)
        expected = {"undeclared": 1, "missing": 1, "redundant": 1, "conflict": 1}
        actual = result.counts
        if actual != expected:
            raise AssertionError(f"selftest counts mismatch: expected={expected}, actual={actual}")
        for category, findings in result.findings.items():
            if not findings:
                raise AssertionError(f"selftest category {category} has no finding")
            for finding in findings:
                if finding.line <= 0 or not finding.path.exists():
                    raise AssertionError(f"selftest finding lacks valid file:line: {finding}")
        print("selftest OK: undeclared/missing/redundant/conflict each hit once")
        print(render_report(result))
        return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="三方依赖机械比对：代码 import、Q.dep 需求声明、依赖清单。"
    )
    parser.add_argument("--root", default=".", help="仓库根目录，默认当前目录。")
    parser.add_argument("--runtime-min", default="3.13", help="运行时最低 Python 版本，默认 3.13。")
    parser.add_argument("--selftest", action="store_true", help="在临时 fixture 上断言四类判定。")
    args = parser.parse_args(argv)
    if args.selftest:
        return run_selftest()
    try:
        runtime_min = parse_version_tuple(args.runtime_min)
    except Exception as exc:
        parser.error(f"invalid --runtime-min {args.runtime_min!r}: {exc}")
    result = scan_root(Path(args.root), runtime_min)
    print(render_report(result))
    for error in result.parse_errors:
        print(f"scan_deps: parse error: {error}", file=sys.stderr)
    return 1 if result.counts["undeclared"] or result.counts["missing"] or result.counts["conflict"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
