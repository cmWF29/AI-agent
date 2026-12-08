"""sessions/private/_run_pure.py 全分支单测。"""
import copy
import hashlib
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from ai_new.modules.agent.sessions.private import _run_pure as rp


class RunPureTest(unittest.TestCase):
    def test_append_mark(self):
        rec = rp.appendmsg({"rec": {"status": "idle", "messages": [{"role": "x"}]},
                            "kind": "note", "text": "t", "now": "n"})
        self.assertEqual(rec["status"], "queued")
        self.assertEqual(rec["messages"][-1]["kind"], "note")
        self.assertEqual(rec["messages"][-1]["at"], "n")
        self.assertNotIn("kind", rp.appendmsg({"rec": {"status": "running"}})["messages"][-1])
        rec2 = rp.appendmsg({"rec": {"status": "idle"},
                             "text": "答", "qid": "q1",
                             "answers": [{"qid": "q1#0", "values": ["代码"]}, "bad"]})
        self.assertEqual(rec2["messages"][-1]["qid"], "q1")
        self.assertEqual(rec2["messages"][-1]["answers"], [{"qid": "q1#0", "values": ["代码"]}])
        rec3 = rp.appendmsg({"rec": {"status": "idle"}, "text": "答", "answers": []})
        self.assertNotIn("answers", rec3["messages"][-1])
        rec4 = rp.appendmsg({"rec": {"status": "idle", "meta": {"stage": "understand"}},
                             "text": "返工", "stage": "implement"})
        self.assertEqual(rec4["meta"]["stage"], "implement")
        self.assertEqual(rec4["meta"]["active"], ["implement"])
        rec5 = rp.appendmsg({"rec": {"status": "idle", "meta": {"stage": "understand"}},
                             "text": "普通消息", "stage": "  "})
        self.assertEqual(rec5["meta"]["stage"], "understand")
        # status 是契约必填（99223796 收口隐含默认值），显式传入，不留隐藏默认
        self.assertEqual(rp.mark({"status": "running"})["status"], "running")
        self.assertEqual(rp.mark({"status": "idle"})["updated"], "")
        self.assertTrue(rp._retrospect_enabled({"retrospect_enabled": True}))
        self.assertFalse(rp._retrospect_enabled({"retrospect_enabled": False}))
        self.assertTrue(rp._retrospect_enabled({"retrospect_default": True}))

    def test_finish_core(self):
        base = [{"role": "user", "content": "a"}]
        out = rp.finish({"rec": {"messages": base}, "result_chars": 4,
                         "out": {"messages": base + [{"role": "assistant", "content": "ok"}],
                                 "steps": 2, "summary": "s", "memory": {"facts": [{"text": "f"}]},
                                 "last": {"content": "oooo"},
                                 "failed": {"code": "c", "error": "bad"}},
                         "latest": {"messages": base + [{"role": "assistant",
                                                         "content": "wrong"},
                                                        {"role": "assistant",
                                                         "content": "ok"},
                                                        {"role": "user", "content": "new"}]},
                         "now": "n", "tools": ["t"]})
        self.assertEqual(out["messages"][-1]["content"], "new")
        self.assertEqual(out["steps"], 2)
        self.assertEqual(out["summary"], "s")
        self.assertEqual(out["memory"], {"facts": [{"text": "f"}]})
        self.assertEqual(out["meta"]["last_error"], {"code": "c", "error": "bad"})
        self.assertEqual(out["result"]["summary"], "bad")
        self.assertEqual(out["meta"]["tools"], ["t"])
        out = rp.finish({"rec": {"messages": base, "meta": {"last_error": 1}},
                         "result_chars": 4, "out": {"messages": [], "last": {"content": "abc"}},
                         "latest": {"messages": base}, "now": "n"})
        self.assertNotIn("last_error", out["meta"])
        self.assertEqual(out["result"]["summary"], "abc")
        self.assertEqual(out["messages"], base)
        out = rp.finish({"rec": {}, "result_chars": 2,
                         "out": {"cancelled": True}, "now": "n",
                         "cancelled_text": "stop"})
        self.assertEqual(out["result"], {"summary": "stop", "at": "n", "cancelled": True})
        out = rp.finish({"rec": {}, "result_chars": 3, "now": "n",
                         "out": {"failed": {"error": ""}}, "no_reply_text": "none"})
        self.assertEqual(out["result"]["summary"], "non")

    def test_wire_layout_pins_dir_and_prefix(self):
        # glob 的 root 与删除前缀同源：目录布局只在纯函数里拼一次
        self.assertEqual(rp.wire_layout({"sid": "s1"}),
                         {"root": "wire/s1", "prefix": "wire/s1/"})

    def test_wire_prune_keeps_newest_and_drops_rest(self):
        # 文件名是定长时间戳前缀，字典序即时间序：只留最后 keep 份
        paths = ["1796303504.1.jsonl", "1796303736.0.jsonl", "1796303768.1.jsonl",
                 "1796303891.5.jsonl"]
        out = rp.wire_prune_p({"paths": paths, "keep": 2, "max_bytes": 0, "prefix": "wire/s/"})
        self.assertEqual(out["kept"], ["wire/s/1796303768.1.jsonl", "wire/s/1796303891.5.jsonl"])
        self.assertEqual(out["drop"], ["wire/s/1796303504.1.jsonl", "wire/s/1796303736.0.jsonl"])

    def test_wire_prune_bytes_cap_drops_oldest_over_budget(self):
        # 份数没超，但合计字节超上限：从新到旧累计保留，更早的一并删
        paths = ["1.jsonl", "2.jsonl", "3.jsonl"]
        sizes = {"1.jsonl": 10, "2.jsonl": 10, "3.jsonl": 10}
        out = rp.wire_prune_p({"paths": paths, "keep": 3, "max_bytes": 25, "sizes": sizes, "prefix": ""})
        self.assertEqual(out["kept"], ["2.jsonl", "3.jsonl"])
        self.assertEqual(out["drop"], ["1.jsonl"])
        # 单个最新文件就超上限：仍保留它（删掉等于丢本轮取证），只是不再往前留
        out2 = rp.wire_prune_p({"paths": paths, "keep": 3, "max_bytes": 5, "sizes": sizes, "prefix": ""})
        self.assertEqual(out2["kept"], ["3.jsonl"])

    def test_wire_prune_is_order_insensitive_and_handles_edges(self):
        # 入参乱序也按名称裁决；够不上保留份数/空表时什么都不删
        out = rp.wire_prune_p({"paths": ["b.jsonl", "a.jsonl"], "keep": 5, "max_bytes": 0, "prefix": ""})
        self.assertEqual((out["drop"], out["kept"]), ([], ["a.jsonl", "b.jsonl"]))
        self.assertEqual(rp.wire_prune_p({"paths": [], "keep": 3, "max_bytes": 0, "prefix": ""}),
                         {"drop": [], "kept": []})

    def test_wire_prune_keep_zero_drops_all(self):
        # keep=0 是显式口径（全清），等于不保留历史：契约里不设任何隐含默认
        self.assertEqual(rp.wire_prune_p({"paths": ["a.jsonl"], "keep": 0, "max_bytes": 0, "prefix": ""}),
                         {"drop": ["a.jsonl"], "kept": []})

    def test_wire_bundle_defaults(self):
        self.assertEqual(rp.wire_bundle({"sid": "s", "path": "wire/s/r.jsonl",
                                         "text": "x"}),
                         {"path": "wire/s/r.jsonl", "text": "x"})
        self.assertEqual(rp.wire_bundle({"sid": "s"}), {"path": "wire/s/_empty.jsonl", "text": ""})

    def test_trim_wires_keeps_latest_rounds(self):
        msgs = [{"role": "assistant", "content": "a", "wire": {"request": "x"}},
                {"role": "tool", "content": "t"},
                {"role": "assistant", "content": "b", "wire": {"request": "y"}},
                {"role": "assistant", "content": "c", "wire": {"request": "z"}}]
        got = rp._trim_wires(msgs, 2)
        self.assertIn("wire", got[2])
        self.assertIn("wire", got[3])
        self.assertNotIn("wire", got[0])
        self.assertTrue(got[0]["wire_archived"])
        self.assertEqual(rp._trim_wires(msgs, 0), msgs)

    def test_mark_keeps_later_messages(self):
        rec = {"messages": [{"role": "user", "content": "a"}], "status": "idle"}
        got = rp.mark({"rec": rec, "status": "running",
                       "latest": {"messages": rec["messages"] +
                                  [{"role": "user", "content": "插话"}]}})
        self.assertEqual([m["content"] for m in got["messages"]], ["a", "插话"])
        self.assertEqual(rp.mark({"rec": rec, "status": "running",
                                  "latest": {"messages": rec["messages"]}})
                         ["messages"], rec["messages"])
        self.assertEqual(rp.mark({"rec": rec, "status": "running",
                                  "latest": {"messages": []}})["messages"],
                         rec["messages"])

    def test_finish_restores_tail_dropped_by_rebuild(self):
        base = [{"role": "user", "content": "a"}, {"role": "user", "content": "插话"}]
        out = rp.finish({"rec": {"messages": base}, "result_chars": 9, "now": "n",
                         "out": {"messages": [{"role": "user", "content": "a"},
                                              {"role": "assistant", "content": "ok"}]},
                         "latest": {"messages": [{"role": "user", "content": "a"},
                                                 {"role": "assistant", "content": "ok"}]}})
        self.assertEqual([m["content"] for m in out["messages"]],
                         ["a", "插话", "ok"])

    def test_finish_extra_no_match(self):
        base = [{"role": "user", "content": "a"}]
        out = rp.finish({"rec": {"messages": base}, "result_chars": 9, "now": "n",
                         "out": {"messages": base + [{"role": "assistant", "content": "x"}]},
                         "latest": {"messages": base + [{"role": "user", "content": "n"}]}})
        self.assertEqual(len(out["messages"]), 3)

    def test_finish_keeps_task_appended_during_run(self):
        """回归 T-20261129-0001 AC1/AC3：一轮在跑期间复用会话追加的 user 任务，
        旧轮收尾不得用旧快照把它覆盖掉（不靠停轮次，直接走 finish 的合并写）。"""
        base = [{"id": "m1", "role": "user", "content": "第一轮任务"}]
        # 运行期间 role_task 走 appendmsg + 落盘：盘上 latest 已含新任务
        latest = copy.deepcopy(rp.appendmsg({"rec": {"messages": base},
                                             "text": "运行中追加的任务", "now": "t2"}))
        latest["messages"][1]["id"] = "m2"
        latest["messages"][0]["id"] = "m1"
        # 本轮 react 从旧快照重建，只多出 assistant 回复
        out = {"messages": base + [{"id": "m3", "role": "assistant", "content": "答完"}]}
        rec = rp.finish({"rec": {"id": "s1", "messages": base}, "out": out,
                         "latest": latest, "result_chars": 100, "now": "t3"})
        contents = [m.get("content") for m in rec["messages"]]
        self.assertIn("运行中追加的任务", contents)
        ids = [m.get("id") for m in rec["messages"]]
        self.assertEqual(len(ids), len(set(ids)), "合并后出现重复消息")
        self.assertEqual(ids, ["m1", "m2", "m3"], "盘上顺序被改写")

    def test_finish_merge_idempotent(self):
        """AC2：同一快照重复收尾，结果一致，不产生重复、不改顺序。"""
        base = [{"id": "m1", "role": "user", "content": "a"}]
        latest = {"messages": base + [{"id": "m2", "role": "user", "content": "b"}]}
        out = {"messages": base + [{"id": "m3", "role": "assistant", "content": "ok"}]}
        r1 = rp.finish({"rec": {"id": "s", "messages": base}, "out": out,
                       "latest": latest, "result_chars": 9, "now": "n1"})
        r2 = rp.finish({"rec": {"id": "s", "messages": r1["messages"]}, "out": out,
                       "latest": latest, "result_chars": 9, "now": "n2"})
        self.assertEqual([m.get("id") for m in r1["messages"]], ["m1", "m2", "m3"])
        self.assertEqual([m.get("id") for m in r2["messages"]], ["m1", "m2", "m3"])

    def test_finish_stage_approved_transition_not_rechecked(self):
        """动作点已放行的迁移：收尾复核不能拿源态清单把新阶段打回原态。"""
        out = rp.finish({"rec": {"meta": {"stage": "a", "stage_alert": 1}},
                         "result_chars": 9, "now": "n",
                         "out": {"stage": "b"},
                         "stage_approved": True,
                         "stage_check": {"ok": False, "code": "checklist_unmet",
                                         "missing": ["old"], "violations": []}})
        self.assertEqual(out["meta"]["stage"], "b")
        self.assertNotIn("gate_alert", out["meta"])

    def test_finish_stage(self):
        rec = {"meta": {"stage_alert": 1, "gate_alert": 2}}
        out = rp.finish({"rec": rec, "result_chars": 9, "now": "n",
                         "out": {"stage": "out", "checklist": ["c"], "violations": ["v"]},
                         "stage_check": {"ok": True, "stage": "in", "active": None}})
        self.assertEqual(out["meta"]["active"], ["in"])
        self.assertNotIn("stage_alert", out["meta"])
        self.assertEqual(out["meta"]["checklist"], {"checked": ["c"], "violations": ["v"]})
        self.assertEqual(out["meta"]["stage"], "in")
        out = rp.finish({"rec": {}, "result_chars": 9, "now": "n",
                         "out": {"stage": "out"},
                         "stage_check": {"ok": False, "code": "checklist_unmet",
                                         "missing": ["m"], "violations": ["v"],
                                         "missing_detail": [{"id": "m", "text": "需求原文",
                                                             "need": "command:branch（拉分支）"}],
                                         "active": [], "stage": ""}})
        self.assertEqual(out["meta"]["gate_alert"]["missing"], ["m"])
        # 缺项明细随 gate_alert/blocked 落盘：PM 与群聊不能只看到裸 gid
        self.assertEqual(out["meta"]["gate_alert"]["missing_detail"][0]["need"],
                         "command:branch（拉分支）")
        self.assertEqual(out["meta"]["blocked"]["missing_detail"][0]["id"], "m")
        self.assertNotIn("active", out["meta"])
        # 被拒迁移不覆盖已交清单：源态证据要留着，不能逼模型每轮重做。
        self.assertEqual(out["meta"]["checklist"], {"checked": [], "violations": []})
        out = rp.finish({"rec": {"meta": {"checklist": {"checked": ["keep"]}}},
                         "result_chars": 9, "now": "n",
                         "out": {"checklist": ["target"], "violations": []},
                         "stage_check": {"ok": False, "code": "checklist_unmet",
                                         "active": ["a"], "stage": "a"}})
        self.assertEqual(out["meta"]["checklist"]["checked"], ["keep"])
        out = rp.finish({"rec": {"meta": {"gate_alert": 1}}, "result_chars": 9,
                         "now": "n", "out": {},
                         "stage_check": {"ok": False, "code": "x", "active": ["a"]}})
        self.assertNotIn("gate_alert", out["meta"])
        self.assertEqual(out["meta"]["active"], ["a"])
        # 已结单但流程未声明终态：保留模型给的阶段，不能凭空造一个终态。
        out = rp.finish({"rec": {"meta": {"machine": {"terminals": []}}},
                         "result_chars": 9, "now": "n",
                         "out": {"stage": "owner.req.structure"},
                         "ticket_status": "closed"})
        self.assertEqual(out["meta"]["stage"], "owner.req.structure")
        self.assertNotIn("active", out["meta"])
        out = rp.finish({"rec": {"meta": {"machine": {"terminals": ["owner.req.close"]},
                                        "stage_alert": 1, "gate_alert": 2}},
                         "result_chars": 9, "now": "n",
                         "out": {"stage": "owner.req.structure"},
                         "ticket_status": "closed"})
        self.assertEqual(out["meta"]["stage"], "owner.req.close")
        self.assertEqual(out["meta"]["active"], ["owner.req.close"])
        # 模型乱报不属于本岗位契约的阶段时，绝不能落盘；保留已确认的当前阶段。
        out = rp.finish({"rec": {"meta": {"machine": {"by_id": {"a": {}, "b": {}},
                                                       "initial": "a"}, "stage": "a"}},
                         "result_chars": 9, "now": "n",
                         "out": {"stage": "implement"}})
        self.assertEqual(out["meta"]["stage"], "a")
        self.assertNotIn("stage_alert", out["meta"])
        self.assertNotIn("gate_alert", out["meta"])

    def test_finish_stage_fallback_and_verdict(self):
        out = rp.finish({"rec": {"meta": {"machine": {"by_id": {"a": {}}},
                                      "stage": "z"}},
                         "result_chars": 9, "now": "n",
                         "out": {"stage": "z"}})
        self.assertEqual(out["meta"]["stage"], "a")
        out = rp.finish({"rec": {}, "result_chars": 9, "now": "n",
                         "out": {"verdict": "accepted"}})
        self.assertEqual(out["meta"]["verdict"], "accepted")
        out = rp.finish({"rec": {}, "result_chars": 9, "now": "n",
                         "out": {"verdict": "通过"}})
        self.assertNotIn("verdict", out["meta"])

    def test_resume(self):
        rows = [{"path": "p", "rec": {"id": "a", "status": "idle"}},
                {"path": "p", "rec": {"id": "b", "status": "running",
                                      "meta": {"resumed": 1}}},
                {"path": "q", "rec": {"id": "c", "status": "running"}}]
        out = rp.resume_plan({"rows": rows, "now": "n", "max": 1})
        self.assertEqual([i["id"] for i in out["resume"]], ["b"])
        self.assertEqual([i["id"] for i in out["stale"]], ["c"])
        out = rp.resume_plan({"rows": rows[2:], "enabled": False})
        self.assertEqual([i["id"] for i in out["stale"]], ["c"])
        out = rp.resume_plan({"rows": rows[2:], "max": 0})
        self.assertEqual([i["id"] for i in out["resume"]], ["c"])

    def test_resume_picks_done_but_working(self):
        # 重启不恢复的根因场景：收尾残局把 status 判成 done，但活没干完
        # （role_state=working）——这类必须被自动续跑拾取。
        rows = [{"path": "p", "rec": {"id": "role-66", "status": "done",
                                      "meta": {"role_state": "working"}}},
                {"path": "p", "rec": {"id": "role-67", "status": "idle",
                                      "meta": {"role_state": "blocked"}}},
                {"path": "p", "rec": {"id": "role-68", "status": "idle",
                                      "meta": {"role_state": "failed"}}},
                {"path": "p", "rec": {"id": "role-69", "status": "done",
                                      "meta": {"role_state": "completed"}}},
                {"path": "p", "rec": {"id": "g-1", "status": "idle",
                                      "meta": {"purpose": "global"}}}]
        out = rp.resume_plan({"rows": rows, "now": "n", "max": 5})
        self.assertEqual([i["id"] for i in out["resume"]],
                         ["role-66", "role-67", "role-68"])
        self.assertEqual(out["stale"], [])

    def test_resume_skips_active_and_freeze(self):
        rows = [{"path": "p", "rec": {"id": "busy", "status": "running",
                                      "meta": {"role_state": "working"}}},
                {"path": "p", "rec": {"id": "frozen", "status": "idle",
                                      "meta": {"role_state": "working",
                                               "blocked": {"reason": "manual_freeze"}}}}]
        out = rp.resume_plan({"rows": rows, "now": "n", "max": 5,
                              "active": ["busy"], "stale_text": "s"})
        self.assertEqual(out["resume"], [])
        self.assertEqual([i["id"] for i in out["stale"]], ["frozen"])
        self.assertEqual(out["stale"][0]["rec"]["meta"]["last_error"]["code"],
                         "manual_freeze")

    def test_stuck(self):
        rows = [{"path": "p", "rec": {"id": "a", "status": "idle"}},
                {"path": "p", "rec": {"id": "b", "status": "running"},
                 "idle_seconds": 5},
                {"path": "p", "rec": {"id": "c", "status": "running"},
                 "idle_seconds": 9},
                {"path": "p", "rec": {"id": "d", "status": "running"},
                 "idle_seconds": 100}]
        out = rp.stuck_plan({"rows": rows, "active": ["c", "d"], "idle_seconds": 10,
                             "now": "n", "stale_text": "s"})
        self.assertEqual([i["id"] for i in out["stuck"]], ["b", "d"])
        self.assertEqual(out["keep"], ["c"])
        out = rp.stuck_plan({"rows": rows, "active": [], "enabled": False})
        self.assertEqual(out["stuck"], [])
        self.assertEqual(out["keep"], ["b", "c", "d"])

    def test_reply_stats_active(self):
        self.assertEqual(rp.reply({"id": "i", "rec": {}})["id"], "i")
        self.assertEqual(rp.reply({"rec": {"id": "r", "messages": [
            {"role": "assistant", "content": "a"}, {"role": "user"}]}})["content"], "a")
        out = rp.statsp({"items": [{"status": "running"}, {}, {"status": "idle"}]})
        self.assertEqual(out["statuses"], {"running": 1, "idle": 1, "unknown": 1})
        self.assertEqual(out["active"], 1)
        self.assertEqual(rp.statsp({})["max_concurrent"], 0)
        self.assertEqual(rp.active_same_role({})["items"], [])
        recs = [None, {"ticket": "t", "role": "r", "status": "queued"},
                {"ticket": "t", "role": "r", "status": "idle"},
                {"ticket": "x", "role": "r", "status": "running"}]
        self.assertEqual(len(rp.active_same_role({"ticket": "t", "role": "r",
                                                  "records": recs})["items"]), 1)

    def test_waiting(self):
        self.assertEqual(rp.waitingp({"kind": "pm"})["reason"], "auto_session")
        self.assertEqual(rp.waitingp({"messages": []})["reason"], "empty")
        self.assertEqual(rp.waitingp({"messages": [{"role": "assistant",
                                                    "tool_calls": [1]}]})["reason"], "active")
        self.assertEqual(rp.waitingp({"messages": [{"role": "user"}]})["reason"], "active")
        self.assertEqual(rp.waitingp({"messages": [
            {"role": "user"}, {"role": "tool", "name": "artifact_write"},
            {"role": "assistant", "content": "?"}]})["reason"], "advanced")
        self.assertTrue(rp.waitingp({"messages": [
            {"role": "user"}, {"role": "assistant", "content": "?"}]})["waiting"])

    def test_merge_unplaced_and_duplicate_keys(self):
        base = {"id": "base", "role": "user", "content": "base"}
        m1 = {"id": "m1", "role": "user", "content": "a"}
        m2 = {"id": "m2", "role": "user", "content": "b"}
        self.assertEqual(rp._merge_latest([], {"messages": [base, m1]}), [base, m1],
                         "锚点不在本轮也得补回")
        self.assertEqual(rp._merge_latest([], {"messages": [m1, m1]}), [m1])

    def test_merge_latest_never_resurrects_system(self):
        """盘上的旧人设/阶段块是历史快照，不能补回本轮视图。"""
        run = [{"role": "system", "content": "新人设"},
               {"role": "system", "kind": "flow-context", "content": "当前阶段：nc.deliver"},
               {"role": "user", "content": "任务"}]
        latest = {"messages": [
            {"role": "system", "content": "旧人设"},
            {"role": "system", "kind": "flow-context", "content": "当前阶段：nc.register"},
            {"role": "user", "content": "任务"},
            {"role": "user", "content": "插话"}]}
        out = rp._merge_latest(run, latest)
        self.assertEqual([m["content"] for m in out if m["role"] == "system"],
                         ["新人设", "当前阶段：nc.deliver"])
        self.assertEqual(out[-1]["content"], "插话")

    def test_evidence_skips_empty_text_but_keeps_calls(self):
        rec = {"role": "developer", "ticket": "T", "project": "P", "id": "s",
               "messages": [
                   {"role": "user", "content": "  "},
                   {"role": "user", "content": "真任务"},
                   {"role": "assistant", "content": "", "tool_calls": [
                       {"id": "c1", "function": {"name": "x", "arguments": ""}}]},
                   {"role": "assistant", "content": "结论"},
                   {"role": "assistant", "content": ""},
                   {"role": "tool", "content": ""},
                   {"role": "tool", "content": "回执"},
               ]}
        out = rp._evidence_text(rec, "n")[0]
        self.assertIn("call `x`", out["text"])
        self.assertIn("- task: 真任务", out["text"])
        self.assertIn("- result: 结论", out["text"])
        self.assertIn("  - result: 回执", out["text"])

    def test_reuse_rank_and_bad_order_values(self):
        self.assertEqual(rp._reuse_rank({"status": "weird"}), 2)
        self.assertEqual(rp._reuse_order({"id": "s", "created": "x",
                                          "updated": "y", "status": "weird"})[0], 2)
        self.assertEqual(rp.reuse_target({"ticket": "", "role": "r",
                                          "records": []})["item"], None)

    def test_flow_not_terminal_with_unknown_stage_alert(self):
        out = rp.flow_plan({"rec": {"id": "s", "meta": {
            "machine": {"terminals": ["end"]}, "stage": "mid",
            "stage_alert": {"code": "unknown_stage"}}},
            "review": {"verdict": "pass"}})
        self.assertEqual([e["kind"] for e in out["effects"]], ["write"])

    def test_flow_repush_with_unknown_stage_goes_idle(self):
        """回催但阶段非法：不派发，必须复位 idle，不能留 queued 等下一轮。"""
        out = rp.flow_plan({"rec": {"id": "s", "status": "idle", "kind": "pm",
                                   "messages": [{"role": "assistant", "content": "done"}],
                                   "meta": {"stage": "mid",
                                            "stage_alert": {"code": "unknown_stage"}}},
                            "review": {"verdict": "repush", "retries": 1},
                            "repush_text": "补缺口", "now": "n"})
        self.assertEqual([e["kind"] for e in out["effects"]], ["write"])
        self.assertEqual(out["rec"]["status"], "idle")
        self.assertEqual(out["rec"]["messages"][-1]["kind"], "note")

    def test_flow_pass_stalls_without_progress(self):
        rec = {"id": "s", "summary": "same", "meta": {
            "stage": "mid", "machine": {"terminals": ["end"]},
            "checklist": {"checked": ["m1"]}}}
        p = {"review": {"verdict": "pass"}, "idle_rounds": 2,
             "stalled_text": "停 {runs}/{same}", "now": "n"}
        first = rp.flow_plan(dict(p, rec=rec))
        self.assertEqual([e["kind"] for e in first["effects"]], ["write", "dispatch"])
        second = rp.flow_plan(dict(p, rec=first["rec"]))
        self.assertEqual([e["kind"] for e in second["effects"]], ["write"])
        self.assertEqual(second["rec"]["meta"]["auto"]["same"], 2)
        self.assertEqual(second["rec"]["meta"]["stalled"]["stage"], "mid")
        self.assertEqual(second["rec"]["messages"][-1]["kind"], "note")
        # 无进展不是“停住等人工裁决”：转 blocked 并带原因，交 PM 按 reason 接手
        self.assertEqual(second["rec"]["meta"]["role_state"], "blocked")
        self.assertEqual(second["rec"]["meta"]["blocked"]["reason"], "stage_stalled")
        self.assertEqual(second["rec"]["meta"]["blocked"]["stage"], "mid")
        # 自动轨到头必须回 idle，否则会话留在 queued 等一个永远不会来的调度
        self.assertEqual(second["rec"]["status"], "idle")

    def test_flow_pass_progress_not_stalled(self):
        # 阶段不动、清单未勾但有真实动作证据（写盘/命令）也算进展：
        # 不拿"同一阶段跑了几轮"当上限催工，空转轮才熔断。
        rec = {"id": "s", "meta": {"stage": "mid",
                                   "machine": {"terminals": ["end"]}}}
        p = {"review": {"verdict": "pass"}, "idle_rounds": 2, "now": "n"}
        first = rp.flow_plan(dict(p, rec=rec))
        self.assertEqual([e["kind"] for e in first["effects"]], ["write", "dispatch"])
        first["rec"]["meta"]["stage_artifacts"] = ["a"]   # 本轮真实落了盘
        second = rp.flow_plan(dict(p, rec=first["rec"]))
        self.assertEqual([e["kind"] for e in second["effects"]], ["write", "dispatch"])
        self.assertNotIn("stalled", second["rec"]["meta"])
        self.assertNotIn("blocked", second["rec"]["meta"])

    def test_flow_no_stage_cap_babysitting(self):
        # 撤掉 stage_cap：同一阶段跑多少轮不再被秒表掐断，只有无进展才熔断。
        rec = {"id": "s", "meta": {"stage": "mid",
                                   "machine": {"terminals": ["end"]}}}
        p = {"review": {"verdict": "pass"}, "idle_rounds": 0, "now": "n"}
        out = rp.flow_plan(dict(p, rec=rec))
        self.assertEqual([e["kind"] for e in out["effects"]], ["write", "dispatch"])

    def test_stalled_text_fallbacks(self):
        self.assertEqual(rp._stalled_text({}, {"runs": 1, "same": 1}), "")
        self.assertEqual(rp._stalled_text({"stalled_text": "{bad}"},
                                          {"runs": 1, "same": 1}), "{bad}")

    def test_flow(self):
        self.assertEqual(rp.flow_plan({"rec": {}})["effects"], [])
        wait = rp.flow_plan({"rec": {"id": "s", "messages": [
            {"role": "assistant", "content": "?"}]}, "review": {"verdict": "repush"}})
        self.assertEqual(wait["verdict"], "waiting")
        out = rp.flow_plan({"rec": {"id": "s", "messages": [{"role": "user"}],
                                   "meta": {"stage": "mid"}},
                            "review": {"verdict": "repush", "retries": 2},
                            "repush_text": "r", "now": "n"})
        self.assertEqual([e["kind"] for e in out["effects"]], ["write", "dispatch"])
        out = rp.flow_plan({"rec": {"id": "s", "meta": {"machine": {"terminals": ["end"]},
                                                          "stage": "mid"}},
                            "review": {"verdict": "pass"}})
        self.assertEqual([e["kind"] for e in out["effects"]], ["write", "dispatch"])
        out = rp.flow_plan({"rec": {"id": "s", "meta": {"machine": {"terminals": ["end"]},
                                                          "stage": "end",
                                                          "retrospected": True}},
                            "review": {"verdict": "pass"}})
        self.assertEqual(len(out["effects"]), 1)
        out = rp.flow_plan({"rec": {"id": "s"}, "review": {"verdict": "pass"},
                            "retrospect_enabled": True, "retrospect_text": "r",
                            "now": "n"})
        self.assertTrue(out["rec"]["meta"]["retrospected"])
        self.assertEqual(len(out["effects"]), 2)
        out = rp.flow_plan({"rec": {"id": "s"}, "review": {"verdict": "exhausted"},
                            "ticket": "t", "exhausted_text": "e"})
        self.assertEqual(out["effects"][-1]["kind"], "demand")


