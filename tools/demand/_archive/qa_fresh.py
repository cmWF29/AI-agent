# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\qa_fresh.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性模型批跑，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""按需求逐条做"全新上下文"问答：一条需求一次独立 completion，串行推进。

为什么是脚本而不是在同一段对话里答：
- 主对话上下文长到几十万 token，模型会复用已有答案形状（模板化），这是本工程
  上一轮 7,314 条答案失真的根因；
- 这里每条需求都从零组装输入（需求 yaml + 该需求 do 树指向的源码 + 命中题面），
  调一次模型，拿回结构化答案，再逐条回查证据，对不上就作废。

用法：
  python E:\\AI\\qa_fresh.py --only ticket-list      # 单条
  python E:\\AI\\qa_fresh.py --all --limit 3          # 前 3 条串行
  python E:\\AI\\qa_fresh.py --all --resume           # 跳过已产出的
"""
from __future__ import annotations

import argparse
import io
import json
import os
import re
import sys
import time
from pathlib import Path

import yaml

ROOT = Path(r"E:/AI/hive-ai")
DEMANDS = ROOT / "ai_new/modules/agent_common/demand_engine/data/demands"
MODULES = ROOT / "ai_new/modules"
OUT = Path(r"E:/AI/qa_out")
TODO = Path(r"E:/AI/qa_todo.md")

sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "lib"))

BASE = os.environ["ANTHROPIC_BASE_URL"].rstrip("/")
TOKEN = os.environ["ANTHROPIC_AUTH_TOKEN"]
MODEL = os.environ.get("ANTHROPIC_MODEL") or "deepseek-chat"

BUDGET = 90_000          # 单次输入字符预算（源码 + 题面）
PER_FILE = 14_000        # 单文件上限
APPLY = [False]          # --apply 时才写回 yaml


# ---------------------------------------------------------------- 题库口径

def load_gate():
    import importlib.util
    spec = importlib.util.spec_from_file_location("gate_demand_qa", ROOT / "scripts" / "gate_demand_qa.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def questions_for(gate, rec):
    """该需求实际要答的题（与门禁同一口径），返回 [(qid, 题面)]。"""
    bank = yaml.safe_load(io.open(ROOT / "docs/demand-question-bank.yaml", encoding="utf-8"))["questions"]
    rs = gate.routes(rec.get("do"))
    text = yaml.safe_dump(rec, allow_unicode=True)
    layers = gate.demand_layers(rec, rs)
    out = []
    for q in bank:
        if not (q.get("base") or gate.applies(q, rec, rs, text)):
            continue
        if not gate.in_layer(q, layers):
            continue
        if not gate.followup_active(q, {}):
            continue
        out.append((q["id"], str(q.get("ask") or "").strip()))
    return out


# ---------------------------------------------------------------- 源码定位

def module_dir(cap: str):
    """能力名 -> 包目录。tickets.record_path -> ai_new/modules/agent*/tickets"""
    head = (cap or "").split(".")[0].strip()
    if not head:
        return None
    for sub in ("agent", "agent_common"):
        cand = MODULES / sub / head
        if cand.is_dir():
            return cand
    for cand in MODULES.glob("*/" + head):
        if cand.is_dir():
            return cand
    return None


def caps_of(rec, extra_recs):
    caps = set()
    def walk(node):
        if isinstance(node, dict):
            for k, v in node.items():
                if k == "call" and isinstance(v, str):
                    caps.add(v)
                walk(v)
        elif isinstance(node, list):
            for x in node:
                walk(x)
    walk(rec.get("do") or [])
    for r in extra_recs:
        walk(r.get("do") or [])
    return sorted(caps)


def source_files(rec, extra_recs):
    files, seen = [], set()
    for cap in caps_of(rec, extra_recs):
        d = module_dir(cap)
        if not d:
            continue
        for f in [d / "__init__.py"] + sorted((d / "private").glob("*.py")):
            if f.is_file() and f not in seen:
                seen.add(f)
                files.append(f)
    return files


def read_clip(path: Path, limit=PER_FILE):
    txt = io.open(path, encoding="utf-8").read()
    if len(txt) <= limit:
        return txt
    return txt[:limit] + "\n# …（截断，共 %d 字符）\n" % len(txt)


# ---------------------------------------------------------------- 组 prompt

SYS = """你是需求澄清员，只做一件事：给一条需求的每个问题写出**可回查**的答案。

铁律（违反即作废）：
1. 语义类问题（什么算成功、边界、该拒什么、承诺什么）只许从需求自身的
   `description` / `expect.promise` / `expect.cases` 里得出，evidence 指向需求
   yaml（路径写 dem:demands/x.yaml）。**不许拿代码行为倒推需求语义。**
2. 契约类问题（调用顺序、落盘位置、错误码、返回字段、并发与幂等机制）可以读
   源码得出，evidence 必须指向源码的具体一行。
3. 写不出证据的题写 G 行说明缺什么，不许编。行号必须真实存在于所给文本。

