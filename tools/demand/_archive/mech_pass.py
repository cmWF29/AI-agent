# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\mech_pass.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：clarify_counts.py；机械适配 sweep 为一次性流程，仅供追溯

"""机械层：把 yaml 里已persist的 answers 适配成 clarify.json，再过澄清门禁取四计数与缺口。

这是格式适配，不新增任何答案内容：answers 是既有落盘答案，门禁判它够不够。
输出 E:\\AI\\batches\\mech-matrix.json / .md。
"""
import json
import os
import re
import subprocess
import sys

import yaml

REPO = r"E:\AI\hive-ai"
DEM = os.path.join(REPO, "ai_new", "modules", "agent_common", "demand_engine", "data", "demands")
OUT = r"E:\AI\spec-out\_mech"
COUNT = re.compile(r"answered=(\d+)\s+partial=(\d+)\s+na=(\d+)\s+unspecified=(\d+)")
FOUR = ("Q.data.encoding", "Q.life.owner", "Q.life.retire", "Q.compat.rename")


PRIOR = [r"E:\AI\spec-out\_fresh2", r"E:\AI\spec-out\_fresh"]


def seed(did, rec):
    """合并两处既有答案：yaml 里 persist 的 answers ∪ 已交付的重答产物（后者覆盖同题）。

    两处都是既有落盘内容，合并只是取并集，不新增任何措辞。
    """
    merged = {}
    answers = rec.get("answers") or {}
    for qid, ans in answers.items():
        if isinstance(ans, dict):
            merged[qid] = {"value": ans.get("value", ""), "verified_by": ans.get("verified_by", "")}
        elif isinstance(ans, str):
            merged[qid] = {"value": ans, "verified_by": ""}
    for d in PRIOR:
        p = os.path.join(d, did + ".clarify.json")
        if os.path.exists(p):
            prior = json.load(open(p, encoding="utf-8"))
            for qid, ans in (prior.get("answers") or {}).items():
                if isinstance(ans, dict) and ans.get("value"):
                    merged[qid] = {"value": ans["value"],
                                   "verified_by": ans.get("verified_by", "")}
    return {"demand": did, "answers": merged, "gaps": []}


def _unused_seed(did, rec):
    answers = rec.get("answers") or {}
    out = {}
    for qid, ans in answers.items():
        if isinstance(ans, dict):
            out[qid] = {"value": ans.get("value", ""), "verified_by": ans.get("verified_by", "")}
        elif isinstance(ans, str):
            out[qid] = {"value": ans, "verified_by": ""}
    return {"demand": did, "answers": out, "gaps": []}


def run(did):
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    p = subprocess.run([sys.executable, "scripts/gate_demand_qa.py", "--clarify",
                        "--only", did, "--clarify-dir", OUT],
                       cwd=REPO, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env)
    text = (p.stdout or "") + (p.stderr or "")
    m = COUNT.search(text)
    gaps = [ln.split()[2] for ln in text.splitlines() if ln.startswith("UNSPEC")]
    errs = [ln for ln in text.splitlines() if ln.startswith("ANCHOR") or ln.startswith("DATA")]
    return (tuple(int(x) for x in m.groups()) if m else None), gaps, errs, p.returncode, text


def main():
    os.makedirs(OUT, exist_ok=True)
    rows = []
    for name in sorted(os.listdir(DEM)):
        if not name.endswith(".yaml"):
            continue
        did = name[:-5]
        rec = yaml.safe_load(open(os.path.join(DEM, name), encoding="utf-8")) or {}
        if rec.get("enabled") is False:
            rows.append({"id": did, "state": "retired"})
            continue
        if did == "platform-contract":
            rows.append({"id": did, "state": "contract"})
            continue
        json.dump(seed(did, rec), open(os.path.join(OUT, did + ".clarify.json"), "w",
                                      encoding="utf-8"), ensure_ascii=False, indent=1)
        counts, gaps, errs, rc, text = run(did)
        if counts is None:
            rows.append({"id": did, "state": "gate-error", "errs": errs[:3],
                         "tail": text[-300:]})
            continue
        a, pa, na, un = counts
        rows.append({"id": did, "state": "measured", "answered": a, "partial": pa,
                     "na": na, "unspecified": un, "gaps": gaps,
                     "four": [g for g in gaps if g in FOUR], "errs": len(errs), "rc": rc})
    json.dump(rows, open(r"E:\AI\batches\mech-matrix.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    measured = [r for r in rows if r["state"] == "measured"]
    tot = lambda k: sum(r[k] for r in measured)
    print("需求总数=%d 退役=%d 契约=%d 已测=%d 门禁异常=%d" % (
        len(rows), len([r for r in rows if r["state"] == "retired"]),
        len([r for r in rows if r["state"] == "contract"]), len(measured),
        len([r for r in rows if r["state"] == "gate-error"])))
    print("四计数合计 answered=%d partial=%d na=%d unspecified=%d" % (
        tot("answered"), tot("partial"), tot("na"), tot("unspecified")))
    print("四类缺口合计=%d（有缺口的条数=%d）" % (
        sum(len(r["four"]) for r in measured),
        len([r for r in measured if r["gaps"]])))
    print("全清（unspecified=0）条数=%d" % len([r for r in measured if r["unspecified"] == 0]))
    bad = [r for r in rows if r["state"] == "gate-error"]
    for r in bad[:5]:
        print("GATE-ERR %s %s" % (r["id"], r.get("errs")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
