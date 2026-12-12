"""节点出站客户端必须能解真实控制面的响应体。

契约来源：控制面 RPC 统一回 ``application/yaml``（``_server.py`` 里只有
``send_header("Content-Type", "application/yaml; charset=utf-8")``），而
``push_node_client`` 早期只写 ``json.loads``，于是跨机部署时节点在
``nodes.push_register``/``push_heartbeat`` 上全程 ``bad_payload`` 失败：注册看似
成功过一次（手工探针写过台账），但心跳永远不刷新，节点在 TTL 后变 ``lost``
（🔴 实测：VPS 8788 + ``hive-node`` 两个单元都 active，台账里 ``vps-entry`` 恒为
lost，``win-01`` 的 last_seen 不推进）。

这里锁三件事：响应体 JSON/YAML 双解；解不开按协议错上报；失败与恢复各落一行
stderr，保证节点能被排障（不再静默重试）。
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
    """响应体解码：真实控制面回 YAML，历史客户端只认 JSON。"""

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
        # YAML 允许标量顶层；台账操作要 dict，别把标量当数据往下传。
        self.assertEqual(PushNodeClient._decode("just-a-scalar"), {})

    def test_register_survives_yaml_transport(self):
        """端到端回归：YAML 响应也能完成注册，不再 bad_payload。"""
        opener = _Opener([YAML_OK])
        client = PushNodeClient("https://104.168.148.112:8788", "win-01", "tok",
                                endpoint="http://127.0.0.1:8790", opener=opener)
        res = client.register()
        self.assertTrue(client.registered)
        self.assertEqual(res["node"]["status"], "alive")
        self.assertEqual(opener.requests[0].get_header("X-node-token"), "tok")


class RunLoggingTest(unittest.TestCase):
    """心跳循环：失败按码落一行、恢复也落一行，其余继续退避。"""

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
        # 第一轮失败（URLError），第二轮回 YAML 成功：应依次记 push_error、push_recovered。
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
    """把 push_node_client 里的 sleep 置零，避免用例真的等退避。"""

    def __enter__(self):
        self._orig = push_node_client.time.sleep
        push_node_client.time.sleep = lambda *_a, **_k: None
        return self

    def __exit__(self, *exc):
        push_node_client.time.sleep = self._orig
        return False


if __name__ == "__main__":
    unittest.main()