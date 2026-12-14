"""Exercise responsibility changes without touching a working checkout."""
from collections import defaultdict
from pathlib import Path
import tempfile
import unittest

if __package__:
    from . import ownership
else:
    import ownership


class OwnershipTests(unittest.TestCase):
    def setUp(self):
        self.file = "scripts/gate_example.py"
        self.gate = "gate:" + self.file
        self.test = "test:" + self.file + "::test_red"
        self.row = dict(id="guard", how=[dict(file=self.file, gate=True, tests=["test_red"])])
        self.owners = defaultdict(list)
        for key in ownership.claims(self.row):
            self.owners[key].append(self.row["id"])

    def compare(self, live):
        return {item["id"]: item["evidence"]["problem"]
                for item in ownership.differences(set(live), self.owners)}

    def test_gate_and_its_self_test_share_one_source(self):
        self.assertEqual(self.compare([self.file, self.gate, self.test]), {})

    def test_renamed_case_even_when_file_count_is_unchanged(self):
        replacement = self.test + "_new"
        self.assertEqual(self.compare([self.file, self.gate, replacement]),
                         {self.test: "stale", replacement: "unowned"})

    def test_lost_gate_and_duplicate_file(self):
        self.owners[self.file].append("second")
        self.assertEqual(self.compare([self.file, self.test]), {self.file: "duplicate", self.gate: "stale"})

    def test_unknown_source_and_stale_reference(self):
        self.assertEqual(self.compare(["new.py"]), {"new.py": "unowned", self.file: "stale",
                                                    self.gate: "stale", self.test: "stale"})

    def test_invalid_nested_binding(self):
        for bad in (self.gate, self.test, {"file": "a", "gate": 1}, {"file": "b", "tests": "one"},
                    {"file": "b", "tests": [""]}):
            with self.assertRaises(ValueError):
                list(ownership.claims(dict(id="x", how=[bad])))

    def test_invalid_declaration_and_duplicate_yaml_field(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = "requirements/tests/demo.yaml"
            (root / path).parent.mkdir(parents=True)
            for text in ("id: empty", "id: a\nid: b\nwhat: x\nhow: [a]\nexpect: y\non_failure: z",
                         "id: gates.demo\nwhat: x\nhow: [a]\nexpect: y\non_failure: z"):
                (root / path).write_text(text, encoding="utf8")
                with self.assertRaises(ValueError):
                    list(ownership.declarations(root, {path}))
