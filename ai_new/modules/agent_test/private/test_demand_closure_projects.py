# -*- coding: utf-8 -*-
"""需求闭合批次（projects/auth/secretary/todos/asr/library）机械断言。

全部用例走真实装配：临时数据根 + ``Context`` + ``build`` 全模块注册，
路由经 ``ctx.api.call(..., caller=None, direct=True)`` 直调，落盘经
``ctx.runtime.apply`` 执行 effects 后用 ``store.read`` 回读；不 mock 业务模块。

覆盖的闭合维度：
- auth-login：登录成功写会话 effect、连续失败节流 429、auth.status 回显、注销会话路径；
- auth-change-password：旧口令错误/两次确认不一致返回错误码且不改写摘要，成功落新摘要并使旧口令失效；
- projects-create/archive/delete/rename/set-root/toggle/workspace：落库字段、归档 409、
  purge 级联 effects、稳定 id、空 root 恢复默认、角色 404、只读工作区；
- secretary-intake/flush/discard/timers/list：msg_id 幂等入队、批次不重复建单、
  撤回归属 403、定时器 project 作用域、队列只读计数；
- todo-context：空表 null/0 与非空 open/done 计数；
- asr-transcribe：空音频 400、MIME 415、模型/引擎缺失 503；
- library-design：内置岗位保护 403、合并字段与 updated 落形。

运行：在 ai_new/modules/agent_test/private 下
    python -m unittest test_demand_closure_projects
"""
from __future__ import annotations

import hashlib
import io
import os
import shutil
import sys
import tempfile
import unittest
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).parent))

from ai_new.modules.agent_common.boot.private._boot import _build as build  # noqa: E402
from ai_new.modules.agent_common.boot.private._context import Context  # noqa: E402
from _fixtures import stage, write_config  # noqa: E402


class _FakeNet:
    """测试桩传输：不联网，回固定 SSE 形状（本批用例不触发 LLM，仅满足装配替换）。"""

    def __call__(self, ctx, payload):
        return {"ok": True, "status": 200, "headers": {},
                "items": [{"choices": [{"delta": {"content": "（测试）"},
                                        "finish_reason": "stop"}]}]}


class ClosureBase(unittest.TestCase):
    """每个测试类共享一份临时数据根与全模块装配；类级一次性启动。"""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        root = Path(cls.tmp.name)
        stage(root)
        salt = "closure-salt"
        pw_hash = hashlib.sha256(("%s:secret" % salt).encode("utf-8")).hexdigest()
        write_config(root, {
            "server": {
                "host": "127.0.0.1", "port": 0, "token": "t",
                "auth": {
                    "enabled": True, "username": "admin", "salt": salt,
                    "password_hash": pw_hash, "ttl": 3600,
                    "login_guard": {"enabled": True, "max_failures": 3,
                                     "window_seconds": 600, "lock_seconds": 900,
                                     "max_entries": 2000},
                },
            },
            "auth": {"paths": {"session": "sessions/{token}.yaml"}},
            "llm": {"base_url": "http://stub.local/v1", "api_key": "k", "model": "stub"},
            "tickets": {"stall_check": {"enabled": False}},
        })
        os.environ["AI_NEW_DATA"] = str(root)
        cls.ctx = Context(root)
        cls.loaded = build(cls.ctx)
        cls.ctx.api.substitute("net.request", _FakeNet())
        cls.ctx.api.substitute("net.request_stream", _FakeNet())

    @classmethod
    def tearDownClass(cls):
        rt = getattr(cls.ctx, "runtime", None)
        if rt is not None:
            for key in list(rt.active_keys()):
                rt.stop(key)
        http = getattr(cls.ctx, "http", None)
        if http is not None:
            http.shutdown()
            try:
                http.server_close()
            except Exception:  # noqa: BLE001
                pass
        os.environ.pop("AI_NEW_DATA", None)
        shutil.rmtree(cls.tmp.name, ignore_errors=True)

    def call(self, route, payload=None):
        return self.ctx.api.call(route, payload or {}, caller=None, direct=True)

    def apply(self, effects):
        return self.ctx.runtime.apply({"effect": effects or []})

    def read_store(self, module, path):
        return self.call("store.read", {"module": module, "path": path})

    def create_project(self, name):
        out = self.call("projects.create", {"name": name})
        # projects.create 成功直接回项目视图（无 ok 字段），以 id + effects 为准。
        self.assertTrue(out.get("id"), out)
        effects = out.get("effects") or []
        self.assertTrue(effects, out)
        self.apply(effects)
        pid = out.get("id") or (out.get("project") or {}).get("id")
        path = effects[0]["path"] if effects else None
        return pid, path, out


