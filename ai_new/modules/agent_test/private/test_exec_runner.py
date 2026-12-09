"""进程执行：虚拟路径、bwrap 组装、argv/命令探测、超时/打断、Job Object 与错误收口。"""
from __future__ import annotations

import asyncio
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from ai_new.modules.agent_common.exec.private import _runner as r  # noqa: E402


class Reader:
    def __init__(self, lines):
        self.lines = list(lines)

    async def read(self, n=-1):
        return self.lines.pop(0) if self.lines else b""


class Writer:
    def __init__(self, fail=False):
        self.fail = fail
        self.data = b""
        self.closed = False

    def write(self, data):
        if self.fail:
            raise BrokenPipeError("x")
        self.data += data

    async def drain(self):
        if self.fail:
            raise BrokenPipeError("x")

    def close(self):
        self.closed = True


class Proc:
    def __init__(self, code=0, out=None, err=None, hang=False):
        self.returncode = None if hang else code
        self._code = code
        self.stdout = Reader(out or [])
        self.stderr = Reader(err or [])
        self.stdin = Writer()
        self.pid = 1
        self.killed = False

    async def wait(self):
        if self.returncode is None:
            self.returncode = self._code
        return self.returncode

    def kill(self):
        self.killed = True
        self.returncode = -9


class Runtime:
    def __init__(self, cancelled=False):
        self.parts = []
        self._cancelled = cancelled

    def stream_put(self, key, piece):
        self.parts.append((key, piece))

    def cancelled(self, key, since):
        return self._cancelled


class Api:
    def __init__(self, chars=10):
        self.chars = chars

    def call(self, name, payload=None, caller=None):
        return {"value": self.chars}


class Ctx:
    def __init__(self):
        self.runtime = Runtime()
        self.api = Api()


