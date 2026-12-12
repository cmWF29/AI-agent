# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_resign_inventory.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性诊断/搬运/历史脚本，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""按新的签名口径回填 ui-inventory.json 的 sig（视图区块未变，只是算法去掉了 answers 噪声）。"""

import io
import json
import os
import sys

ROOT = r"E:/AI/hive-ai"
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import gate_inventory as g  # noqa: E402

here = g.source_sig()
path = g.INV
inv = json.load(io.open(path, encoding="utf-8"))
old = (inv.get("sig") or {}).get("sha")
inv["sig"] = {"sha": here["sha"], "files": here["files"]}
io.open(path, "w", encoding="utf-8", newline="\n").write(
    json.dumps(inv, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
print("sig", old, "->", here["sha"], "files", here["files"])
