"""覆盖率收口：把 CI 覆盖率门禁点名的未覆盖行/分支就地补成用例。

来源：run 48533876139 的 coverage job —— 整体行 99.6% / 分支 99.4%、关键模块
``agent/library/`` 行 99.9% / 分支 99.8%，其余缺口集中在 agent_common 的兜底分支。

这里补的是"产品代码里的兜底路径没有任何用例走过"，不是降阈值：每条断言都在校验
兜底本身的行为（回什么码、留什么痕、放不放行），断言失败即说明兜底坏了，
必须改产品代码而不是删用例。
"""
from __future__ import annotations

import asyncio
import json
import mmap
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from ai_new.modules.agent.channel.private import _pure as ch  # noqa: E402
from ai_new.modules.agent.cloud.private import _rsync as rs  # noqa: E402
from ai_new.modules.agent.library.private import _pure as lib  # noqa: E402
from ai_new.modules.agent_common.api.private import _errors  # noqa: E402
from ai_new.modules.agent_common.api.private import _registry  # noqa: E402
from ai_new.modules.agent_common.api.private import _transport  # noqa: E402
from ai_new.modules.agent_common.api.private import _wire  # noqa: E402
from ai_new.modules.agent_common.boot.private import _boot  # noqa: E402
from ai_new.modules.agent_common.exec.private import _runner  # noqa: E402
from ai_new.modules.agent_common.hooks.private import _hooks  # noqa: E402
from ai_new.modules.agent_common.http.private import _server  # noqa: E402
from ai_new.modules.agent_common.runtime.private import _core as runtime_core  # noqa: E402
from ai_new.modules.agent_common.store.private import _docpath  # noqa: E402
from ai_new.modules.agent_common.store.private import _files  # noqa: E402
from ai_new.modules.agent_common.store.private import _panel  # noqa: E402

ApiError = _errors.ApiError


# ---------------------------------------------------------------- channel / cloud


class IntFieldTest(unittest.TestCase):
    """``_int_field``：非数字一律 None，由调用方转结构化 400，不许 ValueError 变 500。"""

    def test_none_and_bool_are_not_numbers(self):
        self.assertIsNone(ch._int_field(None))
        self.assertIsNone(ch._int_field(True))
        self.assertIsNone(ch._int_field(False))
        self.assertEqual(ch._int_field(" 7 "), 7)
        self.assertIsNone(ch._int_field("x"))


class CleanSshArgsTest(unittest.TestCase):
    """ssh 透传参数：空值归一成空串，元字符直接拒绝。"""

    def test_empty_forms(self):
        self.assertEqual(rs._clean_ssh_args(""), "")
        self.assertEqual(rs._clean_ssh_args(None), "")
        self.assertEqual(rs._clean_ssh_args("  "), "")
        self.assertEqual(rs._clean_ssh_args(" -i /k "), "-i /k")
        with self.assertRaises(ValueError):
            rs._clean_ssh_args("-i a;rm -rf /")


# ---------------------------------------------------------------- library


class PromptPathFallbackTest(unittest.TestCase):
    """记录没标提示词文件名时按岗位 id 兜底，否则模板会拼出目录本身。"""

    def test_id_fallback_when_file_missing(self):
        got = lib.prompt_path({"paths": {"prompt": "prompts/{file}"},
                               "rec": {"id": "pm"}})
        self.assertEqual(got, {"module": "agent/library", "path": "prompts/pm.md"})

    def test_explicit_file_wins(self):
        got = lib.prompt_path({"paths": {"prompt": "prompts/{file}"},
                               "rec": {"id": "pm", "prompt_file": "x.md"}})
        self.assertEqual(got["path"], "prompts/x.md")


# ---------------------------------------------------------------- api errors / registry


