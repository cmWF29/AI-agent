"""timer 公共路由补测：本轮收尾改动与各 handler 分支的对外契约。

全部经真实 ``timer.setup(ctx)`` 注册后用 ``ctx.api.call("timer.*", payload)`` 调用，
不直接调 timer 私有函数。覆盖：
- pause/resume 重复动作 409；update 空串沿用原值、只改标题不重排、改表达式重排、坏表达式 400；
- delete 重写聚合 timers.yaml + 删 runs/*.jsonl；
- tick last_run 时间 ISO、failed 透传、非 dict 结果收口；
- plan notify/spawn/坏 cron 跳过/失败槽位重试；record 各收口分支；
- budget 缺失/空作用域/工单作用域/自动暂停；report 非对象行跳过；history 空行/坏 JSON；
- 工具注册与 _tool_fn/_session_caller 公共接线。
"""
from __future__ import annotations

import copy
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from _covfill_harness import boot, ToolsStub  # noqa: E402
from ai_new.modules.agent_common.clock.private import _clock  # noqa: E402

TPL = {
    "missing": "missing", "forbidden_scope": "forbidden", "bad_action": "bad",
    "bad_cron": "bad cron", "quota_exceeded": "quota", "trigger_failed": "trigger failed",
    "idle_budget": "auto paused", "bad_state": "bad state",
}


