"""Exercise browser benchmark admission, recovery and delivery checks offline."""
from base64 import b64encode
from contextlib import redirect_stdout
from hashlib import sha256
import io
import json
from pathlib import Path
from types import SimpleNamespace
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from ai_new.modules.agent_test import main
from ai_new.modules.agent_test.private import _benchmark


def slides_package(count, *, damage=None):
    """A minimal slide graph with an extra unreferenced slide part."""
    c = "http://schemas.openxmlformats.org/package/2006/content-types"
    r = "http://schemas.openxmlformats.org/package/2006/relationships"
    p = "http://schemas.openxmlformats.org/presentationml/2006/main"
    o = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    mime = "application/vnd.openxmlformats-officedocument.presentationml."
    types = [f'<Override PartName="/ppt/presentation.xml" ContentType="{mime}presentation.main+xml"/>']
    links, ids = [], []
    data = io.BytesIO()
    with ZipFile(data, "w") as archive:
        archive.writestr("_rels/.rels", f'<Relationships xmlns="{r}"><Relationship Id="doc" '
                         f'Type="{o}/officeDocument" Target="ppt/presentation.xml"/></Relationships>')
        for i in range(count + 1):
            name = f"slides/slide{i+1}.xml"
            types.append(f'<Override PartName="/ppt/{name}" ContentType="{mime}slide+xml"/>')
            body = f'<sld xmlns="{p}"><cSld><spTree/></cSld></sld>'
            if i or damage != "missing":
                archive.writestr("ppt/" + name, "<broken" if not i and damage == "xml" else body)
            if i == count:
                continue
            ids.append(f'<sldId id="{i+256}" r:id="r{i}"/>')
            if not i and damage == "link":
                continue
            target = "slides/slide1.xml" if damage == "duplicate" else name
            links.append(f'<Relationship Id="r{i}" Type="{o}/slide" Target="{target}"/>')
        archive.writestr("[Content_Types].xml", f'<Types xmlns="{c}">{"".join(types)}</Types>')
        archive.writestr("ppt/presentation.xml", f'<presentation xmlns="{p}" xmlns:r="{o}">'
                         f'<sldIdLst>{"".join(ids)}</sldIdLst></presentation>')
        archive.writestr("ppt/_rels/presentation.xml.rels",
                         f'<Relationships xmlns="{r}">{"".join(links)}</Relationships>')
    return data.getvalue()


