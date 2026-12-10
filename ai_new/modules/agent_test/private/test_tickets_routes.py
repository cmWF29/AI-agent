"""工单路由闭环：建、发、备注、拆、结、改挂、停滞扫描全部走真实路由函数。

只替换 I/O 出口（store/config/clock/runtime），纯函数与守卫仍用生产实现，
避免用 mock 把错误分支“演”过去。
"""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from ai_new.modules.agent import tickets  # noqa: E402
from ai_new.modules.agent.tickets.private import _pure  # noqa: E402
from ai_new.modules.agent.sessions.private import _run_pure as run_pure  # noqa: E402

PATHS = {
    "record": "projects/{project}/tickets/{id}/ticket.yaml",
    "project_record": "{project}.yaml",
    "glob": "projects/*/tickets/T-*/ticket.yaml",
    "walk_glob": "**/tickets/T-*/ticket.yaml",
    "root": "projects",
}
MSGS = {
    "missing": "缺单", "project_archived": "项目归档", "ticket_closed": "已结单",
    "pm_started": "PM 已启动", "default_title": "默认标题", "ticket_conflict": "冲突 {id}",
    "pm_intro": "工单 {ticket} {title} {goal}", "child_open": "子单 {id} 未结",
    "close_accepted": "通过", "close_rejected": "驳回", "child_split": "拆出 {child}",
    "too_many_children": "超过 {max}", "audit_title": "审计 {id}",
    "audit_goal": "检查 {id}", "child_closed": "子单 {id} 已结",
    "bad_children_list": "子单要列表", "bad_child": "子单形状坏",
    "bad_project_type": "项目类型坏", "bad_text_type": "文本类型坏",
    "bad_text_long": "文本太长", "bad_nonempty": "字段空", "bad_from_to_same": "同值",
}


class ApiError(Exception):
    def __init__(self, message, code="", status=0):
        super().__init__(message)
        self.code = code
        self.status = status


class Runtime:
    def __init__(self):
        self.calls = []
        self.dispatched = []
        self.stopped = []

    def call(self, name, payload):
        self.calls.append((name, payload))
        if name == "session-spawn":
            return {"id": "S-PM"}
        if name == "ticket-create":
            return {"id": "T-CHILD"}
        return {}

    def dispatch(self, payload):
        self.dispatched.append(payload)

    def stop(self, sid):
        self.stopped.append(sid)


class Demand:
    def __init__(self):
        self.calls = []

    def run_callable(self, name, payload):
        self.calls.append((name, payload))


class ToolBox:
    def __init__(self):
        self.rows = []

    def register_demand(self, *args, **kwargs):
        self.rows.append((args, kwargs))


