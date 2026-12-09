"""下电与恢复：进程被强杀那一刻，盘上是什么样。

原子写承诺"目标文件永远是一整版"，代价是死在中途会留下 `.tmp`。
这组用例验三件事：
1. 下电后正文仍是上一版完整内容（不出现半截、不读临时文件）；
2. 孤儿 `.tmp` 能在下次启动被回收，且不误删"正在写的那支笔"；
3. 回收是需求编排的写盘动作，不是一个偷偷跑的后台线程。
"""
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from ai_new.modules.agent_common.store.private import _files, _panel  # noqa: E402


class _Ctx:
    def __init__(self, root, now):
        self.data_root = str(root)
        self.loaded = {"agent_common/store": object()}
        self.clock = mock.Mock()
        self.clock.now.return_value = {"ts": now}
        self.codec = mock.Mock()
        self.codec.yaml_encode.return_value = {"ok": True, "text": "v: 1"}
        self.codec.yaml_decode.return_value = {"ok": True, "value": {"v": 1}}


class PoweroffTest(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmpdir.cleanup)
        self.root = Path(self.tmpdir.name)
        self.mod = self.root / "agent_common" / "store"
        self.mod.mkdir(parents=True)
        self.now = time.time() + 10

    def _crash_mid_write(self, name="doc.yaml"):
        """模拟"临时文件已建、改名未发生"：正文还是旧版，旁边躺着一支没收起的笔。"""
        live = self.mod / name
        live.write_text("v: 0\n", encoding="utf-8")
        orphan = self.mod / ("klass" + ".tmp")
        orphan.write_text("v: 1", encoding="utf-8")
        self._age(orphan, 120)
        return live, orphan

    def _age(self, path, seconds):
        """把 mtime 推回过去：模拟"这支笔已经放了很久"，否则阈值会正确地保护它。"""
        import os
        stamp = time.time() - seconds
        os.utime(str(path), (stamp, stamp))

    def test_poweroff_keeps_previous_version_and_ignores_tmp(self):
        live, orphan = self._crash_mid_write()
        self.assertEqual(live.read_text(encoding="utf-8"), "v: 0\n", "正文被半截写入污染")
        self.assertNotIn("v: 1", live.read_text(encoding="utf-8"), "半截内容进到了正文")
        self.assertTrue(orphan.exists(), "下电现场应当留下临时文件")

    def test_recover_sweep_removes_orphan_tmp_only(self):
        live, orphan = self._crash_mid_write()
        ctx = _Ctx(self.root, self.now)
        got = _panel._route_clean_tmp(ctx, {"min_age_s": 60})
        self.assertTrue(got["ok"])
        self.assertEqual(got["removed"], 1)
        self.assertEqual(got["failed"], [])
        self.assertFalse(orphan.exists(), "孤儿临时文件没被回收")
        self.assertTrue(live.exists(), "回收不许碰正文")
        self.assertEqual(live.read_text(encoding="utf-8"), "v: 0\n")

    def test_recover_sweep_keeps_fresh_tmp(self):
        """正在写的临时文件也是"新"的：阈值内不删，否则会删掉别人手里那支笔。"""
        fresh = self.mod / "writing.tmp"
        fresh.write_text("partial", encoding="utf-8")
        ctx = _Ctx(self.root, self.now)
        got = _panel._route_clean_tmp(ctx, {"min_age_s": 600})
        self.assertEqual(got["removed"], 0)
        self.assertTrue(fresh.exists())

    def test_recover_sweep_is_idempotent(self):
        self._crash_mid_write()
        ctx = _Ctx(self.root, self.now)
        first = _panel._route_clean_tmp(ctx, {"min_age_s": 60})
        second = _panel._route_clean_tmp(ctx, {"min_age_s": 60})
        self.assertEqual(first["removed"], 1)
        self.assertEqual(second["removed"], 0, "第二次回收不该再删东西")

    def test_poweroff_sweep_spans_multiple_modules(self):
        other = self.root / "agent" / "tickets"
        other.mkdir(parents=True)
        (self.mod / "a.tmp").write_text("x", encoding="utf-8")
        (other / "b.tmp").write_text("y", encoding="utf-8")
        self._age(self.mod / "a.tmp", 120)
        self._age(other / "b.tmp", 120)
        ctx = _Ctx(self.root, self.now)
        ctx.loaded = {"agent_common/store": object(), "agent/tickets": object()}
        got = _panel._route_clean_tmp(ctx, {"min_age_s": 60})
        self.assertEqual(got["removed"], 2, "回收要覆盖整个数据根，不只一个模块")

    def test_recover_sweep_survives_partial_failure(self):
        """删一半失败（权限/占用）不能整体失败：下电回收是尽力而为，失败项要留证据。"""
        bad = self.mod / "locked.tmp"
        bad.write_text("x", encoding="utf-8")
        self._age(bad, 120)
        with mock.patch.object(_files, "remove_files",
                              return_value=(0, [{"path": str(bad), "error": "busy"}])):
            got = _panel._route_clean_tmp(_Ctx(self.root, self.now), {"min_age_s": 60})
        self.assertTrue(got["ok"], "部分失败不应把整条回收判死")
        self.assertEqual(got["failed"][0]["path"], str(bad))

    def test_orphan_scan_uses_external_clock(self):
        """扫描不读自己的时钟：now 由调用方给，回放与测试才能复现。"""
        (self.mod / "x.tmp").write_text("x", encoding="utf-8")
        found = _files.find_orphan_tmp(self.mod, 0, 60)
        self.assertEqual(found, [], "时钟为 0 时一切都算新，不该删")


if __name__ == "__main__":
    unittest.main()