输出格式（严格照抄，不要 JSON、不要代码块）：
@@ <题号>
V <一句话结论，中文，说清判定/边界/落点，不要复述题面>
E <src:相对路径 或 dem:demands/x.yaml>|<行号>
> <该行原文片段，≥8 字，必须逐字来自该行>
E <第二条证据，可省略>|<行号>
> <该行原文片段>
G <本题证据不足时写这里，替代 V 行>
@@ <下一个题号>
..."""


def build_input(demand, rec, qs, files):
    parts = []
    dem_text = io.open(DEMANDS / (demand + ".yaml"), encoding="utf-8").read()
    # 去掉已有 answers，避免模型照抄旧答案
    dem_wo = re.split(r"(?m)^answers:\s*$", dem_text)[0].rstrip()
    parts.append("## 需求原文（dem:demands/%s.yaml，行号以本段为准）\n%s" % (demand, dem_wo))
    qtext = "\n".join("- %s | %s" % (q, t) for q, t in qs)
    parts.append("## 要答的题（共 %d）\n%s" % (len(qs), qtext))
    for f in files:
        rel = f.relative_to(ROOT).as_posix()
        parts.append("## 源码 src:%s\n```python\n%s\n```" % (rel, read_clip(f)))
    text = "\n\n".join(parts)
    if len(text) > BUDGET:
        text = text[:BUDGET] + "\n\n（输入超预算，后续源码已截断）"
    return text, len(dem_wo.split("\n"))


# ---------------------------------------------------------------- 调模型

def call(model_text, retries=2):
    import urllib.request
    body = json.dumps({
        "model": MODEL,
        "max_tokens": 8000,
        "system": SYS,
        "messages": [{"role": "user", "content": model_text}],
    }).encode("utf-8")
    req = urllib.request.Request(BASE + "/v1/messages", data=body, method="POST",
                                 headers={"x-api-key": TOKEN,
                                          "anthropic-version": "2023-06-01",
                                          "content-type": "application/json"})
    last = ""
    for i in range(retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=600) as r:
                data = json.loads(r.read().decode("utf-8"))
            txt = "".join(b.get("text", "") for b in data.get("content") or [])
            return txt, data.get("usage") or {}
        except Exception as exc:  # noqa: BLE001
            last = "%s: %s" % (type(exc).__name__, exc)
            time.sleep(3 * (i + 1))
    raise RuntimeError(last)


def parse_blocks(txt):
    """把 @@ / V / E / > / G 的行式输出解析成 {qid: {value|gap, evidence[]}}。"""
    out, cur, pending = {}, None, None
    for raw in txt.split("\n"):
        line = raw.rstrip()
        if line.startswith("@@"):
            cur = line[2:].strip().strip("`").strip()
            if cur:
                out.setdefault(cur, {"evidence": []})
        elif cur is None:
            continue
        elif line.startswith("V "):
            out[cur]["value"] = line[2:].strip()
        elif line.startswith("G "):
            out[cur]["gap"] = line[2:].strip()
        elif line.startswith("E "):
            head = line[2:].strip()
            f, _, ln = head.rpartition("|")
            try:
                ln = int(re.sub(r"\D", "", ln) or 0)
            except ValueError:
                ln = 0
            pending = {"file": f.strip(), "line": ln, "quote": ""}
            out[cur]["evidence"].append(pending)
        elif line.startswith(">") and pending is not None:
            pending["quote"] = line[1:].strip().strip("`").strip()
    for v in out.values():
        v["evidence"] = [e for e in v["evidence"] if e.get("quote")]
    return out


# ---------------------------------------------------------------- 回查

def audit(ans, demand, dem_lines):
    """逐条回查 evidence：文件在、行号在范围内、quote 是该行子串。"""
    value = ans.get("value")
    evs = ans.get("evidence") or []
    if not value:
        return False, "缺 value"
    if not evs:
        return False, "缺 evidence"
    for ev in evs:
        f = str(ev.get("file") or "")
        ln = int(ev.get("line") or 0)
        quote = str(ev.get("quote") or "").strip()
        if not quote or ln <= 0:
            return False, "evidence 不完整"
        if f.startswith("dem:"):
            rel = f[4:]
            if rel.split("/")[-1] != demand + ".yaml":
                return False, "dem 指向别的需求"
            lines = dem_lines
        elif f.startswith("src:"):
            p = ROOT / f[4:]
            if not p.is_file():
                return False, "源码不存在: %s" % f[4:]
            lines = io.open(p, encoding="utf-8").read().split("\n")
        else:
            return False, "evidence 前缀非法: %s" % f
        if ln > len(lines):
            return False, "行号越界 %s:%d" % (f, ln)
        norm = lambda s: re.sub(r"\s+", "", s)
        if norm(quote) not in norm(lines[ln - 1]):
            return False, "quote 不在该行 %s:%d" % (f, ln)
    return True, ""


# ---------------------------------------------------------------- 主流程

def write_back(demand, good, gaps):
    """把通过回查的答案写回需求 yaml：answers 段重建，缺证据的进 gaps 段。"""
    path = DEMANDS / (demand + ".yaml")
    txt = io.open(path, encoding="utf-8").read()
    head = re.split(r"(?m)^answers:\s*$", txt)[0].rstrip()
    head = re.split(r"(?m)^gaps:\s*$", head)[0].rstrip()

    answers = {}
    for q, ans in good.items():
        if "gap" in ans and not ans.get("value"):
            gaps[q] = ans["gap"]
            continue
        evs = ans["evidence"]
        first = evs[0]
        f = first["file"]
        if f.startswith("dem:"):
            anchor = "dem:demands/%s.yaml#%d" % (demand, first["line"])
        else:
            anchor = "line:%s#%d" % (f[4:], first["line"])
        answers[q] = {
            "value": ans["value"],
            "verified_by": anchor,
            "evidence": ["%s|%d|%s" % (e["file"], e["line"], e["quote"]) for e in evs],
            "provenance": "fresh-agent",
        }

    body = head + "\n"
    if answers:
        body += "answers:\n" + ind(yaml.safe_dump(answers, allow_unicode=True, sort_keys=False, width=200))
    if gaps:
        g = [{"q": k, "need": v} for k, v in sorted(gaps.items())]
        body += "gaps:\n" + ind(yaml.safe_dump(g, allow_unicode=True, sort_keys=False, width=200))
    io.open(path, "w", encoding="utf-8", newline="\n").write(body.rstrip() + "\n")


def ind(text, n=2):
    return "".join((" " * n + ln if ln.strip() else ln) for ln in text.splitlines(True))


def todo_write(ids):
    lines = ["# 需求澄清 todo（每条一次全新上下文，串行）", ""]
    for d in ids:
        lines.append("- [ ] %s" % d)
    io.open(TODO, "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")


def todo_tick(demand, ok):
    if not TODO.is_file():
        return
    txt = io.open(TODO, encoding="utf-8").read()
    mark = "x" if ok else "!"
    txt = re.sub(r"(?m)^- \[[ x!]\] %s$" % re.escape(demand), "- [%s] %s" % (mark, demand), txt)
    io.open(TODO, "w", encoding="utf-8", newline="\n").write(txt)


def run_one(gate, demand):
    path = DEMANDS / (demand + ".yaml")
    rec = yaml.safe_load(io.open(path, encoding="utf-8"))
    qs = questions_for(gate, rec)
    files = source_files(rec, [])
    text, dem_line_base = build_input(demand, rec, qs, files)
    started = time.time()
    raw, usage = call(text)
    OUT.mkdir(exist_ok=True)
    (OUT / (demand + ".raw.txt")).write_text(raw, encoding="utf-8")
    answers = parse_blocks(raw)
    dem_lines = io.open(path, encoding="utf-8").read().split("\n")

    good, bad = {}, {}
    for q, _t in qs:
        ans = answers.get(q)
        if not ans:
            bad[q] = "模型未答"
            continue
        if "gap" in ans and not ans.get("value"):
            good[q] = {"gap": ans["gap"]}
            continue
        ok, why = audit(ans, demand, dem_lines)
        if ok:
            good[q] = {"value": ans["value"], "evidence": ans["evidence"]}
        else:
            bad[q] = why

    OUT.mkdir(exist_ok=True)
    (OUT / (demand + ".json")).write_text(json.dumps({
        "demand": demand, "ok": good, "bad": bad,
        "usage": usage, "seconds": round(time.time() - started, 1),
        "src_files": [f.relative_to(ROOT).as_posix() for f in files],
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    if APPLY[0]:
        write_back(demand, good, {})
    todo_tick(demand, not bad)
    gap_n = sum(1 for v in good.values() if "gap" in v and not v.get("value"))
    return len(good) - gap_n, len(bad), len(qs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--apply", action="store_true", help="把结果写回需求 yaml")
    args = ap.parse_args()
    APPLY[0] = args.apply

    gate = load_gate()
    ids = sorted(p.stem for p in DEMANDS.glob("*.yaml"))

    if args.only:
        targets = [args.only]
    elif args.all:
        targets = ids
        todo_write(ids)
    else:
        print("需要 --only 或 --all")
        return 2

    if args.resume:
        targets = [d for d in targets if not (OUT / (d + ".json")).is_file()]
    if args.limit:
        targets = targets[:args.limit]

    total_ok = total_bad = 0
    for i, d in enumerate(targets, 1):
        try:
            ok, bad, n = run_one(gate, d)
            total_ok += ok
            total_bad += bad
            print("[%d/%d] %-28s 题 %d | 过 %d | 废 %d" % (i, len(targets), d, n, ok, bad), flush=True)
        except Exception as exc:  # noqa: BLE001
            print("[%d/%d] %-28s 失败 %s" % (i, len(targets), d, exc), flush=True)
            todo_tick(d, False)
    print("合计：过 %d / 废 %d" % (total_ok, total_bad))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
