"""跑逐需求单点用例并把结果落成报告：声明里的 by 只认这份报告里的 passed。

用法：
  python3 scripts/run_demand_cases.py --classes normal,fault,concurrent   # 快集
  AI_NEW_E2E_FULL=1 python3 scripts/run_demand_cases.py --all            # 含 205 次 kill
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml
from concurrent.futures import ThreadPoolExecutor

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / "ai_new/modules/agent_test/private"
OUT = ROOT / "ai_new/modules/agent_test/data/demand-case-results.json"

CLASSES = {
    "normal": "test_demand_cases.DemandNormalMethods",
    "fault": "test_demand_cases.DemandFaultMethods",
    "concurrent": "test_demand_cases.DemandConcurrentMethods",
    "cloud": "test_demand_cases.DemandCloudMethods",
    "elastic": "test_demand_cases.DemandElasticMethods",
    "restart": "test_demand_restart.DemandRestart",
}
LINE = re.compile(r"^(test_\w+).*?\.\.\. (ok|FAIL|ERROR|skipped.*)$")
CHECK = re.compile(r"^(FAIL|ERROR): (test_\w+)")


def _names(cls):
    """这条测试类里全部单点方法名（每条需求一个）。"""
    mod, klass = cls.split(".")
    sys.path.insert(0, str(TESTS))
    import importlib
    return sorted(n for n in dir(getattr(importlib.import_module(mod), klass)) if n.startswith("test_"))


def _verdict(token):
    if token.startswith("ok"):
        return "passed"
    if token.startswith("skipped"):
        return "skipped"
    return "failed"


def run_one(scenario, cls, full, workers=1):
    env0 = dict(os.environ, AI_NEW_E2E_FULL="1" if full else os.environ.get("AI_NEW_E2E_FULL", ""))
    names = _names(cls)
    shards = [names[i::max(1, workers)] for i in range(max(1, workers))]
    shards = [sh for sh in shards if sh]

    def _launch(idx, shard):
        env = dict(env0)
        if scenario == "restart":
            env["AI_NEW_RESTART_STATE"] = os.path.join(tempfile.gettempdir(), "restart-state-%d.txt" % idx)
        proc = subprocess.run([sys.executable, "-m", "unittest", "-v"]
                              + ["%s.%s" % (cls, n) for n in shard], cwd=str(TESTS),
                              text=True, capture_output=True, env=env, timeout=3600)
        return proc.stdout + "\n" + proc.stderr

    with ThreadPoolExecutor(max_workers=len(shards)) as pool:
        outs = list(pool.map(lambda p: _launch(*p), enumerate(shards)))
    res = {}
    desc = re.compile(r"^(test_\w+) \(")
    for raw in outs:
        pending = None
        for line in raw.splitlines():
            m = desc.match(line.strip())
            if m:
                pending = m.group(1)
                tail = line.strip()[len(m.group(0)):]
                if "..." in tail:
                    verdict = tail.split("...", 1)[1].strip()
                    if verdict.startswith(("ok", "FAIL", "ERROR", "skipped")):
                        res[pending] = _verdict(verdict)
                        pending = None
                continue
            if pending:
                t = line.strip()
                if t.startswith(("ok", "FAIL", "ERROR", "skipped")):
                    res[pending] = _verdict(t)
                    pending = None
    # 失败重跑一次：共享数据根的用例会被前面用例的写入影响，重跑单独跑能分清真缺陷与顺序污染。
    for name, verdict in list(res.items()):
        if verdict != "failed":
            continue
        again = subprocess.run([sys.executable, "-m", "unittest", "%s.%s" % (cls, name)],
                               cwd=str(TESTS), text=True, capture_output=True, env=env0, timeout=600)
        if again.returncode == 0:
            res[name] = "passed_flaky"
    return res, chr(10).join(outs)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--classes", default="normal,fault,concurrent,cloud,elastic")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--json-out", default=str(OUT))
    ap.add_argument("--no-cleanup", action="store_true")
    ap.add_argument("--workers", default="auto",
                    help="并行分片数；auto=按本机核数取 cpu_count-1（至少 1，最多 16）")
    args = ap.parse_args(argv)
    from run_cleanup import cleanup  # 清场写进脚本，避免命令行里临时 kill
    if not args.no_cleanup:
        cleanup()
    want = list(CLASSES) if args.all else [c.strip() for c in args.classes.split(",") if c.strip()]
    if str(args.workers).lower() == "auto":
        args.workers = min(16, max(1, (os.cpu_count() or 2) - 1))
    else:
        args.workers = max(1, int(args.workers))
    print("本机 %d 核，并行 %d 路" % (os.cpu_count() or 1, args.workers), flush=True)
    commit = _commit()
    report = {"code_commit": commit, "scenarios": {}, "commits": {}, "full": bool(args.all)}
    # 单列复跑不得抹掉别的列：老报告里未被本次覆盖的场景一律沿用，并各自记住其提交
    if OUT.is_file():
        try:
            old = json.loads(OUT.read_text(encoding="utf-8"))
            for k, v in (old.get("scenarios") or {}).items():
                if k not in want:
                    report["scenarios"][k] = v
                    report["commits"][k] = (old.get("commits") or {}).get(k) or old.get("code_commit")
            if old.get("full") and set(want) | set(report["scenarios"]) >= set(CLASSES):
                report["full"] = True
        except Exception:  # noqa: BLE001
            pass
    for scen in want:
        full = bool(args.all) or scen == "restart"
        res, out = run_one(scen, CLASSES[scen], full, workers=args.workers)
        report["scenarios"][scen] = res
        report["commits"][scen] = commit
        passed = sum(1 for v in res.values() if v == "passed")
        skipped = sum(1 for v in res.values() if v == "skipped")
        flaky = sum(1 for v in res.values() if v == "passed_flaky")
        failed = sum(1 for v in res.values() if v == "failed")
        print("%-10s passed %3d / flaky %3d / skipped %3d / failed %3d"
              % (scen, passed, flaky, skipped, failed))
        if failed:
            print("  失败:", [k for k, v in res.items() if v == "failed"][:8])
    Path(args.json_out).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("报告写入", args.json_out)
    return 0


def _commit():
    try:
        out = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True,
                             capture_output=True, timeout=20)
        return out.stdout.strip() or "unknown"
    except Exception:  # noqa: BLE001
        return "unknown"


if __name__ == "__main__":
    sys.exit(main())
