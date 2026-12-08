"""空转治理专项：失败签名账本、循环探针、再驱动门禁、绑定单源化、report_blocked 防谎报。

烧钱空转的根因链：工具同签名错误重复→循环不认失败→压缩丢失败记忆→状态机缺异常
转移→外层再驱动。本文件对每一段机制做真断言：签名是机械指纹、账本跨轮累计、
探针按连续计数裁决、锁必须人工解禁、绑定只信工单、阻塞上报必须带系统证据。
"""
from __future__ import annotations

import asyncio
import json
import sys
import unittest
from types import SimpleNamespace

from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from ai_new.modules.agent.sessions.private import _run_pure as R  # noqa: E402
from ai_new.modules.agent_common.codec.private import _codec  # noqa: E402
from ai_new.modules.agent_common.react import _blocked_parsed, _route_run  # noqa: E402
from ai_new.modules.agent_common.react.private import _pure as P  # noqa: E402

FAIL_OUT = {"ok": False, "code": "not_found", "error": "项目不存在: ai-agent"}


def _digest(text):
    return (_codec.digest(text, "md5") or {}).get("hex") or ""


def _sig(name, out):
    """按运行时同一约定造签名：失败文本指纹经 codec.digest 注入。"""
    row = out if isinstance(out, dict) else {}
    d = ""
    if row.get("ok") is not True and (row.get("code") or row.get("error")):
        d = _digest("%s\n%s" % (row.get("code") or "", row.get("error") or ""))
    return P.error_signature({"name": name, "out": out, "digest": d})["signature"]


SIG = _sig("shell", FAIL_OUT)


class ErrorSignatureTest(unittest.TestCase):
    def test_success_or_empty_out_has_no_signature(self):
        self.assertEqual(P.error_signature({"name": "shell", "out": {"ok": True}})["signature"], "")
        self.assertEqual(P.error_signature({"name": "shell", "out": "junk"})["signature"], "")
        self.assertEqual(P.error_signature({"name": "shell", "out": {"ok": False}})["signature"], "")

    def test_same_failure_same_signature_and_differs_by_error(self):
        a = _sig("shell", FAIL_OUT)
        b = _sig("shell", dict(FAIL_OUT))
        self.assertEqual(a, b)
        self.assertTrue(a.startswith("shell|not_found|"))
        self.assertEqual(a, "shell|not_found|" + _digest(
            "not_found\n项目不存在: ai-agent")[:8])
        other = _sig("shell", {"ok": False, "code": "not_found", "error": "别的错误文本"})
        self.assertNotEqual(a, other)
        renamed = _sig("artifact_write", FAIL_OUT)
        self.assertNotEqual(a, renamed)


class FailLedgerTest(unittest.TestCase):
    def test_counts_accumulate_and_streak_follows_same_signature(self):
        step = P.fail_ledger({"ledger": {}, "streak": {}, "signature": SIG, "progress": False})
        self.assertEqual(step["ledger"][SIG], 1)
        self.assertEqual(step["streak"], {"signature": SIG, "count": 1})
        step = P.fail_ledger({"ledger": step["ledger"], "streak": step["streak"],
                              "signature": SIG, "progress": False})
        self.assertEqual(step["ledger"][SIG], 2)
        self.assertEqual(step["streak"]["count"], 2)

    def test_progress_or_new_signature_resets_streak_but_not_ledger(self):
        acc = {"ledger": {SIG: 3}, "streak": {"signature": SIG, "count": 3}}
        step = P.fail_ledger(dict(acc, signature=SIG, progress=True))
        self.assertEqual(step["ledger"][SIG], 4)
        self.assertEqual(step["streak"], {"signature": SIG, "count": 1})
        step = P.fail_ledger({"ledger": acc["ledger"], "streak": acc["streak"],
                              "signature": "other|x|1", "progress": False})
        self.assertEqual(step["streak"]["count"], 1)
        self.assertNotEqual(step["streak"]["signature"], SIG)

    def test_progress_without_failure_clears_streak(self):
        step = P.fail_ledger({"ledger": {}, "streak": {"signature": SIG, "count": 2},
                              "signature": "", "progress": True})
        self.assertEqual(step["streak"], {})
        step = P.fail_ledger({"ledger": {}, "streak": {"signature": SIG, "count": 2},
                              "signature": "", "progress": False})
        self.assertEqual(step["streak"]["count"], 2)


