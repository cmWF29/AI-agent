"""The mapping gate must reject unregistered scenarios and nonexistent demands."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "scripts"))

import gate_demand_tests as gate  # noqa: E402

DEMAND = """id: d1
title: First demand
tags: [ticket]
enabled: true
do:
- call: demo.route
expect:
  given:
    input: {}
  calls:
  - demo.route
  promise: Minimal demand
"""

BENCH = '''SCENARIOS = {"bench": scenario_agent_bench}

def scenario_agent_bench():
%s
    return {"cases": 1}
'''


def _bench(labels, asserted=True):
    rows = []
    for x in labels:
        if asserted:
            rows.append('    must(True, "assert")')
        rows.append('    ok("%s")' % x)
    return BENCH % "\n".join(rows)


class GateDemandTestsTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="gate-demand-")
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)
        (self.tmp / "demands").mkdir()
        (self.tmp / "demands" / "d1.yaml").write_text(DEMAND, encoding="utf-8")
        self.checks = self.tmp / "checks.yaml"
        self.bench = self.tmp / "bench.py"
        self.tests = self.tmp / "tests"
        self.tests.mkdir()
        (self.tests / "test_mod.py").write_text(
            "import unittest\n"
            "class T(unittest.TestCase):\n"
            "    def test_ok(self):\n"
            "        self.assertTrue(True)\n"
            "    def test_empty(self):\n"
            "        pass\n", encoding="utf-8")
        self.map = self.tmp / "map.md"
        self._old = (gate.DEMANDS, gate.CHECKS, gate.MAP, gate.BENCH_FILE)
        gate.DEMANDS = self.tmp / "demands"
        gate.CHECKS = self.checks
        gate.MAP = self.map
        gate.BENCH_FILE = self.bench

    def tearDown(self):
        gate.DEMANDS, gate.CHECKS, gate.MAP, gate.BENCH_FILE = self._old

    def _write(self, labels, cases, asserted=True):
        self.checks.write_text(
            "checks:\n"
            "- id: demands\n"
            "  module: test_demands\n"
            "  covers_all: true\n"
            "- id: agent-bench\n"
            "  module: verify_api_e2e\n"
            "  kind: e2e\n"
            "  cases:\n%s\n" % cases, encoding="utf-8")
        self.bench.write_text(_bench(labels, asserted), encoding="utf-8")
        self.map.write_text(gate.render(gate._demands(), gate._checks(), gate._claims()),
                            encoding="utf-8")

    def test_valid_mapping_passes(self):
        self._write(["c1"], "  - id: c1\n    demands: [d1]\n    asserts: 最终态")
        self.assertEqual(gate.problems(), [])

    def test_bench_label_without_case_fails(self):
        """Only the unregistered label should appear in the missing-case diagnostic."""
        self._write(["c1", "orphan"], "  - id: c1\n    demands: [d1]\n    asserts: final state")
        self.assertEqual(gate.problems(), ["bench 标签没有验收用例: ['orphan']"])

    def test_case_without_real_label_fails(self):
        self._write(["c1"], "  - id: ghost\n    demands: [d1]\n    asserts: 最终态")
        self.assertTrue(any("没有对应真实标签" in x for x in gate.problems()))

    def test_label_without_must_assertion_fails(self):
        self._write(["c1"], "  - id: c1\n    demands: [d1]\n    asserts: 最终态",
                    asserted=False)
        self.assertTrue(any("没有 must" in x for x in gate.problems()))

    def test_case_must_point_to_existing_demand(self):
        self._write(["c1"], "  - id: c1\n    demands: [nope]\n    asserts: 最终态")
        self.assertTrue(any("不存在的需求" in x for x in gate.problems()))

    def test_empty_test_method_is_not_an_assertion(self):
        path = self.tests / "test_mod.py"
        self.assertTrue(gate._method_asserts(path, "test_ok"))
        self.assertFalse(gate._method_asserts(path, "test_empty"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
