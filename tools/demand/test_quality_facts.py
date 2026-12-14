"""Counterexamples for mechanical quality answers. Never execute the source fixture."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

import yaml

from tools.demand import pairing, quality


class QualityFactsTest(unittest.TestCase):
    def setUp(self):
        repo = Path(__file__).resolve().parents[2]
        self.bank = [q for q in pairing.load_bank(repo) if q["id"] in quality.facts.VERSIONS]
        self.assertEqual({q["id"]: pairing.question_version(q) for q in self.bank}, quality.facts.VERSIONS)
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.runner = self.root / quality.facts.RUNNER
        self.runner.parent.mkdir(parents=True)
        self.runner.write_bytes((repo / quality.facts.RUNNER).read_bytes())
        self.file = "tests/test_signatures.py"
        self.key = f"test:{self.file}::S.test_real"
        self.gate = "gate:scripts/gate_alpha.py"
        self.write(self.file, """raise AssertionError("must not import")
class S(unittest.TestCase):
    def test_real(self): pass
    def test_other(self, value): pass
    @patch("value")
    def test_wrapped(self): pass
""")
        self.write(quality.REGISTRY, "gates: [{id: alpha, owner: PM, entry: scripts/gate_alpha.py}]")
        self.write(quality.CHECKS, "checks: [{id: signatures, entry: tests/test_signatures.py}]")
        self.write("scripts/gate_alpha.py", "pass")
        self.declare("alpha")
        self.write("requirements/gates/alpha.yaml", """id: gates.alpha
what: Verify the sample
how: [{file: scripts/gate_alpha.py, gate: true}]
expect: Fail on an incorrect result
on_failure: Check the sample input.
""")

    def write(self, name, text):
        file = self.root / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")

    def declare(self, name, selector="S.test_real"):
        row = dict(id="tests." + name, what="Verify the method",
                   how=[dict(file=self.file, tests=[selector])],
                   expect="The correct selector.", on_failure="Inspect the selector.")
        self.write(f"requirements/tests/{name}.yaml", yaml.safe_dump(row))

    def load(self):
        records, errors = quality.load(self.root, None, self.bank)
        self.assertEqual(errors, [])
        return records

    def test_owner_requires_unique_file_and_selector(self):
        rows = self.load()
        target = rows[self.key]
        owner = target["answers"]["Q.life.owner"]
        self.assertIn("tests.alpha", owner["value"])
        self.assertIn("Inspect the selector.", owner["value"])
        self.assertEqual(owner["origin"], "computed")
        self.assertEqual(rows[self.gate]["answers"]["Q.life.owner"]["registry_owner"], "PM")
        self.assertTrue(target["definition_errors"])
        self.declare("alpha", "S.test_other")
        self.assertNotIn("Q.life.owner", self.load()[self.key]["answers"])
        self.declare("beta")
        self.assertNotIn("Q.life.owner", self.load()[self.key]["answers"])

    def test_runner_and_signature_drift(self):
        rows = self.load()
        answer = rows[self.key]["answers"]["Q.bound.input"]
        self.assertEqual(answer["source_sha256"], rows[self.key]["source"]["sha256"])
        for suffix in ("other", "wrapped"):
            key = f"test:{self.file}::S.test_{suffix}"
            self.assertNotIn("Q.bound.input", rows[key].get("answers", {}))
        self.runner.write_text(self.runner.read_text(encoding="utf-8").replace("args.file", "args.path"), encoding="utf-8")
        self.assertNotIn("Q.bound.input", self.load()[self.key]["answers"])

    def test_explicit_gap_and_changed_question(self):
        rows = self.load()
        manual = {"Q.life.owner": {"value": "Investigating", "gap": "Find the right incident contact."}}
        rows[self.key]["answers"] = deepcopy(manual)
        self.bank = [dict(q, ask="A new question") if q["id"] == "Q.bound.input" else q for q in self.bank]
        quality.facts.attach(self.root, rows, self.bank)
        self.assertEqual(rows[self.key]["answers"], manual)
        self.write(quality.REVIEWS + "/forged.yaml", yaml.safe_dump({
            "id": self.key,
            "answers": {"Q.life.owner": {"origin": "computed", "value": "forged"}},
        }))
        _, errors = quality.load(self.root, Mock(), self.bank)
        self.assertEqual(len(errors), 1)
        self.assertIn("computed facts must come from the live scan", errors[0])


if __name__ == "__main__":
    unittest.main()
