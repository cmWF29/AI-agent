"""Check cloud adapters end to end, credential secrecy, incremental idempotency, retry backoff, company isolation and access denial.

Use in-memory stubs or FakeProvider without external network access. Supply a base64-encoded 32-byte master key through the environment.
"""
import base64
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).parent))

from ai_new.modules.agent_common.boot.private._boot import _build as build  # noqa: E402
from ai_new.modules.agent_common.boot.private._context import Context  # noqa: E402
from _fixtures import stage, write_config  # noqa: E402


SECRET_MATERIAL = b"0" * 32
MASTER_KEY = base64.b64encode(SECRET_MATERIAL).decode()


def _global_caller():
    return {"scope": "global", "project": "", "ticket": "",
            "session": "admin-s1", "role": "admin"}


def _project_caller(project="p-demo"):
    return {"scope": "project", "project": project, "ticket": "",
            "session": "proj-s1", "role": "pm"}


from ai_new.modules.agent.cloud.private import _providers  # noqa: E402
from ai_new.modules.agent.cloud.private import _pure, _seal  # noqa: E402
class CloudTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = Path(cls.tmp.name)
        stage(root)
        write_config(root, {
            "server": {"host": "127.0.0.1", "port": 0, "token": "t"},
            "llm": {"base_url": "http://stub.local/v1", "api_key": "k", "model": "stub"},
            "tickets": {"stall_check": {"enabled": False}},
            "cloud": {"allowed_hosts": []},
        })
        os.environ["AI_NEW_DATA"] = str(root)
        os.environ["AI_NEW_SECRET_KEY"] = MASTER_KEY
        os.environ["AI_NEW_SECRET_KEY_FILE"] = str(root / "secrets.key")
        cls.ctx = Context(root)
        cls.loaded = build(cls.ctx)
        # 共享内存桩：远端状态跨多次同步运行保持，模拟真实提供方持久存储。
        cls.fake = _providers.FakeProvider()
        cls._orig_build = _providers.build
        _providers.build = lambda kind: cls.fake

    @classmethod
    def tearDownClass(cls):
        _providers.build = cls._orig_build
        os.environ.pop("AI_NEW_DATA", None)
        os.environ.pop("AI_NEW_SECRET_KEY", None)
        os.environ.pop("AI_NEW_SECRET_KEY_FILE", None)
        shutil.rmtree(cls.tmp.name, ignore_errors=True)

    # ---- 夹具 ----

    def setUp(self):
        # 每个用例独立远端内存桩：上一用例上传的对象不污染本用例的幂等/冲突判定。
        self.fake.store = {}
        self.fake.fail_times = 0
        self.fake.fail_keys = {}
        self.fake.attempts = 0
        self.fake.calls = []

    def _apply(self, res):
        effects = (res or {}).get("effects") or []
        if effects:
            self.ctx.runtime.apply({"effect": effects})

    def _save(self, pid, secret, caller=None, provider="stub", categories=None,
              company="co-a"):
        payload = {
            "id": pid, "company": company, "provider": provider,
            "endpoint": "https://oss.example.com/backup",
            "root_dir": "team-a",
            "credentials": {"access_key": secret},
            "categories": categories or ["knowledge"],
            "policy": {"max_attempts": 3, "backoff_base_s": 0, "backoff_cap_s": 0, "interval_s": 3600, "conflict_policy": "record", "max_body_bytes": 0},
            "caller": caller or _global_caller(),
        }
        res = self.ctx.api.call("cloud.profile_save", payload)
        self._apply(res)
        return res

    def _stage_local_file(self, text="云端同步测试正文"):
        self.ctx.api.call("store.write_text", {
            "module": "agent/knowledge", "path": "sync-probe.md", "text": text})

    # ---- 用例 ----

    def test_fake_provider_roundtrip_digest(self):
        fake = _providers.build("fake")
        body = b"roundtrip-body"
        put = fake.put(self.ctx, {"endpoint": "https://x"}, "k1", body)
        self.assertTrue(put["ok"])
        got = fake.get(self.ctx, {"endpoint": "https://x"}, "k1")
        self.assertTrue(got["ok"])
        self.assertEqual(got["data"], body)
        dig = self.ctx.api.call("codec.digest", {"text": body, "algorithm": "sha256"})
        self.assertEqual(got["digest"], dig["hex"])

    def test_save_profile_masks_and_no_secret_leak(self):
        secret = "tok-A-SECRET-9f3"
        res = self._save("p-leak", secret)
        self.assertTrue(res["ok"], res)
        view = res["view"]
        self.assertNotIn(secret, str(view))
        self.assertEqual(view["credentials"], {"access_key": _pure.REDACTED})

        state_row = self.ctx.api.call("store.read", {
            "module": "agent/cloud", "path": "state.yaml"})
        state_text = str(state_row.get("value"))
        self.assertNotIn(secret, state_text)
        self.assertIn("v1:", state_text)
        self.assertNotIn(MASTER_KEY, state_text)

        audit = self.ctx.api.call("cloud.audit_list", {"limit": 20})
        self.assertNotIn(secret, str(audit))
        self.assertNotIn(MASTER_KEY, str(audit))

    def test_sync_idempotent_second_run(self):
        self._save("p-idem", "secret-idem")
        self._stage_local_file()
        first = self.ctx.api.call("cloud.sync_run",
                                   {"id": "p-idem", "caller": _global_caller()})
        self._apply(first)
        self.assertTrue(first["ok"], first["ledger"])
        self.assertGreaterEqual(first["ledger"]["added"], 1)

        second = self.ctx.api.call("cloud.sync_run",
                                   {"id": "p-idem", "caller": _global_caller()})
        self._apply(second)
        self.assertTrue(second["ok"], second["ledger"])
        self.assertEqual(second["ledger"]["added"], 0)
        self.assertGreaterEqual(second["ledger"]["skipped"], 1)
        plan = self.ctx.api.call("cloud.sync_plan", {"id": "p-idem"})
        self.assertEqual(len(plan["plan"]["to_push"]), 0)

    def test_retry_then_success_and_backoff(self):
        self.fake.fail_times = 2
        self._save("p-retry", "secret-retry")
        self._stage_local_file()
        res = self.ctx.api.call("cloud.sync_run",
                                {"id": "p-retry", "caller": _global_caller()})
        self._apply(res)
        self.assertTrue(res["ok"], res["ledger"])
        self.assertGreaterEqual(self.fake.attempts, 3)
        self.assertEqual(res["ledger"]["failed_count"], 0)
        self.assertEqual(res["ledger"]["failed"], [])

        self.assertEqual(_pure.backoff_delay(0, 1, 30), 1)
        self.assertEqual(_pure.backoff_delay(1, 1, 30), 2)
        self.assertEqual(_pure.backoff_delay(2, 1, 30), 4)
        self.assertEqual(_pure.backoff_delay(10, 1, 30), 30)
        # 抖动值落在指数值与上限之间。
        jittered = _pure.backoff_jittered(2, 1, 30, ratio=0.5, fraction=0.5)
        self.assertGreaterEqual(jittered, 4)
        self.assertLessEqual(jittered, 30)

    def test_multi_profile_isolation(self):
        self._save("co-a", "tok-A-SECRET", company="acme-a")
        self._save("co-b", "tok-B-SECRET", company="acme-b")
        listing = self.ctx.api.call("cloud.profile_list", {})
        ids = {p["id"] for p in listing["items"]}
        self.assertTrue({"co-a", "co-b"} <= ids)

        state = self.ctx.api.call("store.read", {
            "module": "agent/cloud", "path": "state.yaml"})["value"]
        creds_a = state["profiles"]["co-a"]["credentials"]
        creds_b = state["profiles"]["co-b"]["credentials"]
        # 密封串按 AAD 绑定：A 的密封串不能用 B 的 profile 上下文解封。
        with self.assertRaises(_seal.SealError):
            _seal.open_map(self.ctx, creds_a, "co-b", "stub")
        with self.assertRaises(_seal.SealError):
            _seal.open_map(self.ctx, creds_b, "co-a", "stub")
        # 正确上下文可解封，且两家明文互不串扰。
        self.assertEqual(_seal.open_map(self.ctx, creds_a, "co-a", "stub")["access_key"],
                         "tok-A-SECRET")
        self.assertEqual(_seal.open_map(self.ctx, creds_b, "co-b", "stub")["access_key"],
                         "tok-B-SECRET")

        a = self.ctx.api.call("cloud.profile_get", {"id": "co-a"})["view"]
        b = self.ctx.api.call("cloud.profile_get", {"id": "co-b"})["view"]
        self.assertNotIn("tok-B-SECRET", str(a))
        self.assertNotIn("tok-A-SECRET", str(b))
        self.assertEqual(a["company"], "acme-a")
        self.assertEqual(b["company"], "acme-b")

        switched = self.ctx.api.call("cloud.profile_switch", {
            "id": "co-b", "caller": _global_caller()})
        self._apply(switched)
        status = self.ctx.api.call("cloud.status", {})
        self.assertEqual(status["profile"]["id"], "co-b")
        self.assertEqual(set(status.keys()), {"profile", "last_run", "pending"})

    def test_project_role_config_denied(self):
        caller = _project_caller()
        denied = self.ctx.api.call("cloud.profile_save", {
            "id": "x", "company": "acme", "provider": "stub",
            "endpoint": "https://x.example.com",
            "credentials": {"k": "v"}, "categories": ["knowledge"], "caller": caller})
        self.assertFalse(denied["ok"])
        self.assertEqual(denied["code"], "forbidden_scope")

        denied_switch = self.ctx.api.call("cloud.profile_switch", {
            "id": "co-b", "caller": caller})
        self.assertEqual(denied_switch["code"], "forbidden_scope")

        denied_run = self.ctx.api.call("cloud.sync_run", {"caller": caller})
        self.assertEqual(denied_run["code"], "forbidden_scope")
        for route in ("cloud.profile_delete", "cloud.connection_test",
                      "cloud.probe_roundtrip"):
            self.assertEqual(self.ctx.api.call(route, {"id": "co-b", "caller": caller})["code"],
                             "forbidden_scope")
        self.assertTrue(self.ctx.api.call("cloud.providers", {})["items"])

        read = self.ctx.api.call("cloud.status", {})
        self.assertEqual(set(read.keys()), {"profile", "last_run", "pending"})
        # 项目注册表存在 p-demo 时返回纳入态；未知/空项目按需求 not_found/404，不补默认。
        self.ctx.runtime.apply({"effect": [{
            "kind": "write", "module": "agent/projects", "path": "p-demo.yaml",
            "value": {"id": "p-demo", "name": "demo"}}]})
        proj = self.ctx.api.call("cloud.project_status", {"project": "p-demo"})
        self.assertIn("included", proj)
        self.assertTrue(proj["included"])
        unknown = self.ctx.api.call("cloud.project_status", {"project": "p-ghost"})
        self.assertEqual(unknown["code"], "not_found")
        self.assertEqual(unknown["status"], 404)
        empty = self.ctx.api.call("cloud.project_status", {"project": ""})
        self.assertEqual(empty["code"], "not_found")
        self.assertEqual(empty["status"], 404)

    def test_conflict_remote_not_overwritten(self):
        self._save("p-conflict", "secret-conflict")
        self._stage_local_file("冲突前正文")
        first = self.ctx.api.call("cloud.sync_run",
                                  {"id": "p-conflict", "caller": _global_caller()})
        self._apply(first)
        self.assertTrue(first["ok"])

        # 模拟远端被外部改动：远端摘要与上次推送不一致。
        rel = next(iter(self.fake.store))
        self.fake.store[rel] = {"data": b"remote-external", "digest": "remote-changed",
                                "size": 15}

        second = self.ctx.api.call("cloud.sync_run",
                                   {"id": "p-conflict", "caller": _global_caller()})
        self._apply(second)
        self.assertEqual(second["ledger"]["conflicts"], 1)
        self.assertEqual(second["ledger"]["failed_count"], 0)
        # 远端未被覆盖：摘要仍是外部改动后的值。
        self.assertEqual(self.fake.store[rel]["digest"], "remote-changed")

    def test_profile_route_errors_and_delete(self):
        """配置路由的拒绝/更新/删除分支：非法端点、空凭证、沿用旧凭证、未知 id、删默认。"""
        bad = self._save("p-bad", "s", provider="stub")
        self.assertTrue(bad["ok"])
        # 保存时端点非法：拒绝并留 deny 审计，不落 profile。
        state = self._state()
        state["profiles"] = {}
        state["active"] = ""
        self._write_state(state)
        payload = {"id": "p-bad-ep", "company": "acme", "provider": "stub",
                   "endpoint": "file:///etc/passwd", "categories": ["knowledge"],
                   "policy": {"interval_s": 3600, "max_attempts": 3, "backoff_base_s": 0,
                              "backoff_cap_s": 0, "conflict_policy": "record",
                              "max_body_bytes": 0},
                   "credentials": {"k": "v"}, "caller": _global_caller()}
        res = self.ctx.api.call("cloud.profile_save", payload)
        self.assertFalse(res["ok"])
        self.assertEqual(res["code"], "bad_scheme")
        self.assertTrue(res["effects"])
        # 新 profile 不带凭证：拒绝。
        payload.pop("credentials")
        payload["endpoint"] = "https://oss.example.com/backup"
        res = self.ctx.api.call("cloud.profile_save", payload)
        self.assertEqual(res["code"], "bad_credentials")
        # 已存在 profile 不带凭证：沿用旧密封凭证，不报错。
        first = self._save("p-reuse", "secret-reuse")
        self.assertTrue(first["ok"], first)
        reuse = self.ctx.api.call("cloud.profile_save", {
            "id": "p-reuse", "company": "co-a", "provider": "stub",
            "endpoint": "https://oss.example.com/backup", "root_dir": "team-a",
            "policy": {"interval_s": 3600, "max_attempts": 3, "backoff_base_s": 0,
                       "backoff_cap_s": 0, "conflict_policy": "record",
                       "max_body_bytes": 0},
            "categories": ["knowledge"], "caller": _global_caller()})
        self.assertTrue(reuse["ok"], reuse)
        # 空字符串凭证等价于未传。
        empty = self.ctx.api.call("cloud.profile_save", {
            "id": "p-reuse", "company": "co-a", "provider": "stub",
            "endpoint": "https://oss.example.com/backup", "root_dir": "team-a",
            "credentials": {"access_key": "   "}, "categories": ["knowledge"],
            "policy": {"interval_s": 3600, "max_attempts": 3, "backoff_base_s": 0,
                       "backoff_cap_s": 0, "conflict_policy": "record",
                       "max_body_bytes": 0},
            "caller": _global_caller()})
        self.assertEqual(empty["code"], "bad_credentials")
        self.assertEqual(self.ctx.api.call("cloud.profile_get", {"id": "nope"})["code"],
                         "not_found")
        self.assertEqual(self.ctx.api.call("cloud.profile_switch", {
            "id": "nope", "caller": _global_caller()})["code"], "not_found")
        deleted = self.ctx.api.call("cloud.profile_delete", {
            "id": "p-reuse", "caller": _global_caller()})
        self.assertTrue(deleted["ok"], deleted)
        self._apply(deleted)
        self.assertEqual(self.ctx.api.call("cloud.profile_switch", {
            "id": "nope", "caller": _global_caller()})["code"], "not_found")
        self.assertEqual(self.ctx.api.call("cloud.profile_delete", {
            "id": "nope", "caller": _global_caller()})["code"], "not_found")
        state = self._state()
        self.assertEqual(state["active"], "")

    def test_connection_and_probe_paths(self):
        """连通/往返：未知 id、端点复检、密封失败、提供方错误、体积上限、成功。"""
        # 无 profile：connection/probe 均为 no_profile/400（需求 Q.fail.codes）。
        conn_missing = self.ctx.api.call("cloud.connection_test", {
            "id": "nope", "caller": _global_caller()})
        self.assertEqual(conn_missing["code"], "no_profile")
        self.assertEqual(conn_missing["status"], 400)
        probe_missing = self.ctx.api.call("cloud.probe_roundtrip", {
            "id": "nope", "caller": _global_caller()})
        self.assertEqual(probe_missing["code"], "no_profile")
        self.assertEqual(probe_missing["status"], 400)
        res = self._save("p-conn", "secret-conn")
        self.assertTrue(res["ok"])
        good = self.ctx.api.call("cloud.connection_test", {
            "id": "p-conn", "caller": _global_caller()})
        self.assertTrue(good["ok"], good)
        # 运行时端点复检：配置/档案被改成非法协议。
        state = self._state()
        state["profiles"]["p-conn"]["endpoint"] = "file:///etc/passwd"
        self._write_state(state)
        bad = self.ctx.api.call("cloud.connection_test", {
            "id": "p-conn", "caller": _global_caller()})
        self.assertEqual(bad["code"], "bad_scheme")
        bad = self.ctx.api.call("cloud.probe_roundtrip", {
            "id": "p-conn", "caller": _global_caller()})
        self.assertEqual(bad["code"], "bad_scheme")
        # 恢复合法端点后凭证损坏：密封层失败显式 500。
        state = self._state()
        state["profiles"]["p-conn"]["endpoint"] = "https://oss.example.com/backup"
        state["profiles"]["p-conn"]["credentials"] = {"access_key": "v1:broken:bad"}
        self._write_state(state)
        sealed = self.ctx.api.call("cloud.connection_test", {
            "id": "p-conn", "caller": _global_caller()})
        self.assertEqual(sealed["status"], 500)
        # 提供方抛错：错误码透传并留审计。先拿回合法密封凭证。
        self._save("p-conn", "secret-conn")
        orig = self.fake.test_connection
        self.fake.test_connection = lambda *a, **k: (_ for _ in ()).throw(
            _providers.ProviderError("provider_down", "down"))
        try:
            down = self.ctx.api.call("cloud.connection_test", {
                "id": "p-conn", "caller": _global_caller()})
        finally:
            self.fake.test_connection = orig
        # 上游 ProviderError 统一归一为 connect_failed/502（需求 Q.fail.codes），
        # 原始错误码进 detail，审计 deny 效果保留。
        self.assertEqual(down["code"], "connect_failed")
        self.assertEqual(down["status"], 502)
        self.assertEqual(down["detail"], "provider_down")
        self.assertIsInstance(down["latency_ms"], (int, float))
        self.assertTrue(down["effects"])
        # 重新保存拿回合法凭证后，往返成功；体积上限命中拒绝。
        self._save("p-probe", "secret-probe")
        ok = self.ctx.api.call("cloud.probe_roundtrip", {
            "id": "p-probe", "caller": _global_caller()})
        self.assertTrue(ok["verified"], ok)
        # Q.data.shape：wrote/read_back/match 三键齐备且为真。
        self.assertTrue(ok["wrote"])
        self.assertTrue(ok["read_back"])
        self.assertTrue(ok["match"])
        self.assertEqual(ok["probe_key"], "cloud-probe/" + ok["probe_key"].split("/")[-1])
        state = self._state()
        state["profiles"]["p-probe"]["policy"] = {"max_body_bytes": 1}
        self._write_state(state)
        big = self.ctx.api.call("cloud.probe_roundtrip", {
            "id": "p-probe", "caller": _global_caller()})
        self.assertEqual(big["code"], "body_too_large")
        # 上传阶段失败：显式 stage=put，不进入下载。
        state = self._state()
        state["profiles"]["p-probe"]["policy"] = {}
        self._write_state(state)
        self.fake.fail_times = 99
        put_fail = self.ctx.api.call("cloud.probe_roundtrip", {
            "id": "p-probe", "caller": _global_caller()})
        self.assertEqual(put_fail["stage"], "put")
        self.assertFalse(put_fail["verified"])
        self.assertFalse(put_fail["wrote"])
        self.assertFalse(put_fail["read_back"])
        self.assertFalse(put_fail["match"])

    # ---- cloud-audit-list：四要素成形 + 凭证反向断言（需求 L3/L20、Q.act.post/Q.data.shape）----

    def test_audit_list_shapes_four_fields_and_strips_credentials(self):
        secret = "REAL-SECRET-VALUE-9f3"
        lines = [
            json.dumps({
                "at": "2026-12-11T10:00:00+08:00",
                "caller_scope": "global", "caller_session": "admin-s1",
                "role": "admin", "action": "profile_save",
                "target_id": "p-audit", "decision": "allow", "reason": "saved",
            }, ensure_ascii=False),
            # 遗留/被污染的原始行：凭证类字段与真实 secret 必须在成形时被结构性剔除。
            json.dumps({
                "at": "2026-12-11T10:01:00+08:00",
                "role": "admin", "action": "profile_save",
                "credentials": {"access_key": "AKIA-REAL-SECRET-0001",
                                "secret_key": secret},
                "access_key": "AKIA-REAL-SECRET-0001",
                "secret": secret, "password": "REAL-PW-777",
                "token": "REAL-TOKEN-888",
            }, ensure_ascii=False),
        ]
        # 用 write_text 逐字覆盖（kind=write 会把 JSON 字符串当结构化值重序列化）。
        self.ctx.runtime.apply({"effect": [{
            "kind": "write_text", "module": "agent/cloud", "path": "audit.jsonl",
            "text": "\n".join(lines) + "\n"}]})
        audit = self.ctx.api.call("cloud.audit_list", {"limit": 50})
        items = audit["items"]
        self.assertEqual(len(items), 2)
        # 审计一律新→旧：文件里后写的 10:01 行在前。
        self.assertEqual([i["at"] for i in items],
                         ["2026-12-11T10:01:00+08:00", "2026-12-11T10:00:00+08:00"])
        # 每条 item 严格只有需求声明的四个键。
        for item in items:
            self.assertEqual(set(item.keys()), {"at", "actor", "action", "detail"})
        by_at = {item["at"]: item for item in items}
        normal = by_at["2026-12-11T10:00:00+08:00"]
        leaked = by_at["2026-12-11T10:01:00+08:00"]
        self.assertEqual(normal["action"], "profile_save")
        self.assertIn("admin", normal["actor"])
        self.assertIn("scope=global", normal["actor"])
        self.assertIn("session=admin-s1", normal["actor"])
        self.assertIn("target=p-audit", normal["detail"])
        self.assertIn("decision=allow", normal["detail"])
        self.assertIn("reason=saved", normal["detail"])
        # 真实 secret 与凭证字段名不可能出现在出参（反向断言）。
        dumped = json.dumps(items, ensure_ascii=False)
        for forbidden in (secret, "AKIA-REAL-SECRET-0001", "REAL-PW-777",
                          "REAL-TOKEN-888", "credentials", "secret_key",
                          "access_key", "password", "token"):
            self.assertNotIn(forbidden, dumped)
        # 凭证行仍成形为四要素：合法主体 role 保留，凭证字段被剔除；无结果/原因则 detail 为空。
        self.assertEqual(leaked["action"], "profile_save")
        self.assertEqual(leaked["actor"], "admin")
        self.assertEqual(leaked["detail"], "")

    def test_shape_audit_entry_pure_allowlist(self):
        shaped = _pure.shape_audit_entry({
            "at": "t", "role": "admin", "caller_scope": "global",
            "caller_session": "s", "action": "x", "target_id": "k",
            "decision": "allow", "reason": "ok",
            "credentials": {"secret_key": "SHOULD-NOT-APPEAR"},
            "secret": "SHOULD-NOT-APPEAR",
        })
        self.assertEqual(set(shaped.keys()), {"at", "actor", "action", "detail"})
        self.assertNotIn("SHOULD-NOT-APPEAR", json.dumps(shaped))
        # 非 dict / 缺字段归一为空串，不抛异常。
        self.assertEqual(_pure.shape_audit_entry(None),
                         {"at": "", "actor": "", "action": "", "detail": ""})
        self.assertEqual(_pure.shape_audit_entry({"at": 1})["at"], 1)
        minimal = _pure.shape_audit_entry({"action": "x"})
        self.assertEqual(minimal["actor"], "")
        self.assertEqual(minimal["detail"], "")

    # ---- cloud-probe-roundtrip：异常/中断/并发路径探针用后即删（需求 L3/L22）----

    def _install_delete_recorder(self):
        calls = []
        orig = self.fake.delete

        def record(ctx, profile, key):
            calls.append(key)
            return orig(ctx, profile, key)

        self.fake.delete = record
        return calls, orig

    def test_probe_roundtrip_cleans_when_get_raises(self):
        pid = "p-probe-getexc"
        self._save(pid, "secret-probe")
        delete_keys, orig_delete = self._install_delete_recorder()
        orig_get = self.fake.get
        self.fake.get = lambda *a, **k: (_ for _ in ()).throw(
            _providers.ProviderError("get_boom", "download failed"))
        try:
            res = self.ctx.api.call("cloud.probe_roundtrip", {
                "id": pid, "caller": _global_caller()})
        finally:
            self.fake.get = orig_get
            self.fake.delete = orig_delete
        # 主流程错误码原样返回，未被补删掩盖。
        self.assertFalse(res["ok"])
        self.assertEqual(res["code"], "get_boom")
        # 补删被调用且远端探针已不存在。
        self.assertEqual(len(delete_keys), 1)
        self.assertTrue(delete_keys[0].startswith("cloud-probe/"))
        self.assertFalse(any(k.startswith("cloud-probe/") for k in self.fake.store))

    def test_probe_roundtrip_cleanup_failure_keeps_original_code(self):
        pid = "p-probe-mask"
        self._save(pid, "secret-probe")
        delete_calls, orig_delete = self._install_delete_recorder()
        orig_get = self.fake.get
        self.fake.get = lambda *a, **k: (_ for _ in ()).throw(
            _providers.ProviderError("get_boom", "download failed"))

        def delete_boom(ctx, profile, key):
            delete_calls.append(key)
            raise _providers.ProviderError("delete_boom", "cleanup failed")

        self.fake.delete = delete_boom
        try:
            res = self.ctx.api.call("cloud.probe_roundtrip", {
                "id": pid, "caller": _global_caller()})
        finally:
            self.fake.get = orig_get
            self.fake.delete = orig_delete
        # get 是原始错误；补删 delete_boom 不得顶替错误码。
        self.assertEqual(res["code"], "get_boom")
        self.assertEqual(res["status"], 500)
        self.assertEqual(len(delete_calls), 1)

    def test_probe_roundtrip_delete_raises_still_attempted(self):
        pid = "p-probe-delraise"
        self._save(pid, "secret-probe")
        delete_calls, orig_delete = self._install_delete_recorder()

        def delete_boom(ctx, profile, key):
            delete_calls.append(key)
            raise _providers.ProviderError("delete_boom", "cleanup failed")

        self.fake.delete = delete_boom
        try:
            res = self.ctx.api.call("cloud.probe_roundtrip", {
                "id": pid, "caller": _global_caller()})
        finally:
            self.fake.delete = orig_delete
        # 主往返成功；清理异常被兜底吞掉，不向外抛，删除动作确有尝试（调用次数证据）。
        self.assertTrue(res["verified"], res)
        self.assertEqual(len(delete_calls), 1)
        self.assertTrue(delete_calls[0].startswith("cloud-probe/"))

    def test_probe_roundtrip_reentry_after_interruption_cleans(self):
        pid = "p-probe-reentry"
        self._save(pid, "secret-probe")
        delete_keys, orig_delete = self._install_delete_recorder()
        orig_get = self.fake.get
        self.fake.get = lambda *a, **k: (_ for _ in ()).throw(
            _providers.ProviderError("get_boom", "interrupted"))
        try:
            first = self.ctx.api.call("cloud.probe_roundtrip", {
                "id": pid, "caller": _global_caller()})
        finally:
            self.fake.get = orig_get
        self.assertEqual(first["code"], "get_boom")
        self.assertEqual(len(delete_keys), 1)
        self.assertFalse(any(k.startswith("cloud-probe/") for k in self.fake.store))
        # 中断后重入：第二次往返成功，自身探针同样被清理，无残留。
        second = self.ctx.api.call("cloud.probe_roundtrip", {
            "id": pid, "caller": _global_caller()})
        self.assertTrue(second["verified"], second)
        self.assertEqual(len(delete_keys), 2)
        self.assertFalse(any(k.startswith("cloud-probe/") for k in self.fake.store))
        self.fake.delete = orig_delete

    def test_probe_roundtrip_concurrent_calls_all_cleaned(self):
        pid = "p-probe-conc"
        self._save(pid, "secret-probe")
        delete_keys, orig_delete = self._install_delete_recorder()
        errors, results = [], []
        barrier = threading.Barrier(8)

        def worker():
            try:
                barrier.wait()
                results.append(self.ctx.api.call("cloud.probe_roundtrip", {
                    "id": pid, "caller": _global_caller()}))
            except Exception as exc:  # 汇总到主线程断言
                errors.append(exc)

        threads = [threading.Thread(target=worker) for _ in range(8)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.fake.delete = orig_delete
        self.assertFalse(errors, [str(e) for e in errors])
        self.assertEqual(len(results), 8)
        self.assertTrue(all(r.get("verified") for r in results), results)
        # 每个并发探针都恰好补删一次，远端无 cloud-probe 残留。
        self.assertEqual(len(delete_keys), 8)
        self.assertFalse(any(k.startswith("cloud-probe/") for k in self.fake.store))

    def test_sync_edges_and_prune(self):
        """同步边界：无 profile、远端清单来源、清单损坏、重试耗尽、prune 删除与阻断、清单写失败。"""
        self.assertEqual(self.ctx.api.call("cloud.sync_plan", {"id": "nope"})["code"],
                         "not_found")
        self.assertEqual(self.ctx.api.call("cloud.sync_run", {
            "id": "nope", "caller": _global_caller()})["code"], "not_found")
        self._save("p-sync", "secret-sync")
        self._stage_local_file("第一版")
        first = self.ctx.api.call("cloud.sync_run", {
            "id": "p-sync", "caller": _global_caller()})
        self._apply(first)
        self.assertTrue(first["ok"], first["ledger"])
        plan = self.ctx.api.call("cloud.sync_plan", {"id": "p-sync"})
        self.assertEqual(plan["plan"]["manifest_source"], "remote")
        # 远端清单损坏：计划回退本地缓存并标注错误。
        self.fake.store["_hive/manifest.json"]["data"] = b"{bad json"
        plan = self.ctx.api.call("cloud.sync_plan", {"id": "p-sync"})
        self.assertIn("remote_error", plan["plan"])
        # 清单写失败：对象成功但提交点失败，本轮不算成功。
        self.fake.store.pop("_hive/manifest.json")
        self.fake.fail_keys["_hive/manifest.json"] = 99
        self._stage_local_file("第二版")
        mf = self.ctx.api.call("cloud.sync_run", {
            "id": "p-sync", "caller": _global_caller()})
        self._apply(mf)
        self.assertFalse(mf["ok"])
        self.assertEqual(mf["ledger"]["manifest_error"], "transient")
        self.assertEqual(mf["ledger"]["failed_count"], 0)
        self.fake.fail_keys.pop("_hive/manifest.json", None)
        # 本地删除 + 默认不 prune：计划暴露待删，run 阻断。
        # 先修复远端清单再验证删除传播：清单缺失时计划会回退本地缓存，看不到远端残留对象。
        self.fake.fail_keys.clear()
        self.fake.fail_times = 0
        healed = self.ctx.api.call("cloud.sync_run", {
            "id": "p-sync", "caller": _global_caller(), "prune": True})
        self._apply(healed)
        self.assertTrue(healed["ok"], healed["ledger"])
        rm = self.ctx.api.call("store.remove", {"module": "agent/knowledge",
                                               "path": "sync-probe.md"})
        self.assertTrue(rm["removed"])
        plan = self.ctx.api.call("cloud.sync_plan", {"id": "p-sync"})
        self.assertTrue(plan["plan"]["to_delete"], plan)
        blocked = self.ctx.api.call("cloud.sync_run", {
            "id": "p-sync", "caller": _global_caller()})
        self._apply(blocked)
        self.assertFalse(blocked["ok"])
        self.assertEqual(blocked["ledger"]["reason"], "prune_required")
        pruned = self.ctx.api.call("cloud.sync_run", {
            "id": "p-sync", "caller": _global_caller(), "prune": True})
        self._apply(pruned)
        self.assertTrue(pruned["ok"], pruned["ledger"])
        self.assertGreaterEqual(pruned["ledger"]["deleted"], 1, pruned["ledger"])
        # 重试耗尽：每个对象都瞬态失败。
        self.fake.fail_times = 99
        self._stage_local_file("第三版")
        exhausted = self.ctx.api.call("cloud.sync_run", {
            "id": "p-sync", "caller": _global_caller()})
        self._apply(exhausted)
        self.assertFalse(exhausted["ok"])
        self.assertGreaterEqual(exhausted["ledger"]["failed_count"], 1)
        self.assertEqual(exhausted["ledger"]["reason"], "retry_exhausted")

    def test_resume_recovery_and_manifest_failure_guard(self):
        """断点续传：上次 pending 快照在本轮计划里恢复并优先重传。"""
        self._save("p-resume", "secret-resume")
        entry = {"rel": "knowledge/resume.md", "category": "knowledge",
                 "module": "agent/knowledge", "source_path": "resume.md",
                 "size": 5, "digest": "d", "mtime": 0}
        self.ctx.runtime.apply({"effect": [{
            "kind": "write", "module": "agent/cloud", "path": "resume/p-resume.yaml",
            "value": {"pending": ["knowledge/resume.md"], "done": [],
                      "entries": {"knowledge/resume.md": entry}, "updated": 0}}]})
        run = self.ctx.api.call("cloud.sync_run", {
            "id": "p-resume", "caller": _global_caller()})
        self._apply(run)
        self.assertTrue(run["ok"], run["ledger"])
        self.assertIn("knowledge/resume.md", self.fake.store)

    def _state(self):
        return self.ctx.api.call("store.read", {
            "module": "agent/cloud", "path": "state.yaml"}).get("value") or {}

    def _write_state(self, state):
        self.ctx.runtime.apply({"effect": [{
            "kind": "write", "module": "agent/cloud", "path": "state.yaml",
            "value": state}]})

    def test_seal_edges(self):
        """信封层：空明文、缺 crypto、格式不符、截断、篡改、密钥来源失败。"""
        with self.assertRaises(_seal.SealError) as cm:
            _seal.seal(self.ctx, "")
        self.assertEqual(cm.exception.code, "empty_secret")
        with self.assertRaises(_seal.SealError) as cm:
            _seal.open_sealed(self.ctx, "plain")
        self.assertEqual(cm.exception.code, "not_sealed")
        orig = _seal.AESGCM
        _seal.AESGCM = None
        try:
            for fn in (lambda: _seal.seal(self.ctx, "x"),
                       lambda: _seal.open_sealed(self.ctx, "v1:abc")):
                with self.assertRaises(_seal.SealError) as cm2:
                    fn()
                self.assertEqual(cm2.exception.code, "crypto_unavailable")
        finally:
            _seal.AESGCM = orig
        body = self.ctx.api.call("codec.base64_encode", {"text": b"x" * 12})["text"]
        with self.assertRaises(_seal.SealError) as cm3:
            _seal.open_sealed(self.ctx, _seal._PREFIX + ":" + body)
        self.assertEqual(cm3.exception.code, "seal_invalid")
        sealed = _seal.seal(self.ctx, "secret", "p1", "stub")
        with self.assertRaises(_seal.SealError):
            _seal.open_sealed(self.ctx, sealed, "p2", "stub")
        with self.assertRaises(_seal.SealError) as cm4:
            _seal._decode_key(self.ctx, "", "master_key_invalid")
        self.assertEqual(cm4.exception.code, "master_key_invalid")
        with self.assertRaises(_seal.SealError):
            _seal._decode_key(self.ctx, "YWJj", "master_key_invalid")
        with self.assertRaises(_seal.SealError) as cm5:
            _seal._read_key_file("/no/such/dir/key")
        self.assertEqual(cm5.exception.code, "master_key_missing")
        with tempfile.TemporaryDirectory() as d:
            blocked = Path(d, "blocked")
            blocked.write_text("not a directory", encoding="utf-8")
            with self.assertRaises(_seal.SealError):
                _seal._generate_key_file(self.ctx, str(blocked / "key"))
        self.assertTrue(_seal.is_sealed(sealed))
        self.assertFalse(_seal.is_sealed("v1"))

    def test_cloud_helper_edges_and_tools(self):
        """云端内部接缝：jitter 退化、mtime 异常、归档条目回读、远端清单损坏、工具注册。"""
        import ai_new.modules.agent.cloud as cloud_mod

        class BadApi:
            def call(self, name, payload, caller=None):
                if name == "codec.nonce":
                    return {"token": "t"}
                if name == "codec.digest":
                    return {"hex": "nothex"}
                raise OSError("boom")

        self.assertEqual(cloud_mod._jitter_fraction(type("C", (), {"api": BadApi()})()), 0.0)
        self.assertEqual(cloud_mod._mtime(type("C", (), {"api": BadApi()})(), "m", "p"), 0.0)

        class ArchiveApi:
            def call(self, name, payload, caller=None):
                if name == "archive.read_bytes":
                    return {"value": "YWJj"}
                if name == "codec.base64_decode_bytes":
                    return {"data": b"abc"}
                return {}

        self.assertEqual(cloud_mod._read_entry_bytes(
            type("C", (), {"api": ArchiveApi()})(),
            {"archived": True, "module": "m", "source_path": "p"}), b"abc")

        # 远端清单：损坏 JSON / 版本不符 / entries 非字典 / 非法键跳过。
        for data, expect in ((b"[]", "manifest_corrupt"),
                             (b'{"version": 9, "entries": {}}', "manifest_version"),
                             (b'{"version": 1, "entries": []}', "manifest_corrupt")):
            self.fake.store["_hive/manifest.json"] = {"data": data, "digest": "d", "size": len(data)}
            res = cloud_mod._remote_manifest(self.ctx, {"id": "p", "credentials": {}},
                                             self.fake, {})
            self.assertEqual(res.get("code"), expect, res)
        self.fake.store["_hive/manifest.json"] = {
            "data": b'{"version": 1, "entries": {"../x": {"digest": "d"}, "ok": {"digest": "d"}}}',
            "digest": "d", "size": 1}
        res = cloud_mod._remote_manifest(self.ctx, {"id": "p", "credentials": {}},
                                         self.fake, {})
        self.assertEqual(list(res["entries"]), ["ok"])

        # 可通过工具注册表调用，覆盖 _tool_fn/_session_caller。
        os.environ["AI_NEW_SECRET_KEY"] = MASTER_KEY
        cloud_mod._register_tools(self.ctx)
        out = cloud_mod._tool_fn("cloud.status")(self.ctx, {}, session={
            "id": "s", "project": "p", "ticket": "", "role": "cloud-configurer"})
        self.assertIn("profile", out)
        self.assertEqual(set(out.keys()), {"profile", "last_run", "pending"})
        caller = cloud_mod._session_caller({"id": "s", "project": "p", "ticket": "T",
                                            "role": "pm"})
        self.assertEqual(caller["scope"], "ticket")

        # 审计台账坏行跳过。
        self.ctx.runtime.apply({"effect": [{
            "kind": "write", "module": "agent/cloud", "path": "audit.jsonl",
            "value": "{bad\n{\"at\": 1}\n"}]})
        self.assertEqual(len(self.ctx.api.call("cloud.audit_list", {"limit": 5})["items"]), 1)

        # 已存在 profile 但显式传空凭证：拒绝并留审计。
        self._save("p-empty", "s")
        res = self.ctx.api.call("cloud.profile_save", {
            "id": "p-empty", "company": "co-a", "provider": "stub",
            "endpoint": "https://oss.example.com/backup", "root_dir": "team-a",
            "credentials": {"access_key": "  "}, "categories": ["knowledge"],
            "policy": {"interval_s": 3600, "max_attempts": 3, "backoff_base_s": 0,
                       "backoff_cap_s": 0, "conflict_policy": "record",
                       "max_body_bytes": 0},
            "caller": _global_caller()})
        self.assertEqual(res["code"], "bad_credentials")
    def test_profile_save_requires_explicit_policy(self):
        """需求没写 policy 默认值 → 代码不许兜底：缺键即 bad_policy/400，且不落盘。

        4026 年代初稿的 3600/3/1/30/record/0 是实现自选默认，属「纯函数无默认数据」的违例。
        """
        state = self._state()
        state["profiles"] = {}
        state["active"] = ""
        self._write_state(state)
        base = {"id": "p-nopolicy", "company": "co-a", "provider": "stub",
                "endpoint": "https://oss.example.com/backup", "root_dir": "team-a",
                "credentials": {"access_key": "s"}, "categories": ["knowledge"],
                "caller": _global_caller()}
        cases = [{}, {"interval_s": 3600}, {"interval_s": 3600, "max_attempts": 3,
                                           "backoff_base_s": 0, "backoff_cap_s": 0,
                                           "conflict_policy": "record"},
                 {"interval_s": -1, "max_attempts": 3, "backoff_base_s": 0,
                  "backoff_cap_s": 0, "conflict_policy": "record", "max_body_bytes": 0},
                 {"interval_s": "3600", "max_attempts": 3, "backoff_base_s": 0,
                  "backoff_cap_s": 0, "conflict_policy": "record", "max_body_bytes": 0}]
        for policy in cases:
            res = self.ctx.api.call("cloud.profile_save", dict(base, policy=policy))
            self.assertFalse(res["ok"], (policy, res))
            self.assertEqual(res["code"], "bad_policy", (policy, res))
            self.assertEqual(res["status"], 400)
            self._apply(res)
        self.assertEqual(self._state()["profiles"], {})
        # 给全了才通过
        ok = self.ctx.api.call("cloud.profile_save", dict(base, policy={
            "interval_s": 3600, "max_attempts": 3, "backoff_base_s": 0,
            "backoff_cap_s": 0, "conflict_policy": "record", "max_body_bytes": 0}))
        self.assertTrue(ok["ok"], ok)
        self._apply(ok)


if __name__ == "__main__":
    unittest.main(verbosity=2)
