"""从真实测试方法生成场景矩阵：正常 / 异常 / 高并发 / 下电 / 恢复。

口径（只认证据，不认愿望）：
- 一条用例归到哪个域，看它所在文件名（`test_tickets*` → tickets）；
- 一条用例属于哪个场景，看测试方法名 + 断言文字：
    concurrent  并发/竞争/锁/原子/抢
    fault       失败/拒绝/非法/超时/异常路径
    poweroff    进程被杀/中断/半截写/orphan/临时残留/断电
    recover     重启/续跑/自愈/重放/幂等补偿/接管
    normal      以上都不命中（正常路径）
- 一个域的五列必须都有用例：缺哪列就是"这个域在那种情况下没人验过"。

产物 `ai_new/modules/agent_test/data/scenarios.yaml` 是生成物，不手改；
门禁 `gate_scenario_matrix.py` 读它判五列齐全（关键域强制，其余域按基线）。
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
TESTS = ROOT / "ai_new/modules/agent_test/private"
OUT = ROOT / "ai_new/modules/agent_test/data/scenarios.yaml"
BASELINE = ROOT / "scripts/scenario-coverage-baseline.json"

SCENES = ("normal", "fault", "concurrent", "poweroff", "recover")

PATTERNS = {
    "concurrent": re.compile(r"concurr|parallel|race|thread|lock|atomic|contention|争|并发|抢|同时"),
    "fault": re.compile(r"fail|error|invalid|reject|malform|corrupt|timeout|deny|forbid|exception|"
                        r"bad_|refuse|guard|故障|异常|拒绝|非法|超时"),
    "poweroff": re.compile(r"kill|sigkill|sigterm|crash|abort|interrupt|midway|mid_write|partial|"
                           r"orphan|truncat|power|断电|下电|中断|半截|残留|force_exit"),
    "recover": re.compile(r"recover|resume|restart|retry|replay|idem|sweep|takeover|self_heal|"
                          r"resurrect|恢复|重启|续跑|自愈|补偿|重放|接管"),
}
# 域：文件名前缀 → 业务域（多前缀同域时按顺序首个命中）
DOMAINS = [
    ("tickets", ("test_tickets",)),
    ("sessions", ("test_sessions",)),
    ("projects", ("test_projects",)),
    ("artifacts", ("test_artifacts",)),
    ("channel", ("test_channel",)),
    ("knowledge", ("test_knowledge",)),
    ("library", ("test_library",)),
    ("timer", ("test_timer",)),
    ("store", ("test_store",)),
    ("runtime", ("test_core", "test_demands", "test_runtime")),
    ("transport", ("test_transport", "test_shm", "test_api_transport")),
    ("cloud", ("test_cloud",)),
    ("nodes", ("test_nodes",)),
    ("auth", ("test_auth",)),
    ("logs", ("test_logs",)),
    ("secretary", ("test_secretary",)),
    ("exec", ("test_exec",)),
    ("http", ("test_http",)),
    ("health", ("test_health",)),
    ("deploy", ("test_deploy", "test_node_profile")),
]
# 这十个域是"必须五列齐全"的关键域：数据面（写/读/一致性）与控制面（入站/编排）
CRITICAL = ("tickets", "sessions", "projects", "artifacts", "channel", "store", "runtime",
            "transport", "http", "deploy")


def domain_of(name: str) -> str:
    for dom, prefixes in DOMAINS:
        if any(name.startswith(p) for p in prefixes):
            return dom
    return "misc"


def scenes_of(method: str, body: str) -> list:
    text = method + " " + body
    got = [s for s in ("concurrent", "fault", "poweroff", "recover") if PATTERNS[s].search(text)]
    return got or ["normal"]


def collect():
    rows = []
    for path in sorted(TESTS.glob("test_*.py")):
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        src = path.read_text(encoding="utf-8")
        cls = ""
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                cls = node.name
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
                body = ast.get_source_segment(src, node) or ""
                rows.append({"file": path.name, "class": cls, "test": node.name,
                             "domain": domain_of(path.name),
                             "scenarios": scenes_of(node.name, body)})
    return rows


def matrix(rows):
    out = {}
    for r in rows:
        dom = out.setdefault(r["domain"], {s: [] for s in SCENES})
        for s in r["scenarios"]:
            dom[s].append("%s.%s" % (r["class"], r["test"]))
    return out


def render(rows):
    m = matrix(rows)
    body = {"generated_by": "scripts/gen_scenario_cases.py --write",
            "note": "五列都来自真实测试方法；某列为空=该场景在该域没有任何用例，不许手写填数。",
            "counts": {d: {s: len(v[s]) for s in SCENES} for d, v in sorted(m.items())},
            "critical": list(CRITICAL),
            "evidence": {d: {s: sorted(v[s])[:6] for s in SCENES} for d, v in sorted(m.items())}}
    return yaml.safe_dump(body, allow_unicode=True, sort_keys=False, width=200)


def gaps(m):
    out = []
    for d in CRITICAL:
        cols = m.get(d) or {s: [] for s in SCENES}
        miss = [s for s in SCENES if not cols.get(s)]
        if miss:
            out.append({"domain": d, "missing": miss})
    return out


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--write-baseline", action="store_true")
    args = ap.parse_args(argv)
    rows = collect()
    m = matrix(rows)
    found = gaps(m)
    if args.json:
        print(json.dumps({"counts": {d: {s: len(v[s]) for s in SCENES} for d, v in sorted(m.items())},
                          "gaps": found}, ensure_ascii=False, indent=2))
        return 0
    if args.write_baseline:
        BASELINE.write_text(json.dumps({"gaps": found}, ensure_ascii=False, indent=2) + "\n",
                            encoding="utf-8")
        print("场景缺口基线：%d 个域缺列" % len(found))
        return 0
    if args.write:
        OUT.write_text(render(rows), encoding="utf-8")
        print("已生成 %s：%d 个域、%d 条用例" % (OUT.relative_to(ROOT), len(m), len(rows)))
    if args.check and OUT.exists() and OUT.read_text(encoding="utf-8") != render(rows):
        print("scenarios.yaml 与当前测试不一致：先跑 --write 再提交")
        return 1
    thin = [d for d, cols in sorted(m.items())
            if d not in CRITICAL and (not cols.get("normal") or not cols.get("fault"))]
    if thin:
        print("非关键域缺正常/异常（不判红，仅提示）：%s" % "、".join(thin))
    if found:
        print("关键域五列缺口 %d 个：" % len(found))
        for g in found:
            print("  %-10s 缺 %s" % (g["domain"], "、".join(g["missing"])))
    else:
        print("关键域五列齐全")
    return 1 if (args.check and found) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
