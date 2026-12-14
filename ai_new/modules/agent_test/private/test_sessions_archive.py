"""Check archive paths, splitting, merging, compaction and search plus read and write routes and cold segment fallback."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from ai_new.modules.agent_common.api.private._errors import ApiError  # noqa: E402
from ai_new.modules.agent import sessions as sess  # noqa: E402


class Api(object):
    def __init__(self, ctx):
        self.ctx = ctx
        self.calls = []

    def call(self, name, payload, caller=None):
        self.calls.append((name, payload))
        if name == "config.get":
            return {"value": self.ctx.conf.get(payload.get("key"))}
        if name == "store.read":
            return {"value": self.ctx.reads.get(payload.get("path"))}
        if name == "sessions.archive_search":
            self.ctx.searched.append(payload)
            return self.ctx.search_row
        raise AssertionError("unexpected route " + name)


class Ctx(object):
    ApiError = ApiError

    def __init__(self, reads=None, arch="sessions/archive/{id}/{seq}.yaml"):
        self.reads = dict(reads or {})
        self.conf = {"logs.paths": {"session": "sessions/{id}.yaml",
                                    "session_archive": arch}}
        self.api = Api(self)
        self.searched = []
        self.search_row = {"hits": [], "matched": 0}


def _msgs(n, size=1):
    return [{"role": "user", "content": "m%04d" % i + "x" * size,
             "at": "2026-12-06T10:%02d:00" % (i % 60)} for i in range(n)]


class ArchiveRoutesTest(unittest.TestCase):
    def test_read_by_id_and_path(self):
        ctx = Ctx({"sessions/s1.yaml": {"id": "s1", "messages": [
            {"role": "assistant",
             "wire": {"request": {"a": 1}, "response": "R" * 400}}]}})
        out = sess._route_read(ctx, {"id": "s1"})
        self.assertEqual(out["path"], "sessions/s1.yaml")
        self.assertEqual(out["stripped"], 1)
        self.assertEqual(out["value"]["messages"][0]["wire"]["req_len"], 8)
        out = sess._route_read(ctx, {"path": "sessions/s1.yaml"})
        self.assertEqual(out["path"], "sessions/s1.yaml")
        out = sess._route_read(ctx, {"path": "sessions/gone.yaml"})
        self.assertEqual(out["stripped"], 0)
        self.assertIsNone(out["value"])

    def test_read_bad_payload(self):
        ctx = Ctx()
        with self.assertRaises(ApiError) as err:
            sess._route_read(ctx, {})
        self.assertEqual(err.exception.code, "bad_request")

    def test_archive_route_uses_config_tpl(self):
        ctx = Ctx()
        out = sess._route_archive(ctx, {"rec": {"id": "s1", "messages": _msgs(8)},
                                        "keep": 3, "max_bytes": 4096,
                                        "now": "2026-12-06T11:00:00"})
        self.assertEqual(out["cold"][0]["path"], "sessions/archive/s1/0001.yaml")
        ctx.reads["messages.yaml"] = {
            "archive_bad_limit": "上限不可用：{detail}",
            "archive_no_template": "模板不可用"}
        out = sess._route_archive(ctx, {"rec": {"id": "s1", "messages": _msgs(8)},
                                        "keep": None, "max_bytes": None})
        self.assertEqual(out["code"], "config_invalid")
        self.assertIn("上限不可用", out["error"])
        ctx.conf["logs.paths"]["session_archive"] = ""
        out = sess._route_archive(ctx, {"rec": {"id": "s1", "messages": _msgs(8)},
                                        "keep": 3, "max_bytes": 4096})
        self.assertEqual(out["code"], "config_invalid")
        self.assertEqual(out["error"], "模板不可用")
        # 模板文案缺失时不编造错误串：仍回 code，error 为空
        ctx.reads["messages.yaml"] = {}
        out = sess._route_archive(ctx, {"rec": {"id": "s1", "messages": _msgs(8)},
                                        "keep": 3, "max_bytes": 4096})
        self.assertEqual((out["code"], out["error"]), ("config_invalid", ""))

    def test_archive_read(self):
        rec = {"id": "s1", "meta": {"archive": {"segments": [
            {"seq": 1, "path": "sessions/archive/s1/0001.yaml", "count": 3}]}}}
        ctx = Ctx({"sessions/s1.yaml": rec,
                   "sessions/archive/s1/0001.yaml": {
                       "id": "s1", "seq": 1, "from": "f", "to": "t",
                       "messages": _msgs(3)}})
        out = sess._route_archive_read(ctx, {"id": "s1", "seq": 1})
        self.assertTrue(out["ok"])
        self.assertEqual(out["count"], 3)
        self.assertEqual(out["from"], "f")
        self.assertEqual(out["to"], "t")
        self.assertFalse(out["truncated"])
        out = sess._route_archive_read(ctx, {"id": "s1", "seq": 1, "limit": 2})
        self.assertEqual(len(out["messages"]), 2)
        self.assertTrue(out["truncated"])
        out = sess._route_archive_read(ctx, {"id": "s1", "seq": 1, "limit": 0})
        self.assertEqual(len(out["messages"]), 3)  # 0 视为没传，走默认
        out = sess._route_archive_read(ctx, {"id": "s1", "seq": 1, "limit": -5})
        self.assertEqual(len(out["messages"]), 1)  # 负数夹到 1
        out = sess._route_archive_read(ctx, {"id": "s1", "seq": 99})
        self.assertEqual(out["code"], "not_found")
        self.assertEqual(out["status"], 404)
        out = sess._route_archive_read(ctx, {"id": "s2", "seq": 1})
        self.assertEqual(out["code"], "not_found")
        for bad in ({}, {"id": "s1"}, {"id": "s1", "seq": "x"},
                    {"id": "s1", "seq": 1, "limit": "x"}):
            with self.assertRaises(ApiError) as err:
                sess._route_archive_read(ctx, bad)
            self.assertEqual(err.exception.code, "bad_request")

    def test_archive_read_segment_gone(self):
        rec = {"id": "s1", "meta": {"archive": {"segments": [{"seq": 1, "path": "x"}]}}}
        out = sess._route_archive_read(Ctx({"sessions/s1.yaml": rec}), {"id": "s1", "seq": 1})
        self.assertTrue(out["ok"])
        self.assertEqual(out["count"], 0)

    def test_archive_search(self):
        rec = {"id": "s1", "meta": {"archive": {"segments": [
            {"seq": 1, "path": "sessions/archive/s1/0001.yaml"},
            {"seq": 2, "path": "sessions/archive/s1/0002.yaml"}]}}}
        ctx = Ctx({"sessions/s1.yaml": rec,
                   "sessions/archive/s1/0001.yaml": {"messages": [{"content": "old NEEDLE"}]},
                   "sessions/archive/s1/0002.yaml": {"messages": [{"content": "new needle"}]}})
        out = sess._route_archive_search(ctx, {"id": "s1", "query": "needle"})
        self.assertTrue(out["ok"])
        self.assertEqual(out["matched"], 2)
        self.assertEqual(out["scanned"], 2)
        self.assertEqual([h["segment"] for h in out["hits"]], [2, 1])
        self.assertEqual(out["hits"][0]["path"], "sessions/archive/s1/0002.yaml")
        # 命中数够 limit 就提前停：只读最近一段
        out = sess._route_archive_search(ctx, {"id": "s1", "query": "needle", "limit": 1})
        self.assertEqual([h["segment"] for h in out["hits"]], [2])
        # 段缺失按空段处理，不抛错
        out = sess._route_archive_search(Ctx({"sessions/s1.yaml": rec}),
                                         {"id": "s1", "query": "needle"})
        self.assertEqual((out["matched"], out["scanned"]), (0, 0))
        for bad in ({"id": "s1"}, {"query": "x"}, {"id": "s1", "query": "x", "limit": "y"}):
            with self.assertRaises(ApiError) as err:
                sess._route_archive_search(ctx, bad)
            self.assertEqual(err.exception.code, "bad_request")
        out = sess._route_archive_search(ctx, {"id": "s1", "query": "needle", "limit": 0})
        self.assertEqual(len(out["hits"]), 2)  # 0 视为没传，走默认
        out = sess._route_archive_search(ctx, {"id": "s1", "query": "needle", "limit": -1})
        self.assertEqual(len(out["hits"]), 1)  # 负数夹到 1

    def test_search_budget_shrinks(self):
        big = {"content": "n" * 120 + "needle" + "n" * 400}
        rec = {"id": "s1", "meta": {"archive": {"segments": [
            {"seq": 1, "path": "a"}, {"seq": 2, "path": "b"}]}}}
        ctx = Ctx({"sessions/s1.yaml": rec, "a": {"messages": [big]},
                   "b": {"messages": [big]}})
        out = sess._route_archive_search(ctx, {"id": "s1", "query": "needle", "limit": 3})
        self.assertEqual(out["matched"], 2)
        self.assertEqual(len(out["hits"]), 2)

    def test_recall_falls_back_to_archive(self):
        rec = {"id": "s1", "messages": [{"content": "recent chat"}],
               "meta": {"archive": {"segments": [{"seq": 1, "path": "a"}]}}}
        ctx = Ctx()
        ctx.search_row = {"hits": [{"index": 4, "role": "user", "kind": "", "at": "",
                                    "content": "old need", "segment": 1}], "matched": 1}
        out = sess._tool_session_recall(ctx, {"query": "needle", "limit": 4}, rec)
        self.assertTrue(out["ok"])
        self.assertEqual(out["session"], "s1")
        self.assertEqual(out["total"], 1)
        self.assertEqual(out["matches"][0]["archive"], 1)
        self.assertEqual(out["matches"][0]["index"], 5)
        self.assertEqual(ctx.searched[0]["limit"], 4)
        self.assertFalse(out["truncated"])
        # 冷段命中超过 limit 时才算截断
        ctx.search_row = {"hits": [], "matched": 3}
        out = sess._tool_session_recall(ctx, {"query": "needle", "limit": 4}, rec)
        self.assertTrue(out["truncated"])
        # 活跃段已够数就不查冷段
        ctx2 = Ctx()
        rec2 = dict(rec, messages=[{"content": "needle"}])
        out = sess._tool_session_recall(ctx2, {"query": "needle", "limit": 1}, rec2)
        self.assertEqual(ctx2.searched, [])
        self.assertEqual(out["matches"][0]["index"], 1)
        # 没有冷段不查
        ctx3 = Ctx()
        out = sess._tool_session_recall(ctx3, {"query": "zzz"}, {"id": "s1", "messages": []})
        self.assertEqual((out["total"], out["matches"]), (0, []))
        self.assertFalse(out["truncated"])

    def test_recall_bad_args(self):
        out = sess._tool_session_recall(Ctx(), {}, {"id": "s1"})
        self.assertEqual(out["code"], "query_required")
        out = sess._tool_session_recall(Ctx(), {"query": "x", "limit": "y"},
                                        {"id": "s1", "messages": []})
        self.assertTrue(out["ok"])
        self.assertEqual(out["matches"], [])

if __name__ == "__main__":
    unittest.main()
