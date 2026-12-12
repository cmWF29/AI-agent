# -*- coding: utf-8 -*-
"""B02 缺口清单导出：从 spec-out/cloud-*.clarify.json 的 answers(value=unknown) + gaps
汇总成 batches/B02-gaps.md，格式对齐 B01-gaps.md 四列：
  - <qid> | <题面 ask> | <需求缺的那句话 gap> | <应补字段>
只读输入，不改任何 yaml。

该脚本同时保留为 b_export_gaps.py 的通用字段规则/题面查询基础库。
"""
import io
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from _demand_common import prepare, selftest_ok  # noqa: E402

USAGE = """usage: b02_export_gaps.py [--root PATH] [--ai-root PATH] [--selftest]"""
IDS = [
    "cloud-audit-list",
    "cloud-configure",
    "cloud-connection-test",
    "cloud-probe-roundtrip",
    "cloud-profile-delete",
    "cloud-profile-get",
]

# qid 前缀 -> 应补字段（description/do/expect 三选一或组合）
FIELD_RULES = [
    ("Q.term.", "description"),
    ("Q.act.post", "expect"),
    ("Q.act.hidden", "do"),
    ("Q.act.pre", "description"),
    ("Q.act.order", "do"),
    ("Q.auth.", "description"),
    ("Q.bound.input", "do"),
    ("Q.bound.list", "expect"),
    ("Q.bound.size", "expect"),
    ("Q.bound.sort", "expect"),
    ("Q.bound.time", "expect"),
    ("Q.compat.rename", "description"),
    ("Q.conc.", "description"),
    ("Q.crash.", "description"),
    ("Q.data.shape", "expect"),
    ("Q.data.empty", "expect"),
    ("Q.data.encoding", "description"),
    ("Q.default.", "description"),
    ("Q.fail.codes", "expect"),
    ("Q.fail.silent", "expect"),
    ("Q.fail.compensate", "do"),
    ("Q.fail.partial", "do"),
    ("Q.fail.retry", "description"),
    ("Q.idem.", "description"),
    ("Q.life.", "description"),
    ("Q.log.", "description"),
    ("Q.obs.", "description"),
    ("Q.perf.", "description"),
    ("Q.put.", "description"),
    ("Q.rel.share", "description"),
    ("Q.scope.owner", "description"),
    ("Q.consist.name", "description"),
    ("Q.trig.", "do"),
]


def field_of(qid):
    for pref, field in FIELD_RULES:
        if qid.startswith(pref):
            return field
    raise SystemExit("未配置应补字段的题号: %s（请在 FIELD_RULES 补一条，勿猜）" % qid)


def ask_map(demand_id, root, ai_root):
    """从 demand_questions.py --json 取题面 ask（唯一题面来源，不手抄）。"""
    tool = os.path.join(os.path.dirname(os.path.abspath(__file__)), "demand_questions.py")
    out = subprocess.run(
        [sys.executable, tool, demand_id, "--json", "--root", str(root), "--ai-root", str(ai_root)],
        cwd=str(ai_root), capture_output=True,
    )
    if out.returncode != 0:
        raise SystemExit("题面命令失败 %s: %s" % (demand_id, out.stderr.decode("utf-8", "replace")))
    data = json.loads(out.stdout.decode("utf-8"))
    return {q["id"]: q["ask"] for q in data.get("questions") or []}


def main(root, ai_root):
    lines = []
    stats = []
    for did in IDS:
        path = os.path.join(str(ai_root), "spec-out", did + ".clarify.json")
        doc = json.load(io.open(path, encoding="utf-8"))
        answers = doc.get("answers") or {}
        gaps = doc.get("gaps") or {}
        asks = ask_map(did, root, ai_root)

        unknown = [q for q, v in answers.items() if isinstance(v, dict) and v.get("value") == "unknown"]
        na = [q for q, v in answers.items() if isinstance(v, dict) and v.get("value") == "na"]
        answered = len(answers) - len(unknown) - len(na)

        # 一致性：unknown 集合 == gaps 键集合（不静默容忍）
        if set(unknown) != set(gaps.keys()):
            raise SystemExit("%s unknown 与 gaps 不一致: %s" % (did, set(unknown) ^ set(gaps.keys())))
        for q in answers:
            if q not in asks:
                raise SystemExit("%s 出现非活跃题号: %s" % (did, q))

        lines.append("## %s" % did)
        for q in sorted(unknown):
            gap = gaps[q]
            lines.append("- %s | %s | %s | %s" % (q, asks[q], " ".join(str(gap).split()), field_of(q)))
        lines.append("")

        stats.append({
            "id": did, "questions": len(answers), "answered": answered,
            "na": len(na), "unknown": len(unknown),
            "na_qids": sorted(na),
        })

    out_path = os.path.join(str(ai_root), "batches", "B02-gaps.md")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    io.open(out_path, "w", encoding="utf-8", newline="\n").write("\n".join(lines).rstrip("\n") + "\n")
    report = {
        "output": out_path,
        "demands": stats,
        "total_questions": sum(s["questions"] for s in stats),
        "total_answered": sum(s["answered"] for s in stats),
        "total_na": sum(s["na"] for s in stats),
        "total_unknown": sum(s["unknown"] for s in stats),
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))


def selftest(root: Path, ai_root: Path) -> int:
    assert field_of("Q.term.judge") == "description"
    assert field_of("Q.bound.input") == "do"
    try:
        field_of("Q.unknown.prefix")
    except SystemExit:
        pass
    else:
        raise AssertionError("未知前缀必须 fail-closed")
    return selftest_ok("b02_export_gaps", "字段规则表")


def cli(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    _args, root, ai_root = prepare(argv, USAGE, selftest)
    main(root, ai_root)
    return 0


if __name__ == "__main__":
    sys.exit(cli())
