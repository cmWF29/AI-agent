#!/usr/bin/env python3
"""Run structural architecture and demand contract checks separately to keep coverage shards fast.

Graph, contract and field declaration checks produce no product line coverage. Run them in a separate static
job and leave behavioral tests in shards. Print original unittest output on failure for CI annotations.
"""
import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TESTDIR = ROOT / "ai_new" / "modules" / "agent_test" / "private"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--coverage-dir", default="",
                    help="给出目录则带分支覆盖率跑，供 coverage job 合并")
    args = ap.parse_args()
    cmd = [sys.executable, "-m", "unittest", "-v", "test_architecture", "test_http_server"]
    if args.coverage_dir:
        Path(args.coverage_dir).mkdir(parents=True, exist_ok=True)
        cmd = [sys.executable, "-m", "coverage", "run",
               "--rcfile", str(ROOT / "scripts" / "coverage.ini"),
               "--branch", "--parallel-mode",
               "--source", str(ROOT / "ai_new" / "modules"),
               "--data-file", str(Path(args.coverage_dir) / ".coverage"),
               "-m", "unittest", "-v", "test_architecture", "test_http_server"]
    code = subprocess.call(
        cmd, cwd=str(TESTDIR),
        env=dict(__import__("os").environ, PYTHONPATH=str(ROOT)))
    print("架构与需求契约门禁：%s" % ("通过" if code == 0 else "失败"))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