class ExecTest(unittest.TestCase):
    def test_virtual_path(self):
        self.assertEqual(r._virtual_path("/a/../b", "x")[1], "x 含越界片段")
        self.assertEqual(r._virtual_path("/a\x00", "x")[1], "x 含空字节")
        self.assertEqual(r._virtual_path("a", "x")[1], "x 必须是绝对路径")
        self.assertEqual(r._virtual_path("/", "x")[1], "x 归一后不是有效路径")
        self.assertEqual(r._virtual_path("/a/./b", "x")[0], "/a/b")

    @mock.patch.object(r.shutil, "which", return_value="/bwrap")
    def test_bwrap_command(self, _which):
        self.assertEqual(r._bwrap_command({}, ""), ([], None))
        base = {"engine": "bwrap", "root": os.path.join(tempfile.gettempdir(), "r"),
                "mount": "/w", "cwd": "/w"}
        with mock.patch.object(r.shutil, "which", return_value=None):
            self.assertEqual(r._bwrap_command({"sandbox": {"engine": "bwrap"}}, "")[1],
                             "bwrap 不在 PATH，强档隔离不可用")
        with mock.patch.object(r.shutil, "which", return_value="/bwrap"):
            with mock.patch.object(r.Path, "mkdir"):
                self.assertIn("root/mount/cwd", r._bwrap_command({"sandbox": dict(base, root="")}, "")[1])
        self.assertIn("非根", r._bwrap_command({"sandbox": dict(base, root="/")}, "")[1])
        self.assertIn("mount", r._bwrap_command({"sandbox": dict(base, mount="rel")}, "")[1])
        self.assertIn("cwd", r._bwrap_command({"sandbox": dict(base, cwd="/x")}, "")[1])
        with tempfile.TemporaryDirectory() as d:
            root = os.path.join(d, "root")
            good = dict(base, root=root)
            with mock.patch.object(r.shutil, "which", return_value="/bwrap"):
                with mock.patch.object(r.Path, "mkdir", side_effect=OSError("x")):
                    self.assertIn("不可创建", r._bwrap_command({"sandbox": good}, "")[1])
                bad = dict(good, binds=[{}])
                self.assertIn("不完整", r._bwrap_command({"sandbox": bad}, "")[1])
                bad = dict(good, binds=[{"src": root, "dst": "/other"}])
                self.assertIn("越出", r._bwrap_command({"sandbox": bad}, "")[1])
                bad = dict(good, binds=[{"src": os.path.join(tempfile.gettempdir(), "outside-bind"),
                                          "dst": "/w/etc"}])
                self.assertIn("bind 源越出", r._bwrap_command({"sandbox": bad}, "")[1])
                with mock.patch.object(r.Path, "resolve",
                                       side_effect=[Path(root), OSError("x")]):
                    self.assertIn("源不可用", r._bwrap_command({"sandbox": good}, "")[1])
                bad = dict(good, binds=[{"src": root, "dst": "/w/a/b"}])
                with mock.patch.object(r.Path, "mkdir", side_effect=[None, OSError("x")]):
                    self.assertIn("源不可用", r._bwrap_command({"sandbox": bad}, "")[1])
            args, err = r._bwrap_command({"sandbox": bad}, "")
            self.assertIsNone(err)
            self.assertIn("/w/a", args)
            self.assertIn("TMPDIR=/tmp", args)

    def test_arun_validation(self):
        self.assertEqual(asyncio.run(r._arun(Ctx(), {"argv": []}))["code"], "no_argv")
        with mock.patch.object(r.shutil, "which", return_value=None):
            self.assertEqual(asyncio.run(r._arun(Ctx(), {"argv": ["x"]}))["code"],
                             "command_not_found")
        self.assertEqual(asyncio.run(r._arun(Ctx(), {"argv": ["x"],
            "sandbox": {"engine": "bwrap"}}))["code"], "sandbox_unavailable")

    def test_arun_real_and_stdin(self):
        ctx = Ctx()
        out = asyncio.run(r._arun(ctx, {"argv": [sys.executable, "-c",
                                                 "print('hi')"]}))
        self.assertTrue(out["ok"])
        self.assertEqual(out["out"], "hi\n")
        out = asyncio.run(r._arun(ctx, {"argv": [sys.executable, "-c",
                                                 "import sys; sys.stdout.write(sys.stdin.read())"],
                                        "stdin": "abc"}))
        self.assertEqual(out["out"], "abc")

    def test_child_that_never_reads_stdin_still_times_out(self):
        """子进程不读 stdin 时，喂数据不能把超时看护挡住（R-10）。

        10MB stdin 远大于管道缓冲：旧实现 await drain 会一直挂着，timeout 根本不生效。
        """
        ctx = Ctx()
        started = time.time()
        out = asyncio.run(r._arun(ctx, {
            "argv": [sys.executable, "-c", "import time; time.sleep(3)"],
            "stdin": "x" * (10 * 1024 * 1024), "timeout": 1}))
        self.assertLess(time.time() - started, 3.0, "喂 stdin 不能阻塞超时看护")
        self.assertEqual(out.get("killed"), "timeout")

    def test_arun_timeout_and_cancel(self):
        ctx = Ctx()
        hang = Proc(hang=True)
        hang.wait = mock.AsyncMock(side_effect=asyncio.TimeoutError)
        with mock.patch.object(r.asyncio, "create_subprocess_exec", mock.AsyncMock(return_value=hang)), \
                mock.patch.object(r.time, "time", side_effect=[0, 10, 10]):
            out = asyncio.run(r._arun(ctx, {"argv": [sys.executable], "timeout": 1}))
        self.assertEqual(out["killed"], "timeout")
        ctx.runtime = Runtime(cancelled=True)
        hang2 = Proc(hang=True)
        hang2.wait = mock.AsyncMock(side_effect=asyncio.TimeoutError)
        with mock.patch.object(r.asyncio, "create_subprocess_exec", mock.AsyncMock(return_value=hang2)), \
                mock.patch.object(r.time, "time", side_effect=[0, 0, 0]):
            out = asyncio.run(r._arun(ctx, {"argv": [sys.executable], "cancel": {"key": "k"}}))
        self.assertEqual(out["killed"], "cancelled")

    def test_arun_spawn_and_winjob(self):
        ctx = Ctx()
        with mock.patch.object(r.asyncio, "create_subprocess_exec", mock.AsyncMock(side_effect=OSError("x"))):
            self.assertEqual(asyncio.run(r._arun(ctx, {"argv": [sys.executable]}))["code"], "spawn_failed")
        with mock.patch.object(r._winjob, "ready", return_value=False):
            self.assertEqual(asyncio.run(r._arun(ctx, {"argv": [sys.executable],
                "sandbox": {"engine": "winjob"}}))["code"], "sandbox_unavailable")
        with mock.patch.object(r._winjob, "ready", return_value=True), \
                mock.patch.object(r._winjob, "Job", side_effect=r._winjob.JobError("job", "x")):
            self.assertEqual(asyncio.run(r._arun(ctx, {"argv": [sys.executable],
                "sandbox": {"engine": "winjob"}}))["code"], "sandbox_unavailable")
        job = mock.Mock()
        job.assign.return_value = False
        with mock.patch.object(r._winjob, "ready", return_value=True), \
                mock.patch.object(r._winjob, "Job", return_value=job), \
                mock.patch.object(r.asyncio, "create_subprocess_exec",
                                  mock.AsyncMock(return_value=Proc())):
            out = asyncio.run(r._arun(ctx, {"argv": [sys.executable],
                "sandbox": {"engine": "winjob"}}))
        self.assertEqual(out["code"], "sandbox_assign_failed")

    def test_arun_error_cap_and_stream(self):
        ctx = Ctx()
        with mock.patch.object(r.asyncio, "create_subprocess_exec",
                               mock.AsyncMock(return_value=Proc(code=2, err=[b"boom\n"]))):
            out = asyncio.run(r._arun(ctx, {"argv": [sys.executable]}))
        self.assertEqual(out["error"], "boom")
        self.assertFalse(out["ok"])
        with mock.patch.object(r.asyncio, "create_subprocess_exec",
                               mock.AsyncMock(return_value=Proc(out=[b"a\n"])), ):
            out = asyncio.run(r._arun(ctx, {"argv": [sys.executable], "stream_key": "k"}))
        self.assertEqual(ctx.runtime.parts, [("k", "a\n")])

    def test_arun_output_cap_truncates_and_reports(self):
        """输出超限：只留上限内的部分，如实回带 truncated 与丢弃量；进程本身照常跑完。"""
        ctx = Ctx()
        out = asyncio.run(r._arun(ctx, {"argv": [sys.executable, "-c",
                                                 "import sys; sys.stdout.write('a' * 5000 + '\\n');"
                                                 " sys.stderr.write('b' * 300)"],
                                       "max_out_chars": 1000}))
        self.assertTrue(out["ok"])
        self.assertEqual(len(out["out"]), 1000)
        self.assertEqual(len(out["err"]), 300)
        self.assertTrue(out["truncated"])
        self.assertEqual(out["dropped_chars"], {"out": 4001, "err": 0})

    def test_arun_output_cap_zero_means_unlimited(self):
        ctx = Ctx()
        out = asyncio.run(r._arun(ctx, {"argv": [sys.executable, "-c",
                                                 "import sys; sys.stdout.write('c' * 5000)"],
                                       "max_out_chars": 0}))
        self.assertEqual(len(out["out"]), 5000)
        self.assertNotIn("truncated", out)
        self.assertNotIn("dropped_chars", out)

    def test_arun_output_cap_defaults_to_module_constant(self):
        """调用方不传上限时取模块常量，不在函数体里藏第二个默认值。"""
        ctx = Ctx()
        with mock.patch.object(r, "DEFAULT_OUT_CHARS", 20):
            out = asyncio.run(r._arun(ctx, {"argv": [sys.executable, "-c",
                                                     "import sys; sys.stdout.write('d' * 50)"]}))
        self.assertEqual(len(out["out"]), 20)
        self.assertTrue(out["truncated"])
        self.assertEqual(out["dropped_chars"], {"out": 30, "err": 0})

    def test_arun_stderr_is_capped_too(self):
        ctx = Ctx()
        out = asyncio.run(r._arun(ctx, {"argv": [sys.executable, "-c",
                                                 "import sys; sys.stderr.write('e' * 400)"],
                                       "max_out_chars": 100}))
        self.assertEqual(len(out["err"]), 100)
        self.assertEqual(out["dropped_chars"], {"out": 0, "err": 300})

    def test_arun_stream_draft_skips_dropped_lines(self):
        """被丢弃的行不再进运行期草稿：旁路缓冲同样有界。"""
        ctx = Ctx()
        out = asyncio.run(r._arun(ctx, {"argv": [sys.executable, "-c",
                                                 "for i in range(5): print('l' * 6)"],
                                       "max_out_chars": 14, "stream_key": "k"}))
        self.assertTrue(out["ok"])
        self.assertEqual(len(out["out"]), 14)
        self.assertEqual(ctx.runtime.parts, [("k", "llllll\n"), ("k", "llllll\n")])

    def test_arun_long_line_does_not_stall(self):
        """单行远超管道缓冲上限：回退按块读完，进程不会因没人读管道而卡到超时。"""
        ctx = Ctx()
        started = time.time()
        out = asyncio.run(r._arun(ctx, {"argv": [sys.executable, "-c",
                                                 "import sys; sys.stdout.write('x' * 200000 + '\\nend\\n')"],
                                       "timeout": 5}))
        self.assertTrue(out["ok"], out)
        self.assertLess(time.time() - started, 5)
        self.assertEqual(len(out["out"]), 200005)
        self.assertTrue(out["out"].endswith("x\nend\n"))
        self.assertNotIn("truncated", out)