def deck_capture(raw, delivery=1):
    digest = sha256(raw).hexdigest()
    return dict(path="deck.pptx", name="deck.pptx", delivery=delivery, preview="Unsupported",
                size=len(raw), revision=digest, sha256=digest, base64=b64encode(raw).decode())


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

    def returned(self, run, row, ticket, key, **values):
        row.update(status="returned", ticket_id=ticket, request_id=key, submitted_at=_benchmark.now(),
                   acknowledged_at=_benchmark.now(), observed_at=_benchmark.now(), phase="Ready",
                   reply="Original reply", partials=[], files=[])
        row.update(values)
        row["receipt"] = _benchmark.receipt(run, row)
        row["capture_sha256"] = _benchmark.capture_digest(row)

    def test_explicit_benchmark_rejects_incomplete_or_mixed_commands(self):
        options = ["--benchmark", "cases.json", "--base-url", "https://example.org",
                   "--project", "demo", "--profile", "pc", "--results", "run.json"]
        with patch.object(_benchmark, "main", return_value=0) as run, redirect_stdout(io.StringIO()):
            for index in range(0, len(options), 2):
                self.assertEqual(main(options[:index] + options[index + 2:]), 2)
            for option in ("--only", "--case", "--inspect-demand"):
                self.assertEqual(main(options + [option, "ticket-run"]), 2)
            for opt in ("browser", "smoke"):
                self.assertEqual(main(options + ["--" + opt], extra={opt: None}), 2)
            self.assertEqual(main(["--allow-self-signed"]), 2)
            self.assertEqual(main(["--budget-cny", "1"]), 2)
            for amount in ("nan", "inf", "0", "-1"):
                self.assertEqual(main(options + ["--budget-cny", amount]), 2)
            run.assert_not_called()
            self.assertEqual(main(options), 0)
            self.assertIsNone(run.call_args.args[0].budget_cny)
            self.assertEqual(main(options + ["--budget-cny", "0.5"]), 0)
            self.assertEqual(run.call_args.args[0].budget_cny, 0.5)
            self.assertFalse(run.call_args.args[0].allow_self_signed)
            self.assertEqual(main(options + ["--allow-self-signed"]), 0)
            self.assertTrue(run.call_args.args[0].allow_self_signed)

    def test_budget_binds_acknowledgement_and_stops_on_pause(self):
        import asyncio
        from unittest.mock import AsyncMock, MagicMock

        self.args.budget_cny = 1.0
        cases, run = self.prepare()
        row = run["cases"][0]
        row.update(status="submitted", ticket_id="T-20261201-0001", request_id="first",
                   submitted_at=_benchmark.now(), acknowledged_at=_benchmark.now())
        row["receipt"] = _benchmark.receipt(run, row)
        page = MagicMock()
        page.locator.return_value.first.wait_for = AsyncMock()
        page.locator.return_value.count = AsyncMock(return_value=0)
        page.locator.return_value.get_attribute = AsyncMock(return_value="Paused")
        page.locator.return_value.inner_text = AsyncMock(return_value="Cost limit reached")
        with patch.object(_benchmark, "conversation", AsyncMock()):
            asyncio.run(_benchmark.collect(page, run, row, [row]))
        self.assertEqual((row["status"], row["phase"], row["pause_reason"]),
                         ("stopped", "Paused", "Cost limit reached"))
        page.locator.return_value.click.assert_not_called()
        self.assertEqual(_benchmark.report(self.args, cases, run), 1)
        self.assertEqual(self.prepare()[1]["cases"][0], row)
        for amount in (None, 2.0):
            self.args.budget_cny = amount
            with self.assertRaisesRegex(ValueError, "budget"):
                self.prepare()
        run["budget_cny"] = self.args.budget_cny
        _benchmark.save(self.args.results, run)
        with self.assertRaisesRegex(ValueError, "acknowledgement"):
            self.prepare()

    def test_benchmark_checks_every_prompt_before_admission(self):
        source = Path(__file__).resolve().parents[4] / "requirements/benchmark.json"
        self.cases = json.loads(source.read_bytes())
        cases, run = self.prepare()
        follow = cases[0]["followups"][0]
        self.assertEqual(run["cases"][0]["followups"][0]["status"], "pending")
        self.assertEqual(sha256(follow["prompt"].encode()).hexdigest(), follow["sha256"])
        with patch.object(_benchmark, "execute") as execute, redirect_stdout(io.StringIO()):
            for field in (dict(prompt="Changed"), dict(answers=[]), dict(before_done=["means.manual"]),
                          dict(ticket_id="T-20261201-0001"), dict(followups=[]), dict(interrupt=True),
                          dict(expect={"files": [{"path": "../outside"}]}), dict(expect={"reply_contains": [""]})):
                with self.subTest(field=field), patch.dict(follow, field):
                    self.args.benchmark.write_text(json.dumps(cases), encoding="utf8")
                    self.assertEqual(_benchmark.main(self.args), 1)
            execute.assert_not_called()
        with patch.dict(self.cases[-1], self.cases[0]), self.assertRaisesRegex(ValueError, "marker"):
            self.prepare()
        self.args.base_url = "https://name@example.org"
        with self.assertRaises(ValueError):
            self.prepare()
        self.assertFalse(self.args.results.exists())

    def test_benchmark_resumption_never_repeats_an_uncertain_admission(self):
        cases, saved = self.prepare()
        first, second = saved["cases"]
        self.returned(saved, first, "T-20261201-0001", "first")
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

    def test_followups_require_ordered_acknowledgements_on_one_ticket(self):
        first, other = self.cases
        first["followups"] = [other]
        _, run = self.prepare()
        row = run["cases"][0]
        follow = row["followups"][0]
        self.returned(run, row, "T-20261201-0001", "one")
        follow.update(status="submitted", ticket_id=row["ticket_id"], request_id="two", previous=row["receipt"],
                      submitted_at=_benchmark.now(), acknowledged_at=_benchmark.now())
        follow["receipt"] = _benchmark.receipt(run, follow)
        _benchmark.save(self.args.results, run)
        self.assertEqual(self.prepare()[1], run)
        for fields in (dict(ticket_id="T-20261201-0002"), dict(previous="another"),
                       dict(status="submitting"), dict(request_id=row["request_id"])):
            with self.subTest(fields=fields), patch.dict(follow, fields), self.assertRaises(ValueError):
                follow["receipt"] = _benchmark.receipt(run, follow)
                _benchmark.save(self.args.results, run)
                self.prepare()
        with patch.dict(row, status="stopped"), self.assertRaises(ValueError):
            _benchmark.save(self.args.results, run)
            self.prepare()

    def test_validate_all_captures_before_resuming_any_ticket(self):
        self.cases[0]["followups"] = [self.cases[1]]
        _, run = self.prepare()
        first, follow = _benchmark.turns(run["cases"][0])
        file = dict(delivery=1, path="report.txt", name="report.txt", revision="a"*64, size=2,
                    sha256=sha256(b"OK").hexdigest(), text="OK", preview="Ready")
        self.returned(run, first, "T-20261201-0001", "one", partials=["Child"], files=[file])
        self.returned(run, follow, first["ticket_id"], "two", previous=first["receipt"])
        _benchmark.save(self.args.results, run)
        self.assertEqual(self.prepare()[1], run)
        corruptions = [
            (follow, dict(files=first["files"])),
            (follow, dict(files=first["files"], partials=first["partials"], capture_sha256=first["capture_sha256"])),
            (first, dict(reply="Edited")), (first, dict(partials=["Other"])), (first, dict(files=[])),
            (first, dict(capture_sha256=None)), (first, dict(files=[file, file])),
            (first, dict(files=[{k: v for k, v in file.items() if k != "revision"}])),
            (first, dict(files=[{k: v for k, v in file.items() if k != "delivery"}])),
            (file, dict(revision="b"*64)), (file, dict(delivery=2)), (file, dict(delivery=3)),
            (file, dict(path="other.txt")), (file, dict(name="other.txt")), (file, dict(text="NO")),
            (file, dict(size=3)), (file, dict(preview="Changed")), (file, dict(base64="T0s=")),
        ]
        with patch.object(_benchmark, "execute") as launch, redirect_stdout(io.StringIO()):
            for target, change in corruptions:
                with self.subTest(change=change), patch.dict(target, change):
                    _benchmark.save(self.args.results, run)
                    with self.assertRaises(ValueError):
                        self.prepare()
                    self.assertEqual(_benchmark.main(self.args), 1)
            launch.assert_not_called()

    def test_pptx_checks_inspect_the_same_download_and_count_only_linked_slides(self):
        self.cases[0]["expect"] = dict(files=[dict(path="deck.pptx", pptx=dict(slides=4))])
        self.cases[1]["expect"] = dict(files=[dict(path="deck.pptx", pptx=dict(min_slides=20))])
        _, run = self.prepare()
        first, second = run["cases"]
        fake = deck_capture(b'{"slides":4}')
        fake["text"] = '{"slides":4}'
        del fake["base64"]
        self.returned(run, first, "T-20261201-0001", "one", files=[fake])
        self.returned(run, second, "T-20261201-0002", "two", files=[deck_capture(slides_package(0))])
        _benchmark.save(self.args.results, run)
        with patch.object(_benchmark, "execute") as browser, redirect_stdout(io.StringIO()):
            self.assertEqual(_benchmark.main(self.args), 3)
            results = json.loads(self.args.results.read_bytes())
            self.assertEqual(results["summary"]["mismatches"], 2)
            a, b = [case["observations"]["files"][0]["pptx"][0] for case in results["cases"]]
            self.assertEqual(a, dict(revision=fake["revision"], delivery=1, matched=False, error="invalid_pptx"))
            self.assertEqual(b["slides"], 0)
            self.assertFalse(b["matched"])
            browser.assert_not_called()
        for row, count, status in ((first, 4, "matched"), (first, 5, "mismatch"), (second, 19, "mismatch"),
                                   (second, 20, "matched"), (second, 21, "matched")):
            with self.subTest(count=count):
                row["files"] = [deck_capture(slides_package(count))]
                row["capture_sha256"] = _benchmark.capture_digest(row)
                result = _benchmark.compare(row, [])
                self.assertEqual(result["status"], status)
                self.assertEqual(result["files"][0]["pptx"][0]["slides"], count)
        short = deck_capture(slides_package(2))
        first["partials"] = ["Draft"]
        first["files"] = [short, deck_capture(slides_package(4), delivery=2)]
        first["capture_sha256"] = _benchmark.capture_digest(first)
        self.assertEqual(_benchmark.compare(first, [])["status"], "matched")
        first["expect"]["files"][0]["sha256"] = short["sha256"]
        self.assertEqual(_benchmark.compare(first, [])["status"], "mismatch")

    def test_pptx_requires_explicit_criteria_and_intact_package_links(self):
        self.cases[0]["expect"] = dict(files=[dict(path="deck.pptx")])
        run = self.prepare()[1]
        row = run["cases"][0]
        self.returned(run, row, "T-20261201-0001", "one", files=[deck_capture(b"text")])
        observed = _benchmark.compare(row, [])
        self.assertEqual(observed["status"], "matched")
        self.assertNotIn("pptx", observed["files"][0])
        row["expect"]["files"][0]["pptx"] = {}
        for damage in ("xml", "missing", "link", "duplicate"):
            with self.subTest(damage=damage):
                row["files"] = [deck_capture(slides_package(2, damage=damage))]
                row["capture_sha256"] = _benchmark.capture_digest(row)
                result = _benchmark.compare(row, [])
                self.assertEqual(result["status"], "mismatch")
                self.assertEqual(result["files"][0]["pptx"][0]["error"], "invalid_pptx")
        for bad in (False, None, [], dict(slides=0), dict(slides=True), dict(slides="4"), dict(min_slides=-1),
                    dict(min_slides=1.5), dict(pages=1), dict(slides=4, min_slides=1)):
            with self.subTest(criteria=bad), self.assertRaisesRegex(ValueError, "pptx"):
                self.cases[0]["expect"]["files"][0]["pptx"] = bad
                self.prepare()

    def test_report_separates_observed_delivery_from_human_review(self):
        raw = "Another question.".encode()
        self.cases[0].update(marker="Heading", expect=dict(
            reply_contains=["Heading"], files=[dict(path="claim.txt", contains=["Heading"])]))
        self.cases[1].update(marker="Another question.", expect=dict(files=[
            dict(path="folder/item.txt", sha256=sha256(raw).hexdigest(), contains=["question"])]))
        _, run = self.prepare()
        first, second = run["cases"]
        binary = dict(path="other.bin", name="other.bin", size=len(raw)+1, revision="a"*64, delivery=1,
                      preview="Binary", sha256=sha256(b"\xff"+raw).hexdigest(), base64=b64encode(b"\xff"+raw).decode())
        text = dict(path="folder/item.txt", name="item.txt", text=raw.decode(), size=len(raw), revision="b"*64,
                    delivery=1, preview="Text", sha256=sha256(raw).hexdigest())
        self.returned(run, first, "T-20261201-0001", "one", reply="Claim only", partials=["Heading"], files=[binary])
        self.returned(run, second, "T-20261201-0002", "two", files=[text])
        _benchmark.save(self.args.results, run)
        with patch.object(_benchmark, "execute") as browser, redirect_stdout(io.StringIO()):
            self.assertEqual(_benchmark.main(self.args), 3)
            observed = json.loads(self.args.results.read_bytes())
            bad, good = (row["observations"] for row in observed["cases"])
            self.assertEqual(bad["missing_reply"], ["Heading"])
            self.assertFalse(bad["files"][0]["filename_matched"])
            self.assertEqual(bad["foreign_markers"], [dict(marker="Another question.", source="file 1 bytes")])
            self.assertEqual(good["status"], "matched")
            self.assertEqual(observed["summary"]["human_review"], "required")
            self.assertIn("Claim only", Path(str(self.args.results) + ".md").read_text(encoding="utf8"))
            self.assertEqual(_benchmark.main(self.args), 3)
            browser.assert_not_called()
        with patch.dict(text, base64=b64encode(raw).decode()):
            del text["text"]
            self.assertEqual(_benchmark.compare(second, [])["status"], "matched")
        for change in (dict(name="other.txt"), dict(path="another/item.txt"),
                       dict(text="Changed", size=7, sha256=_benchmark.digest("Changed"))):
            with self.subTest(change=change), patch.dict(second), patch.dict(text, change):
                second["capture_sha256"] = _benchmark.capture_digest(second)
                self.assertEqual(_benchmark.compare(second, [])["status"], "mismatch")
        del second["expect"]
        self.assertEqual(_benchmark.compare(second, ["Heading"])["status"], "unchecked")
