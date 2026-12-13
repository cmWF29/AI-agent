#!/usr/bin/env python3
"""从工作树实际枚举仓库规模计数，落 docs/metrics.json。

文档里的易腐数字（需求数、题库数、答案锚点、测试文件/用例数、模块数、
直调台账、trace 路由、根目录条目、覆盖率口径）一律由本脚本生成，不许手写。
`TestDocsMatchImplementation` 会把 docs/metrics.json 的四项核心计数与
`collect_static_metrics()` 的实时枚举比对，漂移即红。

用法：
    python scripts/gen_metrics.py            # 静态枚举 + 本地闸口快照（deadcode/demand_qa）
    python scripts/gen_metrics.py --no-gates # 只做静态枚举（快，测试导入用的就是这部分）

注意：本脚本只读取仓库、写 docs/metrics.json；闸口快照以子进程方式运行
仓库自带的只读扫描脚本，闸口退出码为 1 也不影响本脚本退出 0（它是生成器，不是门禁）。
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]

# 四项被 TestDocsMatchImplementation 硬断言的核心计数键（文档漂移的高发项）。
ASSERTED_KEYS = (
    ("demands", "files"),
    ("tests", "files"),
    ("modules", "facades"),
    ("question_bank", "questions"),
)


def _count_key(node, key):
    """递归统计 dict 中某个键出现的次数（答案锚点 verified_by 用）。"""
    total = 0
    if isinstance(node, dict):
        for k, v in node.items():
            if k == key:
                total += 1
            total += _count_key(v, key)
    elif isinstance(node, list):
        for item in node:
            total += _count_key(item, key)
    return total


def _rel(path: Path) -> str:
    return str(path.relative_to(ROOT)).replace("\\", "/")


def collect_static_metrics(root: Path = ROOT) -> dict:
    """纯静态枚举：不跑子进程、不依赖闸口红绿，测试可安全导入。"""
    root = Path(root)
    metrics: dict = {}

    # ── 需求：文件数 / 启用 / 停用 ──────────────────────────────
    dem_dir = root / "ai_new/modules/agent_common/demand_engine/data/demands"
    dem_files = sorted(dem_dir.glob("*.yaml"))
    enabled = disabled = 0
    verified_by = 0
    for path in dem_files:
        doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if doc.get("enabled", True) is False:
            disabled += 1
        else:
            enabled += 1
        verified_by += _count_key(doc, "verified_by")
    metrics["demands"] = {
        "dir": _rel(dem_dir),
        "files": len(dem_files),
        "enabled": enabled,
        "disabled": disabled,
    }
    metrics["answers"] = {"verified_by_anchors": verified_by}

    # ── 题库：题数 / 状态 / 基础题 / 分层分布 ───────────────────
    bank_path = root / "docs/demand-question-bank.yaml"
    bank = yaml.safe_load(bank_path.read_text(encoding="utf-8")) or {}
    questions = bank.get("questions") or []
    by_layer: dict[str, int] = {}
    for q in questions:
        for layer in (q.get("layer") or []):
            by_layer[layer] = by_layer.get(layer, 0) + 1
    metrics["question_bank"] = {
        "path": _rel(bank_path),
        "questions": len(questions),
        "active": sum(1 for q in questions if q.get("status") == "active"),
        "base": sum(1 for q in questions if q.get("base")),
        "by_layer": dict(sorted(by_layer.items())),
    }

    # ── 测试：test_*.py 文件数 / AST 统计的 test_ 函数数 ─────────
    test_files = [
        p for p in (root / "ai_new/modules").rglob("test_*.py")
        if "__pycache__" not in p.parts
    ]
    test_functions = 0
    for path in test_files:
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        test_functions += sum(
            1 for node in ast.walk(tree)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name.startswith("test_")
        )
    metrics["tests"] = {
        "dir": "ai_new/modules",
        "files": len(test_files),
        "test_functions": test_functions,
    }

    # ── 模块：门面文件（coverage 口径）/ 含 agent_test 组即模块 ──
    facades = sorted((root / "ai_new/modules").glob("*/*/__init__.py"))
    by_group: dict[str, int] = {}
    modules_total = 0
    modules_root = root / "ai_new/modules"
    for group in sorted(p for p in modules_root.iterdir()
                        if p.is_dir() and not p.name.startswith("_")):
        count = sum(
            1 for entry in group.iterdir()
            if entry.is_dir() and (entry / "__init__.py").is_file()
        )
        # agent_test 是“组即模块”：ai_new/modules/agent_test/__init__.py
        if (group / "__init__.py").is_file():
            count += 1
        if count:
            by_group[group.name] = count
            modules_total += count
    metrics["modules"] = {
        "facades": len(facades),
        "total": modules_total,
        "by_group": dict(sorted(by_group.items())),
    }

    # ── 跨模块直调台账：caller 数 / 目标边数 ────────────────────
    calls_path = root / "ai_new/modules/agent_common/api/data/internal-calls.yaml"
    calls_doc = yaml.safe_load(calls_path.read_text(encoding="utf-8")) or {}
    calls = calls_doc.get("calls") or []
    metrics["internal_calls"] = {
        "path": _rel(calls_path),
        "callers": len(calls),
        "edges": sum(len(c.get("targets") or []) for c in calls),
    }

    # ── trace：已注册路由数（静态读 register 调用）──────────────
    trace_src = (root / "ai_new/modules/agent_common/trace/private/_trace.py").read_text(
        encoding="utf-8")
    trace_routes = sorted(set(re.findall(r'register\(\s*["\']([^"\']+)["\']', trace_src)))
    metrics["trace"] = {"routes": len(trace_routes), "route_names": trace_routes}

    # ── 根目录实际条目（.coverage* 是工具临时产物，不计）─────────
    metrics["root"] = {
        "entries": sorted(
            p.name for p in root.iterdir() if not p.name.startswith(".coverage")
        )
    }

    # ── 覆盖率口径：原样回显 scripts/coverage.json（只读不改）────
    coverage_path = root / "scripts/coverage.json"
    coverage = json.loads(coverage_path.read_text(encoding="utf-8"))
    metrics["coverage"] = {
        key: coverage.get(key)
        for key in ("api_globs", "api_line", "api_branch", "line", "branch",
                    "critical_modules", "target", "changed_line")
    }
    return metrics


def _run_gate(root: Path, argv: list[str], timeout: int = 240) -> dict:
    """跑一个本地只读闸口并解析汇总行；闸口红（exit 1）不算生成失败。"""
    try:
        proc = subprocess.run(
            [sys.executable, *argv], cwd=str(root), capture_output=True,
            text=True, timeout=timeout, encoding="utf-8", errors="replace",
        )
    except subprocess.TimeoutExpired:
        return {"error": "timeout after %ss" % timeout}
    except OSError as exc:
        return {"error": "%s" % exc}
    out = (proc.stdout or "") + "\n" + (proc.stderr or "")
    # 优先取规范汇总行（deadcode 的“死代码扫描…”、qa 的“questions=…”），
    # 不要被正文里含“命中”字样的 UNSPEC 明细行覆盖。
    summary = ""
    for line in out.splitlines():
        if "死代码扫描" in line or "questions=" in line:
            summary = line.strip()
            break
    if not summary:
        for line in out.splitlines():
            if "命中" in line:
                summary = line.strip()
                break
    result = {"exit_code": proc.returncode, "ok": proc.returncode == 0, "summary": summary}
    m = re.search(
        r"Python 文件 (\d+) / 符号 (\d+)，JS 文件 (\d+) / 符号 (\d+)，"
        r"引用边 (\d+)，命中 (\d+)", out)
    if m:
        result.update({
            "py_files": int(m.group(1)), "py_symbols": int(m.group(2)),
            "js_files": int(m.group(3)), "js_symbols": int(m.group(4)),
            "reference_edges": int(m.group(5)), "problems": int(m.group(6)),
        })
    m = re.search(r"questions=(\d+)\s+demands=(\d+)\s+need=(\d+)", out)
    if m:
        result.update({"questions": int(m.group(1)), "demands": int(m.group(2)),
                       "need": int(m.group(3))})
    m = re.search(r"answered=(\d+)\s+partial=(\d+)\s+na=(\d+)\s+unspecified=(\d+)", out)
    if m:
        result.update({"answered": int(m.group(1)), "partial": int(m.group(2)),
                       "na": int(m.group(3)), "unspecified": int(m.group(4))})
    m = re.search(r"red demands=(\d+)\s*/\s*(\d+)\s+pass=(\d+)", out)
    if m:
        result.update({"red_demands": int(m.group(1)), "demands_total": int(m.group(2)),
                       "pass": int(m.group(3))})
    return result


def collect_gate_metrics(root: Path = ROOT) -> dict:
    """本地闸口快照（deadcode / demand_qa）。这些是运行结果，不是静态枚举。"""
    return {
        "deadcode": _run_gate(root, ["scripts/gate_deadcode.py"]),
        "demand_qa": _run_gate(root, ["scripts/gate_demand_qa.py", "--limit", "0"]),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="枚举仓库计数生成 docs/metrics.json")
    parser.add_argument("--no-gates", action="store_true",
                        help="只做静态枚举，不跑 deadcode/demand_qa 子进程")
    parser.add_argument("--out", default="docs/metrics.json", help="输出路径（相对仓库根）")
    args = parser.parse_args(argv)

    metrics = collect_static_metrics(ROOT)
    if not args.no_gates:
        metrics["gates"] = collect_gate_metrics(ROOT)
    metrics["generated_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
    metrics["generator"] = "scripts/gen_metrics.py"
    metrics["note"] = ("由 scripts/gen_metrics.py 从工作树枚举生成，勿手改；"
                       "文档引用本文件，TestDocsMatchImplementation 断言核心计数。"
                       "gates 段是本地闸口快照（红=exit 1），不代表已接入 CI。")

    out_path = ROOT / args.out
    out_path.write_text(json.dumps(metrics, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8")

    print("[gen_metrics] 写入 %s" % _rel(out_path))
    d = metrics["demands"]
    print("  demands: files=%(files)d enabled=%(enabled)d disabled=%(disabled)d" % d)
    q = metrics["question_bank"]
    print("  question_bank: questions=%(questions)d active=%(active)d base=%(base)d "
          "by_layer=%(by_layer)s" % q)
    print("  answers: verified_by_anchors=%d" % metrics["answers"]["verified_by_anchors"])
    t = metrics["tests"]
    print("  tests: files=%(files)d test_functions=%(test_functions)d" % t)
    m = metrics["modules"]
    print("  modules: facades=%(facades)d total=%(total)d by_group=%(by_group)s" % m)
    c = metrics["internal_calls"]
    print("  internal_calls: callers=%(callers)d edges=%(edges)d" % c)
    print("  trace: routes=%d %s" % (metrics["trace"]["routes"], metrics["trace"]["route_names"]))
    print("  root: entries=%d" % len(metrics["root"]["entries"]))
    if "gates" in metrics:
        dc = metrics["gates"]["deadcode"]
        qa = metrics["gates"]["demand_qa"]
        print("  gates.deadcode: exit=%s problems=%s" % (dc.get("exit_code"), dc.get("problems")))
        print("  gates.demand_qa: exit=%s red=%s/%s pass=%s need=%s answered=%s unspecified=%s"
              % (qa.get("exit_code"), qa.get("red_demands"), qa.get("demands_total"),
                 qa.get("pass"), qa.get("need"), qa.get("answered"), qa.get("unspecified")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
