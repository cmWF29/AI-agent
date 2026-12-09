"""项目档案的五种处境：正常、异常、高并发、下电、恢复。

项目档案是"一个 id 一份 yaml"，走的是 store 的原子写 + 文档锁。这里不重复测 store，
只测项目域自己的语义：
- 归档后必须只读（否则"归档"就只是按钮上的字）；
- 有在途工单时不许归档（否则等于把人锁在门外）；
- 同一项目并发改名/回写，盘上只能有一版，不能两个线程各写一半；
- 下电时正文仍是上一版完整档案，旁留的临时文件不影响读取；
- 重启后按盘上档案重新成形，归档位、root、覆盖层都不丢。
"""
import json
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from ai_new.modules.agent.projects.private import _pure  # noqa: E402
from ai_new.modules.agent_common.store.private import _files, _xlock  # noqa: E402

TPL = {"already_archived": "已归档", "open_tickets": "还有 {n} 张在途：{ids}",
       "project_archived": "已归档只读"}


def _rec(**kw):
    base = {"id": "p1", "name": "项目一", "created": "2026-12-01T10:00:00",
            "archived": False, "idle": {}, "root": "", "overrides": {}}
    base.update(kw)
    return base


class NormalTest(unittest.TestCase):
    def test_build_keeps_only_override_layer(self):
        got = _pure.build({"id": "p9", "name": "九", "created": "t0"})
        self.assertEqual(got["id"], "p9")
        self.assertFalse(got["archived"])
        self.assertIn("roles", got["overrides"])
        self.assertIn("states", got["overrides"], "岗位状态机也是项目级覆盖项")
        for v in got["overrides"].values():
            self.assertEqual(v, [], "覆盖层缺省必须是空清单（=全启用），不是 None")

    def test_record_path_follows_template(self):
        got = _pure.record_path({"paths": {"record": "projects/{id}.yaml"}, "id": "p1"})
        self.assertEqual(got["path"], "projects/p1.yaml")

    def test_screen_drops_non_records(self):
        """messages.yaml 这类文案文件没有 id，不能渲染成空壳卡片。"""
        rows = [_rec(), {"name": "文案"}, {"id": "p2", "name": "二"}]
        got = _pure.screen({"rows": rows})
        self.assertEqual([i["id"] for i in got["items"]], ["p1", "p2"])


class FaultTest(unittest.TestCase):
    def test_archive_blocked_by_open_tickets(self):
        got = _pure.guard_archive({"rec": _rec(), "open_tickets": ["T1", "T2"], "tpl": TPL})
        self.assertFalse(got["ok"])
        self.assertEqual(got["code"], "open_tickets")
        self.assertEqual(got["status"], 409)
        self.assertIn("2", got["error"])

    def test_archive_twice_rejected(self):
        got = _pure.guard_archive({"rec": _rec(archived=True), "tpl": TPL})
        self.assertEqual(got["code"], "already_archived")

    def test_archived_project_is_readonly(self):
        got = _pure.guard_writable({"rec": _rec(archived=True), "tpl": TPL})
        self.assertFalse(got["ok"])
        self.assertEqual(got["status"], 409)
        self.assertTrue(_pure.guard_writable({"rec": _rec(), "tpl": TPL})["ok"])

    def test_missing_and_conflict_are_structured(self):
        self.assertEqual(_pure.missing({"id": "px", "tpl": "没有 {id}"})["status"], 404)
        self.assertEqual(_pure.conflict({"id": "px", "tpl": "已存在 {id}"})["code"], "exists")


class ConcurrentTest(unittest.TestCase):
    def test_rename_keeps_single_version(self):
        """同一档案被反复改名：每次都在盘上整档替换，最后的盘面必须是某一版完整档案。"""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "p1.yaml"
        path.write_text(json.dumps(_rec(), ensure_ascii=False), encoding="utf-8")

        def rename(i):
            for _ in range(20):
                with _xlock.lock_file(str(path) + ".cas.lock"):
                    cur = json.loads(path.read_text(encoding="utf-8"))
                    nxt = _pure.renamed({"rec": cur, "name": "名前-%d" % i, "now": "t"})
                    _files.write_text_atomic(path, json.dumps(nxt, ensure_ascii=False))

        threads = [threading.Thread(target=rename, args=(i,)) for i in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        final = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(final["id"], "p1", "并发改名把档案 id 写坏了")
        self.assertTrue(final["name"].startswith("名前-"), "盘面不是任何一版完整档案")
        self.assertEqual(list(Path(tmp.name).glob("*.tmp")), [], "并发写留下了临时文件")


class PoweroffTest(unittest.TestCase):
    def test_crash_mid_write_keeps_previous_full_record(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "p1.yaml"
        path.write_text(json.dumps(_rec(name="旧名"), ensure_ascii=False), encoding="utf-8")
        orphan = Path(tmp.name) / "abc.tmp"
        orphan.write_text('{"id": "p1", "name": "半', encoding="utf-8")
        stamp = time.time() - 300
        import os
        os.utime(str(orphan), (stamp, stamp))

        rec = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(rec["name"], "旧名", "正文被下电时的半截写入污染")
        kept, failed = _files.remove_files(_files.find_orphan_tmp(tmp.name, time.time(), 60))
        self.assertEqual((kept, failed), (1, []))
        self.assertTrue(path.exists())


class RecoverTest(unittest.TestCase):
    def test_restart_rebuilds_from_disk_record(self):
        """重启后按盘上档案重新成形：归档位、root、覆盖层都不该丢。"""
        rec = _rec(archived=True, root="/srv/p1", overrides={"roles": ["r1"], "flows": [],
                                                             "skills": [], "tools": []})
        view = _pure.view({"rec": rec})
        self.assertTrue(view["archived"])
        self.assertEqual(view["name"], "项目一")
        back = _pure.rooted({"rec": rec, "root": "/srv/p1", "now": "t1"})
        self.assertEqual(back["archived"], True, "回写 root 把归档位冲掉了")
        self.assertEqual(back["overrides"]["roles"], ["r1"])
        renamed = _pure.renamed({"rec": rec, "name": "新名", "now": "t2"})
        self.assertTrue(renamed["archived"], "改名把归档位冲掉了")
        self.assertEqual(renamed["created"], rec["created"])


if __name__ == "__main__":
    unittest.main()
