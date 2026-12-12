# -*- coding: utf-8 -*-
"""把 spec-out 里已回查通过的 6 条需求标进台账（fresh-queue.json），再交给 fresh_queue.py 重渲染。"""
import io
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _demand_common import prepare, selftest_ok  # noqa: E402
import verify_spec_out  # noqa: E402

USAGE = """usage: mark_queue_done.py [--root PATH] [--ai-root PATH] [--selftest]"""
IDS = ["artifacts-read", "artifacts-stats", "artifacts-write",
       "asr-transcribe", "auth-change-password", "auth-login"]


def mark_queue(root, ai_root, ids=IDS):
    qjson = os.path.join(str(ai_root), "fresh-queue.json")
    old = json.load(io.open(qjson, encoding="utf-8"))
    by = {r["demand"]: r for r in old}

    for i in ids:
        problems, _warns, stat = verify_spec_out.check(i, root, ai_root)
        if problems:
            print("跳过（回查不过）", i, problems[:3])
            continue
        row = by.get(i)
        if row is None:
            print("台账里没有", i)
            continue
        row["status"] = "done"
        row["provenance"] = ("spec-out/%s.json｜答%d 题集%d 证据%d(全逐字命中) 漂移%d 缺口%d｜"
                             "2026-12-11 独立子智能体重做+脚本回查"
                             % (i, stat["答"], stat["题集"], stat["证据"], stat["漂移"], stat["缺口"]))
        print("marked", i, stat)

    json.dump(old, io.open(qjson, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("写入", qjson)


def selftest(root: Path, ai_root: Path) -> int:
    with tempfile.TemporaryDirectory(prefix="d10-mark-queue-") as td:
        work = Path(td)
        qjson = work / "fresh-queue.json"
        qjson.write_text(json.dumps([{"demand": "artifacts-read", "status": "pending"}]),
                         encoding="utf-8", newline="\n")
        # 缺 spec-out 时 verify 必失败，脚本必须跳过而不是误标 done。
        mark_queue(root, work, ["artifacts-read"])
        rows = json.loads(qjson.read_text(encoding="utf-8"))
        assert rows[0]["status"] == "pending", rows
    return selftest_ok("mark_queue_done", "回查失败时不误标 done")


def cli(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    _args, root, ai_root = prepare(argv, USAGE, selftest)
    mark_queue(root, ai_root)
    return 0


if __name__ == "__main__":
    sys.exit(cli())