class Ctx:
    """按路由名分发的假 ctx：只在 I/O 出口做表，不绕过业务函数。"""

    ApiError = ApiError

    def __init__(self):
        self.api = self
        self.records = {}
        self.config = {"tickets.paths": PATHS, "tickets.max_children": 2}
        self.messages = dict(MSGS)
        self.runtime = Runtime()
        self.demand_engine = Demand()
        self.tools = ToolBox()
        self.claim = {"claimed": True}
        self.settles = []
        self.calls = []
        self.exists = False
        self.digest = "a" * 64
        self.walk_rows = []
        self.since = 1
        self.reused = None
        self.log_items = []
        self.appends = []
        self.registrations = []

    def register(self, name, fn, desc=None, module=None, stream=False, internal=False,
                 writes=False, **kw):
        # internal 标记必须被假 ctx 接住：发消息能驱动岗位执行命令，只给进程内调
        # writes/stream 同样要接住，否则 setup 传关键字就 TypeError（签名漂移的假红）。
        self.registrations.append((name, fn, desc, module, internal))

    def call(self, name, payload=None, caller=None):
        payload = payload or {}
        self.calls.append((name, payload))
        if name == "config.get":
            return {"value": self.config.get(payload.get("key"))}
        if name == "store.read":
            key = (payload.get("module"), payload.get("path"))
            if payload.get("module") == "agent/tickets" and payload.get("path") == "messages.yaml":
                return {"value": dict(self.messages)}
            return {"value": self.records.get(key)}
        if name == "store.glob":
            pattern = payload.get("pattern") or ""
            if pattern.startswith("projects/*/tickets/"):
                tid = pattern.split("/")[3]
                items = [k[1] for k, v in self.records.items()
                         if k[0] == "agent/tickets" and "/tickets/%s/" % tid in k[1]]
                return {"items": items}
            if payload.get("module") == "agent/logs":
                return {"items": list(self.log_items)}
            return {"items": []}
        if name == "store.walk":
            return {"rows": self.walk_rows}
        if name == "store.exists":
            return {"exists": self.exists}
        if name == "store.claim":
            return dict(self.claim)
        if name == "store.settle":
            self.settles.append(payload)
            return {}
        if name == "store.append_text":
            self.appends.append(payload)
            return {}
        if name == "runtime.apply":
            # 模块交 effect、runtime 照单执行：审计行只能从这里落盘
            eff = (payload or {}).get("effect") or {}
            if isinstance(eff, dict) and eff.get("kind") == "append_text":
                self.appends.append(eff)
            return {"ok": True}
        if name == "store.next_seq":
            return {"seq": 1}
        if name == "clock.now":
            return {"iso": "2026-11-25T10:00:00", "ts": "T"}
        if name == "clock.since":
            return {"seconds": self.since}
        if name == "codec.digest":
            return {"hex": self.digest}
        if name == "logs.purge":
            return {"effects": [{"kind": "purged"}]}
        if name == "projects.missing":
            return {"ok": False, "code": "project_missing"}
        if name == "ops.assemble":
            return {"scan": payload.get("parts", {}).get("scan", []), "effects": []}
        if name.startswith("tickets."):
            fn = getattr(_pure, name.split(".", 1)[1], None)
            if fn is None:
                return {"ok": True}
            return fn(payload)
        raise AssertionError("unexpected route %s" % name)


def ticket(status="open", **kw):
    rec = {"id": "T-1", "project": "P", "status": status, "pm": "S-PM",
           "roles": [], "history": [], "children": [], "title": "标题"}
    rec.update(kw)
    return rec


class LookupTest(unittest.TestCase):
    def setUp(self):
        tickets._TICKET_PROJECT.clear()
        self.ctx = Ctx()

    def test_lookup_ambiguous_owner_and_missing(self):
        self.ctx.records[("agent/tickets", "projects/A/tickets/T-1/ticket.yaml")] = {}
        self.ctx.records[("agent/tickets", "projects/B/tickets/T-1/ticket.yaml")] = {}
        with self.assertRaises(ApiError) as err:
            tickets._lookup_project(self.ctx, "T-1")
        self.assertEqual(err.exception.code, "ticket_ambiguous")
        self.assertEqual(tickets._lookup_project(self.ctx, "none"), "")
        self.assertEqual(tickets._lookup_project(self.ctx, ""), "")
        self.assertEqual(tickets._ticket_path(self.ctx, "T-1", "P"),
                         "projects/P/tickets/T-1/ticket.yaml")

    def test_project_state_blank_and_values(self):
        self.assertEqual(tickets._project_state(self.ctx, ""),
                         {"archived": False, "roles": [], "exists": False})
        self.ctx.records[("agent/projects", "P.yaml")] = {
            "archived": True, "overrides": {"roles": ["pm", 2]}}
        self.assertEqual(tickets._project_state(self.ctx, "P"),
                         {"archived": True, "roles": ["pm", "2"], "exists": True})


