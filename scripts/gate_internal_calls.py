#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""跨模块直调棘轮门禁：internal-calls.yaml 的 caller 数 / 目标边数只减不增。

契约（接线方按此调用，勿改）：
  - 无参数；读 ``ai_new/modules/agent_common/api/data/internal-calls.yaml``
    与同目录 ``internal-calls-baseline.yaml``；
  - stdout 打印一行：``callers=<N> edges=<M> baseline=<N0>/<M0>``；
  - 当前计数不超基线 exit 0；超出 exit 1，错误文案走 ``scripts/gate_semantics.py``
    四段式（对象+坏在哪 / 为什么 / 证据 / 怎么做与禁止什么）。

基线是“存量直调技术债”的冻结上限，只允许随台账真实迁移下调，禁止上调凑绿。
"""
from __future__ import annotations

import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from gate_semantics import problem  # noqa: E402

DATA_DIR = ROOT / "ai_new" / "modules" / "agent_common" / "api" / "data"
CURRENT = DATA_DIR / "internal-calls.yaml"
BASELINE = DATA_DIR / "internal-calls-baseline.yaml"


def _counts(path: Path):
    """返回 (callers, edges, calls)；文件缺失/坏 YAML 直接抛错由 main 收口。"""
    if not path.is_file():
        raise FileNotFoundError(str(path))
    rec = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    calls = rec.get("calls") or []
    callers = len(calls)
    edges = sum(len(c.get("targets") or []) for c in calls)
    return callers, edges, calls


def _baseline(path: Path):
    """基线支持顶层 callers/edges，也兼容嵌套 baseline: 段；必须是非负整数。"""
    if not path.is_file():
        raise FileNotFoundError(str(path))
    rec = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    base = rec.get("baseline") if isinstance(rec.get("baseline"), dict) else rec
    n0 = base.get("callers")
    m0 = base.get("edges")
    if not isinstance(n0, int) or not isinstance(m0, int) or n0 < 0 or m0 < 0:
        raise ValueError("baseline.callers/edges 必须是非负整数: %r" % (base,))
    return int(n0), int(m0)


def main(argv=None):
    try:
        n, m, calls = _counts(CURRENT)
        n0, m0 = _baseline(BASELINE)
    except (OSError, yaml.YAMLError, ValueError, FileNotFoundError) as exc:
        print(problem(
            "internal-calls 棘轮台账或基线不可读",
            "棘轮门禁必须同时读到当前台账与基线；缺文件或坏 YAML 时无法判定只减不增，不能空过。",
            evidence=["%s: %s" % (type(exc).__name__, exc)],
            do="检查 ai_new/modules/agent_common/api/data/internal-calls.yaml 与 "
               "internal-calls-baseline.yaml 是否存在且为合法 YAML；基线需含 callers/edges 两个非负整数。",
            forbid="禁止在台账/基线缺失时让门禁 exit 0 空过，也禁止用空基线或硬编码数字替代文件。"))
        return 1

    print("callers=%d edges=%d baseline=%d/%d" % (n, m, n0, m0))

    if n <= n0 and m <= m0:
        return 0

    evidence = ["当前 callers=%d edges=%d；基线 callers=%d edges=%d" % (n, m, n0, m0)]
    for c in calls:
        evidence.append("  - caller=%s targets=%d: %s" % (
            c.get("caller"), len(c.get("targets") or []),
            ", ".join(c.get("targets") or [])))
    print(problem(
        "internal-calls.yaml 跨模块直调超过只减不增基线",
        "internal-calls.yaml 是存量跨模块直调的明账技术债，棘轮要求 caller 数与目标边数只减不增；"
        "超基线意味着新增了未迁回需求编排的直调边。",
        evidence=evidence,
        do="把新增直调迁回需求编排（call/send 经 demand_engine 展开并落 effect）；"
           "或在确属存量时补全该条 reason 与到期迁移项；只有在台账真实减少后，才允许把 "
           "internal-calls-baseline.yaml 的 callers/edges 同步下调到与当前一致，并重跑本门禁。",
        forbid="禁止直接把 internal-calls-baseline.yaml 的 callers/edges 改大来凑绿；"
               "禁止在本门禁里加 caller/路由白名单放行新增直调；"
               "禁止删除 internal-calls.yaml 既有条目的 reason 或删除台账条目来凑数"
               "（真实迁移删条目必须同步下调基线并保留迁移证据）。"))
    return 1


if __name__ == "__main__":
    sys.exit(main())
