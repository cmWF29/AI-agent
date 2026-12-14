"""Run L1 backend unit tests.

Discover existing unittest modules under agent_test/private at runtime. Use separate
subprocesses and AI_NEW_DATA roots with jobs=3 sharding to isolate global state and reduce
elapsed time. Keep python test_start.py available independently of this layered entry point.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from report import LayerResult, Timer

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "assert"))
from recorder import Recorder  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
PRIVATE = ROOT / "ai_new" / "modules" / "agent_test" / "private"

if str(PRIVATE) not in sys.path:
    sys.path.insert(0, str(PRIVATE))

BASELINE_MODULES = [
    "test_core",
    "test_architecture",
    "test_demands",
    "test_demand_engine",
    "test_boot_graph",
    "test_transport",
    "test_idem",
    "test_stub_proto",
]


def _discover() -> list[str]:
    """磁盘上真实存在的用例模块，才进 L1 名单。

    名单写死会留下一种假红：用例文件已经被清掉，层里还照着旧名单去 import，
    报的是 ``ModuleNotFoundError`` 而不是“这一层没覆盖”。名单由目录现算，
    删了文件就自动不跑；新增文件也自动进来。
    """
    return sorted(p.stem for p in PRIVATE.glob("test_*.py"))

MODULES = _discover()


def run(selected: list[str] | None = None, timeout: float = 300.0) -> LayerResult:
    """``timeout`` 是**单模块** watchdog，不是整层总预算。

    L1 是 N 个模块的 fan-out，重模块（architecture / cloud_seal）单跑就要十几分钟；
    拿一个固定的整层秒数去卡整批，只会把“跑得慢”误判成“跑挂了”。真正的挂死由
    run_tests 对每个模块的子进程超时兜底。
    """
    selected = selected or MODULES
    rec = Recorder()
    output_blocks: list[str] = []
    with Timer() as t:
        # 分片跑：每个模块独立子进程 + 独立 AI_NEW_DATA，模块间不共享全局状态。
        # 同一进程串行会互相污染（timer/archive 共享 data），也慢 3 倍。
        with tempfile.TemporaryDirectory(prefix="hive-l1-") as tmp:
            report = Path(tmp) / "run.json"
            cmd = [sys.executable, str(ROOT / "scripts" / "run_tests.py"),
                   # jobs=4 在 4 vCPU 上会把重模块挤到超时/串扰（test_core 曾假红）；
                   # 与全量回归同档 jobs=3，时间换稳定性。
                   "--jobs", str(min(3, os.cpu_count() or 1)), "--modules", ",".join(selected),
                   "--timeout", str(int(timeout)), "--json-out", str(report)]
            proc = subprocess.run(cmd, cwd=str(ROOT), text=True,
                                  capture_output=True)
            stdout = (proc.stdout or "") + (proc.stderr or "")
            rows = []
            if report.exists():
                rows = json.loads(report.read_text(encoding="utf-8")).get("runs", [])
            if not rows:
                rec.check("L1-runner", False, "并行 runner 未产出报告（exit=%s）" % proc.returncode)
                output_blocks.append(stdout.strip()[-2000:])
            for row in sorted(rows, key=lambda r: r["module"]):
                rec.check(row["module"], bool(row["ok"]),
                          "%.2fs；exit=%s" % (row["seconds"], row["code"]))
                if not row["ok"]:
                    output_blocks.append("[%s]\n%s" % (row["module"], row.get("tail", "")))
            total_run = sum(1 for r in rows if r.get("ok"))
            if stdout.strip():
                output_blocks.append("runner 尾部：\n" + "\n".join(stdout.strip().splitlines()[-8:]))
    note = ("L1 并行转调 %d 个模块（jobs=%d，独立 AI_NEW_DATA 分片）；通过 %d。"
            "用例仍在 agent_test/private，本层不复制断言。") % (len(selected), min(3, os.cpu_count() or 1), total_run)
    return LayerResult(
        layer="L1", title="后端单元（纯函数/状态机/并发/幂等/边界）",
        ok=rec.ok, duration=t.elapsed, checks=rec.checks,
        output="\n".join(output_blocks),
        note=note,
    )