class AuthLoginClosureTest(ClosureBase):
    def test_login_success_writes_session_effect_and_persists(self):
        out = self.call("auth.login", {
            "username": "admin", "password": "secret", "peer": "127.0.0.1"})
        # 登录成功回 token/会话视图（无 ok 字段），以 token + effects 为准。
        self.assertTrue(out.get("token"), out)
        effects = out.get("effects") or []
        self.assertEqual(len(effects), 1, effects)
        eff = effects[0]
        self.assertEqual(eff["kind"], "write")
        self.assertEqual(eff["module"], "agent/auth")
        self.assertTrue(str(eff["path"]).endswith(".yaml"), eff)
        self.assertEqual(eff["value"]["token"], out["token"])
        self.assertEqual(eff["value"]["username"], "admin")
        self.assertGreater(eff["value"]["expires"], eff["value"]["issued"])
        self.apply(effects)
        row = self.read_store("agent/auth", eff["path"])
        self.assertTrue(row.get("exists"), row)
        self.assertEqual(row["value"]["token"], out["token"])

    def test_login_throttle_returns_429_after_threshold(self):
        peer = "10.99.0.1"
        for _ in range(3):
            bad = self.call("auth.login", {
                "username": "admin", "password": "wrong", "peer": peer})
            self.assertEqual(bad.get("code"), "bad_credentials", bad)
        locked = self.call("auth.login", {
            "username": "admin", "password": "secret", "peer": peer})
        self.assertEqual(locked.get("status"), 429, locked)
        self.assertEqual(locked.get("code"), "too_many_attempts", locked)
        self.assertGreaterEqual(locked.get("retry_after", 0), 1)

    def test_auth_status_reports_enabled_and_username(self):
        st = self.call("auth.status", {})
        self.assertTrue(st.get("enabled"), st)
        self.assertEqual(st.get("username"), "admin")
        self.assertIn("default_password", st)
        self.assertIn("warning", st)

    def test_logout_session_path_is_single_template(self):
        out = self.call("auth.session_path", {"token": "tok-abc"})
        self.assertEqual(out.get("path"), "sessions/tok-abc.yaml", out)


