"""本地复算 CI 的唯一入口：判定口径只认 .github/workflows/ci.yml。

为什么要有这个：以前本地有一张九件套清单、CI 有一张 matrix，两边各维护一份，
于是出现"本地全绿、CI 红"和"本地要等 CI 才知道结果"两种分叉。这里把
static.matrix.gate 当成唯一清单来源，本机按 CI 相同的顺序、相同的参数重跑一遍，
跑完就等价于知道 CI 结果，不需要排队等远端。

用法：
  python3 scripts/precheck.py              # 全量：静态门禁 + 两分片单测 + 覆盖率 + 污染检查
  python3 scripts/precheck.py --fast       # 只跑静态门禁（跳过架构门禁与单测）
  python3 scripts/precheck.py --relax-python   # 解释器不是 CI 版本时只警告（结果仅供参考）
  python3 scripts/precheck.py --only 隐式默认值,层级约束
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CI = ROOT / ".github" / "workflows" / "ci.yml"
PY = sys.executable
CI_PY = "3.11"
GATE_RE = re.compile(
    r"\{\s*name:\s*(?P<name>[^,}]+?)\s*,\s*script:\s*(?P<script>[^,}]+?)"
    r"(?:\s*,\s*args:\s*(?P<args>[^,}]+?))?"
    r"(?:\s*,\s*cov:\s*(?P<cov>true|false))?\s*\}"
)
SHARD_RE = re.compile(r"--shard \$?\{\{[^}]*\}\}/(\d+)|--shard (\d+)/(\d+)")


def gates() -> list[dict]:
    """从 ci.yml 的 static matrix 里读出唯一的门禁清单。"""
    text = CI.read_text(encoding="utf-8")
    if "matrix:" not in text or "static:" not in text:
        raise SystemExit("precheck: ci.yml 里找不到 static.matrix，清单来源失效")
    rows = []
    for m in GATE_RE.finditer(text):
        rows.append({"name": m.group("name").strip(),
                     "script": m.group("script").strip(),
                     "args": (m.group("args") or "").strip(),
                     "cov": (m.group("cov") or "false") == "true"})
    if not rows:
        raise SystemExit("precheck: static.matrix.gate 解析为空，拒绝静默通过")
    return rows


def env_problems(relax_python: bool) -> list[str]:
    """环境自检：版本或依赖不满足就直接判失败，绝不静默变绿。"""
    bad = []
    ver = "%d.%d" % sys.version_info[:2]
    if ver != CI_PY:
        msg = "解释器 %s ≠ CI 的 %s" % (ver, CI_PY)
        if relax_python:
            print("! 警告：%s（结果仅供参考，收口必须在 %s 上跑）" % (msg, CI_PY))
        else:
            bad.append(msg + "（加 --relax-python 可仅警告）")
    for mod in ("yaml", "coverage", "cryptography"):
        try:
            __import__(mod)
        except Exception as exc:  # noqa: BLE001 - 缺依赖就是要判红
            bad.append("缺依赖 %s：%s" % (mod, exc))
    return bad


def run_static(row: dict, env: dict) -> dict:
    cmd = [PY, str(ROOT / "scripts" / row["script"])] + row["args"].split()
    out = subprocess.run(cmd, cwd=str(ROOT), env=env, capture_output=True, text=True)
    tail = (out.stdout.strip() or out.stderr.strip()).splitlines()[-3:]
    return {"name": row["name"], "ok": out.returncode == 0,
            "code": out.returncode, "tail": "\n".join(tail)}


def run_units(env: dict, jobs: int) -> list[dict]:
    """两分片单测 + 合并覆盖率，口径与 ci.yml 的 unit/coverage 两个 job 对齐。"""
    tmp = Path(tempfile.gettempdir())
    results = []
    for shard in (0, 1):
        # 每分片独立目录：run_tests.py 启动会清空自己的 coverage-dir，
        # 共用目录时后跑的分片会把先跑的并行数据删掉（本地覆盖率永远只好了一半）。
        cov_dir = tmp / ("hivecov-%d" % shard)
        shutil.rmtree(cov_dir, ignore_errors=True)
        cmd = [PY, str(ROOT / "scripts" / "run_tests.py"), "--jobs", str(jobs),
               "--coverage", "--exclude", "test_architecture",
               "--shard", "%d/2" % shard,
               "--base-port", str(18700 + shard * 1000),
               "--coverage-dir", str(cov_dir),
               "--coverage-out", str(tmp / ("coverage-%d.json" % shard))]
        out = subprocess.run(cmd, cwd=str(ROOT), env=env, capture_output=True, text=True)
        tail = (out.stdout.strip() or out.stderr.strip()).splitlines()[-3:]
        results.append({"name": "单测分片 %d/2" % shard, "ok": out.returncode == 0,
                        "code": out.returncode, "tail": "\n".join(tail)})
    return results


def coverage_stage(env: dict) -> list[dict]:
    """合并分片覆盖率后依次跑三条覆盖率门禁，与 ci.yml coverage job 一致。"""
    tmp = Path(tempfile.gettempdir())
    # 三段覆盖率：两个单测分片 + 架构闸（gate_architecture 单独 --coverage-dir）。
    shards = [tmp / "hivecov-0", tmp / "hivecov-1", tmp / "archcov"]
    have = [d for d in shards if d.exists()]
    if not have:
        return [{"name": "合并覆盖率", "ok": False, "code": 1, "tail": "没有找到分片覆盖率目录"}]
    all_cov = tmp / "allcov"
    shutil.rmtree(all_cov, ignore_errors=True)
    all_cov.mkdir(parents=True, exist_ok=True)
    for d in have:
        for f in d.glob(".coverage*"):
            if f.is_file():
                shutil.copy2(f, all_cov / (d.name + "-" + f.name.lstrip(".")))
    data = all_cov / ".coverage"
    merged, tail = True, ""
    # 与 ci.yml 一致：在汇总目录内 combine（coverage combine 没有 -d 选项）。
    sub = subprocess.run([PY, "-m", "coverage", "combine", "--keep"], cwd=str(all_cov),
                         env=env, capture_output=True, text=True)
    if not data.exists():
        merged, tail = False, (sub.stderr.strip() or "combine 未产出 .coverage")[-400:]
    results = [{"name": "合并覆盖率", "ok": merged, "code": 0 if merged else 1, "tail": tail}]
    if not merged:
        return results
    base = os.environ.get("GITHUB_BASE_SHA") or "origin/master"
    for name, script, args in [
        ("覆盖率总闸", "gate_coverage.py", ["--data-file", str(data)]),
        ("Skip 门禁", "gate_skips.py", []),
        ("改动行覆盖率", "gate_diff_coverage.py", ["--data-file", str(data), "--base", base]),
    ]:
        out = subprocess.run([PY, str(ROOT / "scripts" / script)] + args, cwd=str(ROOT),
                             env=env, capture_output=True, text=True)
        rows = (out.stdout.strip() or out.stderr.strip()).splitlines()[-3:]
        results.append({"name": name, "ok": out.returncode == 0,
                        "code": out.returncode, "tail": "\n".join(rows)})
    return results


def dirty_data() -> dict:
    """产品数据零污染：ai_new/modules 下的 data/ 不许被改动。"""
    out = subprocess.run(["git", "status", "--porcelain", "--", "ai_new/modules"],
                         cwd=str(ROOT), capture_output=True, text=True)
    hits = [ln for ln in out.stdout.splitlines() if "/data/" in ln or "\\data\\" in ln]
    return {"name": "产品数据零污染", "ok": not hits, "code": 0 if not hits else 1,
            "tail": "\n".join(hits[:5])}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fast", action="store_true", help="只跑静态门禁")
    ap.add_argument("--relax-python", action="store_true", help="解释器版本不同只警告")
    ap.add_argument("--jobs", type=int, default=min(4, os.cpu_count() or 2))
    ap.add_argument("--only", default="", help="只跑名字里含这些词的门禁，逗号分隔")
    ns = ap.parse_args()

    rows = gates()
    if ns.only:
        keys = [k.strip() for k in ns.only.split(",") if k.strip()]
        rows = [r for r in rows if any(k in r["name"] for k in keys)]
    if ns.fast:
        rows = [r for r in rows if not r["cov"]]

    env = dict(os.environ, PYTHONPATH=str(ROOT))
    problems = env_problems(ns.relax_python)
    results = []
    if problems:
        for msg in problems:
            results.append({"name": "环境自检", "ok": False, "code": 1, "tail": msg})
    else:
        results.append({"name": "环境自检", "ok": True, "code": 0,
                        "tail": "python %s；yaml/coverage/cryptography 就绪" % sys.version.split()[0]})
        print("清单来自 ci.yml：%d 条门禁" % len(rows))
        with concurrent.futures.ThreadPoolExecutor(max_workers=ns.jobs) as pool:
            results += list(pool.map(lambda r: run_static(r, env), rows))
        if not ns.fast:
            results += run_units(env, ns.jobs)
            results += coverage_stage(env)
        results.append(dirty_data())

    failed = [r for r in results if not r["ok"]]
    print("\n=== 结果 ===")
    for r in results:
        print("%s %-24s %s" % ("PASS" if r["ok"] else "FAIL", r["name"], r["tail"].replace("\n", " | ")))
    print("\n合计 %d 项：%d 通过 / %d 失败" % (len(results), len(results) - len(failed), len(failed)))
    if failed:
        print(json.dumps({"failed": [r["name"] for r in failed]}, ensure_ascii=False))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
