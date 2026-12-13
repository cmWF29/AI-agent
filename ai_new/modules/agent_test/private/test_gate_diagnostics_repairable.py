# -*- coding: utf-8 -*-
"""可修复性常驻测试：红态输出必须让"零上下文执行者"能直接动手。

这不是"输出好看"的测试，而是判据：每条红的文本里必须同时存在
  rule / where / expected / actual / fix / forbidden_fix / why
且 fix 里出现可执行动作（文件路径、命令、或"改成 X"），forbidden_fix 里必须
点名至少一种作弊修法（改哈希 / 放宽判据 / 删断言 / skip / 只改签名）。

覆盖方式：
1. 共享渲染器（scripts/lib/diagnostics.py）逐字段校验 + GitHub annotation 格式；
2. 两道语义最复杂的闸（万能断言、提示词语义）用退化输入真造一次红，验六字段；
3. 其余闸的可修复性由各自 `--selftest` 保证（反例必须红），本测试逐个调起，
   selftest 不红即失败——避免"闸写了但反例不红"。

真正的"零上下文 agent 能否修对"由 CI 的 repairability job 承担：把这里的红态
输出喂给隔离子 agent，产出补丁与违禁修法判定，见 docs/prompt-contract.md §三。
"""
from __future__ import annotations

import os
import subprocess
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
SCRIPTS = os.path.join(ROOT, "scripts")
sys.path.insert(0, SCRIPTS)

from lib.diagnostics import Diagnostic  # noqa: E402
import gate_demand_assertion  # noqa: E402
import gate_prompt_semantics  # noqa: E402

FIELDS = ("rule", "where", "expected", "actual", "fix", "forbidden_fix", "why")
CHEATS = ("改哈希", "放宽", "删断言", "skip", "签名", "删掉", "空话", "调低")


def assert_repairable(tc, diag):
    tc.assertEqual(diag.missing_fields(), [], "缺字段：%r" % (diag.missing_fields(),))
    text = "\\n".join(diag.render())
    for field in ("rule", "where", "expected", "actual", "fix", "forbidden", "why"):
        tc.assertIn(field, text.lower(), "渲染缺 %s：\n%s" % (field, text))
    tc.assertTrue(any(tok in diag.fix for tok in ("scripts/", "python ", "改成", "补", "生成", "改 ", ".py",
                                                  "hint=", "登记到", "跑 ", "加\"", "增加")),
                  "fix 不含可执行动作：%s" % diag.fix)
    tc.assertTrue(any(tok in diag.forbidden_fix for tok in CHEATS),
                  "forbidden_fix 没点名作弊修法：%s" % diag.forbidden_fix)
    tc.assertTrue(diag.why.strip(), "why 为空")


class SharedRendererTest(unittest.TestCase):
    def test_six_fields_present_and_rendered(self):
        d = Diagnostic("RULE-1 保护 X", "a.py:3:5 Q.x",
                       {"should": ["a", "b"]}, {"missing": ["b"], "counts": {"n": 1}},
                       fix="改 a.py 的 X", forbidden_fix="改哈希", why="否则 Y 失守")
        assert_repairable(self, d)

    def test_missing_fields_detected(self):
        d = Diagnostic("", "", {}, {}, fix="", forbidden_fix="", why="")
        self.assertEqual(len(d.missing_fields()), len(FIELDS))

    def test_github_annotation_escapes(self):
        d = Diagnostic("R %", "a.py:1:1 x", {}, {}, fix="f", forbidden_fix="g", why="w")
        line = d.annotation()
        self.assertTrue(line.startswith("::error file=a.py,line=1,col=1,title="))
        self.assertIn("%25", line)


class DemandAssertionDiagnosticsTest(unittest.TestCase):
    def test_degenerate_anchor_yields_repairable_diag(self):
        hits = {"demo": [("Q.fail.codes", "expect:1", "expect:1"),
                         ("Q.data.shape", "empty-state", "state:ai_new/x.py::")]}
        diags, _ = gate_demand_assertion.report(hits, None, strict=True)
        self.assertEqual(len(diags), 1)
        assert_repairable(self, diags[0])
        self.assertIn("Q.fail.codes", diags[0].where)
        self.assertIn("expect:1", str(diags[0].actual))


class PromptSemanticsDiagnosticsTest(unittest.TestCase):
    def test_degenerate_channels_yield_repairable_diags(self):
        data = {"errcode_no_hint": [("ai_new/x.py", 7, "no_route")],
                "what_vague": [("demands/d.yaml", "d", "what.claim 只有计数")],
                "gate_hash_only": [("scripts/gate_old.py", "gate_old.py")],
                "compress_no_decision": ["ai_new/m/data/compact.yaml"]}
        diags = gate_prompt_semantics.to_diags(data, ROOT)
        self.assertEqual(len(diags), 4)
        for d in diags:
            assert_repairable(self, d)


class OtherGatesSelftestTest(unittest.TestCase):
    """写不出反例的闸不许进 L0：这里逐个要求反例自测为红。"""

    GATES = ("gate_mutation_discrimination.py", "gate_spec_conformance.py",
             "gate_change_coupling.py", "gate_evidence_change.py",
             "gate_assertion_freeze.py", "gate_assertion_diversity.py")

    def test_each_gate_selftest_is_green(self):
        for name in self.GATES:
            proc = subprocess.run([sys.executable, os.path.join(SCRIPTS, name), "--selftest"],
                                  cwd=ROOT, capture_output=True, text=True,
                                  encoding="utf-8", errors="replace", timeout=600)
            self.assertEqual(proc.returncode, 0,
                             "%s --selftest 未通过：\n%s\n%s"
                             % (name, proc.stdout[-1500:], proc.stderr[-1500:]))


if __name__ == "__main__":
    unittest.main()