if __name__ == "__main__":
    unittest.main()


class WireLoadTest(unittest.TestCase):
    class Api:
        def __init__(self, text="", fail=False):
            self.text = text
            self.fail = fail

        def call(self, name, payload=None, caller=None):
            import json
            if name == "store.read_text":
                if self.fail:
                    raise RuntimeError("disk down")
                return {"value": self.text}
            if name == "codec.json_decode":
                try:
                    return {"ok": True, "value": json.loads((payload or {}).get("text") or "")}
                except Exception:  # noqa: BLE001
                    return {"ok": False, "value": None}
            raise AssertionError(name)

    def test_inline_pointer_and_broken_store(self):
        from ai_new.modules.agent.sessions import _route_wire_load
        ctx = type("C", (), {})()
        ctx.api = self.Api()
        self.assertEqual(_route_wire_load(ctx, {"wire": {"url": "u"}}), {"wire": {"url": "u"}})
        ctx.api.text = '{"id":"w1","wire":{"url":"u","request":"R"}}\n{"id":"w2","wire":{}}\n'
        w = {"url": "u", "id": "w1", "ref": "wire/s.jsonl"}
        self.assertEqual(_route_wire_load(ctx, {"wire": w})["wire"]["request"], "R")
        ctx.api.fail = True
        self.assertEqual(_route_wire_load(ctx, {"wire": w})["wire"], w)
        ctx.api.fail = False
        ctx.api.text = '{"id":"w2","wire":{"url":"x"}}'
        self.assertEqual(_route_wire_load(ctx, {"wire": w})["wire"], w)
        # 旁路原文有空行时跳过空行再匹配
        ctx.api.text = '\n{"id":"w1","wire":{"url":"u","request":"R"}}'
        self.assertEqual(_route_wire_load(ctx, {"wire": w})["wire"]["request"], "R")


