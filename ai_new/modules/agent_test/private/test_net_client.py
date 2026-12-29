"""Test outbound URL and message normalization, HTTP status lines, chunked responses, retries and incremental SSE."""
from __future__ import annotations

import asyncio
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from ai_new.modules.agent_common.net.private import _client as n  # noqa: E402


class Reader:
    def __init__(self, lines, body=b""):
        self.lines = list(lines)
        self.body = body

    async def readline(self):
        return self.lines.pop(0) if self.lines else b""

    async def readexactly(self, size):
        out, self.body = self.body[:size], self.body[size:]
        return out

    async def read(self):
        out, self.body = self.body, b""
        return out


class ChunkReader:
    """Feed HTTP chunks with readline for lengths and CRLF and readexactly for bodies."""
    def __init__(self, lines, chunks):
        self.lines = list(lines)
        self.chunks = list(chunks)

    async def readline(self):
        return self.lines.pop(0) if self.lines else b""

    async def readexactly(self, size):
        data = self.chunks.pop(0)
        if len(data) != size:
            raise IOError("chunk size mismatch")
        return data


class Writer:
    def __init__(self, close_error=None):
        self.data = b""
        self.close_error = close_error
        self.closed = False

    def write(self, data):
        self.data += data

    async def drain(self):
        pass

    def close(self):
        self.closed = True
        if self.close_error:
            raise self.close_error

    async def wait_closed(self):
        pass


class Api:
    def __init__(self, config=0, decode=None):
        self.config = config
        self.decode = decode or (lambda text: {"ok": True, "value": {"choices": []}})
        self.calls = []

    def call(self, name, payload, caller=None):
        self.calls.append((name, payload, caller))
        if name == "config.get":
            return {"value": self.config}
        return self.decode(payload["text"])


class Ctx:
    def __init__(self):
        self.api = Api()


