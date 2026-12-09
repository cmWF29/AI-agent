"""交付件的恢复口径：下电留残渣、重放登记、中断续读。

交付件目录是"用户直接看得见的那层盘"，所以恢复要满足三条：
- 运行时残渣（`.tmp`、锁、缓存）绝不能出现在交付清单里，否则用户看见幽灵文件；
- 同一次登记被重放（网络重试、进程重启补写）不许在清单里长重复条目；
- 长文件读到一半断线，能按 has_more/next_offset 续读，不用从头再拉一遍。
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from ai_new.modules.agent.artifacts.private import _pure  # noqa: E402


class NormalTest(unittest.TestCase):
    def test_layered_paths_are_scoped(self):
        got = _pure.base({"layer": "ticket", "ticket": "t1", "project": "p1",
                          "paths": {"ticket": "projects/{project}/tickets/{ticket}/artifacts"}})
        self.assertTrue(got["ok"])
        self.assertEqual(got["base"], "projects/p1/tickets/t1/artifacts")


class FaultTest(unittest.TestCase):
    def test_escape_and_nul_are_refused(self):
        self.assertEqual(_pure.rel({"base": "b", "path": "../x", "tpl": {}})["code"], "path_escape")
        self.assertEqual(_pure.rel({"base": "b", "path": "a\x00b", "tpl": {}})["code"], "bad_path")

    def test_bad_layer_names_the_layer(self):
        got = _pure.base({"layer": "weird", "tpl": {"bad_layer": "层 {layer} 不认识"}})
        self.assertEqual(got["code"], "bad_layer")
        self.assertIn("weird", got["error"])


class PoweroffTest(unittest.TestCase):
    def test_runtime_leftovers_never_show_up(self):
        """下电留下的 .tmp / .lock / 缓存目录都是"点开头"，一律不算交付件。"""
        rows = [{"path": "p1/a.md"}, {"path": "p1/.a.md.tmp"}, {"path": "p1/.cache/x"},
                {"path": "p1/.lock"}]
        got = _pure.screen({"rows": rows})
        self.assertEqual([i["path"] for i in got["items"]], ["p1/a.md"])
        for bad in ("p1/.a.md.tmp", ".hidden", "a/./b/.x"):
            self.assertTrue(_pure.hidden(bad), bad + " 被当成交付件了")

    def test_truncated_read_is_flagged(self):
        got = _pure.viewed({"text": "x" * 10, "size": 10, "truncated": True})
        self.assertTrue(got["truncated"])


class RecoverTest(unittest.TestCase):
    def test_replayed_registration_does_not_duplicate(self):
        """重启后补登记同一条：清单里还是一条，created 不被刷掉。"""
        first = _pure.index_upsert({"entries": [], "entry": {"path": "p1/a.md", "created": "c1"}})
        again = _pure.index_upsert({"entries": first["entries"],
                                    "entry": {"path": "p1/a.md", "updated": "u2", "name": "a"}})
        self.assertEqual(len(again["entries"]), 1)
        self.assertEqual(again["entries"][0]["created"], "c1")
        self.assertEqual(again["entries"][0]["updated"], "u2")

    def test_resume_read_from_offset(self):
        """读到一半断了，按 next_offset 续读，不重不漏。"""
        text = "0123456789"
        head = _pure.viewed({"text": text, "size": 10, "limit": 4})
        self.assertTrue(head["has_more"])
        self.assertEqual(head["text"], "0123")
        tail = _pure.viewed({"text": text, "size": 10, "offset": head["next_offset"]})
        self.assertEqual(tail["text"], "456789")
        self.assertEqual(tail["offset"] + len(tail["text"]), len(text))
        self.assertFalse(tail["has_more"])

    def test_purge_clears_rows_of_deleted_owner(self):
        """删项目/工单后清清单：只看归属字段也能清掉，不依赖路径前缀写得对。"""
        entries = [{"path": "x/a", "project": "P1"}, {"path": "y/b", "ticket": "t9"},
                   {"path": "z/c", "project": "p2"}]
        got = _pure.index_purge({"entries": entries, "projects": ["p1"], "tickets": ["t9"]})
        self.assertEqual([e["path"] for e in got["entries"]], ["z/c"])


if __name__ == "__main__":
    unittest.main()