class AutoSignatureTextTest(unittest.TestCase):
    """成文算进展、复读同文算停摆（2026-12-07 文本轮误杀修复）。

    摘要指纹经 codec 注入（纯函数不自带 hashlib）：这里按同一约定造 tail_sig。"""

    META = {"stage": "understand", "stage_actions": [], "stage_artifacts": [],
            "stage_commands": []}

    @staticmethod
    def _sig_of(rec):
        text = rp._tail_text(rec)
        digest = hashlib.md5(text.encode("utf-8")).hexdigest() if text else ""
        return rp._tail_sig(text, digest)

    def test_tail_text_ignores_summary_and_empty(self):
        self.assertEqual(rp._tail_text({}), "")
        self.assertEqual(rp._tail_text({"messages": [
            {"role": "assistant", "kind": "summary", "content": "\u6458A"}]}), "")
        self.assertEqual(rp._tail_text({"messages": [
            {"role": "user", "content": "u"}, {"role": "assistant", "content": "w"}]}), "w")
        self.assertEqual(rp._tail_sig("", "abc12345"), "t:0")

    def test_text_progress_changes_signature(self):
        a = rp._auto_signature(self.META, "understand", self._sig_of({"messages": [
            {"role": "assistant", "content": "\u53d6\u8bc1\u5b8c\u6210\uff0c\u5f00\u59cb\u6210\u6587"}]}))
        b = rp._auto_signature(self.META, "understand", self._sig_of({"messages": [
            {"role": "assistant", "content": "\u62a5\u544a\u7b2c\u4e00\u6bb5\u843d\u7b14\uff0c\u5185\u5bb9\u4e0d\u540c"}]}))
        self.assertNotEqual(a, b)

    def test_repeat_text_is_stall(self):
        rec = {"messages": [{"role": "assistant", "content": "\u540c\u4e00\u6bb5\u8bdd"}]}
        self.assertEqual(rp._auto_signature(self.META, "understand", self._sig_of(rec)),
                         rp._auto_signature(self.META, "understand", self._sig_of(rec)))

    def test_summary_rewrite_not_progress(self):
        s1 = {"messages": [{"role": "assistant", "kind": "summary", "content": "\u6458A"}]}
        s2 = {"messages": [{"role": "assistant", "kind": "summary", "content": "\u6458B"}]}
        self.assertEqual(rp._auto_signature(self.META, "understand", self._sig_of(s1)),
                         rp._auto_signature(self.META, "understand", self._sig_of(s2)))

    def test_auto_step_text_round_not_stalled(self):
        a1 = rp._auto_step({}, "understand", self._sig_of({"messages": [
            {"role": "assistant", "content": "\u7b2c\u4e00\u8f6e\u6210\u6587"}]}))
        a2 = rp._auto_step({"auto": a1}, "understand", self._sig_of({"messages": [
            {"role": "assistant", "content": "\u7b2c\u4e8c\u8f6e\u6210\u6587\uff0c\u5185\u5bb9\u4e0d\u540c"}]}))
        self.assertEqual(a2["same"], 1)  # 成文轮算进展，不累计停摆
        a3 = rp._auto_step({"auto": a2}, "understand", self._sig_of({"messages": [
            {"role": "assistant", "content": "\u7b2c\u4e8c\u8f6e\u6210\u6587\uff0c\u5185\u5bb9\u4e0d\u540c"}]}))
        self.assertEqual(a3["same"], 2)  # 复读同文才累计停摆


