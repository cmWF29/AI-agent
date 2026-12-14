"""Test WebDAV endpoints, parsing, Digest, transfers, MKCOL, DELETE and retry backoff."""
from __future__ import annotations

import base64
import hashlib
import io
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from ai_new.modules.agent.cloud.private import _webdav as w  # noqa: E402
from ai_new.modules.agent_common.clock.private import _clock  # noqa: E402


class Codec:
    def digest(self, text, algorithm="md5"):
        data = text.encode() if isinstance(text, str) else text
        return hashlib.new(algorithm, data).hexdigest()

    def base64_encode(self, data):
        return base64.b64encode(data).decode()


class Clock:
    # Match the real clock interface. Routes format timestamps with ctx.clock.iso_fields and iso_value.
    iso_value = staticmethod(_clock.iso_value)
    iso_fields = staticmethod(_clock.iso_fields)
    def __init__(self):
        self.slept = []

    def sleep(self, seconds):
        self.slept.append(seconds)


class Resp:
    def __init__(self, status=200, headers=None, body=b"", read_error=False):
        self.status = status
        self.headers = headers or {}
        self.body = body
        self.read_error = read_error

    def getheader(self, name):
        return self.headers.get(name)

    def read(self, n=None):
        if self.read_error:
            raise OSError("read")
        if n is None:
            out, self.body = self.body, b""
            return out
        out, self.body = self.body[:n], self.body[n:]
        return out


class Conn:
    def __init__(self, responses):
        self.responses = list(responses)
        self.headers = []
        self.sent = []

    def putrequest(self, method, path):
        self.method, self.path = method, path

    def putheader(self, key, value):
        self.headers.append((key, value))

    def endheaders(self):
        pass

    def send(self, chunk):
        self.sent.append(chunk)

    def getresponse(self):
        return self.responses.pop(0)

    def close(self):
        pass


class Api:
    def __init__(self):
        self.fail = False

    def call(self, name, payload=None, caller=None):
        if name == "codec.digest":
            return {"ok": not self.fail, "hex": "h", "error": "e"}
        if name == "codec.base64_encode":
            return {"ok": not self.fail, "text": "b", "error": "e"}
        if name == "clock.sleep":
            return {}
        raise AssertionError(name)


