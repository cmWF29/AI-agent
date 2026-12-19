"""Test ReAct route setup, tiered tool writes, checkpoints and the complete model and tool execution loop."""
import asyncio
import json
import unittest
from types import SimpleNamespace

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from ai_new.modules.agent_common.codec.private import _codec
from ai_new.modules.agent_common.react import (_archive_wire, _cfg_int, _cfg_list,
                                             _checkpoint, _ensure_stage_baseline, _fold_turn,
                                             _git_branch, _git_run, _git_snapshot, _msg_tpl, _rel_path,
                                             _route_run, _stage_workspace_evidence,
                                             _stash_tool_output, setup)
from ai_new.modules.agent_common.react.private import _pure


class ApiError(Exception):
    def __init__(self, message, code="X", status=400):
        super().__init__(message)
        self.message = message
        self.code = code
        self.status = status


class FakeApi:
    def __init__(self, tools=None, store_value=None, applied=None, cfg=None):
        self.tools = tools or {}
        self.tools_calls = []
        self.store_value = {"stash_note": "已落盘 {size} 字：{path}"} if store_value is None else store_value
        self.store_text = "PROTO"
        self.record_effects = []
        self.logs_calls = []
        self.wire_lines = []
        self.wire_fail = False
        self.registered = []
        self.clock_broken = False
        self.cfg = {"sessions.react_cap": 2,
                    "sessions.context.tool_output_chars": 100,
                    "logs.paths": {"tool": "projects/{project}/tickets/{ticket}/logs/{fid}.txt"}}
        self.cfg.update(cfg or {})

    def register(self, name, fn, desc=None, module=None):
        self.registered.append(name)

    async def acall(self, name, payload=None, caller=None):
        self.tools_calls.append((name, payload))
        if name == "tools.execute":
            return self.tools[payload["name"]]
        raise AssertionError("unexpected acall %s" % name)

    def call(self, name, payload=None, caller=None):
        p = payload or {}
        if name.startswith("react."):
            return getattr(_pure, name.split(".", 1)[1])(p)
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
            if self.clock_broken:
                raise RuntimeError("clock down")
            return {"ts": "2026-01-01T00:00:00Z"}
        if name == "codec.json_decode":
            try:
                return {"value": json.loads(p.get("text"))}
            except Exception:  # noqa: BLE001
                return {"value": None}
        if name == "codec.json_encode":
            return {"text": json.dumps(p.get("value"), ensure_ascii=False)}
        if name == "codec.digest":
            return {"ok": True, "hex": _codec.digest(p.get("text"), "md5")["hex"]}
        if name == "store.append_text":
            if self.wire_fail:
                raise RuntimeError("disk down")
            self.wire_lines.append(p)
            return {"appended": True}
        if name == "logs.record":
            self.logs_calls.append(p)
            return {"effects": self.record_effects}
        raise AssertionError("unexpected api.call %s" % name)


class FakeRuntime:
    def __init__(self, answers, demands=None, applied=None):
        self.answers = list(answers)
        self.demands = list(demands or [])
        self.applied = [{"ok": True}] if applied is None else applied
        self.cancel = False
        self.cleared = []
        self.applies = []
        self.llm_calls = []

    async def acall(self, demand, payload=None):
        if demand == "llm-chat":
            self.llm_calls.append(payload)
            return self.answers.pop(0)
        return self.demands.pop(0)

    def calls_llm(self):
        return self.llm_calls

    def answers_of_llm(self):
        return self.llm_calls

    def cancelled(self, cid, since=None):
        return self.cancel

    def stream_clear(self, cid):
        self.cleared.append(cid)

    def apply(self, payload):
        self.applies.append(payload)
        return {"applied": self.applied}


def make_ctx(answers, demands=None, applied=None, **kw):
    api = FakeApi(**kw)
    runtime = FakeRuntime(answers, demands, applied)
    return SimpleNamespace(api=api, runtime=runtime, codec=_codec,
                           ApiError=ApiError), api, runtime


ARCHIVE = [{"role": "system", "content": "sys"}, {"role": "user", "content": "go"}]
TOOL_ANSWER = {"ok": True, "content": "先查", "tool_calls": [
    {"id": "c1", "function": {"name": "demo.echo", "arguments": "{\"a\": 1}"}}]}
FINAL_ANSWER = {"ok": True, "content": "{\"reply\": \"done\", \"summary\": \"S\"}"}


class SetupTest(unittest.TestCase):
    def test_intake_schemas_follow_stage_filter_and_demand_inputs(self):
        from unittest.mock import Mock
        from ai_new.modules.agent import artifacts, knowledge, sessions
        from ai_new.modules.agent.library.private import _pure as lib
        from ai_new.modules.agent_common.tools.private._registry import ToolRegistry

        ctx = Mock()
        ctx.tools = ToolRegistry(ctx)
        for module in (artifacts, knowledge, sessions):
            module.setup(ctx)
        tools = ctx.tools.list_tools()
        contract = lib.stage_contractp({"states": [{"id": "req.intake", "tools": ["session_recall"]}]})
        filtered = lib.stage_toolsp({"contract": contract, "active": ["req.intake"], "items": tools})
        intake = {s["function"]["name"]: s["function"]["parameters"]
                  for s in _pure.schemas({"tools": filtered["items"]})}
        self.assertEqual(set(intake), {"artifact_read", "artifact_write", "knowledge_read", "knowledge_search",
                                       "session_recall", "report_blocked"})
        params = {s["function"]["name"]: s["function"]["parameters"] for s in _pure.schemas({"tools": tools})}
        common = {"layer": "string", "path": "string", "project": "string", "ticket": "string"}
        for name, extra, required in (
            ("artifact_write", {"content": "string"}, ["path", "content"]),
            ("artifact_read", {"offset": "integer", "limit": "integer"}, ["path"]),
        ):
            with self.subTest(tool=name):
                self.assertEqual(intake[name], params[name])
                properties = params[name]["properties"]
                self.assertEqual({key: prop["type"] for key, prop in properties.items()}, common | extra)
                self.assertEqual(params[name]["required"], required)
        self.assertEqual(set(params["knowledge_search"]["properties"]), {"query"})
        self.assertEqual(params["knowledge_read"]["required"], ["name"])
        self.assertEqual(params["knowledge_write"]["required"], ["name", "content"])
        self.assertEqual(params["knowledge_write"]["properties"]["force"]["type"], "boolean")
        self.assertEqual(params["session_recall"]["required"], ["query"])
        self.assertEqual(params["session_recall"]["properties"]["limit"]["type"], "integer")

    def test_setup_registers_all_names(self):
        ctx, api, _ = make_ctx([])
        self.assertTrue(setup(ctx))
        pure_names = [n for n in api.registered if n.startswith("react.") and n != "react.run"]
        self.assertEqual(len(pure_names), 14)
        self.assertIn("react.run", api.registered)

    def test_msg_tpl_reads_store_and_degrades(self):
        ctx, api, _ = make_ctx([], store_value={"stash_note": "n"})
        self.assertEqual(_msg_tpl(ctx), {"stash_note": "n"})
        ctx2, _, _ = make_ctx([], store_value={})
        self.assertEqual(_msg_tpl(ctx2), {})


