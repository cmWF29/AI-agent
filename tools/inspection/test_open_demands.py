"""From the repository root run py -3.13 -B -m unittest tools.inspection.test_open_demands."""
import base64
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from tools.inspection.open_demands import collect, ledger


class OpenDemands(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.dem = self.root / "demands"
        self.dem.mkdir()
        self.questions = [{"id": "a", "base": True}, {"id": "b", "base": True}]
        self.decision = {"id": "ADR-1", "body": "one", "effective": True}
        self.enterContext(patch.multiple(ledger, ROOT=str(self.root), DEM=str(self.dem)))
        pairing = ledger.qa._pairing()
        self.enterContext(patch.object(ledger.qa, "ROOT", str(self.root)))
        self.enterContext(patch.object(ledger.qa, "_PAIRING", pairing))
        self.enterContext(patch.object(ledger, "load_bank", return_value=self.questions))
        self.enterContext(patch.object(ledger.sv, "load_decisions", return_value=[self.decision]))
        self.source = self.root / "example.txt"
        self.source.write_text("ready", encoding="utf8")
        self.answers = {"a": {"value": "ready", "verified_by": "state:example.txt::ready"},
                        "b": {"na": "excluded", "by": "read only"}}

    def write(self, stem="one", **fields):
        row = {"id": stem, "description": "read only", "answers": self.answers, **fields}
        path = self.dem / (stem + ".yaml")
        path.write_text(yaml.safe_dump(row), encoding="utf8")
        return ledger.qa.load_record(str(path))

    def test_no_targets_disabled_empty_and_invalid_inputs(self):
        self.assertTrue(collect()["gaps"])
        self.write(enabled=False)
        result = collect()
        self.assertEqual(result["disabled"], ["one"])
        self.assertFalse(result["targets"])
        (self.dem / "bad.yaml").write_text("[", encoding="utf8")
        self.assertEqual(collect()["coverage"]["unreadable"], 1)
        self.write("empty", answers={})
        self.assertEqual(collect()["targets"][0]["status"], "unimplemented")
        self.questions.clear()
        self.assertEqual(collect()["targets"][0]["status"], "unverifiable")

    def test_duplicate_identity_and_broken_inheritance(self):
        self.write()
        self.write("two", id="one")
        self.write("three", inherit=["missing"])
        result = collect()
        self.assertEqual({row["id"] for row in result["targets"]}, {"one", "two", "three"})
        self.assertEqual(result["coverage"]["statuses"], {"unverifiable": 3})
        self.questions.append(self.questions[0])
        with self.assertRaises(ValueError):
            collect()

    def test_exclusions_partial_and_bare(self):
        self.questions.extend([{"id": "old", "base": True, "status": "retired"},
                               {"id": "write", "applies_to": ["has_write"]},
                               {"id": "ui", "base": True, "layer": ["frontend"]},
                               {"id": "more", "base": True, "followup_if": "a == done"}])
        self.answers["a"]["gap"] = "case 2"
        self.answers["b"] = {"value": "no proof"}
        self.write()
        row = collect()["targets"][0]
        self.assertEqual(row["questions"]["partial"], ["a"])
        self.assertEqual(row["questions"]["unspecified"], ["b"])
        self.assertEqual(row["evidence"]["answers"]["a"]["gap"], "case 2")
        self.assertEqual(row["evidence"]["excluded"], {"old": "status:retired",
                         "write": "applies:false", "ui": "layer:frontend", "more": "followup:false"})
        self.assertEqual(row["status"], "blocked")

    def signed(self, rec, *, reject=None, expires=200):
        proof = ledger.sv.proof
        scheduler = Ed25519PrivateKey.generate()
        reviewer = Ed25519PrivateKey.generate()

        def public(key):
            return base64.b64encode(key.public_key().public_bytes_raw()).decode()

        def sign(key, payload):
            signature = key.sign(proof.canonical(payload))
            return {"payload": payload, "signature": base64.b64encode(signature).decode()}

        reviews = {}
        for question in self.questions:
            qid = question["id"]
            inputs = proof.binding(rec, question, rec["answers"][qid], self.decision)
            task = dict(id=qid, author="writer", reviewer="reader", role="verify",
                        public_key=public(reviewer), inputs=inputs, issued=1, expires=expires)
            receipt = dict(role="verify", basis=inputs["basis"], at=10, dispatch_sha=proof.digest(task),
                           scenario={"true": "exists", "false": "missing"}, recheck_if="changed",
                           outcome="reject" if qid == reject else "accept",
                           evidence=dict(file="example.txt", line=1, quote="ready",
                                         sha256=hashlib.sha256(self.source.read_bytes()).hexdigest()))
            reviews[qid] = {"dispatch": sign(scheduler, task), "receipt": sign(reviewer, receipt)}
        key, src = self.root / "key", self.root / "reviews.json"
        key.write_text(public(scheduler), encoding="utf8")
        src.write_text(json.dumps({"one": reviews}), encoding="utf8")
        return {"reviews": src, "authority": key}

    @patch("time.time", return_value=100)
    def test_receipts_expiration_and_drift(self, _):
        rec = self.write()
        first = collect()
        self.assertEqual(json.dumps(collect()), json.dumps(first))
        self.assertEqual(first["targets"][0]["questions"]["unconfirmed_exemptions"], ["b"])
        with self.assertRaises(ValueError):
            collect(reviews="no key")
        valid = self.signed(rec)
        result = collect(**valid)
        self.assertEqual(result["records"][0]["status"], "pass")
        self.assertFalse(result["targets"])
        self.write(description="still read only")
        self.assertEqual(collect(**valid)["coverage"]["passed"], 0)
        self.write()
        expired = collect(**self.signed(rec, expires=100))["targets"][0]
        self.assertEqual(expired["questions"]["pending"], ["a"])
        self.assertEqual(expired["questions"]["unconfirmed_exemptions"], ["b"])
        for qid in ("a", "b"):
            row = collect(**self.signed(rec, reject=qid))["targets"][0]
            self.assertEqual(row["questions"]["rejected"], [qid])
            self.assertEqual(row["status"], "contested")
        valid = self.signed(rec)
        self.source.write_text("ready changed", encoding="utf8")
        self.assertEqual(collect(**valid)["targets"][0]["questions"]["rejected"], ["a", "b"])

    @patch("time.time", return_value=100)
    def test_exemptions_alone_do_not_close(self, _):
        self.answers["a"] = dict(self.answers["b"])
        row = collect(**self.signed(self.write()))["targets"][0]
        self.assertEqual(row["questions"]["approved_exemptions"], ["a", "b"])
        self.assertTrue(row["next"])