class SendNoteTest(unittest.TestCase):
    def setUp(self):
        tickets._TICKET_PROJECT.clear()
        self.ctx = Ctx()
        self.path = "projects/P/tickets/T-1/ticket.yaml"

    def test_send_error_paths_and_success(self):
        self.assertEqual(tickets._route_send(self.ctx, {"id": "T-1", "text": "x"})["code"],
                         "not_found")
        self.ctx.records[("agent/tickets", self.path)] = ticket(status="closed")
        self.assertEqual(tickets._route_send(self.ctx, {"id": "T-1", "text": "x"})["code"],
                         "ticket_closed")
        self.ctx.records[("agent/tickets", self.path)] = ticket()
        self.ctx.records[("agent/projects", "P.yaml")] = {"archived": True}
        self.assertEqual(tickets._route_send(self.ctx, {"id": "T-1", "text": "x"})["code"],
                         "project_archived")
        self.ctx.records[("agent/projects", "P.yaml")] = {}
        self.ctx.records[("agent/tickets", self.path)] = ticket(pm="")
        self.assertEqual(tickets._route_send(self.ctx, {"id": "T-1", "text": "x"})["code"],
                         "no_session")
        self.ctx.records[("agent/tickets", self.path)] = ticket()
        out = tickets._route_send(self.ctx, {"id": "T-1", "text": " hi ", "target": "pm"})
        self.assertEqual(out["id"], "T-1")
        self.assertEqual(out["effects"][0]["id"], "session-send")
        self.assertEqual(out["effects"][1]["key"], "S-PM")
        self.assertEqual(tickets._route_send(self.ctx, {"id": "T-1", "text": ""})["code"],
                         "empty_text")
        self.assertEqual(tickets._route_send(self.ctx, {"id": "T-1", "text": 1})["code"],
                         "bad_input")

    def test_note_write_errors_and_success(self):
        self.assertEqual(tickets._route_note_write(self.ctx, {"id": "T-1", "text": "x"})["code"],
                         "not_found")
        self.ctx.records[("agent/tickets", self.path)] = ticket(status="closed")
        self.assertEqual(tickets._route_note_write(self.ctx, {"id": "T-1", "text": "x"})["code"],
                         "ticket_closed")
        self.ctx.records[("agent/tickets", self.path)] = ticket()
        self.ctx.records[("agent/projects", "P.yaml")] = {"archived": True}
        self.assertEqual(tickets._route_note_write(self.ctx, {"id": "T-1", "text": "x"})["code"],
                         "project_archived")
        self.ctx.records[("agent/projects", "P.yaml")] = {}
        self.assertEqual(tickets._route_note_write(self.ctx, {"id": "T-1", "text": 1})["code"],
                         "bad_input")
        self.assertEqual(tickets._route_note_write(self.ctx, {"id": "T-1", "text": " "})["code"],
                         "empty_text")
        out = tickets._route_note_write(self.ctx, {"id": "T-1", "text": " 备注 "})
        # 写回只交"改这一点"的意图：整档 write 会把并发写回抹掉
        self.assertEqual(out["effects"][0]["kind"], "update")
        self.assertIn(out["effects"][0]["fn"], ("tickets.note", "tickets.freezemark"))
        self.assertEqual(out["note"], "备注")
        self.assertGreaterEqual(out["history_count"], 1)


class SetupTest(unittest.TestCase):
    def test_setup_registers_routes_tools_and_handler(self):
        ctx = Ctx()
        self.assertTrue(tickets.setup(ctx))
        self.assertTrue(any(r[0] == "tickets.close" for r in ctx.registrations))
        self.assertEqual(len(ctx.tools.rows), 7)
        handler = dict((r[0], r[1]) for r in ctx.registrations)["tickets.msg"]
        self.assertEqual(handler(ctx, {"tpl": "{a}", "vars": {"a": "x"},
                                       "paths": {"x": 1}})["text"], "x")
        self.assertEqual(handler(ctx, {"tpl": "", "vars": {}})["text"], "")
        self.assertEqual(tickets._route_record_path(ctx, {"id": "T-9"}),
                         {"path": "tickets/T-9/ticket.yaml"})
        self.assertEqual(tickets._route_record_path(ctx, {"id": "T-9", "project": "P"}),
                         {"path": "projects/P/tickets/T-9/ticket.yaml"})