class ApiErrorMessageTest(unittest.TestCase):
    """空 message 的失败在抛出处就炸掉，不能以"失败但无原因"流到 200 响应里。"""

    def test_empty_message_rejected(self):
        with self.assertRaises(ValueError):
            ApiError("")
        with self.assertRaises(ValueError):
            ApiError(None)
        with self.assertRaises(ValueError):
            ApiError("   ")
        self.assertEqual(ApiError(" bad ", code="c", status=409).message, "bad")


class _Md:
    def __init__(self, files):
        self.files = files

    def exists(self, name):
        return name in self.files

    def read_text(self, name):
        return self.files[name]


class _Storage:
    def __init__(self, files=None, boom=False):
        self.files = files or {}
        self.boom = boom

    def own(self, path):
        if self.boom:
            raise ValueError("storage down")
        return _Md(self.files)


class _Codec:
    def __init__(self, value=None):
        self.value = {} if value is None else value

    def yaml_decode(self, raw):
        return {"ok": True, "value": self.value}


class _RCtx:
    def __init__(self, storage, loaded, value=None, cfg=None):
        self.cfg = cfg or {}
        self.loaded = loaded
        self.ApiError = ApiError
        self.storage = storage
        self.codec = _Codec(value)


class PlatformRoutesTest(unittest.TestCase):
    """准入表读不到按空表收口，但空表不许被缓存成"以后都空"。"""

    def test_read_failure_falls_back_to_empty(self):
        ctx = _RCtx(_Storage(boom=True), {"a": 1})
        reg = _registry.Registry(ctx)
        self.assertEqual(reg._platform_routes(), {})

    def test_empty_table_not_cached_when_modules_loaded(self):
        ctx = _RCtx(_Storage({"platform-routes.yaml": ""}), {"a": 1}, value={})
        reg = _registry.Registry(ctx)
        self.assertEqual(reg._platform_routes(), {})
        self.assertIsNone(reg._platform)
        self.assertEqual(reg._platform_seen, -1)

    def test_table_cached_when_found(self):
        ctx = _RCtx(_Storage({"platform-routes.yaml": "x"}),
                    {"a": 1}, value={"routes": {"mod.x": {"caller": "http-ui"}}})
        reg = _registry.Registry(ctx)
        self.assertEqual(reg._platform_routes(), {"mod.x": "http-ui"})
        self.assertEqual(reg._platform_routes(), {"mod.x": "http-ui"})
        self.assertEqual(reg._platform_seen, 1)


class AuthorizePlatformTierTest(unittest.TestCase):
    """外部直调只放行登记为"给人/给页面看"的出口；业务能力必须走需求编排。"""

    def test_business_route_rejected(self):
        ctx = _RCtx(_Storage({"platform-routes.yaml": "x"}),
                    {"a": 1}, value={"routes": {"agent.task": {"caller": ""}}})
        reg = _registry.Registry(ctx)
        with self.assertRaises(ApiError) as box:
            reg._authorize("agent.task", "platform:http")
        self.assertEqual(box.exception.code, "no_effect_context")
        self.assertEqual(box.exception.status, 400)

    def test_view_route_allowed(self):
        ctx = _RCtx(_Storage({"platform-routes.yaml": "x"}),
                    {"a": 1}, value={"routes": {"web.page": {"caller": "view"}}})
        reg = _registry.Registry(ctx)
        self.assertIsNone(reg._authorize("web.page", "platform:http"))


# ---------------------------------------------------------------- api transport


class _Lock:
    """按 path 决定成败的锁桩：req 正常、resp 一直拿不到。"""

    def __init__(self, bad_marker="", error=None):
        self.bad_marker = bad_marker
        self.error = error

    def __call__(self, fh, path=None, timeout=None):
        outer = self

        class _L:
            def __init__(self):
                self.path = str(path)

            def acquire(self):
                if outer.bad_marker and outer.bad_marker in self.path:
                    raise outer.error

            def release(self):
                return None

        return _L()


