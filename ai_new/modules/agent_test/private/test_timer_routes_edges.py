"""Test timer scope denials, updates and toggles, tick errors, cron rescheduling, tool wiring and the background loop."""
from __future__ import annotations

import asyncio
import copy
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from ai_new.modules.agent import secretary, timer as t  # noqa: E402
from ai_new.modules.agent_common.clock.private import _clock  # noqa: E402
from ai_new.modules.agent_common.react.private import _pure as react  # noqa: E402
from ai_new.modules.agent_common.tools.private._registry import ToolRegistry  # noqa: E402


class Clock:
    # 时间口径替身要跟真 clock 同步：路由层按 ctx.clock.iso_fields/iso_value 成形时间点。
    iso_value = staticmethod(_clock.iso_value)
    iso_fields = staticmethod(_clock.iso_fields)
    schedule_next = staticmethod(_clock.schedule_next)
    due_slots = staticmethod(_clock.due_slots)


class Api:
    def __init__(self, ctx):
        self.ctx = ctx
        self.calls = []

    def call(self, route, payload=None, caller=None):
        payload = payload or {}
        self.calls.append(route)
        if route == "clock.now":
            return {"ts": self.ctx.now}
        if route == "timer.tick":
            return {"effects": [{"kind": "append_text"}]}
        if route == "clock.sleep":
            if self.ctx.sleep_raises:
                raise RuntimeError("stop-loop")
            return {"slept": payload.get("seconds")}
        if route == "config.get":
            return {"value": self.ctx.cfg}
        if route == "store.read":
            if payload.get("module") == "agent/logs":
                return {"value": self.ctx.session_recs.get(payload.get("path"))}
            path = payload.get("path")
            if path == "messages.yaml":
                return {"value": {"missing": "missing",
                                  "forbidden_scope": "forbidden",
                                  "bad_action": "bad", "bad_cron": "bad cron",
                                  "quota_exceeded": "quota",
                                  "trigger_failed": "trigger failed",
                                  "idle_budget": "auto paused"}}
            project = path.split("/")[1]
            return {"value": {"items": copy.deepcopy(self.ctx.records.get(project, []))}}
        if route == "store.glob":
            if payload.get("module") == "agent/logs":
                return {"items": list(self.ctx.session_recs)}
            return {"items": ["projects/%s/timers.yaml" % p for p in self.ctx.records]}
        if route == "sessions.read":
            return {"value": self.ctx.session_recs.get(payload.get("path"))}
        if route == "codec.digest":
            return {"hex": "sig-%s" % (payload.get("text") or "")}
        if route == "store.next_seq":
            return {"seq": self.ctx.seq}
        if route == "store.read_text":
            return {"value": self.ctx.runs}
        if route == "codec.json_encode":
            return {"text": json.dumps(payload["value"])}
        if route == "codec.json_decode":
            return {"ok": True, "value": json.loads(payload["text"])}
        if route == "secretary.push":
            if self.ctx.push_raises:
                raise ValueError("push down")
            return self.ctx.push_result
        if route == "tickets.create":
            return self.ctx.ticket_result
        raise AssertionError(route)


class Runtime:
    def __init__(self):
        self.rows = []

    def apply(self, row):
        self.rows.append(row)


class Tools:
    def __init__(self):
        self.rows = []

    def has(self, name):
        return name == "timer_list"

    def register(self, *args, **kwargs):
        self.rows.append((args, kwargs))


class Ctx:
    def __init__(self):
        self.now = 1000
        self.cfg = {"min_interval_s": 0, "max_per_project": 3, "tick_interval_s": 1,
                    "max_catchup": 2, "default_tz": "Asia/Shanghai"}
        self.records = {}
        self.session_recs = {}
        self.runs = ""
        self.seq = 1
        self.sleep_raises = True
        self.push_result = {"ok": True}
        self.ticket_result = {"ok": True, "id": "T1"}
        self.push_raises = False
        self.api = Api(self)
        self.clock = Clock()
        self.runtime = Runtime()

    def apply(self):
        return self.runtime.rows


def caller(scope="project", project="p", ticket=""):
    return {"scope": scope, "project": project, "ticket": ticket,
            "session": "s", "role": "pm"}


def payload(**kw):
    row = {"kind": "cron", "expr": "* * * * *", "title": "t", "action": "notify",
           "project": "p", "caller": caller()}
    row.update(kw)
    return row


