"""Decode responses from the real control plane in the outbound node client.

Control plane RPC returns application/yaml. The only content type set by
_server.py is application/yaml; charset=utf-8. Early push_node_client
code used only json.loads, so remote nodes hit bad_payload on
nodes.push_register and push_heartbeat. A manual ledger probe made registration
appear successful but heartbeats never refreshed and TTL expiry marked
the node lost. On VPS 8788 both services including hive-node were active,
yet vps-entry stayed lost and last_seen for win-01 never advanced.

Verify JSON and YAML decoding, protocol errors on invalid payloads and one
stderr line each for failure and recovery so operators can diagnose retries.
"""
import contextlib
import io
import json
import sys
import unittest
import urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import push_node_client  # noqa: E402
from push_node_client import PushError, PushNodeClient  # noqa: E402


YAML_OK = """\
{ok: true, result: {ok: true, node: {id: win-01, role: executor, status: alive}},
 channel: push, effects: []}
"""


class _Resp:
    def __init__(self, body):
        self._body = body

    def read(self):
        return self._body.encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class _Opener:
    def __init__(self, bodies=None, error=None):
        self.bodies = list(bodies or [])
        self.error = error
        self.requests = []

    def open(self, req, timeout=None):
        self.requests.append(req)
        if self.error is not None:
            raise self.error
        body = self.bodies.pop(0) if self.bodies else ""
        return _Resp(body)


class DecodeTest(unittest.TestCase):
    """Decode real YAML responses from the control plane alongside legacy JSON."""

    def test_decode_accepts_yaml(self):
        data = PushNodeClient._decode(YAML_OK)
        self.assertIs(data["ok"], True)
        self.assertEqual(data["result"]["node"]["id"], "win-01")

    def test_decode_accepts_json(self):
        data = PushNodeClient._decode('{"ok": true, "result": {"ok": true}}')
        self.assertEqual(data["result"], {"ok": True})

    def test_decode_empty_body_is_empty_dict(self):
        self.assertEqual(PushNodeClient._decode("   "), {})

    def test_decode_garbage_raises_bad_payload(self):
        with self.assertRaises(PushError) as ctx:
            PushNodeClient._decode("{unclosed: [")
        self.assertEqual(ctx.exception.code, "bad_payload")

    def test_decode_non_mapping_yaml_is_empty_dict(self):
        # YAML allows top-level scalars but ledger operations need a dictionary. Reject scalars here.
        self.assertEqual(PushNodeClient._decode("just-a-scalar"), {})

    def test_register_survives_yaml_transport(self):
        """Verify that registration succeeds with YAML responses and avoids bad_payload."""
        opener = _Opener([YAML_OK])
        client = PushNodeClient("https://104.168.148.112:8788", "win-01", "tok",
                                endpoint="http://127.0.0.1:8790", opener=opener)
        res = client.register()
        self.assertTrue(client.registered)
        self.assertEqual(res["node"]["status"], "alive")
        self.assertEqual(opener.requests[0].get_header("X-node-token"), "tok")


class RunLoggingTest(unittest.TestCase):
    """Log one line per failure code and one on recovery while retaining backoff between attempts."""

    def _client(self, opener, **kw):
        return PushNodeClient("https://ctl:8788", "win-01", "tok", opener=opener,
                              backoff_base=0.0, interval=0.0, **kw)

    def test_failure_logged_once_per_code(self):
        opener = _Opener(error=urllib.error.URLError("boom"))
        client = self._client(opener)
        calls = {"n": 0}

        def stopped():
            calls["n"] += 1
            return calls["n"] > 2

        err = io.StringIO()
        with contextlib.redirect_stderr(err), _no_sleep():
            client.run(stopped=stopped)
        lines = [json.loads(x) for x in err.getvalue().splitlines() if x.strip()]
        self.assertEqual([x["event"] for x in lines], ["push_error"])
        self.assertEqual(lines[0]["code"], "network")
        self.assertEqual(client._last_error, "network")

    def test_recovery_logged_after_success(self):
        # First fail with URLError, then return valid YAML. Expect push_error followed by push_recovered.
        class _Flaky:
            def __init__(self):
                self.n = 0

            def open(self, req, timeout=None):
                self.n += 1
                if self.n == 1:
                    raise urllib.error.URLError("boom")
                return _Resp(YAML_OK)

        client = self._client(_Flaky())
        calls = {"n": 0}

        def stopped():
            calls["n"] += 1
            return calls["n"] > 2

        err = io.StringIO()
        with contextlib.redirect_stderr(err), _no_sleep():
            client.run(stopped=stopped)
        lines = [json.loads(x) for x in err.getvalue().splitlines() if x.strip()]
        self.assertEqual([x["event"] for x in lines], ["push_error", "push_recovered"])
        self.assertIsNone(client._last_error)


class _no_sleep:
    """Remove actual backoff delays by replacing sleep in push_node_client."""

    def __enter__(self):
        self._orig = push_node_client.time.sleep
        push_node_client.time.sleep = lambda *_a, **_k: None
        return self

    def __exit__(self, *exc):
        push_node_client.time.sleep = self._orig
        return False


if __name__ == "__main__":
    unittest.main()