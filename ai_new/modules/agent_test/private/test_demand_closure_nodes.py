# -*- coding: utf-8 -*-
"""nodes 簇需求闭合测试（nodes-* / node-*，共 16 条）。

写法对齐 test_demand_closure_platform.py：
- 行为用例直接调用 ai_new.modules.agent.nodes.private._pure 真实纯函数，覆盖
  正常 / 异常 / 并发（租约与 fencing）/ 中断重启（过期清扫+重领）/ 多节点（故障切换）；
- ClosureMetaTest 逐条跑 gate_demand_qa.evaluate_demand，断言活跃题单全部闭合。
本文件的行为用例函数名被对应需求 yaml 的 verified_by=test:... 锚点引用。
"""
from __future__ import annotations

import io
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
for _p in (str(ROOT), str(ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import yaml  # noqa: E402
import gate_demand_qa as g  # noqa: E402
from ai_new.modules.agent.nodes.private import _pure as nodes_pure  # noqa: E402

DEMAND_DIR = ROOT / "ai_new/modules/agent_common/demand_engine/data/demands"
BANK = yaml.safe_load(io.open(g.BANK, encoding="utf-8").read())["questions"]
NODES_IDS = [
    "node-bind", "node-configure", "nodes-acquire", "nodes-backups", "nodes-entry",
    "nodes-fence-check", "nodes-heartbeat", "nodes-list", "nodes-migrations",
    "nodes-project-node", "nodes-push-register", "nodes-reassign", "nodes-register",
    "nodes-release", "nodes-renew", "nodes-role",
]


def _reg(state, nid, now, endpoint="http://10.0.0.1:8080", **kw):
    node = {"id": nid, "endpoint": endpoint, "role": "executor",
            "capacity": {"slots": 10}, "lease_ttl": 30}
    node.update(kw)
    return nodes_pure.register(state, node, now)


class NodesBehaviorTest(unittest.TestCase):
    """nodes 真实纯函数行为：正常/异常/并发/重启/多节点。"""

    def test_nodes_register_normal(self):
        st = nodes_pure.empty_state()
        r = _reg(st, "n1", 100.0)
        self.assertTrue(r["ok"])
        self.assertEqual(r["node"]["id"], "n1")
        self.assertEqual(r["node"]["status"], "alive")
        self.assertEqual(r["node"]["lease_ttl"], 30.0)

    def test_nodes_register_duplicate_idempotent(self):
        st = nodes_pure.empty_state()
        _reg(st, "n1", 100.0, endpoint="http://a:1")
        r2 = _reg(st, "n1", 110.0, endpoint="http://b:2")
        self.assertTrue(r2["ok"])
        self.assertEqual(r2["node"]["registered_at"], 100.0)
        self.assertEqual(r2["node"]["last_seen"], 110.0)
        self.assertEqual(r2["node"]["endpoint"], "http://b:2")
        self.assertEqual(len(st["nodes"]), 1)

    def test_nodes_heartbeat_lease(self):
        st = nodes_pure.empty_state()
        self.assertFalse(nodes_pure.heartbeat(st, "ghost", {"running": 1}, 100.0)["ok"])
        _reg(st, "n1", 100.0)
        r = nodes_pure.heartbeat(st, "n1", {"running": 3}, 105.0)
        self.assertTrue(r["ok"])
        self.assertEqual(r["node"]["load"]["running"], 3)
        self.assertEqual(r["node"]["last_seen"], 105.0)

    def test_nodes_acquire_epoch_fence(self):
        st = nodes_pure.empty_state()
        _reg(st, "n1", 100.0)
        _reg(st, "n2", 100.0, endpoint="http://10.0.0.2:8080")
        a1 = nodes_pure.acquire(st, "proj", "n1", 100.0)
        self.assertTrue(a1["ok"])
        self.assertEqual(a1["lease"]["epoch"], 1)
        # 并发：第二台节点在租约有效期内申领被拒，防双跑
        a2 = nodes_pure.acquire(st, "proj", "n2", 101.0)
        self.assertFalse(a2["ok"])
        self.assertEqual(a2["code"], "lease_held")
        # 同节点重复申领续租，epoch 不变
        a1b = nodes_pure.acquire(st, "proj", "n1", 102.0)
        self.assertTrue(a1b["ok"])
        self.assertTrue(a1b["reused"])
        self.assertEqual(a1b["lease"]["epoch"], 1)
        # fencing：正确 token+epoch 通过
        fc = nodes_pure.fence_check(st, "proj", a1["lease"]["token"], 1, now=103.0)
        self.assertTrue(fc["ok"])

    def test_nodes_renew_release(self):
        st = nodes_pure.empty_state()
        _reg(st, "n1", 100.0)
        a = nodes_pure.acquire(st, "proj", "n1", 100.0)
        tok = a["lease"]["token"]
        rn = nodes_pure.renew(st, "proj", tok, 105.0, ttl=60)
        self.assertTrue(rn["ok"])
        self.assertGreaterEqual(rn["lease"]["expires_at"], 160.0)
        # 错误 token 不能释放别人的租约
        bad = nodes_pure.release(st, "proj", "wrong-token", 106.0)
        self.assertFalse(bad["ok"])
        self.assertEqual(bad["code"], "token_mismatch")
        ok = nodes_pure.release(st, "proj", tok, 106.0)
        self.assertTrue(ok["ok"])
        self.assertEqual(ok["lease"]["state"], nodes_pure.LEASE_RELEASED)

    def test_nodes_fence_check_stale_epoch(self):
        st = nodes_pure.empty_state()
        _reg(st, "n1", 100.0)
        a1 = nodes_pure.acquire(st, "proj", "n1", 100.0)
        nodes_pure.release(st, "proj", a1["lease"]["token"], 101.0)
        a2 = nodes_pure.acquire(st, "proj", "n1", 102.0)
        self.assertEqual(a2["lease"]["epoch"], 2)
        # 旧 epoch 配当前 token 仍被 fencing 拒写（脑裂残余窗口）
        stale = nodes_pure.fence_check(st, "proj", a2["lease"]["token"], 1, now=103.0)
        self.assertFalse(stale["ok"])
        self.assertEqual(stale["code"], "stale_epoch")
        good = nodes_pure.fence_check(st, "proj", a2["lease"]["token"], 2, now=103.0)
        self.assertTrue(good["ok"])

    def test_nodes_crash_lease_expiry_reacquire(self):
        st = nodes_pure.empty_state()
        _reg(st, "n1", 100.0, lease_ttl=10)
        a = nodes_pure.acquire(st, "proj", "n1", 100.0, ttl=10)
        self.assertEqual(a["lease"]["epoch"], 1)
        # 中断重启：超过 TTL 后清扫判失联并释放租约
        sw = nodes_pure.sweep_expired(st, 200.0)
        self.assertIn("n1", sw["expired"])
        self.assertIn("proj", sw["released"])
        # 重新申领 epoch 单调 +1，签发新 token
        _reg(st, "n1", 200.0, lease_ttl=30)
        a2 = nodes_pure.acquire(st, "proj", "n1", 200.0)
        self.assertTrue(a2["ok"])
        self.assertEqual(a2["lease"]["epoch"], 2)
        self.assertNotEqual(a2["lease"]["token"], a["lease"]["token"])

    def test_nodes_reassign_failover(self):
        st = nodes_pure.empty_state()
        _reg(st, "n1", 100.0)
        a = nodes_pure.acquire(st, "proj", "n1", 100.0)
        # 旧节点失联、租约过期释放
        nodes_pure.sweep_expired(st, 200.0)
        # 新节点在故障后注册，保持 alive
        _reg(st, "n2", 200.0, endpoint="http://10.0.0.2:8080")
        r = nodes_pure.reassign(st, "proj", 200.0, candidate="n2", reason="node_lost")
        self.assertTrue(r["ok"], msg=str(r))
        self.assertEqual(r["lease"]["node"], "n2")
        self.assertEqual(r["lease"]["epoch"], a["lease"]["epoch"] + 1)
        self.assertEqual(r["migration"]["state"], nodes_pure.MIG_DONE)
        self.assertEqual(r["migration"]["from_node"], "n1")

    def test_nodes_push_register_token(self):
        self.assertTrue(nodes_pure.token_matches("secret", "secret"))
        self.assertFalse(nodes_pure.token_matches("secret", "other"))
        masked = nodes_pure.mask_endpoint("http://10.0.0.1:8080")
        self.assertNotIn("10.0.0.1", masked)
        st = nodes_pure.empty_state()
        r1 = _reg(st, "n1", 100.0)
        r2 = _reg(st, "n1", 100.0, endpoint="http://10.0.0.1:9090")
        self.assertTrue(r1["ok"] and r2["ok"])
        self.assertEqual(len(st["nodes"]), 1)

    def test_nodes_overview_status(self):
        st = nodes_pure.empty_state()
        _reg(st, "n1", 100.0)
        nodes_pure.acquire(st, "proj", "n1", 100.0)
        view = nodes_pure.status_view(st, 100.0)
        self.assertIn("nodes", view)
        self.assertIn("assignments", view)
        self.assertIn("backups", view)
        row = view["nodes"][0]
        self.assertNotIn("endpoint", row)  # 只读视图不下发真实内网地址
        self.assertIn("endpoint_masked", row)
        self.assertEqual(row["lease_count"], 1)

    def test_nodes_backups_migrations(self):
        st = nodes_pure.empty_state()
        nodes_pure.record_backup(st, "proj", {"created_at": 100.0, "state": "verified"})
        bv = nodes_pure.backups_view(st)
        self.assertEqual(bv[0]["last_backup_at"], 100.0)
        self.assertEqual(bv[0]["backup_state"], "verified")
        nodes_pure.record_migration(st, {"project": "proj", "from_node": "n1",
                                         "to_node": "n2", "migrated_at": 101.0,
                                         "state": nodes_pure.MIG_DONE})
        mv = nodes_pure.migrations_view(st)
        self.assertEqual(mv[0]["to_node"], "n2")

    def test_nodes_project_node(self):
        st = nodes_pure.empty_state()
        self.assertIsNone(nodes_pure.project_node(st, "proj"))
        _reg(st, "n1", 100.0)
        nodes_pure.acquire(st, "proj", "n1", 100.0)
        pn = nodes_pure.project_node(st, "proj")
        self.assertEqual(pn["node"], "n1")
        self.assertEqual(pn["state"], nodes_pure.LEASE_HELD)

    def test_nodes_pick_node_policy(self):
        st = nodes_pure.empty_state()
        _reg(st, "n1", 100.0, capacity={"slots": 10})
        _reg(st, "n2", 100.0, endpoint="http://10.0.0.2:8080", capacity={"slots": 2})
        pick = nodes_pure.pick_node(st, "proj", 100.0)
        self.assertTrue(pick["ok"])
        self.assertEqual(pick["node"], "n1")  # 容量余量更大者胜出


class NodesClosureMetaTest(unittest.TestCase):
    """逐条跑门禁评估器，断言 16 条 nodes 需求活跃题单全部闭合。"""

    def test_all_nodes_demands_close_under_gate(self):
        for did in NODES_IDS:
            with self.subTest(demand=did):
                rec = g.load_record(str(DEMAND_DIR / (did + ".yaml")))
                ev = g.evaluate_demand(rec, BANK)
                self.assertEqual(ev["unspecified"], [], msg="%s 仍有未答: %s" % (did, ev["unspecified"]))
                self.assertEqual(ev["partial"], [], msg="%s 有半答: %s" % (did, ev["partial"]))
                self.assertEqual(ev["bare"], [], msg="%s 有不可解析/空答案: %s" % (did, ev["bare"]))
                for qid, ans in (rec.get("answers") or {}).items():
                    if isinstance(ans, dict) and "na" not in ans:
                        self.assertTrue(str(ans.get("verified_by") or "").strip(),
                                        msg="%s/%s 缺 verified_by" % (did, qid))


if __name__ == "__main__":
    unittest.main(verbosity=2)
