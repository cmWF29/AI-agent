"""Cover the missing P3 latency_ms field in public cloud.connection-test results."""
from __future__ import annotations

import base64
import threading
import unittest
from unittest import mock

from _public_contract import PublicApiCase
from ai_new.modules.agent.cloud.private import _providers


class P3CloudConnectionMissingPublicApiTest(PublicApiCase):
    extra_env = {
        "AI_NEW_SECRET_KEY": base64.b64encode(b"0" * 32).decode("ascii"),
        "AI_NEW_SECRET_KEY_FILE": "",
    }

    def _caller(self):
        return {"scope": "global", "project": "", "ticket": "",
                "session": "p3-admin", "role": "admin"}

    def _save_profile(self, profile_id="p3-conn"):
        payload = {
            "id": profile_id, "company": "co-p3", "provider": "stub",
            "endpoint": "https://oss.example.com/backup", "root_dir": "team-a",
            "credentials": {"access_key": "secret-p3"},
            "categories": ["knowledge"],
            "policy": {"max_attempts": 1, "backoff_base_s": 0, "backoff_cap_s": 0,
                       "interval_s": 3600, "conflict_policy": "record", "max_body_bytes": 0},
            "caller": self._caller(),
        }
        saved = self.call("cloud.profile_save", payload)
        self.assertTrue(saved.get("ok"), saved)
        self.applyEffects(saved)
        return saved

    def test_normal_connection_returns_latency(self):
        self._save_profile()
        with mock.patch.object(_providers, "build", return_value=_providers.FakeProvider()):
            out = self.call("cloud.connection_test", {
                "id": "p3-conn", "caller": self._caller()})
        self.assertTrue(out.get("ok"), out)
        self.assertIsInstance(out.get("latency_ms"), (int, float))
        self.assertGreaterEqual(out["latency_ms"], 0)

    def test_unknown_profile_returns_no_profile_400(self):
        # cloud-connection-test Q.fail.codes requires no_profile/400 for absent profiles and excludes not_found/404.
        out = self.call("cloud.connection_test", {
            "id": "p3-missing", "caller": self._caller()})
        self.assertFalse(out.get("ok"))
        self.assertEqual(out.get("code"), "no_profile")
        self.assertEqual(out.get("status"), 400)

    def test_concurrent_connection_tests_return_latency(self):
        self._save_profile("p3-conc")
        errors = []

        def worker():
            try:
                with mock.patch.object(_providers, "build",
                                       return_value=_providers.FakeProvider()):
                    for _ in range(5):
                        out = self.call("cloud.connection_test", {
                            "id": "p3-conc", "caller": self._caller()})
                        self.assertTrue(out.get("ok"), out)
                        self.assertGreaterEqual(out["latency_ms"], 0)
            except Exception as exc:
                errors.append(repr(exc))

        threads = [threading.Thread(target=worker) for _ in range(6)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(errors, [])

    def test_restart_recovers_profile_and_measures_latency(self):
        self._save_profile("p3-recover")
        restarted = self.restart_ctx()
        try:
            with mock.patch.object(_providers, "build",
                                   return_value=_providers.FakeProvider()):
                out = restarted.api.call("cloud.connection_test", {
                    "id": "p3-recover", "caller": self._caller()}, caller=None)
            self.assertTrue(out.get("ok"), out)
            self.assertIsInstance(out.get("latency_ms"), (int, float))
        finally:
            self.stop_ctx(restarted)


if __name__ == "__main__":
    unittest.main()