def apply(ctx, res):
    for effect in res.get("effects") or []:
        if effect.get("kind") == "write":
            project = effect["path"].split("/")[1]
            ctx.records.setdefault(project, [])
            ctx.records[project] = effect["value"]["items"]
    return res


def tick(ctx, now):
    """测试替身：按 timer-tick 需求的显式顺序跑 plan → 触发 → record。"""
    plan = t._route_plan(ctx, {"now": now})
    out = {"ok": True, "fired": [], "skipped": list(plan.get("skipped") or []),
           "effects": []}
    for job in plan.get("notify") or []:
        try:
            res = ctx.api.call("secretary.push", {
                "project": job["project"], "msg_id": job["msg_id"],
                "text": job["text"], "fields": {"source": "timer"}})
        except Exception as exc:  # noqa: BLE001 —— 与需求可选步骤一致
            res = {"ok": False, "error": str(exc)}
        rec = t._route_record(ctx, {"item": job, "result": res, "now": plan.get("now")})
        apply(ctx, rec)
        out["fired"].extend(rec.get("fired") or [])
        out["skipped"].extend(rec.get("skipped") or [])
    for job in plan.get("spawn") or []:
        try:
            res = ctx.api.call("tickets.create", job.get("request") or {})
        except Exception as exc:  # noqa: BLE001
            res = {"ok": False, "error": str(exc)}
        rec = t._route_record(ctx, {"item": job, "result": res,
                                    "now": plan.get("now")})
        apply(ctx, rec)
        out["fired"].extend(rec.get("fired") or [])
        out["skipped"].extend(rec.get("skipped") or [])
    return out


class RecordEdgeTest(unittest.TestCase):
    def test_record_missing_and_already_fired(self):
        ctx = Ctx()
        out = t._route_record(ctx, {"item": {"id": "tm-x", "project": "p", "slot": 1},
                                    "result": {}, "now": 1})
        self.assertEqual(out["skipped"][0]["reason"], "missing")
        ctx.records["p"] = [{"id": "tm-1", "project": "p", "fired": ["1"],
                             "action": "notify", "attempts": 0}]
        out = t._route_record(ctx, {"item": {"id": "tm-1", "project": "p", "slot": "1"},
                                    "result": {"ok": True}, "now": 1})
        self.assertEqual(out["skipped"][0]["reason"], "already_fired")

    def test_report_skips_non_objects_and_tick_non_dict(self):
        out = t._route_report(Ctx(), {"plan": {"skipped": [{"id": "a"}]},
                                     "results": [1, {"fired": [{"id": "b"}],
                                                     "skipped": [{"id": "c"}]}]})
        self.assertEqual([x["id"] for x in out["fired"]], ["b"])
        self.assertEqual([x["id"] for x in out["skipped"]], ["a", "c"])
        ctx = Ctx()
        ctx.demand_engine = type("D", (), {"run_callable": lambda self, n, p: {"ok": True,
                                                                               "result": "x"}})()
        self.assertEqual(t._route_tick(ctx, {}), {"ok": True, "result": "x"})


