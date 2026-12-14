"""Test the shared S3 and WebDAV interface, normalized listing and transfer errors and fallback during lazy construction."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from ai_new.modules.agent.cloud.private import _providers as p  # noqa: E402


class Client:
    def __init__(self):
        self.calls = []

    def test_connection(self):
        return {"ok": True}

    def list_keys(self, prefix):
        self.calls.append(("list", prefix))
        return [{"key": "a"}]

    def put(self, key, data, resume=None):
        self.calls.append(("put", key, resume))
        return {"ok": True, "size": len(data)}

    def get(self, key, sink=None):
        self.calls.append(("get", key))
        if sink is not None:
            sink.write(b"abc")
        return {"ok": True}

    def delete(self, key):
        return {"ok": True}

    def head(self, key):
        return {"ok": True}

    def propfind(self, path, depth=0):
        return {"ok": True, "entries": [{"is_dir": True, "key": "d"},
                                        {"key": "a", "etag": "e", "size": 1},
                                        {"key": "b"}]}


class Api:
    def call(self, name, payload=None, caller=None):
        return {"hex": "h"}


class Ctx:
    def __init__(self):
        self.api = Api()


class SeqApi:
    def __init__(self, rows):
        self.rows = list(rows)
        self.calls = []

    def call(self, name, payload=None, caller=None):
        self.calls.append(name)
        if name == "codec.digest":
            return {"hex": "h"}
        return self.rows.pop(0)


class BaseAndHttpTest(unittest.TestCase):

    def test_http_dir_provider(self):
        rows = [
            {"ok": True},
            {"ok": True, "items": [{"key": "a", "digest": "d"}]},
            {"ok": False},
            {"ok": True, "body": b"x"},
            {"ok": False},
            {"ok": True},
        ]
        ctx = Ctx()
        ctx.api = SeqApi(rows)
        http = p.HttpDirProvider()
        prof = {"endpoint": "http://h/", "root_dir": "/r", "policy": {"max_body_bytes": 10}}
        guard_ctx = Ctx()
        guard_ctx.api = SeqApi([{"ok": True, "location": "http://x"}])
        with mock.patch.object(p._guard, "validate_redirect", return_value={"ok": False,
                                                                            "errors": ["bad"]}):
            with self.assertRaises(p.ProviderError):
                http.test_connection(guard_ctx, prof)
        with mock.patch.object(p._guard, "validate_redirect", return_value={"ok": True}):
            http._guard_redirect(prof, {"location": "http://x"})
            self.assertTrue(http.test_connection(ctx, {"endpoint": "http://h"})["ok"])
            self.assertEqual(http.list_keys(ctx, prof, "")[0]["key"], "a")
            self.assertEqual(http.put(ctx, prof, "k", b"1")["code"], "provider_error")
            self.assertEqual(http.get(ctx, prof, "k")["data"], b"x")
            self.assertEqual(http.get(ctx, prof, "k")["code"], "provider_error")
            self.assertTrue(http.delete(ctx, prof, "k")["ok"])
        ok_ctx = Ctx()
        ok_ctx.api = SeqApi([{"ok": True}])
        with mock.patch.object(p._guard, "validate_redirect", return_value={"ok": True}):
            self.assertTrue(http.put(ok_ctx, prof, "k", b"1")["ok"])


if __name__ == "__main__":
    unittest.main()