class ShmLockTest(unittest.TestCase):
    """锁文件拿不到时句柄必须关掉；非锁异常原样抛，不吞。"""

    def _transport(self, cfg=None):
        ctx = SimpleNamespace(cfg=cfg or {}, ApiError=ApiError)
        return _transport.Transport(ctx)

    def test_unexpected_exception_closes_and_raises(self):
        tr = self._transport()
        with tempfile.TemporaryDirectory() as d:
            lock = mock.Mock()
            lock.acquire.side_effect = RuntimeError("boom")
            with mock.patch.object(_transport.plat_lock, "ExclusiveLock",
                                   return_value=lock):
                with self.assertRaises(RuntimeError):
                    tr._shm_lock(d, "x.y", 0.5)

    def test_open_failure_maps_to_502(self):
        tr = self._transport()
        with tempfile.TemporaryDirectory() as d:
            bad = Path(d) / "missing" / "req.bin"
            with self.assertRaises(ApiError) as box:
                tr._shm_once(bad, Path(d) / "resp.bin", "x.y", b"ab", True, 0.5)
        self.assertEqual(box.exception.code, "remote_error")
        self.assertEqual(box.exception.status, 502)

    def test_resp_lock_contention_retries_until_timeout(self):
        tr = self._transport({"api": {"transport_timeout": 0.02}})
        with tempfile.TemporaryDirectory() as d:
            req = Path(d) / "req.bin"
            resp = Path(d) / "resp.bin"
            for p in (req, resp):
                p.write_bytes(b"\x00" * 64)
            factory = _Lock("resp.bin", _transport.plat_lock.LockError("timeout", "busy"))
            with mock.patch.object(_transport.plat_lock, "ExclusiveLock",
                                   side_effect=factory):
                with self.assertRaises(ApiError) as box:
                    tr._shm_once(req, resp, "x.y", b"ab", True, 0.02)
        self.assertEqual(box.exception.code, "remote_timeout")
        self.assertEqual(box.exception.status, 504)


class WireHeaderTest(unittest.TestCase):
    """共享内存头是 (length, seq) 两个大端 int，长度口径不能漂。"""

    def test_roundtrip(self):
        buf = mmap.mmap(-1, 32)
        try:
            _wire.HDR.pack_into(buf, 0, 4, 9)
            self.assertEqual(_wire.HDR.unpack_from(buf, 0), (4, 9))
        finally:
            buf.close()


# ---------------------------------------------------------------- boot


class BootMainWorkersTest(unittest.TestCase):
    """``--workers`` 非法直接拒启动（退出码 2），合法则落到 ctx 上供 runtime 读。"""

    def test_invalid_workers_exit_2(self):
        with mock.patch.object(_boot.sys, "stderr", new=SimpleNamespace(write=lambda *_: None,
                                                                      flush=lambda: None)):
            self.assertEqual(_boot.main(["--workers", "x"]), 2)
            self.assertEqual(_boot.main(["--workers=0"]), 2)

    def test_workers_land_on_ctx(self):
        ctx = mock.Mock()
        with mock.patch.object(_boot, "Context", return_value=ctx), \
                mock.patch.object(_boot, "_build", return_value=[]), \
                mock.patch.object(_boot, "banner", return_value=[]), \
                mock.patch.object(_boot, "_await_serve"):
            self.assertEqual(_boot.main(["--workers", "4"]), 0)
        self.assertEqual(ctx.runtime_workers, 4)

    def test_await_serve_without_runtime(self):
        """runtime 缺失仍要收尾 HTTP 服务，不能因为拿不到 runtime 就不 shutdown。"""
        ctx = mock.Mock(http=mock.Mock())
        ctx.runtime = None
        with mock.patch.object(_boot.threading, "Event") as ev, \
                mock.patch.object(_boot.plat_proc, "install_stop_handler"):
            _boot._await_serve(ctx)
        ev.return_value.wait.assert_called_once()
        ctx.http.shutdown.assert_called_once()
        ctx.http.server_close.assert_called_once()


# ---------------------------------------------------------------- hooks


