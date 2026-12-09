"""timer 路由边界：跨域拒绝、更新/翻转、tick 失败与 cron 重排、工具接线与后台循环。"""
from __future__ import annotations

import copy
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from ai_new.modules.agent import timer as t  # noqa: E402
from ai_new.modules.agent_common.clock.private import _clock  # noqa: E402


class Clock:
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
    """测试替身：按真实存储语义落盘 —— write 整档覆盖，update 锁内按 id 合并。"""
    for effect in res.get("effects") or []:
        if effect.get("kind") == "write":
            project = effect["path"].split("/")[1]
            ctx.records.setdefault(project, [])
            ctx.records[project] = effect["value"]["items"]
        elif effect.get("kind") == "update":
            project = effect["path"].split("/")[1]
            args = dict(effect.get("args") or {})
            args["rec"] = {"items": list(ctx.records.get(project) or [])}
            merged = t._pure.mergeitems(args)
            ctx.records[project] = merged["items"]
        elif effect.get("kind") == "remove":
            project = effect["path"].split("/")[1]
            ctx.records.pop(project, None)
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
        self.assertEqual(t._route_toggle(ctx, payload(id="tm-1",
                                                      action="pause"))["status"],
                         "paused")
        ctx.cfg["min_interval_s"] = 0
        self.assertEqual(t._route_toggle(ctx, payload(id="tm-1",
                                                      action="resume"))["status"],
                         "active")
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

class MergeItemsTest(unittest.TestCase):
    """台账合并：项目内所有定时器共用一个文件，只能按 id 叠加，不能整档覆盖。"""

    def test_same_id_replaced_new_appended_drop_removed(self):
        out = t._pure.mergeitems({
            "rec": {"items": [{"id": "a", "v": 1}, {"id": "b", "v": 2}]},
            "items": [{"id": "b", "v": 3}, {"id": "c", "v": 4}],
            "drop": ["a"]})
        self.assertEqual([(r["id"], r["v"]) for r in out["items"]], [("b", 3), ("c", 4)])

    def test_missing_base_starts_from_empty(self):
        """项目第一次写台账时文件还不存在：按空档起算，不能因为没底档就丢掉这批。"""
        out = t._pure.mergeitems({"items": [{"id": "a"}], "drop": []})
        self.assertEqual([r["id"] for r in out["items"]], ["a"])

    def test_non_dict_items_ignored(self):
        out = t._pure.mergeitems({"rec": {"items": [{"id": "a"}]},
                                  "items": ["bad", None], "drop": []})
        self.assertEqual([r["id"] for r in out["items"]], ["a"])


class WriteIntentTest(unittest.TestCase):
    """写回只交"这一批变化"：整档快照在并发下会被后写的抹掉。"""

    def test_record_emits_merge_intent(self):
        ctx = Ctx()
        ctx.records["p"] = [{"id": "tm-1", "project": "p", "fired": [],
                             "action": "notify", "attempts": 0}]
        out = t._route_record(ctx, {"item": {"id": "tm-1", "project": "p", "slot": "s"},
                                    "result": {"ok": True}, "now": 5})
        self.assertEqual([e.get("kind") for e in out["effects"]], ["append_text", "update"])
        eff = out["effects"][1]
        self.assertEqual(eff["fn"], "timer.mergeitems")
        self.assertEqual([r["id"] for r in eff["args"]["items"]], ["tm-1"])
        self.assertEqual(eff["args"]["drop"], [])
        self.assertFalse(eff["create"])

    def test_delete_drops_one_record_not_the_file(self):
        """删除是删记录：旧写法 remove 整个项目 timers.yaml，删一条等于清空全项目。"""
        ctx = Ctx()
        ctx.records["p"] = [{"id": "tm-1", "project": "p", "status": "active",
                             "action": "notify", "fired": []},
                            {"id": "tm-2", "project": "p", "status": "active",
                             "action": "notify", "fired": []}]
        out = t._route_delete(ctx, {"id": "tm-1", "caller": caller()})
        kinds = [e.get("kind") for e in out["effects"]]
        self.assertNotIn("remove", kinds)
        self.assertEqual(out["effects"][0]["args"]["drop"], ["tm-1"])
        apply(ctx, out)
        self.assertEqual([r["id"] for r in ctx.records["p"]], ["tm-2"])

    def test_create_marks_create_for_first_file(self):
        ctx = Ctx()
        out = t._route_create(ctx, payload(project="p-new", title="首个",
                                           caller=caller(project="p-new")))
        eff = [e for e in out["effects"] if e.get("kind") == "update"][0]
        self.assertTrue(eff["create"])