class TurnFoldTest(unittest.TestCase):
    """轮内压缩只喂非 system，system 永不参与、永不被改写。"""

    def test_fold_returns_llm_state_and_skips_system(self):
        ctx, api, rt = make_ctx([{"ok": True, "content": "STATE"}], cfg={
            "sessions.context.state_chars": 20},
            store_value={"compact_instruction": "压到 {chars}"})
        msgs = [{"role": "system", "content": "人设"},
                {"role": "user", "content": "做"},
                {"role": "tool", "content": "结果"}]
        out, usage = asyncio.run(_fold_turn(ctx, {}, msgs, {}))
        self.assertEqual(out, "STATE")
        sent = rt.llm_calls[0]["messages"]
        self.assertEqual([m["role"] for m in sent], ["user", "tool", "user"])
        self.assertNotIn("人设", json.dumps(sent, ensure_ascii=False))
        self.assertEqual(rt.llm_calls[0]["tools"], [])

    def test_fold_degrades_without_instruction_or_answer(self):
        ctx, api, rt = make_ctx([], store_value={})
        self.assertEqual(asyncio.run(_fold_turn(ctx, {}, [], {})), ("", None))
        ctx2, api2, rt2 = make_ctx([{"ok": False, "error": "x"}])
        self.assertEqual(asyncio.run(_fold_turn(ctx2, {}, [], {})), ("", None))
        self.assertEqual(_cfg_int(ctx2, "missing.key", 7), 7)
        self.assertEqual(_cfg_int(ctx2, "bad.key", 7), 7)

    def test_fold_returns_empty_when_llm_answer_fails(self):
        """压缩 LLM 显式失败时不抛异常，也不把失败答案当摘要。"""
        ctx, api, runtime = make_ctx(
            [{"ok": False, "error": "llm down"}],
            cfg={"sessions.context.state_chars": 20},
            store_value={"compact_instruction": "压到 {chars}"})
        out, usage = asyncio.run(_fold_turn(
            ctx, {}, [{"role": "user", "content": "旧轮"}], {}))
        self.assertEqual(out, "")
        self.assertIsNone(usage)
        self.assertEqual(len(runtime.llm_calls), 1)

    def test_route_folds_after_three_tool_steps(self):
        answers = [TOOL_ANSWER, TOOL_ANSWER, TOOL_ANSWER,
                   {"ok": True, "content": "STATE"}, FINAL_ANSWER]
        ctx, api, rt = make_ctx(answers, cfg={
            "sessions.context.compact_chars": 1,
            "sessions.context.compact_keep": 1,
            "sessions.context.state_chars": 100},
            store_value={"compact_instruction": "压到 {chars}"})
        ctx.api.tools["demo.echo"] = {"ok": True}
        out = asyncio.run(_route_run(ctx, {
            "session": {"id": "s1"}, "messages": ARCHIVE,
            "path": "p.yaml", "tools": [{"name": "demo.echo", "desc": "d", "params": []}],
            "max_steps": 6}))
        self.assertEqual(out["summary"], "S")
        self.assertEqual(len(rt.llm_calls), 5)
        self.assertNotIn("system", [m["role"] for m in rt.llm_calls[3]["messages"]])

    def test_route_skips_fold_below_threshold(self):
        answers = [TOOL_ANSWER, TOOL_ANSWER, TOOL_ANSWER, FINAL_ANSWER]
        ctx, api, rt = make_ctx(answers, cfg={
            "sessions.context.compact_chars": 999999,
            "sessions.context.compact_keep": 1,
            "sessions.context.state_chars": 100},
            store_value={"compact_instruction": "压到 {chars}"})
        ctx.api.tools["demo.echo"] = {"ok": True}
        out = asyncio.run(_route_run(ctx, {
            "session": {"id": "s1"}, "messages": ARCHIVE,
            "path": "p.yaml", "tools": [{"name": "demo.echo", "desc": "d", "params": []}],
            "max_steps": 6}))
        self.assertEqual(out["summary"], "S")
        self.assertEqual(len(rt.llm_calls), 4)

    def test_route_fold_empty_keeps_archive(self):
        answers = [TOOL_ANSWER, TOOL_ANSWER, TOOL_ANSWER,
                   {"ok": True, "content": ""}, FINAL_ANSWER]
        ctx, api, rt = make_ctx(answers, cfg={
            "sessions.context.compact_chars": 1,
            "sessions.context.compact_keep": 1,
            "sessions.context.state_chars": 100},
            store_value={"compact_instruction": "压到 {chars}"})
        ctx.api.tools["demo.echo"] = {"ok": True}
        out = asyncio.run(_route_run(ctx, {
            "session": {"id": "s1"}, "messages": ARCHIVE,
            "path": "p.yaml", "tools": [{"name": "demo.echo", "desc": "d", "params": []}],
            "max_steps": 6}))
        self.assertEqual(out["summary"], "S")
        self.assertEqual(len(rt.llm_calls), 5)


class RelPathTest(unittest.TestCase):
    ctx = SimpleNamespace(codec=_codec)

    def test_template_with_project(self):
        self.assertEqual(_rel_path(self.ctx, "projects/{project}/logs/{fid}.txt", "fb",
                                   project="p1", fid="f1"), "projects/p1/logs/f1.txt")

    def test_template_without_project_drops_segment(self):
        self.assertEqual(_rel_path(self.ctx, "projects/{project}/tickets/{ticket}/logs/{fid}.txt",
                                   "fb", project="", ticket="t1", fid="f1"),
                         "tickets/t1/logs/f1.txt")

    def test_collapses_double_slash(self):
        self.assertEqual(_rel_path(self.ctx, "a//b//{fid}", "fb", fid="f"), "a/b/f")

    def test_empty_template_or_empty_result_falls_back(self):
        self.assertEqual(_rel_path(self.ctx, "", "fb", fid="f"), "fb")
        self.assertEqual(_rel_path(self.ctx, "/{fid}/", "fb", fid=""), "fb")

    def test_broken_template_falls_back_instead_of_raising(self):
        # 多一个花括号属于数据错误：不能把整轮对话打成异常，退回 fallback
        self.assertEqual(_rel_path(self.ctx, "a/{fid", "fb", fid="f"), "fb")


class ToolBudgetDefaultsTest(unittest.TestCase):
    """默认阈值必须容得下派角色/拆单/写文档回执；截断提示不能诱导模型读日志。"""

    def test_default_budget_keeps_control_plane_results_inline(self):
        import yaml
        root = Path(__file__).resolve().parents[4]
        cfg = yaml.safe_load(
            (root / "ai_new/modules/agent_common/config/data/config.default.yaml")
            .read_text(encoding="utf-8"))
        self.assertGreaterEqual(cfg["sessions"]["context"]["tool_output_chars"], 6000)

    def test_stash_note_does_not_advertise_artifact_read(self):
        import yaml
        root = Path(__file__).resolve().parents[4]
        tpl = yaml.safe_load(
            (root / "ai_new/modules/agent_common/react/data/messages.yaml")
            .read_text(encoding="utf-8"))
        self.assertIn("unavailable to artifact_read", tpl["stash_note"])
        self.assertIn("Narrow the query", tpl["stash_note"])


