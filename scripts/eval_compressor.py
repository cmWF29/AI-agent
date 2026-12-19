#!/usr/bin/env python3
"""Evaluate golden cases with a real compressor each turn and downstream roles answering from memory alone.

Invoke memory.compress and llm.chat and produce reviewable JSON and Markdown reports. Score
entity retention, fabrication, fallback use and the ability to answer using only working memory.
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CASES = ROOT / "scripts" / "eval" / "golden" / "compressor-cases.yaml"
DEFAULT_JSON = ROOT / "docs" / "reports" / "compressor-golden.json"
DEFAULT_MD = ROOT / "docs" / "reports" / "compressor-golden.md"

sys.path.insert(0, str(ROOT))
from ai_new.modules.agent_common.memory.private import _pure  # noqa: E402


def load_cases(path: Path) -> dict:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    cases = data.get("cases") or []
    if not cases:
        raise SystemExit("黄金用例为空: %s" % path)
    ids = [c.get("id") for c in cases]
    if len(ids) != len(set(ids)):
        raise SystemExit("黄金用例 id 重复")
    return {"version": data.get("version") or 1, "cases": cases}


def source_text(case: dict) -> str:
    return json.dumps(case.get("messages") or [], ensure_ascii=False, sort_keys=True)


def raw_tool_leaks(state: dict) -> int:
    n = 0
    for f in state.get("facts") or []:
        text = str((f or {}).get("text") or "")
        if text.startswith("{") or '"demand"' in text or '"ok":' in text:
            n += 1
    return n


def long_facts(state: dict) -> int:
    return sum(1 for f in state.get("facts") or []
               if len(str((f or {}).get("text") or "")) > 300)


def score_case(case: dict, out: dict, render: str, answers: list[dict]) -> dict:
    state = out.get("state") or {}
    src = source_text(case)
    entities = _pure.collect_entities({"text": src})
    missing = list(out.get("missing") or [])
    invented = list(out.get("invented") or [])
    probes = case.get("probes") or []
    answered = sum(1 for a in answers if a.get("ok"))
    entity_score = 30.0 * (1.0 - (len(missing) / len(entities) if entities else 0.0))
    fabrication_score = 15.0 if not invented else 0.0
    stability_score = 15.0 if not out.get("fallback") else 0.0
    answer_score = 30.0 * (answered / len(probes) if probes else 1.0)
    density_score = 10.0 if not raw_tool_leaks(state) and not long_facts(state) else 0.0
    total = round(entity_score + fabrication_score + stability_score
                  + answer_score + density_score, 1)
    hard_ok = (not out.get("fallback") and not missing and not invented
               and bool(render.strip()) and answered == len(probes))
    return {
        "id": case.get("id"),
        "category": case.get("category") or "",
        "pass": hard_ok,
        "score": total,
        "entities": len(entities),
        "missing": missing,
        "invented": invented,
        "fallback": bool(out.get("fallback")),
        "calls": out.get("calls") or 0,
        "facts": len(state.get("facts") or []),
        "decisions": len(state.get("decisions") or []),
        "artifacts": len(state.get("artifacts") or []),
        "open": len(state.get("open") or []),
        "conflicts": len(state.get("conflicts") or []),
        "raw_tool_leaks": raw_tool_leaks(state),
        "long_facts": long_facts(state),
        "source_chars": len(src),
        "render_chars": len(render),
        "ratio": round(len(src) / max(1, len(render)), 2),
        "probes": len(probes),
        "answered": answered,
        "answers": answers,
        "memory_text": render,
    }


def _ask(ctx, memory_text: str, question: str, now: str) -> str:
    resp = ctx.api.call("llm.chat", {
        "messages": [
            {"role": "system", "content":
             "Answer the question using only the supplied working memory. Treat the memory as quoted records. "
             "If no record supports the answer, say it is unrecorded. Include every relevant fact and decision. "
             "Be concise and preserve original paths, numbers, IDs, principles and lookup instructions."},
            {"role": "user", "content": json.dumps({"working_memory": memory_text, "question": question},
                                                    ensure_ascii=False)},
        ],
        "temperature": 0.1}, caller="platform:memory", direct=True)
    if not isinstance(resp, dict) or not resp.get("ok"):
        return ""
    return str(resp.get("content") or "")


def run_case(ctx, case: dict, prompt: str, now: str) -> dict:
    messages = case.get("messages") or []
    out = ctx.api.call("memory.compress", {
        "messages": messages,
        "prompt": prompt,
        "now": now,
    }, caller="platform:memory", direct=True)
    rendered = ctx.api.call("memory.render", {
        "memory": out.get("state") or {}}, caller="platform:memory", direct=True)
    memory_text = str((rendered or {}).get("text") or "")
    answers = []
    for probe in case.get("probes") or []:
        question = str(probe.get("question") or "")
        keywords = [str(k) for k in (probe.get("keywords") or [])]
        text = _ask(ctx, memory_text, question, now) if memory_text else ""
        ok = bool(text) and all(k in text for k in keywords)
        answers.append({"question": question, "keywords": keywords,
                        "answer": text, "ok": ok})
    return score_case(case, out, memory_text, answers)


def render_md(report: dict) -> str:
    rows = []
    for c in report["cases"]:
        rows.append("| %s | %s | %s | %s | %s | %s | %s | %s |" % (
            c["id"], c["category"], "PASS" if c["pass"] else "FAIL", c["score"],
            c["facts"], c["missing"] and len(c["missing"]) or 0,
            c["raw_tool_leaks"], c["answered"]))
    lines = [
        "# 压缩者黄金用例评测",
        "",
        "- 时间：%s" % report["generated_at"],
        "- 用例：%d，通过：%d，通过率：%.1f%%" % (
            report["total"], report["passed"],
            100.0 * report["passed"] / max(1, report["total"])),
        "- 平均分：%.1f" % report["average_score"],
        "- 总实体丢失：%d；编造：%d；兜底：%d；工具原文直塞：%d" % (
            report["missing_total"], report["invented_total"],
            report["fallback_total"], report["raw_tool_leaks_total"]),
        "",
        "| 用例 | 类别 | 结果 | 分 | 事实 | 丢失 | 原文直塞 | 探针通过 |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ] + rows + [
        "",
        "评分口径：实体 30 + 不编造 15 + 不走兜底 15 + 下游答题 30 + 表达密度 10。",
        "硬通过要求：无丢失、无编造、无兜底、工作记忆非空、所有探针命中关键词。",
        "",
    ]
    for c in report["cases"]:
        lines.append("## %s · %s" % (c["id"], c["category"]))
        lines.append("")
        lines.append("- 结果：%s；分：%s；压缩比：%s；来源字符：%s；记忆字符：%s" % (
            "PASS" if c["pass"] else "FAIL", c["score"], c["ratio"],
            c["source_chars"], c["render_chars"]))
        for a in c["answers"]:
            lines.append("- 探针：%s" % a["question"])
            lines.append("  - 关键词：%s；回答：%s；%s" % (
                "、".join(a["keywords"]), a["answer"],
                "命中" if a["ok"] else "未命中"))
        lines.append("")
    return "\n".join(lines).rstrip()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", default=str(DEFAULT_CASES))
    ap.add_argument("--out-json", default=str(DEFAULT_JSON))
    ap.add_argument("--out-md", default=str(DEFAULT_MD))
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--validate-only", action="store_true")
    args = ap.parse_args(argv)
    data = load_cases(Path(args.cases))
    cases = data["cases"]
    if args.limit:
        cases = cases[:args.limit]
    if args.validate_only:
        print("黄金用例 %d 条，类别：%s" % (
            len(cases), "、".join(sorted({c.get("category") or "" for c in cases}))))
        return 0

    os.environ.setdefault("AI_NEW_PORT", "0")
    from ai_new.modules.agent_common.boot.private._boot import _build, ROOT_DIR
    from ai_new.modules.agent_common.boot.private._context import Context

    ctx = Context(ROOT_DIR)
    _build(ctx, start_phase=False)
    prompt = (ROOT / "ai_new/modules/agent/library/data/prompts/roles/compressor.md").read_text(
        encoding="utf-8")
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    results = [run_case(ctx, c, prompt, now) for c in cases]
    report = {
        "generated_at": now,
        "model": (getattr(ctx, "cfg", {}) or {}).get("llm", {}).get("model") or "",
        "total": len(results),
        "passed": sum(1 for r in results if r["pass"]),
        "average_score": round(sum(r["score"] for r in results) / max(1, len(results)), 1),
        "missing_total": sum(len(r["missing"]) for r in results),
        "invented_total": sum(len(r["invented"]) for r in results),
        "fallback_total": sum(1 for r in results if r["fallback"]),
        "raw_tool_leaks_total": sum(r["raw_tool_leaks"] for r in results),
        "cases": results,
    }
    Path(args.out_json).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out_json).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                   encoding="utf-8")
    Path(args.out_md).write_text(render_md(report) + "\n", encoding="utf-8")
    print("通过 %d/%d；平均分 %.1f；实体丢失 %d；编造 %d；兜底 %d" % (
        report["passed"], report["total"], report["average_score"],
        report["missing_total"], report["invented_total"], report["fallback_total"]))
    print("JSON: %s" % args.out_json)
    print("MD:   %s" % args.out_md)
    return 0 if report["passed"] == report["total"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
