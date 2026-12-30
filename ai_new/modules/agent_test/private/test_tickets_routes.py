"""Exercise ticket creation, posting, notes, closure, pause and resume.

Replace only I/O boundaries (store, config, clock, runtime). Keep pure functions
and guards in production form so mocks cannot hide incorrect failure paths.
"""
from __future__ import annotations

import sys
import unittest
import json
import hashlib
from contextlib import nullcontext
from unittest.mock import patch
from types import SimpleNamespace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from ai_new.modules.agent import tickets  # noqa: E402
from ai_new.modules.agent.tickets.private import _pure  # noqa: E402
from ai_new.modules.agent_common.api.private._errors import ApiError
from ai_new.modules.agent_common.api.private._structures import Structures

from ai_new.modules.agent_test.private._prompt_fixture import DEMANDS, MODULES, load

MSGS = {
    "missing_project": "Select a project.", "missing": "缺单", "project_archived": "项目归档", "ticket_closed": "已结单",
    "pm_started": "PM 已启动", "default_title": "默认标题", "ticket_conflict": "冲突 {id}",
    "pm_intro": "工单 {ticket} {title} {goal}", "child_open": "子单 {id} 未结",
    "close_accepted": "通过", "close_rejected": "驳回", "child_split": "拆出 {child}",
    "too_many_children": "超过 {max}", "audit_title": "审计 {id}",
    "audit_goal": "检查 {id}", "child_closed": "子单 {id} 已结",
    "bad_children_list": "子单要列表", "bad_child": "子单形状坏",
    "bad_project_type": "项目类型坏", "bad_text_type": "文本类型坏",
    "bad_text_long": "文本太长", "bad_nonempty": "字段空", "bad_from_to_same": "同值",
}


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

    def install(self, owner, **handlers):
        from ai_new.modules.agent_test.private._prompt_fixture import registered_tools
        self.rows = [((t["name"],), t) for t in registered_tools(owner, handlers)]

    def parameter(self, tool, key):
        return next(p for (name,), spec in self.rows if name == tool for p in spec["params"] if p["name"] == key)


class Ctx:
    """按路由名分发的假 ctx：只在 I/O 出口做表，不绕过业务函数。"""

    ApiError = ApiError
    structures = Structures(load(MODULES / "agent_common/api/data/structures.yaml"), {})

    def __init__(self):
        self.api = self
        config = load(MODULES / "agent_common/config/data/config.default.yaml")
        self.cfg = {key: config[key] for key in ("tickets", "projects", "logs")}
        self.records = {}
        self.messages = dict(MSGS)
        self.runtime = Runtime()
        self.demand_engine = Demand()
        self.tools = ToolBox()
        self.storage = SimpleNamespace(claim=lambda *a, **kw: nullcontext(True))
        self.calls = []
        self.exists = False
        self.digest = "a" * 64
        self.walk_rows = []
        self.since = 1
        self.reused = None
        self.log_items = []
        self.registrations = []

    def register(self, name, fn, desc=None, module=None, internal=False):
        # internal 标记必须被假 ctx 接住：发消息能驱动岗位执行命令，只给进程内调
        self.registrations.append((name, fn, desc, module, internal))

    def call(self, name, payload=None, caller=None):
        payload = payload or {}
        self.calls.append((name, payload))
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
        if name == "store.cas":
            key = (payload["module"], payload["path"])
            old = self.records.get(key)
            if old != payload["expected"]:
                return {"ok": False, "current": old}
            self.records[key] = payload["value"]
            return {"ok": True}
        if name == "store.update":
            key = (payload["module"], payload["path"])
            current = self.records[key]
            fn = {"tickets.record_event": _pure.record_event}[payload["fn"]]
            value = fn(dict(payload["args"], rec=current))
            if value.get("ok") is False:
                return value
            self.records[key] = value
            return dict(ok=True, written=True, value=value)
        if name == "codec.json_encode":
            return {"text": json.dumps(payload["value"], sort_keys=True)}
        if name == "store.next_seq":
            return {"seq": 1}
        if name == "clock.now":
            return {"iso": "2026-11-25T10:00:00+08:00", "ts": "T"}
        if name == "clock.since":
            return {"seconds": self.since}
        if name == "codec.digest":
            return {"hex": hashlib.sha256(payload["text"].encode()).hexdigest()}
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
           "created": 1, "updated": 1, "history": [], "title": "Title", "meta": {}}
    rec.update(kw)
    return rec


