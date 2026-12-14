# -*- coding: utf-8 -*-
"""生成需求的重做队列（每条需求一个 fresh 子智能体跑一次）。

--issue ID 在仓库外生成 24 小时有效的派单。调度岗独占 dispatch 目录，
答复岗仅写 spec-out。回查完成状态由 mark_queue_done.py 登记。

  <ai-root>/fresh-queue.md   人看的表
  <ai-root>/fresh-queue.json 脚本读的状态
"""
import io
import json
import os
import sys
import tempfile
from pathlib import Path

from _demand_common import prepare, selftest_ok  # noqa: E402
import importlib.util
import pairing  # noqa: E402

USAGE = """usage: fresh_queue.py [--issue ID] [--root PATH] [--ai-root PATH] [--selftest]"""


def module_of(cap, root):
    """能力名 -> 源码包目录（agent / agent_common 两棵树都认）。"""
    if "." not in cap:
        return ""
    mod = cap.split(".")[0]
    for tree in ("agent_common", "agent"):
        path = os.path.join(str(root), "ai_new", "modules", tree, mod)
        if os.path.isdir(path):
            return "ai_new/modules/%s/%s" % (tree, mod)
    return ""


def load_gate(root):
    """读取门禁模块：适用性谓词只此一份，队列不另写一套。"""
    path = os.path.join(str(root), "scripts", "gate_demand_qa.py")
    spec = importlib.util.spec_from_file_location("gate_demand_qa", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load(root, gate=None, bank=None):
    dem = os.path.join(str(root), "ai_new", "modules", "agent_common", "demand_engine", "data", "demands")
    gate = gate or load_gate(root)
    bank = bank if bank is not None else pairing.load_bank(root)
    rows = []
    for name in sorted(os.listdir(dem)):
        if not name.endswith(".yaml"):
            continue
        path = os.path.join(dem, name)
        rec = gate.load_record(path)
        if rec.get('enabled', True) is False:
            continue
        caps = gate.routes(rec.get('do'))
        decisions = pairing.decision_inputs(rec, root)
        pairs = pairing.pairs(rec, bank, gate)
        mods = []
        for cap in caps:
            mod = module_of(cap, root)
            if mod and mod not in mods:
                mods.append(mod)
        # 欠答以配对结果为准（退休题不再欠答；排除理由可追）
        answers = rec.get("answers") or {}
        digest = pairing.inputs_digest(rec, bank, gate)
        rows.append({
            "demand": rec.get("id") or name[:-5],
            "file": name,
            "title": (rec.get("title") or "").strip(),
            "caps": caps,
            "modules": mods,
            "answers": len(answers),
            "need": sum(r['included'] for r in pairs),
            "pairs": pairs, "decisions": decisions,
            "blocked": [k for k, d in decisions.items() if not d or not d['effective']]
                       + rec.get('missing_inherit', []),
            "inputs": digest,
            "status": "pending",
            "provenance": "",
            "receipt": None,
        })
    return rows


def main(root, ai_root, issue_id=None):
    out_json = os.path.join(str(ai_root), "fresh-queue.json")
    out_md = os.path.join(str(ai_root), "fresh-queue.md")
    rows = load(root)
    if os.path.exists(out_json):
        old = json.load(io.open(out_json, encoding="utf-8"))
        by = {r["demand"]: r for r in old}
        for r in rows:
            prev = by.get(r["demand"])
            if not prev:
                continue
            for key in ("status", "provenance", "receipt", "history", "reopen_reason", "dispatch_id"):
                if key in prev:
                    r[key] = prev[key]
            if r['status'] == 'done':
                pairing.reconcile(r, root, ai_root)
    failed = False
    if issue_id:
        target = next((r for r in rows if r['demand'] == issue_id), None)
        if not target or target['blocked'] or not target['need']:
            failed = True
            print('需求不存在、无适用题或依赖未生效，不能派单', file=sys.stderr)
        else:
            print(json.dumps(pairing.issue(target, ai_root), ensure_ascii=False))
    pairing.save(out_json, rows)

    lines = ["# 需求重做队列（每条一个 fresh 子智能体）", "",
             "共 %d 条。状态：pending 未做 / running 在跑 / done 已回查通过 / failed 需重跑。"
             % len(rows), "",
             "| # | 需求 | 标题 | 欠答题量 | 能力 | 模块 | 状态 | 回执 |",
             "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for i, r in enumerate(rows, 1):
        lines.append("| %d | `%s` | %s | %d | %d | %s | %s | %s |"
                     % (i, r["demand"], r["title"][:28], r.get("need", 0),
                        len(r["caps"]),
                        "<br>".join(r["modules"])[:60] or "-", r["status"],
                        r.get("receipt_state", "-")))
    io.open(out_md, "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")
    pending = sum(1 for r in rows if r["status"] != "done")
    print("队列 %d 条，待做 %d 条；台账 %s" % (len(rows), pending, out_md))
    return int(failed)


def selftest(root: Path, ai_root: Path) -> int:
    with tempfile.TemporaryDirectory(prefix="d10-fresh-queue-") as td:
        tmp = Path(td)
        repo = tmp / "repo"
        work = tmp / "ai"
        dem = repo / "ai_new/modules/agent_common/demand_engine/data/demands"
        dem.mkdir(parents=True)
        (repo / "scripts").mkdir()
        (repo / "docs").mkdir()
        work.mkdir(parents=True)
        # 复用真实门禁做适用性判断（不在自测里另写一套谓词）
        for name in ("gate_demand_qa.py", "gate_semantics.py", "evidence.py"):
            (repo / "scripts" / name).write_bytes(
                (Path(root) / "scripts" / name).read_bytes())
        (repo / "docs" / "demand-question-bank.yaml").write_text(
            "questions:\n"
            "  - id: Q.a\n    base: true\n    ask: 判据是什么？\n    layer: [common]\n"
            "    status: active\n"
            "  - id: Q.retired\n    base: true\n    ask: 已退休的题\n    layer: [common]\n"
            "    status: retired\n",
            encoding="utf-8", newline="\n")
        dem.joinpath("demo.yaml").write_text(
            "id: demo\ntitle: 自测\ndo:\n  - call: demo.ping\nanswers: {}\n",
            encoding="utf-8", newline="\n")
        main(repo, work)
        rows = json.loads((work / "fresh-queue.json").read_text(encoding="utf-8"))
        assert len(rows) == 1 and rows[0]["demand"] == "demo"
        assert rows[0]["need"] == 1, rows[0]
        assert (work / "fresh-queue.md").is_file()
    return selftest_ok("fresh_queue", "临时仓库生成 JSON/MD 队列；退休题不计欠答")


def cli(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    _args, root, ai_root = prepare(argv, USAGE, selftest)
    if _args and (len(_args) != 2 or _args[0] != '--issue'):
        return 2
    return main(root, ai_root, _args[1] if _args else None)


if __name__ == "__main__":
    sys.exit(cli())
