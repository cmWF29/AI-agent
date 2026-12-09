"""会话归档：路径/切分/拼接/瘦身/检索五个纯函数，以及读写路由与冷段回退。"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from ai_new.modules.agent.sessions.private import _archive as a  # noqa: E402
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


class ArchivePureTest(unittest.TestCase):
    def test_archive_path(self):
        self.assertEqual(a.archive_path({"tpl": "sessions/archive/{id}/{seq}.yaml",
                                         "id": "s1", "seq": 3}),
                         "sessions/archive/s1/0003.yaml")
        self.assertEqual(a.archive_path({"tpl": "x", "id": "s1", "seq": 0}), "x")
        self.assertEqual(a.archive_path({"tpl": "", "id": "s1", "seq": 1}), "")
        self.assertEqual(a.archive_path({"tpl": "{bad", "id": "s1", "seq": 1}), "")
        self.assertEqual(a.archive_path({"tpl": "{oops}", "id": "s1", "seq": 1}), "")
        self.assertEqual(a.archive_path({"tpl": "{id}/{seq}", "id": "s1", "seq": "x"}), "")

    def test_weight(self):
        self.assertEqual(a._weight("abc"), 3)
        self.assertEqual(a._weight({"content": "ab", "tool_calls": [1]}), 5)
        self.assertEqual(a._weight({"content": None}), 0)

    def test_split_config_invalid(self):
        out = a.archive_split({"rec": {"messages": []}})
        self.assertEqual(out["code"], "config_invalid")
        out = a.archive_split({"rec": {"messages": []}, "keep": 0, "max_bytes": 8})
        self.assertEqual(out["code"], "config_invalid")
        out = a.archive_split({"rec": {"messages": []}, "keep": 5, "max_bytes": -1})
        self.assertEqual(out["code"], "config_invalid")
        out = a.archive_split({"rec": {"messages": []}, "keep": "x", "max_bytes": 8})
        self.assertEqual(out["code"], "config_invalid")

    def test_split_noop(self):
        tpl = "sessions/archive/{id}/{seq}.yaml"
        rec = {"id": "s1", "messages": []}
        out = a.archive_split({"rec": rec, "keep": 5, "max_bytes": 100, "arc_tpl": tpl})
        self.assertTrue(out["ok"])
        self.assertEqual(out["moved"], 0)
        rec = {"id": "s1", "messages": _msgs(3)}
        out = a.archive_split({"rec": rec, "keep": 5, "max_bytes": 100, "arc_tpl": tpl})
        self.assertEqual(out["cold"], [])
        # 条数上限正好等于消息数：切点 0，活跃段不能空
        out = a.archive_split({"rec": rec, "keep": 3, "max_bytes": 100, "arc_tpl": tpl})
        self.assertEqual(out["moved"], 0)
        self.assertEqual(len(out["rec"]["messages"]), 3)

    def test_split_moves_and_appends(self):
        tpl = "sessions/archive/{id}/{seq}.yaml"
        rec = {"id": "s1", "messages": _msgs(10, 4)}
        out = a.archive_split({"rec": rec, "keep": 3, "max_bytes": 4096, "arc_tpl": tpl,
                               "now": "2026-12-06T11:00:00"})
        self.assertEqual(out["moved"], 7)
        self.assertEqual(len(out["rec"]["messages"]), 3)
        seg = out["cold"][0]
        self.assertEqual(seg["path"], "sessions/archive/s1/0001.yaml")
        self.assertEqual(seg["value"]["count"], 7)
        self.assertEqual(seg["value"]["kind"], "archive")
        self.assertEqual(seg["value"]["at"], "2026-12-06T11:00:00")
        self.assertEqual(seg["value"]["from"], "2026-12-06T10:00:00")
        self.assertEqual(seg["value"]["to"], "2026-12-06T10:06:00")
        self.assertEqual(out["rec"]["meta"]["archive"]["moved"], 7)
        # 第二次切分追加段号，不覆盖第一段
        out2 = a.archive_split({"rec": out["rec"], "keep": 1, "max_bytes": 4096,
                                "arc_tpl": tpl, "now": "2026-12-06T11:05:00"})
        self.assertEqual(out2["cold"][0]["path"], "sessions/archive/s1/0002.yaml")
        self.assertEqual([x["seq"] for x in out2["rec"]["meta"]["archive"]["segments"]],
                         [1, 2])
        self.assertEqual(out2["rec"]["meta"]["archive"]["moved"], 9)

    def test_split_byte_cap_pushes_cut(self):
        tpl = "sessions/archive/{id}/{seq}.yaml"
        msgs = [{"role": "user", "content": "a" * 50} for _ in range(5)]
        out = a.archive_split({"rec": {"id": "s1", "messages": msgs},
                               "keep": 4, "max_bytes": 60, "arc_tpl": tpl})
        self.assertEqual(out["moved"], 4)
        self.assertEqual(len(out["rec"]["messages"]), 1)
        # 单条就超上限：仍留最后一条，不会把活跃段清空
        out = a.archive_split({"rec": {"id": "s1", "messages": msgs},
                               "keep": 5, "max_bytes": 1, "arc_tpl": tpl})
        self.assertEqual(out["moved"], 4)
        self.assertEqual(len(out["rec"]["messages"]), 1)

    def test_split_bad_tpl(self):
        out = a.archive_split({"rec": {"id": "s1", "messages": _msgs(9)},
                               "keep": 3, "max_bytes": 4096, "arc_tpl": ""})
        self.assertEqual(out["code"], "config_invalid")
        self.assertEqual(out["reason"], "no_template")

    def test_merge(self):
        rec = {"id": "s1", "messages": _msgs(3)}
        got = a.archive_merge({"rec": rec, "segments": []})
        self.assertEqual(got["merged"], 0)
        got = a.archive_merge({"rec": rec, "segments": [
            {"messages": _msgs(5)}, {"messages": [{"content": "last"}]}]})
        self.assertEqual(got["merged"], 6)
        self.assertEqual(len(got["rec"]["messages"]), 9)
        self.assertEqual(got["rec"]["id"], "s1")
        self.assertIsNot(got["rec"], rec)

    def test_merge_missing_messages(self):
        got = a.archive_merge({"rec": {"id": "s1"}, "segments": None})
        self.assertEqual(got["rec"]["messages"], [])
        self.assertEqual(got["merged"], 0)

    def test_strip(self):
        wire = {"method": "POST", "url": "https://x", "request": {"a": 1},
                "response": "R" * 400, "req_len": 3, "res_len": 400}
        rec = {"messages": [{"role": "user", "content": "hi"},
                            {"role": "assistant", "wire": wire}]}
        got = a.wire_strip({"rec": rec})
        self.assertEqual(got["stripped"], 1)
        now = got["rec"]["messages"][1]["wire"]
        self.assertNotIn("request", now)
        self.assertNotIn("response", now)
        self.assertTrue(now["archived"])
        self.assertEqual(now["req_len"], 8)
        self.assertEqual(now["res_len"], 400)
        self.assertEqual(now["url"], "https://x")
        self.assertEqual(got["rec"]["messages"][0]["content"], "hi")
        # 已经是指针的不再动；非 dict 消息原样留
        rec2 = {"messages": [{"role": "assistant",
                              "wire": {"id": "w1", "ref": "r", "req_len": 1}},
                             "junk"]}
        got2 = a.wire_strip({"rec": rec2})
        self.assertEqual(got2["stripped"], 0)
        self.assertEqual(got2["rec"], rec2)
        self.assertEqual(a.wire_strip({"rec": {"messages": "x"}})["stripped"], 0)
        self.assertEqual(a.wire_strip({"rec": {}})["rec"], {})

    def test_strip_missing_len_keys(self):
        rec = {"messages": [{"role": "assistant",
                             "wire": {"request": {}, "response": ""}}]}
        got = a.wire_strip({"rec": rec})
        self.assertEqual(got["stripped"], 1)
        self.assertEqual(got["rec"]["messages"][0]["wire"]["req_len"], 0)
        self.assertEqual(got["rec"]["messages"][0]["wire"]["res_len"], 0)

    def test_hits(self):
        got = a.archive_hits({"messages": _msgs(3), "query": ""})
        self.assertEqual(got, {"hits": [], "matched": 0, "scanned": 0})
        got = a.archive_hits({"messages": _msgs(3), "query": "m", "limit": "x"})
        self.assertEqual(got["hits"], [])
        self.assertEqual(got["scanned"], 0)
        got = a.archive_hits({"messages": _msgs(3), "query": "m", "budget": "y"})
        self.assertEqual(got["hits"], [])
        got = a.archive_hits({"messages": _msgs(3), "query": "M0002"})
        self.assertEqual(got["matched"], 1)
        self.assertEqual(got["scanned"], 3)
        self.assertEqual(got["hits"][0]["index"], 2)
        self.assertEqual(got["hits"][0]["role"], "user")
        self.assertEqual(got["hits"][0]["at"], "2026-12-06T10:02:00")
        # 长文截断：带前省略号与后省略号
        long = {"role": "user", "content": "z" * 200 + "NEEDLE" + "y" * 500}
        got = a.archive_hits({"messages": [long], "query": "needle"})
        self.assertTrue(got["hits"][0]["content"].startswith("..."))
        self.assertTrue(got["hits"][0]["content"].endswith("..."))
        # tool_calls 也参与匹配
        got = a.archive_hits({"messages": [{"tool_calls": [{"name": "NEEDLE"}]}],
                              "query": "needle"})
        self.assertEqual(got["matched"], 1)
        # 非 dict 消息跳过
        got = a.archive_hits({"messages": ["NEEDLE"], "query": "needle"})
        self.assertEqual((got["matched"], got["scanned"]), (0, 1))
        # 命中数超过 limit 后不再收片段，但仍计数
        got = a.archive_hits({"messages": _msgs(6), "query": "m", "limit": 2})
        self.assertEqual(len(got["hits"]), 2)
        self.assertEqual(got["matched"], 6)
        # 预算不足直接停：单条摘录就超预算，第一条都不收
        long = {"content": "n" * 120 + "needle" + "n" * 400}
        got = a.archive_hits({"messages": [long, long], "query": "needle", "budget": 200})
        self.assertEqual((got["matched"], got["scanned"], got["hits"]), (1, 2, []))
        # 预算没超时照常收
        got = a.archive_hits({"messages": [long, long], "query": "needle", "budget": 800})
        self.assertEqual(len(got["hits"]), 2)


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


class SpawnCtx(Ctx):
    """造会话路由的桩：只接幂等闸与台账，不真起会话（起会话由 _spawn 打桩替身）。"""

    ApiError = ApiError

    def __init__(self, claim, reads=None):
        super().__init__(reads)
        self.claim = claim
        self.settled = []
        self.api = self

    def call(self, name, payload=None, caller=None):
        p = payload or {}
        if name == "config.get":
            return {"value": self.conf.get(p.get("key"))}
        if name == "clock.now":
            return {"ts": 1000, "iso": "2026-12-09T10:00:00"}
        if name == "codec.digest":
            return {"hex": "d" * 64}
        if name == "store.claim":
            return dict(self.claim)
        if name == "store.settle":
            self.settled.append(p)
            return {}
        if name == "store.read":
            return {"value": self.reads.get(p.get("path") or "")}
        raise AssertionError("unexpected route " + name)


class TalkWriteBackTest(unittest.TestCase):
    def test_talk_emits_update_effect_not_full_snapshot(self):
        """对话写回只交"追一条消息"的意图：整档快照会把收尾那一刻的写回覆盖掉（消息被吞）。"""
        ctx = SpawnCtx({}, reads={"sessions/s1.yaml": {"id": "s1", "messages": []}})
        out = sess._route_talk(ctx, {"id": "s1", "text": "hi"})
        self.assertEqual(out["effects"][0]["kind"], "update")
        self.assertEqual(out["effects"][0]["fn"], "sessions.appendmsg")
        self.assertNotIn("value", out["effects"][0], "不许交整档快照")
        self.assertEqual(out["effects"][1]["kind"], "dispatch")


class SpawnIdemTest(unittest.TestCase):
    def test_spawn_in_flight_is_rejected_not_duplicated(self):
        """同签名正在创建时直接回 idem_in_flight：并发两次 spawn 曾并出两条同岗会话。"""
        ctx = SpawnCtx({"claimed": False, "status": "claimed"})
        with self.assertRaises(ApiError) as err:
            sess._route_spawn(ctx, {"ticket": "T-1", "role": "developer"})
        self.assertEqual(err.exception.code, "idem_in_flight")
        self.assertEqual(ctx.settled, [], "被拦下就不该建会话、也不该改台账")

    def test_spawn_ghost_marks_broken_then_rebuilds(self):
        """台账说 done、档案却不在：标 broken 后重建，不把一致性问题丢给人。"""
        ctx = SpawnCtx({"claimed": False, "status": "done", "result_digest": "gone"},
                       reads={"sessions/gone.yaml": None})
        orig = sess._spawn
        sess._spawn = lambda c, p: {"id": "S-new", "ok": True}
        try:
            out = sess._route_spawn(ctx, {"ticket": "T-1", "role": "developer"})
        finally:
            sess._spawn = orig
        self.assertEqual(out["id"], "S-new")
        self.assertEqual(ctx.settled[0]["status"], "broken")
        self.assertEqual(ctx.settled[-1]["status"], "done")