class LookupTest(unittest.TestCase):
    def setUp(self):
        self.ctx = Ctx()

    def test_lookup_ambiguous_owner_and_missing(self):
        self.ctx.records[("agent/tickets", "projects/A/tickets/T-1/ticket.yaml")] = {}
        self.assertEqual(tickets._lookup_project(self.ctx, "T-1"), "A")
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
                         {"archived": False, "exists": False})
        self.ctx.records[("agent/projects", "P.yaml")] = {
            "id": "P", "archived": True, "overrides": {"roles": ["pm", 2]}}
        self.assertEqual(tickets._project_state(self.ctx, "P"),
                         {"archived": True, "exists": True})


class SendNoteTest(unittest.TestCase):
    def setUp(self):
        self.ctx = Ctx()
        self.path = "projects/P/tickets/T-1/ticket.yaml"

    def test_send_error_paths_and_success(self):
        self.assertEqual(tickets._route_send(self.ctx, {"id": "T-1", "text": "x"})["code"],
                         "not_found")
        self.ctx.records[("agent/tickets", self.path)] = ticket(status="closed")
        self.assertEqual(tickets._route_send(self.ctx, {"id": "T-1", "text": "x"})["code"],
                         "ticket_closed")
        self.ctx.records[("agent/tickets", self.path)] = ticket()
        self.ctx.records[("agent/projects", "P.yaml")] = {"id": "P", "archived": True}
        self.assertEqual(tickets._route_send(self.ctx, {"id": "T-1", "text": "x"})["code"],
                         "project_archived")
        self.ctx.records[("agent/projects", "P.yaml")] = {"id": "P"}
        self.ctx.records[("agent/tickets", self.path)] = ticket(pm="")
        self.assertEqual(tickets._route_send(self.ctx, {"id": "T-1", "text": "x"})["code"],
                         "no_session")
        self.ctx.records[("agent/tickets", self.path)] = ticket()
        self.ctx.records["agent/logs", "sessions/S-PM.yaml"] = dict(
            id="S-PM", ticket="T-1", project="P", kind="ticket", status="queued", messages=[],
            meta=dict(todo_owner=True, request="initial", llm_profile="default"))
        out = tickets._route_send(self.ctx, {"id": "T-1", "text": " hi ", "target": "pm"})
        self.assertEqual(out["id"], "T-1")
        self.assertEqual(out["effects"][0]["fn"], "tickets.append")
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
        self.ctx.records[("agent/projects", "P.yaml")] = {"id": "P", "archived": True}
        self.assertEqual(tickets._route_note_write(self.ctx, {"id": "T-1", "text": "x"})["code"],
                         "project_archived")
        self.ctx.records[("agent/projects", "P.yaml")] = {"id": "P"}
        self.assertEqual(tickets._route_note_write(self.ctx, {"id": "T-1", "text": 1})["code"],
                         "bad_input")
        self.ctx.messages = load(MODULES / "agent/tickets/data/messages.yaml")
        limit = load(DEMANDS / "platform-contract.yaml")["settings"]["tickets"]["history_note_chars"]
        for text, code, error in ((" ", "empty_text", self.ctx.messages["empty_note"]),
                                  ("a" * limit + " ", "bad_text_long", self.ctx.messages["bad_text_long"].format(limit=limit))):
            rejected = tickets._route_note_write(self.ctx, dict(id="T-1", text=text))
            self.assertEqual((rejected["code"], rejected["error"]), (code, error))
            self.assertNotIn("effects", rejected)
            self.assertNotIn("store.update", [name for name, _ in self.ctx.calls])
        out = tickets._route_note_write(self.ctx, dict(id="T-1", text="ok".center(limit)))
        self.assertEqual(self.ctx.calls[-1][0], "store.update")
        self.assertEqual(self.ctx.records[("agent/tickets", self.path)]["history"][-1]["text"], "ok")
        self.assertEqual(out["note"], "ok")
        self.assertGreaterEqual(out["history_count"], 1)