class TimerRoutesEdgeTest(unittest.TestCase):
    def test_timer_tool_schemas_and_ticket_defaults_in_both_orders(self):
        ctx = Ctx()
        original_call = ctx.api.call

        def call(route, data, caller=None):
            if route == "store.read" and data["path"] == "messages.yaml":
                path = Path(__file__).resolve().parents[2] / data["module"] / "data/messages.yaml"
                return {"value": yaml.safe_load(path.read_text(encoding="utf-8"))}
            if route == "scope.args":
                return data
            if route == "timer.create":
                return t._route_create(ctx, data)
            if route == "timer.list":
                return t._route_list(ctx, data)
            return original_call(route, data, caller)

        ctx.api.call = call
        session = {"project": "p", "ticket": "T-1", "role": "pm"}
        orders = (t._register_tools, secretary._register_timer_tools)
        first_schemas = None
        for first, second in (orders, orders[::-1]):
            with self.subTest(first=first.__module__):
                ctx.tools = ToolRegistry(ctx)
                first(ctx)
                second(ctx)
                selected = ctx.tools.pick([], "pm")
                schemas = {s["function"]["name"]: s["function"]
                           for s in react.schemas({"tools": selected})}
                if first_schemas is None:
                    first_schemas = schemas
                else:
                    self.assertEqual(schemas, first_schemas)
                create = schemas["timer_create"]["parameters"]
                self.assertEqual(set(create["required"]), {"kind", "expr", "title", "action"})
                self.assertNotIn("project", create["properties"])
                self.assertIn("spawn_ticket", create["properties"]["role"]["description"])
                listing = schemas["timer_list"]
                self.assertIn("ticket", listing["description"])
                self.assertEqual(listing["parameters"]["required"], [])
                self.assertEqual(listing["parameters"]["properties"]["id"]["type"], "string")
                for name in ("timer_pause", "timer_resume", "timer_delete"):
                    self.assertEqual(schemas[name]["parameters"]["required"], ["id"])

                ctx.records = {}
                args = {"kind": "cron", "expr": "0 9 * * *", "title": "Review", "tz": "UTC"}
                execute = ctx.tools.execute
                rejected = asyncio.run(execute("timer_create", args, session))
                self.assertEqual(rejected["code"], "bad_action")
                created = asyncio.run(execute("timer_create", dict(args, action="notify"), session))
                self.assertTrue(created["ok"])
                apply(ctx, created)
                self.assertEqual(asyncio.run(execute("timer_list", {}, {"project": "p"}))["total"], 1)
                self.assertEqual(asyncio.run(execute("timer_list", {}, session))["total"], 0)
                matched = asyncio.run(execute("timer_list", {"id": created["id"]}, session))
                self.assertEqual([row["id"] for row in matched["items"]], [created["id"]])

    def test_create_scope_and_quota(self):
        ctx = Ctx()
        denied = t._route_create(ctx, payload(caller=caller(project="x")))
        self.assertEqual(denied["code"], "forbidden_scope")
        denied = t._route_create(ctx, payload(caller=caller(scope="ticket",
                                                             ticket="a")))
        self.assertEqual(denied["code"], "forbidden_scope")
        ctx.cfg["max_per_project"] = 1
        ctx.records["p"] = [{"id": "tm-1", "project": "p"}]
        self.assertEqual(t._route_create(ctx, payload())["code"], "quota_exceeded")
        ctx.cfg["max_per_project"] = 0
        ctx.seq = 2
        ok = t._route_create(ctx, payload(kind="once",
                                          expr="2020-01-01T00:00:00Z"))
        self.assertEqual(ok["id"], "tm-0002")
        self.assertTrue(ok["effects"])

    def test_list_update_toggle_and_missing(self):
        ctx = Ctx()
        ctx.records["p"] = [{"id": "tm-1", "project": "p", "title": "a",
                             "kind": "cron", "expr": "* * * * *",
                             "tz": "UTC", "status": "active", "signature": "s"}]
        rows = t._route_list(ctx, payload(id="tm-1"))
        self.assertEqual(rows["total"], 1)
        rows = t._route_list(ctx, payload(id="none"))
        self.assertEqual(rows["total"], 0)
        self.assertEqual(t._route_update(ctx, payload(id="none"))["code"], "not_found")
        bad = t._route_update(ctx, payload(id="tm-1", expr="bad"))
        self.assertEqual(bad["code"], "bad_cron")
        good = t._route_update(ctx, payload(id="tm-1", title="b"))
        self.assertTrue(good["ok"])
        self.assertEqual(t._route_toggle(ctx, payload(id="tm-1",
                                                      action="bad"))["code"],
                         "bad_action")
        paused = t._route_toggle(ctx, payload(id="tm-1", action="pause"))
        self.assertEqual(paused["status"], "paused")
        # 暂停态要落盘后才有状态守卫的语义：桩里手动把写回结果落到记录上。
        ctx.records["p"][0]["status"] = "paused"
        ctx.cfg["min_interval_s"] = 0
        resumed = t._route_toggle(ctx, payload(id="tm-1", action="resume"))
        self.assertEqual(resumed["status"], "active")
        ctx.records["p"][0]["status"] = "paused"
        ctx.records["p"][0]["expr"] = "bad"
        self.assertEqual(t._route_toggle(ctx, payload(id="tm-1",
                                                      action="resume"))["status"],
                         "active")
        self.assertEqual(t._baseline([{"id": "x"}, {"id": "tm-x"},
                                      {"id": "tm-3"}]), 3)
        self.assertEqual(t._route_delete(ctx, payload(id="tm-1"))["status"],
                         "deleted")
        self.assertEqual(t._route_history(ctx, payload(id="none"))["code"],
                         "not_found")

    def test_tick_due_failures_and_cron_advance(self):
        ctx = Ctx()
        ctx.records["p"] = [{"id": "tm-1", "project": "p", "title": "a",
                             "kind": "cron", "expr": "bad", "tz": "UTC",
                             "action": "notify", "status": "active",
                             "created": 0, "attempts": 0, "fired": []}]
        out = tick(ctx, 100)
        self.assertEqual(out["skipped"][0]["reason"], "bad_cron")
        ctx.records["p"][0]["expr"] = "* * * * *"
        out = tick(ctx, 120)
        self.assertTrue(out["fired"])
        # 触发后 next_at 必须严格晚于触发时刻：停在 120 就是「下次=刚才那一分」
        self.assertEqual(ctx.records["p"][0]["next_at"], 180)
        ctx.push_raises = True
        ctx.records["p"][0]["last_run"] = {"at": 0}
        ctx.records["p"][0]["fired"] = []
        out = tick(ctx, 120)
        self.assertEqual(out["skipped"][0]["reason"], "push down")
        ctx.push_raises = False
        ctx.clock.schedule_next = lambda p: {"ok": False}
        ctx.records["p"][0]["kind"] = "cron"
        ctx.records["p"][0]["expr"] = "* * * * *"
        ctx.records["p"][0]["last_run"] = {"at": 0}
        ctx.records["p"][0]["fired"] = []
        ctx.records["p"][0]["status"] = "active"
        tick(ctx, 120)
        ctx.clock.schedule_next = staticmethod(_clock.schedule_next)
        ctx.records["p"][0]["kind"] = "once"
        ctx.records["p"][0]["expr"] = "1970-01-01T00:02:00Z"
        ctx.records["p"][0]["last_run"] = {"at": 0}
        ctx.records["p"][0]["fired"] = []
        out = tick(ctx, 120)
        self.assertEqual(ctx.records["p"][0]["status"], "done")

    def test_history_blank_lines_and_tools(self):
        ctx = Ctx()
        ctx.records["p"] = [{"id": "tm-1", "project": "p", "kind": "cron",
                             "expr": "* * * * *", "status": "active"}]
        ctx.runs = '\n{"ok":true}\nbad-json\n{"ok":false}\n'
        orig = ctx.api.call

        def selective(route, payload=None, caller=None):
            if route == "store.read_text":
                return {"value": ctx.runs}
            if route == "codec.json_decode":
                try:
                    return {"ok": True, "value": json.loads(payload["text"])}
                except ValueError:
                    return {"ok": False}
            return orig(route, payload, caller)

        ctx.api.call = selective
        hist = t._route_history(ctx, payload(id="tm-1", limit=1))
        self.assertEqual(len(hist["history"]), 1)
        ctx.tools = None
        t._register_tools(ctx)
        ctx.tools = Tools()
        ctx.api.call = lambda route, payload=None, caller=None: (
            {"value": {"tool_timer_list_desc": "list"}}
            if route == "store.read" else {"ts": 1} if route == "clock.now" else
            (_ for _ in ()).throw(AssertionError(route)))
        t._register_tools(ctx)
        self.assertEqual(len(ctx.tools.rows), 4)
        fn = ctx.tools.rows[0][0][3]
        ctx.api.call = lambda route, p=None, caller=None: {"ok": True,
                                                           "received": p}
        out = fn(ctx, {"kind": "cron"}, {"id": "s", "project": "p", "ticket": "t"})
        self.assertEqual(out["received"]["caller"]["scope"], "ticket")
        self.assertEqual(t._session_caller(None)["scope"], "project")

    def test_start_loop_effect_and_error(self):
        ctx = Ctx()
        captured = {}

        class Thread:
            def __init__(self, target, daemon, name):
                captured["target"] = target

            def start(self):
                try:
                    captured["target"]()
                except RuntimeError:
                    pass

        with mock.patch.object(t.threading, "Thread", Thread):
            self.assertTrue(t.start(ctx))
        self.assertEqual(len(ctx.runtime.rows), 0)
        ctx.sleep_raises = True
        ctx.tools = None
        ctx.api.call = lambda route, payload=None, caller=None: (
            (_ for _ in ()).throw(RuntimeError("tick down"))
            if route == "timer.tick" else
            (_ for _ in ()).throw(RuntimeError("stop-loop"))
            if route == "clock.sleep" else
            {"value": {"tick_interval_s": 0}}
            if route == "config.get" else None)
        try:
            captured["target"]()
        except RuntimeError:
            pass
        ctx.cfg = {}
        ctx.api.call = lambda route, payload=None, caller=None: (
            {"value": {}} if route == "config.get" else
            (_ for _ in ()).throw(RuntimeError("stop-loop")))
        try:
            captured["target"]()
        except RuntimeError:
            pass


