"""就绪探针：ready = 逐项探测 + 全通过才算能对外服务。

存活（live）与就绪（ready）必须分开：进程活着但存储/时钟不可用时，重启没有意义，
先让探针看见 ready=false 与具体失败项，才谈得上"该不该接流量"。
"""
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from ai_new.modules.agent import health as health_mod  # noqa: E402
from ai_new.modules.agent.health.private import _pure  # noqa: E402


class _Ctx:
    def __init__(self):
        self.cfg = {"runtime": {"workers": 2}}
        self.clock = mock.Mock()
        self.clock.now.return_value = {"ts": 1000}
        self.storage = mock.Mock()
        self.storage.own.return_value = Path("/tmp/health")
        self.demand_engine = mock.Mock()
        self.demand_engine.items.return_value = [{"id": "a"}, {"id": "b"}]
        self.api = mock.Mock()
        self.loaded = {"a": object()}


class ReadyPureTest(unittest.TestCase):
    def test_all_checks_pass_means_ready(self):
        got = _pure.ready({"checks": [{"name": "config", "ok": True, "detail": "sections=2"}]})
        self.assertTrue(got["ok"])
        self.assertEqual(got["failed"], [])

    def test_empty_checks_is_still_ready(self):
        """没有探针可跑（例如极简装配）时不该报"不就绪"，否则探针本身成了故障源。"""
        self.assertTrue(_pure.ready({"checks": []})["ok"])

    def test_any_failure_marks_not_ready_and_names_it(self):
        got = _pure.ready({"checks": [
            {"name": "config", "ok": True, "detail": ""},
            {"name": "storage", "ok": False, "detail": "PermissionError: denied"},
        ]})
        self.assertFalse(got["ok"])
        self.assertEqual(got["failed"], ["storage"])
        self.assertEqual(len(got["checks"]), 2)


class ReadyRouteTest(unittest.TestCase):
    def setUp(self):
        self.ctx = _Ctx()
        health_mod.setup(self.ctx)

    def test_setup_registers_ready_route(self):
        names = [c.args[0] for c in self.ctx.api.register.call_args_list]
        self.assertIn("health.ready", names)
        self.assertIn("health.live", names)

    def test_ready_reports_all_probes_ok(self):
        got = health_mod._route_ready(self.ctx, None)
        self.assertTrue(got["ok"])
        self.assertEqual([c["name"] for c in got["checks"]],
                         ["config", "demand_engine", "storage", "clock"])
        self.assertEqual(got["failed"], [])

    def test_probe_failure_is_a_result_not_an_exception(self):
        self.ctx.demand_engine.items.side_effect = RuntimeError("engine not ready")
        got = health_mod._route_ready(self.ctx, None)
        self.assertFalse(got["ok"])
        self.assertEqual(got["failed"], ["demand_engine"])
        detail = [c["detail"] for c in got["checks"] if c["name"] == "demand_engine"][0]
        self.assertIn("RuntimeError", detail)
        self.assertIn("engine not ready", detail)

    def test_probe_success_carries_a_detail(self):
        got = health_mod._probe("clock", lambda: 1000)
        self.assertTrue(got["ok"])
        self.assertEqual(got["detail"], "1000")

    def test_not_ready_reports_503_and_names_the_dependency(self):
        """探针不能回 2xx：编排器靠状态码判"能不能接流量"，body 只是给人看原因。"""
        self.ctx.storage.own.side_effect = OSError("disk gone")
        got = health_mod._route_ready(self.ctx, None)
        self.assertFalse(got["ok"])
        self.assertEqual(got["status"], 503)
        self.assertEqual(got["code"], "not_ready")
        self.assertIn("storage", got["error"])
        self.assertEqual(got["failed"], ["storage"])

    def test_all_probes_failing_still_returns_structured_body(self):
        self.ctx.cfg = None
        self.ctx.demand_engine.items.side_effect = ValueError("down")
        self.ctx.storage.own.side_effect = OSError("disk")
        self.ctx.clock.now.side_effect = KeyError("ts")
        got = health_mod._route_ready(self.ctx, None)
        self.assertFalse(got["ok"])
        self.assertEqual(len(got["failed"]), 3)
        self.assertEqual(len(got["checks"]), 4)


if __name__ == "__main__":
    unittest.main()
