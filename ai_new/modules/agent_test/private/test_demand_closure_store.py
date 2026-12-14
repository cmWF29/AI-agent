# -*- coding: utf-8 -*-
"""Check shared store behavior for 35 store, library, projects, sessions, skills and tools demands.

Exercise store.write_text_atomic, read_text, safe_id and ensure_dir. Temporary files and
atomic renaming prevent partial files on power loss. Run real _idem routes store.claim,
settle and sweep with temporary AI_NEW_DATA. Verify persisted fields, reuse of done,
exactly-once execution on concurrent identical keys, lease expiry recovery and cleanup,
illegal states and key escape prevention. Two independent processes claiming the same
idempotency key must produce just one claimed result, modeling exclusion on shared storage.

Run cd ai_new/modules/agent_test/private && python -m unittest test_demand_closure_store -v
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from ai_new.modules.agent_common.store import (  # noqa: E402
    ensure_dir,
    read_text,
    safe_id,
    write_text_atomic,
)
from ai_new.modules.agent_common.store.private import _idem  # noqa: E402


class _Clock:
    ts = 1000.0

    def now(self):
        return {"ts": _Clock.ts, "iso": "2026-12-13T00:00:00+08:00"}


class _Ctx:
    clock = _Clock()


CTX = _Ctx()
MOD = "agent_test"


def _claim(key, lease=60, bucket="closure"):
    return _idem._route_claim(CTX, {"module": MOD, "bucket": bucket, "key": key,
                                    "route": "closure.probe", "scope": "s",
                                    "lease_seconds": lease})


def _settle(key, status, digest="", code="", bucket="closure"):
    return _idem._route_settle(CTX, {"module": MOD, "bucket": bucket, "key": key,
                                     "status": status, "result_digest": digest,
                                     "error_code": code})


class StoreAtomicWriteTest(unittest.TestCase):
    """Check atomic writes and safe IDs supporting store.read and store.write persistence and error codes."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="closure-store-")

    def test_atomic_write_persists_and_cleans_temp(self):
        target = Path(self.tmp) / "data" / "nested" / "record.json"
        write_text_atomic(target, '{"ok": true}')
        self.assertTrue(target.is_file())
        self.assertEqual(read_text(target), '{"ok": true}')
        leftovers = list(Path(self.tmp).rglob("*.tmp"))
        self.assertEqual(leftovers, [])

    def test_atomic_write_overwrites_without_half_file(self):
        target = Path(self.tmp) / "a.txt"
        write_text_atomic(target, "first")
        write_text_atomic(target, "second-longer-content")
        self.assertEqual(read_text(target), "second-longer-content")

    def test_safe_id_strips_path_separators_and_dots(self):
        safe = safe_id("../../etc/passwd")
        self.assertNotIn("/", safe)
        self.assertNotIn("..", safe)
        self.assertNotIn("\\", safe)
        self.assertTrue(safe)

    def test_ensure_dir_creates_nested(self):
        d = ensure_dir(Path(self.tmp) / "x" / "y" / "z")
        self.assertTrue(d.is_dir())


