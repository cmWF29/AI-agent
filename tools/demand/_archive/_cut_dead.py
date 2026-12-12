# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_cut_dead.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性测试/死代码清理，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""删除 gate_deadcode 报出的产品私有死函数（按 AST 定位，整块移除）。"""

import ast
import io
import os

ROOT = r"E:/AI/hive-ai"

TARGETS = {
    "ai_new/modules/agent/sandbox/private/_winpath.py": ["guard_rel"],
    "ai_new/modules/agent/sessions/private/_archive.py": ["archive_merge"],
    "ai_new/modules/agent_common/demand_engine/private/_engine.py": ["set_enabled"],
    "ai_new/modules/agent_common/graph/private/_pure.py": [
        "merge_branch_updates", "step_limit", "gate_reasons", "subprocess_checklist"],
    "ai_new/modules/agent_common/host/private/_profile.py": ["resolve_layered"],
    "ai_new/modules/agent_common/plat/private/_proc.py": ["supports_fork"],
    "ai_new/modules/agent_common/plat/private/_winjob.py": ["supported"],
}

for rel, names in TARGETS.items():
    path = os.path.join(ROOT, rel)
    src = io.open(path, encoding="utf-8").read()
    lines = src.split("\n")
    tree = ast.parse(src)
    drop = set()
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in names:
            start = min([node.lineno] + [d.lineno for d in node.decorator_list])
            drop.update(range(start - 1, node.end_lineno))
    # 一并吃掉紧邻的空行，避免留下连续空行
    keep = []
    for i, line in enumerate(lines):
        if i in drop:
            continue
        keep.append(line)
    out = "\n".join(keep)
    while "\n\n\n\n" in out:
        out = out.replace("\n\n\n\n", "\n\n\n")
    io.open(path, "w", encoding="utf-8", newline="\n").write(out)
    print("cut", rel, names)
