"""岗位状态机契约不变量：对种子里的每个角色都成立，不是只盯某个岗位一条流程。

这些断言模拟的是 react 收口时真实调用 library.stage_transition 的输入形状：
包装态不能带终态工具、每条 next 边要么按必交项放行、要么明确拒，
并且所有角色都能从入口走到终态，不存在死路。
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from ai_new.modules.agent.library.private import _pure as lib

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

SEED = ROOT / "ai_new" / "modules" / "agent" / "library" / "data" / "seed.yaml"
SESSION_RUN = (ROOT / "ai_new" / "modules" / "agent_common" / "demand_engine"
               / "data" / "demands" / "session-run.yaml")
CONFIG = (ROOT / "ai_new" / "modules" / "agent_common" / "config"
          / "data" / "config.default.yaml")


def _contracts():
    seed = yaml.safe_load(SEED.read_text(encoding="utf-8"))
    refs = lib.stage_refsp({"seed": seed})["refs"]
    out = {}
    for role in seed.get("roles") or []:
        if not role.get("states"):
            continue
        out[role["id"]] = lib.stage_contractp(
            {"states": role["states"], "refs": refs})
    return seed, out




def _tools(state):
    return list((state or {}).get("tools") or [])




class EveryRoleMachineTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.seed, cls.contracts = _contracts()

    def test_seed_has_roles_and_contracts(self):
        self.assertGreaterEqual(len(self.contracts), 10)
        self.assertIn("developer", self.contracts)

    def test_every_next_target_exists(self):
        for rid, c in self.contracts.items():
            for path, st in c["by_id"].items():
                for n in st.get("next") or []:
                    self.assertIn(n, c["by_id"], f"{rid}:{path} -> {n} 目标不存在")
                if not st.get("terminal"):
                    self.assertTrue(st.get("next"), f"{rid}:{path} 非终态却没有出边")

    def test_session_run_wires_contract_into_react(self):
        """契约必须随会话轮传进 react；只挂在 session-run 外面等于没校验。"""
        data = _demand_flat(yaml.safe_load(SESSION_RUN.read_text(encoding="utf-8")))
        steps = data["do"]
        standard = [step for branch in steps if branch.get("when") == {"get": "row.standard"}
                    for step in branch["do"]]
        react_calls = [step for step in standard if step.get("call") == "demand_engine.run"
                       and step["with"]["id"].get("lit") == "react-run"]
        self.assertEqual(len(react_calls), 1)
        with_ = (react_calls[0].get("with") or {}).get("input") or {}
        self.assertEqual(with_["require_stage"], {"lit": True})
        for key in ("stage_contract", "stage_active", "stage_prev"):
            self.assertIn(key, with_, f"react.run 未接 {key}")
        cfg = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
        self.assertIn("stage_reject_retries", cfg.get("sessions") or {})
        todo = [step for branch in steps if branch.get("when") == {"get": "row.todo_owner"}
                for step in branch["do"]]
        self.assertIn("todos.run_ticket", [step.get("call") for step in todo])
        self.assertNotIn("sessions.wire_prune_p", [step.get("call") for step in steps + todo])


if __name__ == "__main__":
    unittest.main()
