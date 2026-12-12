"""同工单同岗位复用：role_spawn 不重复建会话（T-20261128-0003 AC1-AC6）。

判定归 `sessions.reuse_target`（读会话记录，含 idle/spawned），记账归
`tickets.bindrole`；本文件锁纯函数形状与需求接线，真实路由由 test_core 的
idle 复用用例覆盖。
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

def _demand_flat(rec):
    """需求 yaml 的 what/how 两段式合回平面记录：所有读取入口都从这里过。"""
    if not isinstance(rec, dict) or not ("what" in rec or "how" in rec):
        return rec
    cached = globals().get("_DEMAND_SCHEMA_MOD")
    if cached is None:
        import importlib.util as _ilu
        import os as _os
        _d = _os.path.dirname(_os.path.abspath(__file__))
        while _d and not _os.path.isdir(_os.path.join(_d, "ai_new")):
            _n = _os.path.dirname(_d)
            if _n == _d:
                break
            _d = _n
        _p = _os.path.join(_d, "ai_new", "modules", "agent_common",
                           "demand_engine", "private", "_schema.py")
        _spec = _ilu.spec_from_file_location("_demand_schema_flat", _p)
        cached = _ilu.module_from_spec(_spec)
        _spec.loader.exec_module(cached)
        globals()["_DEMAND_SCHEMA_MOD"] = cached
    return cached.flatten(rec)

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))


ROOT = Path(__file__).resolve().parents[4]


def session(sid, role="tester", ticket="T-1", status="idle",
            created=0.0, updated=0.0):
    return {"id": sid, "role": role, "ticket": ticket, "status": status,
            "created": created, "updated": updated}


def rec(*rows):
    return {"id": "T-1", "roles": list(rows), "history": []}


def row(sid, role="tester", status="spawned"):
    return {"session": sid, "role": role, "status": status}


class DemandPathCase(unittest.TestCase):
    """接线：需求树只允许顺序 call；复用判定下沉 sessions.spawn，yaml 不判分支。"""

    def setUp(self):
        import yaml as _yaml
        path = (ROOT / "ai_new/modules/agent_common/demand_engine/data"
                "/demands/ticket-role-spawn.yaml")
        self.rec = _demand_flat(_yaml.safe_load(path.read_text(encoding="utf-8")))

    def test_tree_is_sequential_calls_only(self):
        control = {"when", "each", "until", "wait", "retry", "parallel", "branch"}
        bad = [i for i, st in enumerate(self.rec.get("do") or [])
               if not isinstance(st, dict) or (control & set(st)) or "call" not in st]
        self.assertEqual(bad, [], "需求树出现分支/控制流: %s" % bad)

    def test_one_spawn_call_and_receipt_flows_from_module(self):
        runs = [st for st in self.rec.get("do") or []
                if st.get("call") == "demand_engine.run"]
        ids = [((st.get("with") or {}).get("id") or {}).get("lit") for st in runs]
        self.assertEqual(ids, ["session-spawn"], "复用/新建只能由 sessions.spawn 内部判定")
        # 绑岗已收口为锁内原子更新（store.update + fn），不再是独立 call
        bind = [st for st in self.rec.get("do") or []
                if (st.get("with") or {}).get("fn", {}).get("lit") == "tickets.bindrole"][0]
        args = bind["with"]["args"]
        self.assertEqual(args["session"], {"get": "sp.result.id"})
        self.assertEqual(args["reuse"], {"get": "sp.result.reused"})


if __name__ == "__main__":
    unittest.main()