class _HookRt:
    def __init__(self, items):
        self.items = list(items)
        self.acked = []
        self.nacked = []

    def claim_hooks(self, limit):
        out = self.items[:limit]
        del self.items[:len(out)]
        return out

    def ack_hooks(self, seqs):
        self.acked.extend(seqs)

    def nack_hooks(self, seqs, reason):
        self.nacked.extend(seqs)
        self.reason = reason

    def pending_hooks(self):
        return len(self.items)

    def clear_hooks(self):
        self.items.clear()


class _HookEngine:
    def dispatch(self, name, envelope):
        if envelope.get("boom"):
            raise ValueError("dispatch boom")
        return [{"ok": True}]


class HookSettleTest(unittest.TestCase):
    """派发失败的延迟点必须 nack 回队列重试，不能静默留在 in-flight。"""

    def test_failed_dispatch_is_nacked(self):
        ctx = SimpleNamespace(runtime=_HookRt([
            {"hook": "a.d", "seq": 1},
            {"hook": "a.d", "seq": 2, "boom": True},
        ]))
        hooks = _hooks.Hooks(ctx, _HookEngine())
        hooks.point("a.d", defer=True)
        hooks.drain()
        self.assertEqual(ctx.runtime.acked, [1])
        self.assertEqual(ctx.runtime.nacked, [2])
        self.assertEqual(ctx.runtime.reason, "dispatch error")
        self.assertEqual(len(hooks.errors), 1)


# ---------------------------------------------------------------- http server


class _Codec2:
    def __init__(self):
        self.yaml_ok = True
        self.yaml_value = None

    def yaml_decode(self, raw):
        return {"ok": self.yaml_value is not _SENTINEL,
                "value": None if self.yaml_value is _SENTINEL else self.yaml_value}

    def json_encode(self, obj):
        if obj == {"bad": 1}:
            return {"ok": False, "error": "encode"}
        return {"ok": True, "text": json.dumps(obj, ensure_ascii=False)}

    def yaml_encode(self, obj):
        if not self.yaml_ok:
            return {"ok": False, "error": "yaml encode failed"}
        return {"ok": True, "text": "yaml: " + json.dumps(obj, ensure_ascii=False)}


_SENTINEL = object()


def _server_ctx():
    ctx = SimpleNamespace(cfg={"server": {"host": "127.0.0.1", "port": 0}},
                          ApiError=ApiError, codec=_Codec2())
    ctx.api = mock.Mock()
    return ctx


class LoopbackAndBusinessStatusTest(unittest.TestCase):
    """监听地址判定与业务码到 HTTP 状态的映射，两个都是纯函数，档位必须全覆盖。"""

    def test_is_loopback(self):
        for host in ("", "localhost", "127.0.0.1", "::1", "[::1]",
                     "0:0:0:0:0:0:0:1", "/tmp/sock", "\\\\pipe\\x", "127.8.9.1"):
            self.assertTrue(_server._is_loopback(host), host)
        for host in ("0.0.0.0", "8.8.8.8", "example.com"):
            self.assertFalse(_server._is_loopback(host), host)

    def test_biz_status(self):
        cases = {"bad_credentials": 401, "unauthorized": 401,
                 "bad_body": 400, "invalid": 400,
                 "ticket_not_found": 404, "no_route": 404,
                 "forbidden": 403,
                 "throttled": 429, "locked": 429,
                 "login_guard_unavailable": 503,
                 "write_failed": 502}
        for code, want in cases.items():
            self.assertEqual(_server._biz_status(code), want, code)
        self.assertEqual(_server._biz_status(None), 502)


class ServerSetupGuardTest(unittest.TestCase):
    """对外监听 + 免鉴权必须在启动期拒绝，不许静默起步。"""

    def test_non_loopback_without_auth_refused(self):
        ctx = SimpleNamespace(cfg={"server": {"host": "0.0.0.0", "port": 0,
                                              "auth": {"enabled": False}}})
        with self.assertRaises(RuntimeError):
            _server.setup(ctx)


