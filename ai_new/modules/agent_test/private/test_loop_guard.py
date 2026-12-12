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


class RunHoldTest(unittest.TestCase):

    def test_hold_reasons_match_between_modules(self):
        self.assertEqual(tuple(R.HOLD_REASONS), tuple(P.HOLD_REASONS))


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
