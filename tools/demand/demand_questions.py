# -*- coding: utf-8 -*-
"""机械拼输入：打印某条需求的活跃题面 + do 树映射的源码文件清单。

用法：
    python tools/demand/demand_questions.py <id>          # 人读文本
    python tools/demand/demand_questions.py <id> --json  # 机器读
    python tools/demand/demand_questions.py <id> --code  # 人读：本需求函数级作用域（code_scope）
    python tools/demand/demand_questions.py <id> --code --json  # 机器读：新增 scopes/platform 键

不做任何语义判断；题集口径与 scripts/gate_demand_qa.py 完全一致
（applies + layer + followup 最大激活集；followup 前置未答时按激活处理）。
子 Agent 只允许看本脚本输出 + 该条 yaml + 列出的源码，不许看别的需求。

--code 作用域口径（B01-fix 一.1，规则源 PROCESS-RULES.md §2/§3）：
    只打印 code_scope.scopes(rec) 收窄后的函数体区间 file:start-end func，
    同文件其它函数不属本需求；PLATFORM 为框架统一提供的平台级公共机制，不算本条 drift。
"""
import glob
import importlib.util
import io
import json
import os
import sys
from pathlib import Path

import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import code_scope  # noqa: E402
import pairing  # noqa: E402
from _demand_common import default_root, prepare, require_file, selftest_ok  # noqa: E402

ROOT = str(default_root())
DEM = os.path.join(ROOT, "ai_new/modules/agent_common/demand_engine/data/demands")
BANK = os.path.join(ROOT, "docs/demand-question-bank.yaml")
MODS = os.path.join(ROOT, "ai_new/modules")

USAGE = """usage: demand_questions.py <id> [--json] [--code] [--root PATH] [--ai-root PATH] [--selftest]"""