class SetupTest(unittest.TestCase):
    def test_setup_registers_routes_tools_and_handler(self):
        ctx = Ctx()
        self.assertTrue(tickets.setup(ctx))
        self.assertTrue(any(r[0] == "tickets.close" for r in ctx.registrations))
        self.assertEqual({args[0] for args, _ in ctx.tools.rows},
                         {"ticket_close", "ticket_read_doc", "ticket_note"})
        self.assertNotIn("tickets.split", {r[0] for r in ctx.registrations})
        self.assertEqual(tickets._route_record_path(ctx, {"id": "T-9"})["code"], "not_found")
        self.assertEqual(tickets._route_record_path(ctx, {"id": "T-9", "project": "P"}),
                         {"path": "projects/P/tickets/T-9/ticket.yaml"})


class CreateTest(unittest.TestCase):
    def setUp(self):
        self.ctx = Ctx()
        self.ctx.records[("agent/projects", "P.yaml")] = {"id": "P", "archived": False}

    def test_validate_and_claim_replay_paths(self):
        self.assertEqual(tickets._route_create(self.ctx, {"project": 1})["code"], "bad_project")
        request = dict(project="P", title="x", request_id="retry-1")
        first = tickets._route_create(self.ctx, request)
        self.assertEqual(first["effects"][-1]["id"], "ticket-run")
        pending = tickets._route_create(self.ctx, request)
        self.assertEqual((pending["code"], pending["status"]), ("request_incomplete", 409))
        self.ctx.records[("agent/tickets", first["path"])] = first["rec"]
        journal = first["effects"][1]
        for invalid in (None, dict(journal["value"], id="other"),
                        dict(journal["value"], project="other"), dict(journal["value"], ticket="other"),
                        dict(journal["value"], meta={}), dict(journal["value"], meta=["broken"]),
                        dict(journal["value"], status=None), dict(journal["value"], status="idle"),
                        dict(journal["value"], messages=None), dict(journal["value"], messages=[{}]),
                        dict(journal["value"], journal={}), dict(journal["value"], journal=None)):
            self.ctx.records[("agent/logs", journal["path"])] = invalid
            incomplete = tickets._route_create(self.ctx, request)
            self.assertEqual((incomplete["code"], incomplete["status"]), ("request_incomplete", 409))
        self.ctx.records[("agent/logs", journal["path"])] = journal["value"]
        replay = tickets._route_create(self.ctx, request)
        self.assertEqual(replay["id"], first["id"])
        self.assertEqual(replay["effects"], [])
        self.assertTrue(replay["reused"])
        conflict = tickets._route_create(self.ctx, dict(request, title="different"))
        self.assertEqual((conflict["code"], conflict["status"]), ("request_conflict", 409))
        self.assertEqual(tickets._route_create(self.ctx, dict(request, request_id=" "))["code"],
                         "invalid_request_id")

    def test_create_validation_project_and_exception(self):
        self.assertEqual(tickets._route_create(self.ctx, {"project": "", "title": "x"})["code"],
                         "missing_project")
        self.ctx.records.pop(("agent/projects", "P.yaml"))
        self.assertEqual(tickets._route_create(self.ctx, {"project": "P", "title": "x"})["code"],
                         "project_missing")
        self.ctx.records[("agent/projects", "P.yaml")] = {"id": "P"}
        with patch.object(tickets, "_create", side_effect=RuntimeError("boom")):
            with self.assertRaisesRegex(RuntimeError, "boom"):
                tickets._route_create(self.ctx, {"project": "P", "title": "x", "request_id": "failed"})
        self.assertTrue(any(name == "store.read" and args["path"].startswith("requests/")
                            for name, args in self.ctx.calls))
        self.assertFalse(any(path.startswith("requests/") for _, path in self.ctx.records))
        self.assertIsNone(tickets._reuse_created(self.ctx, ""))
        self.assertIsNone(tickets._reuse_created(self.ctx, "T-GONE"))

    def test_create_guards_conflict_and_success(self):
        out = tickets._route_create(self.ctx, {"project": "P", "title": "x",
                                               "goal": "g", "kind": "stall-audit"})
        self.assertTrue(out["id"].startswith("T-20261125-"))
        self.assertFalse(any(path.startswith("requests/") for _, path in self.ctx.records))
        self.assertEqual(out["effects"][0]["kind"], "write")
        self.ctx.records[("agent/projects", "P.yaml")] = {"id": "P", "archived": True}
        self.assertEqual(tickets._route_create(self.ctx, {"project": "P", "title": "x"})["code"],
                         "project_archived")
        self.ctx.records[("agent/projects", "P.yaml")] = {"id": "P", "overrides": {"roles": ["pm"]}}
        self.assertIn("pm", tickets._route_create(self.ctx, {"project": "P", "title": "independent"}))
        self.ctx.records[("agent/projects", "P.yaml")] = {"id": "P"}
        self.ctx.exists = True
        self.assertEqual(tickets._route_create(self.ctx, {"project": "P", "title": "x"})["code"],
                         "ticket_id_conflict")
        self.ctx.exists = False
        self.ctx.records[("agent/tickets", "projects/P/tickets/T-1/ticket.yaml")] = ticket()
        # 文件已存在时 store.exists 才是权威；这里断言建单仍按 claim 结果结算。
        out = tickets._route_create(self.ctx, {"project": "P", "title": "x"})
        self.assertEqual(out["id"], "T-20261125-0001")