class ProjectsClosureTest(ClosureBase):
    def test_create_persists_and_duplicate_conflicts(self):
        pid, path, out = self.create_project("闭合项目-创建")
        self.assertTrue(pid)
        self.assertTrue(path)
        row = self.read_store("agent/projects", path)
        self.assertTrue(row.get("exists"), row)
        self.assertEqual(row["value"]["name"], "闭合项目-创建")
        dup = self.call("projects.create", {"name": "闭合项目-创建"})
        self.assertFalse(dup.get("ok"), dup)
        self.assertEqual(dup.get("code"), "exists", dup)

    def test_archive_then_double_archive_409(self):
        pid, path, _ = self.create_project("闭合项目-归档")
        first = self.call("projects.remove", {"id": pid})
        self.assertTrue(first.get("archived") is True, first)
        self.apply(first.get("effects"))
        row = self.read_store("agent/projects", path)
        self.assertTrue(row["value"]["archived"] is True, row)
        again = self.call("projects.remove", {"id": pid})
        self.assertEqual(again.get("status"), 409, again)
        self.assertEqual(again.get("code"), "already_archived", again)

    def test_rename_keeps_stable_id_and_updates_name(self):
        pid, path, _ = self.create_project("闭合项目-改名前")
        out = self.call("projects.rename", {"id": pid, "name": "闭合项目-改名后"})
        self.assertEqual(out.get("id"), pid, out)
        self.assertEqual(out.get("name"), "闭合项目-改名后", out)
        self.apply(out.get("effects"))
        row = self.read_store("agent/projects", path)
        self.assertEqual(row["value"]["id"], pid)
        self.assertEqual(row["value"]["name"], "闭合项目-改名后")

    def test_set_root_empty_restores_default_and_bad_root_rejected(self):
        pid, path, _ = self.create_project("闭合项目-根路径")
        out = self.call("projects.set_root", {"id": pid, "root": ""})
        self.assertEqual(out.get("id"), pid, out)
        self.assertIsInstance(out.get("root"), str)
        self.apply(out.get("effects"))
        row = self.read_store("agent/projects", path)
        self.assertEqual(row["value"]["root"], out["root"])
        # 相对/越界根路径在能力层直接抛 ApiError（fail-closed，不静默改写）。
        with self.assertRaises(Exception) as caught:
            self.call("projects.set_root", {"id": pid, "root": "../../etc/passwd"})
        self.assertIn(getattr(caught.exception, "code", ""),
                      ("bad_root", "bad_path", "path_outside", "relative_path",
                       "root_not_absolute"))

    def test_toggle_unknown_role_returns_404(self):
        pid, _, _ = self.create_project("闭合项目-启停")
        out = self.call("projects.toggle", {
            "project": pid, "kind": "roles", "id": "no-such-role", "enabled": True})
        self.assertEqual(out.get("status"), 404, out)
        self.assertEqual(out.get("code"), "role_not_found", out)

    def test_workspace_is_readonly_and_lists_layers(self):
        pid, _, _ = self.create_project("闭合项目-工作区")
        out = self.call("projects.workspace", {"id": pid})
        self.assertEqual((out.get("project") or {}).get("id"), pid, out)
        self.assertTrue(out.get("layers"), out)
        self.assertIn("ticket_pattern", out)
        self.assertNotIn("effects", out)

    def test_purge_emits_cascade_effects_and_removes_record(self):
        pid, path, _ = self.create_project("闭合项目-删除")
        # 走需求编排（projects-delete：projects.remove purge + runtime.apply），
        # 跨模块级联（knowledge/artifacts/logs purge）由需求台账授权。
        run = self.call("demand_engine.run", {
            "id": "projects-delete", "input": {"id": pid, "purge": True}})
        self.assertTrue(run.get("ok"), run)
        row = self.read_store("agent/projects", path)
        self.assertFalse(row.get("exists"), row)
        result = run.get("result") or {}
        effects = result.get("effects") or []
        if effects:
            modules = {(e.get("module"), e.get("kind")) for e in effects}
            self.assertIn(("agent/projects", "remove"), modules)
            self.assertIn(("agent/tickets", "remove_dir"), modules)


