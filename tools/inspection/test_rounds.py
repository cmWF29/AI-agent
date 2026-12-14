import json
import tempfile
import unittest
from pathlib import Path

import yaml

if __package__:
    from . import patrol, rounds
else:
    import patrol
    import rounds


class Rounds(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.out = self.root / "tools/inspection"
        for path in (patrol.BANK, patrol.DESIGN, rounds.BANK):
            patrol.write(self.root / path, patrol.read(patrol.ROOT / path))
        self.data = dict(scope="fixture", coverage={"pages": 1}, gaps=["unknown state"],
                         targets=[dict(id=key, evidence={"position": i}) for i, key in enumerate(["one", "two"])])

    def export(self, group="buttons"):
        return rounds.packet(self.root, self.out, group, self.data)

    def replies(self, folder, ids, rows):
        return [dict(id=r["id"], status="gap", snapshot=folder.name, answers=dict.fromkeys(ids, "unknown"),
                     evidence=[(folder / "findings.jsonl").relative_to(self.root).as_posix() + f":{i}"])
                for i, r in enumerate(rows, 1) if r["dispatch"]]

    def test_complete_replies_with_gaps(self):
        job = self.export()
        path = job[0] / "replies.jsonl"
        replies = self.replies(*job)
        for bad in (replies[:1], replies + replies, [replies[0], dict(replies[1], answers={})],
                    [dict(replies[0], evidence=replies[1]["evidence"])], [dict(replies[0], snapshot="old")]):
            patrol.write(path, "\n".join(map(json.dumps, bad)))
            with self.assertRaises(ValueError):
                rounds.reconcile(self.root, *job)
        patrol.write(path, "\n".join(map(json.dumps, replies)))
        self.assertEqual(rounds.reconcile(self.root, *job), {"gap": 2})

    def test_batch_resume_and_replacement(self):
        self.data["gaps"] = []
        def run(verify=False):
            return rounds.batches(self.root, self.out, "business", self.data, 1, verify)
        jobs = run()["batches"]
        paths = [self.root / Path(t["assignment"]).parent for t in jobs]
        qids = [q["id"] for q in rounds.questions(self.root, "business")]
        for i, path in enumerate(paths):
            row = json.loads(patrol.read(path / "findings.jsonl"))
            answer, = self.replies(path, qids, [row])
            if i == 0:
                answer["status"] = "observed"
            patrol.write(path / "replies.jsonl", json.dumps(answer))
            if i == 0:
                with self.assertRaises(ValueError):
                    run(True)
                file, = self.out.glob("runs/business/*/verification.json")
                partial = json.loads(patrol.read(file))
                self.assertEqual((partial["verified_replies"], partial["incomplete"]), (1, 1))
        self.assertEqual(run(True)["outcomes"], {"observed": 1, "gap": 1})
        self.data["targets"].reverse()
        self.assertEqual(run(True)["verified_replies"], 2)
        self.data["targets"][0]["id"] = "three"
        self.assertEqual([r["state"] for r in run()["batches"]], ["verify", "dispatch"])
        with self.assertRaises(ValueError):
            run(True)
        self.data["targets"][0]["id"] = "one"
        with self.assertRaisesRegex(ValueError, "Repeated"):
            run()

    def test_rule_without_evidence(self):
        consumer = self.root / rounds.quality_packets.quality.DEMANDS / "one.yaml"
        text = "answers:\n  a: {verified_by: 'quote:one.py::private fragment'}\n"
        patrol.write(consumer, text)
        refs, gaps = rounds.consumers(self.root)
        self.assertFalse(gaps)
        self.assertEqual(list(refs), ["one.py"])
        self.assertNotIn("private fragment", str(refs))
        patrol.write(consumer, text + "id: one\n")
        self.assertNotEqual(refs, rounds.consumers(self.root)[0])
        patrol.write(consumer, "answers: [")
        self.assertTrue(rounds.consumers(self.root)[1])
        self.data["targets"][0]["evidence"] = dict(file="one.py", sha256="0" * 64)
        self.data["targets"][1]["evidence"] = dict(file="two.py", sha256="bad")
        job = self.export("dynamic")
        first, second = job[2]
        self.assertEqual(first["machine_answers"]["P.source"]["target"], "one")
        self.assertNotIn("machine_answers", second)
        answers = self.replies(*job)
        answers[0]["machine_answers"] = {}
        patrol.write(job[0] / "replies.jsonl", "\n".join(map(json.dumps, answers)))
        with self.assertRaises(ValueError):
            rounds.reconcile(self.root, *job)
        self.data["targets"][1]["machine_answers"] = first["machine_answers"]
        with self.assertRaises(ValueError):
            self.export("dynamic")

    def test_retire_one_or_group(self):
        job = self.export()
        key = job[2][0]["work"]
        patrol.transition(self.root, self.out, key, True, "withdraw")
        self.assertEqual([r["dispatch"] for r in self.export()[2]], [False, True])
        patrol.transition(self.root, self.out, "work", True, "stop")
        self.assertFalse((self.export()[0] / "inspect.md").exists())
        patrol.transition(self.root, self.out, "work", False, "restart")
        self.assertEqual([r["dispatch"] for r in self.export()[2]], [False, True])
        patrol.transition(self.root, self.out, key, False, "restore")
        self.assertEqual(job, self.export())

    def test_quality_retirement_matches_export(self):
        self.data["targets"][0]["id"] = "test:spec.py::case"
        work = rounds.quality_packets.work_id("test:spec.py::case")
        patrol.append_event(self.out, "retire", work, reason="retired")
        self.assertEqual(self.export("quality")[2][0]["withdrawn"], "retired")

    def test_versions_and_tampering(self):
        folder, ids, _ = self.export()
        patrol.write(folder / "inspect.md", "altered instructions")
        with self.assertRaises(ValueError):
            self.export()
        self.data["targets"][0]["evidence"]["position"] = 99
        new = self.export()[0]
        self.assertNotEqual(folder, new)
        source = self.root / rounds.BANK
        bank = yaml.safe_load(patrol.read(source))
        for q in bank["questions"]:
            if q["id"] == ids[0]:
                q["status"] = "retired"
        patrol.write(source, yaml.safe_dump(bank))
        latest, questions, _ = self.export()
        self.assertNotEqual(new, latest)
        self.assertNotIn(ids[0], questions)

    def test_english_design_prompts_and_conditional_questions(self):
        path = self.root / patrol.DESIGN
        design = yaml.safe_load(patrol.read(path))
        keys = {q["id"] for q in patrol.pairing.load_bank(self.root)}
        self.assertTrue(keys <= design["catalog"].keys())
        for question in design["interview"].values():
            self.assertTrue(set(question.get("sources", ())) <= design["catalog"].keys())
            if "when" in question:
                parent, value = question["when"]
                self.assertIs(type(value), bool)
                self.assertEqual(design["interview"][parent]["kind"], "bool")
                self.assertEqual(design["interview"][parent]["scope"], question["scope"])
        folder, questions, _ = self.export()
        self.assertIn("P.alignment", questions)
        body = patrol.read(folder / "inspect.md")
        self.assertNotRegex(body, r"[\u4e00-\u9fff]")
        prompt = design["catalog"]["Q.ui.geom.pos"]
        self.assertIn(prompt["ask"], body)
        prompt["ask"] = "Which edge is the reference?"
        patrol.write(path, yaml.safe_dump(design))
        updated = self.export()[0]
        self.assertNotEqual(folder, updated)
        self.assertIn(prompt["ask"], patrol.read(updated / "inspect.md"))

    def test_missing_evidence_or_duplicate(self):
        self.data["targets"][1]["id"] = "one"
        with self.assertRaises(ValueError):
            self.export()
        self.data["targets"] = [{"id": "one", "evidence": {}}]
        with self.assertRaises(ValueError):
            self.export()
        self.data["targets"] = []
        with self.assertRaises(ValueError):
            self.export()
        with self.assertRaises(ValueError):
            rounds.unique_fields([("status", "gap"), ("status", "observed")])


if __name__ == "__main__":
    unittest.main()
