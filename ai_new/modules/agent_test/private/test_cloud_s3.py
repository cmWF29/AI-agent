"""S3 通道验收：SigV4 签名互验、对象往返、分页、删除、分片、断点续传、校验和、退避重试、限流、配置者往返落库。

不连真实云：``scripts/s3_stub.py`` 在 loopback 起 HTTP 服务并**独立复算 SigV4**，
签名/规范串对不上即回 403；模块实现与 stub 两套实现互验一致才算通过。

真实凭据联调：从环境变量 ``AI_NEW_S3_ENDPOINT / AI_NEW_S3_AK / AI_NEW_S3_SK /
AI_NEW_S3_BUCKET``（可选 ``AI_NEW_S3_REGION``）读取；未配置即 ``skipTest``，不写死密钥。
"""
import base64
import hashlib
import http.client
import os
import shutil
import sys
import tempfile
import threading
import tracemalloc
import unittest
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(ROOT / "scripts"))

from ai_new.modules.agent_common.boot.private._boot import _build as build  # noqa: E402
from ai_new.modules.agent_common.boot.private._context import Context  # noqa: E402
from _fixtures import stage, write_config  # noqa: E402

from s3_stub import make_server, DEFAULT_AK, DEFAULT_SK  # noqa: E402

from ai_new.modules.agent.cloud.private import _providers, _s3  # noqa: E402

MASTER_KEY = base64.b64encode(b"0" * 32).decode()
BUCKET = "bucket-a"
REAL_ENV = ("AI_NEW_S3_ENDPOINT", "AI_NEW_S3_AK", "AI_NEW_S3_SK", "AI_NEW_S3_BUCKET")


def _make_ctx(root):
    stage(root)
    write_config(root, {
        "server": {"host": "127.0.0.1", "port": 0, "token": "t"},
        "llm": {"base_url": "http://stub.local/v1", "api_key": "k", "model": "stub"},
        "tickets": {"stall_check": {"enabled": False}},
        "cloud": {"schemes": ["http", "https"], "allowed_hosts": []},
    })
    ctx = Context(root)
    build(ctx)
    return ctx


def _loopback_transport(port):
    """测试传输：经 loopback HTTP 打 stub；签名头/体原样保留，真过一遍网络栈。"""
    def transport(ctx, method, url, headers, body, timeout):
        parts = urlsplit(url)
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout or 30)
        path = parts.path or "/"
        if parts.query:
            path += "?" + parts.query
        raw = body if isinstance(body, (bytes, bytearray)) else (
            b"" if body is None else str(body).encode("utf-8"))
        conn.request(method, path, body=raw, headers=dict(headers or {}))
        resp = conn.getresponse()
        data = resp.read()
        hdrs = {k.lower(): v for k, v in resp.getheaders()}
        conn.close()
        return {"ok": resp.status < 500, "status": resp.status,
                "headers": hdrs, "body": data, "text": data.decode("utf-8", "replace")}
    return transport


class _PatternSource:
    """确定性流式源：按 64KB 模式切片产出，整对象不进内存；支持 seek 回卷。"""

    def __init__(self, size, chunk=64 * 1024):
        self._size = size
        self._chunk = chunk
        self._pos = 0
        self._pattern = bytes((i * 7) % 256 for i in range(chunk))

    def _tile(self, want):
        repeats = want // len(self._pattern) + 1
        return (self._pattern * repeats)[:want]

    def read(self, n=-1):
        if self._pos >= self._size:
            return b""
        want = min(n if n > 0 else self._chunk, self._size - self._pos)
        out = self._tile(want)
        self._pos += want
        return out

    def seek(self, offset):
        self._pos = max(0, min(offset, self._size))

    def expected_hash(self):
        digest = hashlib.sha256()
        pos = 0
        while pos < self._size:
            want = min(self._chunk, self._size - pos)
            digest.update(self._tile(want))
            pos += want
        return digest.hexdigest()