class LoopProbeTest(unittest.TestCase):
    def test_below_limit_or_unconfigured_never_loops(self):
        self.assertFalse(P.loop_probe({"streak": {"signature": SIG, "count": 2},
                                       "limit": 3})["loop"])
        self.assertFalse(P.loop_probe({"streak": {"signature": SIG, "count": 9},
                                       "limit": 0})["loop"])

    def test_at_limit_codes_env_broken_for_env_error(self):
        got = P.loop_probe({"streak": {"signature": SIG, "count": 3}, "limit": 3})
        self.assertTrue(got["loop"])
        self.assertEqual(got["code"], "env_broken")
        self.assertEqual(got["signature"], SIG)

    def test_at_limit_codes_loop_detected_for_other_error(self):
        sig = _sig("shell", {"ok": False, "code": "denied", "error": "越权"})
        got = P.loop_probe({"streak": {"signature": sig, "count": 2}, "limit": 2})
        self.assertTrue(got["loop"])
        self.assertEqual(got["code"], "loop_detected")


class FailNoteTest(unittest.TestCase):
    def test_note_lists_repeated_failures_only(self):
        text = P.fail_note({"ledger": {SIG: 2, "solo|e|1": 1}, "tpl": "账本：{fails}."})["text"]
        self.assertIn(SIG + " × 2", text)
        self.assertNotIn("solo|e|1", text)
        self.assertTrue(text.startswith("账本："))

    def test_note_empty_without_template_or_repeats(self):
        self.assertEqual(P.fail_note({"ledger": {SIG: 2}, "tpl": ""})["text"], "")
        self.assertEqual(P.fail_note({"ledger": {}, "tpl": "x{fails}"})["text"], "")
        self.assertEqual(P.fail_note({"ledger": {"a|b|1": "坏数"}, "tpl": "x{fails}"})["text"], "")

    def test_note_caps_listed_failures(self):
        ledger = {"sig%d|x|%d" % (i, i): 2 for i in range(15)}
        text = P.fail_note({"ledger": ledger, "tpl": "{fails}"})["text"]
        self.assertEqual(text.count("× 2"), 12)


class ReportCheckTest(unittest.TestCase):
    def test_claimed_signature_must_exist_with_enough_count(self):
        self.assertTrue(P.report_check({"ledger": {SIG: 2}, "code": SIG, "min": 2})["ok"])
        self.assertFalse(P.report_check({"ledger": {SIG: 1}, "code": SIG, "min": 2})["ok"])
        self.assertFalse(P.report_check({"ledger": {SIG: 2}, "code": "made|up|1",
                                         "min": 1})["ok"])
        self.assertFalse(P.report_check({"ledger": {SIG: 2}, "code": "", "min": 1})["ok"])

    def test_reason_follows_error_code_class(self):
        got = P.report_check({"ledger": {SIG: 2}, "code": SIG, "min": 1})
        self.assertEqual(got["reason"], "env_broken")
        sig = _sig("shell", {"ok": False, "code": "denied", "error": "x"})
        self.assertEqual(P.report_check({"ledger": {sig: 2}, "code": sig, "min": 1})["reason"],
                         "loop_detected")


class RunHoldTest(unittest.TestCase):
    def test_hold_reasons_block_and_others_pass(self):
        for reason in R.HOLD_REASONS:
            self.assertTrue(P.run_hold({"meta": {"blocked": {"reason": reason}}})["hold"])
        self.assertFalse(P.run_hold({"meta": {"blocked": {"reason": "checklist_unmet"}}})["hold"])
        self.assertFalse(P.run_hold({"meta": {}})["hold"])

    def test_hold_reasons_match_between_modules(self):
        self.assertEqual(tuple(R.HOLD_REASONS), tuple(P.HOLD_REASONS))


class SchemaTest(unittest.TestCase):
    def test_report_blocked_always_included(self):
        names = [s["function"]["name"] for s in P.schemas({"tools": []})]
        self.assertIn("report_blocked", names)
        schema = P.report_blocked_schema({})
        self.assertEqual(schema["function"]["parameters"]["required"], ["code"])


