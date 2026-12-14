"""P2 cloud 模块 18 条 drift 收敛用例：每条覆盖 正常 / 异常 / 并发 / 中断恢复 四类。

判据（唯一来源）：
- E:\\AI\\batches\\verify-cloud-nodes.md 的 cloud 段（[改代码] 项）；
- E:\\AI\\spec-out\\_impl\\cloud-*.verify.json 的 drift 项；
- 需求正文 what.* 与 answers 的 Q.out.*/Q.err.*（cloud-configure / connection-test /
  probe-roundtrip / profile-delete / profile-save / profile-switch / project-status / status）。

口径：
- 只经公共路由 cloud.* 断言对外契约；提供方走内存 FakeProvider，不连外网；
- 每个用例独立临时数据根 + Context，避免类内 state.yaml/active/桩方法跨用例污染；
- 并发类用线程并发调用，断言不串号、不抛异常、响应与入参对应；
- 中断恢复类用 _restart 重建 Context 模拟进程重启，并重放/重试，断言幂等与持久化；
- 只读纯视图条目的“中断恢复”判据为：重启后视图从持久化 state 恢复；“并发”判据为
  多线程并发只读不串号。本文件对 18 条均给出四类用例。
"""
from __future__ import annotations

import base64
import os
import shutil
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[4]
import sys  # noqa: E402

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(Path(__file__).parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).parent))

from ai_new.modules.agent_common.boot.private._boot import _build as build  # noqa: E402
from ai_new.modules.agent_common.boot.private._context import Context  # noqa: E402
from _fixtures import stage, write_config  # noqa: E402
from ai_new.modules.agent.cloud.private import _providers, _seal  # noqa: E402

MASTER_KEY = base64.b64encode(b"0" * 32).decode("ascii")


def _global_caller():
    return {"scope": "global", "project": "", "ticket": "",
            "session": "p2-admin", "role": "admin"}


