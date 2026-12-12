# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\src_dist.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；18 条断言来源统计，仅供追溯，不再维护

"""统计 18 条需求当前正文（what/how）里每条断言的来源分布。

口径：只看 what/how 两段的列表条目（含 observable/forbidden/inputs/nfr/errors/io 等子键），
条目行尾的 # 来源 注释分四类：原句 / 项目规则 / 平台约定 / 无来源。
do/expect 结构块不算断言，不计。
"""
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(r"E:\AI\hive-ai\ai_new\modules\agent_common\demand_engine\data\demands")
IDS = """click-machine cloud-audit-list cloud-configure cloud-connection-test cloud-probe-roundtrip
cloud-profile-delete cloud-profile-get cloud-profile-list cloud-profile-save cloud-profile-switch
cloud-project-status cloud-provider-list cloud-status code-docs code-docs-group code-docs-read
console-chrome console-shell""".split()

SRC = re.compile(r"#\s*来源[:：]\s*(.+)$")
ITEM = re.compile(r"^\s*-\s+\S")


def classify(note):
    if not note:
        return "无来源"
    n = note.strip()
    if "平台约定" in n or "平台既有约定" in n:
        return "平台约定"
    if "项目规则" in n:
        return "项目规则"
    if "原句" in n:
        return "原句"
    return "其它:" + n[:20]


def scan(path):
    text = path.read_text(encoding="utf-8").splitlines()
    sec, last, seen = None, None, []
    for line in text:
        if re.match(r"^(what|how|answers|gaps|do|expect):", line):
            sec = line.split(":")[0]
            continue
        if sec not in ("what", "how"):
            continue
        m = SRC.search(line)
        if m:
            last = m.group(1)          # 子键表头写的来源，对下面整段条目生效
            if ITEM.match(line):
                seen.append(classify(last))
            continue
        if ITEM.match(line):
            seen.append(classify(last))
    return seen


def main():
    total = Counter()
    per = {}
    for did in IDS:
        p = ROOT / (did + ".yaml")
        if not p.is_file():
            print("MISS %s" % did)
            continue
        c = Counter(scan(p))
        per[did] = c
        total.update(c)
    grand = sum(total.values())
    print("条目合计 %d" % grand)
    for k, v in total.most_common():
        print("  %-8s %4d  %5.1f%%" % (k, v, 100.0 * v / grand if grand else 0))
    print("\n按需求：")
    for did in IDS:
        if did not in per:
            continue
        c = per[did]
        print("  %-24s %3d 条  原句 %2d / 项目规则 %2d / 平台约定 %2d / 无来源 %d" % (
            did, sum(c.values()), c["原句"], c["项目规则"], c["平台约定"], c["无来源"]))


if __name__ == "__main__":
    sys.exit(main())
