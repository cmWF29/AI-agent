# -*- coding: utf-8 -*-
"""合并两段产出：<id>.clarify.json（无码澄清）+ <id>.verify.json（读码核对） -> <id>.json。

只做结构合并与自检，不做任何语义判断：
- answers 全部来自澄清（问题在需求侧被确定）；
- drift 全部来自核对（问题在实现侧被发现）；
- gaps 合并澄清里的 gap 与 answers[].gap；
- 自检：题数对齐题单、每题有 value、unknown/na 必须有说明、gap 有出处。

用法：python tools/demand/merge_spec.py <id> [<id> ...] [--root PATH] [--ai-root PATH]
"""
import importlib.util
import io
import json
import os
import sys
import tempfile
from pathlib import Path

import yaml

from _demand_common import default_root, prepare, selftest_ok  # noqa: E402

USAGE = """usage: merge_spec.py <id> [<id> ...] [--root PATH] [--ai-root PATH] [--selftest]"""


def load_gate(root):
    spec = importlib.util.spec_from_file_location(
        "gate_demand_qa", os.path.join(str(root), "scripts", "gate_demand_qa.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def question_ids(gate, did, root):
    dem = os.path.join(str(root), "ai_new/modules/agent_common/demand_engine/data/demands")
    rec = yaml.safe_load(io.open(os.path.join(dem, did + ".yaml"), encoding="utf-8")) or {}
    bank_path = os.path.join(str(root), "docs", "demand-question-bank.yaml")
    bank = yaml.safe_load(io.open(bank_path, encoding="utf-8").read())["questions"]
    rs = gate.routes(rec.get("do"))
    body = {k: v for k, v in rec.items() if k not in ("answers", "gaps")}
    text = yaml.safe_dump(body, allow_unicode=True)
    layers = gate.demand_layers(rec, rs)
    ids = []
    for q in bank:
        if not (q.get("base") or gate.applies(q, rec, rs, text)):
            continue
        if not gate.in_layer(q, layers):
            continue
        if not gate.followup_active(q, {}):
            continue
        ids.append(q["id"])
    return ids


def merge(did, root, ai_root):
    out_dir = os.path.join(str(ai_root), "spec-out")
    cpath = os.path.join(out_dir, did + ".clarify.json")
    vpath = os.path.join(out_dir, did + ".verify.json")
    problems = []
    if not os.path.isfile(cpath):
        return None, ["缺澄清产出 %s" % cpath]
    clar = json.load(io.open(cpath, encoding="utf-8"))
    ver = {}
    if os.path.isfile(vpath):
        ver = json.load(io.open(vpath, encoding="utf-8"))
    else:
        problems.append("缺核对产出 %s（drift 为空，需重派核对）" % vpath)

    gate = load_gate(root)
    want = question_ids(gate, did, root)
    answers = clar.get("answers") or {}
    missing = [q for q in want if q not in answers]
    extra = [q for q in answers if q not in want]
    if missing:
        problems.append("澄清缺题 %d：%s" % (len(missing), ",".join(missing[:8])))
    if extra:
        problems.append("澄清多题 %d：%s" % (len(extra), ",".join(extra[:8])))

    gaps = dict(clar.get("gaps") or {})
    for qid, row in answers.items():
        if not isinstance(row, dict):
            problems.append("%s 不是对象" % qid)
            continue
        val = str(row.get("value") or "").strip()
        if not val:
            problems.append("%s 缺 value" % qid)
        if val == "unknown" and not str(row.get("gap") or gaps.get(qid) or "").strip():
            problems.append("%s 是 unknown 但没写 gap" % qid)
        if val == "na" and not (str(row.get("na") or "").strip() and str(row.get("by") or "").strip()):
            problems.append("%s 是 na 但缺 na/by" % qid)
        if row.get("gap") and qid not in gaps:
            gaps[qid] = str(row["gap"])
        if not row.get("verified_by"):
            problems.append("%s 缺 verified_by" % qid)

    drift = ver.get("drift") or []
    for i, d in enumerate(drift):
        if not isinstance(d, dict):
            problems.append("drift[%d] 不是对象" % i)
            continue
        if not str(d.get("kind") or "").strip():
            problems.append("drift[%d] 缺 kind（conflict/undeclared/missing）" % i)

    merged = {
        "demand": did,
        "promise": clar.get("promise") or {},
        "answers": answers,
        "drift": drift,
        "gaps": gaps,
        "verify": {"checked_files": ver.get("checked_files") or [], "notes": ver.get("notes") or ""},
    }
    json.dump(merged, io.open(os.path.join(out_dir, did + ".json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    return merged, problems


def selftest(root: Path, ai_root: Path) -> int:
    with tempfile.TemporaryDirectory(prefix="d10-merge-spec-") as td:
        work = Path(td)
        missing, problems = merge("missing-demo", root, work)
        assert missing is None and problems and "缺澄清产出" in problems[0], problems
    return selftest_ok("merge_spec", "缺澄清产物时 fail-closed")


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    ids, root, ai_root = prepare(argv, USAGE, selftest)
    if not ids:
        print("usage: merge_spec.py <id> [...]")
        return 2
    bad = 0
    for did in ids:
        merged, problems = merge(did, root, ai_root)
        if merged is None:
            print("[FAIL] %s %s" % (did, problems[0]))
            bad += 1
            continue
        n = len(merged["answers"])
        kinds = {}
        for d in merged["drift"]:
            kinds[d.get("kind", "?")] = kinds.get(d.get("kind", "?"), 0) + 1
        flag = "PASS" if not problems else "WARN"
        print("[%s] %-22s 题=%d 漂移=%d%s 缺口=%d" %
              (flag, did, n, len(merged["drift"]),
               ("(" + ",".join("%s=%d" % (k, v) for k, v in sorted(kinds.items())) + ")") if kinds else "",
               len(merged["gaps"])))
        for p in problems[:8]:
            print("   ✗", p)
        if problems:
            bad += 1
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
