# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\eval_scan.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性评估脚本，仅供追溯，不再维护

"""扫描器命中率评估：召回（对已知 GT）+ 精度代理（符号是否在 yaml 原文里出现过）。"""
import io
import json
import os
import sys

import yaml

B = r"E:\AI\batches"
DEM = r"E:\AI\hive-ai\ai_new\modules\agent_common\demand_engine\data\demands"
BAK = r"E:\AI\spec-out\_yaml-before-reqwrite"

# 已知 GT：D9 拍板时确认过的 cloud-profile-save 缺口（正文缺、代码有）
GT = {
    "cloud-profile-save": [
        "company", "categories", "provider", "credential_ref", "created", "updated",
        "state_dir", "policy", "conflict_policy", "interval_s", "max_attempts",
        "max_body_bytes", "bad_policy", "bad_company", "bad_categories",
        "unknown_category", "bad_provider", "bad_conflict_policy",
    ],
}

KINDS = ("key_vs_io", "code_vs_errors", "default_vs_none", "path_vs_storage", "route_vs_route")


def load(path):
    return json.load(open(path, encoding="utf-8"))


def flagged(row):
    s = set()
    for k in KINDS:
        s |= {i["sym"] for i in row["findings"].get(k, [])}
    return s


def main():
    before = load(os.path.join(B, "scan-before.json"))
    rows = {r["id"]: r for r in before["rows"]}
    total = hit = 0
    for did, gts in GT.items():
        got = flagged(rows[did])
        h = [g for g in gts if g in got]
        total += len(gts)
        hit += len(h)
        print("[召回] %s：%d/%d，漏 %s" % (did, len(h), len(gts),
                                          [g for g in gts if g not in h]))
    print("召回合计 %.0f%%（%d/%d）" % (100.0 * hit / total, hit, total))

    # 精度代理：报出的符号在「写前 yaml 原文」里是否出现过
    absent = present = 0
    per = []
    for did, r in rows.items():
        if "findings" not in r:
            continue
        raw = io.open(os.path.join(BAK, did + ".yaml"), encoding="utf-8").read()
        got = flagged(r)
        a = [s for s in got if s.split("=")[-1] not in raw]
        p = [s for s in got if s.split("=")[-1] in raw]
        absent += len(a)
        present += len(p)
        per.append((did, len(got), len(a), len(p)))
    print("报出符号 %d：原文从未出现的 %d（真空缺候选）/ 原文出现过但不在声明字段的 %d" % (
        absent + present, absent, present))
    print("按需求：")
    for did, n, a, p in sorted(per, key=lambda x: -x[1]):
        print("  %-28s 报出%-4d 从未出现%-4d 别处出现%-4d" % (did, n, a, p))

    # 修复后残余
    after = load(os.path.join(B, "scan-after.json"))
    print("\n[修复后残余] 18 条报出合计 %d" % sum(len(flagged(r)) for r in after["rows"]
                                                if "findings" in r))
    return 0


if __name__ == "__main__":
    sys.exit(main())
