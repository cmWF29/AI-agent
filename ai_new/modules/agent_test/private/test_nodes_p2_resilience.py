"""Test P2 concurrent node renewal and migration back, restart recovery, sweep refusal and redacted views.

Public API fixtures use a real Context and persistent store. Threads verify CAS serialization
and restart_ctx rebuilds the in-process Context to simulate a service restart.
"""
from __future__ import annotations

import threading
import time
import unittest

from _public_contract import PublicApiCase


class NodesP2ResilienceTest(PublicApiCase):
    def _register(self, node_id, endpoint="http://10.0.0.1:9000", **extra):
        payload = {
            "id": node_id,
            "role": "executor",
            "transport": "http",
            "endpoint": endpoint,
            "capacity": {"cpu": 2, "mem_mb": 1024},
            "public_exposed": True,
        }
        payload.update(extra)
        out = self.call("nodes.register", payload)
        self.assertTrue(out.get("ok"), out)
        return out

    def _acquire(self, project, node_id, ttl=30):
        out = self.call("nodes.acquire", {
            "project": project, "node": node_id, "ttl": ttl})
        self.assertTrue(out.get("ok"), out)
        return out

    def test_concurrent_renew_is_project_scoped_and_serialized(self):
        tokens = {}
        for index, project in enumerate(("p-renew-a", "p-renew-b")):
            node_id = "n-renew-%d" % index
            self._register(node_id)
            acquired = self._acquire(project, node_id)
            tokens[project] = acquired["lease"]["token"]

        errors = []
        outputs = []
        lock = threading.Lock()

        def worker(project, token, index):
            try:
                out = self.call("nodes.renew", {
                    "project": project,
                    "token": token,
                    "ttl": 30,
                    "checkpoint": {"worker": index, "project": project},
                })
                with lock:
                    outputs.append((project, out))
            except Exception as exc:  # noqa: BLE001 - Propagate exceptions from worker threads.
                with lock:
                    errors.append(repr(exc))

        threads = []
        for index in range(8):
            project = "p-renew-a" if index % 2 == 0 else "p-renew-b"
            thread = threading.Thread(
                target=worker, args=(project, tokens[project], index))
            threads.append(thread)
            thread.start()
        for thread in threads:
            thread.join(timeout=30)
            self.assertFalse(thread.is_alive())

        self.assertEqual(errors, [])
        self.assertEqual(len(outputs), 8)
        self.assertCountEqual([project for project, out in outputs], ['p-renew-a', 'p-renew-a', 'p-renew-a', 'p-renew-a', 'p-renew-b', 'p-renew-b', 'p-renew-b', 'p-renew-b'])
        for project, out in outputs:
            self.assertTrue(out.get("ok"), out)
            self.assertEqual(out["lease"]["project"], project)
            self.assertEqual(out["lease"]["token"], tokens[project])
            self.assertEqual(out["lease"]["epoch"], 1)
            self.assertEqual(out["lease"]["checkpoint"]["project"], project)

        assignments = self.call("nodes.assignments", {})["assignments"]
        for project in ("p-renew-a", "p-renew-b"):
            row = next(item for item in assignments if item["project"] == project)
            self.assertEqual(row["project"], project)
            self.assertNotIn("token", row)

    def test_concurrent_heartbeats_and_release_are_cas_serialized(self):
        self._register("n-hb")
        acquired = self._acquire("p-hb", "n-hb")
        token = acquired["lease"]["token"]
        errors = []
        outputs = []
        lock = threading.Lock()

        def heartbeat(index):
            try:
                out = self.call("nodes.heartbeat", {
                    "node": "n-hb", "load": {"running": index}})
                with lock:
                    outputs.append(("heartbeat", out))
            except Exception as exc:  # noqa: BLE001
                with lock:
                    errors.append(repr(exc))

        threads = [threading.Thread(target=heartbeat, args=(index,))
                   for index in range(8)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)
            self.assertFalse(thread.is_alive())
        self.assertEqual(errors, [])
        self.assertEqual(len(outputs), 8)
        self.assertTrue(all(out.get("ok") for _, out in outputs))

        release_outputs = []

        def release():
            try:
                out = self.call("nodes.release", {"project": "p-hb", "token": token})
                with lock:
                    release_outputs.append(out)
            except Exception as exc:  # noqa: BLE001
                with lock:
                    errors.append(repr(exc))

        threads = [threading.Thread(target=release) for _ in range(4)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)
            self.assertFalse(thread.is_alive())
        self.assertEqual(errors, [])
        self.assertEqual(len(release_outputs), 4)
        self.assertTrue(all(out.get("ok") for out in release_outputs))
        assignment = next(item for item in self.call("nodes.assignments", {})["assignments"]
                          if item["project"] == "p-hb")
        self.assertEqual(assignment["state"], "released")

    def test_concurrent_push_register_uses_cas_and_keeps_one_node(self):
        errors = []
        outputs = []
        lock = threading.Lock()

        def worker(index):
            try:
                out = self.call("nodes.push_register", {
                    "id": "n-push-race",
                    "endpoint": "http://10.0.0.%d:9000" % index,
                    "capacity": {"cpu": 1},
                })
                with lock:
                    outputs.append(out)
            except Exception as exc:  # noqa: BLE001
                with lock:
                    errors.append(repr(exc))

        threads = [threading.Thread(target=worker, args=(index,))
                   for index in range(6)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)
            self.assertFalse(thread.is_alive())

        self.assertEqual(errors, [])
        self.assertEqual(len(outputs), 6)
        self.assertTrue(all(out.get("ok") for out in outputs))
        rows = [row for row in self.call("nodes.nodes_view", {})["nodes"]
                if row["id"] == "n-push-race"]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["endpoint_masked"], "http://***")

    def test_concurrent_reassign_has_one_holder_and_one_migration(self):
        self._register("n-reassign-a")
        self._register("n-reassign-b")
        self._acquire("p-reassign-race", "n-reassign-a", ttl=0.01)
        time.sleep(0.05)

        outputs = []
        errors = []
        lock = threading.Lock()

        def worker():
            try:
                out = self.call("nodes.reassign", {
                    "project": "p-reassign-race",
                    "candidate": "n-reassign-b",
                    "reason": "node_lost",
                    "ttl": 30,
                })
                with lock:
                    outputs.append(out)
            except Exception as exc:  # noqa: BLE001
                with lock:
                    errors.append(repr(exc))

        threads = [threading.Thread(target=worker) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)
            self.assertFalse(thread.is_alive())

        self.assertEqual(errors, [])
        self.assertEqual(len(outputs), 2)
        winners = [out for out in outputs if out.get("ok")]
        losers = [out for out in outputs if not out.get("ok")]
        self.assertEqual(len(winners), 1, outputs)
        self.assertEqual(len(losers), 1, outputs)
        self.assertEqual(losers[0]["code"], "lease_held")
        self.assertEqual(winners[0]["lease"]["node"], "n-reassign-b")
        self.assertEqual(winners[0]["lease"]["epoch"], 2)

        migrations = self.call("nodes.migrations", {})["migrations"]
        rows = [row for row in migrations if row["project"] == "p-reassign-race"]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["state"], "done")

    def test_restart_recovers_lease_views_and_renew(self):
        self._register("n-restart", endpoint="http://10.20.30.40:9100")
        acquired = self._acquire("p-restart", "n-restart", ttl=45)
        token = acquired["lease"]["token"]
        renewed = self.call("nodes.renew", {
            "project": "p-restart", "token": token,
            "checkpoint": {"step": 4}, "ttl": 60})
        self.assertTrue(renewed.get("ok"), renewed)
        push_registered = self.call("nodes.push_register", {
            "id": "n-push-restart", "endpoint": "http://10.0.0.3:9000",
            "capacity": {"cpu": 1}})
        self.assertTrue(push_registered.get("ok"), push_registered)

        restarted = self.restart_ctx()
        try:
            view = restarted.api.call("nodes.nodes_view", {}, caller=None)
            row = next(item for item in view["nodes"] if item["id"] == "n-restart")
            self.assertNotIn("endpoint", row)
            self.assertEqual(row["endpoint_masked"], "http://***")
            self.assertNotIn("10.20.30.40", str(view))

            assignments = restarted.api.call("nodes.assignments", {}, caller=None)
            assignment = next(item for item in assignments["assignments"]
                              if item["project"] == "p-restart")
            self.assertNotIn("token", assignment)

            project = restarted.api.call("nodes.project_node",
                                         {"project": "p-restart"}, caller=None)
            self.assertNotIn("token", project["assignment"])

            heartbeat = restarted.api.call("nodes.heartbeat", {
                "node": "n-restart", "load": {"running": 1}}, caller=None)
            self.assertTrue(heartbeat.get("ok"), heartbeat)
            push_heartbeat = restarted.api.call("nodes.push_heartbeat", {
                "node": "n-push-restart", "load": {"running": 2}}, caller=None)
            self.assertTrue(push_heartbeat.get("ok"), push_heartbeat)
        finally:
            self.stop_ctx(restarted)

        after_restart = self.call("nodes.renew", {
            "project": "p-restart", "token": token, "ttl": 30})
        self.assertTrue(after_restart.get("ok"), after_restart)
        self.assertEqual(after_restart["lease"]["epoch"], 1)

    def test_expired_lease_after_restart_is_rejected_then_takeover_once(self):
        self._register("n-expired-a")
        acquired = self._acquire("p-expired-restart", "n-expired-a", ttl=0.01)
        token = acquired["lease"]["token"]
        time.sleep(0.05)

        restarted = self.restart_ctx()
        try:
            expired = restarted.api.call("nodes.renew", {
                "project": "p-expired-restart", "token": token}, caller=None)
            self.assertFalse(expired.get("ok"))
            self.assertEqual(expired["code"], "lease_expired")

            restarted.api.call("nodes.register", {
                "id": "n-expired-b", "endpoint": "http://10.0.0.2:9000",
                "capacity": {"cpu": 2}}, caller=None)
            takeover = restarted.api.call("nodes.acquire", {
                "project": "p-expired-restart", "node": "n-expired-b", "ttl": 30},
                caller=None)
            self.assertTrue(takeover.get("ok"), takeover)
            self.assertEqual(takeover["lease"]["epoch"], 2)
            self.assertNotEqual(takeover["lease"]["token"], token)
        finally:
            self.stop_ctx(restarted)

    def test_role_view_concurrent_reads_and_restart_mask(self):
        self._register("n-role", endpoint="https://10.20.30.40:8443")
        errors = []

        def read_overview():
            try:
                for _ in range(6):
                    out = self.call("nodes.overview", {})
                    self.assertTrue(out.get("ok"), out)
                    row = next(item for item in out["nodes"] if item["id"] == "n-role")
                    self.assertNotIn("endpoint", row)
                    self.assertEqual(row["endpoint_masked"], "https://***")
            except Exception as exc:  # noqa: BLE001
                errors.append(repr(exc))

        threads = [threading.Thread(target=read_overview) for _ in range(6)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)
            self.assertFalse(thread.is_alive())
        self.assertEqual(errors, [])

        restarted = self.restart_ctx()
        try:
            overview = restarted.api.call("nodes.overview", {}, caller=None)
            row = next(item for item in overview["nodes"] if item["id"] == "n-role")
            self.assertNotIn("endpoint", row)
            self.assertEqual(row["endpoint_masked"], "https://***")
            self.assertNotIn("10.20.30.40", str(overview))
        finally:
            self.stop_ctx(restarted)


if __name__ == "__main__":
    unittest.main()
