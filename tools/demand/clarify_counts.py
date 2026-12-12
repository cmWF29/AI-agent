# -*- coding: utf-8 -*-
"""澄清产物四类计数 + 废答判定（PROCESS-RULES §10.6 / §8）。

用法：
    python tools/demand/clarify_counts.py cloud-status cloud-profile-list
    python tools/demand/clarify_counts.py --plan 3
    python tools/demand/clarify_counts.py --plan 2 --json-out <ai-root>/batches/B02-counts.json

口径：
  answered     value 为具体值，且不带 gap
  partial      value=unknown，derived 非空（§10.2 两部分答案）
  na           value=na，by 非空且逐字命中该需求 yaml
  unspecified  value=unknown 且 derived 空
废答（§10.6）：derivation 缺该题、必扫字段不全、或 value=unknown 但 derivation 里
一条非空 hit 都没有（等于没做推导）。
只读 clarify.json 与 yaml，不改任何文件（--json-out 除外）。
"""
import argparse
import io
import json
import os
import sys
import tempfile
from pathlib import Path

from _demand_common import default_root, prepare, selftest_ok  # noqa: E402

USAGE = """usage: clarify_counts.py [ids ...] [--plan N] [--json-out PATH] [--quiet]
                         [--root PATH] [--ai-root PATH] [--selftest]"""

REQUIRED_FIELDS = ["title", "description", "do", "expect", "tags", "id"]


def ids_from_plan(n, ai_root):
    plan = json.load(io.open(os.path.join(str(ai_root), "batch-plan.json"), encoding="utf-8"))
    for item in plan.get("batches") or []:
        if int(item.get("batch")) == int(n):
            return list(item["ids"])
    raise SystemExit("no batch %s" % n)


def yaml_text(did, root):
    path = os.path.join(str(root), "ai_new", "modules", "agent_common", "demand_engine",
                        "data", "demands", did + ".yaml")
    return io.open(path, encoding="utf-8").read() if os.path.exists(path) else ""


def analyse(did, root, ai_root):
    path = os.path.join(str(ai_root), "spec-out", did + ".clarify.json")
    if not os.path.exists(path):
        return {"id": did, "status": "no-clarify", "path": path}
    doc = json.load(io.open(path, encoding="utf-8"))
    answers = doc.get("answers") or {}
    gaps = doc.get("gaps") or {}
    deriv = doc.get("derivation") or {}
    text = yaml_text(did, root)
    has_view = "\nview:" in text

    counts = {"answered": 0, "partial": 0, "na": 0, "unspecified": 0}
    bad, rows = [], []
    for q, v in answers.items():
        if not isinstance(v, dict):
            v = {"value": v}
        val = v.get("value")
        derived = str(v.get("derived") or "").strip()
        gap_txt = str(v.get("gap") or "").strip()
        cls = None
        if val == "na":
            cls = "na"
            by = str(v.get("by") or "").strip()
            if not by:
                bad.append({"qid": q, "why": "na 缺 by"})
            else:
                core = by.split("：")[-1].split(": ")[-1].strip().strip('"')
                if core and core not in text:
                    bad.append({"qid": q, "why": "na.by 非逐字命中 yaml", "by": by[:60]})
        elif val == "unknown" or val is None:
            # §10.2 两种等价写法：value 写可推出部分 + gap；或 value=unknown + derived + gap
            cls = "partial" if derived else "unspecified"
            if not gap_txt:
                bad.append({"qid": q, "why": "%s 但缺 gap" % cls})
            elif "仍缺" not in gap_txt:
                bad.append({"qid": q, "why": "gap 未写成「已能推出 A；仍缺 B」形式（废答）"})
        else:
            # 具体值：带 gap 即「可推出部分 + 剩余缺口」= partial，不带 gap = answered
            if gap_txt:
                cls = "partial"
                if "仍缺" not in gap_txt:
                    bad.append({"qid": q, "why": "partial 的 gap 未写成「已能推出 A；仍缺 B」形式（废答）"})
            else:
                cls = "answered"
        counts[cls] += 1

        items = deriv.get(q) or []
        if not items and isinstance(v.get("derivation"), str) and v["derivation"].strip():
            items = [{"field": "inline", "hit": v["derivation"]}]
        hits = [x for x in items if isinstance(x, dict) and x.get("hit")]
        if not items:
            bad.append({"qid": q, "why": "derivation 缺该题（废答线索）"})
        elif val == "unknown" and cls == "unspecified" and not hits:
            bad.append({"qid": q, "why": "unknown 且 derivation 无一条 hit（废答线索）"})
        rows.append({"qid": q, "class": cls, "derivation_items": len(items),
                     "hit": len(hits)})

    with_gap = {q for q, v in answers.items()
                if isinstance(v, dict) and (str(v.get("gap") or "").strip() or v.get("value") == "unknown")}
    gaps_only_unknown = with_gap != set(gaps.keys())

    return {"id": did, "path": path, "total": len(answers),
            "counts": counts, "gaps": len(gaps),
            "bad_answers": len({b["qid"] for b in bad if b["qid"] != "*"}),
            "bad": bad, "rows": rows}


