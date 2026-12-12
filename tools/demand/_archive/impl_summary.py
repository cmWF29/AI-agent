# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\impl_summary.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：clarify_counts.py；批次实现汇总仅供追溯

"""汇总 _impl 下所有 verify.json：按 kind 计数，并把「用例缺口」从 missing 里分出来。"""
import glob
import json
import os
import sys

D = r"E:\AI\spec-out\_impl"
TEST_HINT = ("测试", "用例", "没有覆盖", "test")


def main():
    rows = []
    tot = {"conflict": 0, "undeclared": 0, "missing": 0, "missing_test": 0,
           "missing_impl": 0}
    time_items = []
    for p in sorted(glob.glob(os.path.join(D, "*.verify.json"))):
        did = os.path.basename(p)[:-len(".verify.json")]
        v = json.load(open(p, encoding="utf-8"))
        c = {"conflict": 0, "undeclared": 0, "missing": 0, "missing_test": 0}
        for x in v.get("drift") or []:
            k = x.get("kind")
            if k == "missing":
                blob = (x.get("impl") or "") + (x.get("test") or "")
                if any(h in blob for h in TEST_HINT):
                    c["missing_test"] += 1
                    continue
            if k in c:
                c[k] += 1
        for x in v.get("drift") or []:
            blob = json.dumps(x, ensure_ascii=False)
            if "UTC+8" in blob or "+08:00" in blob or "epoch" in blob:
                time_items.append(did)
        if c["conflict"] or c["undeclared"] or c["missing"] or c["missing_test"]:
            rows.append((did, c))
        tot["conflict"] += c["conflict"]
        tot["undeclared"] += c["undeclared"]
        tot["missing"] += c["missing"]
        tot["missing_test"] += c["missing_test"]
    print("verify 文件=%d，有 drift 的需求=%d" % (
        len(glob.glob(os.path.join(D, "*.verify.json"))), len(rows)))
    print("conflict=%d undeclared=%d missing(实现)=%d missing(用例)=%d" % (
        tot["conflict"], tot["undeclared"], tot["missing"], tot["missing_test"]))
    print("\n%-26s %-9s %-11s %-8s %-8s" % ("id", "conflict", "undeclared", "missing", "缺用例"))
    for did, c in rows:
        print("%-26s %-9d %-11d %-8d %-8d" % (
            did, c["conflict"], c["undeclared"], c["missing"], c["missing_test"]))
    print("\n涉及时区/epoch 的需求 %d 条：%s" % (len(set(time_items)), ", ".join(sorted(set(time_items)))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
