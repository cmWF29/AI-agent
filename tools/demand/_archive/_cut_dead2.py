# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_cut_dead2.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性测试/死代码清理，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""第二轮：删掉因第一轮删除而新暴露的死符号，以及 _winjob.supported 属性。"""

import ast
import io
import os

ROOT = r"E:/AI/hive-ai"

TARGETS = {
    "ai_new/modules/agent_common/graph/private/_pure.py": ["_default_policy", "_resolve_gate"],
    "ai_new/modules/agent_common/memory/private/_pure.py": ["_dedupe"],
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
    out = "\n".join(l for i, l in enumerate(lines) if i not in drop)
    while "\n\n\n\n" in out:
        out = out.replace("\n\n\n\n", "\n\n\n")
    io.open(path, "w", encoding="utf-8", newline="\n").write(out)
    print("cut", rel, names)

# _winjob：删 @property supported
p = os.path.join(ROOT, "ai_new/modules/agent_common/plat/private/_winjob.py")
s = io.open(p, encoding="utf-8").read()
block = "    @property\n    def supported(self):\n        return self._handle is not None\n\n"
assert block in s, "supported 属性未找到"
io.open(p, "w", encoding="utf-8", newline="\n").write(s.replace(block, ""))
print("cut _winjob.supported")