class CreateTest(unittest.TestCase):
    def setUp(self):
        tickets._TICKET_PROJECT.clear()
        self.ctx = Ctx()
        self.ctx.records[("agent/projects", "P.yaml")] = {"archived": False}

    def test_validate_and_claim_replay_paths(self):
        self.assertEqual(tickets._route_create(self.ctx, {"project": 1})["code"], "bad_project")
        self.ctx.claim = {"claimed": False, "status": "done", "result_digest": "T-1"}
        self.ctx.records[("agent/tickets", "projects/P/tickets/T-1/ticket.yaml")] = ticket()
        out = tickets._route_create(self.ctx, {"project": "P", "title": "x"})
        self.assertTrue(out["reused"])
        # 台账 done、实体不在：不只报 ghost —— 标 broken + 留告警 + 就地重建
        self.ctx.claim = {"claimed": False, "status": "done", "result_digest": ""}
        old_create = tickets._create
        tickets._create = lambda ctx, payload: {"ok": True, "id": "T-2"}
        try:
            rebuilt = tickets._route_create(self.ctx, {"project": "P", "title": "x"})
        finally:
            tickets._create = old_create
        self.assertEqual(rebuilt.get("id"), "T-2")
        self.assertEqual(self.ctx.settles[0]["status"], "broken")
        self.assertEqual(self.ctx.settles[0]["error_code"], "ghost_entity")
        self.assertIn("idem_ghost", self.ctx.appends[0]["text"])
        self.ctx.claim = {"claimed": False, "status": "abandoned"}
        with self.assertRaises(ApiError) as err:
            tickets._route_create(self.ctx, {"project": "P", "title": "x"})
        self.assertEqual(err.exception.code, "idem_abandoned")
        self.ctx.claim = {"claimed": False, "status": "claimed"}
        with self.assertRaises(ApiError) as err:
            tickets._route_create(self.ctx, {"project": "P", "title": "x"})
        self.assertEqual(err.exception.code, "idem_in_flight")

    def test_create_validation_project_and_exception(self):
        self.ctx.claim = {"claimed": True}
        self.assertEqual(tickets._route_create(self.ctx, {"project": "", "title": "x"})["code"],
                         "missing_project")
        self.ctx.records.pop(("agent/projects", "P.yaml"))
        self.assertEqual(tickets._route_create(self.ctx, {"project": "P", "title": "x"})["code"],
                         "project_missing")
        self.ctx.records[("agent/projects", "P.yaml")] = {}
        old = tickets._create
        tickets._create = lambda ctx, payload: (_ for _ in ()).throw(RuntimeError("boom"))
        try:
            with self.assertRaises(RuntimeError):
                tickets._route_create(self.ctx, {"project": "P", "title": "x"})
        finally:
            tickets._create = old
        self.assertEqual(self.ctx.settles[-1]["status"], "failed")
        self.assertIsNone(tickets._reuse_created(self.ctx, ""))
        self.assertIsNone(tickets._reuse_created(self.ctx, "T-GONE"))

    def test_create_guards_conflict_and_success(self):
        self.ctx.claim = {"claimed": True}
        out = tickets._route_create(self.ctx, {"project": "P", "title": "x",
                                               "goal": "g", "kind": "stall-audit"})
        self.assertTrue(out["id"].startswith("T-20261125-"))
        self.assertEqual(self.ctx.settles[-1]["status"], "done")
        self.assertEqual(out["effects"][0]["kind"], "write")
        self.ctx.records[("agent/projects", "P.yaml")] = {"archived": True}
        self.assertEqual(tickets._route_create(self.ctx, {"project": "P", "title": "x"})["code"],
                         "project_archived")
        self.ctx.records[("agent/projects", "P.yaml")] = {"overrides": {"roles": ["pm"]}}
        self.assertEqual(tickets._route_create(self.ctx, {"project": "P", "title": "x"})["code"],
                         "pm_disabled")
        self.ctx.records[("agent/projects", "P.yaml")] = {}
        self.ctx.exists = True
        self.assertEqual(tickets._route_create(self.ctx, {"project": "P", "title": "x"})["code"],
                         "ticket_id_conflict")
        self.ctx.exists = False
        self.ctx.records[("agent/tickets", "projects/P/tickets/T-1/ticket.yaml")] = ticket()
        self.ctx.claim = {"claimed": True}
        # 文件已存在时 store.exists 才是权威；这里断言建单仍按 claim 结果结算。
        out = tickets._route_create(self.ctx, {"project": "P", "title": "x"})
        self.assertEqual(out["id"], "T-20261125-0001")


