# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_docsync_diag.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""在进程内跑 gate_docsync.scan，打印问题明细（只读诊断，不改仓库）。"""

import sys
import pathlib

ROOT = pathlib.Path("E:/AI/hive-ai")
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "lib"))
import gate_docsync  # noqa: E402

res = gate_docsync.scan(ROOT)
print("problems", len(res["problems"]))
for p in res["problems"]:
    print(p["kind"], p.get("file"), str(p.get("detail") or p.get("name") or "")[:120])
