# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\inherit_selftest.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：gate_selftest.py；inherit 专项自测仅供追溯

"""验证 inherit 机制：继承来的 what 能支撑答案，锚点落在父需求 yaml 上也解析得通。

这是 D7 的最小自测（正常 / 参数缺失 / 循环继承三种），跑完应打印 OK。
"""
import io
import json
import os
import subprocess
import sys
import tempfile

REPO = r"E:\AI\hive-ai"
sys.path.insert(0, os.path.join(REPO, "scripts"))
import gate_demand_qa as g  # noqa: E402

PARENT = "platform-contract"


def _rec(did, extra_lines=""):
    p = os.path.join(g.DEM, did + ".yaml")
    rec = g.yaml.safe_load(io.open(p, encoding="utf-8").read()) or {}
    return g.SCHEMA.flatten(rec)


def case_merge_visible():
    rec, missing = g.merge_inherit(_rec("cloud-status"), g.DEM)
    assert missing == [], missing
    body = g.demand_body_text(rec)
    for token in ("UTF-8", "ISO8601", "模块负责人", "退役条件", "兼容期"):
        assert token in body, "合并视图缺 %s" % token
    return "merge visible"


def case_anchor_on_parent():
    anchor = ("state:ai_new/modules/agent_common/demand_engine/data/demands/"
              "%s.yaml::文本编码统一 UTF-8 无 BOM" % PARENT)
    rec, _ = g.merge_inherit(_rec("cloud-status"), g.DEM)
    why = g.resolve_anchor(anchor, rec)
    assert why is None, why
    return "anchor on parent"


def case_missing_parent_fails_closed():
    rec = dict(_rec("cloud-status"))
    rec["inherit"] = ["no-such-contract"]
    _, missing = g.merge_inherit(rec, g.DEM)
    assert missing == ["no-such-contract"], missing
    return "missing -> red"


def case_cycle_detected():
    rec = dict(_rec(PARENT))
    rec["inherit"] = [PARENT]
    _, missing = g.merge_inherit(rec, g.DEM)
    assert any("循环继承" in m for m in missing), missing
    return "cycle -> red"


def case_gate_counts_answered():
    """真正跑一次门禁：只答一题，看它计成 answered 而不是 unspecified。"""
    tmp = tempfile.mkdtemp()
    payload = {"demand": "cloud-status", "answers": {
        "Q.data.encoding": {
            "value": "UTF-8 无 BOM / LF / 时间 UTC+8 ISO8601",
            "verified_by": ("state:ai_new/modules/agent_common/demand_engine/data/demands/"
                            "platform-contract.yaml::时间统一 UTC+8 的 ISO8601 字符串"),
        }}}
    name = os.path.join(tmp, "cloud-status.clarify.json")
    io.open(name, "w", encoding="utf-8").write(json.dumps(payload, ensure_ascii=False))
    out = subprocess.run([sys.executable, "scripts/gate_demand_qa.py", "--clarify",
                          "--only", "cloud-status", "--clarify-dir", tmp],
                         cwd=REPO, capture_output=True, text=True, encoding="utf-8")
    text = (out.stdout or "") + (out.stderr or "")
    assert "answered=1" in text, text[:400]
    assert "无锚 0 例" in text, text[:400]
    return "gate counts answered=1"


def main():
    ok = []
    for fn in (case_merge_visible, case_anchor_on_parent, case_missing_parent_fails_closed,
               case_cycle_detected, case_gate_counts_answered):
        try:
            ok.append(fn())
            print("OK   %s" % fn.__name__)
        except AssertionError as exc:
            print("FAIL %s: %s" % (fn.__name__, exc))
            return 1
    print("INHERIT SELFTEST PASS (%d/%d)" % (len(ok), 5))
    return 0


if __name__ == "__main__":
    sys.exit(main())