def load_gate(root=ROOT):
    spec = importlib.util.spec_from_file_location(
        "gate_demand_qa", os.path.join(str(root), "scripts", "gate_demand_qa.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def module_dir(cap, root=ROOT):
    head = (cap or "").split(".")[0].strip()
    if not head:
        return None
    mods = os.path.join(str(root), "ai_new", "modules")
    for sub in ("agent", "agent_common"):
        cand = os.path.join(mods, sub, head)
        if os.path.isdir(cand):
            return cand
    for cand in glob.glob(os.path.join(mods, "*", head)):
        if os.path.isdir(cand):
            return cand
    return None


def walk_caps(node, out):
    if isinstance(node, dict):
        for k, v in node.items():
            if k in ("call", "send") and isinstance(v, str):
                out.append(v)
            walk_caps(v, out)
    elif isinstance(node, list):
        for x in node:
            walk_caps(x, out)


def source_files(rec, root=ROOT):
    caps = []
    walk_caps(rec.get("do") or [], caps)
    files, seen = [], set()
    for cap in caps:
        d = module_dir(cap, root)
        if not d or d in seen:
            continue
        seen.add(d)
        init = os.path.join(d, "__init__.py")
        if os.path.isfile(init):
            files.append(init)
        priv = os.path.join(d, "private")
        if os.path.isdir(priv):
            for name in sorted(os.listdir(priv)):
                if name.endswith(".py"):
                    files.append(os.path.join(priv, name))
    return [os.path.relpath(f, root).replace("\\", "/") for f in files]


def _mention_keywords_unused(bank):
    """（保留说明）题库 applies_to: mentions:X 的 X 列表。门禁已改为只看需求正文，
    题单不再预注入这些词，避免把答案可用词误当需求命题。"""
    kws = set()
    for q in bank:
        for pred in q.get("applies_to") or []:
            if pred.startswith("mentions:") and len(pred) > len("mentions:"):
                kws.add(pred.split(":", 1)[1])
    return kws


def active_questions(gate, rec, root=ROOT):
    """活跃题集：与门禁、队列共用 pairing.pairs 的唯一计算。

    返回 (layers, routes, 活跃题, 全部配对行)。每道被排除的题都带理由
    （status / applies / layer / followup），调度、展示、QA 三处因此不可能各说各话。
    """
    bank_path = os.path.join(str(root), "docs", "demand-question-bank.yaml")
    bank = yaml.safe_load(io.open(bank_path, encoding="utf-8").read())["questions"]
    rs = gate.routes(rec.get("do"))
    layers = gate.demand_layers(rec, rs)
    rows = pairing.pairs(rec, bank, gate)
    by_id = {str(q.get("id")): q for q in bank}
    out = [by_id[row["qid"]] for row in rows if row["included"]]
    return layers, rs, out, rows


def selftest(root: Path, ai_root: Path) -> int:
    require_file(root / "scripts" / "gate_demand_qa.py", "门禁脚本")
    require_file(root / "docs" / "demand-question-bank.yaml", "题库")
    gate = load_gate(root)
    for name in ("routes", "applies", "in_layer", "followup_active", "demand_layers", "load_record"):
        assert callable(getattr(gate, name, None)), name
    assert code_scope.selftest(root, ai_root) == 0
    return selftest_ok("demand_questions", "门禁/题库/code_scope 可加载")


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    argv, root, _ai_root = prepare(argv, USAGE, selftest)
    if len(argv) < 1:
        print("usage: demand_questions.py <id> [--json] [--code]")
        return 2
    did = argv[0]
    as_json = "--json" in argv
    with_code = "--code" in argv
    gate = load_gate(root)
    ypath = os.path.join(str(root), "ai_new/modules/agent_common/demand_engine/data/demands", did + ".yaml")
    # 与门禁同一条读路径：先 flatten（what/how 合回 do/expect）再合并 inherit，
    # 否则这里看到的 layers/routes 与门禁的题集口径不一致（题单会少题）。
    rec = gate.load_record(ypath, os.path.dirname(ypath))
    _, missing = gate.merge_inherit(
        yaml.safe_load(io.open(ypath, encoding="utf-8")) or {}, os.path.dirname(ypath))
    if missing:
        print("# 警告：inherit 找不到父需求 %s —— 门禁会按红处理" % ",".join(missing),
              file=sys.stderr)
    layers, rs, qs, pair_rows = active_questions(gate, rec, root)
    files = source_files(rec, root) if with_code else []
    scopes = code_scope.scopes(rec, root) if with_code else []

    if as_json:
        payload = {
            "demand": did,
            "layers": sorted(layers),
            "routes": rs,
            "inputs": pairing.inputs_digest(rec, pairing.load_bank(root), gate),
            "excluded": {r["qid"]: r["exclusion"] for r in pair_rows if not r["included"]},
            "need": [r["qid"] for r in pair_rows if r["included"]],
            "questions": [{
                "id": q["id"],
                "layer": q.get("layer"),
                "ask": q.get("ask"),
                "answer_shape": q.get("answer_shape"),
                "bad": q.get("bad"),
            } for q in qs],
        }
        if with_code:
            # source_files 为旧键，保留以向后兼容；函数级作用域以 scopes 为准。
            payload["source_files"] = files
            payload["scopes"] = scopes
            payload["platform"] = [
                {"name": name, "description": desc} for name, desc in code_scope.PLATFORM
            ]
            payload["scope_rule"] = (
                "只核 scopes 内函数体（file:start-end func）；同文件其它函数不属本需求，"
                "写在里面的代码不能记成本条 drift；platform 为框架统一提供的平台级公共机制，"
                "不算本条 drift，只在平台级需求登记一次。"
            )
        print(json.dumps(payload, ensure_ascii=False, indent=1))
        return 0

    print("# %s  layers=%s  routes=%s" % (did, sorted(layers), rs))
    print("## 活跃题 %d 道（题号/题面/要答成/废答）" % len(qs))
    dropped = [r for r in pair_rows if not r["included"]]
    if dropped:
        print("## 排除 %d 道（每道都有理由，可追溯）" % len(dropped))
        for r in dropped:
            print("  - %s  %s" % (r["qid"], r["exclusion"]))
    for q in qs:
        print("- %s [%s]" % (q["id"], ",".join(q.get("layer") or ["common"])))
        print("  题面: %s" % str(q.get("ask") or "").replace("\n", " "))
        print("  要答成: %s" % str(q.get("answer_shape") or "—").replace("\n", " "))
        print("  废答: %s" % str(q.get("bad") or "—").replace("\n", " "))
    if with_code:
        print("## 本需求作用域（file:start-end func）")
        print("只核这些函数体；同文件其它函数不属本需求，下列区间之外的代码不得记成本条 drift。")
        if scopes:
            print("函数级作用域 %d 个（route → 注册 handler → 同包调用闭包）：" % len(scopes))
            for s in scopes:
                via = s.get("via") or ""
                tail = "  via=%s" % via if via and via != s["route"] else ""
                print("  %s:%s-%s %s  (route=%s)%s" % (
                    s["file"], s["start"], s["end"], s["func"], s["route"], tail))
        else:
            print("  （未解析到函数作用域：请检查 do 树 route 与 register 注册名）")
        print("## 平台级公共机制（框架统一提供，不算本条 drift；只在平台级需求登记一次）")
        for name, desc in code_scope.PLATFORM:
            print("  - %s：%s" % (name, desc))
    return 0


if __name__ == "__main__":
    sys.exit(main())
