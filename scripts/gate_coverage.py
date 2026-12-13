#!/usr/bin/env python3
"""覆盖率门禁（公共 API 口径）：只对模块公开面要 100% 行 + 分支。

口径变更（2026-12-10）：
  - 公共 API 面 = 每个模块的 ``__init__.py``（注册路由 + 公开函数），
    即 ``ai_new/modules/<组>/<模块>/__init__.py``；
  - 这一面要求 **行 100% / 分支 100%**，不达标即红；
  - ``private/**`` 与 ``data/**`` 不再设门槛：私有函数只被模块 API 内部调用，
    入口处的公共 API 测试已经把数据筛过一遍，内部不再点对点测试；
  - 整体覆盖率仅打印，不作为门槛（避免"用私有函数的覆盖率冒充质量"）。

用法：
  python3 scripts/gate_coverage.py [--data-file .coverage] [--config scripts/coverage.json]
  python3 scripts/gate_coverage.py --min-api-line 100 --min-api-branch 100

退出码：0 达标；1 缺数据/低于阈值/报告不可读。门禁失败必须阻断 CI。
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from gate_semantics import problem  # noqa: E402

DEFAULT_CONFIG = ROOT / "scripts" / "coverage.json"
DEFAULT_DATA = ROOT / ".coverage"
OMIT = "*/agent_test/*,*/web/data/console/assets/*"


def _load_config(path: Path) -> dict:
    if not path.is_file():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001 —— 配置坏必须显式报错，不能静默用默认值
        raise SystemExit("覆盖率配置不可读 %s: %s" % (path, exc))


def _report(data_file: Path, out_json: Path) -> dict:
    cmd = [sys.executable, "-m", "coverage", "json",
           "--data-file=%s" % data_file, "--omit=%s" % OMIT,
           "-o", str(out_json)]
    proc = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError((proc.stdout or "") + (proc.stderr or ""))
    return json.loads(out_json.read_text(encoding="utf-8"))


def _pct(num: int, den: int) -> float:
    return 100.0 * num / den if den else 100.0


def _rel(path: str) -> str:
    return path.replace(str(ROOT) + os.sep, "").replace(os.sep, "/")


def scope_totals(files: dict, globs: list[str]) -> dict:
    """按 glob 聚合公共 API 面的行/分支覆盖。"""
    row = {"files": 0, "lines": 0, "covered": 0, "branches": 0, "branches_covered": 0}
    for path, rec in files.items():
        rel = _rel(path)
        if "agent_test/" in rel or "/assets/" in rel:
            continue
        if not any(fnmatch.fnmatch(rel, g) for g in globs):
            continue
        s = rec.get("summary", {}) or {}
        row["files"] += 1
        row["lines"] += int(s.get("num_statements") or 0)
        row["covered"] += int(s.get("covered_lines") or 0)
        row["branches"] += int(s.get("num_branches") or 0)
        row["branches_covered"] += int(s.get("covered_branches") or 0)
    return row


def scope_gaps(files: dict, globs: list[str], limit: int = 40) -> list[tuple]:
    gaps = []
    for path, rec in files.items():
        rel = _rel(path)
        if "agent_test/" in rel or "/assets/" in rel:
            continue
        if not any(fnmatch.fnmatch(rel, g) for g in globs):
            continue
        s = rec.get("summary") or {}
        ml, mb = int(s.get("missing_lines") or 0), int(s.get("missing_branches") or 0)
        if ml or mb:
            gaps.append((ml + mb, rel, ml, mb))
    return sorted(gaps, reverse=True)[:limit]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-file", default=str(DEFAULT_DATA))
    ap.add_argument("--config", default=str(DEFAULT_CONFIG))
    ap.add_argument("--min-api-line", type=float)
    ap.add_argument("--min-api-branch", type=float)
    args = ap.parse_args(argv)

    cfg = _load_config(Path(args.config))
    globs = cfg.get("api_globs") or ["ai_new/modules/*/*/__init__.py"]
    min_api_line = (args.min_api_line if args.min_api_line is not None
                    else float(cfg.get("api_line", 100)))
    min_api_branch = (args.min_api_branch if args.min_api_branch is not None
                      else float(cfg.get("api_branch", 100)))

    data_file = Path(args.data_file)
    if not data_file.is_file():
        print(problem(
            "覆盖率数据缺失：%s 不存在" % data_file,
            "没有 coverage 数据就无法判定公共 API 面是否被真实调用过，"
            "这时候放行等于用“没测”冒充“测过了”",
            evidence=[str(data_file)],
            do="先以 --branch 跑一遍用例收集数据（python scripts/run_tests.py --coverage），再执行本门禁",
            forbid="跳过本门禁；用历史覆盖率文件顶替；把阈值调成 0。"))
        return 1
    with tempfile.NamedTemporaryFile(prefix="hive-cov-", suffix=".json", delete=False) as tfh:
        out_json = Path(tfh.name)
    try:
        report = _report(data_file, out_json)
    except Exception as exc:  # noqa: BLE001
        print("覆盖率门禁失败：报告不可读：%s" % exc)
        return 1
    finally:
        out_json.unlink(missing_ok=True)

    files = report.get("files") or {}
    totals = report.get("totals") or {}
    api = scope_totals(files, globs)
    if api["files"] == 0:
        print("覆盖率门禁失败：公共 API 面一个文件都没统计到（globs=%s）" % globs)
        return 1
    api_line = _pct(api["covered"], api["lines"])
    api_branch = _pct(api["branches_covered"], api["branches"])

    total_line = _pct(int(totals.get("covered_lines") or 0), int(totals.get("num_statements") or 0))
    total_branch = _pct(int(totals.get("covered_branches") or 0), int(totals.get("num_branches") or 0))

    # 私有层业务规则主体（状态机/纯函数）：ADR 0008 落地——只卡 _pure.py 这类纯函数文件，
    # 不把 IO/装配卷进来，避免逼出"直接调私有函数"的点对点测试。
    pure_globs = cfg.get("private_pure_globs") or []
    min_pure_line = float(cfg.get("private_pure_line") or 0)
    min_pure_branch = float(cfg.get("private_pure_branch") or 0)
    pure = scope_totals(files, pure_globs) if pure_globs else {
        "files": 0, "lines": 0, "covered": 0, "branches": 0, "branches_covered": 0}
    pure_line = _pct(pure["covered"], pure["lines"])
    pure_branch = _pct(pure["branches_covered"], pure["branches"])

    bad, pure_bad = [], []
    if api_line < min_api_line:
        bad.append("公共 API 行覆盖 %.1f%% < %.0f%%" % (api_line, min_api_line))
    if api["branches"] and api_branch < min_api_branch:
        bad.append("公共 API 分支覆盖 %.1f%% < %.0f%%" % (api_branch, min_api_branch))
    if int(totals.get("num_branches") or 0) == 0:
        bad.append("没有分支数据：coverage 必须以 --branch 启动")
    if pure_globs and pure["files"] == 0:
        pure_bad.append("私有纯函数层一个文件都没统计到（globs=%s）" % pure_globs)
    if pure["lines"] and pure_line < min_pure_line:
        pure_bad.append("私有纯函数行覆盖 %.1f%% < %.0f%%" % (pure_line, min_pure_line))
    if pure["branches"] and pure_branch < min_pure_branch:
        pure_bad.append("私有纯函数分支覆盖 %.1f%% < %.0f%%" % (pure_branch, min_pure_branch))

    print("公共 API 面：行 %.1f%%（阈值 %.0f%%）· 分支 %.1f%%（阈值 %.0f%%）· 文件 %d 个"
          % (api_line, min_api_line, api_branch, min_api_branch, api["files"]))
    if pure_globs:
        print("私有纯函数层：行 %.1f%%（阈值 %.0f%%）· 分支 %.1f%%（阈值 %.0f%%）· 文件 %d 个"
              % (pure_line, min_pure_line, pure_branch, min_pure_branch, pure["files"]))
    print("整体（仅观察，不作门槛）：行 %.1f%% · 分支 %.1f%%" % (total_line, total_branch))
    if pure_bad:
        gaps = scope_gaps(files, pure_globs)
        print(problem(
            "私有纯函数层覆盖率不足（行 %.1f%% / 分支 %.1f%%，阈值 %.0f%%/%.0f%%）"
            % (pure_line, pure_branch, min_pure_line, min_pure_branch),
            "私有纯函数层承载状态机与业务规则（分单、冻结、幂等、并发闸门），"
            "它们没有对外入口，只能靠模块 API 的用例把分支真的走到；"
            "门槛在这里是为了防止'门面 100%、核心分支裸奔'",
            evidence=pure_bad + ["%s 仍缺 %d 行 / %d 分支" % (rel, ml, mb) for _, rel, ml, mb in gaps],
            do="在模块 API 层补覆盖该分支的用例（正常 / 异常 / 并发 / 中断恢复 / 多节点），"
               "不要写直接调 _pure 的点对点测试；补完 python scripts/run_tests.py --coverage 重跑",
            forbid="把 private_pure_globs 改窄、把阈值调低、pragma: no cover、"
                   "把状态机逻辑挪进忽略目录、用 expect 链路冒充覆盖。"))
        return 1
    if bad:
        gaps = scope_gaps(files, globs)
        print(problem(
            "公共 API 面覆盖率不足（行 %.1f%% / 分支 %.1f%%，阈值各 %.0f%%）"
            % (api_line, api_branch, min_api_line),
            "门禁只给公共 API（模块 __init__ 导出面）设 100% 门槛："
            "它是外部唯一入口，入口判严了内部私有函数就不用重复测。"
            "覆盖不到的地方，说明这条对外行为没人验过",
            evidence=bad + ["%s 仍缺 %d 行 / %d 分支" % (rel, ml, mb) for _, rel, ml, mb in gaps],
            do="给该 API 补公开行为用例（正常 / 异常 / 并发 / 中断恢复 / 多节点），"
               "测的是对外契约，不是私有函数；补完用 python scripts/run_tests.py --coverage 重跑",
            forbid="把 api_globs 改窄、把阈值调低、加 # pragma: no cover、把用例改成直接调私有函数、"
                   "用 expect 链路冒充覆盖。"))
        return 1
    print("覆盖率门禁通过（口径：公共 API 行/分支各 100%）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