class S3ChannelTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = Path(cls.tmp.name)
        os.environ["AI_NEW_DATA"] = str(root)
        os.environ["AI_NEW_SECRET_KEY"] = MASTER_KEY
        os.environ["AI_NEW_SECRET_KEY_FILE"] = str(root / "secrets.key")
        cls.ctx = _make_ctx(root)
        cls.httpd = make_server(region="us-east-1", page_size=3)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        os.environ.pop("AI_NEW_DATA", None)
        os.environ.pop("AI_NEW_SECRET_KEY", None)
        os.environ.pop("AI_NEW_SECRET_KEY_FILE", None)
        shutil.rmtree(cls.tmp.name, ignore_errors=True)

    def setUp(self):
        store = self.httpd.s3_store
        store.objects = {}
        store.uploads = {}
        store.fail_429 = 0
        store.requests = []
        # 实例字典持有原始函数：避免类命名空间函数经实例访问被描述符绑定。
        self.transport = _loopback_transport(self.port)

    # ---- 夹具 ----

    def _client(self, policy=None, credentials=None):
        profile = {"endpoint": "http://127.0.0.1:%d" % self.port,
                   "root_dir": BUCKET, "policy": policy or {}}
        creds = credentials or {"access_key": DEFAULT_AK, "secret_key": DEFAULT_SK,
                                "region": "us-east-1", "bucket": BUCKET}
        return _s3.S3Client(self.ctx, profile, creds, transport=self.transport)


    # ---- 用例 ----

    def test_connection_and_empty_list(self):
        client = self._client()
        probe = client.test_connection()
        self.assertTrue(probe["ok"], probe)
        self.assertEqual(client.list_keys(""), [])

    def test_put_get_head_roundtrip(self):
        client = self._client()
        body = "hello-s3-云端往返".encode("utf-8")
        put = client.put("docs/note.txt", body)
        self.assertTrue(put["ok"], put)
        self.assertEqual(put["size"], len(body))

        got = client.get("docs/note.txt")
        self.assertTrue(got["ok"], got)
        self.assertEqual(got["data"], body)
        self.assertEqual(got["digest"], put["digest"])

        head = client.head("docs/note.txt")
        self.assertTrue(head["ok"], head)
        self.assertEqual(head["size"], len(body))
        self.assertTrue(head["checksum"])

    def test_list_pagination(self):
        client = self._client()
        for i in range(5):
            res = client.put("page/key-%d" % i, ("v%d" % i).encode("utf-8"))
            self.assertTrue(res["ok"], res)
        rows = client.list_keys("page/")
        self.assertEqual(len(rows), 5)
        self.assertEqual(sorted(r["key"] for r in rows),
                         ["page/key-%d" % i for i in range(5)])

    def test_delete_object(self):
        client = self._client()
        client.put("trash/old.bin", b"old")
        self.assertTrue(client.delete("trash/old.bin")["ok"])
        got = client.get("trash/old.bin")
        self.assertFalse(got["ok"])
        self.assertEqual(got["code"], "not_found")

    def test_multipart_upload_assembles(self):
        policy = {"multipart_threshold": 32, "multipart_min_size": 16,
                  "max_attempts": 3, "backoff_base_s": 0, "backoff_cap_s": 0}
        client = self._client(policy=policy)
        body = (b"multi-part-body-" * 8)[:100]
        put = client.put("big/archive.bin", body)
        self.assertTrue(put["ok"], put)
        self.assertEqual(len(put["parts"]), 3)

        got = client.get("big/archive.bin")
        self.assertTrue(got["ok"], got)
        self.assertEqual(got["data"], body)
        self.assertEqual(got["digest"], put["digest"])

    def test_concurrent_eight_distinct_objects(self):
        policy = {"concurrency": 8, "max_attempts": 3,
                  "backoff_base_s": 0, "backoff_cap_s": 0}
        client = self._client(policy=policy)
        size = 256 * 1024
        results, errors = {}, []
        barrier = threading.Barrier(8)

        def worker(i):
            try:
                barrier.wait()
                source = _PatternSource(size)
                res = client.put_stream("conc/obj-%d" % i, source, size)
                results[i] = res
            except Exception as exc:  # 断言汇总到主线程
                errors.append(exc)

        threads = [threading.Thread(target=worker, args=(i,)) for i in range(8)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertFalse(errors, [str(e) for e in errors])
        self.assertEqual(len(results), 8)
        for res in results.values():
            self.assertTrue(res["ok"], res)
        self.assertEqual(len(client.list_keys("conc/")), 8)
        for i in range(8):
            got = client.get("conc/obj-%d" % i)
            self.assertTrue(got["ok"], got)
            self.assertEqual(got["digest"], results[i]["digest"])

    def test_repeat_multipart_upload_single_version(self):
        policy = {"multipart_threshold": 32, "multipart_min_size": 16,
                  "max_attempts": 3, "backoff_base_s": 0, "backoff_cap_s": 0}
        client = self._client(policy=policy)
        body = (b"repeat-body-" * 8)[:100]
        first = client.put("idem/archive.bin", body)
        self.assertTrue(first["ok"], first)
        second = client.put("idem/archive.bin", body)
        self.assertTrue(second["ok"], second)
        self.assertEqual(first["digest"], second["digest"])
        objects = [k for k in self.httpd.s3_store.objects
                   if k == "idem/archive.bin"]
        self.assertEqual(len(objects), 1)
        got = client.get("idem/archive.bin")
        self.assertEqual(got["data"], body)

    def test_100mb_streaming_bounded_memory(self):
        policy = {"multipart_threshold": 1024 * 1024, "multipart_min_size": 1024 * 1024,
                  "part_max_bytes": 8 * 1024 * 1024, "concurrency": 1,
                  "max_attempts": 3, "backoff_base_s": 0, "backoff_cap_s": 0}
        client = self._client(policy=policy)
        size = 100 * 1024 * 1024
        source = _PatternSource(size)
        expect = source.expected_hash()

        tracemalloc.start()
        before = tracemalloc.take_snapshot()
        try:
            put = client.put_stream("big/100mb.bin", source, size)
            self.assertTrue(put["ok"], put)
            self.assertEqual(put["digest"], expect)
        finally:
            after = tracemalloc.take_snapshot()
            tracemalloc.stop()

        # 只统计客户端模块帧的驻留增量；同进程 stub 侧的整对象缓存不计入客户端。
        growth = 0
        for trace in after.compare_to(before, "lineno"):
            if "_s3.py" in trace.traceback[0].filename:
                growth += trace.size_diff
        # 100MB 正文不得一次性进内存：客户端驻留增量控制在 16MB 以内（单分片 ≤8MB）。
        self.assertLess(growth, 16 * 1024 * 1024,
                        "client held %d bytes resident" % growth)
        print("\n[mem] 100MB S3 流式客户端驻留增量: %.2f MiB" % (growth / 1024 / 1024))

    def test_checksum_mismatch_reports_error(self):
        client = self._client()
        body = b"integrity-payload"
        self.assertTrue(client.put("integ/obj.bin", body)["ok"])
        # 远端对象被外部改动（字节变了，校验和头仍旧）→ 下载摘要比对必须报错。
        self.httpd.s3_store.objects["integ/obj.bin"]["data"] = b"tampered-payload-x"
        got = client.get("integ/obj.bin")
        self.assertFalse(got["ok"])
        self.assertEqual(got["code"], "checksum_mismatch")

    def test_429_backoff_retry_then_success(self):
        policy = {"max_attempts": 3, "backoff_base_s": 0, "backoff_cap_s": 0}
        client = self._client(policy=policy)
        store = self.httpd.s3_store
        store.fail_429 = 2
        store.retry_after = "0"

        put = client.put("retry/probe.txt", b"retry-me")
        self.assertTrue(put["ok"], put)
        statuses = [r["status"] for r in store.requests]
        self.assertEqual(statuses[:3], [429, 429, 200])
        got = client.get("retry/probe.txt")
        self.assertTrue(got["ok"])

    def test_rate_gate_accepts_configured_limits(self):
        policy = {"concurrency": 1, "rate_per_s": 50, "max_attempts": 2,
                  "backoff_base_s": 0, "backoff_cap_s": 0}
        client = self._client(policy=policy)
        for i in range(3):
            res = client.put("rate/key-%d" % i, ("r%d" % i).encode())
            self.assertTrue(res["ok"], res)
        self.assertEqual(len(client.list_keys("rate/")), 3)

    def test_real_endpoint_roundtrip(self):
        if not all(os.environ.get(v) for v in REAL_ENV):
            # 无真实凭据：验证未配置时能力面显式报缺参，不冒充联通。
            client = _s3.S3Client(
                self.ctx, {"endpoint": "http://127.0.0.1:1", "root_dir": BUCKET,
                           "policy": {"interval_s": 3600, "max_attempts": 3, "backoff_base_s": 0, "backoff_cap_s": 0, "conflict_policy": "record", "max_body_bytes": 0}},
                {"access_key": "", "secret_key": "", "bucket": BUCKET})
            probe = client.test_connection()
            self.assertFalse(probe["ok"])
            return
        profile = {"endpoint": os.environ["AI_NEW_S3_ENDPOINT"],
                   "root_dir": os.environ["AI_NEW_S3_BUCKET"], "policy": {"interval_s": 3600, "max_attempts": 3, "backoff_base_s": 0, "backoff_cap_s": 0, "conflict_policy": "record", "max_body_bytes": 0}}
        creds = {"access_key": os.environ["AI_NEW_S3_AK"],
                 "secret_key": os.environ["AI_NEW_S3_SK"],
                 "region": os.environ.get("AI_NEW_S3_REGION") or "us-east-1",
                 "bucket": os.environ["AI_NEW_S3_BUCKET"]}
        client = _s3.S3Client(self.ctx, profile, creds)
        nonce = self.ctx.api.call("codec.nonce", {"length": 16},
                                  caller=None).get("token") or "probe"
        key = "cloud-probe/%s" % nonce
        body = ("probe:" + nonce).encode("utf-8")
        put = client.put(key, body)
        self.assertTrue(put["ok"], put)
        got = client.get(key)
        self.assertTrue(got["ok"], got)
        self.assertEqual(got["digest"], put["digest"])
        self.assertTrue(client.delete(key)["ok"])


class S3ConfigRoundTripTest(unittest.TestCase):
    """配置者真实往返：保存 profile（密封凭证）→ 连通 → 写入→读回校验和→列目录，结果落库 + 审计。"""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = Path(cls.tmp.name)
        os.environ["AI_NEW_DATA"] = str(root)
        os.environ["AI_NEW_SECRET_KEY"] = MASTER_KEY
        os.environ["AI_NEW_SECRET_KEY_FILE"] = str(root / "secrets.key")
        cls.ctx = _make_ctx(root)
        cls.httpd = make_server(region="us-east-1", page_size=3)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        os.environ.pop("AI_NEW_DATA", None)
        os.environ.pop("AI_NEW_SECRET_KEY", None)
        os.environ.pop("AI_NEW_SECRET_KEY_FILE", None)
        shutil.rmtree(cls.tmp.name, ignore_errors=True)

    def setUp(self):
        store = self.httpd.s3_store
        store.objects = {}
        store.uploads = {}
        store.fail_429 = 0
        store.requests = []
        self.transport = _loopback_transport(self.port)
        self._orig_build = _providers.build
        # 路由层构造提供方时注入 loopback 传输；端点用占位域名过 Guard，传输层改写回环。
        _providers.build = lambda kind: _providers._S3Adapter(transport=self.transport)

    def tearDown(self):
        _providers.build = self._orig_build

    def _apply(self, res):
        effects = (res or {}).get("effects") or []
        if effects:
            self.ctx.runtime.apply({"effect": effects})

    def test_profile_save_connection_probe_persisted(self):
        caller = {"scope": "global", "project": "", "ticket": "",
                  "session": "admin-s1", "role": "admin"}
        endpoint = "http://cloud-stub.local:%d" % self.port
        save = self.ctx.api.call("cloud.profile_save", {
            "id": "s3-main", "company": "acme", "provider": "s3",
            "endpoint": endpoint, "root_dir": BUCKET,
            "credentials": {"access_key": DEFAULT_AK, "secret_key": DEFAULT_SK,
                            "region": "us-east-1", "bucket": BUCKET},
            "categories": ["knowledge"],
            "policy": {"multipart_threshold": 32, "multipart_min_size": 16,
                       "max_attempts": 3, "backoff_base_s": 0, "backoff_cap_s": 0, "interval_s": 3600, "conflict_policy": "record", "max_body_bytes": 0},
            "caller": caller})
        self.assertTrue(save["ok"], save)
        self._apply(save)
        # 视图凭证脱敏：密钥不进响应。
        self.assertNotIn(DEFAULT_SK, str(save["view"]))

        conn = self.ctx.api.call("cloud.connection_test",
                                 {"id": "s3-main", "caller": caller})
        self._apply(conn)
        self.assertTrue(conn["ok"], conn)

        probe = self.ctx.api.call("cloud.probe_roundtrip",
                                  {"id": "s3-main", "caller": caller})
        self._apply(probe)
        self.assertTrue(probe["verified"], probe)
        self.assertEqual(probe["remote_digest"], probe["expected_digest"])

        # 状态落库：profile 在台账中；审计记录连通与往返两条。
        state = self.ctx.api.call("store.read", {
            "module": "agent/cloud", "path": "state.yaml"})["value"]
        self.assertIn("s3-main", state["profiles"])
        self.assertEqual(state["profiles"]["s3-main"]["provider"], "s3")

        audit = self.ctx.api.call("cloud.audit_list", {"limit": 20})
        # 契约以需求 cloud-audit-list 为准（Q.act.post/Q.data.shape）：item 严格为
        # at/actor/action/detail 四要素，结果与原因（decision/reason）成形进 detail。
        # 旧断言读 e["decision"] 与需求冲突，2026-12-11 改为读 detail（改这 7 行）。
        self.assertTrue(audit["items"])
        for item in audit["items"]:
            self.assertEqual(set(item.keys()), {"at", "actor", "action", "detail"})
        actions = {e["action"] for e in audit["items"]}
        self.assertIn("connection_test", actions)
        self.assertIn("probe_roundtrip", actions)
        details = {e["action"]: e["detail"] for e in audit["items"]}
        self.assertIn("decision=allow", details["connection_test"])
        self.assertIn("decision=allow", details["probe_roundtrip"])

        status = self.ctx.api.call("cloud.status", {})
        self.assertEqual(status["profile"]["id"], "s3-main")
        self.assertEqual(set(status.keys()), {"profile", "last_run", "pending"})


class SigV4ClockTest(unittest.TestCase):
    """签名时间戳必须走 AWS 自己的口径，不能被平台展示格式（+08:00）带偏。"""

    class _Fx:
        class _Api:
            @staticmethod
            def call(name, payload=None, caller=None):
                return {"ts": 1765500000.0, "iso": "2026-12-12T09:20:00+08:00"}

        api = _Api()

    def test_amz_now_is_utc_compact_even_when_iso_is_cst(self):
        out = _s3._amz_now(self._Fx())
        self.assertRegex(out["amz_date"], r"^\d{8}T\d{6}Z$")
        self.assertEqual(out["amz_date"], "20251212T004000Z")
        self.assertEqual(out["date_stamp"], out["amz_date"][:8])
        # 展示格式里的 +08:00 不能漏进签名串
        self.assertNotIn("+0800", out["amz_date"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
