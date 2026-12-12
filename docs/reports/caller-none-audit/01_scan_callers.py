# -*- coding: utf-8 -*-
"""AST 审计：把 ai_new 下所有 api.call / api.acall / api.notify 调用的 caller 归属盘清楚。

分类：
  EXPLICIT_LITERAL : caller="xxx"（字面量）
  EXPLICIT_OTHER   : caller=<表达式>
  NONE_LITERAL     : caller=None  ← 越界嫌疑主体
  OMITTED          : 未传 caller（位置参数也没给）
  POSITIONAL       : 第三个位置参数
"""
from __future__ import annotations

import ast
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__)))))  # 仓库根
SRC = os.path.join(ROOT, "ai_new")

METHODS = {"call", "acall", "notify"}


def is_api_attr(node):
    # ctx.api.call / self.api.call / api.call / self.ctx.api.call
    if not isinstance(node, ast.Attribute):
        return False
    if node.attr not in METHODS:
        return False
    v = node.value
    return isinstance(v, ast.Attribute) and v.attr == "api"


def rel(path):
    return os.path.relpath(path, ROOT).replace("\\", "/")


def scan():
    rows = []
    for dirpath, dirnames, filenames in os.walk(SRC):
        dirnames[:] = [d for d in dirnames if d not in ("__pycache__", "gen")]
        for fn in filenames:
            if not fn.endswith(".py"):
                continue
            p = os.path.join(dirpath, fn)
            try:
                tree = ast.parse(open(p, encoding="utf-8").read(), filename=p)
            except SyntaxError as e:
                print("PARSE FAIL", rel(p), e, file=sys.stderr)
                continue
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                if not is_api_attr(node.func):
                    continue
                method = node.func.attr
                caller_kw = None
                for kw in node.keywords:
                    if kw.arg == "caller":
                        caller_kw = kw.value
                routes = []
                if node.args:
                    a0 = node.args[0]
                    if isinstance(a0, ast.Constant) and isinstance(a0.value, str):
                        routes.append(a0.value)
                    else:
                        routes.append("<expr:%s>" % type(a0).__name__)
                else:
                    routes.append("<none>")
                kind = ""
                detail = ""
                if caller_kw is not None:
                    if isinstance(caller_kw, ast.Constant) and caller_kw.value is None:
                        kind, detail = "NONE_LITERAL", "None"
                    elif isinstance(caller_kw, ast.Constant):
                        kind, detail = "EXPLICIT_LITERAL", str(caller_kw.value)
                    else:
                        kind = "EXPLICIT_OTHER"
                        detail = ast.unparse(caller_kw)
                else:
                    # 第三个位置参数
                    if len(node.args) >= 3:
                        a2 = node.args[2]
                        if isinstance(a2, ast.Constant) and a2.value is None:
                            kind, detail = "NONE_LITERAL", "None(pos)"
                        elif isinstance(a2, ast.Constant):
                            kind, detail = "POSITIONAL_LITERAL", repr(a2.value)
                        else:
                            kind, detail = "POSITIONAL_OTHER", ast.unparse(a2)
                    else:
                        kind, detail = "OMITTED", ""
                rows.append({
                    "file": rel(p),
                    "line": node.lineno,
                    "method": method,
                    "route": routes[0],
                    "kind": kind,
                    "detail": detail,
                    "func": current_func(tree, node),
                })
    return rows


def current_func(tree, target):
    """找包含该调用的最内层函数名。"""
    best = ""
    best_span = 10 ** 9
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            start = node.lineno
            end = max(getattr(n, "lineno", start) for n in ast.walk(node))
            if start <= target.lineno <= end:
                span = end - start
                if span < best_span:
                    best, best_span = node.name, span
    return best


if __name__ == "__main__":
    rows = scan()
    json.dump(rows, open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                      "_callers.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    from collections import Counter, defaultdict
    by_kind = Counter(r["kind"] for r in rows)
    print("TOTAL", len(rows))
    for k, v in by_kind.most_common():
        print(" ", k, v)
    print("\n--- NONE_LITERAL by file ---")
    cnt = Counter(r["file"] for r in rows if r["kind"] == "NONE_LITERAL")
    for f, c in cnt.most_common():
        print("%4d  %s" % (c, f))
    print("\n--- OMITTED by file ---")
    cnt2 = Counter(r["file"] for r in rows if r["kind"] == "OMITTED")
    for f, c in cnt2.most_common():
        print("%4d  %s" % (c, f))
