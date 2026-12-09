"""每条需求的六场景声明门禁：格子必须齐、证据必须真、na 不许藏债。

判什么：
1. 205 条需求 × 6 个场景，一格都不能少（少一格=这条需求在某个坏路上没人声明过）；
2. `by` / `platform` / `contract` 指向的用例必须真存在（AST 查类与方法），且方法名要落在该场景的语义里
   （`normal` 用例去当多节点证据，直接红）；
3. `na`（设计上不需要）必须给理由，且该需求确实没有执行路径可挂（只读/视图）；
4. `todo` 允许存在，但会打印成债务清单——允许欠账，不允许装作没欠；
5. 底线：normal 必须 by 或 contract，六场景里至少有一个硬证据（by/platform/domain）；
   `by` 只认真实装配/真实进程，桩层断言必须标 `contract`，不许冒充。

为什么这么判：如果只要求"声明了"，把 6 个格子全填 `na` 最省事，门禁就变成摆设。
所以 na 与证据是互斥的：域里/平台上有用例，就不许标 na。

用法：
  python3 scripts/gate_demand_scenes.py            # 判定
  python3 scripts/gate_demand_scenes.py --json     # 机读
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from gen_demand_scenes import (  # noqa: E402
    COLUMNS, COL_LABEL, OUT, READ_ONLY, REF_CONCURRENT, REF_FAULT, REF_NORMAL,
    REF_RESTART, REF_VIEW, REF_CONCURRENT_E2E, REF_RESTART_E2E, build, render, stats_of,
)

DEMANDS = ROOT / "ai_new/modules/agent_common/demand_engine/data/demands"
TESTS = ROOT / "ai_new/modules/agent_test/private"
CHECKS = ROOT / "ai_new/modules/agent_test/data/checks.yaml"
SCENARIOS = ROOT / "ai_new/modules/agent_test/data/scenarios.yaml"

STATES = {"by", "contract", "domain", "platform", "na", "todo"}
EVIDENCE_STATES = {"by", "contract", "domain", "platform"}
# 硬证据：真实装配/真实进程/平台原语。contract 只是桩层契约，不计入硬证据。
HARD_STATES = {"by", "domain", "platform"}
WHY_MIN = 12


def _demands():
    out = {}
    for path in sorted(DEMANDS.glob("*.yaml")):
        text = path.read_text(encoding="utf-8")
        rec = yaml.safe_load(text) or {}
        call = ""
        m = re.search(r"call:\s*([\w.]+)", text)
        if m:
            call = m.group(1)
        out[str(rec.get("id") or path.stem)] = {"call": call, "rec": rec, "text": text}
    return out


class _TestIndex:
    """用例索引：module.Class.method → 是否存在，按需解析，一次运行内缓存。"""

    def __init__(self):
        self._cache = {}

    def _classes(self, module):
        if module in self._cache:
            return self._cache[module]
        path = TESTS / (module + ".py")
        names = set()
        if path.is_file():
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef):
                    for item in node.body:
                        if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                            names.add("%s.%s" % (node.name, item.name))
        self._cache[module] = names
        return names

    def has(self, ref):
        """ref = "module.Class.method"；返回 (ok, reason)。"""
        parts = str(ref or "").split(".")
        if len(parts) != 3:
            return False, "引用格式应为 module.Class.method：%r" % ref
        module, klass, method = parts
        if not (TESTS / (module + ".py")).is_file():
            return False, "用例文件不存在：%s.py" % module
        if "%s.%s" % (klass, method) not in self._classes(module):
            return False, "用例不存在：%s.%s.%s" % (module, klass, method)
        return True, ""


def _scene_registry():
    """每个场景"被登记为证据"的用例白名单。

    通用三条按需求逐条断言，本身就是证据；多节点/弹性则必须先在 checks.yaml 的
    case 上打场景标签——没登记的证据，声明里不许引用。
    """
    from gen_demand_scenes import _qualify
    reg = {"normal": {REF_NORMAL, REF_VIEW}, "fault": {REF_FAULT, REF_VIEW},
           "concurrent": {REF_CONCURRENT, REF_CONCURRENT_E2E, REF_VIEW}, "restart": {REF_RESTART, REF_RESTART_E2E},
           "cloud": set(), "elastic": set()}
    rec = yaml.safe_load(CHECKS.read_text(encoding="utf-8")) or {}
    for check in rec.get("checks") or []:
        module = check.get("module") or ""
        for case in check.get("cases") or []:
            name = case.get("test") or ""
            if not name:
                continue
            ref = _qualify(module, name)
            for tag in {str(x) for x in (case.get("scenarios") or [])}:
                if tag in reg and ref:
                    reg[tag].add(ref)
    return reg


def _by_demand():
    """checks.yaml 里按需求点名的 cloud/elastic 用例：{(demand, col): [ref]}。"""
    rec = yaml.safe_load(CHECKS.read_text(encoding="utf-8")) or {}
    out = {}
    for check in rec.get("checks") or []:
        module = check.get("module") or ""
        for case in check.get("cases") or []:
            name = case.get("test") or ""
            tags = {str(x) for x in (case.get("scenarios") or [])}
            if not name:
                continue
            for demand in case.get("demands") or []:
                for tag in tags & {"cloud", "elastic"}:
                    out.setdefault((str(demand), tag), []).append("%s.%s" % (module, name))
    return out


def _domain_evidence():
    rec = yaml.safe_load(SCENARIOS.read_text(encoding="utf-8")) or {}
    return rec.get("evidence") or {}


def problems():
    if not OUT.exists():
        return ["声明文件不存在：%s" % OUT.relative_to(ROOT)]
    data = yaml.safe_load(OUT.read_text(encoding="utf-8")) or {}
    declared = data.get("demands") or {}
    demands = _demands()
    idx = _TestIndex()
    reg = _scene_registry()
    _BY_DEMAND = _by_demand()
    globals()["_BY_DEMAND"] = _BY_DEMAND
    evidence = _domain_evidence()
    out = []

    missing = sorted(set(demands) - set(declared))
    extra = sorted(set(declared) - set(demands))
    if missing:
        out.append("这些需求没有场景声明（%d 条）：%s" % (len(missing), "、".join(missing[:5])))
    if extra:
        out.append("声明里有多余的需求（%d 条）：%s" % (len(extra), "、".join(extra[:5])))

    for did, rec in sorted(demands.items()):
        cell = declared.get(did) or {}
        scenes = cell.get("scenes") or {}
        absent = [c for c in COLUMNS if c not in scenes]
        if absent:
            out.append("%s 缺场景格子：%s" % (did, "、".join(absent)))
            continue
        extra_cols = [c for c in scenes if c not in COLUMNS]
        if extra_cols:
            out.append("%s 出现未登记的场景名：%s" % (did, "、".join(extra_cols)))
        for col in COLUMNS:
            entry = scenes.get(col) or {}
            state = entry.get("state")
            if state not in STATES:
                out.append("%s/%s 状态非法：%r" % (did, col, state))
                continue
            ref = entry.get("ref") or ""
            why = str(entry.get("why") or "")
            if state in ("by", "platform", "contract"):
                ok, reason = idx.has(ref)
                if not ok:
                    out.append("%s/%s %s" % (did, col, reason))
                    continue
                if ref not in reg[col]:
                    out.append("%s/%s 引用的用例没有为该场景登记证据：%s" % (did, col, ref))
            elif state == "domain":
                dom, _, method = ref.partition(":")
                names = (evidence.get(dom) or {}).get(col) or []
                if method and method not in names:
                    out.append("%s/%s 域证据不存在：%s" % (did, col, ref))
            elif state == "na":
                if len(why) < WHY_MIN:
                    out.append("%s/%s 标 na 但没给理由（≥%d 字）" % (did, col, WHY_MIN))
                call = rec["call"]
                static_only = (rec["rec"].get("callable") is False) and not (rec["rec"].get("do") or [])
                if not (static_only or READ_ONLY.search(call or "")):
                    out.append("%s/%s 有执行路径（%s），不许标 na：确有需要就记 todo 或补用例"
                               % (did, col, call or did))
                if col in ("cloud", "elastic") and _BY_DEMAND.get((did, col)):
                    out.append("%s/%s 已有需求级用例 %s，不许标 na"
                               % (did, col, _BY_DEMAND[(did, col)][0]))
            elif state == "todo":
                if len(why) < WHY_MIN:
                    out.append("%s/%s 标 todo 但没给原因（≥%d 字）" % (did, col, WHY_MIN))

        # 底线：normal 必须 by；至少 3 个场景有真实证据。
        if (scenes.get("normal") or {}).get("state") not in ("by", "contract"):
            out.append("%s 的 normal 必须是 by/contract（不许 na/todo 糊过去）" % did)
        if not any((scenes.get(c) or {}).get("state") in HARD_STATES for c in COLUMNS):
            out.append("%s 六场景里没有任何硬证据（by/platform/domain）" % did)
        n_ev = sum(1 for c in COLUMNS if (scenes.get(c) or {}).get("state") in EVIDENCE_STATES)
        if n_ev < 3:
            out.append("%s 只有 %d 个场景有真实证据（至少 3 个）" % (did, n_ev))

    # 声明文件与当前证据不同步：防止拿旧声明糊弄。
    rows = build()
    if render(rows) != OUT.read_text(encoding="utf-8"):
        out.append("demand-scenes.yaml 与当前证据不一致：跑 gen_demand_scenes.py --write")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    rows = build()
    stats = stats_of(rows)
    debt = [(r["id"], c) for r in rows for c in COLUMNS if r["scenes"][c]["state"] == "todo"]
    bad = problems()
    if args.json:
        print(json.dumps({"stats": stats, "debt": debt[:50], "problems": bad},
                         ensure_ascii=False, indent=2))
        return 1 if bad else 0
    total = len(rows) * len(COLUMNS)
    print("需求 %d 条 / 场景格子 %d 个" % (len(rows), total))
    for col in COLUMNS:
        s = stats[col]
        print("  %-10s by %3d | contract %3d | platform %3d | na %3d | todo %3d"
              % (COL_LABEL[col], s["by"], s["contract"], s["platform"], s["na"], s["todo"]))
    print("债务（需要但还没有用例）：%d 格，覆盖 %d 条需求"
          % (len(debt), len({d for d, _ in debt})))
    if bad:
        print("场景声明门禁未通过（%d 条）：" % len(bad))
        for line in bad[:20]:
            print("  - " + line)
        return 1
    print("每条需求六场景声明齐全，证据可解析")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
