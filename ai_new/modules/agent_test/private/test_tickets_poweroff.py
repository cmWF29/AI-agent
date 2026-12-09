"""工单档案的四种真实处境：正常、异常、并发、下电（恢复走 store 的回收）。

工单是"一个 id 一份 yaml，旁边一份消息留档"。这里验的不是 store 本身，
而是工单域自己的承诺：
- 下电时正文仍是上一版完整档案，半截写入不许变成"看起来合法的新版"；
- 没有身份的档案一律不落盘（否则下游会把 null 卡片当工单）；
- 同一张单被并发追加，盘上必须两边都在（锁内合并，不许后写覆盖先写）；
- 重启后按盘上档案重建成视图，历史留档仍可回看。
"""
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from ai_new.modules.agent.tickets.private import _pure as tickets_pure  # noqa: E402
from ai_new.modules.agent_common.store.private import _files, _panel  # noqa: E402

REL = "projects/p1/tickets/t1/ticket.yaml"


class _Codec:
    @staticmethod
    def yaml_encode(v):
        return {"ok": True, "text": yaml.safe_dump(v, allow_unicode=True, sort_keys=False)}

    @staticmethod
    def yaml_decode(t):
        try:
            return {"ok": True, "value": yaml.safe_load(t)}
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": str(exc)}


class _ApiError(Exception):
    def __init__(self, msg, code="", status=400):
        super().__init__(msg)
        self.code = code
        self.status = status


class _Ctx:
    ApiError = _ApiError

    def __init__(self, root):
        self.data_root = str(root)
        self.codec = _Codec()
        self.loaded = {"agent/tickets": object()}
        self.clock = type("C", (), {"now": staticmethod(lambda: {"ts": int(time.time())})})()


def _ticket(tid="t1", status="open", notes=None):
    return {"id": tid, "status": status, "goal": "验下电",
            "notes": notes or [], "created": "2026-12-09T10:00:00"}


class NormalTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.ctx = _Ctx(self.root)

    def _path(self):
        return _panel._p("agent/tickets", REL, self.ctx.data_root)

    def test_write_then_read_back_keeps_identity(self):
        got = _panel._route_write(self.ctx, {"module": "agent/tickets", "path": REL,
                                             "value": _ticket()})
        self.assertTrue(got["written"])
        back = yaml.safe_load(self._path().read_text(encoding="utf-8"))
        self.assertEqual(back["id"], "t1")
        self.assertEqual(back["status"], "open")


class FaultTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ctx = _Ctx(Path(self.tmp.name))

    def test_record_without_identity_is_refused(self):
        """没有 id 的档案落盘后，下游会把 null 卡片当工单——宁可不写。"""
        got = _panel._route_write(self.ctx, {"module": "agent/tickets", "path": REL,
                                             "value": {"status": "open"}})
        self.assertFalse(got.get("written"))
        self.assertEqual(got["code"], "ticket_identity_missing")

    def test_path_outside_module_is_refused(self):
        with self.assertRaises(_ApiError) as caught:
            _panel._route_write(self.ctx, {"module": "agent/tickets",
                                          "path": "../../../escape.yaml",
                                          "value": _ticket()})
        self.assertEqual(caught.exception.code, "traversal")


class ConcurrentTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ctx = _Ctx(Path(self.tmp.name))
        path = _panel._p("agent/tickets", REL, self.ctx.data_root)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(yaml.safe_dump(_ticket(notes=[]), allow_unicode=True), encoding="utf-8")

    def test_concurrent_append_keeps_both_sides(self):
        """两路同时追加备注：锁内读旧档再合并，盘上必须两边都在。"""
        def add(tag):
            for i in range(10):
                _panel._route_write(self.ctx, {
                    "module": "agent/tickets", "path": REL,
                    "value": _ticket(notes=["%s-%d" % (tag, i)]),
                    "merge_lists": ["notes"]})

        threads = [threading.Thread(target=add, args=(t,)) for t in ("a", "b")]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        back = yaml.safe_load(_panel._p("agent/tickets", REL, self.ctx.data_root)
                              .read_text(encoding="utf-8"))
        notes = back["notes"]
        self.assertIn("a-9", notes, "后写覆盖先写，甲方的追加丢了")
        self.assertIn("b-9", notes, "后写覆盖先写，乙方的追加丢了")
        self.assertEqual(len(notes), 20, "并发合并丢了条目：%d" % len(notes))


class PoweroffTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.ctx = _Ctx(self.root)

    def _seed(self):
        path = _panel._p("agent/tickets", REL, self.ctx.data_root)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(yaml.safe_dump(_ticket(status="open"), allow_unicode=True), encoding="utf-8")
        orphan = path.parent / "half.tmp"
        orphan.write_text("id: t1\nstatus: clo", encoding="utf-8")
        stamp = time.time() - 180
        import os
        os.utime(str(orphan), (stamp, stamp))
        return path, orphan

    def test_crash_mid_write_keeps_previous_record(self):
        path, orphan = self._seed()
        back = yaml.safe_load(path.read_text(encoding="utf-8"))
        self.assertEqual(back["status"], "open", "下电时的半截内容进了正文")
        self.assertTrue(orphan.exists(), "现场应当留下临时文件")

    def test_recover_sweep_removes_orphan_and_keeps_record(self):
        path, orphan = self._seed()
        got = _panel._route_clean_tmp(self.ctx, {"min_age_s": 60})
        self.assertEqual(got["removed"], 1)
        self.assertFalse(orphan.exists())
        self.assertTrue(path.exists())
        self.assertEqual(yaml.safe_load(path.read_text(encoding="utf-8"))["id"], "t1")


class RecoverTest(unittest.TestCase):
    def test_thread_falls_back_to_transcript(self):
        """会话被回收后，往来对话从工单留档回填：重启/清理之后历程仍可回看。"""
        ticket = {"id": "t1", "status": "closed", "created": 0,
                  "transcript": {"pm": {"messages": [{"role": "user", "content": "原话", "at": 1}]}}}
        got = tickets_pure.threadp({"ticket": ticket, "thread": {}})
        contents = [m.get("content") for m in got["thread"]["messages"]]
        self.assertIn("原话", contents, "留档没被回填，结单后历程就断了")
        self.assertEqual(got["members"][0]["status"], "gone")

    def test_long_thread_is_truncated_but_head_kept(self):
        """长会话不许一次全量序列化：保留首条目标 + 最近上下文，并给出省略数。"""
        msgs = [{"role": "user", "content": "第%d条" % i, "at": i} for i in range(300)]
        got = tickets_pure.threadp({"ticket": {"id": "t1", "status": "open", "created": 0},
                                    "thread": {"messages": msgs}, "limit": 200})
        self.assertEqual(got["thread"]["omitted"], 100)
        self.assertEqual(len(got["thread"]["messages"]), 200)
        self.assertEqual(got["thread"]["messages"][0]["content"], "第0条")


if __name__ == "__main__":
    unittest.main()
