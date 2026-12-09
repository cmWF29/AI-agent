"""逐需求异常审计：一次真实装配里，把每条需求自己的入参换成坏值，记录真实异常。

产物写进 data/demand-defects.yaml（status=open），给用例做 skip 依据，也给缺陷清单。
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ai_new/modules/agent_test/private"))

from _scenes_kit import boot, load_cases, make_root, run_chain, stop  # noqa: E402

OUT = ROOT / "ai_new/modules/agent_test/data/demand-defects.yaml"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args(argv)
    cases = load_cases()
    tmp, root = make_root()
    ctx, _loaded = boot(root)
    found = {}
    try:
        for did, case in cases.items():
            c = dict(case, did=did)
            if c.get("mode") == "view":
                payload = {"key": "../../etc/passwd"}
                try:
                    ctx.api.call("demand_engine.view_spec", payload, caller=None)
                except ctx.ApiError:
                    pass
                except Exception as exc:  # noqa: BLE001
                    found[did] = "%s（视图 key 穿越未结构化拒绝）" % type(exc).__name__
                continue
            payload = dict(c.get("payload") or {})
            field = c["fault"]["field"]
            if field:
                payload[field] = c["fault"]["value"]
            payload["__unknown_field__"] = "x" * 2000
            ok, val = run_chain(ctx, c, payload)
            if ok is None:
                found[did] = "%s（注入 input.%s 后代码级异常逃逸）" % (val, field or "空载荷")
    finally:
        stop(ctx)
        tmp.cleanup()
    print("异常审计：%d 条有代码级异常" % len(found))
    for did, why in sorted(found.items()):
        print("  -", did, why)
    if args.write:
        old = (yaml.safe_load(OUT.read_text(encoding="utf-8")) or {}) if OUT.is_file() else {}
        defects = old.get("defects") or {}
        for did, why in found.items():
            entry = defects.get(did) or {}
            entry["all"] = {"why": why, "status": "open"}
            defects[did] = entry
        body = {"generated_by": "scripts/audit_demand_faults.py --write（人工确认后可清）",
                "note": old.get("note") or "登记逐需求场景跑出来的真实缺陷；登记不等于豁免，门禁会打印数量。",
                "defects": defects}
        OUT.write_text(yaml.safe_dump(body, allow_unicode=True, sort_keys=True, width=200),
                       encoding="utf-8")
        print("写入", OUT.name, "缺陷", len(defects))
    return 0


if __name__ == "__main__":
    sys.exit(main())
