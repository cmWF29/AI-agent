"""Cover missing P3 node renewal checkpoints and TTL, return migration TTL, redaction, concurrency and recovery."""
from __future__ import annotations

import threading
import unittest

from _public_contract import PublicApiCase


class P3NodesMissingPublicApiTest(PublicApiCase):
    def _register(self, node_id, endpoint="http://10.0.0.1:9000"):
        out = self.call("nodes.register", {
            "id": node_id, "role": "executor", "transport": "http",
            "endpoint": endpoint, "capacity": {"cpu": 2, "mem_mb": 1024},
            "public_exposed": True,
        })
        self.assertTrue(out.get("ok"), out)
        return out

    def test_normal_renew_checkpoint_ttl_and_reassign_ttl(self):
        self._register("n-p3-a")
        self._register("n-p3-b")
        acquired = self.call("nodes.acquire", {
            "project": "p3-normal", "node": "n-p3-a", "ttl": 30})
        self.assertTrue(acquired.get("ok"), acquired)
        token = acquired["lease"]["token"]

        renewed = self.call("nodes.renew", {
            "project": "p3-normal", "token": token,
            "checkpoint": {"step": 3, "cursor": "c3"}, "ttl": 60})
        self.assertTrue(renewed.get("ok"), renewed)
        self.assertEqual(renewed["lease"]["checkpoint"], {"step": 3, "cursor": "c3"})
        self.assertEqual(renewed["lease"]["ttl"], 60)

        released = self.call("nodes.release", {"project": "p3-normal", "token": token})
        self.assertTrue(released.get("ok"), released)

        moved = self.call("nodes.reassign", {
            "project": "p3-normal", "candidate": "n-p3-b",
            "reason": "node_lost", "checkpoint": {"step": 4}, "ttl": 123})
        self.assertTrue(moved.get("ok"), moved)
        self.assertEqual(moved["lease"]["node"], "n-p3-b")
        self.assertEqual(moved["lease"]["ttl"], 123)
        self.assertEqual(moved["lease"]["checkpoint"], {"step": 4})

    def test_exception_unknown_and_bad_ttl_are_rejected(self):
        unknown = self.call("nodes.renew", {
            "project": "p3-missing", "token": "x", "ttl": 10})
        self.assertFalse(unknown.get("ok"))
        self.assertEqual(unknown.get("code"), "unknown_project")

        self._register("n-p3-bad")
        acquired = self.call("nodes.acquire", {
            "project": "p3-bad-ttl", "node": "n-p3-bad", "ttl": 30})
        token = acquired["lease"]["token"]
        bad_ttl = self.call("nodes.renew", {
            "project": "p3-bad-ttl", "token": token, "ttl": 0})
        self.assertFalse(bad_ttl.get("ok"))
        self.assertEqual(bad_ttl.get("code"), "bad_ttl")

        bad_reassign = self.call("nodes.reassign", {
            "project": "p3-unknown-reassign", "candidate": "n-p3-bad"})
        self.assertFalse(bad_reassign.get("ok"))
        self.assertEqual(bad_reassign.get("code"), "unknown_project")

    def test_concurrent_overview_reads_are_consistent(self):
        self._register("n-p3-conc")
        errors = []

        def worker():
            try:
                for _ in range(8):
                    out = self.call("nodes.overview", {})
                    self.assertIsInstance(out.get("nodes"), list)
                    self.assertIsInstance(out.get("assignments"), list)
            except Exception as exc:
                errors.append(repr(exc))

        threads = [threading.Thread(target=worker) for _ in range(6)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(errors, [])

    def test_restart_recovers_lease_and_masked_overview(self):
        self._register("n-p3-recover", endpoint="http://10.20.30.40:9100")
        acquired = self.call("nodes.acquire", {
            "project": "p3-recover", "node": "n-p3-recover", "ttl": 45})
        self.assertTrue(acquired.get("ok"), acquired)
        token = acquired["lease"]["token"]

        restarted = self.restart_ctx()
        try:
            overview = restarted.api.call("nodes.overview", {}, caller=None)
            self.assertTrue(overview.get("ok"), overview)
            row = next(n for n in overview["nodes"] if n["id"] == "n-p3-recover")
            self.assertNotIn("endpoint", row)
            self.assertEqual(row["endpoint_masked"], "http://***")
            self.assertNotIn("10.20.30.40", str(overview))
            assignments = restarted.api.call("nodes.assignments", {}, caller=None)
            self.assertTrue(any(a.get("project") == "p3-recover" for a in assignments["assignments"]))
        finally:
            self.stop_ctx(restarted)

        # Releasing with the original token after restart demonstrates persistent recovery beyond process memory.
        released = self.call("nodes.release", {"project": "p3-recover", "token": token})
        self.assertTrue(released.get("ok"), released)


if __name__ == "__main__":
    unittest.main()
