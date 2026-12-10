"""真装配 / 真进程 / 真磁盘的场景用例：不是桩，也不是"重建个对象"。

判定一条场景用例够不够格，只看三件事：
- 有没有真的动盘（数据根里的文件，而不是内存字典）；
- 有没有真的并发（多线程抢同一把 OS 文件锁，或多实例共享同一数据根）；
- 有没有真的进程中断（SIGKILL 一个独立服务进程，再拉起来看它还认不认账）。

这里每条都满足其中至少一条，并在方法名和文档里写明它到底测到了哪一层：
- `RealAssemblyTest`  真实装配 + 临时数据根 + 真 HTTP 服务（进程内）
- `ProcessKillTest`   独立子进程被 SIGKILL 后重启（真进程中断）
- `MidWriteKillTest`  原子写进行到一半被 SIGKILL（真磁盘半截写）
- `MultiInstanceTest` 两个独立装配实例共享同一数据根并发写（真 flock 争用）

桩层（`test_demands` / `test_demand_scenes`）是契约层，不能冒充这些证据。
"""
import http.client
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from ai_new.modules.agent_common.boot.private._boot import _build as build  # noqa: E402
from ai_new.modules.agent_common.boot.private._context import Context  # noqa: E402
from ai_new.modules.agent_common.store.private import _files  # noqa: E402
from _fixtures import stage, write_config  # noqa: E402

DEMANDS = ROOT / "ai_new/modules/agent_common/demand_engine/data/demands"


def _free_port():
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


def _demand_records():
    out = []
    for path in sorted(DEMANDS.glob("*.yaml")):
        text = path.read_text(encoding="utf-8")
        rec = yaml.safe_load(text) or {}
        call = ""
        for line in text.splitlines():
            m = line.strip()
            if m.startswith("- call:") or m.startswith("call:"):
                call = m.split("call:", 1)[1].strip()
                break
        if not call and rec.get("callable") is not False:
            calls = ((rec.get("expect") or {}).get("calls") or [])
            call = str(calls[0]) if calls else ""
        out.append({"id": rec.get("id"), "rec": rec, "call": call})
    return out


def _dirty_payload(call):
    """按能力名造脏载荷：未知字段 + 错类型必填 + 超大字符串。"""
    return {"__unknown_field__": "x" * 2000,
            "id": ["wrong-type"],
            "project": {"nested": True},
            "name": 12345,
            "path": None,
            "count": -1,
            "text": "x" * (2 * 1024 * 1024)}


def _boot(root):
    os.environ["AI_NEW_DATA"] = str(root)
    ctx = Context(root)
    loaded = build(ctx)
    return ctx, loaded


class _Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.root = Path(cls.tmp.name)
        stage(cls.root)
        write_config(cls.root, {
            "server": {"host": "127.0.0.1", "port": 0, "token": "t"},
            "llm": {"base_url": "http://stub.local/v1", "api_key": "k", "model": "stub"},
            "tickets": {"stall_check": {"enabled": False}},
        })

    @classmethod
    def tearDownClass(cls):
        os.environ.pop("AI_NEW_DATA", None)
        cls.tmp.cleanup()