class NetClientTest(unittest.TestCase):

    def test_request_deadline_status_and_wire(self):
        def pair(status):
            return Reader([b"HTTP/1.1 " + str(status).encode() + b" reply\r\n", b"\r\n"], b"body"), Writer()

        async def run():
            for request in (n.arequest, n.arequest_stream):
                with mock.patch.object(n, "_open") as opened:
                    for url, options in (("file:///fixture", {}), ("http://h:bad", {}),
                                         ("https://h", dict(headers={"Example": "multiple\nlines"}))):
                        self.assertEqual((await request(Ctx(), url, **options))["code"], "bad_request")
                    opened.assert_not_called()
            for first, second in ((503, 200), (503, 503), (400, 200)):
                pairs = [pair(first), pair(second)]
                with mock.patch.object(n, "_open", side_effect=pairs) as opened, mock.patch.object(n, "_backoff", mock.AsyncMock()):
                    reply = await n.arequest(Ctx(), "http://h:8080/", headers={"host": "unused"}, retries=1)
                expected = second if first == 503 else first
                self.assertEqual((reply["ok"], reply["status"], reply["body"]), (expected == 200, expected, b"body"))
                self.assertEqual(opened.await_count, 2 if first == 503 else 1)
                self.assertEqual(pairs[0][1].data.lower().count(b"host:"), 1)
                self.assertIn(b"Host: h:8080", pairs[0][1].data)
            reader, writer = pair(200)
            writer.drain = asyncio.Event().wait
            writer.wait_closed = asyncio.Event().wait
            with mock.patch.object(n, "_open", return_value=(reader, writer)):
                reply = await n.arequest(Ctx(), "http://h/", timeout=0.02)
            self.assertFalse(reply["ok"])
            self.assertTrue(writer.closed)
        asyncio.run(run())

    def test_stream(self):
        ctx = Ctx()
        ctx.api = Api(config=2, decode=lambda text: {"ok": True, "value": {"choices": [{"delta": {"content": "x"}}]}})
        self.assertEqual(asyncio.run(n.arequest_stream(ctx, "")), {"ok": False, "error": "Missing URL.", "code": "bad_request"})
        self.assertEqual(asyncio.run(n.arequest_stream(ctx, "http://h", body=1))["code"], "bad_body")
        self.assertEqual(asyncio.run(n.arequest_stream(ctx, "http:///x"))["code"], "bad_request")
        lines = [b"data: {}\n", b"\n", b": comment\n", b"data: [DONE]\n", b""]
        writer = Writer()
        with mock.patch.object(n, "_open", mock.AsyncMock(return_value=(Reader(lines), writer))), \
                mock.patch.object(n, "_read_status", mock.AsyncMock(return_value=(200, {}))):
            out = asyncio.run(n.arequest_stream(ctx, "http://h"))
        self.assertTrue(out["ok"])
        self.assertEqual(len(out["items"]), 1)
        self.assertEqual(out["items"][0]["choices"][0]["delta"]["content"], "x")
        self.assertEqual(out["raw"], "data: {}")
        ctx.api = Api(config=0, decode=lambda text: {"ok": True, "value": []})
        pair = (Reader([b"data: []\n", b""]), Writer(close_error=ValueError("x")))
        with mock.patch.object(n, "_open", mock.AsyncMock(return_value=pair)), \
                mock.patch.object(n, "_read_status",
                                  mock.AsyncMock(return_value=(200, {}))):
            out = asyncio.run(n.arequest_stream(ctx, "http://h"))
        self.assertEqual(out["code"], "invalid_stream")
        self.assertNotIn("items", out)
        now = {"choices": [{"delta": {"content": "y"}}]}
        ctx.api = Api(config=0, decode=lambda text: {"ok": True, "value": now})
        pair = (Reader([b"data: {}\n", b""]), Writer())
        with mock.patch.object(n, "_open", mock.AsyncMock(return_value=pair)), \
                mock.patch.object(n, "_read_status",
                                  mock.AsyncMock(return_value=(200, {}))):
            out = asyncio.run(n.arequest_stream(ctx, "http://h"))
        self.assertEqual(out["items"][0]["choices"][0]["delta"]["content"], "y")

    def test_long_generation_archives_the_last_event_and_reply(self):
        import json
        ctx = Ctx()
        ctx.api = Api(config=4000, decode=lambda text: {"ok": True, "value": json.loads(text)})
        lines = [b'{"done":false}\n'] * 4001 + [b'{"message":{"content":"tail"},"done":true}\n']
        with mock.patch.object(n, "_open", mock.AsyncMock(return_value=(Reader(lines), Writer()))), \
                mock.patch.object(n, "_read_status", mock.AsyncMock(return_value=(200, {}))):
            out = asyncio.run(n.arequest_stream(ctx, "http://h/api/chat"))
        self.assertEqual(len(out["items"]), 4002)
        self.assertEqual([json.loads(line) for line in out["raw"].splitlines()], out["items"])

    def test_native_done_returns_without_waiting_for_eof(self):
        ctx = Ctx()
        ctx.api = Api(decode=lambda text: {"ok": True, "value": {"done": True}})
        reader = mock.Mock()
        reader.readline = mock.AsyncMock(side_effect=[b'{"done":true}\\n', AssertionError("Waited for EOF")])
        with mock.patch.object(n, "_open", mock.AsyncMock(return_value=(reader, Writer()))), \
                mock.patch.object(n, "_read_status", mock.AsyncMock(return_value=(200, {}))):
            out = asyncio.run(n.arequest_stream(ctx, "http://h/api/chat"))
        self.assertTrue(out["ok"])
        self.assertEqual(reader.readline.await_count, 1)
        timing = out["timing_ms"]
        phases = ("prior_attempts", "connect", "send_to_headers", "headers_to_first_event", "first_event_to_end")
        self.assertAlmostEqual(sum(timing[k] for k in phases), timing["total_to_end"], delta=0.005)
        self.assertGreaterEqual(timing["close"], 0)

    def test_stream_bad_json_and_retry(self):
        ctx = Ctx()
        ctx.api = Api(config=0, decode=lambda text: {"ok": False})
        lines = [b"data: bad\n", b""]
        with mock.patch.object(n, "_open", mock.AsyncMock(return_value=(Reader(lines), Writer()))), \
                mock.patch.object(n, "_read_status", mock.AsyncMock(return_value=(200, {}))):
            out = asyncio.run(n.arequest_stream(ctx, "http://h"))
        self.assertEqual(out["code"], "invalid_stream")
        self.assertNotIn("items", out)
        calls = [OSError("no"), (Reader([], b""), Writer())]

        async def open_(*a):
            item = calls.pop(0)
            if isinstance(item, Exception):
                raise item
            return item

        with mock.patch.object(n, "_open", side_effect=open_), \
                mock.patch.object(n.asyncio, "sleep", mock.AsyncMock()), \
                mock.patch.object(n, "_read_status", mock.AsyncMock(return_value=(200, {}))):
            out = asyncio.run(n.arequest_stream(ctx, "http://h", retries=1))
        self.assertTrue(out["ok"])

    def test_sync_wrappers(self):
        ctx = Ctx()
        loop = asyncio.new_event_loop()
        self.addCleanup(loop.close)
        ctx.api._ensure_loop = mock.Mock(return_value=loop)

        def submit(coro, target):
            future = loop.create_future()
            future.set_result(loop.run_until_complete(coro))
            self.assertIs(target, loop)
            return future

        payload = dict(headers={"Accept": "application/json"}, body=b"reader", timeout=9, retries=2)
        stream = dict(headers={"Accept": "text/event-stream"}, body=b"events", timeout=7, retries=1)
        with mock.patch.object(n.asyncio, "run_coroutine_threadsafe", side_effect=submit) as run, \
                mock.patch.object(n, "arequest", return_value="plain") as request, \
                mock.patch.object(n, "arequest_stream", return_value="stream") as events:
            self.assertEqual(n.request(ctx, "http://h/plain", **payload), "plain")
            self.assertEqual(n.request_stream(ctx, "http://h/events", **stream), "stream")
            request.assert_awaited_once_with(ctx, "http://h/plain", method="GET", **payload)
            events.assert_awaited_once_with(ctx, "http://h/events", method="POST", **stream)
            self.assertEqual(run.call_count, 2)