class StashTest(unittest.TestCase):
    def test_small_output_passes_through(self):
        ctx, _, _ = make_ctx([])
        self.assertEqual(_stash_tool_output(ctx, {}, "c1", "short", 100),
                         {"content": "short", "stashed": False})

    def test_large_output_stashed_with_note(self):
        ctx, api, runtime = make_ctx([])
        api.record_effects = [{"kind": "write_text", "module": "agent/logs"}]
        got = _stash_tool_output(ctx, {"project": "p1", "ticket": "t1"}, "c1",
                                 "x" * 200, 100, "1-1")
        self.assertTrue(got["stashed"])
        self.assertEqual(got["path"], "projects/p1/tickets/t1/logs/c1.txt")
        self.assertEqual(got["size"], 200)
        self.assertIn("200", got["content"])
        self.assertEqual(len(runtime.applies), 1)
        self.assertEqual(runtime.applies[0]["effect"][0]["text"], "x" * 200)

    def test_large_output_without_ids_uses_stamp(self):
        ctx, api, _ = make_ctx([], cfg={"logs.paths": None})
        api.store_value = {"stash_note": None}
        got = _stash_tool_output(ctx, None, None, "y" * 200, 100, "2-1")
        self.assertTrue(got["stashed"])
        self.assertEqual(got["path"], "/out-2-1")
        self.assertEqual(got["content"], "")

    def test_apply_failure_falls_back_to_full_text(self):
        ctx, _, runtime = make_ctx([], applied=[{"ok": False}])
        got = _stash_tool_output(ctx, {}, "c1", "z" * 200, 100)
        self.assertEqual(got, {"content": "z" * 200, "stashed": False, "fallback": "write_failed"})

    def test_apply_returns_none_treated_as_empty(self):
        ctx, _, runtime = make_ctx([])
        runtime.applied = []
        got = _stash_tool_output(ctx, {}, "c1", "q" * 200, 100)
        self.assertTrue(got["stashed"])