class FinishUsageTest(unittest.TestCase):
    """用量账本随 react 结果落盘（2026-12-07 token 用量账本）。"""

    def test_finish_persists_usage(self):
        rec = rp.finish({
            "rec": {"id": "s1", "messages": []},
            "out": {"messages": [], "steps": 1,
                    "usage": {"prompt_tokens": 100, "completion_tokens": 5,
                              "total_tokens": 105, "cache_hit_tokens": 60,
                              "cache_miss_tokens": 40, "calls": 2}},
            "now": "n", "result_chars": 50})
        self.assertEqual(rec["meta"]["usage"]["prompt_tokens"], 100)
        self.assertEqual(rec["meta"]["usage"]["calls"], 2)

    def test_finish_without_usage_keeps_prior(self):
        rec = rp.finish({
            "rec": {"id": "s1", "messages": [], "meta": {"usage": {"calls": 3}}},
            "out": {"messages": [], "steps": 1},
            "now": "n", "result_chars": 50})
        self.assertEqual(rec["meta"]["usage"]["calls"], 3)


class WaitingRolesNoStallTest(unittest.TestCase):
    """跟踪等待不计停摆（2026-12-07 无进展误杀第三处）。"""

    def _rec(self):
        return {"id": "pm-1", "meta": {"stage": "req.execute",
                                       "machine": {"terminals": ["req.close"]}}}

    def _p(self, roles):
        return {"review": {"verdict": "pass"}, "idle_rounds": 2, "now": "n",
                "roles": roles}

    def test_waiting_on_working_role_not_stalled(self):
        # 派生角色还在途：PM 连续轮询是等人交付，不是空转，不熔断
        roles = [{"session": "role-9", "role": "developer", "status": "working"}]
        p = self._p(roles)
        first = rp.flow_plan(dict(p, rec=self._rec()))
        second = rp.flow_plan(dict(p, rec=first["rec"]))
        self.assertEqual([e["kind"] for e in second["effects"]], ["write", "dispatch"])
        self.assertNotIn("blocked", second["rec"]["meta"])

    def test_stall_fires_when_roles_terminal(self):
        # 角色终态后仍无动作：正常计停摆，转 blocked 带原因
        roles = [{"session": "role-9", "role": "developer", "status": "blocked"}]
        p = self._p(roles)
        first = rp.flow_plan(dict(p, rec=self._rec()))
        second = rp.flow_plan(dict(p, rec=first["rec"]))
        self.assertEqual(second["rec"]["meta"]["role_state"], "blocked")
        self.assertEqual(second["rec"]["meta"]["blocked"]["reason"], "stage_stalled")

    def test_self_role_row_does_not_count(self):
        # 自己的行不算在途等待：否则角色永远豁免、熔断器形同虚设
        roles = [{"session": "pm-1", "role": "pm", "status": "working"}]
        p = self._p(roles)
        first = rp.flow_plan(dict(p, rec=self._rec()))
        second = rp.flow_plan(dict(p, rec=first["rec"]))
        self.assertEqual(second["rec"]["meta"]["role_state"], "blocked")


