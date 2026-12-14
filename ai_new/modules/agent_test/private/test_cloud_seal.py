"""D16 rewrite. Check that cloud profile saves, redacted reads and audits never expose credentials."""
from __future__ import annotations

import base64
import unittest

from _public_contract import PublicApiCase

SECRET = base64.b64encode(b"0" * 32).decode()


class CloudSealPublicApiTest(PublicApiCase):
    extra_env = {"AI_NEW_SECRET_KEY": SECRET, "AI_NEW_SECRET_KEY_FILE": ""}

    def test_save_get_and_audit_mask_credentials(self):
        payload = {
            "id": "d16-seal", "company": "co-d16", "provider": "stub",
            "endpoint": "https://oss.example.com/backup", "root_dir": "team-a",
            "credentials": {"access_key": "tok-d16-secret"},
            "categories": ["knowledge"],
            "policy": {"interval_s": 3600, "max_attempts": 3, "backoff_base_s": 0,
                       "backoff_cap_s": 0, "conflict_policy": "record", "max_body_bytes": 0},
            "caller": {"scope": "global", "role": "admin", "session": "d16"},
        }
        saved = self.call("cloud.profile_save", payload)
        self.assertTrue(saved.get("ok"), saved)
        self.applyEffects(saved)
        got = self.call("cloud.profile_get", {"id": "d16-seal"})
        self.assertTrue(got.get("ok", True), got)
        view = got.get("view") or {}
        self.assertEqual(view.get("credentials", {}).get("access_key"), "<redacted>")
        self.assertNotIn("tok-d16-secret", str(got))
        audit = self.call("cloud.audit_list", {"limit": 20})
        self.assertNotIn("tok-d16-secret", str(audit))

    def test_concurrent_profile_list(self):
        self.assertConcurrentRead("cloud.profile_list", {}, workers=4, rounds=3)


if __name__ == "__main__":
    unittest.main()