class CloseSplitTest(unittest.TestCase):
    def setUp(self):
        tickets._TICKET_PROJECT.clear()
        self.ctx = Ctx()
        self.path = "projects/P/tickets/T-1/ticket.yaml"
        self.ctx.records[("agent/tickets", self.path)] = ticket()

    def test_close_guards_child_and_success(self):
        self.assertEqual(tickets._route_close(self.ctx, {"id": "none"})["code"], "not_found")
        self.ctx.records[("agent/projects", "P.yaml")] = {"archived": True}
        self.assertEqual(tickets._route_close(self.ctx, {"id": "T-1"})["code"],
                         "project_archived")
        self.ctx.records[("agent/projects", "P.yaml")] = {}
        self.ctx.records[("agent/tickets", self.path)] = ticket(children=["T-2"])
        self.ctx.records[("agent/tickets", "projects/P/tickets/T-2/ticket.yaml")] = ticket()
        self.assertEqual(tickets._route_close(self.ctx, {"id": "T-1"})["code"],
                         "children_open")
        self.ctx.records[("agent/tickets", "projects/P/tickets/T-2/ticket.yaml")] = \
            ticket(status="closed", id="T-2")
        self.ctx.records[("agent/logs", "sessions/S-PM.yaml")] = {
            "id": "S-PM", "name": "PM", "messages": []}
        self.ctx.records[("agent/logs", "sessions/S-R.yaml")] = {
            "id": "S-R", "role": "dev", "display": "开发", "ticket": "T-1", "messages": []}
        self.ctx.config["logs.paths"] = {"session": "sessions/{id}.yaml",
                                         "session_glob": "sessions/*.yaml"}
        self.ctx.records[("agent/tickets", self.path)] = ticket(children=["T-2"], pm="S-PM",
                                                                parent="T-P",
                                                                roles=[{"role": "dev",
                                                                        "session": "S-R"}])
        out = tickets._route_close(self.ctx, {"id": "T-1", "summary": "完",
                                            "verdict": "accepted"})
        self.assertEqual(out["status"], "closed")
        self.assertTrue(any(e["kind"] == "demand" for e in out["effects"]))
        self.assertIn("S-PM", self.ctx.runtime.stopped)
        self.ctx.log_items = ["sessions/S-EXTRA.yaml"]
        self.ctx.records[("agent/logs", "sessions/S-EXTRA.yaml")] = {
            "id": "S-EXTRA", "role": "qa", "ticket": "T-1", "messages": []}
        out = tickets._route_close(self.ctx, {"id": "T-1", "verdict": "accepted"})
        self.assertEqual(out["status"], "closed")
        self.assertIsNone(tickets._session_snapshot(self.ctx, ""))
        self.assertIsNone(tickets._session_snapshot(self.ctx, "S-GONE"))
        self.ctx.log_items = ["sessions/S-NONE.yaml"]
        self.ctx.records[("agent/logs", "sessions/S-EXTRA.yaml")] = {
            "id": "S-EXTRA", "role": "qa", "ticket": "T-1", "messages": []}
        out = tickets._route_close(self.ctx, {"id": "T-1", "verdict": "accepted"})
        self.assertEqual(out["status"], "closed")

    def test_close_requires_structured_verdict(self):
        self.ctx.records[("agent/projects", "P.yaml")] = {}
        out = tickets._route_close(self.ctx, {"id": "T-1", "summary": "正文说通过"})
        self.assertEqual(out["code"], "verdict_required")
        self.assertEqual(out["status"], 400)
        self.assertNotEqual(self.ctx.records[("agent/tickets", self.path)]["status"], "closed")
        out = tickets._route_close(self.ctx, {"id": "T-1", "verdict": "maybe"})
        self.assertEqual(out["code"], "verdict_required")

    def test_close_simple_no_children_no_parent(self):
        self.ctx.records[("agent/projects", "P.yaml")] = {}
        self.ctx.records[("agent/tickets", self.path)] = ticket(parent="", children=[],
                                                                roles=[])
        self.ctx.config["logs.paths"] = {"session": "sessions/{id}.yaml",
                                         "session_glob": "sessions/*.yaml"}
        out = tickets._route_close(self.ctx, {"id": "T-1", "verdict": "accepted"})
        self.assertEqual(out["status"], "closed")
        self.assertFalse(any(e["kind"] == "demand" for e in out["effects"]))
        self.ctx.records[("agent/tickets", self.path)] = ticket(children=["T-NONE"])
        self.assertEqual(tickets._route_close(self.ctx, {"id": "T-1", "verdict": "accepted"})["status"], "closed")
        self.ctx.records[("agent/tickets", self.path)] = ticket(children=[], roles=[])
        self.ctx.log_items = ["rows/S-X.yaml"]
        self.ctx.records[("agent/logs", "rows/S-X.yaml")] = {
            "id": "S-X", "ticket": "T-1", "role": "qa"}
        self.assertEqual(tickets._route_close(self.ctx, {"id": "T-1", "verdict": "accepted"})["status"], "closed")
        self.ctx.records[("agent/tickets", self.path)] = ticket(
            children=[], roles=[{"role": "qa", "session": "S-NONE"}])
        self.assertEqual(tickets._route_close(self.ctx, {"id": "T-1", "verdict": "accepted"})["status"], "closed")
        self.ctx.records[("agent/tickets", self.path)] = ticket(children=[], roles=[])
        self.ctx.log_items = ["rows/S-X.yaml"]
        self.ctx.records[("agent/logs", "rows/S-X.yaml")] = {
            "id": "S-X", "ticket": "T-1", "role": "qa"}
        self.assertEqual(tickets._route_close(self.ctx, {"id": "T-1", "verdict": "accepted"})["status"], "closed")

    def test_split_validation_limit_and_success(self):
        self.assertEqual(tickets._route_split(self.ctx, {"id": "T-1", "children": "x"})["code"],
                         "bad_input")
        self.ctx.records[("agent/tickets", self.path)] = ticket(children=["a", "b"])
        self.assertEqual(tickets._route_split(self.ctx, {"id": "T-1",
                                                          "children": [{"title": "x"}],
                                                          "max_children": 2})["code"],
                         "too_many_children")
        self.ctx.records[("agent/tickets", self.path)] = ticket()
        out = tickets._route_split(self.ctx, {"id": "T-1", "children": [{"title": "x"}]})
        self.assertEqual(out["parent"], "T-1")
        self.assertEqual(out["children"], [{"title": "x", "goal": None}])
        self.assertEqual(out["effects"], [])


