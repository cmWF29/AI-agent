"""Isolated checks of quality demand discovery, evidence and ordinary gate behavior."""
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import yaml

from tools.demand import quality
from scripts import gate_demand_qa as gate

ROOT = Path(__file__).resolve().parents[2]


class RunnerTests(unittest.TestCase):
    def test_real_commands_support_root_and_sibling_imports(self):
        records, _ = quality.discover(ROOT)
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ, TEMP=tmp, TMP=tmp, TMPDIR=tmp)
            env.pop("PYTHONPATH", None)
            for did in (
                "test:tools/demand/test_hierarchy.py::TestHierarchy.test_real_manifest_and_all_links",
                "test:ai_new/modules/agent_test/private/test_gate_demand_tests.py::"
                "GateDemandTestsTest.test_bench_label_without_case_fails",
            ):
                with self.subTest(did=did):
                    source = records[did]["source"]
                    result = subprocess.run([sys.executable, "-B", *source["python_args"]],
                                            cwd=ROOT / source["cwd"], env=env, capture_output=True,
                                            timeout=90)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertIn(b"Ran 1 test", result.stderr)
                    self.assertIn(b"OK", result.stderr)

    def test_nonexistent_method_cannot_pass(self):
        result = subprocess.run([sys.executable, "-B", "-m", "tools.demand.quality",
                                 "tools/demand/test_quality.py", "RunnerTests.test_not_here"],
                                cwd=ROOT, capture_output=True, timeout=15)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"test_not_here", result.stderr)


