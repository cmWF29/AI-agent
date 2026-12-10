#!/usr/bin/env python3
"""需求规格完成度门禁：spec 声明了几条用例，就必须有几条真实测试，双向一对一。

治的是"文档写了、测试没有"和"测试有了、文档没写"两种漂移：
1) 每条需求必须有 spec，version=1，assert 非空；
2) spec.cases 的场景序列必须与 scripts/demand_scenes.yaml 的 order 完全一致；
3) 每个 case 的 class 必须是该场景的类，method 必须是 test_<id 中 - 换 _>；
4) 每个 (class, method) 必须在测试文件 AST 里真实存在；
5) 总量对账：Σ spec.cases == 6 个测试类的方法总数，且每个方法被恰好一条 case 反指（无孤儿）；
6) declared_scenes 每一项都必须能落到权威场景（含显式 alias）。

用法：
  python3 scripts/gate_demand_spec.py            # 只比对，不平即退出码 1（CI 口径）
  python3 scripts/gate_demand_spec.py --write    # 顺带把明细写到 data/demand-spec.md
"""
from __future__ import annotations

import argparse
import ast
import collections
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
DEMANDS = ROOT / "ai_new/modules/agent_common/demand_engine/data/demands"
CASES = ROOT / "ai_new/modules/agent_test/data/demand-cases.yaml"
SCENES = ROOT / "scripts" / "demand_scenes.yaml"
TESTS = ROOT / "ai_new/modules/agent_test/private"
SPEC_MD = ROOT / "ai_new/modules/agent_test/data/demand-spec.md"


def _scene_doc():
    return yaml.safe_load(SCENES.read_text(encoding="utf-8")) or {}


def _demands():
    out = {}
    for path in sorted(DEMANDS.glob("*.yaml")):
        rec = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if rec.get("id"):
            out[str(rec["id"])] = rec
    return out


def _ast_methods():
    """6 个测试类 → 方法集合。只看带 test_ 的类，基类的 _run 不算用例。"""
    classes = {}
    for name in ("test_demand_cases.py", "test_demand_restart.py"):
        tree = ast.parse((TESTS / name).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.ClassDef):
                continue
            methods = {f.name for f in node.body
                       if isinstance(f, ast.FunctionDef) and f.name.startswith("test_")}
            if methods:
                classes[node.name] = methods
    return classes


def check():
    scene_doc = _scene_doc()
    order = list(scene_doc.get("order") or [])
    meta = scene_doc.get("scenes") or {}
    alias = scene_doc.get("alias") or {}
    cases = (yaml.safe_load(CASES.read_text(encoding="utf-8")) or {}).get("cases") or {}
    demands = _demands()
    classes = _ast_methods()

    problems = []
    claimed = collections.Counter()
    rows = []

    if not order:
        problems.append(("scene", "", "demand_scenes.yaml 没有 order"))
    if not demands:
        problems.append(("demand", "", "一条需求都没读到"))

    total_cases = 0
    for did, rec in sorted(demands.items()):
        spec = rec.get("spec")
        if not isinstance(spec, dict):
            problems.append(("demand", did, "缺 spec 段（跑 scripts/gen_demand_specs.py）"))
            continue
        if spec.get("version") != 1:
            problems.append(("demand", did, "spec.version 不是 1"))
        if not str(spec.get("assert") or "").strip():
            problems.append(("demand", did, "spec.assert 为空"))
        if list(spec.get("scenes_order") or []) != order:
            problems.append(("demand", did, "scenes_order 与 demand_scenes.yaml 不一致"))
        want_method = "test_" + did.replace("-", "_")
        got_ids = [str(c.get("id") or "") for c in spec.get("cases") or []]
        if got_ids != order:
            problems.append(("demand", did, "cases 场景序列 %s != %s" % (got_ids, order)))
        for c in spec.get("cases") or []:
            sid = str(c.get("id") or "")
            scene_meta = meta.get(sid) or {}
            if c.get("class") != scene_meta.get("class"):
                problems.append(("case", did, "%s class %s != %s"
                                 % (sid, c.get("class"), scene_meta.get("class"))))
            if c.get("method") != want_method:
                problems.append(("case", did, "%s method %s != %s"
                                 % (sid, c.get("method"), want_method)))
            methods = classes.get(str(c.get("class") or "")) or set()
            if want_method not in methods:
                problems.append(("case", did, "%s 的 %s.%s 在测试里不存在"
                                 % (sid, c.get("class"), want_method)))
            else:
                claimed[(str(c.get("class")), want_method)] += 1
            ref = str(c.get("expect_ref") or "")
            body = (((cases.get(did) or {}).get("expect") or {}).get(sid) or {}).get("assert") or ""
            if ref != did + "." + sid:
                problems.append(("case", did, "%s expect_ref %s 不是 %s" % (sid, ref, did + "." + sid)))
            if not str(body).strip():
                problems.append(("case", did, "%s 在 demand-cases.yaml 里没有断言正文" % sid))
            total_cases += 1
        for scene in spec.get("declared_scenes") or []:
            key = str(scene)
            if key not in meta and key not in alias:
                problems.append(("scene", did, "declared_scenes 的 %s 不在 scenes/alias 里" % key))
        rows.append((did, len(got_ids), ",".join(got_ids)))

    ast_total = sum(len(m) for m in classes.values())
    if total_cases != ast_total:
        problems.append(("total", "", "spec 声明 %d 条，AST 真实用例 %d 条"
                         % (total_cases, ast_total)))
    for klass, methods in sorted(classes.items()):
        for m in sorted(methods):
            n = claimed[(klass, m)]
            if n == 0:
                problems.append(("orphan", "", "%s.%s 没有被任何 spec 反指" % (klass, m)))
            elif n > 1:
                problems.append(("dupe", "", "%s.%s 被 %d 条 spec 重复反指" % (klass, m, n)))

    return problems, rows, total_cases, ast_total, classes


def _md(rows, total_cases, ast_total, classes):
    out = ["# 需求规格 → 测试 对账", "",
           "由 `scripts/gate_demand_spec.py --write` 生成，只比对不判定。", "",
           "- 需求数：%d" % len(rows),
           "- spec 声明用例：%d" % total_cases,
           "- AST 真实用例：%d" % ast_total, "",
           "| 测试类 | 用例数 |", "| --- | --- |"]
    for k, v in sorted(classes.items()):
        out.append("| %s | %d |" % (k, len(v)))
    out += ["", "| 需求 | 用例数 | 场景 |", "| --- | --- | --- |"]
    for did, n, scenes in rows:
        out.append("| %s | %d | %s |" % (did, n, scenes))
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()

    problems, rows, total_cases, ast_total, classes = check()
    if args.write:
        SPEC_MD.write_text(_md(rows, total_cases, ast_total, classes), encoding="utf-8")
        print("[write] %s" % SPEC_MD.relative_to(ROOT))
    print(json_line({
        "demands": len(rows),
        "spec_cases": total_cases,
        "ast_cases": ast_total,
        "classes": {k: len(v) for k, v in sorted(classes.items())},
        "problems": len(problems),
    }))
    if problems:
        for kind, did, msg in problems[:25]:
            print("[%s] %s %s" % (kind, did, msg), file=sys.stderr)
        if len(problems) > 25:
            print("... 另有 %d 条" % (len(problems) - 25), file=sys.stderr)
        return 1
    print("[OK] 需求规格与真实测试一一对应，无缺口")
    return 0


def json_line(obj):
    import json
    return json.dumps(obj, ensure_ascii=False)


if __name__ == "__main__":
    sys.exit(main())
