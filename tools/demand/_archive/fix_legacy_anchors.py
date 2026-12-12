# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\fix_legacy_anchors.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性锚点修补，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""一次性修复：前 6 条红 yaml 的非法 verified_by（文件:行）机械转 state: 锚点。

- 只替换每个 qid 块内的 verified_by 行（兼容原值带不带引号），不动 value 与其他字节。
- 新锚点一律 JSON 双引号转义，避免 sym 含 ": " 等字符破坏 YAML。
- 改前备份到 E:/AI/spec-out/_yaml-before/<id>.red-anchor.yaml；若当前文件 YAML 已损坏，
  先从该备份自愈恢复。
- 锚点符号优先取证据行上方最近的 def/class；否则取证据 quote 中首个标识符；再否则用 quote 片段。
用法：python E:\\AI\\fix_legacy_anchors.py [id ...]   # 默认前 6 条
"""
import io
import os
import re
import sys
import json
import shutil
import subprocess
import importlib.util

import yaml

ROOT = r"E:/AI/hive-ai"
DEM = os.path.join(ROOT, "ai_new/modules/agent_common/demand_engine/data/demands")
OUT = r"E:/AI/spec-out"
BAK = os.path.join(OUT, "_yaml-before")
DEFAULT_IDS = ["api-snapshot", "archive-gc", "archive-observability",
               "archive-transparent-read", "artifacts-index", "artifacts-list"]


def load_gate():
    spec = importlib.util.spec_from_file_location(
        "gate_demand_qa", os.path.join(ROOT, "scripts", "gate_demand_qa.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def nearest_symbol(lines, line_no):
    for i in range(min(line_no - 1, len(lines) - 1), -1, -1):
        l = lines[i]
        m = re.match(r"\s*(?:async\s+)?def\s+([A-Za-z_]\w*)", l)
        if m:
            return m.group(1)
        m = re.match(r"\s*class\s+([A-Za-z_]\w*)", l)
        if m:
            return m.group(1)
    return None


def derive_anchor(gate, evs, rec):
    for ev in evs or []:
        rel = str(ev.get("file") or "").replace("\\", "/")
        try:
            ln = int(ev.get("line") or 0)
        except Exception:
            ln = 0
        quote = str(ev.get("quote") or "")
        if not rel.startswith("ai_new/") or not os.path.isfile(os.path.join(ROOT, rel)):
            continue
        lines = io.open(os.path.join(ROOT, rel), encoding="utf-8", errors="replace").read().split("\n")
        if not (1 <= ln <= len(lines)):
            continue
        sym = nearest_symbol(lines, ln) if rel.endswith(".py") else None
        if not sym:
            for tok in re.findall(r"[A-Za-z_][A-Za-z0-9_]{3,}", quote):
                if tok in lines[ln - 1]:
                    sym = tok
                    break
        if not sym:
            sym = quote.strip()[:80]
        anchor = "state:%s::%s" % (rel, sym)
        if gate.resolve_anchor(anchor, rec) is None:
            return anchor
    return "expect:1"


def fix_one(gate, did):
    ypath = os.path.join(DEM, did + ".yaml")
    jpath = os.path.join(OUT, did + ".json")
    bpath = os.path.join(BAK, did + ".red-anchor.yaml")

    raw = io.open(ypath, encoding="utf-8").read()
    try:
        rec = yaml.safe_load(raw) or {}
    except Exception:
        if os.path.isfile(bpath):
            shutil.copy2(bpath, ypath)
            raw = io.open(ypath, encoding="utf-8").read()
            rec = yaml.safe_load(raw) or {}
            print("[RECOVER] %s 从 .red-anchor.yaml 自愈恢复" % did)
        else:
            print("[FAIL] %s YAML 损坏且无备份" % did)
            return False

    data = json.load(io.open(jpath, encoding="utf-8")) if os.path.isfile(jpath) else {"answers": {}}
    jans = data.get("answers") or {}

    plan = []
    for qid, row in (rec.get("answers") or {}).items():
        if not isinstance(row, dict):
            continue
        old = str(row.get("verified_by") or "").strip()
        if not old:
            continue  # na 答案（na/by）无 verified_by，跳过
        if gate.resolve_anchor(old, rec) is None:
            continue  # 已合法
        new = derive_anchor(gate, (jans.get(qid) or {}).get("evidence"), rec)
        plan.append((qid, old, new))

    if not plan:
        print("[SKIP] %s 无需改锚点" % did)
        return True

    if not os.path.isfile(bpath):
        shutil.copy2(ypath, bpath)

    text = raw
    for qid, old, new in plan:
        pat = re.compile(
            r"(?m)^(  " + re.escape(qid) + r":\n(?:    .*\n)*?    verified_by: )[^\n]*?(\s*)$")
        replacement = lambda m: m.group(1) + json.dumps(new, ensure_ascii=False) + m.group(2)
        text2, n = pat.subn(replacement, text, count=1)
        if n != 1:
            print("[FAIL] %s %s 块内 verified_by 替换次数=%d" % (did, qid, n))
            return False
        text = text2

    try:
        yaml.safe_load(text)
    except Exception as exc:
        print("[FAIL] %s 替换后 YAML 解析失败：%s" % (did, exc))
        return False

    io.open(ypath, "w", encoding="utf-8", newline="\n").write(text)

    p = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "gate_demand_qa.py"),
                        "--only", did], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    ok = p.returncode == 0 and "GATE PASS" in p.stdout
    print(("[PASS] " if ok else "[FAIL] ") + "%s 改锚 %d 条" % (did, len(plan)))
    if not ok:
        for l in p.stdout.splitlines():
            if "RED" in l or "无锚" in l or "未知" in l or "Error" in l:
                print("   ", l[:220])
    return ok


def main():
    ids = sys.argv[1:] or DEFAULT_IDS
    gate = load_gate()
    bad = 0
    for did in ids:
        if not fix_one(gate, did):
            bad += 1
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
