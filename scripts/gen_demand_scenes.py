"""每条需求的六场景声明：一格一格挂到"它自己的那条单点用例"上。

证据只有一种来源：test_demand_cases.py / test_demand_restart.py 里按需求 id 生成的单点方法
（`test_<safe_id>`）。没有"通用模板覆盖全量"这种证据，桩层断言也不再算数。
已知缺陷登记在 data/demand-defects.yaml，对应格子记 defect（不冒充 by）。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "ai_new/modules/agent_test/data/demand-cases.yaml"
RESULTS = ROOT / "ai_new/modules/agent_test/data/demand-case-results.json"
DEFECTS = ROOT / "ai_new/modules/agent_test/data/demand-defects.yaml"
OUT = ROOT / "ai_new/modules/agent_test/data/demand-scenes.yaml"

COLUMNS = ("normal", "fault", "concurrent", "cloud", "elastic", "restart")
COL_LABEL = {"normal": "正常", "fault": "异常", "concurrent": "高并发",
             "cloud": "多节点部署", "elastic": "弹性扩缩", "restart": "服务中断与重启"}

CLASS = {"normal": "DemandNormalMethods", "fault": "DemandFaultMethods",
         "concurrent": "DemandConcurrentMethods", "cloud": "DemandCloudMethods",
         "elastic": "DemandElasticMethods"}
STATES = {"by", "na", "defect", "fail", "todo"}


def safe(did):
    return re.sub(r"[^0-9a-zA-Z]+", "_", str(did)).strip("_")


def _cases():
    return ((yaml.safe_load(CASES.read_text(encoding="utf-8")) or {}).get("cases") or {})


def _defects():
    return ((yaml.safe_load(DEFECTS.read_text(encoding="utf-8")) or {}).get("defects") or {})


def _results():
    try:
        return json.loads(RESULTS.read_text(encoding="utf-8")).get("scenarios") or {}
    except Exception:  # noqa: BLE001
        return {}


def build():
    cases, defects = _cases(), _defects()
    results = _results()
    rows = []
    for did, case in sorted(cases.items()):
        cells = {}
        for col in COLUMNS:
            rec = (defects.get(did) or {}).get(col) or (defects.get(did) or {}).get("all")
            if rec:
                cells[col] = {"state": "defect", "why": str(rec.get("why") or "")[:200]}
                continue
            if col in ("cloud", "elastic") and case.get("mode") == "view":
                cells[col] = {"state": "na",
                              "why": "只读视图不参与写：扩容/多节点改变的是数据落点，视图只读同一份数据"}
                continue
            name = "test_%s" % safe(did)
            ref = ("test_demand_restart.DemandRestart." if col == "restart"
                   else "test_demand_cases.%s." % CLASS[col]) + name
            verdict = (results.get(col) or {}).get(name)
            if verdict in ("passed", "passed_flaky"):
                cells[col] = {"state": "by", "ref": ref,
                              "why": ("%s 单点用例已实跑通过%s" % (COL_LABEL[col],
                                     "（首次失败，单独重跑通过）" if verdict == "passed_flaky" else ""))}
            elif verdict == "failed":
                cells[col] = {"state": "fail", "ref": ref,
                              "why": "这条需求的 %s 单点用例实跑失败" % COL_LABEL[col]}
            elif verdict == "skipped":
                cells[col] = {"state": "todo", "ref": ref,
                              "why": "用例被跳过（未满足运行条件，例如未开 AI_NEW_E2E_FULL）"}
            else:
                cells[col] = {"state": "todo", "ref": ref,
                              "why": "还没有这条需求的实跑结果（跑 run_demand_cases.py 补）"}
        rows.append({"id": did, "domain": "", "mode": case.get("mode"),
                     "call": case.get("call"), "scenes": cells})
    return rows


def stats_of(rows):
    counts = {c: {s: 0 for s in STATES} for c in COLUMNS}
    for r in rows:
        for col in COLUMNS:
            st = r["scenes"][col]["state"]
            counts[col][st] = counts[col].get(st, 0) + 1
    return counts


def render(rows):
    body = {
        "generated_by": "scripts/gen_demand_scenes.py --write",
        "note": ("每条需求 × 每个场景 = 一个单点用例方法（test_<需求id>）。"
                 "by=这条需求自己的用例真跑了该场景；na=设计上不需要（给理由）；"
                 "defect=跑出来是真实缺陷，登记在 demand-defects.yaml，不冒充通过。"),
        "columns": {c: COL_LABEL[c] for c in COLUMNS},
        "stats": stats_of(rows),
        "demands": {r["id"]: {"mode": r["mode"], "call": r["call"], "scenes": r["scenes"]}
                    for r in rows},
    }
    return yaml.safe_dump(body, allow_unicode=True, sort_keys=False, width=200)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    rows = build()
    if args.write:
        OUT.write_text(render(rows), encoding="utf-8")
        print("写入 %s：%d 条 / %d 格" % (OUT.name, len(rows), len(rows) * len(COLUMNS)))
    if args.json:
        print(json.dumps({"stats": stats_of(rows)}, ensure_ascii=False, indent=2))
    if not (args.write or args.json):
        print(json.dumps({"count": len(rows)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
