"""E2E 缺口 C：项目归档后，其下工单的写入口全部拒绝并给明确错误码。

对应验收：AC3（真实用户路径）、AC4（断言可失败）、AC5（无 sleep）、AC6（无平台分支）。

断言方式只读生产实现当前行为：
- 走真实路由 `tickets._route_create` / `tickets._route_send` /
  `tickets._route_note_write` / `tickets._route_close`（守卫逻辑在路由里，不能只测纯函数，
  否则"路由忘了接项目归档状态"这种真实缺陷测不出来）；
- 项目的归档事实仍来自生产实现 `_project_state` 读 `agent/projects` 那份档案，
  只把 I/O 出口（store/config/clock/runtime）换成内存，不改运行时对外语义。

对照设计：同一套对象先 `archived=False` 跑通（证明"拒绝"不是被别的原因挡掉），
再把项目档案置 `archived=True` 复跑同样的四个写入口，必须变成 409 + project_archived。
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from ai_new.modules.agent import tickets  # noqa: E402

# 路径与文案都照真实数据布局给：生产里这两个值来自 config / messages.yaml。
PATHS = {
    "record": "projects/{project}/tickets/{id}/ticket.yaml",
    "project_record": "{project}.yaml",
    "glob": "projects/*/tickets/T-*/ticket.yaml",
    "walk_glob": "**/tickets/T-*/ticket.yaml",
    "root": "projects",
}
MSGS = {
    "missing": "missing ticket",
    "project_archived": "project archived",
    "ticket_closed": "ticket closed",
    "pm_started": "pm started",
    "default_title": "default title",
    "ticket_conflict": "conflict {id}",
    "pm_intro": "ticket {ticket} {title} {goal}",
    "child_open": "child {id} open",
    "close_accepted": "accepted",
    "close_rejected": "rejected",
    "child_split": "split {child}",
    "missing_project": "missing project",
    "too_many_children": "too many {max}",
    "audit_title": "audit {id}",
    "audit_goal": "check {id}",
    "child_closed": "child {id} closed",
}

PROJECT = "P"
PROJECT_PATH = "P.yaml"
TICKET_PATH = "projects/P/tickets/T-ARC/ticket.yaml"


class ApiError(Exception):
    def __init__(self, message, code="", status=0):
        super().__init__(message)
        self.code = code
        self.status = status


class Runtime:
    def call(self, name, payload):
        return {"id": "S-PM-T-ARC"}

    def dispatch(self, payload):
        return None

    def stop(self, sid):
        return None


class Ctx:
    """只替换 I/O 出口的内存 ctx；业务守卫与纯函数全走生产实现。"""

    ApiError = ApiError

    def __init__(self):
        self.api = self
        self.records = {}
        self.config = {"tickets.paths": PATHS, "tickets.max_children": 3,
                       "logs.paths": {"session": "sessions/{id}.yaml",
                                      "session_glob": "sessions/*.yaml"}}
        self.runtime = Runtime()
        self.settles = []
        self.routed = {}

    def call(self, name, payload=None, caller=None):
        payload = payload or {}
        if name == "config.get":
            return {"value": self.config.get(payload.get("key"))}
        if name == "store.read":
            mod = payload.get("module")
            path = payload.get("path")
            if mod == "agent/tickets" and path == "messages.yaml":
                return {"value": dict(MSGS)}
            return {"value": self.records.get((mod, path))}
        if name == "store.glob":
            # 反查工单归属时会问 glob；生产返真实命中，这里返已登记的那张工单，
            # 否则 _ticket_path 拼出无项目前缀的路径 → 404 not_found（测不到归档守卫）。
            if payload.get("module") == "agent/tickets":
                return {"items": [k[1] for k in self.records if k[0] == "agent/tickets"]}
            return {"items": []}
        if name == "store.exists":
            return {"exists": False}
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
            raise ApiError(payload.get("message") or "",
                           code=payload.get("code") or "",
                           status=payload.get("status") or 0)
        if name.startswith("tickets."):
            # 路由内部的二次调用（tickets.view / tickets.err 等）转发给生产私有纯函数
            from ai_new.modules.agent.tickets.private import _pure
            fn = getattr(_pure, name.split(".", 1)[1], None)
            self.routed[name] = (payload, fn is not None)
            if fn is None:
                return {"ok": True}
            return fn(payload)
        raise AssertionError("unexpected route %s" % name)


def _ticket(status="open"):
    return {"id": "T-ARC", "project": PROJECT, "status": status,
            "pm": "S-PM-T-ARC", "roles": [], "history": [], "children": [],
            "title": "title", "goal": "goal"}


class ArchivedProjectReadOnlyE2ETest(unittest.TestCase):
    def setUp(self):
        tickets._TICKET_PROJECT.clear()
        self.ctx = Ctx()
        self.ctx.records[("agent/tickets", TICKET_PATH)] = _ticket()
        # 归档事实的唯一来源：项目档案里的 archived 字段
        self.ctx.records[("agent/projects", PROJECT_PATH)] = {"archived": False}

    def _seed_project(self, archived):
        self.ctx.records[("agent/projects", PROJECT_PATH)] = {"archived": archived}

    def _send(self):
        return tickets._route_send(self.ctx, {"id": "T-ARC", "text": "hello"})

    def _note(self):
        return tickets._route_note_write(self.ctx, {"id": "T-ARC", "text": "memo"})

    def _close(self):
        return tickets._route_close(self.ctx, {"id": "T-ARC", "summary": "ok",
                                                "verdict": "accepted"})

    def _create(self):
        return tickets._route_create(self.ctx, {"project": PROJECT, "title": "t", "goal": "g"})

    # --- 对照组：未归档时四个写入口都能成功 ---
    def test_writes_succeed_before_archive(self):
        self._seed_project(False)
        out = self._send()
        self.assertEqual(out.get("code"), None, "send must succeed on a live project")
        self.assertEqual(out.get("id"), "T-ARC", "send returns the ticket view")
        texts = [(e.get("input") or {}).get("text") for e in out.get("effects") or []
                 if e.get("kind") == "demand"]
        self.assertIn("hello", texts, "live send must dispatch the message text")

        note = self._note()
        self.assertEqual(note.get("code"), None, "note_write must succeed on a live project")
        # 备注走锁内 update（不再整条 write）：效果语义变了，实质断言不能松
        writes = [e for e in note.get("effects") or [] if e.get("kind") == "update"]
        self.assertEqual(len(writes), 1, "live note_write must persist exactly one record")
        self.assertEqual(writes[0]["args"]["text"], "memo")

        created = self._create()
        self.assertEqual(created.get("status"), "queued", "create must succeed on a live project")

        closed = self._close()
        self.assertEqual(closed.get("status"), "closed", "close must succeed on a live project")

    # --- 实验组：归档后同样的入口全部被拒 ---
    def test_archived_project_rejects_writes(self):
        self._seed_project(True)

        with self.assertRaises(ApiError) as send_err:
            self._send()
        self.assertEqual(send_err.exception.code, "project_archived")
        self.assertEqual(send_err.exception.status, 409)
        self.assertTrue(str(send_err.exception), "rejection must carry a readable message")

        with self.assertRaises(ApiError) as note_err:
            self._note()
        self.assertEqual(note_err.exception.code, "project_archived")
        self.assertEqual(note_err.exception.status, 409)

        with self.assertRaises(ApiError) as close_err:
            self._close()
        self.assertEqual(close_err.exception.code, "project_archived")
        self.assertEqual(close_err.exception.status, 409)

        with self.assertRaises(ApiError) as create_err:
            self._create()
        self.assertEqual(create_err.exception.code, "project_archived")
        self.assertEqual(create_err.exception.status, 409)

    def test_archived_rejects_even_when_ticket_still_open(self):
        """归档优先于"工单还开着"：不能因为落盘没改成 closed 就漏放写入口。"""
        self._seed_project(True)
        self.assertEqual(self.ctx.records[("agent/tickets", TICKET_PATH)]["status"], "open")
        with self.assertRaises(ApiError) as err:
            self._send()
        self.assertEqual(err.exception.code, "project_archived",
                         "archived guard must run before any write, not closed-guard-only")


if __name__ == "__main__":
    unittest.main()