class RealAssemblyTest(_Base):
    """真实装配：临时数据根 + 真实模块 + 真 HTTP 服务（进程内）。"""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.ctx, cls.loaded = _boot(cls.root)
        cls.port = cls.ctx.http.server_address[1]

    @classmethod
    def tearDownClass(cls):
        rt = getattr(cls.ctx, "runtime", None)
        if rt is not None:
            for key in list(rt.active_keys()):
                rt.stop(key)
        cls.ctx.http.shutdown()
        cls.ctx.http.server_close()
        super().tearDownClass()

    def _live(self):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            conn.request("GET", "/api/health/live")
            resp = conn.getresponse()
            return resp.status, resp.read()
        finally:
            conn.close()

    def test_every_demand_first_capability_survives_dirty_payload(self):
        """每条需求的第一步能力，都喂一遍脏载荷：真实模块必须结构化拒绝或跑完，不许崩。

        这里没有桩：调的是装配后的真实能力，写的是临时数据根里的真实文件。
        """
        failures = []
        for rec in _demand_records():
            call = rec["call"]
            if not call:
                continue
            try:
                got = self.ctx.api.call(call, _dirty_payload(call), caller=None)
            except self.ctx.ApiError:
                got = None  # 结构化拒绝：合法
            except Exception as exc:  # noqa: BLE001
                failures.append("%s -> %s: %s" % (rec["id"], call, type(exc).__name__))
        # 临时文件只算"陈旧的"：钩子轮询器每 2 秒也在写盘，抓瞬时集合会误报。
        stale = _files.find_orphan_tmp(str(self.root), time.time() + 3600, 10)
        self.assertEqual([str(p.name) for p in stale], [],
                         "脏载荷扫完后留下了陈旧临时文件: %s" % [str(p) for p in stale[:3]])
        self.assertEqual(failures, [], "脏载荷把真实模块打崩了: %s" % failures[:8])

    def test_every_view_serves_from_real_assembly(self):
        """每条视图需求都从真实装配里真取一遍：view_spec 必须回本视图，脏 key 必须结构化拒绝。"""
        failures = []
        for rec in _demand_records():
            if rec["rec"].get("callable") is not False:
                continue
            key = str((rec["rec"].get("view") or {}).get("key") or "")
            if not key:
                continue
            try:
                got = self.ctx.api.call("demand_engine.view_spec", {"key": key}, caller=None)
            except Exception as exc:  # noqa: BLE001
                failures.append("%s/%s 真装配取视图失败: %s"
                                % (rec["id"], key, type(exc).__name__))
                continue
            if not isinstance(got, dict) or got.get("key") != key:
                failures.append("%s 回的视图不是自己声明的 key" % rec["id"])
                continue
            if not got.get("sections") and not got.get("data"):
                failures.append("%s 视图 %s 没有 sections/data，等于空壳" % (rec["id"], key))
            try:
                self.ctx.api.call("demand_engine.view_spec", {"key": "../etc/passwd"}, caller=None)
            except self.ctx.ApiError:
                pass
            except Exception as exc:  # noqa: BLE001
                failures.append("%s 脏 key 打崩: %s" % (rec["id"], type(exc).__name__))
            else:
                failures.append("%s 脏 key（路径穿越）居然没被拒" % rec["id"])
        keys = [str((r["rec"].get("view") or {}).get("key") or "") for r in _demand_records()
                if r["rec"].get("callable") is False]
        keys = [k for k in keys if k]
        vlock = threading.Lock()

        def vworker(tag):
            for k in keys:
                try:
                    self.ctx.api.call("demand_engine.view_spec", {"key": k}, caller=None)
                except self.ctx.ApiError:
                    pass
                except Exception as exc:  # noqa: BLE001
                    with vlock:
                        failures.append("并发取视图 %s(%s) 崩: %s" % (k, tag, type(exc).__name__))

        vthreads = [threading.Thread(target=vworker, args=("v%d" % i,)) for i in range(4)]
        for t in vthreads:
            t.start()
        for t in vthreads:
            t.join()
        self.assertEqual(failures, [], "视图真实装配有问题: %s" % failures[:6])

    def test_every_demand_capability_concurrent_without_corruption(self):
        """每条需求的第一步能力，4 个线程同时压同一套真实装配：不许崩、不许把盘上状态串坏。

        与桩层的区别：这里是同一个 ctx、同一个数据根、真 flock 争用。
        """
        recs = [r for r in _demand_records() if r["call"]]
        errors = []
        lock = threading.Lock()

        def worker(tag):
            for rec in recs:
                try:
                    self.ctx.api.call(rec["call"], _dirty_payload(rec["call"]), caller=None)
                except self.ctx.ApiError:
                    pass  # 结构化拒绝：合法
                except Exception as exc:  # noqa: BLE001
                    with lock:
                        errors.append("%s <- %s: %s" % (rec["id"], tag, type(exc).__name__))

        threads = [threading.Thread(target=worker, args=("t%d" % i,)) for i in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(errors, [], "并发压真实能力时崩了: %s" % errors[:6])
        # 压完盘上状态还能读：视图目录与需求清单都能正常装配出来。
        idx = self.ctx.api.call("demand_engine.views_index", {}, caller=None)
        self.assertTrue(idx, "并发压完 views_index 读空了")
        man = self.ctx.api.call("demand_engine.manifest", {}, caller=None)
        self.assertEqual(int(man.get("count") or 0), len(_demand_records()),
                         "并发压完需求清单条数变了")
        stale = _files.find_orphan_tmp(str(self.root), time.time() + 3600, 10)
        self.assertEqual([str(p) for p in stale[:3]], [], "并发压完留下陈旧临时文件")

    def test_parallel_appends_to_one_file_keep_every_line(self):
        """8 线程同时往同一文件追加：真实 flock 争用，一行都不能丢。"""
        rel = "projects/e2e/notes.log"
        payloads = [{"module": "agent/logs", "path": rel,
                     "text": "line-%02d\n" % i} for i in range(8)]
        errors = []

        def run(payload):
            try:
                self.ctx.api.call("store.append_text", payload, caller=None)
            except Exception as exc:  # noqa: BLE001
                errors.append("%s: %s" % (type(exc).__name__, exc))

        threads = [threading.Thread(target=run, args=(p,)) for p in payloads]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(errors, [], "并发追加报错: %s" % errors[:5])
        text = self.ctx.api.call("store.read_text",
                                 {"module": "agent/logs", "path": rel}, caller=None)
        lines = [x for x in str(text.get("value") or "").splitlines() if x.strip()]
        self.assertEqual(len(lines), 8, "并发追加丢了行：%s" % lines)
        self.assertEqual(sorted(lines), ["line-%02d" % i for i in range(8)])

    def test_rebuild_from_disk_sees_the_same_records_and_reports_ready(self):
        """再装配一份实例指向同一数据根：盘上的记录必须还在，就绪探针必须绿。"""
        rel = "projects/e2e/notes.log"
        self.ctx.api.call("store.append_text",
                          {"module": "agent/logs", "path": rel, "text": "persisted\n"},
                          caller=None)
        ctx2, _ = _boot(self.root)
        try:
            got = ctx2.api.call("store.read_text",
                                {"module": "agent/logs", "path": rel}, caller=None)
            self.assertIn("persisted", str(got.get("value") or ""))
            ready = ctx2.api.call("health.ready", {}, caller=None)
            self.assertTrue(ready.get("ok"), "重新装配后未就绪: %s" % ready)
        finally:
            http2 = getattr(ctx2, "http", None)
            if http2 is not None:
                http2.shutdown()
                http2.server_close()


class ProcessKillTest(_Base):
    """独立服务进程：真 SIGKILL，再拉起来看它还认不认盘上的账。"""

    def _spawn(self, port):
        env = dict(os.environ, AI_NEW_DATA=str(self.root), AI_NEW_PORT=str(port),
                   AI_NEW_STUB="1", PYTHONPATH=str(ROOT))
        log = open(str(self.root / ("svc-%d.log" % port)), "wb")
        proc = subprocess.Popen([sys.executable, str(ROOT / "agent_start.py")],
                                cwd=str(ROOT), env=env, stdout=log, stderr=subprocess.STDOUT)
        for _ in range(120):
            if proc.poll() is not None:
                break
            try:
                conn = http.client.HTTPConnection("127.0.0.1", port, timeout=1)
                conn.request("GET", "/api/health/live")
                resp = conn.getresponse()
                resp.read()
                conn.close()
                if resp.status == 200:
                    return proc, log
            except Exception:  # noqa: BLE001
                time.sleep(0.25)
        proc.kill()
        raise AssertionError("服务没起来，日志: %s"
                             % (self.root / ("svc-%d.log" % port)).read_text(encoding="utf-8")[-1200:])

    def _outcomes(self, root):
        """在当前装配下把每条需求的第一步走一遍，只记"跑通/结构化拒绝"这一档。"""
        ctx, _ = _boot(root)
        got = {}
        try:
            for rec in _demand_records():
                if rec["call"]:
                    try:
                        ctx.api.call(rec["call"], _dirty_payload(rec["call"]), caller=None)
                        got[rec["id"]] = "ok"
                    except ctx.ApiError:
                        got[rec["id"]] = "ApiError"
                elif rec["rec"].get("callable") is False:
                    key = str((rec["rec"].get("view") or {}).get("key") or "")
                    if not key:
                        continue
                    try:
                        ctx.api.call("demand_engine.view_spec", {"key": key}, caller=None)
                        got[rec["id"]] = "ok"
                    except ctx.ApiError:
                        got[rec["id"]] = "ApiError"
        finally:
            http = getattr(ctx, "http", None)
            if http is not None:
                http.shutdown()
                http.server_close()
        return got

    def test_every_demand_behaves_same_after_service_sigkill(self):
        """真起服务→真 SIGKILL→真重启：每条需求的档位不能变，盘上的账不能丢。

        这是"服务中断与重启"这一列真正做的事：不是同进程 new 一个对象。
        """
        rel = "projects/e2e/restart.log"
        before_ctx, _ = _boot(self.root)
        try:
            before_ctx.api.call("store.append_text",
                                {"module": "agent/logs", "path": rel,
                                 "text": "before-kill\n"}, caller=None)
        finally:
            before_ctx.http.shutdown()
            before_ctx.http.server_close()

        before = self._outcomes(self.root)

        port = _free_port()
        proc, log = self._spawn(port)
        proc.kill()
        proc.wait(timeout=10)
        log.close()
        proc2, log2 = self._spawn(port)
        try:
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            conn.request("GET", "/api/health/ready")
            resp = conn.getresponse()
            body = resp.read()
            conn.close()
            self.assertEqual(resp.status, 200, "SIGKILL 重启后未就绪: %s" % body[:300])
        finally:
            proc2.kill()
            proc2.wait(timeout=10)
            log2.close()

        after = self._outcomes(self.root)
        drift = ["%s: %s -> %s" % (k, before[k], after.get(k))
                 for k in before if after.get(k) != before[k]]
        self.assertEqual(drift, [], "重启后需求档位变了: %s" % drift[:6])
        verify_ctx, _ = _boot(self.root)
        try:
            got = verify_ctx.api.call("store.read_text",
                                     {"module": "agent/logs", "path": rel}, caller=None)
        finally:
            verify_ctx.http.shutdown()
            verify_ctx.http.server_close()
        self.assertIn("before-kill", str(got.get("value") or ""), "SIGKILL 重启把旧记录丢了")

    def test_service_sigkilled_then_restarted_is_ready_and_keeps_record(self):
        port = _free_port()
        rel = "projects/e2e/keep.log"
        seed_ctx, _ = _boot(self.root)
        try:
            seed_ctx.api.call("store.append_text",
                              {"module": "agent/logs", "path": rel,
                               "text": "before-kill\n"}, caller=None)
        finally:
            seed_ctx.http.shutdown()
            seed_ctx.http.server_close()
        proc, log = self._spawn(port)
        try:
            proc.kill()  # SIGKILL：不给清理机会
            proc.wait(timeout=10)
        finally:
            log.close()
        self.assertNotEqual(proc.returncode, 0, "SIGKILL 后退出码应为非零")

        # 重启后仍要认得旧账（记录是重启前经真实 store 写进去的）。
        proc2, log2 = self._spawn(port)
        try:
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            conn.request("GET", "/api/health/ready")
            resp = conn.getresponse()
            body = resp.read()
            conn.close()
            self.assertEqual(resp.status, 200, "重启后未就绪: %s" % body[:400])
            self.assertIn(b'"ok"', body)
        finally:
            proc2.kill()
            proc2.wait(timeout=10)
            log2.close()
        ctx3, _ = _boot(self.root)
        try:
            got = ctx3.api.call("store.read_text",
                                {"module": "agent/logs", "path": rel}, caller=None)
        finally:
            ctx3.http.shutdown()
            ctx3.http.server_close()
        self.assertIn("before-kill", str(got.get("value") or ""), "重启把旧记录改了")


class MidWriteKillTest(_Base):
    """原子写进行到一半被 SIGKILL：目标文件必须是完整某一版，绝不能是半截。"""

    DRIVER = r'''
import sys, time
sys.path.insert(0, %(root)r)
from ai_new.modules.agent_common.store.private import _files
path = %(path)r
i = 0
while True:
    i += 1
    _files.write_text_atomic(path, '{"seq": %%d, "body": "%%s"}' %% (i, "x" * 4000))
'''

    def test_kill_mid_write_never_leaves_partial_target(self):
        target = self.root / "projects" / "e2e" / "atomic.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text('{"seq": 0, "body": ""}', encoding="utf-8")
        driver = self.root / "writer.py"
        driver.write_text(self.DRIVER % {"root": str(ROOT), "path": str(target)}, encoding="utf-8")
        proc = subprocess.Popen([sys.executable, str(driver)],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        # 不能睡固定时长：慢机器上子进程 0.4s 还在 import，一条都没写成，用例就变成
        # "什么都没测到"。改成等第一版真落盘再杀，快机器立刻返回，慢机器多等几秒。
        deadline = time.time() + 30
        while time.time() < deadline:
            try:
                if json.loads(target.read_text(encoding="utf-8")).get("seq", 0) >= 1:
                    break
            except (OSError, ValueError):
                pass
            time.sleep(0.02)
        proc.kill()
        proc.wait(timeout=10)

        raw = target.read_text(encoding="utf-8")
        rec = json.loads(raw)  # 半截 JSON 会在这里抛：这就是断言本身
        self.assertGreaterEqual(rec["seq"], 1, "死前一次都没写成功，用例没测到东西")

        # 被杀的那一刻可能正好不在写盘窗口内（就不留 .tmp），所以这里只断言硬不变量：
        # 正文必须是完整某一版。陈旧 .tmp 的确定性回收由 test_store_poweroff 用 os.utime 覆盖。
        stamp = time.time() + 3600
        orphans = _files.find_orphan_tmp(str(target.parent), stamp, 60)
        if orphans:
            done, failed = _files.remove_files(orphans)
            self.assertEqual(failed, [])
            self.assertGreaterEqual(done, 1)
            self.assertEqual(json.loads(target.read_text(encoding="utf-8"))["seq"], rec["seq"],
                             "回收临时文件把正文改了")


class MultiInstanceTest(_Base):
    """两个独立装配实例共享同一数据根：真 flock 跨实例争用，不许丢写。"""

    def test_two_instances_share_data_root_without_losing_lines(self):
        rel = "projects/e2e/shared.json"
        ctx1, _ = _boot(self.root)
        ctx2, _ = _boot(self.root)
        try:
            rel = "projects/e2e/shared.log"
            errors = []

            def bump(ctx, tag):
                for i in range(15):
                    try:
                        ctx.api.call("store.append_text", {
                            "module": "agent/projects", "path": rel,
                            "text": "%s-%02d\n" % (tag, i)}, caller=None)
                    except Exception as exc:  # noqa: BLE001
                        errors.append("%s/%d: %s" % (tag, i, type(exc).__name__))

            threads = [threading.Thread(target=bump, args=(ctx1, "a")),
                       threading.Thread(target=bump, args=(ctx2, "b"))]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
            self.assertEqual(errors, [], "跨实例并发写报错: %s" % errors[:5])
            got = ctx1.api.call("store.read_text", {"module": "agent/projects", "path": rel},
                                caller=None)
            lines = [x for x in str(got.get("value") or "").splitlines() if x.strip()]
            self.assertEqual(len(lines), 30, "两个实例并发追加共丢了 %d 行" % (30 - len(lines)))
            self.assertEqual(sorted(lines), sorted(["a-%02d" % i for i in range(15)]
                                                   + ["b-%02d" % i for i in range(15)]))
        finally:
            for ctx in (ctx1, ctx2):
                http = getattr(ctx, "http", None)
                if http is not None:
                    http.shutdown()
                    http.server_close()


if __name__ == "__main__":
    unittest.main()
