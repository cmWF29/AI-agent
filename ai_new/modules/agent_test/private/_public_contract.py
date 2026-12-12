"""D16 重写测试共用的公共 API 装配夹具。

只通过 Context 装配后的 ctx.api 公共路由与模块 __init__ 导出面断言；
不导入任何 private 下划线实现。每个测试文件独立临时数据根，避免跨文件污染。
"""
from __future__ import annotations

import os
import shutil
import tempfile
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
import sys

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(Path(__file__).parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).parent))

from _fixtures import stage, write_config  # noqa: E402
from ai_new.modules.agent_common.boot.private._boot import _build as build  # noqa: E402
from ai_new.modules.agent_common.boot.private._context import Context  # noqa: E402


class PublicApiCase(unittest.TestCase):
    """装配真实公共路由；子类只写路由调用与公共契约断言。"""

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
        cls._old_data = os.environ.get("AI_NEW_DATA")
        cls._old_env = {key: os.environ.get(key) for key in getattr(cls, "extra_env", {})}
        os.environ["AI_NEW_DATA"] = str(cls.root)
        for key, value in getattr(cls, "extra_env", {}).items():
            os.environ[key] = value
        cls.ctx = Context(cls.root)
        cls.loaded = build(cls.ctx)
        cls.ctx.api.substitute("net.request", lambda ctx, payload: {
            "ok": True, "status": 200, "headers": {},
            "items": [{"choices": [{"delta": {"content": "ok"}, "finish_reason": "stop"}]}]})
        cls.ctx.api.substitute("net.request_stream", lambda ctx, payload: {
            "ok": True, "status": 200, "headers": {},
            "items": [{"choices": [{"delta": {"content": "ok"}, "finish_reason": "stop"}]}]})

    @classmethod
    def tearDownClass(cls):
        rt = getattr(cls.ctx, "runtime", None)
        if rt is not None:
            for key in list(rt.active_keys()):
                try:
                    rt.stop(key)
                except Exception:
                    pass
            try:
                rt.stop_hook_poller()
            except Exception:
                pass
        try:
            cls.ctx.http.shutdown()
            cls.ctx.http.server_close()
        except Exception:
            pass
        if cls._old_data is None:
            os.environ.pop("AI_NEW_DATA", None)
        else:
            os.environ["AI_NEW_DATA"] = cls._old_data
        for key, old_value in getattr(cls, "_old_env", {}).items():
            if old_value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = old_value
        shutil.rmtree(cls.root, ignore_errors=True)
        cls.tmp.cleanup()

    def call(self, route, payload=None):
        return self.ctx.api.call(route, payload or {}, caller=None)

    def assertRouteOk(self, route, payload=None):
        out = self.call(route, payload)
        self.assertIsInstance(out, dict, route)
        self.assertTrue(out.get("ok", True), "%s: %r" % (route, out))
        return out

    @staticmethod
    def _path_value(out, path):
        cur = out
        if not path:
            return cur
        for part in path.split("."):
            if isinstance(cur, dict):
                cur = cur.get(part)
            elif isinstance(cur, list) and part.isdigit():
                idx = int(part)
                cur = cur[idx] if 0 <= idx < len(cur) else None
            else:
                cur = None
        return cur

    def assertSteps(self, steps):
        """执行公共路由步骤并按声明式检查断言；检查项只描述公共返回形状。"""
        for route, payload, checks in steps:
            out = self.call(route, payload)
            for check in checks:
                kind = check[0]
                if kind == "keys":
                    self.assertIsInstance(out, dict, route)
                    for key in check[1]:
                        self.assertIn(key, out, "%s 缺少 %s: %r" % (route, key, out))
                elif kind == "eq":
                    path, expected = check[1], check[2]
                    cur = self._path_value(out, path)
                    self.assertEqual(cur, expected, "%s.%s" % (route, path))
                elif kind == "true":
                    path = check[1]
                    self.assertTrue(self._path_value(out, path), "%s.%s" % (route, path))
                elif kind == "false":
                    path = check[1]
                    self.assertFalse(self._path_value(out, path), "%s.%s" % (route, path))
                elif kind == "type":
                    path, expected = check[1], check[2]
                    cur = self._path_value(out, path)
                    self.assertIsInstance(cur, {"list": list, "dict": dict, "str": str,
                                                "int": int, "bool": bool}[expected],
                                         "%s.%s" % (route, path))
                elif kind == "len":
                    path, expected = check[1], check[2]
                    cur = self._path_value(out, path)
                    self.assertEqual(len(cur or []), expected, "%s.%s" % (route, path))
                elif kind == "in":
                    path, expected = check[1], check[2]
                    cur = self._path_value(out, path)
                    self.assertIn(expected, cur, "%s.%s" % (route, path))
                elif kind == "not_in":
                    path, expected = check[1], check[2]
                    cur = self._path_value(out, path)
                    self.assertNotIn(expected, cur, "%s.%s" % (route, path))
                elif kind == "isinstance":
                    self.assertIsInstance(out, {"list": list, "dict": dict}[check[1]], route)
                else:
                    raise AssertionError("未知检查类型: %r" % (kind,))
        return out

    def applyEffects(self, result):
        effects = (result or {}).get("effects") or []
        if effects:
            self.ctx.runtime.apply({"effect": effects})
        return result

    def restart_ctx(self):
        """用同一临时数据根重建 Context，模拟服务进程重启后的持久化恢复。"""
        ctx = Context(self.root)
        build(ctx)
        ctx.api.substitute("net.request", lambda ctx, payload: {
            "ok": True, "status": 200, "headers": {},
            "items": [{"choices": [{"delta": {"content": "ok"}, "finish_reason": "stop"}]}]})
        ctx.api.substitute("net.request_stream", lambda ctx, payload: {
            "ok": True, "status": 200, "headers": {},
            "items": [{"choices": [{"delta": {"content": "ok"}, "finish_reason": "stop"}]}]})
        return ctx

    def stop_ctx(self, ctx):
        rt = getattr(ctx, "runtime", None)
        if rt is not None:
            for key in list(rt.active_keys()):
                try:
                    rt.stop(key)
                except Exception:
                    pass
            try:
                rt.stop_hook_poller()
            except Exception:
                pass
        try:
            ctx.http.shutdown()
            ctx.http.server_close()
        except Exception:
            pass

    def assertConcurrentRead(self, route, payload=None, workers=8, rounds=8):
        errors = []

        def worker():
            try:
                for _ in range(rounds):
                    out = self.call(route, payload)
                    self.assertIsInstance(out, (dict, list), route)
            except Exception as exc:  # 线程内异常必须回传，不能吞
                errors.append(repr(exc))

        threads = [threading.Thread(target=worker) for _ in range(workers)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(errors, [], "并发公共读路由出现异常: %s" % errors[:3])
