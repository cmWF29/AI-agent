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
        for path in (patrol.BANK, rounds.BANK):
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
