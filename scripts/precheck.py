"""本地复算 CI 判定：与 .github/workflows/ci.yml 读同一份清单、传同一组参数。

为什么需要它（实测证据，2026-12-09）：
1. 本地默认 ``python`` 是 3.13，没装 pyyaml —— 门禁脚本 import 就崩，"本地跑过"
   其实从未发生；CI 锁 3.11 并装齐 requirements。
2. 判定清单不一致：CI 的 static matrix 有 15 条，本地习惯只跑九件套；CI 另有
   gate_skips、gate_diff_coverage、产品数据零污染三道，本地没人跑。
3. diff 覆盖率基线口径不同：``gate_diff_coverage`` 本地回退 ``HEAD^``，CI 用推送前的
   ``GITHUB_BASE_SHA``。一次提交多文件时统计集合不同，判定必然不同。

因此"本地绿、CI 红、然后本地等 CI"不是偶发，是结构性的。本脚本唯一职责：
让本地一条命令得到与 CI 相同的判定。CI 只做异地复算，不再承担首次发现。

纪律：
- 门禁清单从 ci.yml 解析，禁止在本文件复制清单（复制即分叉）。
- 解释器必须与 CI 同版本 且依赖已装；不满足直接失败，不允许静默跳成绿。
- diff 覆盖率基线默认 ``origin/master``，与 CI 的 GITHUB_BASE_SHA 同口径。
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _say(msg):
    print(msg, flush=True)


def ci_python_version():
    """CI 声明的解释器版本：判定清单与环境口径的唯一来源（不在本文件写死）。"""
    import io
    import re
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        ".github", "workflows", "ci.yml")
    try:
        text = io.open(path, encoding="utf-8").read()
    except OSError:
        return None
    m = re.search(r"python-version:\s*[\"\']([0-9.]+)[\"\']", text)
    return m.group(1) if m else None


def _guard_interpreter():
    """解释器与依赖自检：不满足即失败，绝不降级成"跳过"。"""
    want = ci_python_version()
    if "%d.%d" % sys.version_info[:2] != want:
        raise SystemExit(
            "precheck 必须在 CI 声明的 Python %s 下运行（当前 %s）：版本不同就是"
            "判定不同的来源之一；要改版本，先改 .github/workflows/ci.yml 的 "
            "python-version（本文件不再写死）。" % (want, sys.version.split()[0])
        )
    missing = []
    for mod in ("yaml", "coverage", "cryptography"):
        try:
            __import__(mod)
        except ImportError:
            missing.append(mod)
    if missing:
        raise SystemExit(
            "缺少依赖 %s。先装：pip install -r scripts/requirements.txt"
            % ", ".join(missing)
        )


def _load_static_gates():
    """从 ci.yml 解析 static 矩阵，拒绝任何本地副本。"""
    from ci_static import matrix
    try:
        return matrix(ROOT / ".github/workflows/ci.yml")
    except (OSError, KeyError, ValueError) as exc:
        raise SystemExit("无法复算静态门禁 %s" % exc) from exc


def _run(cmd, cwd=None, env=None):
    _say("$ " + " ".join(str(c) for c in cmd))
    proc = subprocess.run(list(cmd), cwd=str(cwd or ROOT), env=env,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    text = proc.stdout.decode("utf-8", errors="replace")
    if text.strip():
        print(text.rstrip(), flush=True)
    return proc.returncode


def _merge_coverage(dirs, dest):
    """把多个 coverage 数据文件合到 dest，供 gate_coverage 读取。"""
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        dest.unlink()
    sources = []
    idx = 0
    for d in dirs:
        data = Path(d) / ".coverage"
        if not data.is_file():
            continue
        target = dest.parent / (".coverage.s%d" % idx)
        shutil.copyfile(data, target)
        sources.append(str(target))
        idx += 1
    if not sources:
        return False
    env = dict(os.environ)
    env["COVERAGE_FILE"] = str(dest)
    return _run([sys.executable, "-m", "coverage", "combine"] + sources,
                cwd=dest.parent, env=env) == 0


def _run_unit_shards(tmp, base_port, jobs):
    """CI 的 unit job：两片、排除 test_architecture、端口错开。"""
    outs = []
    for shard in (0, 1):
        covdir = tmp / ("cov%d" % shard)
        covdir.mkdir(parents=True, exist_ok=True)
        rc = _run([
            sys.executable, "scripts/run_tests.py",
            "--jobs", str(jobs), "--coverage", "--exclude", "test_architecture",
            "--shard", "%d/2" % shard,
            "--base-port", str(base_port + shard * 1000),
            "--coverage-dir", str(covdir),
            "--coverage-out", str(tmp / ("cov%d.json" % shard)),
        ])
        if rc != 0:
            return rc, outs
        outs.append(covdir)
    return 0, outs


def _dirty_data_check():
    """CI api/bench job 的"产品数据零污染"：modules 下 data 不许被测试改动。"""
    proc = subprocess.run(["git", "status", "--porcelain", "--", "ai_new/modules"],
                          cwd=str(ROOT), stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT)
    lines = [l for l in proc.stdout.decode("utf-8", "replace").splitlines()
             if "/data/" in l or "\\data\\" in l]
    if lines:
        _say("产品数据被改动（CI 会判红）：")
        for l in lines[:12]:
            _say("  " + l)
        return False
    return True


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--fast", action="store_true",
                    help="跳过最慢的架构门禁与单测分片，只跑静态门禁")
    ap.add_argument("--only", default="", help="只跑这些门禁（逗号分隔脚本名）")
    ap.add_argument("--skip", default="", help="跳过这些门禁（逗号分隔脚本名）")
    ap.add_argument("--jobs", type=int, default=3)
    ap.add_argument("--base-port", type=int, default=18700)
    ap.add_argument("--coverage-base", default="origin/master",
                    help="diff 覆盖率基线，与 CI 的 GITHUB_BASE_SHA 同口径")
    args = ap.parse_args(argv)

    _guard_interpreter()
    gates = _load_static_gates()
    only = {s.strip() for s in args.only.split(",") if s.strip()}
    skip = {s.strip() for s in args.skip.split(",") if s.strip()}

    results = []
    tmp = Path(tempfile.mkdtemp(prefix="precheck-"))
    arch_cov = None

    for g in gates:
        script = str((g or {}).get("script") or "").strip()
        if not script:
            continue
        if only and script not in only:
            continue
        if script in skip:
            results.append((script, "SKIP", 0))
            _say("[SKIP] %s" % script)
            continue
        is_arch = bool((g or {}).get("cov"))
        if is_arch and args.fast:
            results.append((script, "SKIP", 0))
            _say("[SKIP] %s（--fast）" % script)
            continue
        extra = str((g or {}).get("args") or "").split()
        if is_arch:
            arch_cov = str(tmp / "archcov")
            extra = ["--coverage-dir", arch_cov]
        if g.get("range"):
            extra += ["--worktree"]
        rc = _run([sys.executable, "scripts/" + script] + extra)
        results.append((script, "PASS" if rc == 0 else "FAIL", rc))
        _say("[%s] %s" % ("PASS" if rc == 0 else "FAIL", script))
        # 与 CI 一致：任一门禁失败即整体失败，但继续跑完拿到全貌（CI 用 fail-fast: false）
    if arch_cov and Path(arch_cov).is_dir():
        env = dict(os.environ)
        env["COVERAGE_FILE"] = str(Path(arch_cov) / ".coverage")
        _run([sys.executable, "-m", "coverage", "combine"], cwd=arch_cov, env=env)

    if not args.fast:
        rc, covdirs = _run_unit_shards(tmp, args.base_port, args.jobs)
        results.append(("unit 分片 2×", "PASS" if rc == 0 else "FAIL", rc))
        if rc == 0:
            merged = tmp / "allcov" / ".coverage"
            ok = _merge_coverage(covdirs, merged)
            results.append(("coverage combine", "PASS" if ok else "FAIL", 0 if ok else 1))
            if ok:
                rc = _run([sys.executable, "scripts/gate_coverage.py",
                           "--data-file", str(merged)])
                results.append(("gate_coverage.py", "PASS" if rc == 0 else "FAIL", rc))
                rc = _run([sys.executable, "scripts/gate_diff_coverage.py",
                           "--data-file", str(merged),
                           "--base", args.coverage_base])
                results.append(("gate_diff_coverage.py", "PASS" if rc == 0 else "FAIL", rc))
        else:
            results.append(("coverage combine", "SKIP", 0))
            results.append(("gate_coverage.py", "SKIP", 0))
            results.append(("gate_diff_coverage.py", "SKIP", 0))

    if not args.fast and not only:
        for script, flags in (("gen_governance_registry.py", ["--check"]),
                              ("verify_governance.py", ["--suite", "all"]),
                              ("verify_governance.py", ["--prove"])):
            rc = _run([sys.executable, "-B", "scripts/" + script, *flags])
            results.append((" ".join([script, *flags]), "PASS" if rc == 0 else "FAIL", rc))
    rc = _run([sys.executable, "scripts/gate_skips.py"])
    results.append(("gate_skips.py", "PASS" if rc == 0 else "FAIL", rc))

    ok = _dirty_data_check()
    results.append(("产品数据零污染", "PASS" if ok else "FAIL", 0 if ok else 1))

    _say("")
    _say("=" * 60)
    failed = [r for r in results if r[1] == "FAIL"]
    for name, status, code in results:
        _say("%-6s %s" % (status, name))
    _say("=" * 60)
    _say("%d 项：%d 通过 / %d 失败 / %d 跳过"
         % (len(results), sum(1 for r in results if r[1] == "PASS"),
            len(failed), sum(1 for r in results if r[1] == "SKIP")))
    if failed:
        _say("失败清单：")
        for name, _, _ in failed:
            _say("  - " + name)
        return 1
    _say("与 CI 同口径判定：全绿。")
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    raise SystemExit(main(sys.argv[1:]))