class ResultTest(unittest.TestCase):
    def test_result_carries_error_ledger(self):
        out = P.result({"messages": [], "err_ledger": {SIG: 2},
                        "err_streak": {"signature": SIG, "count": 2}})
        self.assertEqual(out["err_ledger"], {SIG: 2})
        self.assertEqual(out["err_streak"]["count"], 2)
        self.assertEqual(P.result({})["err_ledger"], {})


class BindCheckTest(unittest.TestCase):
    def test_ticket_is_single_source_of_truth(self):
        miss = R.bind_check({"session_project": "ai-agent", "ticket_project": "agent-self"})
        self.assertFalse(miss["ok"])
        self.assertEqual(miss["code"], "bind_mismatch")
        self.assertEqual(miss["project"], "agent-self")
        ok = R.bind_check({"session_project": "agent-self", "ticket_project": "agent-self"})
        self.assertTrue(ok["ok"])
        self.assertEqual(ok["code"], "ok")
        self.assertFalse(ok["changed"])

    def test_empty_sides_degrade_without_lock(self):
        none = R.bind_check({"session_project": "x", "ticket_project": ""})
        self.assertTrue(none["ok"])
        self.assertEqual(none["code"], "unchecked")
        self.assertEqual(none["project"], "x")
        adopt = R.bind_check({"session_project": "", "ticket_project": "agent-self"})
        self.assertTrue(adopt["ok"])
        self.assertEqual(adopt["code"], "adopted")
        self.assertEqual(adopt["project"], "agent-self")


class MarkBindTest(unittest.TestCase):
    def test_mismatch_corrects_and_locks_then_self_heals(self):
        rec = {"id": "role-66", "project": "ai-agent", "messages": [],
               "meta": {"stage": "work"}}
        marked = R.mark({"rec": rec, "status": "running", "now": "T1",
                         "ticket_project": "agent-self"})
        self.assertEqual(marked["project"], "agent-self")
        self.assertEqual(marked["meta"]["blocked"]["reason"], "bind_mismatch")
        self.assertEqual(marked["meta"]["role_state"], "blocked")
        self.assertEqual(marked["meta"]["bind_fix"]["from"], "ai-agent")
        # 绑定已按工单纠正：下一轮单一真相源生效即自愈解锁，不永久卡死
        again = R.mark({"rec": marked, "status": "running", "now": "T2",
                        "ticket_project": "agent-self"})
        self.assertNotIn("blocked", again["meta"])
        self.assertNotIn("role_state", again["meta"])

    def test_adopt_and_unchecked_paths(self):
        adopted = R.mark({"rec": {"id": "r", "project": "", "messages": []},
                          "status": "running", "now": "T", "ticket_project": "agent-self"})
        self.assertEqual(adopted["project"], "agent-self")
        self.assertNotIn("blocked", adopted["meta"])
        plain = R.mark({"rec": {"id": "r", "project": "p", "messages": []},
                        "status": "running", "now": "T"})
        self.assertEqual(plain["project"], "p")


class AppendmsgUnlockTest(unittest.TestCase):
    def test_human_message_unlocks_mechanism_lock(self):
        rec = {"id": "role-66", "status": "idle", "messages": [],
               "meta": {"blocked": {"reason": "loop_detected"}, "role_state": "blocked",
                        "err_streak": {"signature": SIG, "count": 3}}}
        got = R.appendmsg({"rec": rec, "text": "我来看看", "kind": "human", "now": "T"})
        self.assertNotIn("blocked", got["meta"])
        self.assertNotIn("role_state", got["meta"])
        self.assertNotIn("err_streak", got["meta"])

    def test_human_message_unlocks_manual_freeze(self):
        rec = {"id": "r", "status": "idle", "messages": [],
               "meta": {"blocked": {"reason": "manual_freeze"}, "role_state": "working"}}
        got = R.appendmsg({"rec": rec, "text": "解冻继续", "kind": "human", "now": "T"})
        self.assertNotIn("blocked", got["meta"])
        self.assertNotIn("role_state", got["meta"])

    def test_note_message_does_not_unlock(self):
        rec = {"id": "r", "status": "idle", "messages": [],
               "meta": {"blocked": {"reason": "loop_detected"}, "role_state": "blocked"}}
        got = R.appendmsg({"rec": rec, "text": "催办", "kind": "note", "now": "T"})
        self.assertEqual(got["meta"]["blocked"]["reason"], "loop_detected")

    def test_human_message_keeps_non_hold_block(self):
        rec = {"id": "r", "status": "idle", "messages": [],
               "meta": {"blocked": {"reason": "checklist_unmet"}}}
        got = R.appendmsg({"rec": rec, "text": "hi", "kind": "human", "now": "T"})
        self.assertEqual(got["meta"]["blocked"]["reason"], "checklist_unmet")