class RouteRunTest(unittest.TestCase):
    def test_report_blocked_excludes_display_count_from_code(self):
        signature = "artifact_write|missing_scope|1234abcd"
        entry = signature + " × 2"
        calls = [{"tool_calls": [{"id": str(i), "function": {
            "name": "report_blocked", "arguments": json.dumps({"code": code})}}]}
            for i, code in enumerate((entry, signature))]
        ctx, _, runtime = make_ctx(calls, store_value={"fail_ledger_note": "{fails}"})
        result = asyncio.run(_route_run(ctx, {"session": {"meta": {"err_ledger": {signature: 2}}}}))
        request = runtime.llm_calls[0]
        self.assertIn(entry, [m["content"] for m in request["messages"]])
        report = request["tools"][0]["function"]
        self.assertEqual(report["name"], "report_blocked")
        self.assertIn("alone", report["description"])
        self.assertEqual(report["parameters"]["required"], ["code"])
        hint = report["parameters"]["properties"]["code"]["description"]
        self.assertIn("tool|error_code|fingerprint", hint)
        self.assertIn("before the space and ×", hint)
        denied, accepted = [json.loads(m["content"]) for m in result["new_messages"] if m["role"] == "tool"]
        self.assertEqual(denied["code"], "evidence_unverified")
        self.assertEqual(accepted, {"ok": True, "locked": True, "signature": signature, "count": 2})

    def test_stage_schema_distinguishes_declared_ids_from_next_steps(self):
        from ai_new.modules.agent.library.private import _pure as lib

        contract = lib.stage_contractp({"states": [
            {"id": "req.intake", "next": ["req.structure"]},
            {"id": "req.structure", "cn": "Structure"}, {"id": "unreachable"}]})
        block = lib.stage_blockp({"contract": contract, "active": ["req.intake"],
                                  "tpl": {"stage_current": "Current {id}", "stage_next": "Next {next}"}})
        stay = {"tool_calls": [{"id": "m1", "function": {"name": "stage_transition",
                "arguments": json.dumps({"to": "req.intake", "reply": "Ready"})}}]}
        ctx, _, runtime = make_ctx([stay, FINAL_ANSWER])
        asyncio.run(_route_run(ctx, {"messages": [{"role": "system", "content": block["system"]}],
                                     "stage_contract": contract, "require_stage": True, "stage_prev": "req.intake"}))
        request = runtime.llm_calls[0]
        self.assertIn("Current req.intake", request["messages"][0]["content"])
        self.assertIn("Next Structure", request["messages"][0]["content"])
        stage = request["tools"][-1]["function"]
        self.assertEqual(stage["name"], "stage_transition")
        self.assertIn("alone", stage["description"])
        self.assertEqual(stage["parameters"]["required"], ["to", "reply"])
        target = stage["parameters"]["properties"]["to"]
        self.assertEqual(target["enum"], ["req.intake", "req.structure", "unreachable"])
        self.assertIn("all declared IDs", target["description"])
        self.assertIn("next IDs", target["description"])
        self.assertIn("gate", target["description"])
        rejected = json.loads(runtime.llm_calls[1]["messages"][-1]["content"])
        self.assertEqual(rejected["code"], "already_at_stage")
        self.assertEqual(rejected["next"], ["req.structure"])

    def test_tool_then_final(self):
        ctx, api, runtime = make_ctx(
            [TOOL_ANSWER, FINAL_ANSWER],
            demands=[{"ok": True, "payload": "y" * 200, "session_patch": {"todos": [1]}}],
            tools={"demo.echo": {"deferred": True, "demand": "demo.echo", "input": {"a": 1}}})
        payload = {"session": {"id": "s1", "summary": "旧"}, "messages": ARCHIVE,
                   "path": "logs/s1.json", "tools": [{"name": "demo.echo", "params": [{"name": "a"}]}],
                   "extra": {"role": "system", "content": " TODO "},
                   "max_steps": 5}
        got = asyncio.run(_route_run(ctx, payload))
        self.assertEqual(got["steps"], 2)
        self.assertEqual(got["summary"], "S")
        self.assertTrue(got["summary_by_model"])
        self.assertEqual(got["stage"], "")
        self.assertEqual(got["checklist"], [])
        self.assertEqual(got["violations"], [])
        self.assertEqual(len(got["new_messages"]), 3)
        self.assertEqual(got["new_messages"][2]["content"], "done")
        self.assertEqual(got["new_messages"][0]["content"], "先查")
        self.assertEqual(got["new_messages"][1]["role"], "tool")
        self.assertIn("落盘", got["new_messages"][1]["content"])
        # 工具声明的会话补丁并入快照，且不回填给模型
        self.assertEqual(payload["session"]["todos"], [1])
        self.assertEqual(got["todos"], [1])
        # 检查点写入：工具步 + 收口步各一次（前面还有装协议后的写）
        self.assertGreaterEqual(len(runtime.applies), 3)
        self.assertEqual(runtime.calls_llm()[0]["tools"][0]["function"]["name"], "demo.echo")
        # 注入的额外注记接在视图尾部且协议已拼进 system
        first = runtime.answers_of_llm()[0]["messages"]
        self.assertEqual(first[0]["content"], "sys\n\nPROTO")
        self.assertEqual(first[-1]["content"], " TODO ")

    def test_artifact_path_does_not_shadow_session_path(self):
        """交付件回执的 path 不能覆盖会话路径：检查点必须只写会话记录。

        旧实现里 `path = out["path"]` 之后，`_checkpoint` 把整份会话记录写进
        `agent/logs/<交付件路径>`，会话文件反而停在工具步之前。
        """
        two = {"ok": True, "content": "", "tool_calls": [
            {"id": "c1", "function": {"name": "artifact_write",
                                      "arguments": json.dumps({"path": "docs/out.md"})}},
            {"id": "c2", "function": {"name": "demo.echo", "arguments": "{}"}}]}
        ctx, api, runtime = make_ctx(
            [two, FINAL_ANSWER],
            tools={"artifact_write": {"ok": True, "path": "tickets/T-1/docs/out.md",
                                      "size": 12},
                   "demo.echo": {"ok": True, "value": 1}})
        session = {"id": "s1", "ticket": "T-1"}
        got = asyncio.run(_route_run(ctx, {
            "session": session, "messages": ARCHIVE, "path": "logs/s1.json",
            "tools": [{"name": "artifact_write", "params": []},
                      {"name": "demo.echo", "params": []}], "max_steps": 3}))
        writes = [a["effect"] for a in runtime.applies
                  if isinstance(a.get("effect"), dict)
                  and a["effect"].get("module") == "agent/logs"]
        self.assertTrue(writes)
        self.assertEqual({w.get("path") for w in writes}, {"logs/s1.json"})
        # 交付件路径仍要进阶段证据，只是不能当会话路径用
        self.assertEqual([a["path"] for a in got["stage_artifacts"]],
                         ["tickets/T-1/docs/out.md"])

    def test_checkpoint_once_per_tool_batch(self):
        """同一批工具结果只落一次检查点：写盘次数 1+N 收到 1+1，内容不变。"""
        two = {"ok": True, "content": "", "tool_calls": [
            {"id": "c1", "function": {"name": "demo.echo", "arguments": "{}"}},
            {"id": "c2", "function": {"name": "demo.echo", "arguments": "{}"}}]}
        ctx, api, runtime = make_ctx([two, FINAL_ANSWER],
                                     tools={"demo.echo": {"ok": True, "value": 1}})
        got = asyncio.run(_route_run(ctx, {
            "session": {"id": "s1"}, "messages": ARCHIVE, "path": "logs/s1.json",
            "tools": [{"name": "demo.echo", "params": []}], "max_steps": 3}))
        writes = [a for a in runtime.applies
                  if isinstance(a.get("effect"), dict)
                  and a["effect"].get("module") == "agent/logs"]
        # 工具前一次 + 工具批后一次 + 收口一次
        self.assertEqual(len(writes), 3)
        self.assertEqual(len(got["new_messages"]), 4)

    def test_missing_react_cap_fails_loud(self):
        """轮次上限缺失不是“零步跑完”：显式报配置错误，不能让会话静默空转。"""
        ctx, _, _ = make_ctx([], cfg={"sessions.react_cap": None})
        with self.assertRaises(ApiError) as raised:
            asyncio.run(_route_run(ctx, {"session": {"id": "s1"}, "messages": []}))
        self.assertEqual(raised.exception.code, "config_invalid")
        ctx, _, _ = make_ctx([], cfg={"sessions.react_cap": 2})
        with self.assertRaises(ApiError) as raised:
            asyncio.run(_route_run(ctx, {"session": {"id": "s1"}, "messages": [],
                                         "max_steps": "abc"}))
        self.assertEqual(raised.exception.code, "bad_request")

    def test_tool_without_ok_true_is_not_stage_evidence(self):
        """动作证据只认 ok is True：业务错误码或缺失 ok 都不能冒充“本阶段已执行”。"""
        for result in ({"ok": False, "code": "denied"}, {"path": "x"}, {"ok": "yes"}):
            ctx, api, runtime = make_ctx(
                [TOOL_ANSWER, FINAL_ANSWER], tools={"demo.echo": result})
            got = asyncio.run(_route_run(ctx, {
                "session": {"id": "s1"}, "messages": ARCHIVE, "path": "logs/s1.json",
                "tools": [{"name": "demo.echo", "params": []}], "max_steps": 3}))
            self.assertEqual(got["stage_actions"], [], result)
            self.assertEqual(got["stage_commands"], [], result)

    def test_tool_with_ok_true_is_stage_evidence(self):
        ctx, api, runtime = make_ctx(
            [TOOL_ANSWER, FINAL_ANSWER], tools={"demo.echo": {"ok": True}})
        got = asyncio.run(_route_run(ctx, {
            "session": {"id": "s1"}, "messages": ARCHIVE, "path": "logs/s1.json",
            "tools": [{"name": "demo.echo", "params": []}], "max_steps": 3}))
        self.assertEqual(got["stage_actions"], ["demo.echo"])

    def test_failed_checkpoint_leaves_trace(self):
        """检查点写盘失败不能完全无痕：会话快照里要留下次数与原因。"""
        ctx, api, runtime = make_ctx([], cfg={})
        runtime.apply = lambda payload: (_ for _ in ()).throw(RuntimeError("disk full"))
        session = {"id": "s1"}
        _checkpoint(ctx, session, "logs/s1.json", ARCHIVE, "", 1)
        self.assertEqual(session["meta"]["checkpoint_failed"]["count"], 1)
        self.assertIn("disk full", session["meta"]["checkpoint_failed"]["error"])

    def test_stage_transition_bad_arguments_returns_tool_error(self):
        """迁移参数坏掉不能静默改阶段：回一条工具错误，模型看到后自行修正。"""
        bad = {"ok": True, "content": "", "tool_calls": [
            {"id": "f0", "function": {"name": "stage_transition", "arguments": "{"}}]}
        good = {"ok": True, "content": "", "tool_calls": [
            {"id": "f1", "function": {"name": "stage_transition", "arguments": json.dumps(
                {"reply": "done", "to": "a"})}}]}
        c = {"initial": "a", "by_id": {"a": {"next": [], "terminal": True}}}
        ctx, api, runtime = make_ctx([bad, good])
        got = asyncio.run(_route_run(ctx, {
            "require_stage": True, "stage_contract": c,
            "stage_active": ["a"], "stage_prev": "a", "max_steps": 3}))
        self.assertEqual(len(runtime.llm_calls), 2)
        self.assertEqual(got["stage"], "a")
        self.assertIn("bad_arguments", got["new_messages"][1]["content"])

    def test_stage_transition_non_object_arguments_are_rejected(self):
        """迁移参数不是对象时不改阶段：同样只回工具错误，不写坏阶段。"""
        bad = {"ok": True, "content": "", "tool_calls": [
            {"id": "f0", "function": {"name": "stage_transition", "arguments": json.dumps(["x"])}}]}
        good = {"ok": True, "content": "", "tool_calls": [
            {"id": "f1", "function": {"name": "stage_transition", "arguments": json.dumps(
                {"reply": "done", "to": "a"})}}]}
        c = {"initial": "a", "by_id": {"a": {"next": [], "terminal": True}}}
        ctx, api, runtime = make_ctx([bad, good])
        got = asyncio.run(_route_run(ctx, {
            "require_stage": True, "stage_contract": c,
            "stage_active": ["a"], "stage_prev": "a", "max_steps": 3}))
        self.assertEqual(len(runtime.llm_calls), 2)
        self.assertEqual(got["stage"], "a")

    def test_stage_transition_mixed_with_business_tool_is_rejected(self):
        """迁移必须独占响应：和业务工具混发只回错误，两者都不落。"""
        mixed = {"ok": True, "content": "", "tool_calls": [
            {"id": "m0", "function": {"name": "stage_transition", "arguments": json.dumps(
                {"reply": "done", "to": "a"})}},
            {"id": "m1", "function": {"name": "demo.echo", "arguments": "{}"}},
        ]}
        good = {"ok": True, "content": "final"}
        c = {"initial": "a", "by_id": {"a": {"next": [], "terminal": True}}}
        ctx, api, runtime = make_ctx([mixed, good],
                                     tools={"demo.echo": {"ok": True}})
        got = asyncio.run(_route_run(ctx, {
            "require_stage": True, "stage_contract": c,
            "stage_active": ["a"], "stage_prev": "a", "max_steps": 3}))
        self.assertEqual(len(runtime.llm_calls), 2)
        self.assertEqual(got["stage"], "")
        self.assertIn("stage_transition_alone", got["new_messages"][1]["content"])

    def test_write_action_is_blocked_at_execution_point(self):
        """停在禁写阶段时，shell 写动作在执行点被拒，不能先改完再等迁移发现。"""
        contract = {"initial": "a", "by_id": {
            "a": {"next": ["b"], "gate": {"hard": [
                {"kind": "no_shell_write", "text": "禁写"}]}},
            "b": {"next": [], "terminal": True}}}
        write = {"ok": True, "content": "", "tool_calls": [
            {"id": "w1", "function": {"name": "shell", "arguments": json.dumps(
                {"argv": ["sed", "-i", "s/a/b/", "x.py"]})}}]}
        final = {"ok": True, "content": "done"}
        ctx, api, runtime = make_ctx(
            [write, final], store_value={"stage_action_forbidden": "{stage} {hits} {next}"})
        got = asyncio.run(_route_run(ctx, {
            "session": {"id": "s1"}, "require_stage": True,
            "stage_contract": contract, "stage_active": ["a"],
            "stage_prev": "a", "tools": [{"name": "shell"}], "max_steps": 2}))
        self.assertEqual(got["steps"], 2)
        self.assertEqual([c for c in api.tools_calls if c[0] == "tools.execute"], [])
        self.assertIn("stage_forbidden", got["new_messages"][1]["content"])

    def test_plain_text_without_stage_finishes_without_second_call(self):
        """没有工具调用就是终点：缺失 stage 不再回灌第二次模型调用。"""
        ctx, api, runtime = make_ctx([{"ok": True, "content": '{"reply": "done"}'}],
                                     store_value={})
        got = asyncio.run(_route_run(ctx, {"require_stage": True, "max_steps": 1}))
        self.assertEqual(got["steps"], 1)
        self.assertEqual(len(runtime.llm_calls), 1)
        self.assertEqual(got["new_messages"][0]["content"], "done")

    def test_plain_text_ends_even_when_previous_turns_lack_stage(self):
        """连续纯文本不再被反复催：每一轮都只调一次模型，阶段由会话层继承。"""
        c = {"initial": "a", "by_id": {"a": {"next": []}}}
        ctx, api, runtime = make_ctx(
            [{"ok": True, "content": '{"reply": "one"}'}])
        got = asyncio.run(_route_run(ctx, {
            "require_stage": True, "stage_contract": c,
            "stage_active": ["a"], "stage_prev": "a", "max_steps": 3}))
        self.assertEqual(len(runtime.llm_calls), 1)
        self.assertNotIn("stage-nudge", [m.get("kind") for m in got["new_messages"]])

    def test_tool_outside_stage_is_not_executed(self):
        """阶段外工具即使被模型硬报也不执行：裁剪不是只从 schema 里消失。"""
        hide = {"ok": True, "content": "越权", "tool_calls": [
            {"id": "c1", "function": {"name": "ticket_close", "arguments": "{}"}}]}
        ctx, api, runtime = make_ctx(
            [hide, {"ok": True, "content": '{"reply": "done"}'}],
            tools={"ticket_close": {"ok": True}},
            store_value={"tool_not_in_stage": "禁用 {name}"})
        got = asyncio.run(_route_run(ctx, {
            "tools": [{"name": "ticket_note"}], "max_steps": 2}))
        self.assertEqual([c for c in api.tools_calls if c[0] == "tools.execute"], [])
        self.assertEqual(got["new_messages"][1]["role"], "tool")
        self.assertIn("禁用", got["new_messages"][1]["content"])

    def test_tool_outside_stage_without_template_still_explains(self):
        """模板缺失也不能回一条空错误：必须告诉模型为什么被拦、下一步怎么做。"""
        hide = {"ok": True, "content": "越权", "tool_calls": [
            {"id": "c1", "function": {"name": "ticket_close", "arguments": "{}"}}]}
        ctx, api, runtime = make_ctx(
            [hide, {"ok": True, "content": '{"reply": "done"}'}],
            tools={"ticket_close": {"ok": True}}, store_value={})
        got = asyncio.run(_route_run(ctx, {
            "tools": [{"name": "ticket_note"}], "max_steps": 2}))
        obs = got["new_messages"][1]["content"]
        self.assertIn("ticket_close", obs)
        self.assertIn("stage", obs)
        self.assertEqual([c for c in api.tools_calls if c[0] == "tools.execute"], [])

    def test_stage_transition_reads_session_todos(self):
        """todo_min 门禁读会话 todos，不是永远空表；有清单才能过计划/理解态。"""
        c = {"initial": "a", "by_id": {
            "a": {"next": ["b"], "gate": {"todo_min": 1}},
            "b": {"next": [], "terminal": True}}}
        answer = {"ok": True, "content": "", "tool_calls": [
            {"id": "f1", "function": {"name": "stage_transition", "arguments": json.dumps(
                {"reply": "done", "to": "b"})}}]}
        ctx, api, runtime = make_ctx([answer])
        got = asyncio.run(_route_run(ctx, {
            "session": {"id": "s1", "todos": [{"id": "t1", "text": "x"}]},
            "require_stage": True, "stage_contract": c,
            "stage_active": ["a"], "stage_prev": "a", "max_steps": 2}))
        self.assertEqual(got["stage"], "b")

    def test_stage_transition_summary_is_reported_by_model(self):
        """成功迁移携带 summary 时，收口结果必须采用模型摘要并标记 summary_by_model。"""
        contract = {"initial": "a", "by_id": {
            "a": {"next": ["b"], "gate": {"todo_min": 1}},
            "b": {"next": [], "terminal": True}}}
        answer = {"ok": True, "content": "", "tool_calls": [
            {"id": "f1", "function": {"name": "stage_transition", "arguments": json.dumps(
                {"reply": "done", "to": "b", "summary": "阶段迁移摘要"})}}]}
        ctx, api, runtime = make_ctx([answer])
        got = asyncio.run(_route_run(ctx, {
            "session": {"id": "s1", "todos": [{"id": "t1", "text": "x"}]},
            "require_stage": True, "stage_contract": contract,
            "stage_active": ["a"], "stage_prev": "a", "max_steps": 2}))
        self.assertEqual(got["stage"], "b")
        self.assertEqual(got["summary"], "阶段迁移摘要")
        self.assertTrue(got["summary_by_model"])

    def test_stage_required_tool_tracks_successful_calls(self):
        """required_tools 由状态机声明：没调过就拒；工具成功后下一轮才放行。"""
        contract = {"initial": "a", "by_id": {
            "a": {"next": ["a"], "gate": {
                "must": [{"id": "m1", "text": "交件"}],
                "stay_gate": True,
                "required_tools": ["demo.echo"]}}}}
        first = {"ok": True, "content": "", "tool_calls": [
            {"id": "f1", "function": {"name": "stage_transition", "arguments": json.dumps(
                {"reply": "done", "to": "a", "checklist": ["m1"]})}}]}
        second = {"ok": True, "content": "", "tool_calls": [
            {"id": "c1", "function": {"name": "demo.echo", "arguments": "{}"}}]}
        third = {"ok": True, "content": "", "tool_calls": [
            {"id": "f2", "function": {"name": "stage_transition", "arguments": json.dumps(
                {"reply": "done", "to": "a", "checklist": ["m1"]})}}]}
        ctx, api, runtime = make_ctx(
            [first, second, third], tools={"demo.echo": {"ok": True}})
        got = asyncio.run(_route_run(ctx, {
            "session": {"id": "s1"}, "require_stage": True,
            "stage_contract": contract, "stage_active": ["a"],
            "stage_prev": "a", "tools": [{"name": "demo.echo"}],
            "max_steps": 4}))
        self.assertEqual(got["stage"], "a")
        self.assertEqual(got["steps"], 3)
        self.assertTrue(any("tool:demo.echo" in (m.get("content") or "")
                            for m in got["new_messages"]))

    def test_plain_text_invalid_stage_finishes_without_nudge(self):
        """纯文本声称不可达阶段：会话层校验拒绝，但 react 不再回灌第二次模型调用。"""
        contract = {"initial": "a", "by_id": {
            "a": {"next": ["b"], "gate": {"must": [{"id": "m1", "text": "交件"}]}},
            "b": {"next": [], "terminal": True}}}
        bad = {"ok": True, "content": json.dumps({"reply": "jump", "stage": "b"})}
        ctx, api, runtime = make_ctx([bad], store_value={})
        got = asyncio.run(_route_run(ctx, {
            "require_stage": True, "stage_contract": contract,
            "stage_active": ["a"], "stage_prev": "a", "max_steps": 3}))
        self.assertEqual(got["stage"], "")
        self.assertEqual(len(runtime.llm_calls), 1)
        self.assertNotIn("stage-reject", [m.get("kind") for m in got["new_messages"]])

    def test_answer_not_dict_treated_as_empty(self):
        ctx, api, runtime = make_ctx(["oops"])
        got = asyncio.run(_route_run(ctx, {"max_steps": 1}))
        self.assertEqual(got["steps"], 1)
        self.assertEqual(got["new_messages"][0]["content"], "")

    def test_llm_failure_marks_failed_and_cancelled(self):
        ctx, api, runtime = make_ctx([{"ok": False, "killed": "cancelled", "error": "boom"}])
        got = asyncio.run(_route_run(ctx, {"cancel": {"id": "g1", "since": "t"}}))
        self.assertEqual(got["steps"], 0)
        self.assertTrue(got["cancelled"])
        self.assertEqual(got["failed"]["error"], "boom")
        self.assertEqual(runtime.cleared, ["g1", "g1"])  # 每轮开跑前清一次 + 收尾清一次

    def test_gate_cancelled_before_call(self):
        ctx, api, runtime = make_ctx([])
        runtime.cancel = True
        got = asyncio.run(_route_run(ctx, {"cancel": {"id": "g1"}}))
        self.assertTrue(got["cancelled"])
        self.assertEqual(got["steps"], 0)
        self.assertEqual(runtime.answers, [])
        self.assertEqual(runtime.cleared, ["g1"])

    def test_max_steps_override_stops_after_tool_step(self):
        ctx, api, runtime = make_ctx([TOOL_ANSWER],
                                     demands=[{"ok": True}],
                                     tools={"demo.echo": {"ok": True}})
        got = asyncio.run(_route_run(ctx, {"max_steps": 1, "messages": ARCHIVE}))
        self.assertEqual(got["steps"], 1)
        self.assertEqual(got["summary"], "")
        self.assertEqual(got["stage"], "")

    def test_cap_from_config_when_no_max_steps(self):
        ctx, api, runtime = make_ctx([TOOL_ANSWER, {"ok": True, "content": "fin"}],
                                     demands=[{"ok": True}],
                                     tools={"demo.echo": {"ok": True}})
        got = asyncio.run(_route_run(ctx, {"messages": ARCHIVE}))
        self.assertEqual(got["steps"], 2)  # 配置 cap=2 生效，未传 max_steps

    def test_tool_unexpected_error_becomes_observation(self):
        ctx, api, runtime = make_ctx([TOOL_ANSWER, {"ok": True, "content": "fin"}],
                                     tools={"demo.echo": None})

        async def boom(name, payload=None, caller=None):
            raise RuntimeError("通道炸了")

        api.acall = boom
        got = asyncio.run(_route_run(ctx, {"max_steps": 2, "messages": ARCHIVE,
            "tools": [{"name": "demo.echo"}]}))
        body = json.loads(got["new_messages"][1]["content"])
        self.assertFalse(body["ok"])
        self.assertEqual(body["code"], "RuntimeError")
        self.assertIn("通道炸了", body["error"])
        self.assertEqual(got["steps"], 2)

    def test_tool_error_becomes_observation(self):
        ctx, api, runtime = make_ctx([TOOL_ANSWER, {"ok": True, "content": "fin"}],
                                     tools={})
        api.tools["demo.echo"] = None

        async def boom(name, payload=None, caller=None):
            raise ApiError("工具炸了", "E_TOOL")

        api.acall = boom
        got = asyncio.run(_route_run(ctx, {"max_steps": 2, "messages": ARCHIVE,
            "tools": [{"name": "demo.echo"}]}))
        body = json.loads(got["new_messages"][1]["content"])
        self.assertFalse(body["ok"])
        self.assertEqual(body["code"], "E_TOOL")
        self.assertIn("Usage: demo.echo(", body["hive_diagnostic"])
        self.assertEqual(got["steps"], 2)


