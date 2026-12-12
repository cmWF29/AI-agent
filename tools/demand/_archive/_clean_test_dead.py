# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_clean_test_dead.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性测试/死代码清理，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""清理测试文件里因删用例而残留的未使用 import 与只在被删用例里用过的辅助函数。

只动 ai_new/modules/agent_test/private/**，判定直接复用 gate_deadcode.scan() 的结果，
不另立一套口径。删完 py_compile 校验，失败即回滚该文件。
"""
import ast
import collections
import pathlib
import sys

ROOT = pathlib.Path("E:/AI/hive-ai")
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "lib"))
import gate_deadcode  # noqa: E402

res = gate_deadcode.scan(ROOT)
targets = collections.defaultdict(list)
for p in res["problems"]:
    if "agent_test" in p["file"] and p["kind"] in ("unused-import", "dead-function"):
        targets[p["file"]].append((p["kind"], p["line"], p["symbol"]))

removed = {"files": 0, "imports": 0, "functions": 0}
for rel, items in sorted(targets.items()):
    path = ROOT / rel
    src = path.read_text(encoding="utf-8")
    tree = ast.parse(src)
    spans = []  # (start_line, end_line)
    want_imp = {ln for k, ln, _ in items if k == "unused-import"}
    want_fn = {ln for k, ln, _ in items if k == "dead-function"}
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)) and node.lineno in want_imp:
            spans.append((node.lineno, node.end_lineno))
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.lineno in want_fn:
            start = min([node.lineno] + [d.lineno for d in node.decorator_list])
            spans.append((start, node.end_lineno))
    if not spans:
        continue
    lines = src.splitlines(keepends=True)
    for start, end in sorted(set(spans), reverse=True):
        del lines[start - 1:end]
    new = "".join(lines)
    try:
        ast.parse(new)
    except SyntaxError as e:  # 删出语法错就整文件跳过，不硬写
        print("SKIP %s：删除后语法错 %s" % (rel, e))
        continue
    path.write_text(new, encoding="utf-8")
    removed["files"] += 1
    removed["imports"] += len(want_imp & {s for s, _ in spans})
    removed["functions"] += len(want_fn & {s for s, _ in spans})

print("清理完成：文件 %d，import %d，函数 %d"
      % (removed["files"], removed["imports"], removed["functions"]))