class RebindStallTest(unittest.TestCase):
    def setUp(self):
        tickets._TICKET_PROJECT.clear()
        self.ctx = Ctx()

    def test_stall_scan_disabled_and_audit(self):
        self.ctx.since = 120
        out = tickets._route_stall_scan(self.ctx, {"enabled": False})
        self.assertEqual(out["scan"], [])
        self.ctx.walk_rows = [{"id": "T-1", "project": "P", "updated": "T"}]
        out = tickets._route_stall_scan(self.ctx, {"enabled": True, "idle_minutes": 1,
                                                   "max_per_scan": 2,
                                                   "create_audit": True})
        self.assertEqual(out["scan"], ["T-1"])
        self.assertEqual(out["effects"][0]["id"], "ticket-create-audit")
        self.assertEqual(out["effects"][0]["key"], "audit-T-1")
        self.assertEqual(out["effects"][0]["input"]["project"], "P")
        self.ctx.walk_rows = [{"id": "T-2", "updated": "T", "status": "closed"}]
        out = tickets._route_stall_scan(self.ctx, {"enabled": True, "idle_minutes": 1,
                                                   "max_per_scan": 2,
                                                   "create_audit": False})
        self.assertEqual(out["scan"], [])


if __name__ == "__main__":
    unittest.main()


class CollectSessionIdsTest(unittest.TestCase):
    """结单回收名单：登记 ∪ 目录兜底，别的工单/空 id 不算本单。"""

    def test_collects_registered_and_matched_rows_only(self):
        from ai_new.modules.agent.tickets.private import _pure as pure
        rec = {"id": "T-1", "pm": "pm-1",
               "roles": [{"session": "role-1"}, {"session": ""}, {}]}
        rows = [{"id": "role-2", "ticket": "T-1"},     # 登记漏挂的异常会话
                {"id": "role-9", "ticket": "T-2"},     # 别的工单
                {"id": "pm-1", "ticket": "T-1"}]       # 已登记，不重复
        got = pure.collect_session_ids({"rec": rec, "rows": rows})
        self.assertEqual(got["sids"], ["pm-1", "role-1", "role-2"])