class WireArchiveTest(unittest.TestCase):
    def test_pointer_and_fallback(self):
        ctx, api, _ = make_ctx([])
        wire = {"url": "u", "request": "REQ", "response": "RES", "model": "m",
                "status": 200, "stream": True}
        ptr, line = _archive_wire(ctx, {"id": "s"}, wire, "wire/s/r.jsonl", "t")
        self.assertEqual(ptr["ref"], "wire/s/r.jsonl")
        self.assertEqual(ptr["req_len"], 3)
        self.assertNotIn("request", ptr)
        self.assertIn('"request": "REQ"', line)
        self.assertEqual(_archive_wire(ctx, {"id": "s"}, {}, "r", "t"), (None, ""))


class CheckpointTest(unittest.TestCase):
    def test_missing_path_or_session_skips(self):
        ctx, api, runtime = make_ctx([])
        from ai_new.modules.agent_common.react import _checkpoint
        _checkpoint(ctx, {}, "", [], "", 1)
        _checkpoint(ctx, {"id": "s"}, "", [], "", 1)
        self.assertEqual(runtime.applies, [])

    def test_clock_failure_swallowed(self):
        ctx, api, runtime = make_ctx([])
        api.clock_broken = True
        from ai_new.modules.agent_common.react import _checkpoint
        _checkpoint(ctx, {"id": "s"}, "p", [], "", 1)
        self.assertEqual(runtime.applies, [])

    def test_writes_record(self):
        ctx, api, runtime = make_ctx([])
        from ai_new.modules.agent_common.react import _checkpoint
        _checkpoint(ctx, {"id": "s"}, "p", [{"role": "user"}], "S", 2)
        effect = runtime.applies[0]["effect"]
        self.assertEqual(effect["path"], "p")
        self.assertEqual(effect["value"]["id"], "s")
        self.assertEqual(effect["value"]["steps"], 2)


