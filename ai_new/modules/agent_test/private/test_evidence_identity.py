"""证据链内容寻址的回归：行号不是证据，内容才是。

三条硬用例（对应用户定的口径）：
1. 同一 quote 在文件里换位置：证据仍然有效，locate 出的行号变化——行号只是展示，不是身份。
2. quote 改一个字：quote_sha256 不匹配，判红。
3. 只有行号没有 quote：判红，文案说明「行号不是证据」。

另加两条守门用例：`file:line` 形态的锚点判红；行号只准待在 locate_hint / superseded_claim 里。
"""
from __future__ import annotations

import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "scripts"))

import evidence  # noqa: E402

QUOTE = "def handler(ctx, payload):"
BODY = "def handler(ctx, payload):\n    return payload\n"


class QuoteIdentityTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="evidence-test-")
        self.rel = "sample.py"
        self._write(BODY)

    def _write(self, text):
        io.open(os.path.join(self.tmp, self.rel), "w",
                encoding="utf-8", newline="\n").write(text)

    def _item(self, **over):
        item = {"file": self.rel, "quote": QUOTE,
                "quote_sha256": evidence.sha256_text(QUOTE)}
        item.update(over)
        return item

    def test_quote_moves_but_evidence_stays_valid(self):
        first = evidence.check_item(self._item(), self.tmp, require_identity=True)
        line_before = evidence.locate(self.rel, QUOTE, self.tmp)["line"]
        self._write("# 上方插了两行\n\n" + BODY)
        second = evidence.check_item(self._item(), self.tmp, require_identity=True)
        line_after = evidence.locate(self.rel, QUOTE, self.tmp)["line"]
        self.assertEqual((first, second), ([], []))
        self.assertEqual(line_before, 1)
        self.assertEqual(line_after, 3)
        # 行号变了，身份没变
        self.assertEqual(self._item()["quote_sha256"], evidence.sha256_text(QUOTE))

    def test_quote_typo_breaks_hash(self):
        item = self._item(quote=QUOTE[:-1] + "!", quote_sha256=evidence.sha256_text(QUOTE))
        problems = evidence.check_item(item, self.tmp, require_identity=True)
        self.assertTrue(problems)
        self.assertTrue(any("quote_sha256" in p or "逐字" in p for p in problems), problems)

    def test_line_only_is_not_evidence(self):
        problems = evidence.check_item(
            {"file": self.rel, "line": 2}, self.tmp, require_identity=True)
        self.assertTrue(problems)
        self.assertTrue(any("行号不是证据" in p for p in problems), problems)

    def test_legacy_line_anchor_is_rejected(self):
        self.assertTrue(evidence.is_legacy_line_anchor("scripts/gate_demand_qa.py:123"))
        self.assertFalse(evidence.is_legacy_line_anchor("state:a.py::def handler"))


class SymbolIdentityTest(unittest.TestCase):
    """函数搬家不失效，函数体改了就失效——这才是「这段代码变了」的语义。"""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="evidence-sym-")
        self.rel = "mod.py"

    def _write(self, text):
        io.open(os.path.join(self.tmp, self.rel), "w",
                encoding="utf-8", newline="\n").write(text)

    def test_body_hash_survives_move_but_not_edit(self):
        self._write("def f(x):\n    return x + 1\n")
        digest = evidence.body_sha256(self.rel, "f", self.tmp)
        self.assertIsNotNone(digest)
        # 前面插一段无关代码：函数搬家，体没变
        self._write("CONST = 1\n\n\ndef f(x):\n    return x + 1\n")
        self.assertEqual(digest, evidence.body_sha256(self.rel, "f", self.tmp))
        # 体里改一个常量：身份失效
        self._write("CONST = 1\n\n\ndef f(x):\n    return x + 2\n")
        self.assertNotEqual(digest, evidence.body_sha256(self.rel, "f", self.tmp))

    def test_symbol_evidence_passes_without_quote(self):
        self._write("def f(x):\n    return x\n")
        item = {"file": self.rel, "symbol": "f",
                "body_sha256": evidence.body_sha256(self.rel, "f", self.tmp)}
        self.assertEqual(evidence.check_item(item, self.tmp, require_identity=True), [])


class LineKeyAuditTest(unittest.TestCase):
    def test_line_outside_historian_fields_is_red(self):
        doc = {"drift": [{"kind": "missing", "file": "a.py", "line": 7}]}
        problems = evidence.audit_line_keys(doc)
        self.assertTrue(any("行号不是证据" in p for p in problems), problems)

    def test_line_inside_locate_hint_is_allowed(self):
        doc = {"drift": [{"kind": "missing", "file": "a.py",
                          "quote": "x = 1",
                          "locate_hint": {"line": 7, "note": "历史快照，不参与判定"}}]}
        self.assertEqual(evidence.audit_line_keys(doc), [])


class QuoteAnchorTest(unittest.TestCase):
    def test_quote_anchor_resolves_by_verbatim_snippet(self):
        tmp = tempfile.mkdtemp(prefix="evidence-anchor-")
        io.open(os.path.join(tmp, "a.py"), "w", encoding="utf-8", newline="\n").write(
            "x = 1\ny = value + 2  # 第二行\n")
        snippet = "y = value + 2  # 第二行"
        ev = [{"file": "a.py", "quote": snippet,
               "quote_sha256": evidence.sha256_text(snippet)}]
        err = evidence.resolve_quote_anchor("quote:a.py::" + snippet, ev, tmp)
        self.assertIsNone(err)
        bad = evidence.resolve_quote_anchor("quote:a.py::y = value + 3  # 第二行", ev, tmp)
        self.assertIsNotNone(bad)

    def test_quote_anchor_by_hash(self):
        tmp = tempfile.mkdtemp(prefix="evidence-anchor-")
        io.open(os.path.join(tmp, "a.py"), "w", encoding="utf-8", newline="\n").write(
            "x = 1\n")
        digest = evidence.sha256_text("x = 1")
        ev = [{"file": "a.py", "quote": "x = 1", "quote_sha256": digest}]
        self.assertIsNone(
            evidence.resolve_quote_anchor("quote:a.py::sha256:" + digest, ev, tmp))


class ReportLocateTest(unittest.TestCase):
    """报告里的 file:行 是现算的：同一份 verify 重跑两次，行号可不同、hash 必一致。"""

    def test_report_recomputes_line_and_keeps_hash(self):
        tmp = tempfile.mkdtemp(prefix="evidence-report-")
        io.open(os.path.join(tmp, "a.py"), "w", encoding="utf-8", newline="\n").write(
            "# pad\n\nx = 1\n")
        vpath = os.path.join(tmp, "t.verify.json")
        doc = {"drift": [{"kind": "missing", "file": "a.py", "quote": "x = 1",
                          "quote_sha256": evidence.sha256_text("x = 1")}]}
        io.open(vpath, "w", encoding="utf-8", newline="\n").write(
            json.dumps(doc, ensure_ascii=False))
        first = evidence.report_file(vpath, tmp)
        io.open(os.path.join(tmp, "a.py"), "w", encoding="utf-8", newline="\n").write(
            "# pad\n# pad2\n\nx = 1\n")
        second = evidence.report_file(vpath, tmp)
        self.assertIn("| 3 |", first)
        self.assertIn("| 4 |", second)
        self.assertIn(doc["drift"][0]["quote_sha256"][:12], first)
        self.assertIn(doc["drift"][0]["quote_sha256"][:12], second)


if __name__ == "__main__":
    unittest.main()