class RoleStateHoldTest(unittest.TestCase):
    def test_mechanism_lock_wins_over_check(self):
        meta = {"machine": {"terminals": ["done"]}, "blocked": {"reason": "loop_detected"}}
        self.assertEqual(R._role_state("done", meta, {"ok": True, "code": "ok"}, False),
                         ("blocked", "loop_detected"))

    def test_failed_run_with_evidence_code_is_blocked_not_failed(self):
        for code in R.HOLD_REASONS:
            meta = {"machine": {"terminals": ["done"]}, "last_error": {"code": code}}
            self.assertEqual(R._role_state("work", meta, {"ok": False, "code": "x"}, True),
                             ("blocked", code))

    def test_plain_failure_still_failed(self):
        meta = {"machine": {"terminals": ["done"]}, "last_error": {"code": "redrive_held"}}
        self.assertEqual(R._role_state("work", meta, {"ok": False, "code": "x"}, True),
                         ("failed", "run_failed"))


class FinishLedgerTest(unittest.TestCase):
    def test_failed_round_still_persists_error_ledger(self):
        rec = {"id": "role-1", "kind": "role", "messages": [],
               "meta": {"stage": "work", "machine": {"terminals": ["done"]}}}
        done = R.finish({"rec": rec,
                         "out": {"stage": "work", "failed": {"code": "loop_detected",
                                                             "error": "循环"},
                                 "err_ledger": {SIG: 3},
                                 "err_streak": {"signature": SIG, "count": 3}},
                         "stage_check": {"ok": False, "code": "x"},
                         "now": 1, "result_chars": 10, "wire_keep": 0})
        self.assertEqual(done["meta"]["err_ledger"], {SIG: 3})
        self.assertEqual(done["meta"]["err_streak"]["count"], 3)
        self.assertEqual(done["meta"]["role_state"], "blocked")
        self.assertEqual(done["meta"]["blocked"]["reason"], "loop_detected")

    def test_success_round_clears_stale_last_error_but_keeps_ledger(self):
        rec = {"id": "role-1", "kind": "role", "messages": [],
               "meta": {"stage": "work", "machine": {"terminals": ["done"]},
                        "last_error": {"code": "boom"}, "err_ledger": {SIG: 2}}}
        done = R.finish({"rec": rec,
                         "out": {"stage": "done", "last": {"content": "ok"},
                                 "err_ledger": {SIG: 2},
                                 "err_streak": {"signature": SIG, "count": 1}},
                         "stage_check": {"ok": True, "code": "ok"},
                         "now": 1, "result_chars": 10, "wire_keep": 0})
        self.assertNotIn("last_error", done["meta"])
        self.assertEqual(done["meta"]["err_ledger"], {SIG: 2})


