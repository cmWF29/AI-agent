# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\make_impl_queue.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：make_batches.py；impl 队列切批为一次性流程，仅供追溯

"""按模块族切 impl 核对队列（每组 ≤6 条，退役/契约不进队列）。"""
import json
import os
import sys
from collections import OrderedDict

import yaml

DEM = r"E:\AI\hive-ai\ai_new\modules\agent_common\demand_engine\data\demands"
PRIORITY = ["cloud", "archive", "artifacts", "auth", "store", "tickets"]


def family(did, rec):
    for step in ((rec.get("how") or {}).get("do") or []):
        if isinstance(step, dict) and isinstance(step.get("call"), str):
            mod = step["call"].split(".")[0]
            if mod not in ("store", "codec", "clock", "runtime", "config", "trace", "api"):
                return mod
    return did.split("-")[0]


def main():
    fams = OrderedDict()
    for name in sorted(os.listdir(DEM)):
        if not name.endswith(".yaml"):
            continue
        did = name[:-5]
        rec = yaml.safe_load(open(os.path.join(DEM, name), encoding="utf-8")) or {}
        if rec.get("enabled") is False or did == "platform-contract":
            continue
        fams.setdefault(family(did, rec), []).append(did)
    order = [f for f in PRIORITY if f in fams] + [f for f in fams if f not in PRIORITY]
    groups = []
    for f in order:
        ids = fams[f]
        for i in range(0, len(ids), 6):
            groups.append({"family": f, "ids": ids[i:i + 6],
                           "risk": "high" if f in PRIORITY else "normal"})
    json.dump(groups, open(r"E:\AI\batches\impl-queue.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("families=%d groups=%d demands=%d" % (
        len(fams), len(groups), sum(len(g["ids"]) for g in groups)))
    for i, g in enumerate(groups):
        print("%2d %-16s %-6s %s" % (i, g["family"], g["risk"], " ".join(g["ids"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
