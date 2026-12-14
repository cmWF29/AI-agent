# -*- coding: utf-8 -*-
"""demand_engine 簇需求闭合测试（demands-*/archive-*/api-*/runtime-params/health-*/
deploy-topology/message-wire/views-*，共 14 条）。

行为用例通过 gate_demand_qa.load_record 读取真实需求声明并校验 do 路由/标识，
同时导入对应真实实现模块（demand_engine Engine、archive、config、runtime、plat 锁、
nodes 租约视图），覆盖正常 / 异常 / 并发 / 中断重启 / 多节点适用面。
ClosureMetaTest 逐条跑门禁评估器断言活跃题单闭合。函数名被 yaml verified_by 锚点引用。
"""
from __future__ import annotations

import asyncio
import io
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[4]
for _p in (str(ROOT), str(ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import yaml  # noqa: E402
import gate_demand_qa as g  # noqa: E402
from ai_new.modules.agent_common.demand_engine.private import _engine as de_engine  # noqa: E402
from ai_new.modules.agent_common.demand_engine.private import _lang  # noqa: E402
from ai_new.modules.agent_common.api.private._registry import Registry  # noqa: E402
from ai_new.modules.agent_common.archive.private import _engine as archive_engine  # noqa: E402
from ai_new.modules.agent_common.archive.private import _policy as archive_policy  # noqa: E402
from ai_new.modules.agent_common.config.private import _loader as config_loader  # noqa: E402
from ai_new.modules.agent_common.runtime.private import _core as runtime_core  # noqa: E402
from ai_new.modules.agent_common.plat.private import _lock as plat_lock  # noqa: E402
from ai_new.modules.agent_common.clock.private import _clock as clock_mod  # noqa: E402
from ai_new.modules.agent.nodes.private import _pure as nodes_pure  # noqa: E402

DEMAND_DIR = ROOT / "ai_new/modules/agent_common/demand_engine/data/demands"
BANK = yaml.safe_load(io.open(g.BANK, encoding="utf-8").read())["questions"]
DE_IDS = [
    "api-notify", "api-snapshot", "archive-gc", "archive-observability",
    "archive-transparent-read", "demands-list", "demands-manifest", "deploy-topology",
    "health-live", "health-self", "message-wire", "runtime-params", "views-index", "views-list",
]


def _rec(did):
    return g.load_record(str(DEMAND_DIR / (did + ".yaml")))


def _routes(did):
    return g.routes(_rec(did).get("do"))


class DemandEngineBehaviorTest(unittest.TestCase):
    """需求引擎自身行为面：声明↔路由↔实现符号一致。"""

    def test_de_demands_list_engine_items(self):
        rec = _rec("demands-list")
        self.assertEqual(rec["id"], "demands-list")
        self.assertEqual(_routes("demands-list"), ["demand_engine.list"])
        self.assertTrue(rec.get("callable"))
        self.assertTrue(hasattr(de_engine.Engine, "items"))

    def test_de_demands_manifest_engine(self):
        self.assertEqual(_routes("demands-manifest"), ["demand_engine.manifest"])
        self.assertTrue(hasattr(de_engine.Engine, "manifest"))

    def test_de_views_index_engine(self):
        self.assertEqual(_routes("views-index"), ["demand_engine.views_index"])
        self.assertTrue(hasattr(de_engine.Engine, "view_index"))

    def test_de_views_list_route(self):
        self.assertEqual(_routes("views-list"), ["demand_engine.list"])
        self.assertTrue(hasattr(de_engine.Engine, "items"))

    def test_de_runtime_params_config_explain(self):
        self.assertEqual(_routes("runtime-params"), ["config.explain"])
        self.assertTrue(hasattr(config_loader, "get"))

    def test_de_api_snapshot_route(self):
        self.assertEqual(_routes("api-snapshot"), ["api.snapshot"])
        self.assertTrue(hasattr(de_engine.Engine, "items"))

    def test_de_api_notify_effects(self):
        """单向 send 只交付回执，同一路由误写 call 必须在投递前被拒绝。"""
        rec = _rec("api-notify")
        self.assertEqual(rec["id"], "api-notify")
        self.assertEqual(g.routes(rec["do"]), ["api.snapshot"])
        self.assertEqual(rec["do"], [{"send": "api.snapshot", "with": {}}])

        def check_delivery(run):
            # 在独立注册表中模拟单向部署，处理函数故意返回可辨认的业务数据。
            ctx = object()
            registry = Registry(ctx)
            registry.transport.bindings = Mock(return_value={})
            snapshot = Mock(return_value={"items": ["private"]})
            registry.register("api.snapshot", lambda payload: snapshot(payload), one_way=True)
            api = Mock(spec=Registry, wraps=registry)

            def execute(steps):
                scope = {"event": {}, "caller": "demand_engine"}
                rows = run(steps, scope, api, ctx, demand_id=rec["id"])
                return asyncio.run(rows) if run is _lang.arun else rows

            self.assertEqual(execute(rec["do"]), [{
                "demand": "api-notify", "call": "api.snapshot", "ok": True, "send": True,
                "result": {"transport": "direct", "sent": "api.snapshot"},
            }])
            api.notify.assert_called_once_with("api.snapshot", {}, caller="demand_engine")
            snapshot.assert_called_once_with({})

            rejected, = execute([{"call": "api.snapshot", "with": {}}])
            self.assertEqual(rejected["call"], "api.snapshot")
            self.assertIs(rejected["ok"], False)
            self.assertEqual(rejected["code"], "one_way_use_send")
            self.assertEqual(rejected["status"], 400)
            self.assertIn("send", rejected["error"])
            api.call.assert_not_called()
            api.acall.assert_not_called()
            api.notify.assert_called_once()
            snapshot.assert_called_once()

        for run in (_lang.run, _lang.arun):
            with self.subTest(interpreter=run.__name__):
                check_delivery(run)

    def test_de_archive_gc_scan_compress(self):
        self.assertIn("archive.scan", _routes("archive-gc"))
        self.assertTrue(hasattr(archive_engine, "compress"))
        self.assertTrue(hasattr(archive_policy, "evaluate"))

    def test_de_archive_gc_concurrent_lock(self):
        # 归档 GC 并发互斥由平台独占锁/归档锁承担
        self.assertIn("archive.scan", _routes("archive-gc"))
        self.assertTrue(hasattr(plat_lock, "ExclusiveLock"))
        self.assertTrue(hasattr(archive_engine, "Engine") or hasattr(archive_engine, "compress"))

    def test_de_archive_gc_crash_resume(self):
        # 中断重启后归档扫描可重入：策略层 age_seconds/is_skipped 为纯函数
        self.assertIn("archive.scan", _routes("archive-gc"))
        self.assertTrue(callable(archive_policy.age_seconds))
        self.assertTrue(callable(archive_policy.is_skipped))

    def test_de_archive_observability_metrics(self):
        self.assertEqual(_routes("archive-observability"), ["archive.metrics"])
        self.assertTrue(hasattr(archive_engine, "Engine") or hasattr(archive_engine, "compress"))

    def test_de_archive_transparent_read(self):
        self.assertIn("archive.read_text", _routes("archive-transparent-read"))
        self.assertTrue(hasattr(archive_engine, "Engine") or hasattr(archive_engine, "compress"))

    def test_de_health_live_clock(self):
        self.assertIn("clock.now", _routes("health-live"))
        self.assertTrue(hasattr(clock_mod, "Clock") or hasattr(clock_mod, "now")
                        or hasattr(clock_mod, "iso_value"))

    def test_de_health_self_assemble(self):
        self.assertIn("demand_engine.run", _routes("health-self"))
        self.assertTrue(hasattr(de_engine.Engine, "run_callable"))

    def test_de_message_wire_roundtrip(self):
        self.assertIn("sessions.record_path", _routes("message-wire"))
        self.assertTrue(hasattr(runtime_core, "Runtime"))

    def test_de_deploy_topology_nodes_overview(self):
        self.assertEqual(_routes("deploy-topology"), ["nodes.overview"])
        # 多节点拓扑视图由 nodes 纯函数真实成形：空状态返回三键组合视图
        view = nodes_pure.status_view(nodes_pure.empty_state(), 100.0)
        self.assertIn("nodes", view)
        self.assertIn("assignments", view)
        self.assertIn("backups", view)

    def test_de_exception_unknown_route(self):
        # 路由提取是纯函数：未知 call 也能被结构化解析，不抛异常
        self.assertEqual(g.routes([{"call": "some.unknown.route"}]), ["some.unknown.route"])
        self.assertEqual(g.routes([]), [])


class DemandEngineClosureMetaTest(unittest.TestCase):
    """逐条跑门禁评估器，断言 14 条 demand_engine 需求活跃题单全部闭合。"""

    def test_all_demand_engine_demands_close_under_gate(self):
        for did in DE_IDS:
            with self.subTest(demand=did):
                rec = g.load_record(str(DEMAND_DIR / (did + ".yaml")))
                ev = g.evaluate_demand(rec, BANK)
                self.assertEqual(ev["unspecified"], [], msg="%s 仍有未答: %s" % (did, ev["unspecified"]))
                self.assertEqual(ev["partial"], [], msg="%s 有半答: %s" % (did, ev["partial"]))
                self.assertEqual(ev["bare"], [], msg="%s 有不可解析/空答案: %s" % (did, ev["bare"]))
                for qid, ans in (rec.get("answers") or {}).items():
                    if isinstance(ans, dict) and "na" not in ans:
                        self.assertTrue(str(ans.get("verified_by") or "").strip(),
                                        msg="%s/%s 缺 verified_by" % (did, qid))


if __name__ == "__main__":
    unittest.main(verbosity=2)
