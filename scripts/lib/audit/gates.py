"""门禁与场景矩阵审计。"""
import re
import time
import subprocess
from pathlib import Path

import yaml

C_RE = re.compile(r"concurr|parallel|race|thread|lock|atomic|并发|抢")
F_RE = re.compile(r"fail|error|invalid|reject|malform|corrupt|timeout|bad|deny|forbid|exception|故障|异常|负向")
R_RE = re.compile(r"recover|resume|restart|retry|replay|idem|sweep|takeover|恢复|重启|续跑|接管")


def infer_labels(test_name: str, asserts: str) -> list:
    """从用例名 + 断言文字推断场景标签；显式 scenarios 字段优先（见 scenarios()）。"""
    text = "%s %s" % (test_name or "", asserts or "")
    out = []
    if C_RE.search(text):
        out.append("concurrent")
    if F_RE.search(text):
        out.append("fault")
    if R_RE.search(text):
        out.append("recover")
    return out


def _ci_matrix(root: Path) -> list:
    p = root / ".github/workflows/ci.yml"
    data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    jobs = data.get("jobs") or {}
    rows = []
    for job, cfg in jobs.items():
        matrix = ((cfg.get("strategy") or {}).get("matrix") or {})
        for g in matrix.get("gate") or []:
            if isinstance(g, dict):
                rows.append(str(g.get("script") or ""))
            else:
                rows.append(str(g))
    return rows


def _l0_names(root: Path) -> list:
    p = root / "scripts/lib/layers/l0_static.py"
    names = set(re.findall(r"[a-z_0-9]+\.py", p.read_text(encoding="utf-8")))
    return sorted(names)


def gates(root: Path, run=False, check=False, **_) -> dict:
    ci = sorted(set(_ci_matrix(root)))
    l0 = _l0_names(root)
    missing = [g for g in ci if g not in l0]
    extra = [g for g in l0 if g not in ci]
    lines = ["CI 静态门禁 %d 条；L0 登记 %d 条" % (len(ci), len(l0)),
             "L0 缺 %d 条：%s" % (len(missing), ", ".join(missing) or "-"),
             "L0 多 %d 条：%s" % (len(extra), ", ".join(extra) or "-")]
    violations = ["L0 未登记 CI 门禁: " + g for g in missing]
    timing = []
    if run:
        for g in ci:
            t0 = time.time()
            r = subprocess.run(["python3", str(root / "scripts" / g)], cwd=str(root),
                               capture_output=True, text=True)
            timing.append({"gate": g, "seconds": round(time.time() - t0, 1), "ok": r.returncode == 0})
        timing.sort(key=lambda x: -x["seconds"])
        lines.append("计时（最慢 5 条）：")
        for t in timing[:5]:
            lines.append("  %-28s %5.1fs %s" % (t["gate"], t["seconds"], "ok" if t["ok"] else "FAIL"))
    return {"name": "gates", "lines": lines, "violations": violations,
            "data": {"ci": ci, "l0": l0, "missing": missing, "extra": extra, "timing": timing}}


def _checks(root: Path) -> list:
    p = root / "ai_new/modules/agent_test/data/checks.yaml"
    return (yaml.safe_load(p.read_text(encoding="utf-8")) or {}).get("checks") or []


def _exempt(root: Path) -> dict:
    p = root / "scripts/audit-scenario-exempt.yaml"
    if not p.exists():
        return {}
    return (yaml.safe_load(p.read_text(encoding="utf-8")) or {}).get("demands") or {}


def scenarios(root: Path, check=False, **_) -> dict:
    from .demands import load_demands
    ds = [d["id"] for d in load_demands(root)]
    labels = {d: set() for d in ds}
    explicit = 0
    for c in _checks(root):
        for case in c.get("cases") or []:
            tag = [str(s) for s in (case.get("scenarios") or [])]
            if tag:
                explicit += 1
            else:
                tag = infer_labels(str(case.get("test") or ""), str(case.get("asserts") or ""))
            for d in case.get("demands") or []:
                if d in labels:
                    labels[d] |= set(tag)
    exempt = _exempt(root)
    risky = [d for d in ds if not (labels[d] & {"concurrent", "fault", "recover"}) and d not in exempt]
    have = [d for d in ds if labels[d] & {"concurrent", "fault", "recover"}]
    lines = ["需求 %d；有 C/F/R 标签 %d；仅正常 %d；豁免 %d" % (
        len(ds), len(have), len(risky), len(exempt)),
        "显式 scenarios 标注 case %d 个" % explicit,
        "空白（无并发/故障/恢复标签且未豁免）%d 条：" % len(risky)]
    for d in risky[:15]:
        lines.append("  " + d)
    violations = ["需求缺场景标签: " + d for d in risky]
    return {"name": "scenarios", "lines": lines, "violations": violations,
            "data": {"demands": len(ds), "with_cfr": have, "blank": risky, "exempt": exempt}}