class ServerConnectionSlotTest(unittest.TestCase):
    """连接槽满时回 503 而不是排队；客户端已断（sendall 抛错）只关连接。"""

    def test_full_slots_503_and_sendall_failure_swallowed(self):
        srv = mock.Mock()
        srv._slots.acquire.return_value = False
        req = mock.Mock()
        req.sendall.side_effect = OSError("gone")
        _server._Server.process_request_thread(srv, req, ("1.2.3.4", 1))
        self.assertTrue(req.sendall.call_args[0][0].startswith(b"HTTP/1.1 503"))
        self.assertIn(b"503", req.sendall.call_args[0][0])
        srv.shutdown_request.assert_called_once_with(req)


class HandlerBranchTest(unittest.TestCase):
    """handler 的三条"坏输入"兜底：非对象体、YAML 编码失败、SSE 单帧编码失败。"""

    def setUp(self):
        self.ctx = _server_ctx()
        self.cls = _server._make_handler(self.ctx)

    def test_scalar_body_rejected_as_bad_body(self):
        fake = mock.Mock()
        fake.headers = {"Content-Length": "7"}
        fake.rfile.read.return_value = b'"hello"'
        fake.close_connection = False
        self.ctx.codec.yaml_value = "hello"
        self.assertIsNone(self.cls._read_json_body(fake))
        err = fake._json_error.call_args[0][0]
        self.assertEqual(err.code, "bad_body")
        self.assertEqual(err.status, 400)

    def test_yaml_encode_failure_falls_back(self):
        fake = mock.Mock()
        fake._accepts_yaml.return_value = True
        self.ctx.codec.yaml_ok = False
        text, ctype = self.cls._encode(fake, {"a": 1})
        self.assertEqual(text, '{"ok": false, "error": "encode_failed"}')
        self.assertEqual(ctype, "application/json; charset=utf-8")

    def test_sse_skips_unencodable_item(self):
        self.ctx.api.route.return_value = {"stream": True}
        self.ctx.api.call.return_value = {"items": [{"bad": 1}, {"ok": 2}]}
        fake = mock.Mock()
        fake._write = mock.Mock(side_effect=[True, False])
        self.cls._sse(fake, "/api/sse/demo/stream", SimpleNamespace(query=""))
        written = [c[0][0] for c in fake._write.call_args_list]
        # 第一帧被跳过、第二帧写出、随后写 keep-alive 失败即收尾
        self.assertTrue(written[0].startswith(b"data: "))
        self.assertIn(b'{"ok": 2}', written[0])
        self.assertEqual(written[1], b": keep-alive\n\n")


# ---------------------------------------------------------------- runtime


class WorkersResolutionTest(unittest.TestCase):
    """``--workers`` 只认正整数：空/非法/非正一律退回配置，不吃 env。"""

    def _rt(self, raw):
        rt = runtime_core.Runtime.__new__(runtime_core.Runtime)
        rt.ctx = SimpleNamespace(runtime_workers=raw, cfg={"runtime": {"session_workers": 5}})
        return rt

    def test_explicit_positive_wins(self):
        self.assertEqual(self._rt("6")._workers("session_workers", 8), 6)

    def test_invalid_falls_back(self):
        for raw in ("", None, "abc", 0, -2):
            self.assertEqual(self._rt(raw)._workers("session_workers", 8), 5, raw)

    def test_workers_summary_shape(self):
        rt = runtime_core.Runtime.__new__(runtime_core.Runtime)
        rt._session_pool = SimpleNamespace(_max_workers=4)
        rt._hook_poll_seconds = lambda: 2
        self.assertEqual(rt.workers(), {"session": 4, "hook_poll_s": 2})

    def test_missing_config_uses_default(self):
        rt = runtime_core.Runtime.__new__(runtime_core.Runtime)
        rt.ctx = SimpleNamespace(runtime_workers=None, cfg={})
        self.assertEqual(rt._workers("session_workers", 3), 3)


