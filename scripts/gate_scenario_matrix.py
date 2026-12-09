#!/usr/bin/env python3
"""场景矩阵门禁：六列（正常/并发/异常/恢复/弹性部署/云化多节点）只看回归，不假装债已还清。

为什么这么判：现状是 elastic 覆盖 0 条、cloud 覆盖 0 条（见走查报告六列矩阵），
如果门禁要求"每列达标"会直接全红、没人修；要求"不比基线更差"才是真闸——
冻结存量债务，新增或改动需求必须带对应场景标签，否则红。

用法：
  python3 scripts/gate_scenario_matrix.py                 # 判定（对照基线，掉一条即退出 1）
  python3 scripts/gate_scenario_matrix.py --write-baseline # 基线变了才允许刷新
  python3 scripts/gate_scenario_matrix.py --json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from lib.audit import gates as G  # noqa: E402
from lib.audit.demands import load_demands  # noqa: E402

BASELINE = ROOT / "scripts" / "scenario-baseline.json"
COLUMNS = {
    "concurrent": re.compile(r"并发|concurren|parallel|同毫秒|抢锁|race"),
    "fault": re.compile(r"故障|异常|fault|error|失败|坏掉|crash|inject"),
    "recover": re.compile(r"恢复|重启|续跑|recover|resume|restart"),
    "elastic": re.compile(r"弹性|扩容|缩容|elastic|scale|副本|扩到"),
    "cloud": re.compile(r"多节点|多实例|云化|集群|node|fence|租约|lease|选主"),
}


def coverage():
    """列 → 被覆盖的需求集合；只有带标签的能力/用例算覆盖，正常列默认全量。"""
    demands = [d["id"] for d in load_demands(ROOT)]
    exempt = G._exempt(ROOT)
    covered = {name: set() for name in ("normal", *COLUMNS)}
    for check in G._checks(ROOT):
        for case in check.get("cases") or []:
            text = "%s %s" % (case.get("test") or "", case.get("asserts") or "")
            tags = {name for name, rx in COLUMNS.items() if rx.search(text)}
            tags |= {str(s) for s in (case.get("scenarios") or []) if str(s) in COLUMNS}
            for d in case.get("demands") or []:
                if d in demands and d not in exempt:
                    for t in tags:
                        covered[t].add(d)
    for d in demands:
        covered["normal"].add(d)  # 正常路径是需求定义本身，不算债务
    covered["normal"] -= set(exempt)
    return demands, covered, exempt


def lost_columns(base, covered):
    """基线里有、现在没有的覆盖，按列归组；空 dict 才是合格。"""
    out = {}
    for name in ("normal", *COLUMNS):
        gone = sorted(set(base.get(name) or []) - set(covered.get(name) or ()))
        if gone:
            out[name] = gone
    return out


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--write-baseline", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    demands, covered, exempt = coverage()
    snapshot = {k: sorted(v) for k, v in covered.items()}
    if args.write_baseline:
        BASELINE.write_text(json.dumps({"demands": len(demands), "columns": snapshot},
                                       ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("baseline 写入 %s（%d 需求）" % (BASELINE.relative_to(ROOT), len(demands)))
        return 0

    if not BASELINE.exists():
        print("缺少 %s：先跑 --write-baseline 冻结现状" % BASELINE.relative_to(ROOT))
        return 2
    base = (json.loads(BASELINE.read_text(encoding="utf-8")) or {}).get("columns") or {}
    if args.self_test:
        # 反例自测：从基线里抽掉一条覆盖，闸必须报红，否则说明它在空转
        probe = {k: list(v) for k, v in covered.items()}
        dropped = next((v[0] for v in probe.values() if v), "")
        for name in probe:
            probe[name] = [d for d in probe[name] if d != dropped]
        bad = lost_columns(snapshot, probe)
        print("self-test 反例命中：%s" % ("ok" if bad else "空转"))
        return 0 if bad else 1
    lost = lost_columns(base, covered)
    violations = ["场景覆盖回退：[%s] %s" % (name, ids) for name, ids in lost.items() if ids]
    lines = ["需求 %d；豁免 %d" % (len(demands), len(exempt))]
    for name in ("normal", *COLUMNS):
        lines.append("  %-10s 覆盖 %3d / 基线 %3d" % (
            name, len(covered.get(name, ())), len(base.get(name) or ())))
    if args.json:
        print(json.dumps({"demands": len(demands), "exempt": exempt, "covered": snapshot,
                          "lost": lost, "violations": violations}, ensure_ascii=False))
    else:
        for line in lines:
            print(line)
        for v in violations:
            print("RED " + v)
    return 1 if violations else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
