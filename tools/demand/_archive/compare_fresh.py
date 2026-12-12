# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\compare_fresh.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：clarify_counts.py；一次性对照统计，仅供追溯

"""对比 _fresh（无继承）与 _fresh2（有 inherit）的四类计数变化，只算两边都有的需求。"""
import io
import json
import os
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(r"E:\AI\hive-ai")
A = Path(r"E:\AI\spec-out\_fresh")
B = Path(r"E:\AI\spec-out\_fresh2")
FOUR = ("Q.data.encoding", "Q.life.owner", "Q.life.retire", "Q.compat.rename")
COUNT = re.compile(r"answered=(\d+)\s+partial=(\d+)\s+na=(\d+)\s+unspecified=(\d+)")


def run(d, did):
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    out = subprocess.run([sys.executable, "scripts/gate_demand_qa.py", "--clarify",
                          "--only", did, "--clarify-dir", str(d)],
                         cwd=str(REPO), capture_output=True, text=True, encoding="utf-8",
                         errors="replace", env=env)
    text = (out.stdout or "") + (out.stderr or "")
    m = COUNT.search(text)
    if not m:
        return None, []
    gaps = [ln.split()[2] for ln in text.splitlines() if ln.startswith("UNSPEC")]
    return tuple(int(x) for x in m.groups()), gaps


def main():
    ids = sorted(p.name[:-len(".clarify.json")] for p in B.glob("*.clarify.json"))
    ta = [0, 0, 0, 0]
    tb = [0, 0, 0, 0]
    four_a = four_b = 0
    rows = []
    for did in ids:
        ca, ga = run(A, did)
        cb, gb = run(B, did)
        if ca is None or cb is None:
            rows.append((did, None, None, None))
            continue
        for i in range(4):
            ta[i] += ca[i]
            tb[i] += cb[i]
        fa = sum(1 for q in ga if q in FOUR)
        fb = sum(1 for q in gb if q in FOUR)
        four_a += fa
        four_b += fb
        rows.append((did, ca, cb, (fa, fb)))
    print("%-24s %-18s %-18s 四类" % ("id", "旧 a/p/na/unspec", "新 a/p/na/unspec"))
    for did, ca, cb, f in rows:
        if ca is None:
            print("%-24s 缺产物" % did)
            continue
        print("%-24s %-18s %-18s %d→%d" % (
            did, "%d/%d/%d/%d" % ca, "%d/%d/%d/%d" % cb, f[0], f[1]))
    print("\n合计 旧 %d/%d/%d/%d → 新 %d/%d/%d/%d（%d 条需求）" % (
        ta[0], ta[1], ta[2], ta[3], tb[0], tb[1], tb[2], tb[3], len(ids)))
    print("四类缺口 %d → %d" % (four_a, four_b))
    return 0


if __name__ == "__main__":
    sys.exit(main())
