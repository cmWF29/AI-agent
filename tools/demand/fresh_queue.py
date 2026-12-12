# -*- coding: utf-8 -*-
"""生成 204 条需求的重做队列（每条需求一个 fresh 子智能体跑一次）。

清单落在仓库外，只做台账：
  <ai-root>/fresh-queue.md   人看的表
  <ai-root>/fresh-queue.json 脚本读的状态
"""
import io
import json
import os
import sys
import tempfile
from pathlib import Path

import yaml

from _demand_common import default_root, prepare, selftest_ok  # noqa: E402

USAGE = """usage: fresh_queue.py [--root PATH] [--ai-root PATH] [--selftest]"""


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


def load(root):
    dem = os.path.join(str(root), "ai_new", "modules", "agent_common", "demand_engine", "data", "demands")
    rows = []
    for name in sorted(os.listdir(dem)):
        if not name.endswith(".yaml"):
            continue
        path = os.path.join(dem, name)
        rec = yaml.safe_load(io.open(path, encoding="utf-8")) or {}
        caps = []
        for step in rec.get("do") or []:
            cap = (step or {}).get("call")
            if cap and cap not in caps:
                caps.append(cap)
        mods = []
        for cap in caps:
            mod = module_of(cap, root)
            if mod and mod not in mods:
                mods.append(mod)
        # 语义题量：题库里以 term./bound./act.promise 开头的题才算"要人判断"的部分
        answers = rec.get("answers") or {}
        rows.append({
            "demand": rec.get("id") or name[:-5],
            "file": name,
            "title": (rec.get("title") or "").strip(),
            "caps": caps,
            "modules": mods,
            "answers": len(answers),
            "status": "pending",
            "provenance": "",
        })
    return rows


def main(root, ai_root):
    out_json = os.path.join(str(ai_root), "fresh-queue.json")
    out_md = os.path.join(str(ai_root), "fresh-queue.md")
    rows = load(root)
    if os.path.exists(out_json):
        old = json.load(io.open(out_json, encoding="utf-8"))
        done = {r["demand"]: r for r in old if r.get("status") == "done"}
        for r in rows:
            if r["demand"] in done:
                r["status"] = "done"
                r["provenance"] = done[r["demand"]].get("provenance", "")
    json.dump(rows, io.open(out_json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    lines = ["# 需求重做队列（每条一个 fresh 子智能体）", "",
             "共 %d 条。状态：pending 未做 / running 在跑 / done 已回查通过 / failed 需重跑。"
             % len(rows), "",
             "| # | 需求 | 标题 | 题量 | 能力 | 模块 | 状态 |",
             "| --- | --- | --- | --- | --- | --- | --- |"]
    for i, r in enumerate(rows, 1):
        lines.append("| %d | `%s` | %s | %d | %d | %s | %s |"
                     % (i, r["demand"], r["title"][:28], r["answers"],
                        len(r["caps"]),
                        "<br>".join(r["modules"])[:60] or "-", r["status"]))
    io.open(out_md, "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")
    pending = sum(1 for r in rows if r["status"] != "done")
    print("队列 %d 条，待做 %d 条；台账 %s" % (len(rows), pending, out_md))


def selftest(root: Path, ai_root: Path) -> int:
    with tempfile.TemporaryDirectory(prefix="d10-fresh-queue-") as td:
        tmp = Path(td)
        repo = tmp / "repo"
        work = tmp / "ai"
        dem = repo / "ai_new/modules/agent_common/demand_engine/data/demands"
        dem.mkdir(parents=True)
        work.mkdir(parents=True)
        dem.joinpath("demo.yaml").write_text(
            "id: demo\ntitle: 自测\ndo:\n  - call: demo.ping\nanswers: {}\n",
            encoding="utf-8", newline="\n")
        main(repo, work)
        assert (work / "fresh-queue.json").is_file()
        assert (work / "fresh-queue.md").is_file()
    return selftest_ok("fresh_queue", "临时仓库生成 JSON/MD 队列")


def cli(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    _args, root, ai_root = prepare(argv, USAGE, selftest)
    main(root, ai_root)
    return 0


if __name__ == "__main__":
    sys.exit(cli())
