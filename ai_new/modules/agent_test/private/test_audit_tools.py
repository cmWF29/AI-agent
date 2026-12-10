"""审计工具（scripts/audit.py）的契约测试。

原则：口径只许来自 audit 子命令；这里不复制统计逻辑，只验证
（1）子命令在真仓库上跑得通且数字自洽，（2）判红函数对合成输入敏感。
"""
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]

_spec = importlib.util.spec_from_file_location("audit_cli", ROOT / "scripts" / "audit.py")
AUDIT = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(AUDIT)


def _run(sub, **kw):
    return AUDIT.main([sub, "--json"] + ([] if not kw.get("check") else ["--check"]))


class AuditSubcommandsTest(unittest.TestCase):
    def test_modules_reports_both_packages(self):
        res = AUDIT.audit.SUBS["modules"](ROOT)
        self.assertGreaterEqual(len(res["data"]["modules"]["agent_common"]), 20)
        self.assertGreaterEqual(len(res["data"]["modules"]["agent"]), 18)
        self.assertIsInstance(res["data"]["import_edges"], list)

    def test_demands_stats_add_up(self):
        res = AUDIT.audit.SUBS["demands"](ROOT)
        d = res["data"]
        self.assertEqual(d["count"], 205)
        self.assertAlmostEqual(d["mean"], round(d["steps"] / d["count"], 2), places=2)
        # 零步需求只允许是 view-* 视图需求（不是漏写步骤）
        self.assertTrue(all(x.startswith("view-") for x in d["zero"]))
        self.assertTrue(all(x["steps"] >= 2 for x in d["heavy"]))
        self.assertGreaterEqual(d["when"], 1)

    def test_routes_split_public_and_internal(self):
        res = AUDIT.audit.SUBS["routes"](ROOT)
        d = res["data"]
        self.assertEqual(d["public"] + d["internal"], d["total"])
        self.assertGreater(d["internal"], 0)

    def test_calls_flags_only_business_to_business(self):
        res = AUDIT.audit.SUBS["calls"](ROOT)
        for e in res["data"]["unregistered"]:
            self.assertNotEqual(e["target"].split(".")[0], e["caller"])
        # 台账必须闭合：新增业务→业务直调必须先登记（audit calls --check 即为门禁）
        self.assertEqual(res["violations"], [], "存在未登记的跨模块直调")

    def test_funcs_threshold_counts_oversize(self):
        res = AUDIT.audit.SUBS["funcs"](ROOT)
        self.assertTrue(res["data"]["count"] > 1000)
        self.assertTrue(all(f["lines"] > 200 or f["branches"] > 40 or f["calls"] > 150
                            for f in res["data"]["violations"]))

    def test_gates_lists_ci_matrix(self):
        res = AUDIT.audit.SUBS["gates"](ROOT)
        # 合并后条数变少（六件套合一、docsync 并入 gen_docs），数量下限跟着调
        self.assertGreaterEqual(len(res["data"]["ci"]), 12)
        self.assertIn("gen_docs.py", res["data"]["ci"])


class ScenarioLabelInferenceTest(unittest.TestCase):
    """标签推断是纯函数，用合成输入验证敏感度（不依赖真仓库）。"""

    def test_concurrent_fault_recover_keywords(self):
        g = AUDIT.audit.gates
        self.assertEqual(g.infer_labels("test_two_threads_race", ""), ["concurrent"])
        self.assertEqual(g.infer_labels("test_bad_body_returns_400", ""), ["fault"])
        self.assertEqual(g.infer_labels("test_restart_resumes_after_kill", ""), ["recover"])
        self.assertEqual(g.infer_labels("test_create_ticket", "正常建单"), [])

    def test_all_three_at_once(self):
        g = AUDIT.audit.gates
        self.assertEqual(sorted(g.infer_labels("test_concurrent_fault_recover", "并发 异常 恢复")),
                         ["concurrent", "fault", "recover"])


class PureHelpersTest(unittest.TestCase):
    def test_module_of_maps_path_to_module(self):
        from lib.audit import code
        p = Path("ai_new/modules/agent/tickets/__init__.py")
        self.assertEqual(code._module_of(p), "tickets")

    def test_owner_of_unknown_route_falls_back_to_prefix(self):
        from lib.audit import demands
        names = {r["name"] for r in demands.registered_routes(ROOT)}
        self.assertTrue(any(n.startswith("sessions.") for n in names))


if __name__ == "__main__":
    unittest.main()