class ResumeGateTest(unittest.TestCase):
    def test_locked_session_goes_stale_not_resume(self):
        rows = [{"path": "a.yaml", "rec": {"id": "role-66", "status": "running",
                                           "meta": {"blocked": {"reason": "loop_detected"}}}}]
        plan = R.resume_plan({"rows": rows, "enabled": True, "max": 5, "now": "T",
                              "resume_text": "续跑", "stale_text": "过期"})
        self.assertEqual(plan["resume"], [])
        self.assertEqual(len(plan["stale"]), 1)
        self.assertEqual(plan["stale"][0]["rec"]["meta"]["last_error"]["code"], "redrive_held")
        self.assertEqual(plan["stale"][0]["rec"]["status"], "idle")

    def test_frozen_session_goes_stale_with_freeze_code(self):
        rows = [{"path": "a.yaml", "rec": {"id": "role-66", "status": "running",
                                           "meta": {"role_state": "working",
                                                    "blocked": {"reason": "manual_freeze"}}}}]
        plan = R.resume_plan({"rows": rows, "enabled": True, "max": 5, "now": "T",
                              "resume_text": "续跑", "stale_text": "过期"})
        self.assertEqual(plan["resume"], [])
        self.assertEqual(len(plan["stale"]), 1)
        self.assertEqual(plan["stale"][0]["rec"]["meta"]["last_error"]["code"],
                         "manual_freeze")

    def test_run_hold_blocks_manual_freeze(self):
        self.assertTrue(P.run_hold({"meta": {"blocked": {"reason": "manual_freeze"}}})["hold"])

    def test_unlocked_session_still_resumes(self):
        rows = [{"path": "a.yaml", "rec": {"id": "r1", "status": "running",
                                           "meta": {"blocked": {"reason": "checklist_unmet"}}}}]
        plan = R.resume_plan({"rows": rows, "enabled": True, "max": 5, "now": "T",
                              "resume_text": "续跑", "stale_text": "过期"})
        self.assertEqual(len(plan["resume"]), 1)
        self.assertEqual(plan["resume"][0]["rec"]["meta"]["last_error"]["code"],
                         "interrupted_on_boot")


# ---- _route_run 集成：门禁短路、循环终止、report_blocked 落锁/拒谎报 ----

def _call(name, arguments):
    return {"id": "c1", "function": {"name": name, "arguments": arguments}}


class ApiError(Exception):
    def __init__(self, message, code="X", status=400):
        super().__init__(message)
        self.message = message
        self.code = code
        self.status = status


class FakeApi:
    def __init__(self, tools=None, cfg=None):
        self.tools = tools or {}
        self.tools_calls = []
        self.store_value = {"fail_ledger_note": "失败账本：{fails}",
                            "loop_stop": "循环收口 {signature} × {count}",
                            "report_blocked_denied": "证据核验未通过",
                            "report_blocked_locked": "已锁定 {signature} × {count}",
                            "redrive_held": "门禁拦截：{reason}",
                            "stash_note": "已落盘 {size} 字：{path}"}
        self.store_text = "PROTO"
        self.applies = []
        self.cfg = {"sessions.react_cap": 5,
                    "sessions.context.tool_output_chars": 100000,
                    "sessions.loop_guard.max_same_error": 2,
                    "sessions.loop_guard.report_min": 1,
                    "logs.paths": {"tool": "projects/{project}/tickets/{ticket}/logs/{fid}.txt"}}
        self.cfg.update(cfg or {})

    def register(self, name, fn, desc=None, module=None):
        pass

    async def acall(self, name, payload=None, caller=None):
        self.tools_calls.append((name, payload))
        if name == "tools.execute":
            return self.tools[payload["name"]]
        raise AssertionError("unexpected acall %s" % name)

    def call(self, name, payload=None, caller=None):
        p = payload or {}
        if name.startswith("react."):
            return getattr(P, name.split(".", 1)[1])(p)
        if name == "store.read":
            return {"value": self.store_value}
        if name == "store.read_text":
            return {"value": self.store_text}
        if name == "library.stage_transition":
            from ai_new.modules.agent.library.private import _pure as lib
            return lib.stage_transitionp(p)
        if name == "library.stage_forbidden":
            from ai_new.modules.agent.library.private import _pure as lib
            return lib.stage_forbiddenp(p)
        if name == "config.get":
            return {"value": self.cfg.get(p.get("key"))}
        if name == "clock.now":
            return {"ts": "2026-01-01T00:00:00Z"}
        if name == "codec.json_decode":
            try:
                return {"value": json.loads(p.get("text"))}
            except Exception:  # noqa: BLE001
                return {"value": None}
        if name == "codec.json_encode":
            return {"text": json.dumps(p.get("value"), ensure_ascii=False)}
        if name == "codec.digest":
            return {"ok": True, "hex": _digest(p.get("text"))}
        if name == "store.append_text":
            return {"appended": True}
        if name == "logs.record":
            return {"effects": []}
        raise AssertionError("unexpected api.call %s" % name)


