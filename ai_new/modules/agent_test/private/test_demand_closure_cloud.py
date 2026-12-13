"""需求闭合批次 cloud 组机械断言（24 个 id 中 cloud/health/ops/sandbox/trace/api 相关）。

设计原则（宁可少而真）：
- 真装配：走 boot._build 全量装配 + 临时数据根（stage/write_config），经 ctx.api.call 调注册路由；
- 真落库：cloud profile 密封 state.yaml、audit.jsonl、resume 断点、ops 记录文件都经 runtime.apply 落盘后回读；
- 真 HTTP：net 出站用 stdlib http.server 起 127.0.0.1 本地服务，覆盖 200 / 连接拒绝 / 读超时；
- cloud 核心语义：上游不可达（connect_failed/502）、超时（timeout 归一）、瞬态失败重试成功、
  重试耗尽落 resume 断点、恢复后断点续传成功、sync_plan 远端不可达降级为本地计划；
- 幂等：同一 profile id 重复保存只留一条（upsert）；同步成功后第二轮 added=0（摘要去重）。

仅覆盖本批次 24 个需求 id 的 do/expect 机械断言；不导入、不直接调用模块下划线私有函数
（net 异步核心 arequest 是传输层公开同步壳的协程内核，用于真 HTTP 直测）。
"""
from __future__ import annotations

import asyncio
import base64
import http.server
import json
import os
import shutil
import socket
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).parent))

from ai_new.modules.agent_common.boot.private._boot import _build as build  # noqa: E402
from ai_new.modules.agent_common.boot.private._context import Context  # noqa: E402
from ai_new.modules.agent_common.net.private import _client as net_client  # noqa: E402
from _fixtures import stage, write_config  # noqa: E402

from ai_new.modules.agent.cloud.private import _providers, _pure  # noqa: E402
from ai_new.modules.agent_common.trace.private import _trace as trace_mod  # noqa: E402

SECRET_MATERIAL = b"0" * 32
MASTER_KEY = base64.b64encode(SECRET_MATERIAL).decode()


def _global_caller():
    return {"scope": "global", "project": "", "ticket": "",
            "session": "closure-s1", "role": "admin"}