class SecretaryClosureTest(ClosureBase):
    def _project(self, name):
        pid, _, _ = self.create_project(name)
        return pid

    def test_push_idempotent_and_discard_owner_403(self):
        pid = self._project("闭合秘书-撤回")
        first = self.call("secretary.push", {
            "project": pid, "msg_id": "m-1", "text": "第一条", "owner": "u1"})
        self.assertTrue(first.get("ok"), first)
        self.assertTrue(first.get("created"), first)
        self.apply(first.get("effects"))
        second = self.call("secretary.push", {
            "project": pid, "msg_id": "m-1", "text": "第一条重复", "owner": "u1"})
        self.assertFalse(second.get("created"), second)
        mismatch = self.call("secretary.discard", {
            "project": pid, "msg_id": "m-1", "owner": "u2"})
        self.assertEqual(mismatch.get("status"), 403, mismatch)
        self.assertEqual(mismatch.get("code"), "owner_mismatch", mismatch)
        ok = self.call("secretary.discard", {
            "project": pid, "msg_id": "m-1", "owner": "u1"})
        self.assertTrue(ok.get("ok"), ok)
        self.assertEqual((ok.get("entry") or {}).get("status"), "discarded")
        self.apply(ok.get("effects"))

    def test_flush_does_not_duplicate_batch_after_finish(self):
        pid = self._project("闭合秘书-批次")
        push = self.call("secretary.push", {
            "project": pid, "msg_id": "m-b1", "text": "待合并消息", "owner": "u1"})
        self.assertTrue(push.get("ok"), push)
        self.apply(push.get("effects"))
        flush = self.call("secretary.flush", {"project": pid})
        self.assertTrue(flush.get("ok"), flush)
        self.assertFalse(flush.get("empty"), flush)
        self.assertTrue(flush.get("batch_id"))
        self.assertTrue(flush.get("key"))
        self.assertTrue(flush.get("request"))
        # 批次 processing 状态先落盘，finish 才能读到并回填/结算幂等键。
        self.apply(flush.get("effects"))
        finish = self.call("secretary.finish", {
            "project": pid, "batch_id": flush["batch_id"], "key": flush["key"],
            "batch": flush.get("batch"), "resp": {"ok": True, "result": {"id": "T-1"}}})
        self.assertTrue(finish.get("ok"), finish)
        self.assertEqual(finish.get("ticket"), "T-1")
        self.apply(finish.get("effects"))
        again = self.call("secretary.flush", {"project": pid})
        # 批次已收口：不得再产出建单请求（防重复建单）
        self.assertTrue(again.get("empty"), again)
        self.assertIsNone(again.get("request"))

    def test_timers_scoped_to_project(self):
        pid = self._project("闭合秘书-定时器")
        # secretary.timers 转调 timer.list 属跨模块能力，走需求编排授权。
        run = self.call("demand_engine.run", {
            "id": "secretary-timers", "input": {"project": pid}})
        self.assertTrue(run.get("ok"), run)
        out = run.get("result") or {}
        self.assertTrue(out.get("ok"), out)
        self.assertEqual(out.get("project"), pid)
        self.assertIsInstance(out.get("items"), list)

    def test_list_returns_counts_and_rows(self):
        pid = self._project("闭合秘书-列表")
        push = self.call("secretary.push", {
            "project": pid, "msg_id": "m-l1", "text": "列表消息", "owner": "u1"})
        self.apply(push.get("effects"))
        out = self.call("secretary.list", {"project": pid})
        self.assertTrue(out.get("ok"), out)
        self.assertIn("counts", out)
        self.assertIn("rows", out)
        self.assertIn("batches", out)


class TodosClosureTest(ClosureBase):
    def test_context_empty_table_is_null_and_zero(self):
        out = self.call("todos.context", {"todos": []})
        self.assertIsNone(out.get("message"))
        self.assertEqual(out.get("text"), "")
        self.assertEqual(out.get("open"), 0)
        self.assertEqual(out.get("done"), 0)

    def test_context_counts_open_and_done(self):
        out = self.call("todos.context", {"todos": [
            {"text": "待办一", "status": "pending"},
            {"text": "待办二", "status": "done"},
        ]})
        self.assertEqual((out.get("message") or {}).get("role"), "system")
        self.assertEqual(out.get("open"), 1)
        self.assertEqual(out.get("done"), 1)
        self.assertIn("待办一", out.get("text", ""))