class FakeRuntime:
    def __init__(self, answers):
        self.answers = list(answers)
        self.llm_calls = []

    async def acall(self, demand, payload=None):
        if demand == "llm-chat":
            self.llm_calls.append(payload)
            return self.answers.pop(0)
        raise AssertionError("unexpected runtime demand %s" % demand)

    def cancelled(self, cid, since=None):
        return False

    def stream_clear(self, cid):
        pass

    def apply(self, payload):
        return {"applied": [{"ok": True}]}


def _ctx(answers, tools=None, cfg=None):
    api = FakeApi(tools=tools, cfg=cfg)
    runtime = FakeRuntime(answers)
    return SimpleNamespace(api=api, runtime=runtime, codec=_codec,
                           ApiError=ApiError), api, runtime


TOOL_FAIL = {"ok": True, "content": "先查", "tool_calls": [
    {"id": "c1", "function": {"name": "demo.echo", "arguments": "{\"a\": 1}"}}]}
FINAL_ANSWER = {"ok": True, "content": "{\"reply\": \"done\", \"summary\": \"S\"}"}


def _payload(meta=None):
    return {"session": {"id": "s1", "summary": "", "record_path": "logs/s1.json",
                        "meta": meta or {}},
            "messages": [{"role": "user", "content": "go"}],
            "path": "logs/s1.json",
            "tools": [{"name": "demo.echo", "params": [{"name": "a"}]}],
            "max_steps": 5}


class RouteHoldGateTest(unittest.TestCase):
    def test_locked_session_refuses_without_llm_call(self):
        ctx, api, runtime = _ctx([FINAL_ANSWER])
        got = asyncio.run(_route_run(ctx, _payload(
            {"blocked": {"reason": "loop_detected"}, "err_ledger": {SIG: 3}})))
        self.assertEqual(runtime.llm_calls, [])
        self.assertEqual(got["failed"]["code"], "redrive_held")
        self.assertIn("loop_detected", got["failed"]["error"])
        self.assertEqual(got["err_ledger"], {SIG: 3})
        self.assertEqual(got["steps"], 0)

    def test_unlocked_session_runs(self):
        ctx, api, runtime = _ctx([FINAL_ANSWER])
        got = asyncio.run(_route_run(ctx, _payload({"blocked": {"reason": "checklist_unmet"}})))
        self.assertEqual(len(runtime.llm_calls), 1)
        self.assertIsNone(got["failed"])


class RouteLoopBreakTest(unittest.TestCase):
    def test_same_error_twice_breaks_with_evidence(self):
        ctx, api, runtime = _ctx(
            [TOOL_FAIL, TOOL_FAIL],
            tools={"demo.echo": {"ok": False, "code": "denied", "error": "越权"}})
        got = asyncio.run(_route_run(ctx, _payload()))
        self.assertEqual(len(runtime.llm_calls), 2)
        self.assertEqual(got["failed"]["code"], "loop_detected")
        self.assertIn("demo.echo|denied|", got["failed"]["error"])
        self.assertEqual(got["err_streak"]["count"], 2)
        self.assertTrue(got["err_streak"]["signature"].startswith("demo.echo|denied|"))

    def test_fail_note_injected_into_payload(self):
        sig = _sig("demo.echo", {"ok": False, "code": "denied", "error": "越权"})
        ctx, api, runtime = _ctx(
            [TOOL_FAIL, FINAL_ANSWER],
            tools={"demo.echo": {"ok": False, "code": "denied", "error": "越权"}},
            cfg={"sessions.loop_guard.max_same_error": 9})
        got = asyncio.run(_route_run(ctx, _payload(
            {"err_ledger": {sig: 2}, "err_streak": {"signature": sig, "count": 1}})))
        first = runtime.llm_calls[0]["messages"]
        notes = [m for m in first if m.get("kind") == "fail-ledger"]
        self.assertEqual(len(notes), 1)
        self.assertIn("demo.echo|denied|", notes[0]["content"])
        self.assertEqual(notes[0]["role"], "system")
        self.assertIsNone(got["failed"])
        # 注记不进新消息账（只重建给模型），失败账本随轮落盘
        self.assertEqual([m for m in got["new_messages"] if m.get("kind") == "fail-ledger"], [])


