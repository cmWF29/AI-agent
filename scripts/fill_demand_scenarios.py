"""把场景标注回填到需求：需求的场景只能来自它所属域的测试证据。

口径：在 `ai_new/modules/agent_test/data/scenarios.yaml` 里，每个域有一份"真实测试
覆盖了哪些场景"的统计；本脚本把需求 `do` 里第一步 call 的模块名映射到域，再把该域
**有证据**的场景列写进需求的 `scenarios` 字段。

写的是证据，不是愿望：域里没有 poweroff 用例，这个域的需求就不会被标 poweroff。

用法：
  python3 scripts/fill_demand_scenarios.py            # 打印报告，不写盘
  python3 scripts/fill_demand_scenarios.py --write     # 回填并写盘
  python3 scripts/fill_demand_scenarios.py --check     # 有需求缺场景标注即退出 1
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEMANDS = ROOT / "ai_new/modules/agent_common/demand_engine/data/demands"
SCENARIOS = ROOT / "ai_new/modules/agent_test/data/scenarios.yaml"
COLS = ("normal", "fault", "concurrent", "poweroff", "recover")

# 需求 call 的首段模块名 → 测试域。没有映射的模块不硬猜，报告里单列出来。
MODULE_DOMAIN = {
    "store": "store", "projects": "projects", "tickets": "tickets", "channel": "channel",
    "artifacts": "artifacts", "transport": "transport", "http": "http", "health": "health",
    "knowledge": "knowledge", "library": "library", "sessions": "sessions", "timer": "timer",
    "exec": "exec", "nodes": "nodes", "secretary": "secretary", "runtime": "runtime",
    "cloud": "cloud", "react": "misc", "prompt": "misc", "codec": "misc", "config": "misc",
    "auth": "misc", "web": "misc", "ops": "misc", "demand_engine": "misc", "api": "misc",
    "host": "deploy", "profile": "deploy", "platform": "deploy", "plat": "deploy",
    "archive": "store", "clock": "runtime", "decompose": "deploy", "sandbox": "exec",
    "tools": "exec", "todos": "sessions", "trace": "misc", "llm": "misc",
    "memory": "misc", "graph": "misc", "net": "transport", "scope": "misc",
}


def _scenario_counts(text):
    """解析 scenarios.yaml 的 counts 段：{域: {列: 数}}。用 yaml 解析，正则容易在缩进上翻车。"""
    import yaml
    data = yaml.safe_load(text) or {}
    counts = data.get("counts") or {}
    return {str(k): {c: int((v or {}).get(c) or 0) for c in COLS}
            for k, v in counts.items() if isinstance(v, dict)}


def _first_call(text):
    """需求的第一步能力：需求可能写成列表或单步，这里取文中第一个 call。"""
    m = re.search(r"call:\s*([\w.]+)", text)
    return m.group(1) if m else ""


def _existing_scenarios(text):
    m = re.search(r"^scenarios:\s*\[([^\]]*)\]", text, re.M)
    if not m:
        return None
    return [x.strip() for x in m.group(1).split(",") if x.strip()]


def _domain_of(call, text):
    """能力需求按模块映射到域；视图/通知类没有能力调用，走 http 域（它们只经 HTTP 暴露）。"""
    mod = call.split(".")[0] if call else ""
    if mod in MODULE_DOMAIN:
        return MODULE_DOMAIN[mod]
    if re.search(r"^callable:\s*false", text, re.M) or not call:
        return "http"
    return ""


def _evidence_cols(counts, domain):
    if not domain:
        return []
    row = counts.get(domain) or {}
    return [c for c in COLS if row.get(c, 0) > 0]


def plan():
    counts = _scenario_counts(SCENARIOS.read_text(encoding="utf-8"))
    rows = []
    for path in sorted(DEMANDS.glob("*.yaml")):
        text = path.read_text(encoding="utf-8")
        call = _first_call(text)
        domain = _domain_of(call, text)
        rows.append({"path": path, "text": text, "call": call, "domain": domain,
                     "declared": _existing_scenarios(text),
                     "evidence": _evidence_cols(counts, domain)})
    return rows


def apply_row(row):
    """把场景列插进需求文本；已有 scenarios 一律保留原样（不覆盖人工判断）。"""
    if row["declared"] is not None or not row["evidence"]:
        return row["text"]
    block = ("scenarios: [%s]   # 证据来源：%s 域真实测试（scripts/gen_scenario_cases.py）\n"
             % (", ".join(row["evidence"]), row["domain"]))
    text = row["text"]
    if re.search(r"^enabled:", text, re.M):
        return re.sub(r"^(enabled:.*\n)", r"\1" + block, text, count=1, flags=re.M)
    return block + text


def main(argv=None):
    ap = argparse.ArgumentParser(description="按域测试证据回填需求场景标注")
    ap.add_argument("--write", action="store_true", help="写回需求文件")
    ap.add_argument("--check", action="store_true", help="有需求缺场景标注即失败")
    args = ap.parse_args(argv)

    rows = plan()
    filled = [r for r in rows if r["declared"] is None and r["evidence"]]
    declared = [r for r in rows if r["declared"] is not None]
    unknown = [r for r in rows if not r["domain"]]
    blind = [r for r in rows if r["domain"] and not r["evidence"]]

    print("需求总数 %d｜已有场景 %d｜可回填 %d｜域未知 %d｜域无证据 %d"
          % (len(rows), len(declared), len(filled), len(unknown), len(blind)))
    for r in unknown[:8]:
        print("  域未知: %s (call=%s)" % (r["path"].name, r["call"]))
    for r in blind[:8]:
        print("  域无证据: %s (域=%s)" % (r["path"].name, r["domain"]))

    if args.write:
        changed = 0
        for r in filled:
            new = apply_row(r)
            if new != r["text"]:
                r["path"].write_text(new, encoding="utf-8")
                changed += 1
        print("已回填 %d 条需求" % changed)
        return 0
    if args.check:
        missing = filled
        if missing:
            print("以下 %d 条需求还没有场景标注（域里有证据却未声明）：" % len(missing))
            for r in missing[:10]:
                print("  " + r["path"].name)
            return 1
        print("需求场景标注齐全")
    return 0


if __name__ == "__main__":
    sys.exit(main())