class FreezeUnfreezeTest(unittest.TestCase):
    """冻结/解冻闭环：frozen 位 + 会话 manual_freeze 锁 + 放行自动续跑。"""

    def setUp(self):
        tickets._TICKET_PROJECT.clear()
        self.ctx = Ctx()
        self.ctx.config["logs.paths"] = {"session_glob": "sessions/*.yaml",
                                         "session": "sessions/{id}.yaml"}
        self.path = "projects/P/tickets/T-1/ticket.yaml"

    def test_freeze_locks_unfinished_and_stops(self):
        self.ctx.records[("agent/tickets", self.path)] = ticket()
        self.ctx.log_items = ["sessions/s-done.yaml", "sessions/s-run.yaml",
                              "sessions/s-null.yaml"]
        self.ctx.records[("agent/logs", "sessions/s-done.yaml")] = {
            "id": "s-done", "ticket": "T-1", "meta": {"role_state": "completed"}}
        self.ctx.records[("agent/logs", "sessions/s-run.yaml")] = {
            "id": "s-run", "ticket": "T-1", "meta": {"role_state": "working"}}
        out = tickets._route_freeze(self.ctx, {"id": "T-1", "reason": "止血"})
        self.assertTrue(out["ok"])
        self.assertTrue(out["frozen"])
        self.assertEqual(out["locked"], ["s-run"])
        self.assertEqual(self.ctx.runtime.stopped, ["s-done", "s-run"])
        # 路由只交"改这一点"的意图；值由纯函数在锁内按最新档算
        ticket_intent = [e for e in out["effects"] if e.get("module") == "agent/tickets"][0]
        self.assertEqual(ticket_intent["kind"], "update")
        self.assertEqual(ticket_intent["fn"], "tickets.freezemark")
        self.assertEqual(ticket_intent["args"]["reason"], "止血")
        sess_intents = {e.get("path"): e for e in out["effects"]
                        if e.get("module") == "agent/logs"}
        self.assertEqual(sess_intents["sessions/s-run.yaml"]["fn"], "sessions.blockmark")
        first = _pure.freezemark({"rec": ticket(), "now": "T", "reason": "止血",
                                  "tpl": self.ctx.messages})
        self.assertEqual(first["frozen"], {"at": "T", "reason": "止血"})
        self.assertEqual(first["history"][-1]["event"], "freeze")
        self.assertEqual(run_pure.blockmark({"rec": {"id": "s-run",
                                                     "meta": {"role_state": "working"}},
                                            "reason": "止血"})["meta"]["blocked"],
                         {"reason": "manual_freeze", "error": "止血"})
        self.assertNotIn("blocked", run_pure.blockmark(
            {"rec": {"id": "s-done", "meta": {"role_state": "completed"}}})["meta"])
        # 重复冻结幂等：不重复记账（对首冻结果再冻一次）
        second = _pure.freezemark({"rec": first, "now": "T", "reason": "止血",
                                   "tpl": self.ctx.messages})
        self.assertEqual(len([h for h in second["history"] if h["event"] == "freeze"]), 1)

    def test_freeze_guard_paths(self):
        self.assertEqual(tickets._route_freeze(self.ctx, {"id": "T-1"})["code"],
                         "not_found")
        self.ctx.records[("agent/tickets", self.path)] = ticket(status="closed")
        self.assertEqual(tickets._route_freeze(self.ctx, {"id": "T-1"})["code"],
                         "ticket_closed")
        self.ctx.records[("agent/tickets", self.path)] = ticket()
        self.ctx.records[("agent/projects", "P.yaml")] = {"archived": True}
        self.assertEqual(tickets._route_freeze(self.ctx, {"id": "T-1"})["code"],
                         "project_archived")

    def test_unfreeze_guard_paths(self):
        self.assertEqual(tickets._route_unfreeze(self.ctx, {"id": "T-1"})["code"],
                         "not_found")
        self.ctx.records[("agent/tickets", self.path)] = ticket(status="closed")
        self.assertEqual(tickets._route_unfreeze(self.ctx, {"id": "T-1"})["code"],
                         "ticket_closed")

    def test_unfreeze_releases_and_redrives(self):
        rec = ticket()
        rec["frozen"] = {"at": "T", "reason": "止血"}
        self.ctx.records[("agent/tickets", self.path)] = rec
        self.ctx.log_items = ["sessions/s-f.yaml", "sessions/s-l.yaml"]
        self.ctx.records[("agent/logs", "sessions/s-f.yaml")] = {
            "id": "s-f", "ticket": "T-1",
            "meta": {"role_state": "working",
                     "blocked": {"reason": "manual_freeze"}}}
        self.ctx.records[("agent/logs", "sessions/s-l.yaml")] = {
            "id": "s-l", "ticket": "T-1",
            "meta": {"role_state": "blocked",
                     "blocked": {"reason": "loop_detected"}}}
        out = tickets._route_unfreeze(self.ctx, {"id": "T-1"})
        self.assertTrue(out["ok"])
        self.assertEqual(out["released"], ["s-f"])
        ticket_intent = [e for e in out["effects"] if e.get("module") == "agent/tickets"][0]
        self.assertEqual(ticket_intent["fn"], "tickets.unfreezemark")
        rec_out = _pure.unfreezemark({"rec": dict(rec), "now": "T",
                                      "tpl": self.ctx.messages, "release": ["s-f"]})
        self.assertNotIn("frozen", rec_out)
        self.assertEqual(rec_out["history"][-1]["event"], "unfreeze")
        self.assertEqual([e for e in out["effects"] if e["kind"] == "dispatch"],
                         [{"kind": "dispatch", "id": "session-run",
                           "key": "s-f", "input": {"id": "s-f"}}])
        self.assertNotIn("blocked", run_pure.blockmark(
            {"rec": {"id": "s-f", "meta": {"role_state": "working",
                                           "blocked": {"reason": "manual_freeze"}}},
              "clear": True})["meta"])
        # 运行期机制锁是防烧闸，不随解冻放开
        self.assertEqual(run_pure.blockmark(
            {"rec": {"id": "s-l", "meta": {"role_state": "blocked",
                                           "blocked": {"reason": "loop_detected"}}},
              "clear": True})["meta"]["blocked"]["reason"], "loop_detected")

    def test_unfreeze_noop_keeps_history(self):
        self.ctx.records[("agent/tickets", self.path)] = ticket()
        out = tickets._route_unfreeze(self.ctx, {"id": "T-1"})
        self.assertTrue(out["ok"])
        self.assertEqual(out["released"], [])
        self.assertEqual(out["effects"][0]["fn"], "tickets.unfreezemark")
        self.assertEqual(_pure.unfreezemark({"rec": ticket(), "now": "T",
                                             "tpl": self.ctx.messages})["history"], [])


class TaskReceiptTest(unittest.TestCase):
    """派活回执只回结论形状：不背整档会话消息/工单历史（T-20261207-0002 遗留）。"""

    def test_receipt_shape_and_small(self):
        rec = {"id": "S-1", "ticket": "T-1", "project": "agent-self",
               "role": "developer", "status": "queued",
               "meta": {"role_state": "working", "stage": "implement",
                        "blocked": {"reason": "loop_detected", "error": "x"}},
               "messages": [{"role": "user", "content": "x" * 5000}]}
        out = _pure.task_receipt({"rec": rec, "reused": True, "delivered": True})
        self.assertEqual(out, {
            "ticket": "T-1", "project": "agent-self", "role": "developer",
            "session": "S-1", "reused": True, "delivered": True,
            "status": "queued", "role_state": "working", "stage": "implement",
            "blocked_reason": "loop_detected"})
        self.assertLess(len(json.dumps(out, ensure_ascii=False)), 6000,
                        "回执必须小到永不触发输出分级")

    def test_receipt_empty_and_flags(self):
        out = _pure.task_receipt({})
        self.assertEqual(out["session"], "")
        self.assertFalse(out["reused"])
        self.assertFalse(out["delivered"])
        self.assertEqual(out["blocked_reason"], "")
