"""岗位状态机契约不变量：对种子里的每个角色都成立，不是只盯 PM 一条流程。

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


def _must_ids(state):
    return [str(m.get("id")) for m in ((state or {}).get("gate") or {}).get("must") or []
            if isinstance(m, dict) and m.get("id")]


def _tools(state):
    return list((state or {}).get("tools") or [])


def _evidence(state):
    """按 must 声明的证据类型造真实动作与交付件，避免门禁把“只勾清单”当已交。"""
    called, artifacts, commands = [], [], []
    for m in ((state or {}).get("gate") or {}).get("must") or []:
        ev = (m or {}).get("evidence") or {}
        if ev.get("tool") and ev["tool"] not in called:
            called.append(ev["tool"])
        if ev.get("artifact"):
            artifacts.append({"path": "docs/evidence.md",
                              "size": max(int(ev.get("min_bytes") or 40), 64)})
        kind = str(ev.get("command") or "")
        argv = {"branch": ["git", "checkout", "-b", "feat-test"],
                "write": ["sed", "-i", "s/a/b/", "x.py"],
                "commit": ["git", "commit", "-m", "test"]}.get(kind)
        if argv and not any(c["argv"] == argv for c in commands):
            commands.append({"argv": argv, "ok": True})
    return called, artifacts, commands


class EveryRoleMachineTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.seed, cls.contracts = _contracts()

    def test_seed_has_roles_and_contracts(self):
        self.assertGreaterEqual(len(self.contracts), 10)
        self.assertIn("pm", self.contracts)

    def test_every_role_reaches_every_terminal(self):
        """入口到每个终态都要有路：状态机不能有断头或死路。"""
        for rid, c in self.contracts.items():
            by = c["by_id"]
            self.assertIn(c["initial"], by, rid)
            for term in c["terminals"]:
                self.assertIsNotNone(lib._stage_path(by, c["initial"], term),
                                     f"{rid} 无法从入口到达终态 {term}")

    def test_every_next_target_exists(self):
        for rid, c in self.contracts.items():
            for path, st in c["by_id"].items():
                for n in st.get("next") or []:
                    self.assertIn(n, c["by_id"], f"{rid}:{path} -> {n} 目标不存在")
                if not st.get("terminal"):
                    self.assertTrue(st.get("next"), f"{rid}:{path} 非终态却没有出边")

    def test_wrapper_tools_do_not_leak_terminal_actions(self):
        """包装态只拿到 next 首步工具，终态专属工具（ticket_close）不得在外层可见。"""
        for rid, c in self.contracts.items():
            initial = c["by_id"][c["initial"]]
            if _tools(initial):
                continue  # 入口本身就是实态，工具按自身声明裁剪
            first_hop = set()
            for n in initial.get("next") or []:
                first_hop.update(_tools(c["by_id"].get(n)))
            terminal_only = set()
            for path in c["terminals"]:
                terminal_only.update(_tools(c["by_id"].get(path)))
            safe = {"repo_read", "artifact_read", "artifact_write", "knowledge_read",
                    "knowledge_search", "ticket_read_doc", "ticket_note", "todo"}
            leaked = terminal_only - first_hop - safe
            if not leaked:
                continue
            all_tools = [{"name": t} for t in
                         sorted(set().union(*[_tools(s) for s in c["by_id"].values()]))]
            cut = lib.stage_toolsp({"contract": c, "active": [c["initial"]],
                                    "items": all_tools})
            got = {t["name"] for t in cut["items"]}
            self.assertFalse(got & leaked, f"{rid} 包装态泄漏终态工具 {got & leaked}")

    def test_each_edge_enforces_its_target_musts(self):
        """每条边：必交项没交 → checklist_unmet；交齐 → 放行。"""
        for rid, c in self.contracts.items():
            by = c["by_id"]
            for path, st in by.items():
                if st.get("checks"):
                    continue  # 交付件条件要真文件，单独用例覆盖
                if any("verdict=" in str(v) for v in (st.get("when") or {}).values()):
                    continue  # 验收边由 verdict 门禁单独覆盖，避免与 must 判定顺序混淆
                for n in st.get("next") or []:
                    target = by[n]
                    musts = _must_ids(st)  # 离开源状态要交的必交项
                    base = {"contract": c, "prev": path, "active": [path],
                            "nxt": n, "violations": [],
                            "todos": [{"id": "t1", "text": "执行"}]}
                    called, artifacts, cmds = _evidence(st)
                    if musts:
                        bad = lib.stage_transitionp(dict(base, checked=[]))
                        self.assertFalse(bad["ok"], f"{rid}:{path}->{n} 空清单也放行")
                        self.assertEqual(bad["code"], "checklist_unmet")
                    proof = artifacts + ([{"path": "docs/deliver.md", "size": 120}]
                                         if target.get("terminal") else [])
                    ok = lib.stage_transitionp(dict(base, checked=musts,
                                                    called_tools=called,
                                                    artifacts=proof,
                                                    commands=cmds))
                    self.assertTrue(ok["ok"], f"{rid}:{path}->{n} 交齐仍被拒: {ok}")

    def test_wrapper_cannot_jump_to_terminal(self):
        """包装态直跳终态必须拒：只能进首步，不能一步跨完整条流程。"""
        for rid, c in self.contracts.items():
            for term in c["terminals"]:
                if term == c["initial"]:
                    continue
                bad = lib.stage_transitionp({
                    "contract": c, "prev": c["initial"], "active": [c["initial"]],
                    "nxt": term, "violations": [],
                    "checked": _must_ids(c["by_id"][term])})
                self.assertFalse(bad["ok"],
                                 f"{rid} 可从 {c['initial']} 直跳终态 {term}")
                self.assertIn(bad["code"], ("illegal_edge", "checklist_unmet"))

    def test_session_run_wires_contract_into_react(self):
        """契约必须随会话轮传进 react；只挂在 session-run 外面等于没校验。"""
        data = yaml.safe_load(SESSION_RUN.read_text(encoding="utf-8"))
        react_calls = [step for step in data.get("do") or []
                       if (step.get("with") or {}).get("id", {}).get("lit") == "react-run"]
        self.assertEqual(len(react_calls), 1)
        with_ = (react_calls[0].get("with") or {}).get("input") or {}
        for key in ("stage_contract", "stage_active", "stage_prev"):
            self.assertIn(key, with_, f"react.run 未接 {key}")
        cfg = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
        self.assertIn("stage_reject_retries", cfg.get("sessions") or {})

    def test_pm_close_requires_knowledge(self):
        """PM 结单路径必须穿过知识态，缺知识必交项不能到 close。"""
        c = self.contracts["pm"]
        path = lib._stage_path(c["by_id"], "req.intake", "req.close")
        self.assertIsNotNone(path)
        self.assertIn("req.knowledge", path)
        close = c["by_id"]["req.close"]
        # 知识态必交项已交，但结论备注没落盘：仍不能收口
        ok = lib.stage_transitionp({
            "contract": c, "prev": "req.knowledge",
            "active": ["req.knowledge"], "nxt": "req.close",
            "checked": _must_ids(c["by_id"]["req.knowledge"]),
            "called_tools": _evidence(c["by_id"]["req.knowledge"])[0],
            "artifacts": _evidence(c["by_id"]["req.knowledge"])[1]
            + [{"path": "docs/plan.md", "size": 120}],
            "violations": [], "notes": []})
        self.assertFalse(ok["ok"])
        self.assertEqual(ok["code"], "condition_unmet")

    def test_verdict_edges_gate_both_directions(self):
        """验收岔路：只有 accepted 进知识沉淀、只有 rejected 打回重做，缺 verdict 原地拒。

        这两条边是全流程唯一的二岔口，正文写“验收通过”不构成结论（见 _pure.py 迁移边裁决）。
        """
        c = self.contracts["pm"]
        accept = c["by_id"]["req.accept"]
        self.assertEqual(sorted(accept.get("next") or []), ["req.execute", "req.knowledge"])
        musts = _must_ids(accept)
        called, artifacts, commands = _evidence(accept)
        for nxt, want, wrong in (("req.knowledge", "accepted", "rejected"),
                                 ("req.execute", "rejected", "accepted")):
            self.assertEqual(lib._edge_verdict((accept.get("when") or {}).get(nxt)), want,
                             f"req.accept->{nxt} 声明的 verdict 不是 {want}")
            base = {"contract": c, "prev": "req.accept", "active": ["req.accept"],
                    "nxt": nxt, "violations": [], "checked": musts,
                    "called_tools": called, "artifacts": artifacts,
                    "commands": commands}
            absent = lib.stage_transitionp(dict(base))
            self.assertFalse(absent["ok"], f"req.accept->{nxt} 缺 verdict 也放行")
            self.assertEqual(absent["code"], "verdict_unmet")
            self.assertIn("verdict=" + want, absent.get("missing") or [])
            wrong_way = lib.stage_transitionp(dict(base, verdict=wrong))
            self.assertFalse(wrong_way["ok"], f"req.accept->{nxt} verdict={wrong} 也放行")
            self.assertEqual(wrong_way["code"], "verdict_unmet")
            right_way = lib.stage_transitionp(dict(base, verdict=want))
            self.assertTrue(right_way["ok"], f"req.accept->{nxt} verdict={want} 仍被拒: {right_way}")

    def test_every_role_walks_chain_to_terminal(self):
        """整链：从入口逐跳带着真实证据走到终态，每跳过同一套门禁，不只查图可达。

        源态交付件条件由 test_pm_close_requires_knowledge 单点覆盖，这里关掉 conditions，
        专测图、必交项、verdict 与终态硬红线；否则整链要先铺一套真实文件系统，反而盖住主线。
        """
        walked = 0
        for rid, c in self.contracts.items():
            by = c["by_id"]
            for term in c["terminals"]:
                path = lib._stage_path(by, c["initial"], term)
                self.assertIsNotNone(path, f"{rid} 入口到终态 {term} 无路")
                prev = path[0]
                for nxt in path[1:]:
                    st = by[prev]
                    called, artifacts, commands = _evidence(st)
                    if nxt == term:
                        # 终态 artifact_min 硬红线：交付件必须在进终态前真实落盘过。
                        artifacts = artifacts + [{"path": "docs/deliver.md", "size": 200}]
                    base = {"contract": c, "prev": prev, "active": [prev], "nxt": nxt,
                            "violations": [], "checked": _must_ids(st),
                            "todos": [{"id": "t1", "text": "执行", "done": False}],
                            "called_tools": called, "artifacts": artifacts,
                            "commands": commands, "conditions": False}
                    want = lib._edge_verdict((st.get("when") or {}).get(nxt))
                    if want:
                        base["verdict"] = want
                    res = lib.stage_transitionp(base)
                    self.assertTrue(res["ok"],
                                    f"{rid}->{term} 卡在 {prev}->{nxt}: "
                                    f"{res.get('code')} {res.get('missing')} {res.get('violations')}")
                    prev = nxt
                self.assertEqual(prev, term, f"{rid}->{term} 没走到终态就停了")
                # 反向：终态声明了 artifact_min 就必须有真实交付件，清空后不能收口。
                hard = (by[term].get("gate") or {}).get("hard") or []
                if any(str(h.get("kind")) == "artifact_min"
                       for h in hard if isinstance(h, dict)):
                    bare = {k: v for k, v in base.items() if k != "artifacts"}
                    bare["artifacts"] = []
                    res2 = lib.stage_transitionp(bare)
                    self.assertFalse(res2["ok"], f"{rid}->{term} 无交付件也进终态")
                    self.assertEqual(res2["code"], "forbidden_hit")
                walked += 1
        self.assertGreaterEqual(walked, 15, "终态路径数不足以代表全岗位")


if __name__ == "__main__":
    unittest.main()