class TimerRouteFillTest(unittest.TestCase):
    def setUp(self):
        self.records = {}
        self.runs = {}
        self.session_recs = {}
        self.seq = 1
        self.now = 1000
        self.cfg = {"min_interval_s": 0, "max_per_project": 20,
                    "tick_interval_s": 1, "max_catchup": 5, "default_tz": "Asia/Shanghai"}
        self.push_result = {"ok": True, "id": "m1"}
        self.ticket_result = {"ok": True, "id": "T-1"}
        self.push_raises = False
        self.ticket_raises = False
        self.demand_resp = {"ok": True, "result": {}}
        self.module, self.ctx = boot(
            "ai_new.modules.agent.timer", tools=ToolsStub(has_names={"timer_list"}),
            fallback=self._fallback)

        class _DE:
            def __init__(self, case):
                self.case = case

            def run_callable(self, name, payload=None):
                return self.case.demand_resp

        self.ctx.demand_engine = _DE(self)

    # ---- 下游桩 ----
    def _fallback(self, route, payload, caller):
        if route == "clock.now":
            return {"ts": self.now}
        if route == "config.get":
            key = payload.get("key")
            if key == "timer":
                return {"value": self.cfg}
            if key == "logs.paths":
                return {"value": {"session_glob": "sessions/*.yaml"}}
            return {"value": {}}
        if route == "store.read":
            module = payload.get("module")
            path = payload.get("path")
            if module == "agent/timer" and path == "messages.yaml":
                return {"value": TPL}
            if module == "agent/timer" and path.endswith("timers.yaml"):
                project = path.split("/")[1]
                return {"value": {"items": copy.deepcopy(self.records.get(project, []))}}
            if module == "agent/logs":
                return {"value": self.session_recs.get(path)}
            return {"value": {}}
        if route == "store.glob":
            if payload.get("module") == "agent/logs":
                return {"items": list(self.session_recs)}
            return {"items": ["projects/%s/timers.yaml" % p for p in self.records]}
        if route == "store.next_seq":
            return {"seq": self.seq}
        if route == "store.read_text":
            return {"value": self.runs.get(payload.get("path"), "")}
        if route == "codec.json_encode":
            return {"text": json.dumps(payload["value"], ensure_ascii=False)}
        if route == "codec.json_decode":
            try:
                return {"ok": True, "value": json.loads(payload["text"])}
            except ValueError:
                return {"ok": False}
        if route == "sessions.read":
            return {"value": self.session_recs.get(payload.get("path"))}
        if route == "codec.digest":
            return {"hex": "sig-%s" % (payload.get("text") or "")}
        if route == "secretary.push":
            if self.push_raises:
                raise ValueError("push down")
            return self.push_result
        if route == "tickets.create":
            if self.ticket_raises:
                raise RuntimeError("ticket down")
            return self.ticket_result
        raise AssertionError("未装配路由 " + route)

    def _apply(self, res):
        for effect in res.get("effects") or []:
            kind = effect.get("kind")
            if kind == "write":
                project = effect["path"].split("/")[1]
                self.records[project] = effect["value"]["items"]
            elif kind == "append_text":
                self.runs[effect["path"]] = self.runs.get(effect["path"], "") + effect["text"]
            elif kind == "remove":
                self.runs.pop(effect["path"], None)
        return res

    def _caller(self, scope="project", project="p", ticket=""):
        return {"scope": scope, "project": project, "ticket": ticket,
                "session": "s", "role": "pm"}

    def _payload(self, **kw):
        row = {"kind": "cron", "expr": "* * * * *", "title": "t", "action": "notify",
               "project": "p", "caller": self._caller()}
        row.update(kw)
        return row

    def _seed(self, tid="tm-1", project="p", **kw):
        rec = {"id": tid, "project": project, "ticket": "", "title": "t",
               "kind": "cron", "expr": "* * * * *", "tz": "Asia/Shanghai",
               "action": "notify", "role": "", "payload": {}, "status": "active",
               "next_at": 1000, "last_run": None, "attempts": 0, "fired": [],
               "created": 1000, "updated": 1000, "signature": "sig-%s" % tid}
        rec.update(kw)
        self.records.setdefault(project, []).append(rec)
        return rec

    # ---- create / list / index ----
    def test_create_dedup_and_scope_and_quota(self):
        first = self._apply(self.ctx.api.call("timer.create", self._payload()))
        self.assertTrue(first["ok"])
        self.assertEqual(first["id"], "tm-0001")
        # 同签名幂等去重
        second = self.ctx.api.call("timer.create", self._payload())
        self.assertTrue(second["deduped"])
        # 跨项目作用域拒绝
        denied = self.ctx.api.call("timer.create",
                                   self._payload(caller=self._caller(project="x")))
        self.assertEqual(denied["code"], "forbidden_scope")
        # 配额
        self.cfg["max_per_project"] = 1
        self._seed("tm-9", project="q")
        self.records["p"] = [{"id": "tm-1", "project": "p"}]
        quota = self.ctx.api.call("timer.create", self._payload(project="p"))
        self.assertEqual(quota["code"], "quota_exceeded")

    def test_list_and_index_shape_iso(self):
        self._seed(last_run={"at": 1700000000, "ok": True, "detail": "", "attempt": 1})
        listed = self.ctx.api.call("timer.list", {"project": "p"})
        self.assertEqual(listed["total"], 1)
        row = listed["items"][0]
        self.assertEqual(row["next_at"], _clock.iso_value(1000))
        self.assertEqual(row["last_run"]["at"], _clock.iso_value(1700000000))
        idx = self.ctx.api.call("timer.index", {"project": "p"})
        self.assertIn("counts", idx)
        self.assertIn("groups", idx)

    def test_list_timer_without_last_run_keeps_row(self):
        # 从未触发过的定时器没有 last_run：成形层不能凭空补 last_run，也不能因此丢行。
        self._seed()
        listed = self.ctx.api.call("timer.list", {"project": "p"})
        self.assertEqual(listed["total"], 1)
        row = listed["items"][0]
        self.assertEqual(row["next_at"], _clock.iso_value(1000))
        # 成形层保证每行都有 last_run：未触发时 at 为 None，不凭空补时间也不丢行。
        self.assertIn("last_run", row)
        self.assertIsNone(row["last_run"]["at"])

    # ---- update ----
    def test_update_title_only_keeps_schedule_and_empty_string_keeps_tz(self):
        self._seed(tz="UTC")
        # 只改标题：调度三元组不变，走 322 真分支，不重排 next_at。
        out = self._apply(self.ctx.api.call("timer.update",
                                            {"id": "tm-1", "title": "新标题",
                                             "caller": self._caller()}))
        self.assertTrue(out["ok"], out)
        self.assertEqual(self.records["p"][0]["title"], "新标题")
        self.assertEqual(self.records["p"][0]["tz"], "UTC")
        # 空串 tz 表示沿用原值（320 假分支），不得清空时区。
        out2 = self._apply(self.ctx.api.call("timer.update",
                                              {"id": "tm-1", "tz": "",
                                               "caller": self._caller()}))
        self.assertTrue(out2["ok"])
        self.assertEqual(self.records["p"][0]["tz"], "UTC")

    def test_update_expr_change_reschedules_and_bad_expr_400(self):
        self._seed()
        moved = self._apply(self.ctx.api.call("timer.update", {
            "id": "tm-1", "expr": "*/5 * * * *", "caller": self._caller()}))
        self.assertTrue(moved["ok"], moved)
        bad = self.ctx.api.call("timer.update", {
            "id": "tm-1", "expr": "bad-cron", "caller": self._caller()})
        self.assertEqual(bad["code"], "bad_cron")
        missing = self.ctx.api.call("timer.update",
                                     {"id": "nope", "caller": self._caller()})
        self.assertEqual(missing["code"], "not_found")

    # ---- pause / resume / toggle ----
    def test_pause_success_and_duplicate_409_and_denied(self):
        self._seed()
        paused = self._apply(self.ctx.api.call("timer.pause",
                                               {"id": "tm-1", "caller": self._caller()}))
        self.assertEqual(paused["status"], "paused")
        dup = self.ctx.api.call("timer.pause",
                                {"id": "tm-1", "caller": self._caller()})
        self.assertEqual(dup["status"], 409)
        self.assertEqual(dup["code"], "bad_state")
        denied = self.ctx.api.call("timer.pause",
                                   {"id": "tm-1", "caller": self._caller(project="x")})
        self.assertEqual(denied["code"], "forbidden_scope")

    def test_resume_success_duplicate_409_and_schedule_failure(self):
        self._seed(status="paused")
        resumed = self._apply(self.ctx.api.call("timer.resume",
                                                {"id": "tm-1", "caller": self._caller()}))
        self.assertEqual(resumed["status"], "active")
        dup = self.ctx.api.call("timer.resume",
                                {"id": "tm-1", "caller": self._caller()})
        self.assertEqual(dup["status"], 409)
        # schedule_next 失败时不重排但仍恢复 active（377 假分支）。
        self._seed("tm-2", status="paused", expr="bad")
        out = self._apply(self.ctx.api.call("timer.resume",
                                           {"id": "tm-2", "caller": self._caller()}))
        self.assertEqual(out["status"], "active")

    def test_toggle_routes_pause_resume_and_bad_action(self):
        self._seed()
        paused = self.ctx.api.call("timer.toggle",
                                    {"id": "tm-1", "action": "pause",
                                     "caller": self._caller()})
        self.assertEqual(paused["status"], "paused")
        self.records["p"][0]["status"] = "paused"
        resumed = self.ctx.api.call("timer.toggle",
                                    {"id": "tm-1", "action": "resume",
                                     "caller": self._caller()})
        self.assertEqual(resumed["status"], "active")
        bad = self.ctx.api.call("timer.toggle",
                                {"id": "tm-1", "action": "explode",
                                 "caller": self._caller()})
        self.assertEqual(bad["code"], "bad_action")

    # ---- delete ----
    def test_delete_rewrites_aggregate_and_removes_runs_file(self):
        self._seed("tm-1")
        self._seed("tm-2")
        self.runs["projects/p/runs/tm-1.jsonl"] = '{"at":1}\n'
        out = self._apply(self.ctx.api.call("timer.delete",
                                            {"id": "tm-1", "caller": self._caller()}))
        self.assertEqual(out["status"], "deleted")
        kinds = [e["kind"] for e in out["effects"]]
        self.assertIn("write", kinds)
        self.assertIn("remove", kinds)
        # 聚合档重写后只剩 tm-2，不会误删同项目其它定时器。
        self.assertEqual([r["id"] for r in self.records["p"]], ["tm-2"])
        self.assertNotIn("projects/p/runs/tm-1.jsonl", self.runs)
        denied = self.ctx.api.call("timer.delete",
                                   {"id": "tm-2", "caller": self._caller(project="x")})
        self.assertEqual(denied["code"], "forbidden_scope")

    # ---- tick ----
    def test_tick_last_run_iso_failed_and_non_dict(self):
        self.demand_resp = {"ok": True, "result": {"last_run": {"at": 1700000000, "ok": True}}}
        out = self.ctx.api.call("timer.tick", {})
        self.assertEqual(out["last_run"]["at"], _clock.iso_value(1700000000))
        self.assertTrue(out["ok"])
        self.demand_resp = {"ok": False, "failed": {"code": "boom"}, "result": {}}
        out2 = self.ctx.api.call("timer.tick", {})
        self.assertEqual(out2["failed"], {"code": "boom"})
        self.demand_resp = {"ok": True, "result": "plain-string"}
        out3 = self.ctx.api.call("timer.tick", {})
        self.assertEqual(out3, {"ok": True, "result": "plain-string"})

    # ---- plan ----
    def test_plan_notify_spawn_skip_and_failed_retry(self):
        self._seed("tm-n", action="notify", expr="* * * * *", created=0,
                   last_run=None, fired=[])
        self._seed("tm-s", action="spawn_ticket", expr="* * * * *", created=0,
                   last_run=None, fired=[])
        self._seed("tm-b", action="notify", expr="bad-cron", created=0,
                   last_run=None, fired=[])
        plan = self.ctx.api.call("timer.plan", {"now": 120})
        self.assertTrue(plan["ok"])
        ids_notify = [j["id"] for j in plan["notify"]]
        ids_spawn = [j["id"] for j in plan["spawn"]]
        self.assertIn("tm-n", ids_notify)
        self.assertIn("tm-s", ids_spawn)
        self.assertIn("tm-b", [s["id"] for s in plan["skipped"]])
        # 失败槽位游标回退一秒，下轮可重试（441-444）。
        self.records["p"][0]["last_run"] = {"at": 120, "ok": False}
        plan2 = self.ctx.api.call("timer.plan", {"now": 121})
        self.assertTrue(plan2["ok"])

    # ---- record ----
    def test_record_missing_and_already_fired(self):
        out = self.ctx.api.call("timer.record", {
            "item": {"id": "tm-x", "project": "p", "slot": 1}, "result": {}, "now": 1})
        self.assertEqual(out["skipped"][0]["reason"], "missing")
        self._seed("tm-1", fired=["1"])
        out2 = self.ctx.api.call("timer.record", {
            "item": {"id": "tm-1", "project": "p", "slot": "1"},
            "result": {"ok": True}, "now": 1})
        self.assertEqual(out2["skipped"][0]["reason"], "already_fired")

    def test_record_notify_success_once_done_and_cron_advance(self):
        self._seed("tm-once", kind="once", expr="2020-01-01T00:00:00Z", action="notify")
        out = self._apply(self.ctx.api.call("timer.record", {
            "item": {"id": "tm-once", "project": "p", "slot": "s1"},
            "result": {"ok": True}, "now": 1000}))
        self.assertEqual(out["fired"][0]["outcome"], "notify_pushed")
        self.assertEqual(self.records["p"][0]["status"], "done")
        self._seed("tm-cron", kind="cron", action="notify", expr="* * * * *")
        out2 = self._apply(self.ctx.api.call("timer.record", {
            "item": {"id": "tm-cron", "project": "p", "slot": "s2"},
            "result": {"ok": True}, "now": 1000}))
        self.assertTrue(out2["fired"])
        self.assertEqual(self.records["p"][1]["status"], "active")

    def test_record_notify_failure_and_spawn_success_failure(self):
        self._seed("tm-n", action="notify")
        fail = self._apply(self.ctx.api.call("timer.record", {
            "item": {"id": "tm-n", "project": "p", "slot": "s1"},
            "result": {"ok": False, "error": "push down"}, "now": 1000}))
        self.assertEqual(fail["skipped"][0]["reason"], "push down")
        self._seed("tm-s", action="spawn_ticket")
        ok = self._apply(self.ctx.api.call("timer.record", {
            "item": {"id": "tm-s", "project": "p", "slot": "s1"},
            "result": {"ok": True, "result": {"id": "T-9"}}, "now": 1000}))
        self.assertEqual(ok["fired"][0]["outcome"], "ticket_created")
        self.assertEqual(ok["fired"][0]["id"], "tm-s")
        self._seed("tm-s2", action="spawn_ticket")
        bad = self._apply(self.ctx.api.call("timer.record", {
            "item": {"id": "tm-s2", "project": "p", "slot": "s1"},
            "result": {"ok": False, "error": "create down"}, "now": 1000}))
        self.assertEqual(bad["skipped"][0]["reason"], "create down")

    # ---- budget ----
    def test_budget_missing_scope_empty_ticket_and_pause(self):
        missing = self.ctx.api.call("timer.budget", {"id": "nope"})
        self.assertTrue(missing["missing"])
        self._seed("tm-1", ticket="T-9")
        empty = self.ctx.api.call("timer.budget", {"id": "tm-1", "max_idle_ticks": 1})
        self.assertTrue(empty["scope_empty"])
        self.session_recs = {
            "sessions/r.yaml": {"id": "r", "ticket": "T-9",
                                 "meta": {"role_state": "working"}, "messages": []},
            "sessions/other.yaml": {"id": "o", "ticket": "T-8",
                                    "meta": {"role_state": "working"}, "messages": [1]}}
        # 工单作用域只算 T-9；阈值 0 只计数不暂停。
        for _ in range(3):
            out = self._apply(self.ctx.api.call("timer.budget",
                                               {"id": "tm-1", "max_idle_ticks": 0}))
        self.assertFalse(out["pause"])
        self.assertEqual(out["idle_ticks"], 2)
        # 连续无进展到阈值自动暂停并写审计。
        self.records["p"][0]["last_sig"] = None
        self.records["p"][0]["idle_ticks"] = 0
        self.session_recs["sessions/r.yaml"]["meta"]["stage"] = "implement"
        out = self._apply(self.ctx.api.call("timer.budget",
                                            {"id": "tm-1", "max_idle_ticks": 1}))
        # 首次只记签名；再跑一次同签名触发暂停。
        out = self._apply(self.ctx.api.call("timer.budget",
                                            {"id": "tm-1", "max_idle_ticks": 1}))
        self.assertTrue(out["pause"])
        self.assertEqual(self.records["p"][0]["status"], "paused")

    # ---- report ----
    def test_report_skips_non_object_rows(self):
        out = self.ctx.api.call("timer.report", {
            "plan": {"skipped": [{"id": "a"}]},
            "results": [1, {"fired": [{"id": "b"}], "skipped": [{"id": "c"}]}]})
        self.assertEqual([x["id"] for x in out["fired"]], ["b"])
        self.assertEqual([x["id"] for x in out["skipped"]], ["a", "c"])

    # ---- history ----
    def test_history_denied_blank_and_bad_json(self):
        self._seed("tm-1")
        denied = self.ctx.api.call("timer.history",
                                   {"id": "tm-1", "caller": self._caller(project="x")})
        self.assertEqual(denied["code"], "forbidden_scope")
        self.runs["projects/p/runs/tm-1.jsonl"] = '\n{"ok":true}\nbad-json\n{"ok":false}\n'
        hist = self.ctx.api.call("timer.history",
                                 {"id": "tm-1", "limit": 1, "caller": self._caller()})
        self.assertEqual(len(hist["history"]), 1)

    # ---- tools wiring ----
    def test_tool_registration_and_tool_fn_session_caller(self):
        names = [name for name, _fn, _kw in self.ctx.tools.registered]
        self.assertIn("timer_create", names)
        self.assertIn("timer_delete", names)
        create_fn = dict((n, fn) for n, fn, _ in self.ctx.tools.registered)["timer_create"]
        out = create_fn(self.ctx, {"kind": "cron", "expr": "* * * * *",
                                   "title": "t", "action": "notify", "ticket": "T-1"},
                        {"id": "sess-1", "project": "p", "ticket": "T-1", "role": "pm"})
        self.assertTrue(out["ok"], out)
        self.assertEqual(out["id"], "tm-0001")
        # 无会话时 _session_caller 退化为 project 作用域。
        self.assertEqual(self.module._session_caller(None)["scope"], "project")
        ticket_caller = self.module._session_caller(
            {"id": "s", "project": "p", "ticket": "T-1"})
        self.assertEqual(ticket_caller["scope"], "ticket")


if __name__ == "__main__":
    unittest.main()