class ThresholdTest(unittest.TestCase):
    def test_payload_wins(self):
        from ai_new.modules.agent_common.react import _tool_threshold
        ctx, api, _ = make_ctx([])
        self.assertEqual(_tool_threshold(ctx, {"tool_output_chars": "50"}), 50)
        self.assertEqual(_tool_threshold(ctx, {}), 100)


if __name__ == "__main__":
    unittest.main()


class GitApi(FakeApi):
    """带 git 取证能力的假总线：projects.workspace / exec.run 可按用例设定返回。"""

    def __init__(self, ws=None, git=None, hashes=(), git_exc=None, cfg=None,
                 status_exc=False, hash_res=None, branch=None):
        super().__init__(cfg=cfg)
        self.ws = ({"ok": True, "mode": "root", "root": "/w/proj"} if ws is None else ws)
        self.git = git              # git status 的回执
        self.hashes = list(hashes)  # git hash-object 每行一个指纹
        self.git_exc = git_exc      # exec.run 抛异常
        self.status_exc = status_exc   # git status 这一条抛异常
        self.hash_res = hash_res    # git hash-object 的定制回执
        self.branch = ({"ok": True, "code": 0, "out": "T-1-x\n"} if branch is None else branch)
        self.exec_payloads = []

    def call(self, name, payload=None, caller=None):
        p = payload or {}
        if name == "projects.workspace":
            return self.ws
        if name in ("library.git_status_entries", "library.workspace_changes",
                    "library.git_hash_paths", "library.git_fingerprints",
                    "library.git_branch"):
            from ai_new.modules.agent.library.private import _pure as lib
            return getattr(lib, name.split(".", 1)[1])(p)
        return super().call(name, p, caller)

    async def acall(self, name, payload=None, caller=None):
        if name == "exec.run":
            self.exec_payloads.append(payload)
            argv = payload["argv"]
            if self.git_exc or (self.status_exc and "status" in argv):
                raise self.git_exc or OSError("git down")
            if "rev-parse" in argv:
                return self.branch
            if "hash-object" in argv:
                if self.hash_res is not None:
                    return self.hash_res
                return {"ok": True, "code": 0, "out": "\n".join(self.hashes) + "\n"}
            return self.git
        return await super().acall(name, payload, caller)


