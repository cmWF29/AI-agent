"""Exercise the patrol lifecycle in temporary output, without running any target."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml

if __package__:
    from . import quality_packets as packets
else:
    import quality_packets as packets

patrol = packets.patrol
BENCH = "test:test_sample.py::test_bench"
OTHER = "test:test_sample.py::test_other"


class QualityPacketsTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.out = self.root / "tools/inspection"
        # Keep unrelated sources and future reviews out of the test inventory.
        patrol.write(self.root / patrol.BANK, "questions: [{id: Q.done, ask: Done}, {id: Q.open, ask: Open}]")
        patrol.write(self.root / "test_sample.py", "def test_bench(): pass\ndef test_other(): pass\n")
        patrol.write(self.root / "scripts/gate_a.py", "pass\n")
        patrol.write(self.root / "scripts/gate_b.py", "pass\n")
        patrol.write(self.root / packets.quality.REGISTRY,
                     "gates: [{id: a, entry: scripts/gate_a.py}, {id: b, entry: scripts/gate_b.py}]")
        patrol.write(self.root / packets.quality.CHECKS, "checks: [{id: bench, entry: test_sample.py}]")
        records, _ = packets.quality.discover(self.root)
        self.review = "tools/demand/quality/sample.yaml"
        self.fixture = dict(id=BENCH, sha256=records[BENCH]["source"]["sha256"], reason="sample",
                            reason_by="quote:test_sample.py::test_bench", check="sample", on_failure="inspect")
        patrol.write(self.root / self.review, yaml.safe_dump(self.fixture))
        gate = self.enterContext(patch.object(patrol.demand_questions, "load_gate")).return_value
        gate.evidence.MIN_QUOTE_CHARS = 17
        gate.is_unknown_value.return_value = False
        gate.resolve_anchor.return_value = None
        self.result = {"partial": [{"qid": "Q.open", "gap": "sample gap"}], "unspecified": [],
                       "answered": ["Q.done"]}
        gate.evaluate_demand.return_value = self.result
        self.name = packets.work_id(BENCH)
        self.task = self.out / "assignments" / (self.name + ".md")

    def test_selection_and_retirement(self):
        packets.export(self.root, self.out, [BENCH, OTHER])
        rows = patrol.definitions(self.out)
        self.assertEqual(set(rows), {self.name, packets.work_id(OTHER)})
        self.assertIn(self.review, rows[self.name]["inputs"])
        self.assertEqual(["Q.open"], rows[self.name]["questions"])
        self.assertIn("PARTIAL Q.open sample gap", patrol.read(self.task))
        self.assertIn("python_args", patrol.read(self.task))
        for text in ("verified_by: 'quote:", "at least 17 characters", "tools/demand/quality.py",
                     "--quality --explain", "--quality --only", "gap:", "Never invent N/A"):
            self.assertIn(text, patrol.read(self.task))
        other = packets.work_id(OTHER)
        self.assertIn(f"tools/demand/quality/{other}.yaml", rows[other]["scope"])
        patrol.assign(self.root, self.out, check=self.name)
        patrol.transition(self.root, self.out, self.name, True, "test")
        packets.export(self.root, self.out, [BENCH, OTHER])
        self.assertFalse(self.task.exists())
        self.assertTrue(self.task.with_name(other + ".md").exists())

    def test_bounded_batch_and_ownership(self):
        with self.assertRaises(ValueError):
            packets.export(self.root, self.out, kind="gate")
        packets.export(self.root, self.out, kind="gate", limit=1)
        self.assertEqual(len(patrol.definitions(self.out)), 1)
        patrol.write(self.task, "authored")
        with self.assertRaisesRegex(ValueError, "overwrite"):
            packets.export(self.root, self.out, [BENCH])
        self.assertEqual(patrol.read(self.task), "authored")

    def test_resolution_and_active_receipt(self):
        packets.export(self.root, self.out, [BENCH])
        issued = patrol.issued_snapshot(self.task)
        receipt = self.task.with_suffix(".preflight.json")
        patrol.write(receipt, json.dumps({"snapshot": issued}))
        self.result.update(partial=[], answered=["Q.done", "Q.open"])
        packets.export(self.root, self.out, [BENCH])
        self.assertEqual(patrol.issued_snapshot(self.task), issued)
        receipt.unlink()
        for _ in range(2):
            packets.export(self.root, self.out, [BENCH])
            self.assertFalse(self.task.exists())
            self.assertNotIn(self.name, patrol.definitions(self.out))

    def test_definition_only(self):
        self.result.update(partial=[], answered=["Q.done", "Q.open"])
        packets.export(self.root, self.out, [OTHER])
        row = patrol.definitions(self.out)[packets.work_id(OTHER)]
        self.assertIn("Definition only", row["purpose"])
        record = packets.quality.discover(self.root)[0][OTHER]
        record["definition_errors"] = ["definition missing"]
        record["answers"] = {"Q.done": dict(origin="computed", value="tests.example",
                                            verified_by="quote:requirements/tests/example.yaml::test_sample.py")}
        gate = patrol.demand_questions.load_gate(self.root)
        row = packets.definition(record, gate, patrol.pairing.load_bank(self.root))
        self.assertIn("COMPUTED Q.done tests.example", row["purpose"])
        self.assertEqual(row["inputs"], ["test_sample.py", "tools/demand/quality_facts.py",
                                         "requirements/tests/example.yaml"])


if __name__ == "__main__":
    unittest.main()
