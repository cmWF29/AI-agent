# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\spec_agent.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性模型批跑，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""一条需求 = 一次全新 LLM 调用（无历史、无别的需求的答案可抄）。

用法：
    python E:/AI/spec_agent.py trace-list          # 跑一条，打印结果，不写回
    python E:/AI/spec_agent.py trace-list --write  # 校验通过后写回 yaml

设���原则：
- 需求是主语，代码是证据。语义题只能按需求的 promise/验收用例作答；
  代码与承诺冲突时按承诺写，并把冲突放进 drift，不顺着代码改需求。
- 证据必须是"文件:行 + 该行原文逐字片段"，由本地脚本回查，编造即判废。
"""

import argparse
import io
import json
import os
import re
import sys
import urllib.request

import yaml

ROOT = r"E:/AI/hive-ai"
DEM = os.path.join(ROOT, "ai_new/modules/agent_common/demand_engine/data/demands")
BANK = os.path.join(ROOT, "docs/demand-question-bank.yaml")

SEMANTIC_PREFIX = ("Q.term.", "Q.bound.", "Q.act.promise", "Q.act.reject")


def read_yaml(path):
    return yaml.safe_load(io.open(path, encoding="utf-8")) or {}


def module_dir(cap):
    if "." not in cap:
        return ""
    mod = cap.split(".")[0]
    for tree in ("agent_common", "agent"):
        path = os.path.join(ROOT, "ai_new/modules", tree, mod)
        if os.path.isdir(path):
            return path
    return ""


def source_files(demand, limit=8, per_file=6000):
    """该需求的 do 树 -> 模块 -> 源码文件（带行号），作为证据材料。"""
    out = []
    seen = set()
    for step in demand.get("do") or []:
        cap = (step or {}).get("call") or ""
        d = module_dir(cap)
        if not d or d in seen:
            continue
        seen.add(d)
        for name in ("__init__.py",):
            p = os.path.join(d, name)
            if os.path.isfile(p):
                out.append(p)
        priv = os.path.join(d, "private")
        if os.path.isdir(priv):
            for name in sorted(os.listdir(priv)):
                if name.endswith(".py"):
                    out.append(os.path.join(priv, name))
    rows = []
    budget = limit
    for p in out:
        if budget <= 0:
            break
        text = io.open(p, encoding="utf-8", errors="replace").read()[:per_file]
        rel = os.path.relpath(p, ROOT).replace("\\", "/")
        numbered = "\n".join("%4d| %s" % (i, l)
                             for i, l in enumerate(text.split("\n"), 1))
        rows.append("### %s\n%s" % (rel, numbered))
        budget -= 1
    return rows


def question_ids(demand, bank):
    """题集：该需求 yaml 里已有答案的题号（= 门禁按 applies_to 算出的适用题），
    题面取题库的 ask / answer_shape / bad。"""
    rows = {}
    for q in bank.get("questions") or []:
        qid = q.get("id")
        if qid:
            rows[qid] = q
    out = {}
    for qid in (demand.get("answers") or {}):
        q = rows.get(qid) or {}
        out[qid] = "题：%s\n  要答成：%s\n  这样答算废：%s" % (
            (q.get("ask") or "").replace("\n", " "),
            (q.get("answer_shape") or "—").replace("\n", " "),
            (q.get("bad") or "—").replace("\n", " "))
    return out


def build_prompt(demand, qids, files):
    clean = {k: v for k, v in demand.items() if k != "answers"}
    want = {q: qids[q] for q in qids if q in qids}
    return """你在做需求澄清，不是给代码写说明书。

## 一、这条需求本身（唯一的需求来源）
```yaml
%s
```

## 二、要回答的题（逐题作答，不许漏）
%s

## 三、当前实现（只是证据，不是需求）
%s

## 四、判定规则（违反即作废）
1. 先读需求：title / description / do 的步骤序列 / expect.promise，判断这条需求**承诺了什么**。
2. 语义题（题号以 Q.term. / Q.bound. / Q.act.promise / Q.act.reject 开头）：只能依据需求承诺与
   expect 里的验收事实作答。代码不是依据。
3. 契约题（Q.act.order / Q.data.* / Q.log.* / Q.codes 等）：依据代码作答，但必须给证据。
4. 代码与需求承诺冲突时：答案按**需求承诺**写，并在 drift 里记一条
   {"question": 题号, "promise": 需求怎么说, "impl": 代码实际怎么做, "file": 相对路径, "line": 行号}。
   不许为了迁就代码改写需求语义。
5. 证据格式：{"file": "ai_new/modules/.../x.py", "line": 123, "quote": "该行逐字原文片段"}。
   quote 必须从上面带行号的源码里**逐字复制**，不许改写、不许拼接两行。
6. 拿不准就写 value="unknown" 并进 gaps 说明缺什么，禁止猜测、禁止套话。