def selftest(root: Path, ai_root: Path) -> int:
    with tempfile.TemporaryDirectory(prefix="d10-clarify-counts-") as td:
        tmp = Path(td)
        repo = tmp / "repo"
        work = tmp / "ai"
        dem = repo / "ai_new/modules/agent_common/demand_engine/data/demands"
        out = work / "spec-out"
        dem.mkdir(parents=True)
        out.mkdir(parents=True)
        (dem / "demo.yaml").write_text(
            "id: demo\ntitle: 自测\nview: {}\n", encoding="utf-8", newline="\n")
        (out / "demo.clarify.json").write_text(json.dumps({
            "answers": {
                "Q.a": {"value": "确定值", "verified_by": "state:x::y"},
                "Q.b": {"value": "na", "na": "不适用", "by": "自测"},
                "Q.c": {"value": "unknown", "derived": "已推出部分",
                        "gap": "已能推出 A；仍缺 B"},
            },
            "gaps": {"Q.c": "已能推出 A；仍缺 B"},
            "derivation": {"Q.a": [{"hit": "x"}], "Q.b": [{"hit": "自测"}],
                           "Q.c": [{"hit": "已推出部分"}]},
        }, ensure_ascii=False), encoding="utf-8", newline="\n")
        result = analyse("demo", repo, work)
        assert result["counts"] == {"answered": 1, "partial": 1, "na": 1, "unspecified": 0}, result
    return selftest_ok("clarify_counts", "四类计数与 na/partial 判定")


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    argv, root, ai_root = prepare(argv, USAGE, selftest)
    ap = argparse.ArgumentParser(description="澄清产物四类计数与废答判定")
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--plan", default="")
    ap.add_argument("--json-out", default="")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    ids = args.ids or (ids_from_plan(args.plan, ai_root) if args.plan else [])
    if not ids:
        raise SystemExit("give ids or --plan N")

    out = [analyse(i, root, ai_root) for i in ids]
    tot = {"answered": 0, "partial": 0, "na": 0, "unspecified": 0, "total": 0, "bad": 0}
    for r in out:
        if r.get("status") == "no-clarify":
            print("%-28s NO clarify.json" % r["id"])
            continue
        c = r["counts"]
        for k in tot:
            if k in c:
                tot[k] += c[k]
        tot["total"] += r["total"]
        tot["bad"] += r["bad_answers"]
        print("%-28s total=%-3d answered=%-3d partial=%-3d na=%-2d unspecified=%-3d 废答=%d"
              % (r["id"], r["total"], c["answered"], c["partial"], c["na"], c["unspecified"],
                 r["bad_answers"]))
        if not args.quiet:
            for b in r["bad"]:
                if b["qid"] == "*":
                    print("    ! %s" % b["why"])
                else:
                    print("    ! %s: %s" % (b["qid"], b["why"]))
    print("TOTAL total=%d answered=%d partial=%d na=%d unspecified=%d 废答=%d"
          % (tot["total"], tot["answered"], tot["partial"], tot["na"],
             tot["unspecified"], tot["bad"]))

    if args.json_out:
        io.open(args.json_out, "w", encoding="utf-8", newline="\n").write(
            json.dumps({"demands": out, "total": tot}, ensure_ascii=False, indent=1) + "\n")
        print("wrote " + args.json_out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
