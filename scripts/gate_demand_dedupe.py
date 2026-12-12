#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""分层去重门禁（D25）：同一语义在平台契约与需求正文里重复声明即红。

判据：同一语义只允许一个权威出处。平台契约（id 以 platform- 开头）里已写的断言，
需求正文若逐字/近似重复，就是在复制措辞——必须改成 inherit + 引用原句。
白名单只有一种形态：**引用**（该行写明「引用」或带 `依据：platform-<id>` 且原文加引号）。

用法：
  python scripts/gate_demand_dedupe.py            # 扫 ai_new/.../demands
  python scripts/gate_demand_dedupe.py --dir <demands 目录>
  python scripts/gate_demand_dedupe.py --selftest # 一正一反

退出码：0 绿；1 有重复；2 参数/数据错误。
"""
from __future__ import annotations

import argparse
import difflib
import io
import os
import re
import sys
import tempfile

try:
    import yaml
except ImportError:  # pragma: no cover
    print("缺 pyyaml：pip install -r scripts/requirements.txt")
    raise SystemExit(2)

HERE = os.path.dirname(os.path.abspath(__file__))
DEM = os.path.join(os.path.dirname(HERE), "ai_new", "modules", "agent_common",
                   "demand_engine", "data", "demands")
MIN_LEN = 24          # 短于这个长度不算语义（「无」这种不用去重）
RATIO = 0.88          # 近似重复阈值
CITE = ("引用", "依据：platform-")


def strings_of(node):
    """递归收集 yaml 里的字符串叶子。"""
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for v in node.values():
            yield from strings_of(v)
    elif isinstance(node, list):
        for v in node:
            yield from strings_of(v)


def norm(text: str) -> str:
    t = re.sub(r"#.*$", "", text)              # 去行内注释（来源标注）
    t = t.replace("'", "").replace('"', "")
    return re.sub(r"[\s，。；、：（）()「」【】,.;:]+", "", t)


def is_citation(line: str) -> bool:
    return any(k in line for k in CITE)


def line_of(raw_lines, fragment: str) -> int:
    key = norm(fragment)[:12]
    if not key:
        return 0
    for i, line in enumerate(raw_lines, 1):
        if key and key in norm(line):
            return i
    return 0


def load(path):
    return yaml.safe_load(io.open(path, encoding="utf-8")) or {}


def contract_sentences(dirpath):
    out = []
    for name in sorted(os.listdir(dirpath)):
        if not name.endswith(".yaml"):
            continue
        did = name[:-5]
        if not did.startswith("platform-"):
            continue
        doc = load(os.path.join(dirpath, name))
        for s in strings_of(doc.get("what") or {}):
            n = norm(s)
            if len(n) >= MIN_LEN:
                out.append((did, s, n))
    return out


def scan(dirpath: str):
    contracts = contract_sentences(dirpath)
    reds, checked = [], 0
    for name in sorted(os.listdir(dirpath)):
        if not name.endswith(".yaml"):
            continue
        did = name[:-5]
        if did.startswith("platform-"):
            continue
        path = os.path.join(dirpath, name)
        raw_lines = io.open(path, encoding="utf-8").read().splitlines()
        doc = load(path)
        for s in strings_of({k: v for k, v in doc.items() if k in ("what", "how")}):
            n = norm(s)
            if len(n) < MIN_LEN:
                continue
            checked += 1
            for cid, ctext, cn in contracts:
                if cn in n or n in cn:
                    ratio = 1.0
                else:
                    ratio = difflib.SequenceMatcher(None, cn, n).ratio()
                if ratio < RATIO:
                    continue
                ln = line_of(raw_lines, s)
                raw = raw_lines[ln - 1] if 0 < ln <= len(raw_lines) else ""
                if is_citation(raw):
                    continue          # 白名单：引用形态
                reds.append("%s:%d 与 %s 重复（相似度 %.2f）：%s" % (
                    name, ln, cid, ratio, s[:40].replace("\n", " ")))
                break
    return reds, checked, len(contracts)


def _selftest() -> int:
    tmp = tempfile.mkdtemp(prefix="dedupe-")
    contract = ("id: platform-t\nwhat:\n  observable:\n"
                "  - '时间统一 UTC+8 的 ISO8601 字符串，跨模块只传这个字符串，不转本地时区。'\n")
    dup = ("id: dup-demand\nwhat:\n  observable:\n"
           "  - '时间统一 UTC+8 的 ISO8601 字符串，跨模块只传这个字符串，不转本地时区。'\n")
    cite = ("id: cite-demand\nwhat:\n  observable:\n"
            "  - '引用 platform-t：时间统一 UTC+8 的 ISO8601 字符串，跨模块只传这个字符串，不转本地时区。'\n")
    io.open(os.path.join(tmp, "platform-t.yaml"), "w", encoding="utf-8").write(contract)
    io.open(os.path.join(tmp, "dup-demand.yaml"), "w", encoding="utf-8").write(dup)
    io.open(os.path.join(tmp, "cite-demand.yaml"), "w", encoding="utf-8").write(cite)
    reds, checked, ncon = scan(tmp)
    ok = len(reds) == 1 and "dup-demand" in reds[0] and ncon == 1 and checked >= 2
    print("selftest %s（复制被拦 1 条 / 引用放行 / 契约句 %d 条）" % ("PASS" if ok else "FAIL", ncon))
    if not ok:
        for r in reds:
            print("  " + r)
    return 0 if ok else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="分层去重：同一语义只允许一个权威出处")
    ap.add_argument("--dir", default=DEM)
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    if args.selftest:
        return _selftest()
    reds, checked, ncon = scan(args.dir)
    print("* 平台契约句 %d 条；需求正文句 %d 条参与比对" % (ncon, checked))
    for r in reds:
        print("  ✗ " + r)
    if reds:
        print("✗ 去重门禁红：%d 处语义重复（契约已有，需求又抄了一遍）" % len(reds))
        print("  怎么做：删掉需求里的重复措辞，改成 inherit: [platform-*] + 引用原句（写明「引用」或「依据：platform-<id>」）")
        return 1
    print("✓ 去重门禁绿：无重复声明")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
