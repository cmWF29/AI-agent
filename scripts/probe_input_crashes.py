"""逐个复现"注入坏入参后代码级异常逃逸"的需求，定位到具体模块函数与行号。

用法：python3 scripts/probe_input_crashes.py [需求id ...]
不给 id 就跑 demand-defects.yaml 里所有 all/fault 类缺陷。
"""
from __future__ import annotations

import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "ai_new/modules/agent_test/private"))

import yaml

from _scenes_kit import boot, load_cases, make_root, stop  # noqa: E402

DEFECTS = ROOT / "ai_new/modules/agent_test/data/demand-defects.yaml"


def targets():
    doc = yaml.safe_load(DEFECTS.read_text(encoding="utf-8")) or {}
    out = []
    for did, cols in (doc.get("defects") or {}).items():
        hit = [c for c in cols if c in ("all", "fault")]
        if hit:
            out.append((did, hit[0]))
    return out


def resolve(expr, env):
    if isinstance(expr, dict):
        if "lit" in expr:
            return expr["lit"]
        if "get" in expr:
            cur = env
            for part in str(expr["get"]).split("."):
                cur = cur.get(part) if isinstance(cur, dict) else None
            return cur
        return {k: resolve(v, env) for k, v in expr.items()}
    if isinstance(expr, list):
        return [resolve(i, env) for i in expr]
    return expr


def main(argv):
    cases = load_cases()
    want = argv or [d for d, _ in targets()]
    tmp, root = make_root()
    ctx, _loaded = boot(root)
    try:
        for did in want:
            case = cases[did]
            payload = dict(case.get("payload") or {})
            f = case.get("fault") or {}
            if f.get("field"):
                payload[f["field"]] = f["value"]
            env = {"input": payload}
            steps = case.get("steps") or [{"call": case.get("call"), "with": {}, "as": ""}]
            print("=== %s 注入 %s" % (did, f.get("field")))
            for st in steps:
                args = resolve(st.get("with") or {}, env)
                try:
                    last = ctx.api.call(st.get("call"), args if isinstance(args, dict) else {})
                except Exception as exc:  # noqa: BLE001
                    tb = traceback.extract_tb(exc.__traceback__)
                    frames = [f for f in tb if "/ai_new/" in str(f.filename)]
                    print("  %-28s %s: %s" % (st.get("call"), type(exc).__name__, str(exc)[:90]))
                    for fr in frames[-3:]:
                        print("      %s:%d %s" % (str(fr.filename).split("/ai_new/")[-1], fr.lineno, fr.name))
                    break
                if st.get("as"):
                    env[st["as"]] = last
            else:
                print("  没有崩（跑完）")
    finally:
        stop(ctx)
        tmp.cleanup()


if __name__ == "__main__":
    main(sys.argv[1:])
