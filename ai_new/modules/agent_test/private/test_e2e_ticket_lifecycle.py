"""E2E 缺口 A：工单创建→PM 派单→子单结清→父单结单 完整闭环。

对应验收 AC：AC3（真实用户路径闭环）、AC5（断言可失败）、AC6（无 sleep，条件轮询）。
复用 test_tickets_routes.py 的假 ctx 范式：只替换 I/O 出口（store/config/clock/runtime），
业务守卫与纯函数全部走生产实现，避免 mock 把错误分支演过去。
闭环终态断言：结单后工单不可再发消息（closed 守卫）+ 会话被 stop + 父单收到子单已结通知。
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from ai_new.modules.agent import tickets  # noqa: E402

PATHS = {
    "record": "projects/{project}/tickets/{id}/ticket.yaml",
    "project_record": "{project}.yaml",
    "glob": "projects/*/tickets/T-*/ticket.yaml",
    "walk_glob": "**/tickets/T-*/ticket.yaml",
    "root": "projects",
}
MSGS = {
    "missing": "missing ticket", "project_archived": "project archived",
    "ticket_closed": "ticket closed", "pm_started": "pm started",
    "default_title": "default title", "ticket_conflict": "conflict {id}",
    "pm_intro": "ticket {ticket} {title} {goal}", "child_open": "child {id} open",
    "close_accepted": "accepted", "close_rejected": "rejected", "child_split": "split {child}",
    "missing_project": "missing project", "too_many_children": "too many {max}",
    "audit_title": "audit {id}", "audit_goal": "check {id}", "child_closed": "child {id} closed",
}


class ApiError(Exception):
    def __init__(self, message, code="", status=0):
        super().__init__(message)
        self.code = code
        self.status = status


class Runtime:
    def __init__(self):
        self.stopped = []

    def call(self, name, payload):
        return {"id": "S-PM"}

    def dispatch(self, payload):
        return None

    def stop(self, sid):
        self.stopped.append(sid)


class Ctx:
    ApiError = ApiError

    def __init__(self):
        self.api = self
        self.records = {}
        self.config = {"tickets.paths": PATHS, "tickets.max_children": 3}
        self.messages = dict(MSGS)
        self.runtime = Runtime()
        self.settles = []
        self.exists = False
        self.log_items = []

    def call(self, name, payload=None, caller=None):
        payload = payload or {}
        if name == "config.get":
            return {"value": self.config.get(payload.get("key"))}
        if name == "store.read":
            mod = payload.get("module")
            path = payload.get("path")
            if mod == "agent/tickets" and path == "messages.yaml":
                return {"value": dict(self.messages)}
            return {"value": self.records.get((mod, path))}
        if name == "store.glob":
            pattern = payload.get("pattern") or ""
            if payload.get("module") == "agent/logs":
                return {"items": list(self.log_items)}
            if pattern.startswith("projects/*/tickets/"):
                tid = pattern.split("/")[3]
                items = [k[1] for k in self.records
                         if k[0] == "agent/tickets" and "/tickets/%s/" % tid in k[1]]
                return {"items": items}
            return {"items": []}
        if name == "store.exists":
            return {"exists": self.exists}
        if name == "store.claim":
            return {"claimed": True}
        if name == "store.settle":
            self.settles.append(payload)
            return {}
        if name == "store.next_seq":
            return {"seq": 1}
        if name == "clock.now":
            return {"iso": "2026-12-01T10:00:00", "ts": "T"}
        if name == "codec.digest":
            return {"hex": "a" * 64}
        if name == "logs.purge":
            return {"effects": [{"kind": "purged"}]}
        if name == "ops.assemble":
            return {"scan": [], "effects": []}
        if name == "tickets.err":
            raise ApiError(payload.get("message") or "", code=payload.get("code") or "",
                           status=payload.get("status") or 0)
        if name.startswith("tickets."):
            from ai_new.modules.agent.tickets.private import _pure
            fn = getattr(_pure, name.split(".", 1)[1], None)
            if fn is None:
                return {"ok": True}
            return fn(payload)
        raise AssertionError("unexpected route %s" % name)


def ticket(tid, status="open", **kw):
    rec = {"id": tid, "project": "P", "status": status, "pm": "S-PM-" + tid,
           "roles": [], "history": [], "children": [], "title": "title"}
    rec.update(kw)
    return rec


class TicketLifecycleE2ETest(unittest.TestCase):
    def setUp(self):
        tickets._TICKET_PROJECT.clear()
        self.ctx = Ctx()
        self.parent_path = "projects/P/tickets/T-PAR/ticket.yaml"
        self.child_path = "projects/P/tickets/T-CHD/ticket.yaml"
        self.ctx.records[("agent/projects", "P.yaml")] = {}
        self.ctx.config["logs.paths"] = {"session": "sessions/{id}.yaml",
                                         "session_glob": "sessions/*.yaml"}

    def test_create_to_close_full_loop(self):
        """AC3：建单→子单→结子单→结父单→终态只读，一条链路到底。"""
        # 1) 建父单：返回 PM spawn 规格 + 落盘 effects
        out = tickets._route_create(self.ctx, {"project": "P", "title": "t", "goal": "g"})
        self.assertEqual(out["status"], "queued")
        self.assertEqual(out["spawn"]["role"], "pm")
        writes = [e for e in out["effects"] if e.get("kind") == "write"]
        self.assertEqual(len(writes), 1)

        # 2) 摆好父单/子单，子单先开
        self.ctx.records[("agent/tickets", self.parent_path)] = ticket("T-PAR", children=["T-CHD"])
        self.ctx.records[("agent/tickets", self.child_path)] = ticket("T-CHD", parent="T-PAR")

        # 3) 子单未结时结父单必须被拒（守卫在闭环中仍生效）
        blocked = tickets._route_close(self.ctx, {"id": "T-PAR", "summary": "x"})
        self.assertEqual(blocked["code"], "children_open")
        self.assertEqual(blocked["status"], 409)

        # 4) 结子单 → 父单应收到“子单已结”通知
        child_out = tickets._route_close(self.ctx, {"id": "T-CHD", "summary": "done",
                                                 "verdict": "accepted"})
        self.assertEqual(child_out["status"], "closed")
        parent_after = self.ctx.records[("agent/tickets", self.parent_path)]
        notice = [e for e in child_out.get("effects") or []
                  if e.get("kind") == "demand" and (e.get("input") or {}).get("id") == "T-PAR"]
        self.assertEqual(len(notice), 1, "parent must be notified that child closed")
        self.assertEqual(notice[0]["input"]["target"], "pm")
        self.assertIn("T-CHD", notice[0]["input"]["text"])
        _ = parent_after

        # 4b) 子单结单效果落盘（真实 store 会把 write effect 写回盘，这里显式模拟）
        for e in child_out.get("effects") or []:
            if e.get("kind") == "write" and e.get("path") == self.child_path:
                self.ctx.records[("agent/tickets", self.child_path)] = e["value"]
        self.assertEqual(
            self.ctx.records[("agent/tickets", self.child_path)]["status"], "closed")

        # 5) 父单可结单，且运行中的会话被回收
        self.ctx.records[("agent/logs", "sessions/S-PM-T-PAR.yaml")] = {
            "id": "S-PM-T-PAR", "name": "PM", "messages": []}
        parent_out = tickets._route_close(self.ctx, {"id": "T-PAR", "summary": "ok",
                                                 "verdict": "accepted"})
        self.assertEqual(parent_out["status"], "closed")
        self.assertIn("S-PM-T-PAR", self.ctx.runtime.stopped)
        for e in parent_out.get("effects") or []:
            if e.get("kind") == "write" and e.get("path") == self.parent_path:
                self.ctx.records[("agent/tickets", self.parent_path)] = e["value"]
        self.assertEqual(
            self.ctx.records[("agent/tickets", self.parent_path)]["status"], "closed")

        # 6) 闭环终态：已结单的工单不可再发消息（只读）
        with self.assertRaises(ApiError) as ctx_err:
            tickets._route_send(self.ctx, {"id": "T-PAR", "text": "more"})
        self.assertEqual(ctx_err.exception.code, "ticket_closed")


if __name__ == "__main__":
    unittest.main()
