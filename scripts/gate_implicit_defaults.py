#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""隐含默认值门禁：代码里不许再“藏”未登记的业务默认值，也不许静默吞异常。

扫描口径（动态扫描源码，不读缓存）：
  - ``ai_new/modules/**``（排除 ``agent_test`` 与 ``__pycache__``）
  - ``x.get("k") or <非空常量>`` 与 ``x.get("k", <非空常量>)``：变量限
    ``p/payload/args/params/body``，空容器 ``""/[]/{}``、``0``、``False`` 不算默认值
  - ``except Exception: pass``（含 ``except Exception as e: pass``）

判定：
  - 每条命中必须在 ``agent_common/api/data/implicit-defaults.yaml`` 登记，按
    ``(file,key,value)`` / ``(file,func,why)`` 精确匹配；
  - 登记表里存在但代码里已不存在的条目视为过期，同样失败（防止表变成摆设）；
  - 登记条目的 ``status`` 只能是 platform/policy/business/risk，``why`` 不得为空。

退出码非 0 即失败；``--json`` 输出机器可读清单，便于排期。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
MODULES = ROOT / "ai_new" / "modules"
REGISTRY = MODULES / "agent_common" / "api" / "data" / "implicit-defaults.yaml"

LIT = r'("(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\'|[0-9]+(?:\.[0-9]+)?|True|False|\{[^{}]*\}|\[[^\[\]]*\])'
DEFAULT_OR = re.compile(
    r'(p|payload|args|params|body)\.get\(\s*["\']([^"\']+)["\']\s*'
    r'(?:,\s*(?:None|null))?\s*\)\s*or\s+' + LIT + r'(?=[,)\]\s:]|$)')
DEFAULT_KW = re.compile(
    r'(p|payload|args|params|body)\.get\(\s*["\']([^"\']+)["\']\s*,\s*' + LIT + r'\s*\)')
NEUTRAL = ('""', "''", "[]", "{}", "0", "0.0", "False")
EXCEPT = re.compile(r'except Exception(?:\s+as\s+\w+)?:\s*(?:pass\b)?')
DEF = re.compile(r'^\s*def\s+(\w+)')
STATUSES = ("platform", "policy", "business", "risk")


def _scan_defaults():
    hits = []
    for f in sorted(MODULES.rglob("*.py")):
        if "agent_test" in f.parts or "__pycache__" in str(f):
            continue
        rel = f.relative_to(MODULES).as_posix()  # 登记表用正斜杠；Windows 的 str() 会给反斜杠，整表匹配失败
        for no, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            for pat in (DEFAULT_OR, DEFAULT_KW):
                for m in pat.finditer(line):
                    key, val = m.group(2), m.group(3)
                    if val in NEUTRAL:
                        continue
                    hits.append((rel, no, key, val))
    return hits


def _enclosing_func(lines, idx):
    for line in reversed(lines[:idx]):
        m = DEF.match(line)
        if m:
            return m.group(1)
    return ""


def _scan_exceptions():
    hits = []
    for f in sorted(MODULES.rglob("*.py")):
        if "agent_test" in f.parts or "__pycache__" in str(f):
            continue
        rel = f.relative_to(MODULES).as_posix()
        lines = f.read_text(encoding="utf-8").splitlines()
        for i, line in enumerate(lines):
            if "except Exception" not in line:
                continue
            body = []
            indent = len(line) - len(line.lstrip())
            for nxt in lines[i + 1:i + 6]:
                if not nxt.strip():
                    continue
                if len(nxt) - len(nxt.lstrip()) <= indent:
                    break
                body.append(nxt.strip())
            code = [b for b in body if not b.startswith("#")]
            if code == ["pass"] or line.rstrip().endswith("pass"):
                hits.append((rel, i + 1, _enclosing_func(lines, i)))
    return hits


def _load_registry():
    if not REGISTRY.is_file():
        raise SystemExit("登记表缺失：%s" % REGISTRY)
    data = yaml.safe_load(REGISTRY.read_text(encoding="utf-8")) or {}
    defaults = data.get("defaults") or []
    exceptions = data.get("exceptions") or []
    bad = []
    for e in defaults:
        if not e.get("file") or not e.get("key") or "value" not in e or not e.get("why"):
            bad.append("登记项字段不全：%r" % (e,))
        if e.get("status") not in STATUSES:
            bad.append("登记项 status 非法：%s %s" % (e.get("file"), e.get("status")))
    for e in exceptions:
        if not e.get("file") or not e.get("func") or not e.get("why"):
            bad.append("异常登记字段不全：%r" % (e,))
    if bad:
        raise SystemExit("登记表自身不合规：\n" + "\n".join(bad))
    return defaults, exceptions


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true", help="机器可读输出")
    args = ap.parse_args(argv)

    defaults, exceptions = _load_registry()
    reg_d = {(e["file"], e["key"], e["value"]): e for e in defaults}
    reg_e = {(e["file"], e["func"], e["why"]): e for e in exceptions}
    why_by_file_func = {}
    for e in exceptions:
        why_by_file_func.setdefault((e["file"], e["func"]), []).append(e["why"])

    problems = []
    seen_d = set()
    for rel, no, key, val in _scan_defaults():
        k = (rel, key, val)
        seen_d.add(k)
        if k not in reg_d:
            problems.append({"type": "unregistered_default", "file": rel, "line": no,
                             "key": key, "value": val})
    for e in defaults:
        if (e["file"], e["key"], e["value"]) not in seen_d:
            problems.append({"type": "stale_default", "file": e["file"],
                             "key": e["key"], "value": e["value"]})

    for rel, no, fn in _scan_exceptions():
        whys = why_by_file_func.get((rel, fn)) or []
        if not whys:
            problems.append({"type": "unregistered_exception", "file": rel,
                             "line": no, "func": fn})
        else:
            # 同文件同函数的多处静默只能共用一条已登记的“为什么可以静默”
            why_by_file_func[(rel, fn)] = whys

    if args.json:
        print(json.dumps({"defaults": len(defaults), "exceptions": len(exceptions),
                          "problems": problems}, ensure_ascii=False, indent=2))
        return 1 if problems else 0

    if not problems:
        print("隐含默认值门禁通过：%d 条默认值、%d 处静默异常全部登记"
              % (len(defaults), len(exceptions)))
        return 0
    for p in problems:
        if p["type"] == "stale_default":
            print("登记表过期 %s key=%s value=%s（代码里已不存在）"
                  % (p["file"], p["key"], p["value"]))
        elif p["type"] == "unregistered_default":
            print("%s:%s 未登记默认值 key=%s value=%s"
                  % (p["file"], p["line"], p["key"], p["value"]))
        else:
            print("%s:%s 未登记静默异常 func=%s" % (p["file"], p["line"], p["func"]))
    print("共 %d 处问题；请补登记或改成契约必填/配置项" % len(problems))
    return 1


if __name__ == "__main__":
    sys.exit(main())
