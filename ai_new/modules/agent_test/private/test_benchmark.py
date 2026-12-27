"""Check the live browser command's admission boundary without a live service."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
from types import SimpleNamespace
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from ai_new.modules.agent_test import main
from ai_new.modules.agent_test.private import _benchmark


class BenchmarkTest(unittest.TestCase):
    def setUp(self):
        path = Path(self.enterContext(TemporaryDirectory()))
        self.args = SimpleNamespace(benchmark=path / "cases.json", results=path / "results.json",
                                    base_url="https://example.org", project="demo", profile="pc")
        self.cases = [dict(prompt=text, sha256=_benchmark.digest(text), answers=["expected"])
                      for text in ("Heading\nAn exact question Ω.\n", "Another question.")]

    def prepare(self):
        self.args.benchmark.write_text(json.dumps(self.cases), encoding="utf8")
        return _benchmark.prepare(self.args)

    def test_explicit_benchmark_rejects_incomplete_or_mixed_commands(self):
        options = ["--benchmark", "cases.json", "--base-url", "https://example.org",
                   "--project", "demo", "--profile", "pc", "--results", "run.json"]
        with patch.object(_benchmark, "main", return_value=0) as run, redirect_stdout(io.StringIO()):
            for index in range(0, len(options), 2):
                self.assertEqual(main(options[:index] + options[index + 2:]), 2)
            for option in ("--only", "--case", "--inspect-demand"):
                self.assertEqual(main(options + [option, "ticket-run"]), 2)
            self.assertEqual(main(options + ["--browser"], extra={"browser": None}), 2)
            self.assertEqual(main(["--allow-self-signed"]), 2)
            run.assert_not_called()
            self.assertEqual(main(options), 0)
            self.assertFalse(run.call_args.args[0].allow_self_signed)
            self.assertEqual(main(options + ["--allow-self-signed"]), 0)
            self.assertTrue(run.call_args.args[0].allow_self_signed)

    def test_benchmark_checks_every_prompt_before_admission(self):
        cases, run = self.prepare()
        self.assertEqual(cases, self.cases)
        self.assertEqual([item["status"] for item in run["cases"]], ["pending", "pending"])
        for field in (dict(prompt="Different text"), dict(answers=[]), dict(before_done=["means.manual"]),
                      dict(sha256=self.cases[0]["sha256"]), dict(ticket_id="../../other")):
            with self.subTest(field=field), patch.dict(self.cases[-1], field), self.assertRaises(ValueError):
                self.prepare()
        with patch.dict(self.cases[-1], ticket_id="T-20261201-0001"), patch.object(
                _benchmark, "execute") as execute, redirect_stdout(io.StringIO()):
            self.args.benchmark.write_text(json.dumps(self.cases), encoding="utf8")
            self.assertEqual(_benchmark.main(self.args), 1)
            execute.assert_not_called()
        self.args.base_url = "https://name@example.org"
        with self.assertRaises(ValueError):
            self.prepare()
        self.assertFalse(self.args.results.exists())

    def test_benchmark_resumption_never_repeats_an_uncertain_admission(self):
        cases, saved = self.prepare()
        first, second = saved["cases"]
        first.update(status="returned", ticket_id="T-20261201-0001", reply="Original reply",
                     request_id="first", submitted_at=_benchmark.now(), acknowledged_at=_benchmark.now())
        first["receipt"] = _benchmark.receipt(saved, first)
        _, other = self.prepare()
        other["cases"][0] = first
        _benchmark.save(self.args.results, other)
        with self.assertRaisesRegex(ValueError, "no matching acknowledgement"):
            self.prepare()
        self.assertNotEqual(other["batch_id"], saved["batch_id"])
        second.update(status="submitting", request_id="second", submitted_at=_benchmark.now())
        _benchmark.save(self.args.results, saved)
        with self.assertRaisesRegex(ValueError, "unconfirmed"):
            self.prepare()
        second.update(status="submitted", ticket_id=first["ticket_id"], acknowledged_at=_benchmark.now())
        second["receipt"] = _benchmark.receipt(saved, second)
        _benchmark.save(self.args.results, saved)
        with self.assertRaisesRegex(ValueError, "same ticket"):
            self.prepare()
        second["ticket_id"] = "T-20261201-0002"
        second["receipt"] = _benchmark.receipt(saved, second)
        for change in (dict(request_id="different"), dict(ticket_id="T-20261201-0003"), dict(receipt=None),
                       dict(submitted_at=None), dict(acknowledged_at=None), dict(status="pending")):
            with self.subTest(change=change), patch.dict(second, change), self.assertRaises(ValueError):
                _benchmark.save(self.args.results, saved)
                self.prepare()
        _benchmark.save(self.args.results, saved)
        _, resumed = self.prepare()
        self.assertEqual(resumed["batch_id"], saved["batch_id"])
        self.assertEqual(resumed["cases"][0], first)
        self.assertEqual(resumed["cases"][1]["ticket_id"], "T-20261201-0002")
        for field in ("base_url", "project", "profile"):
            with patch.object(self.args, field, "https://other.example.org"), self.assertRaises(ValueError):
                self.prepare()
        self.cases.reverse()
        with self.assertRaises(ValueError):
            self.prepare()