A, B, C = ("a" * 40, "b" * 40, "c" * 40)


def _git_ctx(entries, ws=None, cfg=None, git=None, git_exc=None, hashes=None, **kw):
    api = GitApi(ws=ws, cfg=cfg, git_exc=git_exc,
                 hashes=[A] * len(entries) if hashes is None else hashes,
                 git={"ok": True, "code": 0,
                      "out": "\0".join(entries) + ("\0" if entries else "")} if git is None else git,
                 **kw)
    return SimpleNamespace(api=api, runtime=None, ApiError=ApiError), api



class StageWorkspaceEvidenceTest(unittest.TestCase):
    """只读阶段的改码取证：轮次开始留快照，迁移时做差集；取不到证据如实标 unchecked。"""

    def test_cfg_list_only_accepts_list_of_text(self):
        ctx, _ = _git_ctx([], cfg={"library.data_exclude": ["a/**", 2, "", "b"]})
        self.assertEqual(_cfg_list(ctx, "library.data_exclude"), ["a/**", "2", "b"])
        self.assertEqual(_cfg_list(ctx, "missing.key"), [])
        ctx2, _ = _git_ctx([], cfg={"library.data_exclude": "a/**"})
        self.assertEqual(_cfg_list(ctx2, "library.data_exclude"), [])

    def test_git_branch_reads_current_branch(self):
        ctx, api = _git_ctx([], branch={"ok": True, "code": 0, "out": "T-20261206-0001-feat\n"})
        self.assertEqual(asyncio.run(_git_branch(ctx, {"project": "p"})), "T-20261206-0001-feat")
        self.assertEqual(api.exec_payloads[-1]["argv"][3:],
                         ["rev-parse", "--abbrev-ref", "HEAD"])
        # 取不到（游离头、git 报错、无项目根、仓库根缺失）一律回空串，由调用方判“证据不可用”
        cases = [{"branch": {"ok": True, "code": 0, "out": "HEAD\n"}},
                 {"branch": {"ok": True, "code": 0, "out": "fatal: not a git repo\n"}},
                 {"branch": {"ok": False, "code": 128, "err": "boom"}},
                 {"git_exc": OSError("git missing")},
                 {"ws": {"ok": False, "code": "missing_project"}},
                 {"ws": {"ok": True, "mode": "legacy", "root": None}}]
        for kw in cases:
            with self.subTest(kw=kw):
                ctx, _ = _git_ctx([], **kw)
                self.assertEqual(asyncio.run(_git_branch(ctx, {"project": "p"})), "")

    def test_git_run_returns_output_or_none(self):
        ctx, _ = _git_ctx([])
        self.assertEqual(asyncio.run(_git_run(ctx, "/w", ["status"])), "")
        self.assertEqual(ctx.api.exec_payloads[-1]["stdin"], "")
        asyncio.run(_git_run(ctx, "/w", ["status"], stdin_text="x"))
        self.assertEqual(ctx.api.exec_payloads[-1]["stdin"], "x")
        ctx.api.git_exc = ValueError("bus down")
        self.assertIsNone(asyncio.run(_git_run(ctx, "/w", ["status"])))

    def test_snapshot_is_status_plus_fingerprints(self):
        ctx, api = _git_ctx([" M a.cs", "?? b d.kt"], hashes=[A, B])
        snap = asyncio.run(_git_snapshot(ctx, {"project": "p", "ticket": "T-1"}))
        self.assertEqual(snap, {"entries": [" M a.cs", "?? b d.kt"],
                                "fingerprints": {"a.cs": A, "b d.kt": B}})
        self.assertEqual([p["argv"][3:] for p in api.exec_payloads],
                         [["status", "--porcelain=v1", "-z", "--untracked-files=all"],
                          ["hash-object", "--stdin-paths"]])
        self.assertEqual(api.exec_payloads[1]["stdin"], "a.cs\nb d.kt")

    def test_snapshot_skips_hashing_when_nothing_changed(self):
        ctx, api = _git_ctx([])
        snap = asyncio.run(_git_snapshot(ctx, {"project": "p"}))
        self.assertEqual(snap, {"entries": [], "fingerprints": {}})
        self.assertEqual(len(api.exec_payloads), 1)

    def test_snapshot_unavailable_shapes(self):
        """取不到证据的各种形状都回 None：原因由上层标 unchecked，不在这里猜。"""
        cases = [
            dict(ws={"ok": False, "code": "missing_project"}),
            dict(ws={"ok": True, "mode": "legacy", "root": None}),
            dict(git_exc=OSError("git missing")),
            dict(git="not-a-dict"),
            dict(git={"ok": False, "code": 128, "err": "not a git repository"}),
            dict(git={"ok": True, "code": 0, "out": "x" * 10, "truncated": True}),
            dict(entries=[" M a.cs"], status_exc=True),
            dict(entries=[" M a.cs"], hash_res={"ok": False, "code": 128}),
            dict(entries=[" M a.cs"], hash_res={"ok": True, "code": 0, "out": "garbage\n"}),
            dict(entries=[" M a.cs"], hash_res={"ok": True, "code": 0, "out": A + "\n" + B + "\n"}),
        ]
        for n, kw in enumerate(cases):
            entries = kw.pop("entries", [])
            with self.subTest(case=n):
                ctx, api = _git_ctx(entries, **kw)
                self.assertIsNone(asyncio.run(
                    _git_snapshot(ctx, {"project": "p", "ticket": ""})))

    def test_baseline_captured_on_stage_entry_only(self):
        ctx, api = _git_ctx([" M a.cs"], cfg={"library.data_exclude": []})
        session = {"project": "p", "ticket": "T-1", "meta": {"stage": "understand"}}
        asyncio.run(_ensure_stage_baseline(ctx, session))
        self.assertEqual(session["meta"]["stage_baseline"],
                         {"stage": "understand", "entries": [" M a.cs"], "fingerprints": {"a.cs": A}})
        # 同阶段再开一轮：不重取快照，否则本阶段的改动会被洗进基线
        ctx.api.git = {"ok": True, "code": 0, "out": " M a.cs\0?? new.c\0"}
        ctx.api.hashes = [A, B]
        asyncio.run(_ensure_stage_baseline(ctx, session))
        self.assertEqual(len(api.exec_payloads), 2)
        # 换阶段才重取
        session["meta"]["stage"] = "verify"
        asyncio.run(_ensure_stage_baseline(ctx, session))
        self.assertEqual(session["meta"]["stage_baseline"], {
            "stage": "verify", "entries": [" M a.cs", "?? new.c"],
            "fingerprints": {"a.cs": A, "new.c": B}})
        # git 取不到：不留旧阶段的快照冒充本阶段基线
        session["meta"]["stage"] = "deliver"
        ctx.api.git_exc = OSError("git missing")
        asyncio.run(_ensure_stage_baseline(ctx, session))
        self.assertNotIn("stage_baseline", session["meta"])
        # 会话没有 meta 也能落
        bare = {"project": "p"}
        asyncio.run(_ensure_stage_baseline(ctx, bare))
        self.assertEqual(bare, {"project": "p", "meta": {}})

    def test_evidence_is_current_minus_baseline(self):
        ctx, _ = _git_ctx([" M src/old.c", "?? src/a.cs",
                           "?? ai_new/modules/x/data/i.yaml"], hashes=[C, A, A], cfg={
            "library.data_exclude": ["ai_new/modules/**/data/**/*"]})
        session = {"project": "p", "ticket": "T-1", "meta": {
            "stage": "verify",
            "stage_baseline": {"stage": "verify", "entries": [" M src/old.c"],
                               "fingerprints": {"src/old.c": A}}}}
        # old.c 在基线里就是“已修改”，内容再变靠指纹抓到；数据层文件被排除
        out = asyncio.run(_stage_workspace_evidence(ctx, session))
        self.assertEqual(out, {"changes": ["src/a.cs", "src/old.c"], "unchecked": ""})
        self.assertEqual(session["meta"]["stage_baseline"]["entries"], [" M src/old.c"])

    def test_evidence_unchecked_is_explicit(self):
        # 没有本阶段快照（取证晚于动作）：留快照并如实说明，不当成“已核实未改”
        ctx, _ = _git_ctx([" M src/a.cs"])
        session = {"project": "p", "meta": {"stage": "verify"}}
        out = asyncio.run(_stage_workspace_evidence(ctx, session))
        self.assertEqual(out, {"changes": [], "unchecked": "no_baseline"})
        self.assertEqual(session["meta"]["stage_baseline"]["entries"], [" M src/a.cs"])
        # git 不可用
        ctx2, _ = _git_ctx([], git_exc=RuntimeError("exec down"))
        out = asyncio.run(_stage_workspace_evidence(ctx2, {
            "project": "p", "meta": {"stage": "verify",
                                     "stage_baseline": {"stage": "verify", "entries": []}}}))
        self.assertEqual(out, {"changes": [], "unchecked": "git_unavailable"})

    def test_route_run_captures_baseline_before_any_action(self):
        """主循环每轮开始先留快照；没有项目根的会话取不到证据也不报错。"""
        answers = [{"ok": True, "content": "{\"reply\": \"done\", \"summary\": \"S\"}"}]
        ctx, api, _ = make_ctx(answers)
        session = {"id": "s1", "project": "", "meta": {"stage": "understand"}}
        asyncio.run(_route_run(ctx, {"session": session, "messages": ARCHIVE,
                                     "tools": {}, "stage_contract": {}}))
        self.assertNotIn("stage_baseline", session["meta"])