class IdempotencyLedgerTest(unittest.TestCase):
    """Check ledger fields, done reuse, concurrency, recovery after interruption, exceptions and path containment."""

    def setUp(self):
        _Clock.ts = 1000.0
        self.tmp = tempfile.mkdtemp(prefix="closure-idem-")
        os.environ["AI_NEW_DATA"] = self.tmp

    def tearDown(self):
        os.environ.pop("AI_NEW_DATA", None)

    def test_claim_settle_done_reuse_persists_fields(self):
        first = _claim("k-done")
        self.assertTrue(first["claimed"])
        self.assertEqual(first["attempt"], 1)
        settled = _settle("k-done", "done", digest="ticket:T-1")
        self.assertEqual(settled["status"], "done")
        self.assertEqual(settled["attempt"], 1)
        again = _claim("k-done")
        self.assertFalse(again["claimed"])
        self.assertEqual(again["status"], "done")
        self.assertTrue(again["reused"])
        self.assertEqual(again["result_digest"], "ticket:T-1")
        # Read back JSON status, attempt count, result digest and key.
        rec_files = list(Path(self.tmp).rglob("k-done.json"))
        self.assertEqual(len(rec_files), 1)
        rec = json.loads(rec_files[0].read_text(encoding="utf-8"))
        self.assertEqual(rec["status"], "done")
        self.assertEqual(rec["attempt"], 1)
        self.assertEqual(rec["result_digest"], "ticket:T-1")
        self.assertEqual(rec["key"], "k-done")

    def test_concurrent_claims_allow_exactly_one(self):
        results = []
        lock = threading.Lock()

        def worker():
            r = _claim("k-concurrent")
            with lock:
                results.append(bool(r["claimed"]))

        threads = [threading.Thread(target=worker) for _ in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(results.count(True), 1)
        self.assertEqual(len(results), 8)

    def test_expired_lease_takeover_bumps_attempt(self):
        _claim("k-lease", lease=10)
        _Clock.ts = 1005.0
        live = _claim("k-lease")
        self.assertFalse(live["claimed"])
        self.assertTrue(live["in_flight"])
        _Clock.ts = 1020.0  # Expire the lease to simulate a crash or an interrupted lock holder.
        takeover = _claim("k-lease")
        self.assertTrue(takeover["claimed"])
        self.assertEqual(takeover["attempt"], 2)
        self.assertTrue(takeover["takeover"])

    def test_sweep_marks_expired_live_as_abandoned(self):
        _claim("k-sweep", lease=10)
        _Clock.ts = 1020.0
        out = _idem._route_sweep(CTX, {"module": MOD, "bucket": "closure", "mark": True})
        self.assertIn("k-sweep", out["expired"])
        self.assertEqual(out["marked"], 1)
        # Leave abandoned records for manual handling without takeover.
        again = _claim("k-sweep")
        self.assertFalse(again["claimed"])
        self.assertEqual(again["status"], "abandoned")
        self.assertEqual(again["error_code"], "lease_expired")

    def test_invalid_settle_status_raises(self):
        _claim("k-bad")
        with self.assertRaises(ValueError):
            _settle("k-bad", "not-a-status")

    def test_unsafe_key_does_not_escape_bucket(self):
        out = _claim("../../etc/passwd")
        self.assertTrue(out["claimed"])
        files = [Path(root) / n for root, _d, names in os.walk(self.tmp) for n in names]
        self.assertTrue(files)
        self.assertFalse(any("etc" in str(p) and "passwd" in str(p) and "idem" not in str(p)
                             for p in files))

    def test_failed_settle_allows_takeover(self):
        _claim("k-fail")
        _settle("k-fail", "failed", code="timeout")
        again = _claim("k-fail")
        self.assertTrue(again["claimed"])
        self.assertEqual(again["attempt"], 2)


class CrossProcessLockTest(unittest.TestCase):
    """Simulate shared storage across nodes. Only one process may claim the same idempotency key."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="closure-xproc-")
        os.environ["AI_NEW_DATA"] = self.tmp

    def tearDown(self):
        os.environ.pop("AI_NEW_DATA", None)

    def test_two_processes_same_key_exactly_one_claimed(self):
        code = (
            "import json,sys\n"
            "sys.path.insert(0,%r)\n"
            "from ai_new.modules.agent_common.store.private import _idem\n"
            "class _Clock:\n"
            "    ts=1000.0\n"
            "    def now(self):\n"
            "        return {'ts': self.ts}\n"
            "class C:\n"
            "    clock=_Clock()\n"
            "r=_idem._route_claim(C(),{'module':'agent_test','bucket':'closure',"
            "'key':'k-xproc','route':'x','scope':'s','lease_seconds':60})\n"
            "print(json.dumps({'claimed':bool(r['claimed']),'status':r.get('status')}))\n"
        ) % str(ROOT)
        results = []
        procs = []
        for _ in range(2):
            p = subprocess.Popen([sys.executable, "-c", code],
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                 env={**os.environ, "AI_NEW_DATA": self.tmp})
            procs.append(p)
        for p in procs:
            out, err = p.communicate(timeout=60)
            self.assertEqual(p.returncode, 0, err.decode("utf-8", "ignore"))
            results.append(json.loads(out.decode("utf-8")))
        self.assertEqual(sum(1 for r in results if r["claimed"]), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
