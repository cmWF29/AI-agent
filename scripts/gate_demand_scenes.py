"""逐需求六场景声明门禁：格子齐、证据必须是"这条需求自己的"实跑通过、不许糊。

判什么：
1. 205 条需求 × 6 场景 = 1230 格，一格不能少；
2. by 的引用必须存在（AST 查类/方法），方法名必须是 test_<需求id>（不许拿别的需求的用例顶），
   且 data/demand-case-results.json 里这条方法的状态必须是 passed/passed_flaky；
3. fail = 实跑失败，直接红；
4. na 只允许只读视图用在多节点/弹性，且必须给理由；
5. defect 只允许出现在 demand-defects.yaml 登记过的需求上，并且打印数量（登记不豁免）；
6. todo 计入债务清单并打印；
7. 声明文件必须与当前证据/报告重新生成的结果一致。
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from gen_demand_scenes import (  # noqa: E402
    CASES, COL_LABEL, COLUMNS, DEFECTS, OUT, RESULTS, build, render, safe, stats_of,
)

TESTS = ROOT / "ai_new/modules/agent_test/private"
WHY_MIN = 12


def _index():
    out = {}
    for mod in ("test_demand_cases", "test_demand_restart"):
        path = TESTS / (mod + ".py")
        if not path.is_file():
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                for item in node.body:
                    if isinstance(item, ast.FunctionDef):
                        out["%s.%s.%s" % (mod, node.name, item.name)] = True
    return out


def problems():
    out = []
    rows = build()
    idx = _index()
    cases = ((yaml.safe_load(CASES.read_text(encoding="utf-8")) or {}).get("cases") or {})
    defects = ((yaml.safe_load(DEFECTS.read_text(encoding="utf-8")) or {}).get("defects") or {})
    try:
        results = json.loads(RESULTS.read_text(encoding="utf-8")).get("scenarios") or {}
    except Exception:  # noqa: BLE001
        results = {}
    for r in rows:
        did = r["id"]
        scenes = r["scenes"]
        if set(scenes) != set(COLUMNS):
            out.append("%s 场景格子不齐：%s" % (did, sorted(scenes)))
            continue
        for col in COLUMNS:
            cell = scenes[col] or {}
            st = cell.get("state")
            ref = cell.get("ref") or ""
            why = str(cell.get("why") or "")
            if st == "by":
                if ref not in idx:
                    out.append("%s/%s 证据用例不存在：%s" % (did, col, ref))
                    continue
                want = "test_%s" % safe(did)
                if not ref.endswith("." + want):
                    out.append("%s/%s 证据不是这条需求自己的用例：%s" % (did, col, ref))
                if ((results.get(col) or {}).get(want)) not in ("passed", "passed_flaky"):
                    out.append("%s/%s 报告里没有这条用例的实跑通过记录" % (did, col))
            elif st == "fail":
                out.append("%s/%s 实跑失败，必须先修再声明" % (did, col))
            elif st == "na":
                if len(why) < WHY_MIN:
                    out.append("%s/%s 标 na 但没给理由（≥%d 字）" % (did, col, WHY_MIN))
                if col not in ("cloud", "elastic"):
                    out.append("%s/%s 只有多节点/弹性才允许 na" % (did, col))
                if (cases.get(did) or {}).get("mode") != "view":
                    out.append("%s/%s 不是只读视图，不许标 na" % (did, col))
            elif st == "defect":
                if not ((defects.get(did) or {}).get(col) or (defects.get(did) or {}).get("all")):
                    out.append("%s/%s 标 defect 但没在 demand-defects.yaml 登记" % (did, col))
                if len(why) < WHY_MIN:
                    out.append("%s/%s defect 没写清为什么" % (did, col))
            elif st == "todo":
                if len(why) < WHY_MIN:
                    out.append("%s/%s 标 todo 但没写原因" % (did, col))
            else:
                out.append("%s/%s 未知状态 %r" % (did, col, st))
    try:
        same = yaml.safe_load(render(build())) == yaml.safe_load(OUT.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        same = render(build()) == OUT.read_text(encoding="utf-8")
    if not same:
        out.append("demand-scenes.yaml 与当前证据/报告不一致：跑 gen_demand_scenes.py --write")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    rows = build()
    stats = stats_of(rows)
    debt = [(r["id"], c) for r in rows for c in COLUMNS if r["scenes"][c]["state"] == "todo"]
    defects = [(r["id"], c) for r in rows for c in COLUMNS if r["scenes"][c]["state"] == "defect"]
    bad = problems()
    if args.json:
        print(json.dumps({"stats": stats, "debt": debt[:50],
                          "defects": sorted({d for d, _ in defects}),
                          "problems": bad}, ensure_ascii=False, indent=2))
        return 1 if bad else 0
    print("需求 %d 条 / 场景格子 %d 个" % (len(rows), len(rows) * len(COLUMNS)))
    for col in COLUMNS:
        s = stats[col]
        print("  %-12s by %3d | na %3d | defect %3d | fail %3d | todo %3d"
              % (COL_LABEL[col], s["by"], s["na"], s["defect"], s["fail"], s["todo"]))
    print("债务（还没有实跑通过结果）：%d 格，覆盖 %d 条需求" % (len(debt), len({d for d, _ in debt})))
    print("已登记缺陷：%d 个需求（%d 格）" % (len({d for d, _ in defects}), len(defects)))
    if bad:
        print("需求场景声明门禁未通过（%d 条）：" % len(bad))
        for b in bad[:40]:
            print("  -", b)
        return 1
    print("每条需求六场景齐全，证据均为本需求自己的实跑通过用例")
    return 0


if __name__ == "__main__":
    sys.exit(main())
