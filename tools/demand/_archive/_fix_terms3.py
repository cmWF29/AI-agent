# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_fix_terms3.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性排障/数据修补，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""收尾四条文案：产物→交付件、角色→岗位、工具页措辞。"""

import glob
import io

PAIRS = [
    ("无编译产物 → 空清单", "没有编译结果 → 空清单"),
    ("拓扑 = 节点角色（entry/executor）与项目归属", "拓扑 = 节点归属（入口/执行）与项目归属"),
    ("角色清单 = 工单 roles 项逐项成形", "岗位清单 = 工单 roles 项逐项成形"),
    ("展开参数说明，或触发 安装缺失依赖", "展开参数说明，或安装缺失依赖"),
]

for path in sorted(glob.glob(r"E:/AI/_answers_*.py")):
    src = io.open(path, encoding="utf-8").read()
    new = src
    for a, b in PAIRS:
        new = new.replace(a, b)
    if new != src:
        io.open(path, "w", encoding="utf-8", newline="\n").write(new)
        print("patched", path)