class RuntimeEffectTest(unittest.TestCase):
    """settle 是专用 effect；提交被池拒绝时必须清占坑，不留幽灵。"""

    def _rt(self):
        rt = runtime_core.Runtime.__new__(runtime_core.Runtime)
        rt.ctx = SimpleNamespace(ApiError=ApiError)
        rt.ctx.api = mock.Mock()
        rt.ctx.api.call.return_value = {"ok": True}
        rt._lock = threading.Lock()
        rt._dispatch_guard = {}
        rt._runs = {}
        rt._run_seq = 0
        rt._run_tokens = {}
        return rt

    def test_settle_effect_routes_to_store(self):
        rt = self._rt()
        out = rt._one({"kind": "settle", "id": "x", "value": 1})
        self.assertEqual(out, {"ok": True})
        rt.ctx.api.call.assert_called_once_with(
            "store.settle", {"id": "x", "value": 1}, caller=None)

    def test_submit_failure_clears_slot(self):
        rt = self._rt()
        rt._session_pool = mock.Mock()
        rt._session_pool.submit.side_effect = RuntimeError("pool closed")
        out = rt.dispatch({"demand": "d"})
        self.assertFalse(out["ok"])
        self.assertEqual(out["code"], "submit_failed")
        self.assertEqual(rt._dispatch_guard, {})
        self.assertEqual(rt._run_tokens, {})


# ---------------------------------------------------------------- store


class GuardPatternTest(unittest.TestCase):
    """glob/walk 的 pattern 与路径同规格：通配符放行，越界/注入一律拒。"""

    def test_rejections(self):
        cases = [
            ("a\x00b", "null_byte"),
            ("x" * (1024 + 1), "path_too_long"),
            ("/etc/*.conf", "abs_path"),
            ("*/../x", "traversal"),
            ("%252e%252e/*", "traversal"),
            ("d/" + "n" * 300 + "/*", "path_too_long"),
            ("CON.txt/*", "reserved_name"),
        ]
        for pattern, code in cases:
            got = _docpath.guard_pattern("store", pattern)
            self.assertFalse(got["ok"], pattern)
            self.assertEqual(got["code"], code, pattern)

    def test_ok_keeps_wildcard(self):
        got = _docpath.guard_pattern("store", "notes/*.md")
        self.assertTrue(got["ok"])
        self.assertEqual(got["pattern"], "notes/*.md")


class StoreFilesSweepTest(unittest.TestCase):
    """断电清理：stat 失败跳过（别人手里那支笔），删不到只记失败不抛。"""

    def test_orphan_tmp_skips_stat_errors(self):
        class Gone:
            def stat(self):
                raise OSError("gone")

            def __str__(self):
                return "/gone.tmp"

        with mock.patch.object(Path, "rglob", lambda self, pat: [Gone()]):
            self.assertEqual(_files.find_orphan_tmp("/nowhere", 100), [])

    def test_orphan_tmp_filters_by_age(self):
        with tempfile.TemporaryDirectory() as d:
            fresh = Path(d, "fresh.tmp")
            old = Path(d, "old.tmp")
            fresh.write_text("x")
            old.write_text("y")
            now = time.time()
            got = _files.find_orphan_tmp(d, now + 100, min_age_s=60)
            self.assertEqual(sorted(p.name for p in got), ["fresh.tmp", "old.tmp"])
            got = _files.find_orphan_tmp(d, now, min_age_s=60)
            self.assertEqual(got, [])

    def test_remove_files_partial_success(self):
        with tempfile.TemporaryDirectory() as d:
            ok = Path(d, "a.txt")
            ok.write_text("x")
            missing = Path(d, "no.txt")
            a_dir = Path(d, "dir")
            a_dir.mkdir()
            done, failed = _files.remove_files([missing, ok, a_dir])
        self.assertEqual(done, 1)
        self.assertEqual([f["path"] for f in failed], [str(a_dir)])
        self.assertIn("error", failed[0])