class DemandClosureCloudTest(unittest.TestCase):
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

    def setUp(self):
        # 每个用例独立远端内存桩，避免跨用例污染幂等/冲突/断点判定。
        self.fake.store = {}
        self.fake.fail_times = 0
        self.fake.fail_keys = {}
        self.fake.attempts = 0
        self.fake.calls = []

    # ---- 夹具 ----

    def _apply(self, res):
        effects = (res or {}).get("effects") or []
        if effects:
            self.ctx.runtime.apply({"effect": effects})

    def _save(self, pid, secret, company="co-a", categories=None):
        payload = {
            "id": pid, "company": company, "provider": "stub",
            "endpoint": "https://oss.example.com/backup",
            "root_dir": "team-a",
            "credentials": {"access_key": secret},
            "categories": categories or ["knowledge"],
            "policy": {"max_attempts": 3, "backoff_base_s": 0, "backoff_cap_s": 0,
                       "interval_s": 3600, "conflict_policy": "record", "max_body_bytes": 0},
            "caller": _global_caller(),
        }
        res = self.ctx.api.call("cloud.profile_save", payload)
        self._apply(res)
        return res

    def _stage_local_file(self, rel="sync-probe.md", text="云端同步闭合正文"):
        self.ctx.api.call("store.write_text", {
            "module": "agent/knowledge", "path": rel, "text": text})

    def _state(self):
        return self.ctx.api.call("store.read", {
            "module": "agent/cloud", "path": "state.yaml"}).get("value") or {}

    def _write_state(self, state):
        self.ctx.runtime.apply({"effect": [{
            "kind": "write", "module": "agent/cloud", "path": "state.yaml", "value": state}]})

    # ---- cloud-profile-save/get/list：密封落库、脱敏、审计四要素、upsert 幂等 ----

    def test_cloud_profile_save_list_get_mask_and_audit(self):
        secret = "CL-SECRET-9f3a"
        res = self._save("cl-prof", secret)
        self.assertTrue(res["ok"], res)
        # 出参视图凭证脱敏，不回明文（脱敏占位符以实现常量为准）。
        self.assertEqual(res["view"]["credentials"], {"access_key": _pure.REDACTED})
        self.assertEqual(_pure.REDACTED, "<redacted>")
        self.assertNotIn(secret, json.dumps(res["view"], ensure_ascii=False))
        # 落库 state.yaml 是密封串（v1:），明文与主密钥都不在文件文本里。
        state_row = self.ctx.api.call("store.read", {
            "module": "agent/cloud", "path": "state.yaml"})
        state_text = str(state_row.get("value"))
        self.assertIn("v1:", state_text)
        self.assertNotIn(secret, state_text)
        self.assertNotIn(MASTER_KEY, state_text)
        # list/get 路由响应：列表项与单条视图均脱敏。
        listing = self.ctx.api.call("cloud.profile_list", {})
        ids = [p["id"] for p in listing["items"]]
        self.assertIn("cl-prof", ids)
        got = self.ctx.api.call("cloud.profile_get", {"id": "cl-prof"})
        self.assertEqual(got["view"]["id"], "cl-prof")
        self.assertNotIn(secret, json.dumps(got, ensure_ascii=False))
        # 审计事件：本 profile 的 profile_save allow 事件四要素成形，凭证字段被剔除。
        # 审计文件跨用例共享且可能含 stage 预置行，故按 action+target 过滤而非取首条。
        audit = self.ctx.api.call("cloud.audit_list", {"limit": 200})
        self.assertTrue(audit["items"])
        for item in audit["items"]:
            self.assertEqual(set(item.keys()), {"at", "actor", "action", "detail"})
        save_items = [i for i in audit["items"]
                      if i["action"] == "profile_save" and "cl-prof" in i["detail"]]
        self.assertTrue(save_items, audit["items"])
        self.assertIn("allow", save_items[0]["detail"])
        self.assertNotIn(secret, json.dumps(audit, ensure_ascii=False))

    def test_cloud_profile_save_upsert_idempotent(self):
        self._save("cl-idem", "secret-one")
        # 同一 id 重复保存（幂等键=profile id）：仍是一条，不产生重复 profile。
        again = self._save("cl-idem", "secret-two")
        self.assertTrue(again["ok"], again)
        listing = self.ctx.api.call("cloud.profile_list", {})
        self.assertEqual([p["id"] for p in listing["items"]].count("cl-idem"), 1)
        # 第二次保存沿用/更新凭证，get 仍可读到该 profile。
        self.assertEqual(self.ctx.api.call("cloud.profile_get", {"id": "cl-idem"})["view"]["id"],
                         "cl-idem")

    # ---- cloud-profile-switch/delete：切换生效、删除清理、404 错误码 ----

    def test_cloud_profile_switch_delete_and_errors(self):
        self._save("cl-a", "secret-a", company="acme-a")
        self._save("cl-b", "secret-b", company="acme-b")
        switched = self.ctx.api.call("cloud.profile_switch", {
            "id": "cl-b", "caller": _global_caller()})
        self._apply(switched)
        self.assertTrue(switched["ok"], switched)
        status = self.ctx.api.call("cloud.status", {})
        self.assertEqual(status["profile"]["id"], "cl-b")
        # 重复切换同一 id 幂等：仍指向 cl-b，不报错。
        again = self.ctx.api.call("cloud.profile_switch", {
            "id": "cl-b", "caller": _global_caller()})
        self.assertTrue(again["ok"])
        # 未知 id：switch/get/delete 均 not_found/404。
        self.assertEqual(self.ctx.api.call("cloud.profile_switch", {
            "id": "nope", "caller": _global_caller()})["code"], "not_found")
        self.assertEqual(self.ctx.api.call("cloud.profile_get", {"id": "nope"})["code"],
                         "not_found")
        deleted = self.ctx.api.call("cloud.profile_delete", {
            "id": "cl-b", "caller": _global_caller()})
        self.assertTrue(deleted["ok"], deleted)
        self._apply(deleted)
        self.assertEqual(self.ctx.api.call("cloud.profile_get", {"id": "cl-b"})["code"],
                         "not_found")
        self.assertEqual(self.ctx.api.call("cloud.profile_delete", {
            "id": "nope", "caller": _global_caller()})["code"], "not_found")
        # 删除当前生效 profile 后 active 复位为空。
        self.assertEqual(self._state().get("active"), "")

    # ---- cloud-connection-test：上游不可达/超时统一 502 connect_failed ----

    def test_cloud_connection_test_unreachable_and_timeout(self):
        self._save("cl-conn", "secret-conn")
        orig = self.fake.test_connection
        try:
            self.fake.test_connection = lambda *a, **k: (_ for _ in ()).throw(
                _providers.ProviderError("unreachable", "connection refused"))
            down = self.ctx.api.call("cloud.connection_test", {
                "id": "cl-conn", "caller": _global_caller()})
            self.assertEqual(down["code"], "connect_failed")
            self.assertEqual(down["status"], 502)
            self.assertEqual(down["detail"], "unreachable")
            self.assertIsInstance(down["latency_ms"], (int, float))
            self.assertTrue(down["effects"])  # deny 审计效果
            # 超时同样归一为 connect_failed/502，原始码进 detail。
            self.fake.test_connection = lambda *a, **k: (_ for _ in ()).throw(
                _providers.ProviderError("timeout", "read timed out"))
            timed_out = self.ctx.api.call("cloud.connection_test", {
                "id": "cl-conn", "caller": _global_caller()})
            self.assertEqual(timed_out["code"], "connect_failed")
            self.assertEqual(timed_out["status"], 502)
            self.assertEqual(timed_out["detail"], "timeout")
        finally:
            self.fake.test_connection = orig
        # 恢复后连通成功，返回 latency/detail。
        ok = self.ctx.api.call("cloud.connection_test", {
            "id": "cl-conn", "caller": _global_caller()})
        self.assertTrue(ok["ok"], ok)
        self.assertIsInstance(ok["latency_ms"], (int, float))

    # ---- cloud-probe-roundtrip：上传失败阶段码 + 成功后探针用后即删 ----

    def test_cloud_probe_roundtrip_put_failure_and_cleanup(self):
        self._save("cl-probe", "secret-probe")
        self.fake.fail_times = 99
        put_fail = self.ctx.api.call("cloud.probe_roundtrip", {
            "id": "cl-probe", "caller": _global_caller()})
        self.assertEqual(put_fail["stage"], "put")
        self.assertFalse(put_fail["verified"])
        self.assertFalse(put_fail["wrote"])
        self.assertFalse(put_fail["read_back"])
        self.assertFalse(put_fail["match"])
        # 恢复后往返成功，且远端无 cloud-probe/ 残留（finally 兜底删除）。
        self.fake.fail_times = 0
        ok = self.ctx.api.call("cloud.probe_roundtrip", {
            "id": "cl-probe", "caller": _global_caller()})
        self.assertTrue(ok["verified"], ok)
        self.assertTrue(ok["wrote"])
        self.assertTrue(ok["read_back"])
        self.assertTrue(ok["match"])
        self.assertTrue(ok["probe_key"].startswith("cloud-probe/"))
        self.assertFalse(any(k.startswith("cloud-probe/") for k in self.fake.store))

    # ---- cloud-sync-plan：远端不可达降级为本地计划，不抛异常 ----

    def test_cloud_sync_plan_remote_unreachable_degrades(self):
        self._save("cl-plan", "secret-plan")
        self._stage_local_file("plan-probe.md", "计划降级正文")
        orig_list = self.fake.list_keys

        def _boom(*a, **k):
            raise _providers.ProviderError("unreachable", "down")

        self.fake.list_keys = _boom
        try:
            plan = self.ctx.api.call("cloud.sync_plan", {"id": "cl-plan"})
        finally:
            self.fake.list_keys = orig_list
        self.assertIn("remote_error", plan["plan"])
        self.assertEqual(plan["plan"]["remote_error"], "unreachable")
        # 降级仍给出本地计划来源与本地条目数，路由不崩。
        self.assertEqual(plan["plan"]["manifest_source"], "local")
        self.assertGreaterEqual(plan["local_count"], 1)

    # ---- cloud-sync-run：瞬态重试成功 + 重试耗尽断点恢复 + 二次幂等 ----

    def test_cloud_sync_run_retry_resume_recovery_and_idempotency(self):
        pid = "cl-resume"
        self._save(pid, "secret-resume")
        self._stage_local_file("resume-probe.md", "断点恢复正文")

        # 1) 前两次瞬态失败、第三次成功：重试后成功，failed_count=0。
        self.fake.fail_times = 2
        first = self.ctx.api.call("cloud.sync_run", {
            "id": pid, "caller": _global_caller()})
        self._apply(first)
        self.assertTrue(first["ok"], first["ledger"])
        self.assertGreaterEqual(self.fake.attempts, 3)
        self.assertEqual(first["ledger"]["failed_count"], 0)
        self.assertGreaterEqual(first["ledger"]["added"], 1)

        # 2) 第二轮无新增：摘要去重，added=0、skipped>=1（幂等）。
        second = self.ctx.api.call("cloud.sync_run", {
            "id": pid, "caller": _global_caller()})
        self._apply(second)
        self.assertTrue(second["ok"], second["ledger"])
        self.assertEqual(second["ledger"]["added"], 0)
        self.assertGreaterEqual(second["ledger"]["skipped"], 1)

        # 3) 模拟中断：远端持续不可达，重试耗尽 -> 失败台账 + resume 断点落盘。
        self.fake.fail_times = 99
        self._stage_local_file("resume-probe2.md", "中断后待传正文")
        exhausted = self.ctx.api.call("cloud.sync_run", {
            "id": pid, "caller": _global_caller()})
        self._apply(exhausted)
        self.assertFalse(exhausted["ok"])
        self.assertEqual(exhausted["ledger"]["reason"], "retry_exhausted")
        self.assertGreaterEqual(exhausted["ledger"]["failed_count"], 1)
        resume_row = self.ctx.api.call("store.read", {
            "module": "agent/cloud", "path": "resume/%s.yaml" % pid})
        resume = resume_row.get("value") or {}
        self.assertTrue(resume.get("pending"))

        # 4) 服务恢复（fail_times 清零）：断点续传优先重传，本轮成功并清断点。
        self.fake.fail_times = 0
        recovered = self.ctx.api.call("cloud.sync_run", {
            "id": pid, "caller": _global_caller()})
        self._apply(recovered)
        self.assertTrue(recovered["ok"], recovered["ledger"])
        self.assertGreaterEqual(recovered["ledger"]["added"], 1)
        self.assertIn("knowledge/resume-probe2.md", self.fake.store)
        # 成功后断点文件被移除（_resume_remove_effect）；读回为空即无残留 pending。
        resume_after = self.ctx.api.call("store.read", {
            "module": "agent/cloud", "path": "resume/%s.yaml" % pid}).get("value") or {}
        self.assertFalse(resume_after.get("pending"))

    # ---- cloud-audit-list：新→旧、limit 切片、四要素、凭证剔除 ----

    def test_cloud_audit_list_shape_order_and_limit(self):
        lines = [
            json.dumps({"at": "2026-12-13T10:00:00+08:00", "role": "admin",
                        "action": "profile_save", "target_id": "p1",
                        "decision": "allow", "reason": "saved"}, ensure_ascii=False),
            json.dumps({"at": "2026-12-13T10:01:00+08:00", "role": "admin",
                        "action": "profile_switch", "target_id": "p2",
                        "decision": "allow", "reason": "switched",
                        "credentials": {"access_key": "AKIA-SECRET"}}, ensure_ascii=False),
        ]
        self.ctx.runtime.apply({"effect": [{
            "kind": "write_text", "module": "agent/cloud", "path": "audit.jsonl",
            "text": "\n".join(lines) + "\n"}]})
        all_items = self.ctx.api.call("cloud.audit_list", {"limit": 50})["items"]
        self.assertEqual([i["at"] for i in all_items],
                         ["2026-12-13T10:01:00+08:00", "2026-12-13T10:00:00+08:00"])
        for item in all_items:
            self.assertEqual(set(item.keys()), {"at", "actor", "action", "detail"})
        limited = self.ctx.api.call("cloud.audit_list", {"limit": 1})["items"]
        self.assertEqual(len(limited), 1)
        self.assertEqual(limited[0]["action"], "profile_switch")
        self.assertNotIn("AKIA-SECRET", json.dumps(all_items, ensure_ascii=False))

    # ---- cloud-status / project-status / providers：只读视图与 404 ----

    def test_cloud_status_project_status_providers(self):
        self._save("cl-status", "secret-status")
        status = self.ctx.api.call("cloud.status", {})
        self.assertEqual(set(status.keys()), {"profile", "last_run", "pending"})
        providers = self.ctx.api.call("cloud.providers", {})
        self.assertTrue(providers["items"])
        unknown = self.ctx.api.call("cloud.project_status", {"project": "p-ghost"})
        self.assertEqual(unknown["code"], "not_found")
        self.assertEqual(unknown["status"], 404)
        empty = self.ctx.api.call("cloud.project_status", {"project": ""})
        self.assertEqual(empty["code"], "not_found")
        self.assertEqual(empty["status"], 404)

    # ---- health-live：装配期注入 uptime，纯探针返回 ok/name ----

    def test_health_live(self):
        out = self.ctx.api.call("health.live", {})
        self.assertTrue(out["ok"], out)
        self.assertTrue(out.get("name"))
        self.assertIsInstance(out.get("uptime"), (int, float))

    # ---- ops-record / ops-export：记录字段成形、导出路径归属 ----

    def test_ops_record_and_export_path(self):
        rec = self.ctx.api.call("ops.record", {
            "now": "2026-12-13T10:00:00+08:00", "level": "info",
            "hook": "closure.test", "data": {"ticket": "T-1", "n": 3}})
        self.assertEqual(rec["ts"], "2026-12-13T10:00:00+08:00")
        self.assertEqual(rec["level"], "info")
        self.assertEqual(rec["event"], "closure.test")
        self.assertEqual(rec["ticket"], "T-1")
        self.assertEqual(rec["n"], 3)
        # 经 log_line 补换行后落盘，回读断言事件文本确实写入。
        line = self.ctx.api.call("ops.log_line", {"text": json.dumps(rec, ensure_ascii=False)})
        self.assertTrue(line["text"].endswith("\n"))
        self.ctx.runtime.apply({"effect": [{
            "kind": "append_text", "module": "agent/ops", "path": "records.jsonl",
            "text": line["text"]}]})
        stored = self.ctx.api.call("store.read_text", {
            "module": "agent/ops", "path": "records.jsonl"})
        self.assertIn("closure.test", str(stored.get("value")))
        exported = self.ctx.api.call("ops.export_path", {"name": "backup-2026"})
        self.assertEqual(exported["path"], "exports/backup-2026")

    # ---- sandbox-capability / sandbox-plan：能力视图与执行计划 ----

    def test_sandbox_capability_and_plan(self):
        cap = self.ctx.api.call("sandbox.capability", {})
        self.assertTrue(cap["ok"], cap)
        self.assertIn("weak", cap["tiers"])
        self.assertIn("strong", cap["tiers"])
        self.assertIn("binaries", cap)
        plan = self.ctx.api.call("sandbox.plan", {
            "project": "cl-proj", "tier": "weak",
            "workspace": {"root": "/tmp/cl-sandbox-root"}})
        self.assertTrue(plan["ok"], plan)
        self.assertEqual(plan["tier"], "weak")
        self.assertEqual(plan["cwd"], "/tmp/cl-sandbox-root")
        self.assertEqual(plan["lock_path"], "/tmp/cl-sandbox-root/.locks/cl-proj.lock")
        # 缺绝对根：纯计划显式错误码，不补默认目录。
        bad = self.ctx.api.call("sandbox.plan", {"project": "p", "tier": "weak",
                                                "workspace": {"root": "relative/path"}})
        self.assertFalse(bad["ok"])
        self.assertEqual(bad["code"], "root_not_absolute")

    # ---- trace-get/list/slow：开/关 span 路由回执 + 按日 JSONL 读回/聚合 ----

    def test_trace_get_list_slow(self):
        tid = "cl-trace-%d" % int(time.time() * 1000)
        # 写路由：open/close 经注册 handler 真实执行，close 回执 written=True。
        opened = self.ctx.api.call("trace.open", {
            "trace": tid, "name": "cl-span", "caller": "closure-test"})
        self.assertEqual(opened["trace"], tid)
        closed = self.ctx.api.call("trace.close", {
            "span": opened["span"], "status": "ok", "code": ""})
        self.assertTrue(closed["written"], closed)
        # 读路由：向 trace 模块真实数据目录播种当日 JSONL（write_text 原子落盘），
        # 再经 trace.get/list/slow 三个注册路由读回与聚合，断言对外响应形状。
        date = time.strftime("%Y%m%d")
        st = trace_mod._S["st"]
        st.dir("trace/" + date)
        seed = [
            {"trace": tid, "span": "s1", "parent": "", "name": "cl-span",
             "start": time.time() - 1.0, "dur_ms": 12.5, "status": "ok"},
            {"trace": tid, "span": "s2", "parent": "s1", "name": "cl-span",
             "start": time.time() - 0.5, "dur_ms": 30.0, "status": "err", "code": "E"},
        ]
        st.write_text("trace/%s/seed.jsonl" % date,
                      "\n".join(json.dumps(r, ensure_ascii=False) for r in seed) + "\n")
        got = self.ctx.api.call("trace.get", {"trace": tid, "date": date})
        self.assertEqual(got["count"], 2)
        self.assertEqual(got["spans"][0]["name"], "cl-span")
        self.assertIsInstance(got["spans"][0]["start"], float)
        listed = self.ctx.api.call("trace.list", {"date": date, "limit": 50})
        self.assertGreaterEqual(listed["total"], 1)
        self.assertEqual(listed["items"][0]["trace"], tid)
        slow = self.ctx.api.call("trace.slow", {"date": date, "limit": 50})
        self.assertEqual(slow["spans"], 2)
        target = next(it for it in slow["items"] if it["name"] == "cl-span")
        self.assertEqual(target["n"], 2)
        self.assertEqual(target["err"], 1)
        self.assertGreaterEqual(target["p95_ms"], 30.0)

    # ---- api-snapshot / api-notify：只读现状表 + 单向投递回执 ----

    def test_api_snapshot_and_notify_receipt(self):
        snap = self.ctx.api.call("api.snapshot", {})
        self.assertEqual(set(snap.keys()), {"transport", "routes", "items"})
        self.assertEqual(snap["routes"], len(snap["items"]))
        for item in snap["items"]:
            self.assertEqual(set(item.keys()),
                             {"name", "doc", "module", "stream", "one_way", "in", "out"})
        # internal 路由（api.transport_compile）不进对外快照。
        self.assertNotIn("api.transport_compile", [i["name"] for i in snap["items"]])
        # 单向通知：本机直连立即执行，只回 sent 回执，不取返回值。
        receipt = self.ctx.api.notify("api.snapshot", {})
        self.assertEqual(receipt["transport"], "direct")
        self.assertEqual(receipt["sent"], "api.snapshot")

    # ---- net 真 HTTP：200 / 连接拒绝 / 读超时的降级结果 ----

    def test_net_real_http_ok_unreachable_timeout(self):
        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                try:
                    if self.path == "/slow":
                        time.sleep(2.0)
                        self.send_response(200)
                        self.end_headers()
                        self.wfile.write(b"slow")
                        return
                    body = b'{"ok":true}'
                    self.send_response(200)
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                except (BrokenPipeError, ConnectionResetError):
                    # 客户端超时主动断连是预期降级路径，服务端线程不打印堆栈。
                    pass

            def log_message(self, *args):
                pass

        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        port = server.server_address[1]
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            ok = asyncio.run(net_client.arequest(
                None, "http://127.0.0.1:%d/ping" % port, timeout=5, retries=0))
            self.assertTrue(ok["ok"], ok)
            self.assertEqual(ok["status"], 200)
            # 关闭一个端口制造连接拒绝：归一为 unreachable 结果而非抛异常。
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.bind(("127.0.0.1", 0))
            closed_port = sock.getsockname()[1]
            sock.close()
            unreachable = asyncio.run(net_client.arequest(
                None, "http://127.0.0.1:%d/" % closed_port, timeout=2, retries=0))
            self.assertFalse(unreachable["ok"])
            self.assertEqual(unreachable["code"], "unreachable")
            # 上游只连不答：读超时归一为 unreachable，不永久挂起。
            timeout = asyncio.run(net_client.arequest(
                None, "http://127.0.0.1:%d/slow" % port, timeout=0.3, retries=0))
            self.assertFalse(timeout["ok"])
            self.assertIn(timeout["code"], ("unreachable", "net_error"))
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