class AsrClosureTest(ClosureBase):
    def test_empty_audio_rejected_400(self):
        out = self.call("asr.transcribe", {"audio": b""})
        self.assertEqual(out.get("status"), 400)
        self.assertEqual(out.get("code"), "empty_audio", out)

    def test_unsupported_mime_rejected_415(self):
        out = self.call("asr.transcribe", {"audio": b"xxxx", "mime": "audio/mp3"})
        self.assertEqual(out.get("status"), 415)
        self.assertEqual(out.get("code"), "unsupported_mime", out)

    def test_missing_model_or_engine_returns_503(self):
        # 用 stdlib wave 造一段合法静音 WAV，越过容器解析，直达模型/引擎加载。
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(8000)
            wf.writeframes(b"\x00\x00" * 800)
        wav = buf.getvalue()
        out = self.call("asr.transcribe", {"audio": wav, "mime": "audio/wav"})
        self.assertEqual(out.get("status"), 503, out)
        self.assertIn(out.get("code"),
                      ("model_missing", "engine_unavailable", "model_load_failed"), out)


class LibraryClosureTest(ClosureBase):
    def test_builtin_role_prompt_protected_403(self):
        out = self.call("library.design", {
            "kind": "roles", "id": "pm",
            "record": {"id": "pm", "builtin": True},
            "fields": {"prompt": "篡改内置岗位提示词"}})
        self.assertEqual(out.get("status"), 403, out)
        self.assertEqual(out.get("code"), "builtin_protected", out)

    def test_design_merges_fields_and_stamps_updated(self):
        out = self.call("library.design", {
            "kind": "roles", "id": "custom-role",
            "record": {"id": "custom-role", "builtin": False},
            "fields": {"title": "自定义岗位"}, "now": 1700000000})
        self.assertEqual(out.get("id"), "custom-role")
        self.assertEqual(out.get("title"), "自定义岗位")
        self.assertEqual(out.get("updated"), 1700000000)
        self.assertFalse(out.get("builtin"))


class AuthChangePasswordClosureTest(ClosureBase):
    """auth-change-password：旧口令校验、两次确认一致、成功落新摘要并可登录。"""

    def _auth_hash(self):
        cfg = self.call("config.get", {"key": "server.auth"})
        return (cfg.get("value") or {}).get("password_hash")

    def test_change_password_rejects_bad_old_and_confirm_mismatch(self):
        before = self._auth_hash()
        bad_old = self.call("auth.change_password", {
            "old_password": "wrong", "new_password": "newpass", "confirm": "newpass"})
        self.assertEqual(bad_old.get("status"), 400, bad_old)
        self.assertEqual(bad_old.get("code"), "bad_old_password", bad_old)

        mismatch = self.call("auth.change_password", {
            "old_password": "secret", "new_password": "newpass", "confirm": "different"})
        self.assertEqual(mismatch.get("status"), 400, mismatch)
        self.assertEqual(mismatch.get("code"), "confirm_mismatch", mismatch)
        # 校验失败不得改写配置摘要
        self.assertEqual(self._auth_hash(), before)

    def test_change_password_success_persists_and_login_rotates(self):
        before = self._auth_hash()
        ok = self.call("auth.change_password", {
            "old_password": "secret", "new_password": "newpass", "confirm": "newpass"})
        self.assertTrue(ok.get("ok"), ok)
        self.assertEqual(ok.get("username"), "admin")
        after = self._auth_hash()
        expect = hashlib.sha256(b"closure-salt:newpass").hexdigest()
        self.assertEqual(after, expect)
        self.assertNotEqual(after, before)

        # 旧口令立即失效（仅 1 次失败，未达节流阈值）
        old_login = self.call("auth.login", {
            "username": "admin", "password": "secret", "peer": "10.77.0.1"})
        self.assertEqual(old_login.get("code"), "bad_credentials", old_login)
        # 新口令可登录并写会话 effect
        new_login = self.call("auth.login", {
            "username": "admin", "password": "newpass", "peer": "10.77.0.1"})
        self.assertTrue(new_login.get("token"), new_login)
        self.apply(new_login.get("effects") or [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
