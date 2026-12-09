#!/usr/bin/env python3
"""前端六件套一次跑：控件/文案/信息预算/运维指标/清单/状态图/卡片尺寸，一个进程一个结论。

为什么合并：原先 CI 是六条独立 matrix 行，六个 Python 解释器各起一遍、各扫一遍仓库，
失败时还要翻六份日志才知道是哪一件。这里顺序调用各门禁的 `main([])`，
共用一次解释器与导入开销，最后按件汇总（任一件非 0 即整体非 0）。

边界（不假装更多）：各门禁仍各自解析各自的 yaml/JS，这里省的是进程与导入，
不是把六份解析合成一份；真正的单次解析要等各门禁接受共享快照参数，另立事项。

用法：
  python3 scripts/gate_frontend_suite.py            # 全部跑
  python3 scripts/gate_frontend_suite.py --only copy,screens
"""
from __future__ import annotations

import argparse
import contextlib
import importlib.util
import io
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
SUITE = [
    ("controls", "控件状态机", "gate_controls.py"),
    ("copy", "界面文案", "gate_copy.py"),
    ("frontend", "界面信息预算", "gate_frontend.py"),
    ("ops", "运维指标", "gate_ops.py"),
    ("inventory", "可点实例", "gate_inventory.py"),
    ("screens", "界面状态图", "gate_screens.py"),
    ("card_size", "卡片尺寸", "gate_card_size.py"),
]


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location("suite_" + name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    args = ap.parse_args(argv)
    only = {x.strip() for x in args.only.split(",") if x.strip()}
    bad, rows = [], []
    for gid, title, script in SUITE:
        if only and gid not in only:
            continue
        path = SCRIPTS / script
        t0 = time.perf_counter()
        buf = io.StringIO()
        try:
            mod = _load(gid, path)
            fn = mod.main
            with contextlib.redirect_stdout(buf):
                try:  # 各门禁 main 签名不一（有无 argv），按可调用性自适应
                    rc = fn([])
                except TypeError:
                    rc = fn()
        except SystemExit as exc:  # 有的门禁用 sys.exit
            rc = int(exc.code or 0)
        except Exception as exc:  # noqa: BLE001 —— 单件崩溃必须点名，不能吞
            rc = 1
            buf.write("崩溃: %r" % (exc,))
        elapsed = time.perf_counter() - t0
        rows.append((gid, title, rc, elapsed, buf.getvalue().strip().splitlines()))
        if rc:
            bad.append(gid)
    for gid, title, rc, elapsed, out in rows:
        print("%s %-8s %-12s %.2fs %s" % ("PASS" if not rc else "RED ", gid, title, elapsed,
                                          out[-1] if out else ""))
    total = sum(r[3] for r in rows)
    print("前端件 %d：%d 通过 / %d 失败，合计 %.1fs" % (len(rows), len(rows) - len(bad), len(bad), total))
    if bad:
        print("失败件: " + ", ".join(bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