class CloseSplitTest(unittest.TestCase):
    def setUp(self):
        self.ctx = Ctx()
        self.ctx.tools.install("agent/tickets")
        self.path = "projects/P/tickets/T-1/ticket.yaml"
        self.ctx.records[("agent/tickets", self.path)] = ticket()

    def test_close_guards_and_retries(self):
        self.assertEqual(tickets._route_close(self.ctx, {"id": "none"})["code"], "not_found")
        self.ctx.records[("agent/projects", "P.yaml")] = {"id": "P", "archived": True}
        self.assertEqual(tickets._route_close(self.ctx, {"id": "T-1"})["code"],
                         "project_archived")
        self.ctx.records[("agent/projects", "P.yaml")] = {"id": "P"}
        self.ctx.records[("agent/logs", "sessions/S-PM.yaml")] = dict(id="S-PM", ticket="T-1", project="P")
        payload = dict(id="T-1", verdict="accepted")
        out = tickets._route_close(self.ctx, payload)
        self.assertEqual(self.ctx.runtime.stopped, ["S-PM"])
        self.assertEqual(out["status"], "closed")
        closed = self.ctx.records[("agent/tickets", self.path)]
        self.assertNotIn("transcript", closed)
        self.assertEqual(tickets._route_close(self.ctx, payload)["verdict"], "accepted")
        self.assertEqual(tickets._route_close(self.ctx, dict(payload, verdict=" Accepted "))["verdict"], "accepted")
        self.assertEqual(self.ctx.runtime.stopped, ["S-PM"])
        self.assertEqual(tickets._route_close(self.ctx, dict(payload, verdict="rejected"))["code"], "ticket_closed")

    def test_pending_worker_is_visible_after_pause_and_committed_verdict(self):
        self.ctx.records[("agent/projects", "P.yaml")] = {"id": "P"}
        self.ctx.records[("agent/logs", "sessions/S-PM.yaml")] = dict(id="S-PM", ticket="T-1", project="P")
        self.ctx.runtime.stop = lambda key: dict(ok=False, key=key, code="stop_pending")
        paused = tickets._route_freeze(self.ctx, {"id": "T-1"})
        self.assertTrue(paused["stop_pending"])
        self.assertTrue(paused["effects"])
        closed = tickets._route_close(self.ctx, dict(id="T-1", verdict="accepted"))
        self.assertTrue(closed["stop_pending"])
        self.assertEqual(closed["status"], "closed")
        self.assertEqual(self.ctx.records[("agent/tickets", self.path)]["verdict"], "accepted")

    def test_close_requires_structured_verdict(self):
        self.ctx.records[("agent/projects", "P.yaml")] = {"id": "P"}
        out = tickets._route_close(self.ctx, {"id": "T-1", "summary": "正文说通过"})
        self.assertEqual(out["code"], "verdict_required")
        self.assertEqual(out["status"], 400)
        self.assertNotEqual(self.ctx.records[("agent/tickets", self.path)]["status"], "closed")
        out = tickets._route_close(self.ctx, {"id": "T-1", "verdict": "maybe"})
        self.assertEqual(out["code"], "verdict_required")

    def test_foreign_journal_cannot_be_stopped(self):
        self.ctx.records[("agent/logs", "sessions/S-PM.yaml")] = dict(id="S-PM", ticket="T-2", project="P")
        with self.assertRaises(ApiError) as caught:
            tickets._route_close(self.ctx, dict(id="T-1", verdict="accepted"))
        self.assertEqual(caught.exception.code, "journal_owner")
        self.assertFalse(self.ctx.runtime.stopped)


