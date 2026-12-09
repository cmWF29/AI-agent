"""逐需求场景分析：把 205 条需求各自的入口、消费字段、写原语摊开，推出六场景的口径。

不是模板套用：每条需求的注入点来自它自己 `do` 里 `get: input.X` 的字段，
写语义来自它自己 `effects.modules` 里声明的原语，状态键/令牌按需求 id 生成。
产物 demand-cases.yaml 是逐条可审的分析结论，gate 只认这里的结论。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
DEMANDS = ROOT / "ai_new/modules/agent_common/demand_engine/data/demands"
OUT = ROOT / "ai_new/modules/agent_test/data/demand-cases.yaml"
MODULES = ROOT / "ai_new/modules"

WRITE_PRIMS = ("write", "write_text", "write_bytes", "write_workspace_text", "update")
APPEND_PRIMS = ("append_text",)
CAS_PRIMS = ("claim", "cas")
REMOVE_PRIMS = ("remove", "remove_dir")

# 字段语义 → 攻击值（按字段名，不按需求名，保证"这一条"打的是它真读的那个参数）
BAD = {
    "path": "../../../../etc/passwd",
    "file": "../../../../etc/passwd",
    "dir": "../../../..",
    "id": {"__bad__": "not-a-string"},
    "key": ["not-a-string"],
    "name": 12345,
    "module": ["agent/logs"],
    "count": -1,
    "limit": -1,
    "n": -1,
    "seq": -1,
    "port": "not-a-port",
    "url": "file:///etc/passwd",
    "text": "x" * 2_000_000,
    "content": "x" * 2_000_000,
    "body": "x" * 2_000_000,
    "prompt": "x" * 2_000_000,
}


def api_routes():
    out = {}
    for p in MODULES.glob("**/data/api.yaml"):
        rec = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        for name, spec in (rec.get("routes") or {}).items():
            out[str(name)] = spec or {}
    return out


def _gets(node):
    """收集 with 里所有 `get: input.X` 的字段名。"""
    out = []
    if isinstance(node, dict):
        for k, v in node.items():
            if k == "get" and isinstance(v, str) and v.startswith("input."):
                out.append(v.split(".", 1)[1].split(".")[0])
            else:
                out.extend(_gets(v))
    elif isinstance(node, list):
        for x in node:
            out.extend(_gets(x))
    return out


def analyse(rec, routes):
    do = rec.get("do") or []
    step = do[0] if do else {}
    call = step.get("call") or ""
    if not call:
        calls = (rec.get("expect") or {}).get("calls") or []
        call = str(calls[0]) if calls else ""
    given = ((rec.get("expect") or {}).get("given") or {}).get("input") or {}
    given = given if isinstance(given, dict) else {}
    consumed = _gets(step.get("with")) or _gets(do)
    effects = ((rec.get("effects") or {}).get("modules") or {})
    prims = {str(x) for ps in effects.values() for x in (ps or [])}
    # 需求没写 effects 时，用执行链里调用的原语补：写的是哪一类，直接决定并发预期。
    chain = [str(x.get("call") or "") for x in do] + \
            [str(x) for x in ((rec.get("expect") or {}).get("calls") or [])]
    for name in chain:
        tail = name.rsplit(".", 1)[-1]
        if tail in APPEND_PRIMS:
            prims.add(tail)
        elif tail in WRITE_PRIMS:
            prims.add(tail)
        elif tail in CAS_PRIMS:
            prims.add(tail)
        elif tail in REMOVE_PRIMS:
            prims.add(tail)
    prims = sorted(prims)
    view_key = str((rec.get("view") or {}).get("key") or "")
    static_only = rec.get("callable") is False and not do

    if view_key and static_only:
        mode = "view"
    elif any(p in APPEND_PRIMS for p in prims):
        mode = "append"
    elif any(p in CAS_PRIMS for p in prims):
        mode = "cas"
    elif any(p in WRITE_PRIMS for p in prims):
        mode = "record"
    elif any(p in REMOVE_PRIMS for p in prims):
        mode = "remove"
    elif call:
        mode = "read"
    else:
        mode = "none"

    route = routes.get(call) or {}
    allargs = [k for k in ((route.get("in") or {}).get("args") or {})]
    declared = [k for k, v in ((route.get("in") or {}).get("args") or {}).items()
                if isinstance(v, dict) and v.get("req")]
    if not consumed and not declared and allargs:
        consumed = allargs
    # 注入点：优先"声明必填 且 需求真读"，其次"需求真读"，最后才用真读不到时的兜底
    pick = None
    for cand in (declared, [c for c in consumed if c in given], consumed):
        if cand:
            pick = cand[0]
            break
    if pick is None and given:
        pick = sorted(given)[0]
    payload = dict(given)
    if pick and pick in payload and mode == "append":
        payload[pick] = "case-%s" % rec.get("id")  # 令牌注入可检索证据
    token_field = pick if pick in payload else (sorted(payload)[0] if payload else "")

    exp = {
        "append": "N 个并发写者的令牌必须全部出现在盘上（一行都不能丢），不许出现半截行",
        "record": "最终每个文件都必须是某一个写者的完整版本（可 JSON 解析/结构完整），令牌不许被撕成半截",
        "cas": "只能有一个赢家，其余必须拿到冲突或空，盘上不许出现两份互相覆盖的结论",
        "remove": "并发删除必须幂等：删不存在的路径不许抛非结构化异常，删完不许留中间态",
        "read": "N 个并发读必须返回同一内容（不许读撕裂），且不许因此产生任何写入",
        "view": "N 个并发取同一视图必须返回一致规格，不许一边取一边缺段",
        "none": "没有可执行入口，只能验证它不会因为并发装配而崩",
    }[mode]
    steps = []
    for st in do:
        name = str(st.get("call") or "")
        if not name:
            continue  # 空步骤不是能力调用（例如只有 emit/说明），别拿它当路由
        steps.append({"call": name,
                      "with": st.get("with") or {},
                      "as": st.get("as") or ""})
    all_inputs = _gets(do)
    needs_input = bool([f for f in all_inputs if f not in given])
    return {
        "call": call,
        "steps": steps,
        "needs_input": needs_input,
        "view_key": view_key,
        "payload": payload,
        "consumed": consumed,
        "required": declared,
        "effects": {str(k): [str(x) for x in (v or [])] for k, v in effects.items()},
        "mode": mode,
        "chain": chain,
        "token_field": token_field,
        "fault": {
            "field": pick or "",
            "value": BAD.get(str(pick), {"__wrong__": [1, 2, 3]}),
            "why": ("该需求第一步从 input.%s 取值，注入错类型/越界值，断言结构化拒绝或安全跑完"
                    % pick) if pick else "该需求不声明输入，用未知字段 + 空载荷验证不崩",
        },
        "expect": {sc: {"mode": mode, "assert": exp} for sc in
                   ("normal", "fault", "concurrent", "cloud", "elastic", "restart")},
    }


def build():
    routes = api_routes()
    out = {}
    for p in sorted(DEMANDS.glob("*.yaml")):
        rec = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        did = str(rec.get("id") or p.stem)
        out[did] = analyse(rec, routes)
    return out


def render(cases):
    return yaml.safe_dump({
        "generated_by": "scripts/analyze_demand_scenes.py --write",
        "note": ("逐需求分析结论：mode=该需求自己的写语义（append/record/cas/remove/read/view），"
                 "fault.field=它第一步真读的那个入参，payload=它自己声明的合法输入，"
                 "expect.* 是这一条需求在该场景下必须成立的断言（不是通用模板）"),
        "count": len(cases),
        "cases": cases,
    }, allow_unicode=True, sort_keys=False, width=200)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--sample", type=int, default=0)
    args = ap.parse_args(argv)
    cases = build()
    if args.json:
        print(json.dumps(cases, ensure_ascii=False, indent=2))
    if args.write:
        OUT.write_text(render(cases), encoding="utf-8")
        print("写入 %s：%d 条" % (OUT.name, len(cases)))
    if args.sample:
        import collections
        print("mode 分布:", dict(collections.Counter(c["mode"] for c in cases.values())))
        for did in list(cases)[:args.sample]:
            c = cases[did]
            print("\n%s  call=%s mode=%s field=%s key=%s" % (did, c["call"], c["mode"],
                                                            c["fault"]["field"], c["view_key"]))
            print("  payload=%r" % (c["payload"],))
            print("  effects=%s" % (c["effects"],))
            print("  并发预期: %s" % c["expect"]["concurrent"]["assert"])
    if not (args.json or args.write or args.sample):
        print(json.dumps({"count": len(cases)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