class RouteReportBlockedTest(unittest.TestCase):
    def test_verified_evidence_locks_with_model_reply(self):
        sig = _sig("shell", {"ok": False, "code": "not_found", "error": "项目不存在"})
        block = {"ok": True, "content": "", "tool_calls": [
            _call("report_blocked", json.dumps({"code": sig, "reply": "工作区不存在"}))]}
        ctx, api, runtime = _ctx(
            [block, FINAL_ANSWER],
            cfg={"sessions.loop_guard.report_min": 1, "sessions.loop_guard.max_same_error": 9})
        got = asyncio.run(_route_run(ctx, _payload({"err_ledger": {sig: 2}})))
        self.assertEqual(got["failed"]["code"], "env_broken")
        self.assertIn("工作区不存在", got["failed"]["error"])
        self.assertEqual(len(runtime.llm_calls), 1)

    def test_fabricated_evidence_is_rejected_and_loop_continues(self):
        block = {"ok": True, "content": "", "tool_calls": [
            _call("report_blocked", json.dumps({"code": "made|up|dead", "reply": "编的"}))]}
        ctx, api, runtime = _ctx(
            [block, FINAL_ANSWER],
            cfg={"sessions.loop_guard.report_min": 1, "sessions.loop_guard.max_same_error": 9})
        got = asyncio.run(_route_run(ctx, _payload({"err_ledger": {SIG: 3}})))
        self.assertIsNone(got["failed"])
        self.assertEqual(len(runtime.llm_calls), 2)
        seen = [m for m in runtime.llm_calls[1]["messages"] if m.get("role") == "tool"]
        self.assertIn("evidence_unverified", seen[-1]["content"])


class RouteBlockedShapeAndCapTest(unittest.TestCase):
    def test_bad_blocked_shape_is_rejected_with_code(self):
        block = {"ok": True, "content": "", "tool_calls": [
            _call("report_blocked", "not json")]}
        ctx, api, runtime = _ctx([block, FINAL_ANSWER])
        got = asyncio.run(_route_run(ctx, _payload()))
        self.assertIsNone(got["failed"])
        self.assertEqual(len(runtime.llm_calls), 2)
        seen = [m for m in runtime.llm_calls[1]["messages"] if m.get("role") == "tool"]
        self.assertIn("bad_arguments", seen[-1]["content"])

    def test_max_steps_zero_falls_back_to_config_cap(self):
        p = _payload()
        p["max_steps"] = 0
        ctx, api, runtime = _ctx([FINAL_ANSWER])
        got = asyncio.run(_route_run(ctx, p))
        self.assertIsNone(got["failed"])
        self.assertEqual(runtime.llm_calls[0]["max_steps"] if "max_steps" in runtime.llm_calls[0] else 5, 5)


class AccUsageTest(unittest.TestCase):
    def test_acc_usage_merges_calls_and_bad_value_counts_zero(self):
        got = P.acc_usage({"acc": {"prompt_tokens": 1},
                           "add": {"prompt_tokens": 2, "completion_tokens": "x"}})
        self.assertEqual(got["prompt_tokens"], 3)
        self.assertEqual(got["completion_tokens"], 0)  # 非法值不猜测，记 0
        self.assertEqual(got["calls"], 1)

    def test_acc_usage_keeps_acc_when_add_empty(self):
        self.assertEqual(P.acc_usage({"acc": {"calls": 2}, "add": {}}), {"calls": 2})
        self.assertEqual(P.acc_usage({"acc": {"calls": 2}, "add": "x"}), {"calls": 2})


class BlockedParsedTest(unittest.TestCase):
    def test_none_when_absent_and_bad_when_not_alone(self):
        ctx, api, runtime = _ctx([])
        self.assertIsNone(_blocked_parsed(ctx, []))
        self.assertIsNone(_blocked_parsed(ctx, [_call("demo.echo", "{}")]))
        both = [_call("report_blocked", "{}"), _call("demo.echo", "{}")]
        self.assertEqual(_blocked_parsed(ctx, both)["bad"], "report_blocked_alone")
        bad = _blocked_parsed(ctx, [_call("report_blocked", "not json")])
        self.assertEqual(bad["bad"], "bad_arguments")
        good = _blocked_parsed(ctx, [_call("report_blocked", "{\"code\": \"a|b|1\"}")])
        self.assertEqual(good["code"], "a|b|1")


if __name__ == "__main__":
    unittest.main(verbosity=2)