class BindSyncTest(unittest.TestCase):
    """挂接/复用同步绑定（T-20261207-0002）：项目归属只信工单，副本随写入归一。"""

    def test_noop_without_authority_or_same_project(self):
        rec = {"id": "S-1", "project": "ai-agent", "meta": {"role_state": "working"}}
        out = rp.bind_sync({"rec": rec, "project": ""})
        self.assertFalse(out["changed"])
        self.assertEqual(out["rec"]["project"], "ai-agent")
        self.assertNotIn("bind_fix", out["rec"]["meta"])
        out = rp.bind_sync({"rec": rec, "project": "ai-agent"})
        self.assertFalse(out["changed"])
        self.assertEqual(out["rec"], rec)

    def test_syncs_project_and_keeps_bind_fix_evidence(self):
        rec = {"id": "S-1", "project": "ai-agent",
               "meta": {"role_state": "working", "stage": "implement"}}
        out = rp.bind_sync({"rec": rec, "project": "agent-self", "now": "T"})
        self.assertTrue(out["changed"])
        self.assertEqual(out["from"], "ai-agent")
        self.assertEqual(out["to"], "agent-self")
        self.assertEqual(out["rec"]["project"], "agent-self")
        self.assertEqual(out["rec"]["meta"]["bind_fix"],
                         {"from": "ai-agent", "to": "agent-self", "at": "T"})
        self.assertEqual(out["rec"]["meta"]["stage"], "implement")
        self.assertEqual(rec["project"], "ai-agent", "入参不动，输出新形状")