class NetRoutesTest(unittest.TestCase):
    def test_setup_and_routes(self):
        from ai_new.modules.agent_common import net
        registered = {}

        class Reg:
            def register(self, name, fn, desc=None, module=None, **kwargs):
                registered[name] = fn

        ctx = Ctx()
        ctx.api = Reg()
        self.assertTrue(net.setup(ctx))
        self.assertEqual(sorted(registered), ["net.mcp_call", "net.request", "net.request_stream"])
        with mock.patch.object(n, "arequest", mock.AsyncMock(return_value={"ok": True})) as areq, \
                mock.patch.object(n, "arequest_stream", mock.AsyncMock(return_value={"ok": True})) as astream:
            self.assertTrue(asyncio.run(registered["net.request"](ctx, {"url": "u"}))["ok"])
            self.assertEqual(areq.call_args.kwargs["method"], "GET")
            self.assertEqual(areq.call_args.kwargs["headers"], {})
            self.assertTrue(asyncio.run(registered["net.request_stream"](ctx, {"url": "u"}))["ok"])
            self.assertEqual(astream.call_args.kwargs["method"], "POST")
            self.assertIsNone(astream.call_args.kwargs["stop_when"])

    def test_module_wrappers_delegate(self):
        from ai_new.modules.agent_common import net
        ctx = Ctx()
        with mock.patch.object(n, "request", mock.Mock(return_value="r")) as req, \
                mock.patch.object(n, "request_stream", mock.Mock(return_value="s")) as stream:
            self.assertEqual(net.request(ctx, "u", method="POST"), "r")
            self.assertEqual(req.call_args.kwargs["method"], "POST")
            self.assertEqual(net.request_stream(ctx, "u"), "s")
            self.assertIsNone(stream.call_args.kwargs["timeout"])


if __name__ == "__main__":
    unittest.main()
