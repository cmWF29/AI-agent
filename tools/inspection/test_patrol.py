import json
import re
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

if __package__:
    from . import patrol
else:
    import patrol


class Patrol(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.out = self.root / "out"
        self.module = self.root / patrol.MODULES / "agent/demo"
        self.api = self.module / "data/api.yaml"
        self.source = self.module / "__init__.py"
        patrol.write(self.api, "routes: {demo.read: {}}\n")
        patrol.write(self.source, "def read(): return 1\n")
        self.bank = [
            {"id": "Q.act.hidden", "ask": "Any side effects?", "base": True},
            {"id": "Q.example", "ask": "Which inputs?", "base": True},
            {"id": "Q.old", "ask": "Retired?", "base": True, "status": "retired"},
        ]
        self.gate = patrol.demand_questions.load_gate()

    def scan(self, name=None, record=False):
        with patch.object(patrol.demand_questions, "load_gate", return_value=self.gate):
            patrol.write(self.root / patrol.BANK, json.dumps({"questions": self.bank}))
            patrol.run(self.root, self.out, name, record)

    def task(self, name="demo.read"):
        return self.out / "tasks" / (name + ".md")

    def reply(self, name="demo.read", gap=False):
        task = patrol.read(self.task(name))
        reply = {"snapshot": re.search(r'"snapshot": "(.*?)"', task)[1], "answers": {}}
        for key in re.findall(r"^### (\S+)", task, re.M):
            status = "gap" if gap and key == "Q.example" else "answered"
            reply["answers"][key] = [status, "Observed the read entry.", "ai_new/modules/agent/demo/__init__.py:1"]
        path = self.out / "replies" / (name + ".json")
        patrol.write(path, json.dumps(reply))
        return path

    def test_api_incremental(self):
        self.scan()
        original = patrol.read(self.task())
        self.scan()
        self.assertEqual(original, patrol.read(self.task()))
        self.assertNotIn("Q.old", original)
        self.reply()
        self.scan("demo.read", True)
        self.assertFalse(self.task().exists())
        self.bank[1]["ask"] = "Which inputs are valid?"
        self.scan()
        self.assertIn("### Q.example", patrol.read(self.task()))
        self.assertNotIn("### Q.act.hidden", patrol.read(self.task()))
        self.bank.append({"id": "Q.new", "base": True, "ask": "New?"})
        self.scan()
        self.assertIn("### Q.new", patrol.read(self.task()))
        self.bank[1]["status"] = "retired"
        self.scan()
        self.assertNotIn("### Q.example", patrol.read(self.task()))
        patrol.write(self.source, "def read(): return 2\n")
        self.scan()
        self.assertIn("### Q.act.hidden", patrol.read(self.task()))

    def test_gap_and_stale_input(self):
        self.scan()
        reply = self.reply(gap=True)
        patrol.write(self.source, "def read(): return 2\n")
        with self.assertRaisesRegex(ValueError, "Stale"):
            self.scan("demo.read", True)
        self.scan()
        self.reply(gap=True)
        self.scan("demo.read", True)
        self.assertIn("Pending 1 / 2", patrol.read(self.task()))
        self.reply()
        patrol.write(reply, patrol.read(reply).replace(".py:1", ".py:19"))
        with self.assertRaisesRegex(ValueError, "evidence"):
            self.scan("demo.read", True)
        self.scan()
        self.assertIn("Pending 1 / 2", patrol.read(self.task()))

    def test_arch_and_discovery(self):
        name = "arch.demo"
        arch = self.module / "arch.md"
        self.scan()
        self.assertFalse(arch.exists())
        self.reply(name)
        with self.assertRaisesRegex(ValueError, "Missing"):
            self.scan(name, True)
        patrol.write(arch, "# Demo\n")
        self.scan(name, True)
        self.assertFalse(self.task(name).exists())
        patrol.write(arch, "# Changed\n")
        self.scan()
        self.assertTrue(self.task(name).exists())
        patrol.write(self.api, "routes: {demo.new: {}}\n")
        self.scan()
        self.assertFalse(self.task().exists())
        self.assertTrue(self.task("demo.new").exists())
        self.assertNotIn("demo.read", patrol.read(self.out / "queue.md"))
        self.assertEqual("# Changed\n", patrol.read(arch))

    def test_external_evidence(self):
        self.scan()
        reply = self.reply()
        doc = self.root / "caller.py"
        patrol.write(doc, "read()\n")
        data = json.loads(patrol.read(reply))
        data["answers"]["Q.example"].append("caller.py:1")
        patrol.write(reply, json.dumps(data))
        self.scan("demo.read", True)
        patrol.write(doc, "print(read())\n")
        self.scan()
        self.assertIn("### Q.example", patrol.read(self.task()))
        self.assertNotIn("### Q.act.hidden", patrol.read(self.task()))
        with self.assertRaisesRegex(ValueError, "Stale"):
            self.scan("demo.read", True)

    def test_demand_scope(self):
        self.bank.append({"id": "Q.write", "ask": "Writes?", "applies_to": ["has_write"]})
        self.scan()
        self.assertNotIn("### Q.write", patrol.read(self.task()))
        parent = self.root / patrol.DEMANDS / "base.yaml"
        patrol.write(parent, "id: base\nwhat: {claim: Keep data}\n")
        patrol.write(parent.with_name("save.yaml"), "id: save\ninherit: [base]\nhow:\n  do:\n"
                     "    - call: demo.read\n    - call: runtime.apply\n")
        self.scan()
        task = patrol.read(self.task())
        self.assertIn("### Q.write", task)
        for name in ("arch.demo", "demo.read"):
            self.assertIn("base.yaml", patrol.read(self.task(name)))
            self.scan(name)
        self.assertEqual(task, patrol.read(self.task()))

    def change(self, target, retire=True):
        with patch.object(patrol.demand_questions, "load_gate", return_value=self.gate):
            patrol.transition(self.root, self.out, target, retire, "Moved to a new workflow")

    def test_retired_reviews_and_family(self):
        self.scan()
        for name in ("demo.read", "arch.demo"):
            self.reply(name)
            patrol.write(self.module / "arch.md", "# Demo\n")
            self.scan(name, True)
        receipts = {p: p.read_bytes() for p in (self.out / "reviews").glob("*.json")}
        self.assertEqual(len(receipts), 2)
        self.change("demo.read")
        self.change("arch")
        patrol.write(self.source, "def read(): return 2\n")
        patrol.write(self.api, "routes: {demo.new: {}, demo.read: {}}\n")
        self.scan()
        self.assertTrue(self.task("demo.new").exists())
        self.assertFalse(self.task().exists())
        self.assertFalse(self.task("arch.demo").exists())
        with self.assertRaisesRegex(ValueError, "retired"):
            self.scan("demo.read", True)
        self.change("api")
        self.assertNotIn("demo", patrol.read(self.out / "queue.md"))
        self.change("api", False)
        self.assertFalse(self.task().exists())
        self.change("demo.read", False)
        self.change("arch", False)
        self.assertTrue(self.task().exists())
        self.assertTrue(self.task("arch.demo").exists())
        self.assertIn("Moved to a new workflow", patrol.read(self.out / "lifecycle.jsonl"))
        for path, data in receipts.items():
            self.assertEqual(path.read_bytes(), data)

    def define(self, count=1):
        patrol.write(self.root / patrol.BANK, json.dumps({"questions": self.bank}))
        self.folder = self.out / "assignments"
        self.config = self.out / "definitions" / "sample.yaml"
        self.rows = [dict(id=f"work.job{i}", purpose="Check reads", scope="Demo only", acceptance="Unit test",
                          questions=["Q.example"], inputs=[self.source.relative_to(self.root).as_posix()])
                     for i in range(count)]
        patrol.write(self.config, json.dumps(self.rows))

    def test_batch_retirement_and_removal(self):
        self.define(100)
        manual = self.folder / "work.manual.md"
        patrol.write(manual, "# Inspect work.manual\n")
        patrol.assign(self.root, self.out)
        self.assertEqual(len(list(self.folder.glob("work.job*.md"))), 100)
        first = self.folder / "work.job0.md"
        self.assertIn("1 files, 1 lines, 21 bytes", patrol.read(first))
        patrol.assign(self.root, self.out, "work.job0")
        self.change("work.job0")
        self.assertFalse(first.exists())
        self.change("work")
        self.assertEqual(list(self.folder.glob("*.md")), [manual])
        self.rows.pop()
        patrol.write(self.config, json.dumps(self.rows))
        self.change("work", False)
        self.assertFalse(first.exists())
        self.change("work.job0", False)
        self.assertEqual(len(list(self.folder.glob("work.job*.md"))), 99)
        self.config.unlink()
        patrol.assign(self.root, self.out)
        self.assertEqual(list(self.folder.glob("*.md")), [manual])

    def test_review_and_stale_work(self):
        self.define(2)
        patrol.assign(self.root, self.out)
        name = "work.job0"
        path = self.folder / (name + ".md")
        original = path.read_bytes()
        other = self.folder / "work.job1.md"
        other_original = other.read_bytes()
        issued = patrol.issued_snapshot(path)
        preflight = self.folder / (name + ".preflight.json")
        result = self.folder / (name + ".result.json")
        patrol.write(preflight, json.dumps({"snapshot": issued}))
        patrol.write(result, json.dumps({"snapshot": issued, "status": "gap"}))
        with self.assertRaisesRegex(ValueError, "incomplete"):
            patrol.assign(self.root, self.out, name, issued)
        patrol.write(result, json.dumps({"snapshot": issued, "status": "success"}))
        patrol.write(self.source, "def read(): return 2\n")
        current, _ = patrol.assignment(self.root, self.rows[0], self.bank)
        with redirect_stdout(StringIO()) as report:
            patrol.assign(self.root, self.out)
        for part in (name, issued, current, "--check"):
            self.assertIn(part, report.getvalue())
        self.assertEqual(original, path.read_bytes())
        self.assertNotEqual(other_original, other.read_bytes())
        for close in (None, issued):
            with self.assertRaisesRegex(ValueError, "Stale"):
                patrol.assign(self.root, self.out, name, close)
        changed = self.bank + []
        changed[1] = changed[1] | {"ask": "New question?"}
        patrol.write(self.root / patrol.BANK, json.dumps({"questions": changed}))
        stale, _ = patrol.assignment(self.root, self.rows[0], changed)
        with redirect_stdout(StringIO()) as report:
            patrol.assign(self.root, self.out)
        self.assertIn("--reissue work.job0", report.getvalue())
        self.assertEqual(original, path.read_bytes())
        with self.assertRaisesRegex(ValueError, "Stale definition"):
            patrol.assign(self.root, self.out, name, stale)
        patrol.write(self.root / patrol.BANK, json.dumps({"questions": self.bank}))
        patrol.assign(self.root, self.out, name, current)
        event = json.loads(patrol.read(self.out / "lifecycle.jsonl"))
        self.assertEqual((event["issued"], event["snapshot"]), (issued, current))
        self.assertEqual(event["receipts"], [json.loads(patrol.read(p)) for p in (preflight, result)])
        patrol.assign(self.root, self.out)
        self.assertFalse(path.exists())
        self.bank[1]["ask"] = "Changed?"
        patrol.write(self.root / patrol.BANK, json.dumps({"questions": self.bank}))
        patrol.assign(self.root, self.out)
        self.assertIn("Changed?", patrol.read(path))
        self.assertIn(issued, patrol.read(self.out / "lifecycle.jsonl"))
        self.assertTrue(preflight.exists() and result.exists())

    def test_instruction_tampering_and_reissue(self):
        self.define(2)
        patrol.assign(self.root, self.out)
        name = "work.job0"
        path = self.folder / (name + ".md")
        original = patrol.read(path)
        issued = patrol.issued_snapshot(path)
        preflight = path.with_suffix(".preflight.json")
        result = path.with_suffix(".result.json")
        patrol.write(preflight, json.dumps({"snapshot": issued}))
        patrol.write(result, json.dumps({"snapshot": issued, "status": "success"}))
        for text in ("Demo only", "## Process", "Unit test", "Which inputs?"):
            altered = original.replace(text, "Altered")
            patrol.write(path, altered)
            patrol.assign(self.root, self.out)
            self.assertEqual(patrol.read(path), altered)
            with self.assertRaisesRegex(ValueError, "--reissue"):
                patrol.assign(self.root, self.out, name, issued)
        self.assertFalse((self.out / "lifecycle.jsonl").exists())
        other = self.folder / "work.job1.md"
        other.unlink()
        patrol.assign(self.root, self.out, reissue=name)
        self.assertEqual(patrol.read(path), original)
        self.assertFalse(other.exists())
        for p in (preflight, result):
            self.assertFalse(p.exists())
            archived, = self.folder.glob("*/" + p.name)
            self.assertEqual(json.loads(patrol.read(archived))["snapshot"], issued)
        patrol.write(preflight, json.dumps({"snapshot": issued}))
        self.bank[1]["ask"] = "Changed?"
        patrol.write(self.root / patrol.BANK, json.dumps({"questions": self.bank}))
        patrol.assign(self.root, self.out, reissue=name)
        self.assertIn("Changed?", patrol.read(path))
        self.assertFalse(other.exists())
        self.assertNotEqual(issued, patrol.issued_snapshot(path))

    def test_dispatched_retirement_and_unmatched_preflight(self):
        self.define()
        patrol.assign(self.root, self.out)
        path = self.folder / "work.job0.md"
        preflight = path.with_suffix(".preflight.json")
        patrol.write(preflight, json.dumps({"snapshot": "old"}))
        self.rows[0]["purpose"] = "Changed"
        patrol.write(self.config, json.dumps(self.rows))
        patrol.assign(self.root, self.out)
        self.assertIn("Changed", patrol.read(path))
        patrol.write(preflight, json.dumps({"snapshot": patrol.issued_snapshot(path)}))
        self.rows[0]["purpose"] = "Revised"
        patrol.write(self.config, json.dumps(self.rows))
        patrol.assign(self.root, self.out)
        self.assertIn("Changed", patrol.read(path))
        self.change(path.stem)
        log = self.out / "lifecycle.jsonl"
        before = log.read_bytes()
        for target in (path.stem, "work.unknown"):
            with self.assertRaisesRegex(ValueError, "Unknown or retired"):
                patrol.assign(self.root, self.out, reissue=target)
        self.assertFalse(path.exists())
        self.assertTrue(preflight.exists())
        self.assertEqual(before, log.read_bytes())

    def test_bad_batch_preserves_existing_files(self):
        self.define(2)
        patrol.assign(self.root, self.out)
        first = self.folder / "work.job0.md"
        original = first.read_bytes()
        self.rows[0]["purpose"] = "Changed"
        for bad in (dict(id="work.job0"), dict(id="work.???"), dict(inputs=["../outside"]),
                    dict(inputs=["missing.py"]), dict(inputs=[str(self.source)]), dict(questions=["Q.old"]),
                    dict(questions=["unknown"]), dict(inputs=[]), dict(scope=""), dict(unknown="bad")):
            with self.subTest(bad=bad):
                patrol.write(self.config, json.dumps([self.rows[0], self.rows[1] | bad]))
                with self.assertRaises(ValueError):
                    patrol.assign(self.root, self.out)
                self.assertEqual(first.read_bytes(), original)
        for target, reason in [("work.unknown", "test"), ("work", " ")]:
            with self.assertRaises(ValueError):
                patrol.transition(self.root, self.out, target, True, reason)
        self.assertFalse((self.out / "lifecycle.jsonl").exists())


if __name__ == "__main__":
    unittest.main()
