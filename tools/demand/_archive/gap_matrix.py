# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\gap_matrix.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：clarify_counts.py 与 b_export_gaps.py

"""把 18 条需求的新答产物按「每缺哪几题」汇总成一张表。

读：E:\\AI\\spec-out\\_fresh\\<id>.clarify.json
跑：python E:\\AI\\hive-ai\\scripts\\gate_demand_qa.py --clarify --only <id> --clarify-dir <fresh>
写：E:\\AI\\batches\\req-clarify-gaps.md
"""
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

AI = Path(r"E:\AI")
REPO = AI / "hive-ai"
FRESH = AI / "spec-out" / "_fresh"
OUT = AI / "batches" / "req-clarify-gaps.md"

IDS = [
    "click-machine", "cloud-audit-list", "cloud-configure", "cloud-connection-test",
    "cloud-probe-roundtrip", "cloud-profile-delete", "cloud-profile-get", "cloud-profile-list",
    "cloud-profile-save", "cloud-profile-switch", "cloud-project-status", "cloud-provider-list",
    "cloud-status", "code-docs", "code-docs-group", "code-docs-read",
    "console-chrome", "console-shell",
]

UNSPEC = re.compile(r"^UNSPEC\s+(\S+)\s+(\S+)\s+(.*)$")
COUNT = re.compile(r"answered=(\d+)\s+partial=(\d+)\s+na=(\d+)\s+unspecified=(\d+)")


def run_one(did):
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    proc = subprocess.run(
        [sys.executable, "scripts/gate_demand_qa.py", "--clarify", "--only", did,
         "--clarify-dir", str(FRESH)],
        cwd=str(REPO), capture_output=True, text=True, encoding="utf-8", errors="replace", env=env,
    )
    out = (proc.stdout or "") + (proc.stderr or "")
    m = COUNT.search(out)
    counts = tuple(int(x) for x in m.groups()) if m else (0, 0, 0, 0)
    gaps = []
    for line in out.splitlines():
        u = UNSPEC.match(line.strip())
        if u:
            why = u.group(3).strip()
            why = why.split("缺:", 1)[1].strip() if "缺:" in why else why
            gaps.append((u.group(2), why))
    return counts, gaps


def main():
    rows, all_gaps = [], Counter()
    for did in IDS:
        if not (FRESH / ("%s.clarify.json" % did)).is_file():
            rows.append((did, None, [("—", "无 _fresh 产物")]))
            continue
        counts, gaps = run_one(did)
        for qid, _ in gaps:
            all_gaps[qid] += 1
        rows.append((did, counts, gaps))

    lines = ["# 18 条需求：新正文重答后的红线逐题清单", "",
             "口径：`gate_demand_qa.py --clarify --only <id> --clarify-dir E:\\AI\\spec-out\\_fresh`；",
             "题集＝该需求激活题全集（漏答即 unspecified 红）。", ""]
    for did, counts, gaps in rows:
        if counts is None:
            lines.append("## %s（%s）" % (did, gaps[0][1]))
            lines.append("")
            continue
        a, p, n, u = counts
        lines.append("## %s — answered=%d partial=%d na=%d unspecified=%d" % (did, a, p, n, u))
        lines.append("")
        for qid, why in gaps:
            lines.append("- `%s` — %s" % (qid, why))
        lines.append("")

    lines += ["## 跨需求缺口频次（该题在几条需求上红）", ""]
    for qid, c in all_gaps.most_common():
        lines.append("- `%s`：%d / 18 条" % (qid, c))
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("report: %s" % OUT)
    print("gap kinds: %d" % len(all_gaps))
    print("top: %s" % ", ".join("%s×%d" % (q, c) for q, c in all_gaps.most_common(10)))


if __name__ == "__main__":
    main()