class FreezeUnfreezeTest(unittest.TestCase):
    """冻结/解冻闭环：frozen 位 + 会话 manual_freeze 锁 + 放行自动续跑。"""

    def setUp(self):
        self.ctx = Ctx()
        self.path = "projects/P/tickets/T-1/ticket.yaml"

    def apply_updates(self, result):
        values = {path: rec for (_, path), rec in self.ctx.records.items()}
        for effect in result["effects"]:
            if effect["kind"] != "update":
                continue
            self.assertEqual(effect["fn"], "tickets.apply_freeze")
            path = effect["path"]
            values[path] = _pure.apply_freeze(dict(effect["args"], rec=values[path]))
        return values

    def test_freeze_locks_unfinished_and_stops(self):
        self.ctx.records[("agent/tickets", self.path)] = ticket(pm="s-run")
        self.ctx.log_items = ["sessions/s-done.yaml", "sessions/s-run.yaml",
                              "sessions/s-null.yaml"]
        self.ctx.records[("agent/logs", "sessions/s-done.yaml")] = {
            "id": "s-done", "ticket": "T-1", "project": "P", "meta": {"role_state": "completed"}}
        self.ctx.records[("agent/logs", "sessions/s-run.yaml")] = {
            "id": "s-run", "ticket": "T-1", "project": "P", "meta": {"role_state": "working"}}
        out = tickets._route_freeze(self.ctx, {"id": "T-1", "reason": "止血"})
        self.assertTrue(out["ok"])
        self.assertTrue(out["frozen"])
        self.assertEqual(out["locked"], ["s-run"])
        self.assertEqual(self.ctx.runtime.stopped, ["s-run"])
        by_path = self.apply_updates(out)
        self.assertEqual(by_path[self.path]["frozen"],
                         {"at": "2026-11-25T10:00:00+08:00", "reason": "止血"})
        self.assertEqual(by_path[self.path]["history"][-1]["event"], "freeze")
        self.assertEqual(by_path["sessions/s-run.yaml"]["meta"]["blocked"],
                         {"reason": "manual_freeze", "error": "止血"})
        self.assertNotIn("blocked", by_path["sessions/s-done.yaml"]["meta"])
        # 重复冻结幂等：不重复记账，frozen 位仍是一份（把首冻结果落回存储再冻一次）
        self.ctx.records[("agent/tickets", self.path)] = by_path[self.path]
        again = tickets._route_freeze(self.ctx, {"id": "T-1", "reason": "止血"})
        freeze_events = [h for h in self.apply_updates(again)[self.path]["history"]
                         if h["event"] == "freeze"]
        self.assertEqual(len(freeze_events), 1)
        self.ctx.records[("agent/tickets", self.path)] = ticket(pm="s-done")
        finished = tickets._route_freeze(self.ctx, {"id": "T-1"})
        self.assertEqual(finished["locked"], [])
        self.assertEqual(self.ctx.runtime.stopped[-1], "s-done")
        self.assertNotIn("blocked", self.apply_updates(finished)["sessions/s-done.yaml"]["meta"])

    def test_freeze_requested_by_the_running_worker_does_not_stop_that_worker(self):
        self.ctx.records[("agent/tickets", self.path)] = ticket(pm="s-run")
        self.ctx.records[("agent/logs", "sessions/s-run.yaml")] = {
            "id": "s-run", "ticket": "T-1", "project": "P", "meta": {"role_state": "working"}}
        out = tickets._route_freeze(self.ctx, {"id": "T-1", "reason": "limit", "origin": "s-run"})
        self.assertTrue(out["ok"])
        self.assertEqual(out["locked"], ["s-run"])
        self.assertEqual(self.ctx.runtime.stopped, [])
        by_path = self.apply_updates(out)
        self.assertEqual(by_path["sessions/s-run.yaml"]["meta"]["blocked"]["reason"], "manual_freeze")

    def test_freeze_guard_paths(self):
        for code, rec in (("not_found", None), ("ticket_closed", ticket(status="closed")),
                          ("project_archived", ticket())):
            if rec:
                self.ctx.records[("agent/tickets", self.path)] = rec
            if code == "project_archived":
                self.ctx.records[("agent/projects", "P.yaml")] = {"id": "P", "archived": True}
            for route in (tickets._route_freeze, tickets._route_unfreeze):
                with self.subTest(route=route.__name__, code=code):
                    out = route(self.ctx, {"id": "T-1"})
                    self.assertEqual(out["code"], code)
                    self.assertFalse(out.get("effects"))
                    self.assertFalse(self.ctx.runtime.stopped)

    def test_unfreeze_releases_and_redrives(self):
        rec = ticket(pm="s-f")
        rec["frozen"] = {"at": "T", "reason": "止血"}
        self.ctx.records[("agent/tickets", self.path)] = rec
        self.ctx.log_items = ["sessions/s-f.yaml", "sessions/s-l.yaml"]
        self.ctx.records[("agent/logs", "sessions/s-f.yaml")] = {
            "id": "s-f", "ticket": "T-1", "project": "P",
            "meta": {"role_state": "working",
                     "blocked": {"reason": "manual_freeze"}}}
        self.ctx.records[("agent/logs", "sessions/s-l.yaml")] = {
            "id": "s-l", "ticket": "T-1", "project": "P",
            "meta": {"role_state": "blocked",
                     "blocked": {"reason": "loop_detected"}}}
        out = tickets._route_unfreeze(self.ctx, {"id": "T-1"})
        self.assertTrue(out["ok"])
        self.assertEqual(out["released"], ["s-f"])
        by_path = self.apply_updates(out)
        self.assertNotIn("frozen", by_path[self.path])
        self.assertEqual(by_path[self.path]["history"][-1]["event"], "unfreeze")
        self.assertEqual([e for e in out["effects"] if e["kind"] == "dispatch"],
                         [{"kind": "dispatch", "id": "ticket-run",
                           "key": "s-f", "input": {"id": "s-f"}}])
        self.assertNotIn("blocked", by_path["sessions/s-f.yaml"]["meta"])
        # 运行期机制锁是防烧闸，不随解冻放开
        self.assertEqual(by_path["sessions/s-l.yaml"]["meta"]["blocked"]["reason"],
                         "loop_detected")
        rec["pm"] = "s-l"
        guarded = tickets._route_unfreeze(self.ctx, {"id": "T-1"})
        self.assertEqual(guarded["released"], [])
        self.assertFalse(any(e["kind"] == "dispatch" for e in guarded["effects"]))
        self.assertEqual(self.apply_updates(guarded)["sessions/s-l.yaml"]["meta"]["blocked"]["reason"],
                         "loop_detected")

    def test_unfreeze_noop_keeps_history(self):
        self.ctx.records[("agent/tickets", self.path)] = ticket()
        out = tickets._route_unfreeze(self.ctx, {"id": "T-1"})
        self.assertTrue(out["ok"])
        self.assertEqual(out["released"], [])
        self.assertEqual(self.apply_updates(out)[self.path]["history"], [])