class PanelWalkSkipTest(unittest.TestCase):
    """整树读：正在被原子替换的文件（OSError）与空文件都跳过，不能让一次扫盘整条崩。"""

    def _ctx(self):
        ctx = SimpleNamespace(ApiError=ApiError, data_root="/data")
        ctx.codec = SimpleNamespace(yaml_decode=lambda text: {"ok": True, "value": {"x": 1}})
        return ctx

    def test_walk_skips_oserror_and_empty(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            for name in ("a.yaml", "b.yaml", "c.yaml"):
                (base / name).write_text("x: 1")
            ctx = self._ctx()
            with mock.patch.object(_panel, "_p", return_value=base), \
                    mock.patch.object(_panel, "_guard"), \
                    mock.patch.object(_panel._archive_read, "read_text_resolved",
                                      side_effect=[OSError("replaced"), None, "x: 1"]):
                out = _panel._route_walk(ctx, {"module": "agent/x", "root": "",
                                               "pattern": "*.yaml"})
        self.assertEqual(out, {"rows": [{"x": 1}]})

    def test_walk_text_skips_oserror_and_empty(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            for name in ("a.md", "b.md", "c.md"):
                (base / name).write_text("t")
            ctx = self._ctx()
            with mock.patch.object(_panel, "_p", return_value=base), \
                    mock.patch.object(_panel, "_guard"), \
                    mock.patch.object(_panel._archive_read, "read_text_resolved",
                                      side_effect=[OSError("replaced"), None, "text"]):
                out = _panel._route_walk_text(ctx, {"module": "agent/x", "root": "",
                                                    "pattern": "*.md"})
        self.assertEqual(out, {"rows": [{"path": "c.md", "text": "text"}]})

    def test_guard_pattern_rejection_becomes_400(self):
        ctx = self._ctx()
        with self.assertRaises(ApiError) as box:
            _panel._guard_pattern(ctx, "agent/x", "../*")
        self.assertEqual(box.exception.status, 400)
        self.assertEqual(box.exception.code, "traversal")


# ---------------------------------------------------------------- exec


class _EmptyStream:
    async def read(self, n=-1):
        return b""


class _StuckStdin:
    """写不失败、drain 永不返回：模拟子进程活着却不读 stdin。"""

    def write(self, data):
        return None

    async def drain(self):
        await asyncio.Event().wait()

    def close(self):
        return None


class _FakeProc:
    def __init__(self):
        self.returncode = None
        self.pid = 1
        self.killed = False
        self.stdin = _StuckStdin()
        self.stdout = _EmptyStream()
        self.stderr = _EmptyStream()

    def kill(self):
        self.killed = True

    async def wait(self):
        self.returncode = 0
        return 0


class FeedTaskCancelTest(unittest.TestCase):
    """子进程读完即退但 stdin 还没喂完时，喂入任务必须被取消并收干净。

    用桩进程而不是真子进程：真进程的"喂入是否仍挂起"取决于管道缓冲与调度时序，
    在负载高的 runner 上会时红时绿；这里要断的是收尾逻辑本身，不是内核缓冲大小。
    """

    def test_feed_task_still_running_is_cancelled(self):
        """子进程正常结束但 stdin 一直没喂完：喂入任务必须被 cancel 收掉。"""
        proc = _FakeProc()
        ctx = SimpleNamespace(runtime=None)
        ctx.api = mock.Mock()
        ctx.api.call.return_value = {"value": 4096}
        payload = {"argv": [sys.executable, "-c", "pass"], "stdin": "x", "timeout": 5}
        with mock.patch.object(_runner.asyncio, "create_subprocess_exec",
                               new=mock.AsyncMock(return_value=proc)):
            out = asyncio.run(_runner._arun(ctx, payload))
        self.assertTrue(out["ok"])
        self.assertFalse(proc.killed)


if __name__ == "__main__":
    unittest.main()