class ChunkReader:
    """假输出流：按块吐数据，如实模拟“有数据就返回、不等填满”的管道读。"""

    def __init__(self, chunks, exc=None):
        self.chunks = list(chunks)
        self.exc = exc

    async def read(self, n=-1):
        if self.exc:
            raise self.exc
        if not self.chunks:
            return b""
        out = self.chunks[0][:n]
        self.chunks[0] = self.chunks[0][len(out):]
        if not self.chunks[0]:
            self.chunks.pop(0)
        return out


class ReadTextTest(unittest.TestCase):
    def test_lines_are_split_on_newline(self):
        got = asyncio.run(_collect(r._read_text(ChunkReader([b"a\r\nb\n", b"c\nd"]))))
        self.assertEqual(got, ["a\n", "b\n", "c\n", "d"])

    def test_empty_line_and_crlf(self):
        got = asyncio.run(_collect(r._read_text(ChunkReader([b"\r\n", b"x\r\n", b""]))))
        self.assertEqual(got, ["\n", "x\n"])

    def test_overlong_line_is_delivered_in_chunks_without_loss(self):
        """单行远超 asyncio readline 上限：不再抛错丢数据，按块原样交出。"""
        body = b"x" * 150000
        got = asyncio.run(_collect(r._read_text(ChunkReader([body + b"\nend\n"]))))
        self.assertEqual("".join(got), body.decode() + "\nend\n")
        self.assertGreater(len(got), 2)

    def test_partial_line_split_across_reads(self):
        got = asyncio.run(_collect(r._read_text(ChunkReader([b"ab", b"cd\ne"]))))
        self.assertEqual(got, ["abcd\n", "e"])

    def test_multibyte_char_split_at_chunk_boundary(self):
        reader = ChunkReader(["中".encode()[:-1], "中".encode()[-1:] + "文".encode()[:-1],
                             "文".encode()[-1:], b""])
        got = asyncio.run(_collect(r._read_text(reader, chunk=2)))
        self.assertEqual("".join(got), "中文")
        self.assertNotIn("\ufffd", "".join(got))

    def test_crlf_split_at_chunk_boundary(self):
        got = asyncio.run(_collect(r._read_text(ChunkReader([b"a\r", b"\nb"]), chunk=2)))
        self.assertEqual("".join(got), "a\nb")

    def test_invalid_bytes_are_replaced_not_raised(self):
        got = asyncio.run(_collect(r._read_text(ChunkReader([b"\xff\n"]))))
        self.assertEqual(got, ["\ufffd\n"])

    def test_holdback_table(self):
        self.assertEqual(r._holdback(b"ab"), (b"ab", b""))
        self.assertEqual(r._holdback(b"a\r"), (b"a", b"\r"))
        self.assertEqual(r._holdback("中".encode()[:-1]), (b"", "中".encode()[:-1]))
        self.assertEqual(r._holdback("中".encode()), ("中".encode(), b""))
        self.assertEqual(r._holdback(b"a" + "文".encode()[:-1] + "中".encode()[:-1]),
                         (b"a" + "文".encode()[:-1], "中".encode()[:-1]))
        emoji = "\U0001f600".encode()
        self.assertEqual(r._holdback(emoji[:-1]), (b"", emoji[:-1]))
        self.assertEqual(r._holdback(b"z" + emoji), (b"z" + emoji, b""))


async def _collect(agen):
    return [item async for item in agen]
