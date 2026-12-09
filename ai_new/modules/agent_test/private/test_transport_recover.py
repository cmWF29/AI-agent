"""通道的断线/重启语义：对端下电、重新拉起、热重载绑定。

通道是跨进程调用的地基，最怕两种"看起来成功"：
- 对端没了，客户端却拿到空回执当成功；
- 对端重启了，客户端还抱着旧连接，之后的调用全部超时。
这里用真实 unix socket 监听验证，不用假 socket。
"""
import socket
import sys
import tempfile
import time
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from ai_new.modules.agent_common.api.private import _serve, _transport  # noqa: E402
from ai_new.modules.agent_common.codec.private import _codec  # noqa: E402


class _Storage:
    def __init__(self, record):
        self.record = record

    def exists(self, rel):
        return self.record is not None

    def read_text(self, rel):
        return yaml.safe_dump(self.record or {}, allow_unicode=True, sort_keys=False)

    def own(self, anchor):
        return self


class _Api:
    def __init__(self, routes=None):
        self.routes = routes or {}

    def call(self, name, payload=None, caller=None, direct=False):
        fn = self.routes.get(name)
        if fn is None:
            raise LookupError("路由未注册: %s" % name)
        return fn(payload or {})


class _Ctx:
    class ApiError(Exception):
        def __init__(self, msg, code="", status=400):
            super().__init__(msg)
            self.code = code
            self.status = status

    def __init__(self, bindings=None):
        self.storage = _Storage(bindings)
        self.cfg = {"server": {"token": ""}, "api": {"transport_timeout": 2}}
        self.root = ROOT
        self.codec = _codec
        self.api = _Api()
        self.config = {}


def _bindings(path):
    return {"default": {"kind": "unix"},
            "listen": {"unix": {"path": path}},
            "routes": {"ops.*": {"kind": "unix"}}}


def _free_port():
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


class NormalTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = str(Path(self.tmp.name) / "api.sock")
        self.server = None

    def _up(self):
        server_ctx = _Ctx()
        server_ctx.api.routes = {"ops.ping": lambda p: {"pong": p.get("n")}}
        self.server = _serve.Server(server_ctx)
        self.server.start({"unix": {"path": self.path}}, {"unix"})
        return self.server

    def _down(self):
        if self.server is not None:
            self.server.stop()
            self.server = None

    def test_roundtrip_while_up(self):
        self._up()
        self.addCleanup(self._down)
        client = _transport.Transport(_Ctx(_bindings(self.path)))
        self.assertEqual(client.send("ops.ping", {"n": 1}, lambda c, p: {"local": 1}),
                         {"pong": 1})


class FaultTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = str(Path(self.tmp.name) / "api.sock")

    def test_dead_peer_is_an_error_not_empty_success(self):
        """对端不存在时不许静默返回空回执——那会让上游把"没送达"记成"已完成"。"""
        client = _transport.Transport(_Ctx(_bindings(self.path)))
        with self.assertRaises(Exception) as caught:
            client.send("ops.ping", {"n": 1}, lambda c, p: {"local": 1})
        self.assertNotIsInstance(caught.exception, SystemExit)
        self.assertTrue(str(caught.exception), "错误必须带原因，不能是空异常")

    def test_timeout_is_bounded(self):
        """对端在但不回：必须按 transport_timeout 掐断，不能无限挂。"""
        import threading
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.bind(self.path)
        sock.listen(1)

        def accept_and_hold():
            conn, _ = sock.accept()
            time.sleep(3)
            conn.close()

        threading.Thread(target=accept_and_hold, daemon=True).start()
        client = _transport.Transport(_Ctx(_bindings(self.path)))
        started = time.time()
        with self.assertRaises(Exception):
            client.send("ops.ping", {"n": 1}, lambda c, p: {"local": 1})
        self.assertLess(time.time() - started, 2.5, "超时没生效，调用方被挂住")
        sock.close()


class PoweroffTest(unittest.TestCase):
    """对端下电：进行中的调用必须失败返回，而不是把进程一起带走。"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = str(Path(self.tmp.name) / "api.sock")

    def test_peer_poweroff_mid_call_raises(self):
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.bind(self.path)
        sock.listen(1)

        def accept_then_die():
            conn, _ = sock.accept()
            conn.close()          # 收到后立刻"下电"
            sock.close()

        import threading
        threading.Thread(target=accept_then_die, daemon=True).start()
        client = _transport.Transport(_Ctx(_bindings(self.path)))
        with self.assertRaises(Exception) as caught:
            client.send("ops.ping", {"n": 2}, lambda c, p: {"local": 1})
        self.assertTrue(str(caught.exception), "对端下电必须报出原因，不能是空异常")


class RecoverTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = str(Path(self.tmp.name) / "api.sock")
        self.server = None

    def _up(self, tag):
        server_ctx = _Ctx()
        server_ctx.api.routes = {"ops.ping": lambda p: {"pong": p.get("n"), "tag": tag}}
        self.server = _serve.Server(server_ctx)
        self.server.start({"unix": {"path": self.path}}, {"unix"})
        return self.server

    def test_same_client_survives_peer_restart(self):
        """对端重启后，同一个客户端实例的下一次调用必须重新连上，不是抱着旧 socket 超时。"""
        self._up("old")
        self.addCleanup(lambda: self.server and self.server.stop())
        client = _transport.Transport(_Ctx(_bindings(self.path)))
        self.assertEqual(client.send("ops.ping", {"n": 1}, lambda c, p: {"local": 1})["tag"], "old")

        self.server.stop()
        time.sleep(0.2)
        self.server = None
        self._up("new")
        got = client.send("ops.ping", {"n": 2}, lambda c, p: {"local": 1})
        self.assertEqual(got["tag"], "new", "重启后没重连上，调用落到了旧连接")

    def test_reload_picks_up_new_bindings(self):
        """绑定文件被重写（部署换了通道）后 reload 一次即生效，不用重启进程。"""
        self._up("unix")
        self.addCleanup(lambda: self.server and self.server.stop())
        ctx = _Ctx(_bindings(self.path))
        client = _transport.Transport(ctx)
        self.assertEqual(client.kind_for("ops.ping")[0], "unix")
        ctx.storage.record = {"default": {"kind": "direct"}, "routes": {}}
        client.reload()
        self.assertEqual(client.kind_for("ops.ping")[0], "direct", "reload 没读到新绑定")

    def test_direct_survives_peer_gone(self):
        """没有对端也要能走直连：单机模式下通道绑定退化为进程内调用。"""
        client = _transport.Transport(_Ctx({"default": {"kind": "direct"}, "routes": {}}))
        self.assertEqual(client.send("ops.ping", {"n": 3}, lambda c, p: {"local": p["n"]}),
                         {"local": 3})


if __name__ == "__main__":
    unittest.main()