if __name__ == "__main__":
    unittest.main()


class BudgetTest(unittest.TestCase):
    """进展预算：首次记签名、同签名计闲置、到阈值自动暂停、有进展清零。"""

    def test_budget_idle_ticks_then_pause_then_progress(self):
        ctx = Ctx()
        ctx.records["p"] = [{"id": "tm-1", "project": "p", "status": "active",
                             "action": "notify", "fired": []}]
        ctx.session_recs = {
            "sessions/role-1.yaml": {
                "id": "role-1", "project": "p",
                "meta": {"role_state": "working", "stage": "implement",
                         "stage_actions": ["a"], "stage_artifacts": [],
                         "stage_commands": []},
                "messages": [{"role": "x"}]},
            # 读不回的脏条目跳过；他项目会话不进本预算作用域
            "sessions/null.yaml": None,
            "sessions/skip.yaml": {"id": "skip", "project": "other",
                                   "meta": {"role_state": "working"},
                                   "messages": []}}
        # 首次观测：只记签名不计闲置
        out = t._route_budget(ctx, {"id": "tm-1", "project": "p", "max_idle_ticks": 2})
        self.assertTrue(out["ok"])
        self.assertEqual(out["idle_ticks"], 0)
        self.assertFalse(out["pause"])
        apply(ctx, out)
        # 同签名：计闲置但未到阈值
        out = t._route_budget(ctx, {"id": "tm-1", "project": "p", "max_idle_ticks": 2})
        self.assertEqual(out["idle_ticks"], 1)
        self.assertFalse(out["pause"])
        apply(ctx, out)
        # 连续无进展到阈值：自动暂停并留审计
        out = t._route_budget(ctx, {"id": "tm-1", "project": "p", "max_idle_ticks": 2})
        self.assertTrue(out["pause"])
        self.assertEqual(out["effects"][0]["kind"], "append_text")
        apply(ctx, out)
        self.assertEqual(ctx.records["p"][0]["status"], "paused")
        self.assertEqual(ctx.records["p"][0]["paused_reason"], "idle_budget")
        # 有进展：闲置清零不暂停
        ctx.session_recs["sessions/role-1.yaml"]["meta"]["stage"] = "verify"
        out = t._route_budget(ctx, {"id": "tm-1", "project": "p", "max_idle_ticks": 2})
        self.assertEqual(out["idle_ticks"], 0)
        self.assertFalse(out["pause"])

    def test_budget_missing_scope_empty_ticket_scope_and_off(self):
        ctx = Ctx()
        self.assertTrue(t._route_budget(ctx, {"id": "nope"})["missing"])
        ctx.records["p"] = [{"id": "tm-1", "project": "p", "ticket": "T-9",
                             "status": "active", "action": "notify", "fired": []}]
        out = t._route_budget(ctx, {"id": "tm-1", "project": "p", "max_idle_ticks": 1})
        self.assertTrue(out["scope_empty"])
        self.assertEqual(out["effects"], [])
        # 工单作用域：只算挂在本工单上的会话
        ctx.session_recs = {
            "sessions/r.yaml": {"id": "r", "ticket": "T-9",
                                "meta": {"role_state": "working"}, "messages": []},
            "sessions/other.yaml": {"id": "other", "ticket": "T-8",
                                    "meta": {"role_state": "working"}, "messages": [1]}}
        # 阈值 0 = 只计数不暂停
        for _ in range(3):
            out = t._route_budget(ctx, {"id": "tm-1", "project": "p", "max_idle_ticks": 0})
            apply(ctx, out)
        self.assertFalse(out["pause"])
        self.assertEqual(out["idle_ticks"], 2)