## 五、输出（只输出 JSON，不要解释）
{"answers": {"题号": {"value": "…", "evidence": {...} 或 null}},
 "drift": [...],
 "gaps": {"题号": "缺什么"}}
""" % (
        yaml.safe_dump(clean, allow_unicode=True, sort_keys=False, width=1000),
        "\n".join("- %s：%s" % (q, t) for q, t in want.items()),
        "\n\n".join(files) or "（该需求 do 树没有解析到模块目录）",
    )


def call_llm(prompt, timeout=600):
    key = os.environ.get("ANTHROPIC_AUTH_TOKEN") or ""
    base = (os.environ.get("ANTHROPIC_BASE_URL") or "").rstrip("/")
    model = os.environ.get("ANTHROPIC_MODEL") or "deepseek-v4-pro[1m]"
    if not key or not base:
        raise SystemExit("缺 ANTHROPIC_AUTH_TOKEN / ANTHROPIC_BASE_URL")
    body = json.dumps({
        "model": model, "max_tokens": 24000, "temperature": 0.2,
        "messages": [{"role": "user", "content": prompt}],
    }).encode("utf-8")
    req = urllib.request.Request(base + "/v1/messages", data=body, method="POST",
                                 headers={"x-api-key": key, "anthropic-version": "2023-06-01",
                                          "content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    parts = [c.get("text") or "" for c in data.get("content") or [] if c.get("type") == "text"]
    text = "".join(parts)
    if not text.strip():
        kinds = [c.get("type") for c in data.get("content") or []]
        print("!! 没有正文块：types=%s stop=%s usage=%s"
              % (kinds, data.get("stop_reason"), json.dumps(data.get("usage") or {})))
    return text, data.get("usage") or {}


def parse_json(text):
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("模型没给 JSON")
    return json.loads(text[start:end + 1])


def _evidence_rows(row):
    ev = (row or {}).get("evidence")
    if isinstance(ev, dict):
        return [ev]
    if isinstance(ev, list):
        return [e for e in ev if isinstance(e, dict)]
    return []


def verify(answers, demand_id):
    """回查：证据行必须存在且该行逐字包含 quote。返回 (ok, problems, checked)。"""
    problems, checked = [], 0
    for qid, row in (answers or {}).items():
        for ev in _evidence_rows(row):
            checked += 1
            rel = str(ev.get("file") or "").replace("\\", "/")
            line = int(ev.get("line") or 0)
            quote = str(ev.get("quote") or "")
            path = os.path.join(ROOT, rel)
            if not os.path.isfile(path):
                problems.append("%s: 文件不存在 %s" % (qid, rel))
                continue
            lines = io.open(path, encoding="utf-8", errors="replace").read().split("\n")
            if not (1 <= line <= len(lines)):
                problems.append("%s: 行号越界 %s:%d" % (qid, rel, line))
                continue
            window = "\n".join(lines[max(0, line - 2):line + 1])
            if quote.strip() and quote.strip() not in window:
                problems.append("%s: 证据对不上 %s:%d「%s」" % (qid, rel, line, quote.strip()[:40]))
    return (not problems), problems, checked


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("demand")
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()

    path = os.path.join(DEM, args.demand + ".yaml")
    demand = read_yaml(path)
    qids = question_ids(demand, read_yaml(BANK))
    files = source_files(demand)
    prompt = build_prompt(demand, qids, files)
    print("demand=%s 题=%d 源码文件=%d prompt=%d 字"
          % (args.demand, len(qids), len(files), len(prompt)))

    text, usage = call_llm(prompt)
    out = parse_json(text)
    answers = out.get("answers") or {}
    ok, problems, checked = verify(answers, args.demand)
    print("答=%d 证据=%d 回查=%s 漂移=%d 缺口=%d tokens in/out=%s/%s"
          % (len(answers), checked, "过" if ok else "不过", len(out.get("drift") or []),
             len(out.get("gaps") or {}), usage.get("input_tokens"), usage.get("output_tokens")))
    for p in problems[:8]:
        print("  ✗", p)
    for d in (out.get("drift") or [])[:5]:
        print("  ⚠ drift:", json.dumps(d, ensure_ascii=False)[:160])

    dump = os.path.join(r"E:/AI", "spec-%s.json" % args.demand)
    json.dump(out, io.open(dump, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("落盘", dump)

    if args.write and ok:
        rec = demand
        rec["answers"] = {}
        for q, v in answers.items():
            ev = _evidence_rows(v)
            rec["answers"][q] = {
                "value": v.get("value"),
                "verified_by": ("%s:%s" % (ev[0]["file"], ev[0]["line"]) if ev else "expect:1"),
            }
        io.open(path, "w", encoding="utf-8", newline="\n").write(
            yaml.safe_dump(rec, allow_unicode=True, sort_keys=False, width=1000))
        print("已写回", path)


if __name__ == "__main__":
    main()
