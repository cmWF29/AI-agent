# -*- coding: utf-8 -*-
"""批次缺口清单导出（通用版，B02 之后的批次都用它）。

用法：
    python tools/demand/b_export_gaps.py --batch B03 --ids cloud-profile-list,cloud-profile-save,...
    python tools/demand/b_export_gaps.py --batch B03 --ids-from 3

产物：<ai-root>/batches/<BATCH>-gaps.md，四列对齐 B01/B02：
  - <qid> | <题面 ask> | <需求缺的那句话 gap> | <应补字段>
只读输入，不改任何 yaml；题面取自 demand_questions.py --json（不手抄）。
FIELD_RULES 与 b02_export_gaps.py 同源：未配置前缀直接报错，禁止猜。
"""
import argparse
import io
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _demand_common import prepare, selftest_ok  # noqa: E402
import b02_export_gaps as base  # noqa: E402

USAGE = """usage: b_export_gaps.py --batch BATCH [--ids IDS | --ids-from N]
                         [--root PATH] [--ai-root PATH] [--selftest]"""


def ids_from_plan(batch, ai_root):
    plan = json.load(io.open(os.path.join(str(ai_root), "batch-plan.json"), encoding="utf-8"))
    num = int(str(batch).lstrip("Bb"))
    for item in plan.get("batches") or []:
        if int(item.get("batch")) == num:
            return list(item.get("ids") or [])
    raise SystemExit("batch-plan.json 里没有批次 %s" % batch)


def main(root, ai_root, args):
    batch = str(args.batch).upper()
    if args.ids:
        ids = [x.strip() for x in args.ids.split(",") if x.strip()]
    elif args.ids_from:
        ids = ids_from_plan(args.ids_from, ai_root)
    else:
        raise SystemExit("必须给 --ids 或 --ids-from")

    lines = ["# %s 缺口清单（unspecified / unknown 逐条）" % batch, ""]
    stats, missing = [], []
    for did in ids:
        path = os.path.join(str(ai_root), "spec-out", did + ".clarify.json")
        if not os.path.exists(path):
            missing.append(did)
            continue
        doc = json.load(io.open(path, encoding="utf-8"))
        answers = doc.get("answers") or {}
        gaps = doc.get("gaps") or {}
        asks = base.ask_map(did, root, ai_root)

        unknown = [q for q, v in answers.items() if isinstance(v, dict) and v.get("value") == "unknown"]
        na = [q for q, v in answers.items() if isinstance(v, dict) and v.get("value") == "na"]
        answered = len(answers) - len(unknown) - len(na)

        # 缺口来源：优先答案自身的 gap（§10.2 partial 的剩余缺口也在此），回退顶层 gaps
        ans_gaps = {q: v.get("gap") for q, v in answers.items()
                    if isinstance(v, dict) and str(v.get("gap") or "").strip()}
        for q, g in gaps.items():
            ans_gaps.setdefault(q, g)
        if set(unknown) - set(ans_gaps.keys()):
            raise SystemExit("%s 有 unknown 但没有 gap: %s"
                             % (did, sorted(set(unknown) - set(ans_gaps.keys()))))
        for q in answers:
            if q not in asks:
                raise SystemExit("%s 出现非活跃题号: %s" % (did, q))
        for q, v in answers.items():
            if isinstance(v, dict) and v.get("value") == "na" and not str(v.get("by") or "").strip():
                raise SystemExit("%s 的 %s 判 na 但没有 by 逐字引用" % (did, q))

        lines.append("## %s（%d 题 / answered %d / na %d / unspecified %d / 带缺口 %d）"
                     % (did, len(answers), answered, len(na), len(unknown), len(ans_gaps)))
        for q in sorted(ans_gaps):
            gap = ans_gaps[q]
            lines.append("- %s | %s | %s | %s" % (q, asks[q], " ".join(str(gap).split()), base.field_of(q)))
        lines.append("")

        stats.append({"id": did, "questions": len(answers), "answered": answered,
                      "na": len(na), "unknown": len(unknown), "na_qids": sorted(na)})

    if missing:
        raise SystemExit("缺 clarify.json：%s" % ", ".join(missing))

    out_path = os.path.join(str(ai_root), "batches", batch + "-gaps.md")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    io.open(out_path, "w", encoding="utf-8", newline="\n").write("\n".join(lines).rstrip("\n") + "\n")
    report = {
        "output": out_path,
        "batch": batch,
        "demands": stats,
        "total_questions": sum(s["questions"] for s in stats),
        "total_answered": sum(s["answered"] for s in stats),
        "total_na": sum(s["na"] for s in stats),
        "total_unspecified": sum(s["unknown"] for s in stats),
    }
    io.open(os.path.join(str(ai_root), "batches", batch + "-gaps.stats.json"), "w",
            encoding="utf-8", newline="\n").write(json.dumps(report, ensure_ascii=False, indent=1) + "\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))


def selftest(root: Path, ai_root: Path) -> int:
    with tempfile.TemporaryDirectory(prefix="d10-b-export-") as td:
        work = Path(td)
        (work / "batch-plan.json").write_text(json.dumps({
            "batches": [{"batch": 3, "ids": ["demo-a", "demo-b"]}]
        }), encoding="utf-8", newline="\n")
        assert ids_from_plan("B03", work) == ["demo-a", "demo-b"]
    return selftest_ok("b_export_gaps", "批次号从 batch-plan 解析")


def cli(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    argv, root, ai_root = prepare(argv, USAGE, selftest)
    ap = argparse.ArgumentParser(description="批次缺口清单导出")
    ap.add_argument("--batch", required=True)
    ap.add_argument("--ids", default="")
    ap.add_argument("--ids-from", default="")
    args = ap.parse_args(argv)
    main(root, ai_root, args)
    return 0


if __name__ == "__main__":
    sys.exit(cli())
