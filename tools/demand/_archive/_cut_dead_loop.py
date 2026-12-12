# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_cut_dead_loop.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性测试/死代码清理，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""循环：解析 gate_deadcode 输出 -> 按 AST 删除对应定义（含类方法） -> 直到无红或无可删。"""

import ast
import io
import os
import re
import subprocess
import sys

ROOT = r"E:/AI/hive-ai"
PAT = re.compile(r"([\w/\.\-]+\.py):(\d+) (\w+) — 定义后全仓无引用")


def dead():
    r = subprocess.run([sys.executable, "scripts/gate_deadcode.py"], cwd=ROOT,
                       capture_output=True, text=True)
    return PAT.findall(r.stdout + r.stderr)


def cut(rel, name):
    path = os.path.join(ROOT, rel)
    src = io.open(path, encoding="utf-8").read()
    lines = src.split("\n")
    tree = ast.parse(src)
    target = None
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name:
            target = node
    if target is None:
        return False
    start = min([target.lineno] + [d.lineno for d in target.decorator_list])
    drop = set(range(start - 1, target.end_lineno))
    out = "\n".join(l for i, l in enumerate(lines) if i not in drop)
    while "\n\n\n\n" in out:
        out = out.replace("\n\n\n\n", "\n\n\n")
    io.open(path, "w", encoding="utf-8", newline="\n").write(out)
    return True


for round_no in range(12):
    items = dead()
    if not items:
        print("deadcode 已清零（第 %d 轮）" % round_no)
        break
    print("第 %d 轮，命中 %d：" % (round_no, len(items)))
    for rel, _line, name in items:
        ok = cut(rel, name)
        print("   %s %s::%s" % ("cut" if ok else "skip", rel, name))
