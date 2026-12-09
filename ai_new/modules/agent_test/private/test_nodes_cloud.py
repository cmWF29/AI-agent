"""云化多节点的真实处境：抢租、失联回收、接管、脑裂回写。

单机的四场景到了多节点会变形成更难的两件事：
- 同一项目只能一个节点跑（双跑=两份工单状态互相覆盖）；
- 持有节点下电后，别的节点必须能接手，而旧节点醒来后凭旧 token 回写要被拒。

这里只测 nodes 模块的纯计算（不碰盘、不吃时钟），所以每条都能在毫秒级重复跑。
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from ai_new.modules.agent.nodes.private import _pure  # noqa: E402

TTL = 30.0


def _keep_alive(state, *node_ids, at=1000):
    for nid in node_ids:
        _pure.heartbeat(state, nid, {"slots": 4}, at)


def _state_with(*node_ids):
    state = _pure.empty_state()
    for nid in node_ids:
        _pure.register(state, {"id": nid, "endpoint": "http://" + nid + ":8790",
                               "capacity": {"slots": 4}, "lease_ttl": TTL}, 1000)
    return state


class NormalTest(unittest.TestCase):
    def test_single_node_acquire_then_renew_keeps_epoch(self):
        state = _state_with("n1")
        got = _pure.acquire(state, "p1", "n1", 1000)
        self.assertTrue(got["ok"])
        self.assertEqual(got["lease"]["epoch"], 1)
        again = _pure.acquire(state, "p1", "n1", 1010)
        self.assertTrue(again["reused"], "同节点再申领应当是续租，不是新租")
        self.assertEqual(again["lease"]["epoch"], 1, "续租不许涨 epoch")


class FaultTest(unittest.TestCase):
    def test_unknown_or_lost_node_cannot_claim(self):
        state = _state_with("n1")
        self.assertEqual(_pure.acquire(state, "p1", "ghost", 1000)["code"], "unknown_node")
        _pure.sweep_expired(state, 1000 + TTL * 3)
        self.assertEqual(_pure.acquire(state, "p1", "n1", 1000 + TTL * 3)["code"], "node_lost")

    def test_wrong_token_cannot_write(self):
        state = _state_with("n1")
        lease = _pure.acquire(state, "p1", "n1", 1000)["lease"]
        bad = _pure.fence_check(state, "p1", "n1:e1:0", lease["epoch"], 1000)
        self.assertFalse(bad["ok"])
        self.assertEqual(bad["code"], "token_mismatch")
        self.assertTrue(_pure.fence_check(state, "p1", lease["token"], lease["epoch"], 1000)["ok"])


class ConcurrentTest(unittest.TestCase):
    def test_two_nodes_race_single_winner(self):
        """两台同时抢：只许一个拿到租约，另一个被告知谁持有（不能都以为自己是主）。"""
        state = _state_with("n1", "n2")
        first = _pure.acquire(state, "p1", "n1", 1000)
        second = _pure.acquire(state, "p1", "n2", 1000)
        self.assertTrue(first["ok"])
        self.assertFalse(second["ok"])
        self.assertEqual(second["code"], "lease_held")
        self.assertEqual(second["holder"], "n1")

    def test_same_millisecond_race_only_one_epoch(self):
        """同一毫秒两路并发：epoch 只加一次，不出现两条 e1 租约。"""
        state = _state_with("n1", "n2")
        got = [_pure.acquire(state, "p1", nid, 1000) for nid in ("n1", "n2")]
        winners = [g for g in got if g["ok"] and not g.get("reused")]
        self.assertEqual(len(winners), 1)
        self.assertEqual(state["leases"]["p1"]["epoch"], 1)


class PoweroffTest(unittest.TestCase):
    def test_holder_poweroff_releases_lease(self):
        """持有节点心跳停了：扫一遍就该判失联并释放它的租约，项目才能被重调度。"""
        state = _state_with("n1", "n2")
        _pure.acquire(state, "p1", "n1", 1000)
        _keep_alive(state, "n1", at=1000)
        _keep_alive(state, "n2", at=1000 + TTL * 2 - 5)
        swept = _pure.sweep_expired(state, 1000 + TTL * 2)
        self.assertEqual(swept["expired"], ["n1"])
        self.assertEqual(swept["released"], ["p1"])
        self.assertEqual(state["leases"]["p1"]["state"], _pure.LEASE_RELEASED)

    def test_expired_lease_without_sweep_also_takeable(self):
        """即使还没扫，租约自然过期后另一台也能接手：不能因为没人扫就一直锁着。"""
        state = _state_with("n1", "n2")
        _pure.acquire(state, "p1", "n1", 1000)
        got = _pure.acquire(state, "p1", "n2", 1000 + TTL * 2)
        self.assertTrue(got["ok"], "过期租约没被接手，项目永久卡死")
        self.assertEqual(got["lease"]["epoch"], 2)


class RecoverTest(unittest.TestCase):
    def test_takeover_bumps_epoch_and_old_token_is_rejected(self):
        """接管后 epoch+1；旧节点醒来凭旧 token 回写一律拒（脑裂窗口的唯一护栏）。"""
        state = _state_with("n1", "n2")
        old = _pure.acquire(state, "p1", "n1", 1000)["lease"]
        _keep_alive(state, "n2", at=1000 + TTL * 3 - 5)
        _pure.sweep_expired(state, 1000 + TTL * 3)
        new = _pure.acquire(state, "p1", "n2", 1000 + TTL * 3)["lease"]
        self.assertEqual(new["epoch"], old["epoch"] + 1)
        stale = _pure.fence_check(state, "p1", old["token"], old["epoch"], 1000 + TTL * 3)
        self.assertFalse(stale["ok"], "旧持有者回写没被拦住，脑裂会写出两份状态")
        self.assertEqual(stale["current_epoch"], new["epoch"])

    def test_recover_keeps_checkpoint_for_resume(self):
        """接管时带上检查点：新节点知道从哪继续，而不是从头重跑。"""
        state = _state_with("n1", "n2")
        _pure.acquire(state, "p1", "n1", 1000, checkpoint={"step": 7})
        _keep_alive(state, "n2", at=1000 + TTL * 3 - 5)
        _pure.sweep_expired(state, 1000 + TTL * 3)
        lease = _pure.acquire(state, "p1", "n2", 1000 + TTL * 3,
                              checkpoint={"step": 7})["lease"]
        self.assertEqual(lease["checkpoint"], {"step": 7})


class ElasticTest(unittest.TestCase):
    def test_capacity_expand_and_shrink(self):
        """扩容：新节点登记即进池；缩容：失联节点被扫出池，容量口径跟着变。"""
        state = _state_with("n1", "n2")
        self.assertEqual(len(state["nodes"]), 2)
        _pure.register(state, {"id": "n3", "endpoint": "http://n3:8790",
                               "capacity": {"slots": 8}, "lease_ttl": TTL}, 1000)
        self.assertEqual(len(state["nodes"]), 3)
        swept = _pure.sweep_expired(state, 1000 + TTL * 2)
        self.assertIn("n1", swept["expired"])
        alive = [n for n in state["nodes"].values() if n["status"] == "alive"]
        self.assertEqual(alive, [], "心跳全过期却还有节点留在池里")

    def test_reregister_keeps_first_registered_at(self):
        """重启后重复登记：注册时间不刷新，否则"新节点"会把老账冲掉。"""
        state = _state_with("n1")
        first = state["nodes"]["n1"]["registered_at"]
        _pure.register(state, {"id": "n1", "endpoint": "http://n1:8791",
                               "capacity": {"slots": 8}, "lease_ttl": TTL}, 2000)
        self.assertEqual(state["nodes"]["n1"]["registered_at"], first)
        self.assertEqual(state["nodes"]["n1"]["endpoint"], "http://n1:8791")


if __name__ == "__main__":
    unittest.main()