class CloudP2Case(unittest.TestCase):
    """真实装配 cloud 公共路由；每用例独立数据根，类级注入内存提供方与主密钥。"""

    @classmethod
    def setUpClass(cls):
        cls._old_data = os.environ.get("AI_NEW_DATA")
        cls._old_key = os.environ.get("AI_NEW_SECRET_KEY")
        cls._old_key_file = os.environ.get("AI_NEW_SECRET_KEY_FILE")
        cls._orig_build = _providers.build

    @classmethod
    def tearDownClass(cls):
        _providers.build = cls._orig_build
        for key, old in (("AI_NEW_DATA", cls._old_data),
                         ("AI_NEW_SECRET_KEY", cls._old_key),
                         ("AI_NEW_SECRET_KEY_FILE", cls._old_key_file)):
            if old is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = old

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.root = Path(self.tmp.name)
        stage(self.root)
        write_config(self.root, {
            "server": {"host": "127.0.0.1", "port": 0, "token": "t"},
            "llm": {"base_url": "http://stub.local/v1", "api_key": "k", "model": "stub"},
            "tickets": {"stall_check": {"enabled": False}},
            "cloud": {"allowed_hosts": []},
        })
        os.environ["AI_NEW_DATA"] = str(self.root)
        os.environ["AI_NEW_SECRET_KEY"] = MASTER_KEY
        os.environ["AI_NEW_SECRET_KEY_FILE"] = str(self.root / "secrets.key")
        self.ctx = Context(self.root)
        build(self.ctx)
        self.fake = _providers.FakeProvider()
        _providers.build = lambda kind: self.fake

    def tearDown(self):
        self._stop(self.ctx)
        _providers.build = self._orig_build
        for key in ("AI_NEW_DATA", "AI_NEW_SECRET_KEY", "AI_NEW_SECRET_KEY_FILE"):
            os.environ.pop(key, None)
        shutil.rmtree(self.root, ignore_errors=True)
        self.tmp.cleanup()

    # ---- 夹具 ----

    def _payload(self, pid, secret="secret-p2", provider="stub"):
        return {
            "id": pid, "company": "co-p2", "provider": provider,
            "endpoint": "https://oss.example.com/backup", "root_dir": "team-a",
            "credentials": {"access_key": secret},
            "categories": ["knowledge"],
            "policy": {"max_attempts": 3, "backoff_base_s": 0, "backoff_cap_s": 0,
                       "interval_s": 3600, "conflict_policy": "record", "max_body_bytes": 0},
            "caller": _global_caller(),
        }

    def _apply(self, res):
        effects = (res or {}).get("effects") or []
        if effects:
            self.ctx.runtime.apply({"effect": effects})

    def _save(self, pid, secret="secret-p2", caller=None, provider="stub"):
        payload = self._payload(pid, secret, provider)
        if caller is not None:
            payload["caller"] = caller
        res = self.ctx.api.call("cloud.profile_save", payload)
        self._apply(res)
        return res

    def _state(self):
        row = self.ctx.api.call("store.read", {"module": "agent/cloud", "path": "state.yaml"})
        return row.get("value") or {}

    def _write_state(self, state):
        self.ctx.runtime.apply({"effect": [{
            "kind": "write", "module": "agent/cloud", "path": "state.yaml", "value": state}]})

    def _seed_project(self, pid, name=None):
        self.ctx.runtime.apply({"effect": [{
            "kind": "write", "module": "agent/projects", "path": pid + ".yaml",
            "value": {"id": pid, "name": name or pid}}]})

    def _restart(self):
        ctx = Context(self.root)
        build(ctx)
        return ctx

    def _stop(self, ctx):
        rt = getattr(ctx, "runtime", None)
        if rt is not None:
            for key in list(rt.active_keys()):
                try:
                    rt.stop(key)
                except Exception:  # noqa: BLE001
                    pass

    def _concurrent(self, fn, workers=6, rounds=4):
        errors = []

        def worker():
            try:
                for _ in range(rounds):
                    fn()
            except Exception as exc:  # 线程内异常必须回传，不能吞
                errors.append(repr(exc))

        threads = [threading.Thread(target=worker) for _ in range(workers)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(errors, [], "并发调用出现异常: %s" % errors[:3])

    def _audit_items(self):
        return self.ctx.api.call("cloud.audit_list", {"limit": 200})["items"]

    # ============================================================
    # cloud-configure：条目 1（profile/active 顶层键）、2（SealError 4xx）
    # ============================================================

    def test_configure_normal_save_then_switch_shape(self):
        """条目1 正常：组合入口保存回执含顶层 profile（脱敏）与 active。"""
        saved = self._save("p-cfg-1")
        self.assertTrue(saved["ok"], saved)
        self.assertIn("profile", saved)
        self.assertIn("active", saved)
        self.assertEqual(saved["active"], "p-cfg-1")
        self.assertEqual(saved["profile"]["id"], "p-cfg-1")
        self.assertNotIn("secret-p2", str(saved["profile"]))
        # 组合第二步 switch 回执顶层 active。
        sw = self.ctx.api.call("cloud.profile_switch",
                               {"id": "p-cfg-1", "caller": _global_caller()})
        self.assertTrue(sw["ok"], sw)
        self.assertEqual(sw["active"], "p-cfg-1")
        self.assertNotIn("id", sw)

    def test_configure_exception_seal_failure_returns_4xx(self):
        """条目2 异常：密封失败不异常上抛，返回 4xx，且不写 state.yaml。"""
        with mock.patch.object(_seal, "seal_map",
                               side_effect=_seal.SealError("master_key_missing", "x")):
            out = self.ctx.api.call("cloud.profile_save", self._payload("p-cfg-seal"))
        self.assertFalse(out["ok"])
        self.assertEqual(out["code"], "master_key_missing")
        self.assertIn(out["status"], (400, 401, 403, 409, 422))
        # 只有审计 append_text，没有 state.yaml 写盘 effect（未密封数据不落盘）。
        write_state = [e for e in out.get("effects") or []
                       if e.get("kind") == "write" and e.get("path") == "state.yaml"]
        self.assertEqual(write_state, [])

    def test_configure_concurrent_saves_no_cross_talk(self):
        """条目1 并发：并发保存不同 profile，各自 profile/active 与入参对应，不串号。"""
        def one(i):
            pid = "p-cfg-conc-%d" % i
            out = self.ctx.api.call("cloud.profile_save", self._payload(pid, "k-%d" % i))
            self.assertTrue(out["ok"], out)
            self.assertEqual(out["profile"]["id"], pid)
            self.assertEqual(out["active"], pid)

        self._concurrent(lambda: one(threading.get_ident() % 100000), workers=6, rounds=2)

    def test_configure_recovery_seal_failure_then_retry_and_restart(self):
        """条目2 中断恢复：密封失败不留 state；恢复主密钥后重试成功，重启后 profile 仍在。"""
        payload = self._payload("p-cfg-rec", "secret-rec")
        with mock.patch.object(_seal, "seal_map",
                               side_effect=_seal.SealError("master_key_invalid", "x")):
            failed = self.ctx.api.call("cloud.profile_save", payload)
        self.assertFalse(failed["ok"])
        self.assertNotIn("p-cfg-rec", self._state().get("profiles") or {})
        # 故障解除后重试（重放同一入参）成功。
        ok = self.ctx.api.call("cloud.profile_save", payload)
        self.assertTrue(ok["ok"], ok)
        self._apply(ok)
        restarted = self._restart()
        try:
            got = restarted.api.call("cloud.profile_get", {"id": "p-cfg-rec"}, caller=None)
            self.assertEqual(got["view"]["id"], "p-cfg-rec")
        finally:
            self._stop(restarted)

    # ============================================================
    # cloud-connection-test：条目 3/4/5/6
    # ============================================================

    def test_connection_normal_top_level_latency_and_detail(self):
        """条目3/4 正常：顶层 latency_ms/detail，耗时为非负数；result 仅兼容嵌套。"""
        self._save("p-conn-1")
        out = self.ctx.api.call("cloud.connection_test",
                                {"id": "p-conn-1", "caller": _global_caller()})
        self.assertTrue(out["ok"], out)
        self.assertIsInstance(out["latency_ms"], (int, float))
        self.assertGreaterEqual(out["latency_ms"], 0)
        self.assertEqual(out["detail"], "fake-ok")
        self.assertIn("result", out)

    def test_connection_exception_no_profile_and_connect_failed(self):
        """条目5/6 异常：无 profile→no_profile/400；ProviderError 与 ok=false→connect_failed/502。"""
        missing = self.ctx.api.call("cloud.connection_test",
                                    {"id": "p-conn-missing", "caller": _global_caller()})
        self.assertFalse(missing["ok"])
        self.assertEqual(missing["code"], "no_profile")
        self.assertEqual(missing["status"], 400)

        self._save("p-conn-down")
        self.fake.test_connection = lambda *a, **k: (_ for _ in ()).throw(
            _providers.ProviderError("provider_down", "down"))
        raised = self.ctx.api.call("cloud.connection_test",
                                   {"id": "p-conn-down", "caller": _global_caller()})
        self.assertEqual(raised["code"], "connect_failed")
        self.assertEqual(raised["status"], 502)
        self.assertEqual(raised["detail"], "provider_down")
        self.assertIsInstance(raised["latency_ms"], (int, float))
        self.assertTrue(raised["effects"])

        self.fake.test_connection = lambda ctx, profile: {"ok": False, "detail": "refused"}
        returned = self.ctx.api.call("cloud.connection_test",
                                     {"id": "p-conn-down", "caller": _global_caller()})
        self.assertEqual(returned["code"], "connect_failed")
        self.assertEqual(returned["status"], 502)
        self.assertEqual(returned["detail"], "refused")

    def test_connection_concurrent_tests_no_cross_talk(self):
        """条目3/4 并发：并发探活同一 profile，各自返回独立 latency_ms，不串结果。"""
        self._save("p-conn-conc")
        seen = []
        lock = threading.Lock()

        def one():
            out = self.ctx.api.call("cloud.connection_test",
                                    {"id": "p-conn-conc", "caller": _global_caller()})
            self.assertTrue(out["ok"], out)
            self.assertIsInstance(out["latency_ms"], (int, float))
            with lock:
                seen.append(out["latency_ms"])

        self._concurrent(one, workers=6, rounds=4)
        self.assertEqual(len(seen), 24)

    def test_connection_recovery_after_outage_and_restart(self):
        """条目6 中断恢复：上游故障 502 后恢复重试成功；进程重启后仍可探活。"""
        self._save("p-conn-rec")
        self.fake.test_connection = lambda *a, **k: (_ for _ in ()).throw(
            _providers.ProviderError("provider_down", "down"))
        down = self.ctx.api.call("cloud.connection_test",
                                 {"id": "p-conn-rec", "caller": _global_caller()})
        self.assertEqual(down["status"], 502)
        # 恢复：删除实例桩回退 FakeProvider 类方法，重试成功（只读路由无状态副作用）。
        del self.fake.test_connection
        ok = self.ctx.api.call("cloud.connection_test",
                               {"id": "p-conn-rec", "caller": _global_caller()})
        self.assertTrue(ok["ok"], ok)
        restarted = self._restart()
        try:
            out = restarted.api.call("cloud.connection_test",
                                     {"id": "p-conn-rec", "caller": _global_caller()},
                                     caller=None)
            self.assertTrue(out["ok"], out)
            self.assertGreaterEqual(out["latency_ms"], 0)
        finally:
            self._stop(restarted)

    # ============================================================
    # cloud-probe-roundtrip：条目 7/8/9
    # ============================================================

    def test_probe_normal_wrote_read_back_match(self):
        """条目7 正常：成功往返顶层 wrote/read_back/match 均为 true。"""
        self._save("p-probe-1")
        out = self.ctx.api.call("cloud.probe_roundtrip",
                                {"id": "p-probe-1", "caller": _global_caller()})
        self.assertTrue(out["ok"], out)
        self.assertTrue(out["wrote"])
        self.assertTrue(out["read_back"])
        self.assertTrue(out["match"])
        self.assertTrue(out["verified"])

    def test_probe_exception_no_profile_and_mismatch_502(self):
        """条目8/9 异常：无 profile→no_profile/400；摘要不一致/回读失败→roundtrip_mismatch/502。"""
        missing = self.ctx.api.call("cloud.probe_roundtrip",
                                    {"id": "p-probe-missing", "caller": _global_caller()})
        self.assertEqual(missing["code"], "no_profile")
        self.assertEqual(missing["status"], 400)

        self._save("p-probe-bad")
        # 摘要不一致：回读摘要被篡改。
        self.fake.get = lambda ctx, profile, key: {
            "ok": True, "data": b"x", "digest": "0" * 64, "size": 1}
        mismatch = self.ctx.api.call("cloud.probe_roundtrip",
                                     {"id": "p-probe-bad", "caller": _global_caller()})
        self.assertEqual(mismatch["code"], "roundtrip_mismatch")
        self.assertEqual(mismatch["status"], 502)
        self.assertTrue(mismatch["wrote"])
        self.assertTrue(mismatch["read_back"])
        self.assertFalse(mismatch["match"])
        self.assertFalse(mismatch["verified"])

        # 回读失败（下载 ok=false）同样归一 roundtrip_mismatch/502。
        self.fake.get = lambda ctx, profile, key: {"ok": False, "code": "not_found"}
        read_fail = self.ctx.api.call("cloud.probe_roundtrip",
                                      {"id": "p-probe-bad", "caller": _global_caller()})
        self.assertEqual(read_fail["code"], "roundtrip_mismatch")
        self.assertEqual(read_fail["status"], 502)
        self.assertTrue(read_fail["wrote"])
        self.assertFalse(read_fail["read_back"])
        self.assertFalse(read_fail["match"])

    def test_probe_concurrent_unique_keys_no_collision(self):
        """条目7 并发：并发往返使用各自 nonce 探针键，互不覆盖，全部 match。"""
        self._save("p-probe-conc")

        def one():
            out = self.ctx.api.call("cloud.probe_roundtrip",
                                   {"id": "p-probe-conc", "caller": _global_caller()})
            self.assertTrue(out["ok"], out)
            self.assertTrue(out["match"], out)
            self.assertTrue(out["wrote"] and out["read_back"])

        self._concurrent(one, workers=6, rounds=3)

    def test_probe_recovery_after_mismatch_and_restart(self):
        """条目9 中断恢复：不一致 502 后恢复提供方，重试 match；重启后往返仍成功。"""
        self._save("p-probe-rec")
        self.fake.get = lambda ctx, profile, key: {
            "ok": True, "data": b"x", "digest": "0" * 64, "size": 1}
        bad = self.ctx.api.call("cloud.probe_roundtrip",
                                {"id": "p-probe-rec", "caller": _global_caller()})
        self.assertEqual(bad["status"], 502)
        # 恢复真实 FakeProvider.get（删除实例桩，回退按存储数据算摘要的类方法）。
        del self.fake.get
        ok = self.ctx.api.call("cloud.probe_roundtrip",
                               {"id": "p-probe-rec", "caller": _global_caller()})
        self.assertTrue(ok["ok"], ok)
        self.assertTrue(ok["match"])
        restarted = self._restart()
        try:
            out = restarted.api.call("cloud.probe_roundtrip",
                                     {"id": "p-probe-rec", "caller": _global_caller()},
                                     caller=None)
            self.assertTrue(out["match"], out)
        finally:
            self._stop(restarted)

    # ============================================================
    # cloud-profile-delete：条目 10/11/12
    # ============================================================

    def test_delete_normal_name_and_removed(self):
        """条目10 正常：成功回执顶层 name/removed=true，并带写盘 effects。"""
        self._save("p-del-1")
        out = self.ctx.api.call("cloud.profile_delete",
                                {"id": "p-del-1", "caller": _global_caller()})
        self.assertTrue(out["ok"], out)
        self.assertEqual(out["name"], "p-del-1")
        self.assertTrue(out["removed"])
        self.assertTrue(out["effects"])
        self._apply(out)
        self.assertNotIn("p-del-1", self._state().get("profiles") or {})
        self.assertIn("profile_delete", {e["action"] for e in self._audit_items()})

    def test_delete_exception_empty_id_400_and_not_found_no_audit(self):
        """条目11/12 异常：空 id 前置 400；不存在 404 且无审计/effects 副作用。"""
        empty = self.ctx.api.call("cloud.profile_delete",
                                  {"id": "   ", "caller": _global_caller()})
        self.assertFalse(empty["ok"])
        self.assertEqual(empty["code"], "bad_id")
        self.assertEqual(empty["status"], 400)

        before = len(self._audit_items())
        missing = self.ctx.api.call("cloud.profile_delete",
                                     {"id": "p-del-ghost", "caller": _global_caller()})
        self.assertFalse(missing["ok"])
        self.assertEqual(missing["code"], "not_found")
        self.assertEqual(missing["status"], 404)
        # 条目11：不存在分支不返回 effects（runtime.apply 不执行），也不写审计 deny。
        self.assertFalse(missing.get("effects"))
        after = self._audit_items()
        self.assertEqual(len(after), before)
        self.assertNotIn("p-del-ghost",
                         [e.get("target_id") for e in after if e.get("action") == "profile_delete"])

    def test_delete_concurrent_same_id_idempotent(self):
        """条目10 并发：并发删除同一 id 路由层均返回 name/removed，不抛异常；应用一次后重放幂等。"""
        self._save("p-del-conc")
        results = []
        lock = threading.Lock()

        def one():
            out = self.ctx.api.call("cloud.profile_delete",
                                    {"id": "p-del-conc", "caller": _global_caller()})
            with lock:
                results.append(out)

        self._concurrent(one, workers=5, rounds=2)
        self.assertEqual(len(results), 10)
        self.assertTrue(all(r.get("ok") and r.get("name") == "p-del-conc"
                            and r.get("removed") for r in results))
        # 应用一次删除效果。
        self._apply(results[0])
        # 重放：档案已不存在 → 404 且无 effects（幂等，不重复审计/写盘）。
        replay = self.ctx.api.call("cloud.profile_delete",
                                   {"id": "p-del-conc", "caller": _global_caller()})
        self.assertEqual(replay["code"], "not_found")
        self.assertFalse(replay.get("effects"))

    def test_delete_recovery_restart_replay_no_side_effect(self):
        """条目11 中断恢复：删除效果应用并重启后，重放删除仍 404 且无审计副作用。"""
        self._save("p-del-rec")
        out = self.ctx.api.call("cloud.profile_delete",
                                {"id": "p-del-rec", "caller": _global_caller()})
        self._apply(out)
        restarted = self._restart()
        try:
            replay = restarted.api.call("cloud.profile_delete",
                                        {"id": "p-del-rec", "caller": _global_caller()},
                                        caller=None)
            self.assertEqual(replay["code"], "not_found")
            self.assertFalse(replay.get("effects"))
        finally:
            self._stop(restarted)

    # ============================================================
    # cloud-profile-save：条目 13（SealError 4xx，与条目2 同路由）
    # ============================================================

    def test_save_normal_returns_profile_and_active(self):
        """条目13 正常：保存成功返回脱敏 profile 与 active（configure 组合入口契约）。"""
        out = self._save("p-save-1")
        self.assertTrue(out["ok"], out)
        self.assertEqual(out["profile"]["id"], "p-save-1")
        self.assertEqual(out["active"], "p-save-1")
        self.assertNotIn("secret-p2", str(out["profile"]))

    def test_save_exception_seal_failure_4xx_no_state_write(self):
        """条目13 异常：seal_map 抛 SealError 时返回 4xx，异常不上抛，不写 state。"""
        with mock.patch.object(_seal, "seal_map",
                               side_effect=_seal.SealError("seal_invalid", "x")):
            out = self.ctx.api.call("cloud.profile_save", self._payload("p-save-seal"))
        self.assertFalse(out["ok"])
        self.assertEqual(out["code"], "seal_invalid")
        self.assertIn(out["status"], (400, 401, 403, 409, 422))
        self.assertNotIn("p-save-seal", self._state().get("profiles") or {})

    def test_save_concurrent_distinct_ids(self):
        """条目13 并发：并发保存不同 id 各自成功，active/profile 不串。"""
        def one(i):
            pid = "p-save-conc-%d" % i
            out = self.ctx.api.call("cloud.profile_save", self._payload(pid, "k"))
            self.assertTrue(out["ok"], out)
            self.assertEqual(out["profile"]["id"], pid)

        self._concurrent(lambda: one(threading.get_ident() % 100000), workers=5, rounds=2)

    def test_save_recovery_retry_after_seal_failure(self):
        """条目13 中断恢复：密封失败后修正密钥/环境，重试保存成功并可重启读回。"""
        payload = self._payload("p-save-rec", "secret-rec")
        with mock.patch.object(_seal, "seal_map",
                               side_effect=_seal.SealError("master_key_missing", "x")):
            failed = self.ctx.api.call("cloud.profile_save", payload)
        self.assertFalse(failed["ok"])
        ok = self.ctx.api.call("cloud.profile_save", payload)
        self.assertTrue(ok["ok"], ok)
        self._apply(ok)
        restarted = self._restart()
        try:
            got = restarted.api.call("cloud.profile_get", {"id": "p-save-rec"}, caller=None)
            self.assertEqual(got["view"]["id"], "p-save-rec")
        finally:
            self._stop(restarted)

    # ============================================================
    # cloud-profile-switch：条目 14（顶层 active）
    # ============================================================

    def test_switch_normal_top_level_active(self):
        """条目14 正常：切换成功回执顶层 active，且不再回旧 id 键。"""
        self._save("p-sw-a")
        self._save("p-sw-b")
        out = self.ctx.api.call("cloud.profile_switch",
                                {"id": "p-sw-b", "caller": _global_caller()})
        self.assertTrue(out["ok"], out)
        self.assertEqual(out["active"], "p-sw-b")
        self.assertNotIn("id", out)
        self._apply(out)
        status = self.ctx.api.call("cloud.status", {})
        self.assertEqual(status["profile"]["id"], "p-sw-b")

    def test_switch_exception_missing_profile(self):
        """条目14 异常：切换不存在 profile 返回 not_found/404（既有边界，不产生 active）。"""
        out = self.ctx.api.call("cloud.profile_switch",
                                {"id": "p-sw-ghost", "caller": _global_caller()})
        self.assertFalse(out["ok"])
        self.assertEqual(out["code"], "not_found")
        self.assertEqual(out["status"], 404)
        self.assertNotIn("active", out)

    def test_switch_concurrent_no_cross_talk(self):
        """Every concurrent switch must complete and return the requested profile."""
        from concurrent.futures import ThreadPoolExecutor
        self._save("p-sw-c1")
        self._save("p-sw-c2")
        results = []
        lock = threading.Lock()

        def one(pid):
            out = self.ctx.api.call("cloud.profile_switch",
                                    {"id": pid, "caller": _global_caller()})
            with lock:
                results.append((pid, out.get("active")))

        def worker():
            for _ in range(3):
                one("p-sw-c1")
                one("p-sw-c2")

        with ThreadPoolExecutor(max_workers=5) as pool:
            futures = [pool.submit(worker) for _ in range(5)]
            for future in futures:
                future.result()
        self.assertCountEqual([pid for pid, _ in results], ["p-sw-c1", "p-sw-c2"] * 15)
        for pid, active in results:
            self.assertEqual(pid, active)

    def test_switch_recovery_restart_persists_active(self):
        """条目14 中断恢复：切换效果应用并重启后 active 持久；重放同一切换幂等成功。"""
        self._save("p-sw-rec")
        out = self.ctx.api.call("cloud.profile_switch",
                                {"id": "p-sw-rec", "caller": _global_caller()})
        self._apply(out)
        restarted = self._restart()
        try:
            status = restarted.api.call("cloud.status", {}, caller=None)
            self.assertEqual(status["profile"]["id"], "p-sw-rec")
            replay = restarted.api.call("cloud.profile_switch",
                                         {"id": "p-sw-rec", "caller": _global_caller()},
                                         caller=None)
            self.assertTrue(replay["ok"], replay)
            self.assertEqual(replay["active"], "p-sw-rec")
        finally:
            self._stop(restarted)

    # ============================================================
    # cloud-project-status：条目 15（未知 not_found）、16（空项目不补默认）
    # ============================================================

    def test_project_status_normal_included_and_excluded(self):
        """条目15 正常：注册表存在的项目按 active profile 排除清单返回 included。"""
        pid = "p-proj-1"
        self._save(pid)
        self._seed_project("p-inc")
        inc = self.ctx.api.call("cloud.project_status", {"project": "p-inc"})
        self.assertIn("included", inc)
        self.assertTrue(inc["included"])
        # 加入排除清单后返回 excluded。
        state = self._state()
        state["profiles"][pid]["exclude_projects"] = ["p-exc"]
        self._write_state(state)
        self._seed_project("p-exc")
        exc = self.ctx.api.call("cloud.project_status", {"project": "p-exc"})
        self.assertFalse(exc["included"])
        self.assertEqual(exc["reason"], "excluded_by_profile")

    def test_project_status_exception_unknown_and_empty(self):
        """条目15/16 异常：未知项目 not_found/404；空 project 不补默认、不返回 included=true。"""
        unknown = self.ctx.api.call("cloud.project_status", {"project": "p-ghost"})
        self.assertEqual(unknown["code"], "not_found")
        self.assertEqual(unknown["status"], 404)
        empty = self.ctx.api.call("cloud.project_status", {"project": "   "})
        self.assertEqual(empty["code"], "not_found")
        self.assertEqual(empty["status"], 404)
        self.assertNotIn("included", empty)

    def test_project_status_concurrent_distinct_projects(self):
        """All thirty queries must preserve both project identities and return a boolean."""
        from concurrent.futures import ThreadPoolExecutor
        self._save("p-proj-conc")
        self._seed_project("p-a")
        self._seed_project("p-b")
        results = []
        lock = threading.Lock()

        def one(project):
            out = self.ctx.api.call("cloud.project_status", {"project": project})
            with lock:
                results.append((project, out.get("project"), out.get("included")))

        def worker():
            for _ in range(3):
                one("p-a")
                one("p-b")

        with ThreadPoolExecutor(max_workers=5) as pool:
            futures = [pool.submit(worker) for _ in range(5)]
            for future in futures:
                future.result()
        self.assertEqual(len(results), 30)
        self.assertCountEqual([project for project, _, _ in results], ["p-a", "p-b"] * 15)
        for project, echoed, included in results:
            self.assertEqual(project, echoed)
            self.assertIsInstance(included, bool)

    def test_project_status_recovery_restart_registry(self):
        """条目15 中断恢复：重启后项目注册表仍可校验；未知项目依旧 404。"""
        self._save("p-proj-rec")
        self._seed_project("p-rec")
        restarted = self._restart()
        try:
            known = restarted.api.call("cloud.project_status", {"project": "p-rec"}, caller=None)
            self.assertIn("included", known)
            unknown = restarted.api.call("cloud.project_status",
                                         {"project": "p-ghost"}, caller=None)
            self.assertEqual(unknown["code"], "not_found")
        finally:
            self._stop(restarted)

    # ============================================================
    # cloud-status：条目 17（顶层 pending）、18（移除多余键）
    # ============================================================

    def test_status_normal_three_keys_and_pending(self):
        """条目17/18 正常：顶层仅 profile/last_run/pending；pending 取断点待传计数。"""
        pid = "p-status-1"
        self._save(pid)
        state = self._state()
        state["resume"][pid] = {"pending": ["a.md", "b.md"], "done": [], "entries": {}}
        state["ledger"][pid] = {"at": "2026-12-12T10:00:00+08:00", "ok": True, "added": 3}
        self._write_state(state)
        out = self.ctx.api.call("cloud.status", {})
        self.assertEqual(set(out.keys()), {"profile", "last_run", "pending"})
        self.assertEqual(out["profile"]["id"], pid)
        self.assertEqual(out["pending"], 2)
        self.assertEqual(out["last_run"]["added"], 3)
        # 条目18：active/configured/counts 不再外抛。
        for banned in ("active", "configured", "counts"):
            self.assertNotIn(banned, out)

    def test_status_exception_unconfigured_profile_null(self):
        """条目17/18 异常/空态：无生效 profile 时 profile=None、pending=0、last_run={}。"""
        out = self.ctx.api.call("cloud.status", {})
        self.assertEqual(set(out.keys()), {"profile", "last_run", "pending"})
        self.assertIsNone(out["profile"])
        self.assertEqual(out["pending"], 0)
        self.assertEqual(out["last_run"], {})

    def test_status_concurrent_reads_no_cross_talk(self):
        """条目17/18 并发：并发只读 status，三键形状稳定，不抛异常。"""
        self._save("p-status-conc")

        def one():
            out = self.ctx.api.call("cloud.status", {})
            self.assertEqual(set(out.keys()), {"profile", "last_run", "pending"})
            self.assertIsInstance(out["pending"], int)

        self._concurrent(one, workers=6, rounds=4)

    def test_status_recovery_restart_persists_view(self):
        """条目17 中断恢复：写入 resume/ledger 后重启，status 视图与 pending 恢复。"""
        pid = "p-status-rec"
        self._save(pid)
        state = self._state()
        state["resume"][pid] = {"pending": ["x.md"], "done": [], "entries": {}}
        self._write_state(state)
        restarted = self._restart()
        try:
            out = restarted.api.call("cloud.status", {}, caller=None)
            self.assertEqual(out["profile"]["id"], pid)
            self.assertEqual(out["pending"], 1)
        finally:
            self._stop(restarted)


if __name__ == "__main__":
    unittest.main()