class QualityTests(unittest.TestCase):
    did = "test:tests/test_sample.py::T.test_one"
    gid = "gate:scripts/gate_sample.py"
    question = "Q.act.post"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.write(quality.REGISTRY, "gates:\n- {id: gate_sample, entry: scripts/gate_sample.py, kind: executable}\n")
        self.write(quality.CHECKS, "checks:\n- id: sample\n  entry: tests/test_sample.py\n"
                                  "  cases: [{test: test_one, demands: [a]}]\n")
        self.write("scripts/gate_sample.py", '"""Reject an absent case."""\nraise SystemExit(0)\n')
        self.write("tests/test_sample.py", "import unittest\nclass T(unittest.TestCase):\n"
                   "    def test_one(self):\n        self.assertEqual(1, 1)\n")
        self.write(quality.DEMANDS + "/a.yaml", "id: a\n")
        self.write("bank.yaml", "questions:\n- {id: Q.act.post, base: true}\n")
        gate._pairing()
        self.enterContext(patch.multiple(gate, ROOT=str(self.root), BANK=str(self.root / "bank.yaml"),
                                         DEM=str(self.root / quality.DEMANDS),
                                         _quality_records=lambda bank: quality.load(self.root, gate, bank)))

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def review(self, did, **overrides):
        records, _ = quality.discover(self.root)
        anchor = "quote:scripts/gate_sample.py::Reject an absent case."
        data = dict(id=did, sha256=records[did]["source"]["sha256"],
                    reason="An absent case would hide a regression", reason_by=anchor,
                    check="Check the case is present", on_failure="Restore the missing case",
                    answers={self.question: {"value": "Case is present", "verified_by": anchor}})
        data.update(overrides)
        self.write(quality.REVIEWS + "/" + did.split(":")[0] + ".yaml", yaml.safe_dump(data))

    def invoke(self, status, *args):
        out = io.StringIO()
        with patch.object(sys, "argv", ["gate_demand_qa.py", *args]), redirect_stdout(out):
            code = gate.main()
        self.assertEqual(code, status, out.getvalue())
        return out.getvalue()

    def test_default_audits_new_code_and_preserves_business_filter(self):
        self.review(self.did)
        self.review(self.gid)
        self.assertIn("GATE PASS", self.invoke(0, "--quality"))
        self.assertIn("business total=1 red=1", self.invoke(1))
        self.write(quality.DEMANDS + "/a.yaml", "id: a\nanswers:\n  Q.act.post:\n"
                   "    value: visible\n    verified_by: 'quote:scripts/gate_sample.py::Reject an absent case.'\n")
        self.assertIn("demands=3", self.invoke(0))
        self.write("elsewhere/test_async.py", "async def test_new():\n    assert False\n")
        out = self.invoke(1, "--limit", "0")
        self.assertIn("UNSPEC  test:elsewhere/test_async.py::test_new", out)
        self.assertIn("DEFINITION test:elsewhere/test_async.py::test_new", out)
        self.assertIn("demands=1", self.invoke(0, "--only", "a"))
        self.assertIn("demands=1", self.invoke(0, "--dem-dir", str(self.root / quality.DEMANDS)))
        self.assertEqual(json.loads(self.invoke(0, "--explain", "a"))["demand"], "a")
        self.invoke(2, "--quality", "--only", "missing")
        self.assertEqual(json.loads(self.invoke(0, "--quality", "--explain", self.did))
                         ["record"]["source"]["symbol"], "T.test_one")

    def test_broken_registry_case_and_demand_links(self):
        self.write(quality.REGISTRY, "gates:\n- {id: gone, entry: scripts/gate_deleted.py}\n")
        self.write(quality.CHECKS, "checks:\n- id: sample\n  entry: tests/test_sample.py\n"
                                   "  cases: [{test: test_missing, demands: [ghost]}]\n")
        self.write("scripts/gate_added.py", "raise SystemExit(1)\n")
        self.write("tests/test_invalid.py", "def test_bad(:\n")
        out = self.invoke(1, "--quality")
        for token in ("gate_deleted.py", "test_missing", "missing demand ghost", "test_invalid.py",
                      "gate:scripts/gate_added.py", "missing gate registration"):
            self.assertIn(token, out)

    def test_multiple_classes_and_governance_case_selectors(self):
        self.write("tools/test_more.py", "class TestA:\n    def test_one(self): assert 1\n"
                   "class TestB:\n    async def test_one(self): assert 2\n")
        self.write("scripts/verify_governance.py", "@case('Q01', 'W1')\ndef q01(ctx): pass\n")
        self.write("tools/parse.py", "def selftest(): assert True\nif '--selftest' in argv: selftest()\n")
        self.write("scripts/verify_api_e2e.py", "def scenario_bench(): ok('sample')\n"
                   "SCENARIOS = {'bench': scenario_bench}\n")
        records, errors = quality.discover(self.root)
        self.assertFalse(errors)
        self.assertEqual(records["test:tools/parse.py::selftest"]["source"]["python_args"],
                         ["tools/parse.py", "--selftest"])
        for selector in ("TestA.test_one", "TestB.test_one"):
            self.assertIn("test:tools/test_more.py::" + selector, records)
        for did, args in (("verify_governance.py::q01", ["--case", "Q01"]),
                          ("verify_api_e2e.py::scenario_bench.sample", ["--scenario", "bench"])):
            self.assertEqual(records["test:scripts/" + did]["source"]["python_args"][-2:], args)

    def test_broken_definition_stale_digest_and_orphan(self):
        for invalid in ({"related": ["gate:nope"]}, {"sha256": "wrong"}, {"check": "pending"},
                        {"reason_by": "quote:missing.py::missing original source"}, {"on_failure": ""}):
            self.review(self.did, **invalid)
            self.assertIn("DEFINITION " + self.did, self.invoke(1, "--quality", "--only", self.did))
        self.review(self.did)
        self.write("tests/test_sample.py", "def test_replacement(): assert True\n")
        self.assertIn("missing source", self.invoke(1, "--quality"))

    def test_bank_change_unknown_partial_broken_evidence_and_bad_na(self):
        self.review(self.did)
        self.write("bank.yaml", "questions:\n- {id: Q.act.post, base: true}\n"
                               "- {id: Q.new, base: true}\n- {id: Q.old, base: true, status: retired}\n")
        out = self.invoke(1, "--quality", "--only", self.did)
        self.assertIn("Q.new", out)
        self.assertNotIn("Q.old", out)
        self.write("bank.yaml", "questions:\n- {id: Q.act.post, base: true}\n")
        for answer, marker in [
            ({"value": "unknown"}, "UNSPEC"),
            ({"value": "first", "verified_by": "quote:scripts/gate_sample.py::Reject an absent case.",
              "gap": "second missing"}, "PARTIAL"),
            ({"value": "yes", "verified_by": "quote:scripts/gate_sample.py::missing statement"}, "UNSPEC"),
            ({"value": "yes", "verified_by": "state:scripts/gate_sample.py::not_in_source"}, "DEFINITION"),
            ({"na": "outside", "by": "missing quote"}, "UNSPEC"),
        ]:
            self.review(self.did, answers={self.question: answer})
            self.assertIn(marker, self.invoke(1, "--quality", "--only", self.did))