class WebDavTest(unittest.TestCase):
    def client(self, **kw):
        return w.WebDavClient("http://example.com/base", username="u", password="p",
                              codec=Codec(), clock=Clock(), **kw)

    def test_digest_headers(self):
        c = self.client()
        auth = c._digest_header({"realm": "r", "nonce": "n", "opaque": "o",
                                "qop": "auth"}, "GET", "/x")
        self.assertIn("qop=auth", auth)
        self.assertIn('opaque="o"', auth)
        auth_int = c._digest_header({"realm": "r", "nonce": "n",
                                     "qop": "auth-int, auth"}, "PUT", "/x", "e" * 32)
        self.assertIn("qop=auth-int", auth_int)
        old = c._digest_header({"realm": "r", "nonce": "n"}, "GET", "/x")
        self.assertNotIn("qop=", old)
        src = io.BytesIO(b"abc")
        self.assertEqual(c._entity_md5(src), hashlib.md5(b"abc").hexdigest())
        self.assertEqual(src.tell(), 0)
        c._rewind(object())
        class BadSeek:
            def seek(self, _n):
                raise ValueError("seek")
        c._rewind(BadSeek())
        c._drain(Resp(read_error=True))
        ctx = type("Ctx", (), {})()
        ctx.api = Api()
        ctx_client = w.WebDavClient("http://x", ctx=ctx, codec=None, clock=None)
        self.assertEqual(ctx_client._digest_hex("x"), "h")
        self.assertEqual(ctx_client._b64_encode(b"x"), "b")
        ctx_client._sleep(1)
        ctx.api.fail = True
        with self.assertRaises(w.WebDavError) as ce:
            ctx_client._digest_hex("x")
        self.assertEqual(ce.exception.code, "codec_error")
        with self.assertRaises(w.WebDavError) as cb:
            ctx_client._b64_encode(b"x")
        self.assertEqual(cb.exception.code, "codec_error")
        tls = w.WebDavClient("https://example.com")
        self.assertTrue(tls._build_ssl_context())
        self.assertIsNotNone(tls._connect())
        tls._ca_bundle = "/etc/ssl/certs/ca-certificates.crt"
        fake_ctx = mock.Mock()
        with mock.patch.object(w.ssl, "create_default_context", return_value=fake_ctx):
            self.assertIs(tls._build_ssl_context(), fake_ctx)
        fake_ctx.load_verify_locations.assert_called_once_with(
            cafile="/etc/ssl/certs/ca-certificates.crt")
        tls._ca_bundle = None
        self.assertTrue(tls._build_ssl_context())
        self.assertIsNotNone(w.WebDavClient("http://example.com")._connect())

    def test_connection_head_propfind(self):
        c = self.client()
        c._request = lambda *a, **k: Resp(200, {"Content-Length": "3", "ETag": "e"})
        self.assertEqual(c.head("a"), {"ok": True, "status": 200, "etag": "e", "size": 3})
        c._request = lambda *a, **k: Resp(200)
        self.assertIsNone(c.head("a")["size"])
        c._request = lambda *a, **k: Resp(404)
        self.assertEqual(c.head("a")["code"], "not_found")
        c._request = lambda *a, **k: Resp(500)
        self.assertEqual(c.head("a")["code"], "provider_error")

        xml = (b'<d:multistatus xmlns:d="DAV:"><d:response><d:href>/base/a</d:href>'
               b'</d:response></d:multistatus>')
        c._request = lambda *a, **k: Resp(207, body=xml)
        self.assertEqual(c.propfind(""), {"ok": True,
                                            "entries": [{"key": "a", "size": None,
                                                         "etag": None, "is_dir": False}]})
        c._request = lambda *a, **k: Resp(403)
        self.assertEqual(c.propfind("a")["code"], "forbidden")

        c._request = lambda *a, **k: Resp(200)
        self.assertEqual(c.test_connection(), {"ok": True, "detail": "http-200"})
        c._request = lambda *a, **k: Resp(401)
        self.assertFalse(c.test_connection()["ok"])
        c._request = lambda *a, **k: Resp(500)
        self.assertFalse(c.test_connection()["ok"])
        def boom(*a, **k):
            raise OSError("down")
        c._request = boom
        self.assertIn("connection_error", c.test_connection()["detail"])

    def test_put_paths(self):
        c = self.client(max_body_bytes=3, max_attempts=2)
        c.mkcol = lambda key: {"ok": True}
        c.head = lambda key: {"ok": True, "status": 200, "etag": "e", "size": 3}
        self.assertTrue(c.put("a/b", b"abc", etag="e")["skipped"])
        self.assertTrue(c.put("a/b", b"abc")["skipped"])
        self.assertEqual(c.put("a", b"abcd")["code"], "body_too_large")
        with self.assertRaises(w.WebDavError) as e:
            c.put("a", io.BytesIO(b"x"))
        self.assertEqual(e.exception.code, "missing_size")
        c.head = lambda key: {"ok": False}
        c.mkcol = lambda key: {"ok": False, "code": "provider_error", "status": 500}
        self.assertEqual(c.put("a/b", b"abc")["stage"], "ensure-parents")
        c.mkcol = lambda key: {"ok": True}
        c._request = lambda *a, **k: Resp(201, {"ETag": "n"})
        self.assertTrue(c.put("a/b/c", b"x")["ok"])
        c.head = lambda key: {"ok": True, "status": 200, "etag": "z", "size": 99}
        self.assertFalse(c.put("q", b"x")["skipped"])
        c.head = lambda key: {"ok": False}
        self.assertTrue(c.put("a", b"x")["ok"])
        for status, code in ((409, "conflict"), (412, "precondition_failed"),
                             (423, "locked"), (413, "body_too_large"),
                             (403, "forbidden")):
            c._request = lambda *a, _s=status, **k: Resp(_s)
            self.assertEqual(c.put("a", b"x")["code"], code)
        c._request = lambda *a, **k: Resp(500)
        self.assertEqual(c.put("a", b"x")["code"], "provider_error")
        def boom(*a, **k):
            raise OSError("net")
        c._request = boom
        self.assertEqual(c.put("a", b"x")["code"], "connection_error")
        c._request = lambda *a, **k: Resp(201)
        self.assertEqual(c.put("a", io.BytesIO(b"x"), size="1",
                               skip_identical=False)["ok"], True)
        self.assertEqual(c.put_resumable("a", b"x", 1)["ok"], True)

    def test_get_mkcol_delete(self):
        c = self.client()
        c._request = lambda *a, **k: Resp(404)
        self.assertEqual(c.get("a", io.BytesIO())["code"], "not_found")
        c._request = lambda *a, **k: Resp(403)
        self.assertEqual(c.get("a", io.BytesIO())["code"], "forbidden")
        body = b"abcdef"
        c._request = lambda *a, **k: Resp(206, {"Content-Length": "6"}, body=body)
        sink = io.BytesIO()
        self.assertEqual(c.get("a", sink, offset=2, resume=True),
                         {"ok": True, "size": 6, "offset": 6, "partial": True})
        c._request = lambda *a, **k: Resp(200, body=b"xy")
        self.assertEqual(c.get("a", io.BytesIO(), offset=5)["offset"], 2)
        c._request = lambda *a, **k: Resp(201)
        self.assertTrue(c.mkcol("a")["ok"])
        c._request = lambda *a, **k: Resp(405)
        self.assertEqual(c.mkcol("a")["code"], "method_not_allowed")
        c._request = lambda *a, **k: Resp(204)
        self.assertTrue(c.delete("a")["ok"])
        c._request = lambda *a, **k: Resp(404)
        self.assertEqual(c.delete("a")["code"], "not_found")
        c._request = lambda *a, **k: Resp(500)
        self.assertEqual(c.delete("a")["code"], "provider_error")
        with self.assertRaises(w.WebDavError) as e:
            c.head("../x")
        self.assertEqual(e.exception.code, "invalid_key")


if __name__ == "__main__":
    unittest.main()
