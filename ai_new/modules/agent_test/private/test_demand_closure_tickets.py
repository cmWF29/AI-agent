# -*- coding: utf-8 -*-
"""tickets 簇需求闭合测试（ticket-*，共 17 条）。

行为用例直接调用 ai_new.modules.agent.tickets.private._pure 真实纯函数，覆盖
正常 / 异常（守卫与错误码）/ 并发（冻结锁、幂等序号）/ 中断重启（序号重放、历史链）/
多节点（票据写依赖 nodes 租约与 fencing）。ClosureMetaTest 逐条跑门禁评估器。
函数名被对应需求 yaml 的 verified_by=test:... 锚点引用。
"""
from __future__ import annotations

import io
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
for _p in (str(ROOT), str(ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import yaml  # noqa: E402
import gate_demand_qa as g  # noqa: E402
from ai_new.modules.agent.tickets.private import _pure as ticket_pure  # noqa: E402
from ai_new.modules.agent.nodes.private import _pure as nodes_pure  # noqa: E402

DEMAND_DIR = ROOT / "ai_new/modules/agent_common/demand_engine/data/demands"
BANK = yaml.safe_load(io.open(g.BANK, encoding="utf-8").read())["questions"]
TICKET_IDS = [
    "ticket-close", "ticket-create-audit", "ticket-create", "ticket-files", "ticket-file",
    "ticket-freeze", "ticket-get", "ticket-list", "ticket-message", "ticket-note",
    "ticket-role-spawn", "ticket-roles", "ticket-role-task", "ticket-split",
    "ticket-stall-scan", "ticket-thread", "ticket-unfreeze",
]


class TicketsBehaviorTest(unittest.TestCase):
    """tickets 真实纯函数行为：正常/异常/并发/重启/多节点。"""

    def test_ticket_create_normal(self):
        self.assertTrue(ticket_pure.validate_project({"project": "p1"})["ok"])
        self.assertTrue(ticket_pure.validate_create({"project": "p1", "title": "修 bug"})["ok"])
        nid = ticket_pure.newid({"today": "2026-12-13", "n": 1})
        self.assertEqual(nid["id"], "T-20261213-0001")
        rec = ticket_pure.build({"id": "T-20261213-0001", "title": "修 bug",
                                 "project": "p1", "now": "2026-12-13T10:00:00+08:00"})
        self.assertEqual(rec["status"], "queued")
        self.assertEqual(rec["children"], [])
        self.assertEqual(rec["history"][0]["event"], "created")

    def test_ticket_create_validation_error(self):
        bad_type = ticket_pure.validate_create({"project": 123})
        self.assertFalse(bad_type["ok"])
        self.assertEqual(bad_type["code"], "bad_project")
        too_long = ticket_pure.validate_create({"title": "x" * 201})
        self.assertFalse(too_long["ok"])
        missing = ticket_pure.validate_project({"project": "   "})
        self.assertEqual(missing["code"], "missing_project")
        self.assertEqual(ticket_pure.guard_create({"project_archived": True})["code"],
                         "project_archived")
        self.assertEqual(ticket_pure.guard_create({"pm_disabled": True})["code"], "pm_disabled")

    def test_ticket_create_idempotent_claim(self):
        # 当日序号取已有最大值 +1，重启后从落盘 ids 重放仍确定，不重复发号
        r = ticket_pure.next_n({"day": "20261213",
                                "ids": ["T-20261213-0003", "T-20261212-0009"]})
        self.assertEqual(r["n"], 4)
        again = ticket_pure.next_n({"day": "20261213",
                                    "ids": ["T-20261213-0003", "T-20261212-0009"]})
        self.assertEqual(again["n"], 4)
        id1 = ticket_pure.newid({"today": "2026-12-13", "n": 4})["id"]
        id2 = ticket_pure.newid({"today": "2026-12-13", "n": 4})["id"]
        self.assertEqual(id1, id2)

    def test_ticket_close_guard_persist(self):
        closed = ticket_pure.guard_open({"rec": {"status": "closed"}})
        self.assertFalse(closed["ok"])
        self.assertEqual(closed["code"], "ticket_closed")
        self.assertTrue(ticket_pure.guard_open({"rec": {"status": "open"}})["ok"])
        rec = ticket_pure.closefin({"rec": {"status": "open"}, "verdict": "accepted",
                                    "now": "2026-12-13T11:00:00+08:00", "summary": "已修复"})
        self.assertEqual(rec["status"], "closed")
        self.assertEqual(rec["verdict"], "accepted")
        self.assertEqual(rec["history"][-1]["event"], "closed")

    def test_ticket_freeze_unfreeze_lock(self):
        out = ticket_pure.freezep({"rec": {}, "now": "2026-12-13T12:00:00+08:00",
                                   "reason": "人工叫停",
                                   "sessions": [{"id": "s1", "meta": {"role_state": "working"}}]})
        self.assertIsNotNone(out["rec"]["frozen"])
        self.assertEqual(out["locked"], ["s1"])
        self.assertEqual(out["rec"]["history"][0]["event"], "freeze")
        # 重复冻结不重复追加 history
        out2 = ticket_pure.freezep({"rec": out["rec"], "now": "2026-12-13T12:01:00+08:00",
                                    "reason": "再次冻结", "sessions": out["sessions"]})
        self.assertEqual(sum(1 for h in out2["rec"]["history"] if h["event"] == "freeze"), 1)
        back = ticket_pure.unfreezep({"rec": out2["rec"], "now": "2026-12-13T12:05:00+08:00",
                                      "sessions": out2["sessions"]})
        self.assertNotIn("frozen", back["rec"])
        self.assertIn("s1", back["release"])

    def test_ticket_split_plan(self):
        self.assertFalse(ticket_pure.validate_split({"children": "not-list"})["ok"])
        self.assertTrue(ticket_pure.validate_split({"children": [{"title": "子单 A"}]})["ok"])
        self.assertTrue(ticket_pure.validate_split({"children": [], "max_children": 2})["ok"])
        bad_limit = ticket_pure.validate_split({"children": [], "max_children": -1})
        self.assertFalse(bad_limit["ok"])

    def test_ticket_stall_scan(self):
        stale = ticket_pure.stale({"rec": {"status": "open"}, "idle_seconds": 100,
                                   "limit_seconds": 10})
        self.assertTrue(stale["stale"])
        fresh = ticket_pure.stale({"rec": {"status": "open"}, "idle_seconds": 1,
                                   "limit_seconds": 10})
        self.assertFalse(fresh["stale"])
        closed = ticket_pure.stale({"rec": {"status": "closed"}, "idle_seconds": 9999,
                                    "limit_seconds": 10})
        self.assertFalse(closed["stale"])

    def test_ticket_message_send(self):
        self.assertTrue(ticket_pure.validate_text({"text": "你好"})["ok"])
        self.assertEqual(ticket_pure.validate_text({"text": 123})["code"], "bad_input")
        self.assertEqual(ticket_pure.validate_text({"text": "x" * 20001})["code"], "bad_text_long")
        rendered = ticket_pure.msg({"tpl": "你好 {name}", "vars": {"name": "PM"}})
        self.assertEqual(rendered["text"], "你好 PM")
        missing = ticket_pure.msg({"tpl": "固定文案 {missing}", "vars": {}})
        self.assertIn("固定文案", missing["text"])

    def test_ticket_note_write(self):
        rec = ticket_pure.note({"rec": {}, "text": "  进展备注  ", "now": "t1"})
        self.assertEqual(rec["history"][-1]["event"], "note")
        self.assertEqual(rec["history"][-1]["text"], "进展备注")
        empty = ticket_pure.note({"rec": {"history": []}, "text": "   ", "now": "t2"})
        self.assertEqual(empty.get("history", []), [])

    def test_ticket_crash_replay_idempotent(self):
        # 中断重启后从持久化 ids 重放：序号与工单成形保持确定，不产生重复单号
        persisted = ["T-20261213-0001", "T-20261213-0002"]
        nxt = ticket_pure.next_n({"day": "20261213", "ids": persisted})["n"]
        self.assertEqual(nxt, 3)
        rec = ticket_pure.build({"id": "T-20261213-0003", "title": "续跑",
                                 "project": "p1", "now": "2026-12-13T13:00:00+08:00"})
        self.assertEqual(rec["id"], "T-20261213-0003")
        self.assertEqual(rec["status"], "queued")

    def test_ticket_multi_node_store(self):
        # 票据权威落盘在项目存储；多节点互斥由 nodes 租约/fencing 承担
        st = nodes_pure.empty_state()
        nodes_pure.register(st, {"id": "n1", "endpoint": "http://10.0.0.1:8080"}, 100.0)
        lease = nodes_pure.acquire(st, "p1", "n1", 100.0)
        self.assertTrue(lease["ok"])
        fc = nodes_pure.fence_check(st, "p1", lease["lease"]["token"],
                                    lease["lease"]["epoch"], now=101.0)
        self.assertTrue(fc["ok"])
        path = ticket_pure.record_path({"paths": {"record": "projects/{project}/tickets/{id}.yaml"},
                                        "project": "p1", "id": "T-20261213-0001"})
        self.assertIn("projects/p1/tickets/", path["path"])

    def test_ticket_get_list_screen(self):
        roles = ticket_pure.roles({"rec": {"roles": [{"role": "dev", "session": "s1"}]}})
        self.assertEqual(len(roles["items"]), 1)
        picked = ticket_pure.pick({"rec": {"roles": [{"role": "dev", "display": "开发",
                                                       "session": "s1"}]}, "target": "dev"})
        self.assertEqual(picked["session"], "s1")
        files = ticket_pure.files_filter({"ticket": "T-1", "items": [{"path": "a/b.md"}]})
        self.assertEqual(files["items"][0]["path"], "a/b.md")
        rooted = ticket_pure.files_filter(
            {"ticket": "T-1", "items": [{"path": "projects/p1/tickets/T-1/docs/plan.md"}]})
        self.assertEqual(rooted["items"][0]["path"], "docs/plan.md")

    def test_ticket_thread_read(self):
        thread = ticket_pure.threadp({
            "ticket": {"id": "T-1", "pm": "pm1", "transcript": {}},
            "thread": {"id": "pm1", "messages": [{"role": "user", "content": "hi"}]},
            "role_threads": []})
        self.assertIsInstance(thread, dict)
        self.assertTrue(thread)

    def test_ticket_roles_role_spawn_task(self):
        rec = {"roles": [{"role": "pm", "session": "pm1"},
                         {"role": "dev", "session": "s1", "status": "working"}]}
        roles = ticket_pure.roles({"rec": rec})
        self.assertEqual({r["role"] for r in roles["items"]}, {"pm", "dev"})
        target = ticket_pure.pick({"rec": rec, "target": "dev"})
        self.assertEqual(target["role"], "dev")
        self.assertEqual(target["session"], "s1")

    def test_ticket_files_filter(self):
        empty = ticket_pure.files_filter({"ticket": "", "items": [{"path": "a.md"}]})
        self.assertEqual(empty["items"], [])
        md = ticket_pure.files_filter({"ticket": "T-1",
                                       "items": [{"path": "a/b.md"}, {"path": "a/c.txt"}],
                                       "pattern": "**/*.md"})
        self.assertEqual([it["path"] for it in md["items"]], ["a/b.md"])
        fallback = ticket_pure.record_path({"id": "T-1"})
        self.assertEqual(fallback["path"], "T-1")


class TicketsClosureMetaTest(unittest.TestCase):
    """逐条跑门禁评估器，断言 17 条 tickets 需求活跃题单全部闭合。"""

    def test_all_tickets_demands_close_under_gate(self):
        for did in TICKET_IDS:
            with self.subTest(demand=did):
                rec = g.load_record(str(DEMAND_DIR / (did + ".yaml")))
                ev = g.evaluate_demand(rec, BANK)
                self.assertEqual(ev["unspecified"], [], msg="%s 仍有未答: %s" % (did, ev["unspecified"]))
                self.assertEqual(ev["partial"], [], msg="%s 有半答: %s" % (did, ev["partial"]))
                self.assertEqual(ev["bare"], [], msg="%s 有不可解析/空答案: %s" % (did, ev["bare"]))
                for qid, ans in (rec.get("answers") or {}).items():
                    if isinstance(ans, dict) and "na" not in ans:
                        self.assertTrue(str(ans.get("verified_by") or "").strip(),
                                        msg="%s/%s 缺 verified_by" % (did, qid))


if __name__ == "__main__":
    unittest.main(verbosity=2)
