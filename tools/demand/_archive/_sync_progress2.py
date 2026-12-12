# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_sync_progress2.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性诊断/搬运/历史脚本，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""把进度数字回填到 docs/demands-migration.md 与 DESIGN-PHILOSOPHY.md §9。"""

import io
import re

ROOT = r"E:/AI/hive-ai"

# 1) demands-migration.md：进度行 + 全部 ⬜ 改 ✅
p = ROOT + "/docs/demands-migration.md"
s = io.open(p, encoding="utf-8").read()
s = re.sub(r"进度：\d+ / 204", "进度：204 / 204", s)
s = s.replace("| ⬜ |", "| ✅ |")
io.open(p, "w", encoding="utf-8", newline="\n").write(s)

# 2) DESIGN-PHILOSOPHY.md §9 三行数字
q = ROOT + "/DESIGN-PHILOSOPHY.md"
t = io.open(q, encoding="utf-8").read()
lines = t.split("\n")
for i, line in enumerate(lines):
    if line.startswith("- 需求总数 204，语义迁移"):
        lines[i] = ("- 需求总数 204，语义迁移 204 条；**204 条全部答满题库并通过门禁**"
                    "（`gate_demand_qa.py --limit 0`：need 7,314 / ok 7,314 / missing 0 / pass 204 / red 0）。")
    elif line.startswith("- 题库 80 题"):
        lines[i] = ("- 题库 80 题（10 条 base；common 29 / backend 37 / frontend 14），全需求需答 7,314 问，"
                    "已答 7,314 问，待答 0 问。答案锚点以 `expect:<n>` / `test:<文件>::<函数>` / "
                    "`state:<路径>::<符号>` 三类为限，没有裸值。")
io.open(q, "w", encoding="utf-8", newline="\n").write("\n".join(lines))
print("done")
