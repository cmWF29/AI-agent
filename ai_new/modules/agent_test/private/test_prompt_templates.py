#!/usr/bin/env python3
"""提示词模板回归测试（确定性，无 LLM / 无网络 / 不依赖数据目录）。

固定 fixture：一份含未知维度的需求 yaml + 题单；渲染并校验
``tools/demand/templates/`` 下六类提示词模板。回归口径（任一不满足即失败）：

1. 无条数预期词：不预设固定答题条数（如「正好覆盖」「不多不少」「固定 N 题」）。
2. 无「不许空手而归」类强制作答措辞：不允许在无依据时逼出一个答案。
3. unknown / partial 缺口必须带「已能推出 A；仍缺 B」。
4. na 必须带逐字 ``by``（依据片段必须逐字出现在 fixture yaml 中）。
5. derivation 非空（每题都要有逐字段推导记录）。

另含：六类目录与七篇模板齐备、模板可占位符渲染、对外脱敏（无盘符绝对路径 / 无具体内部 id）、
各类必备契约标记。

运行：
  python -m unittest test_prompt_templates            # cwd=private
  python scripts/test_prompt_templates.py             # 薄壳入口
  python scripts/run_tests.py --modules test_prompt_templates
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
TEMPLATES_DIR = ROOT / "tools" / "demand" / "templates"

# ---------------------------------------------------------------------------
# 固定 fixture：一份含未知维度的需求 yaml（故意不写「服务中断与恢复 / 弹性部署」）
# 与一个显式排除维度（界面渲染），外加题单。
# ---------------------------------------------------------------------------
FIXTURE_ID = "fixture-demo"
BY_SENTENCE = "本需求只做后端通道，不提供任何界面渲染，所有结果仅通过接口返回。"

FIXTURE_DEMAND_YAML = """\
id: fixture-demo
title: 固定回归夹具：单向通知通道（含一个未知维度与一个显式排除维度）
tags: [fixture]
enabled: true
callable: true
what:
  claim: 单向通知只承诺消息已投递，不返回对端处理结果。
  promise: 投递动作完成即视为已投递，不依赖返回值。
  observable:
    - 投递成功后调用方拿到投递回执，回执只含通道与发送状态。
  forbidden:
    - 禁止把对端处理结果当作投递成功的判据。
  inputs:
    - name: payload
      required: true
      type: object
  errors:
    - 通道不可用时返回通道不可用错误，调用方可区分失败类别。
  nfr:
    - 正常场景：单次投递在超时阈值内完成。
    - 异常场景：通道不可用时返回明确错误，不吞异常。
  scope_note: 本需求只做后端通道，不提供任何界面渲染，所有结果仅通过接口返回。
how:
  do:
    - send: demo.notify
  expect:
    given:
      input: {}
    calls: [demo.notify]
    promise: 单向投递不取返回值
"""

# 题单：已知维度 / 未知维度 / 显式排除维度 各一题。
FIXTURE_QUESTIONS = [
    {
        "qid": "Q.claim.exists",
        "dimension": "claim",
        "applies_to": "all",
        "ask": "需求的核心承诺是什么？",
        "expected_status": "answered",
    },
    {
        "qid": "Q.nfr.recovery",
        "dimension": "nfr.recovery",
        "applies_to": "all",
        "ask": "服务中断与恢复（重启 / 重入 / 幂等）以及弹性部署要求是什么？",
        "expected_status": "unknown",
    },
    {
        "qid": "Q.view.render",
        "dimension": "view",
        "applies_to": "has_view",
        "ask": "界面渲染与交互要求是什么？",
        "expected_status": "na",
    },
]

# 确定性「模板契约产出」：模拟无 LLM 时按模板要求应产出的答案记录。
# 真实运行时由 Agent 产出；这里用固定样例锁定模板规定的字段契约。
def build_fixture_answers():
    return [
        {
            "qid": "Q.claim.exists",
            "status": "answered",
            "value": "单向通知只承诺消息已投递，不返回对端处理结果。",
            "verified_by": "state:<repo-relative-yaml-path>::单向通知只承诺消息已投递，不返回对端处理结果。",
            "derivation": "逐字段扫描 title / what.claim / what.promise：claim 原句命中，逐字摘录；其余字段无冲突。",
        },
        {
            "qid": "Q.nfr.recovery",
            "status": "unknown",
            "gap": "已能推出 A；仍缺 B：已能推出正常与异常两类 nfr（超时阈值、通道错误不吞异常）；"
                   "仍缺服务中断与恢复（重启后是否重发、重入幂等、恢复后状态一致性）与弹性部署 / 多节点要求。",
            "derivation": "逐字段扫描 what.nfr：仅见正常、异常两条，未出现中断、重启、恢复、幂等、多节点、弹性等词；"
                         "穷尽 what 全字段后无依据，判 unknown。",
        },
        {
            "qid": "Q.view.render",
            "status": "na",
            "na": "本需求为后端通道，不涉及界面渲染。",
            "by": BY_SENTENCE,
            "derivation": "扫描 what 全字段与 scope_note：命中显式排除句，该维度不适用；na 依据逐字引用。",
        },
    ]


# 条数预期词：禁止模板预设固定答题条数 / 必须正好覆盖。
COUNT_EXPECTATION_PATTERNS = [
    r"正好覆盖", r"不多不少", r"必须正好", r"题数固定", r"固定\s*\d+\s*题",
    r"\d+\s*道题", r"漏题等于没做", r"必须答满", r"题数必须", r"答案条数必须",
    r"恰好\s*\d+", r"必须答满\s*\d+",
]

# 强制作答措辞：无依据也不许逼出答案（「不许空手而归」类）。
FORCED_ANSWER_PATTERNS = [
    r"空手而归", r"空手", r"不许留空", r"不得留空", r"禁止留空", r"必须作答",
    r"必须给出答案", r"无论如何都要答", r"不许答不上", r"禁止弃权", r"不许说不知道",
    r"不得放弃作答", r"必须填一个",
]

# 对外脱敏：模板里不许出现本机绝对路径或具体内部标识。
INTERNAL_TOKEN_PATTERNS = [
    r"[A-Za-z]:\\", r"hive-ai", r"ai_new", r"spec-out", r"gate_demand_qa",
    r"demand_questions", r"validate_req_draft", r"platform-contract", r"_fresh",
    r"req-draft", r"PROCESS-RULES", r"agent_common", r"batches",
]

# 六类目录 -> 该类模板必须出现的契约标记。
CLASS_MARKERS = {
    "clarify": ["derivation"],
    "review": ["keep", "redo"],
    "verify": ["missing", "undeclared", "conflict"],
    "fix": ["来源", "可验收"],
    "judge": ["VERDICT", "PASS", "REJECT"],
    "dispatch": ["必读", "不复述"],
}
ANSWER_FAMILY_DIRS = {"clarify", "review"}
EXPECTED_TEMPLATE_COUNT = 7

PLACEHOLDER_RE = re.compile(r"<([a-zA-Z0-9_\-]+)>")


def _prompt_files():
    """七篇提示词模板（README 是索引说明，不参与措辞禁令）。"""
    return sorted(p for p in TEMPLATES_DIR.rglob("*.md") if p.name != "README.md")


def _all_md_files():
    return sorted(TEMPLATES_DIR.rglob("*.md"))


def _render(text: str, mapping: dict) -> str:
    return PLACEHOLDER_RE.sub(lambda m: str(mapping.get(m.group(1), "x")), text)


class PromptTemplateRegressionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prompt_files = _prompt_files()
        cls.all_md = _all_md_files()
        cls.mapping = {
            "repo": "/path/to/repo", "id": FIXTURE_ID, "yaml": "demands/fixture-demo.yaml",
            "parent-id": "parent-demo", "parent-yaml": "demands/parent-demo.yaml",
            "out-dir": "out", "draft-dir": "draft", "rules-doc": "rules.md",
            "question-list-command": "question-list", "clarify-gate-command": "clarify-gate",
            "impl-gate-command": "impl-gate", "draft-validate-command": "draft-validate",
            "template-path": "templates/dispatch/dispatch-template.md", "qid": "Q.claim.exists",
            "suffix": "json", "gate-script-glob": "gate-*.py", "clarify-dir": "clarify-dir",
        }

    # ---- 0. 目录与清单 -------------------------------------------------
    def test_00_six_classes_and_seven_templates_present(self):
        self.assertTrue(TEMPLATES_DIR.is_dir(), "templates 目录不存在: %s" % TEMPLATES_DIR)
        for cls_dir in CLASS_MARKERS:
            self.assertTrue((TEMPLATES_DIR / cls_dir).is_dir(), "缺六类目录: %s" % cls_dir)
        self.assertEqual(len(self.prompt_files), EXPECTED_TEMPLATE_COUNT,
                         "应迁移七篇模板，实际 %d" % len(self.prompt_files))
        # 每类至少一篇
        for cls_dir in CLASS_MARKERS:
            self.assertTrue(any(cls_dir in str(p.relative_to(TEMPLATES_DIR)) for p in self.prompt_files),
                            "类别 %s 下没有模板" % cls_dir)

    # ---- 1. 无条数预期词 ----------------------------------------------
    def test_10_no_count_expectation_words(self):
        offenders = []
        for path in self.prompt_files:
            text = path.read_text(encoding="utf-8")
            for pat in COUNT_EXPECTATION_PATTERNS:
                if re.search(pat, text):
                    offenders.append((path.name, pat))
        self.assertEqual(offenders, [], "模板含条数预期词: %r" % offenders)

    # ---- 2. 无强制作答措辞 --------------------------------------------
    def test_20_no_forced_answer_phrasing(self):
        offenders = []
        for path in self.prompt_files:
            text = path.read_text(encoding="utf-8")
            for pat in FORCED_ANSWER_PATTERNS:
                if re.search(pat, text):
                    offenders.append((path.name, pat))
        self.assertEqual(offenders, [], "模板含「不许空手而归」类强制作答措辞: %r" % offenders)

    # ---- 3/4/5. 答案契约：unknown 句式 / na by / derivation ----------
    def test_30_answer_family_unknown_gap_phrase(self):
        for path in self.prompt_files:
            if path.parent.name not in ANSWER_FAMILY_DIRS:
                continue
            text = path.read_text(encoding="utf-8")
            self.assertIn("已能推出 A；仍缺 B", text,
                          "%s 缺少 unknown/partial 缺口固定句式" % path.name)

    def test_40_answer_family_na_requires_verbatim_by(self):
        for path in self.prompt_files:
            if path.parent.name not in ANSWER_FAMILY_DIRS:
                continue
            text = path.read_text(encoding="utf-8")
            self.assertIn("by", text, "%s 缺少 na 的 by 字段要求" % path.name)
            self.assertIn("逐字", text, "%s 缺少 by 必须逐字引用的要求" % path.name)

    def test_50_answer_family_derivation_required(self):
        for path in self.prompt_files:
            if path.parent.name not in ANSWER_FAMILY_DIRS:
                continue
            text = path.read_text(encoding="utf-8")
            self.assertIn("derivation", text, "%s 缺少 derivation 必填要求" % path.name)

    # ---- 6. 各类必备契约标记 ------------------------------------------
    def test_60_class_contract_markers(self):
        for path in self.prompt_files:
            cls_dir = path.parent.name
            for marker in CLASS_MARKERS[cls_dir]:
                self.assertIn(marker, path.read_text(encoding="utf-8"),
                              "%s 缺少类别标记 %r" % (path.name, marker))

    # ---- 7. 对外脱敏 --------------------------------------------------
    def test_70_templates_externalized(self):
        offenders = []
        for path in self.all_md:
            text = path.read_text(encoding="utf-8")
            for pat in INTERNAL_TOKEN_PATTERNS:
                if re.search(pat, text):
                    offenders.append((path.relative_to(TEMPLATES_DIR).as_posix(), pat))
        self.assertEqual(offenders, [], "模板/索引含本地绝对路径或内部 id: %r" % offenders)

    # ---- 8. 占位符渲染冒烟 --------------------------------------------
    def test_80_placeholders_render_with_fixture(self):
        for path in self.prompt_files:
            raw = path.read_text(encoding="utf-8")
            rendered = _render(raw, self.mapping)
            self.assertTrue(rendered.strip(), "%s 渲染后为空" % path.name)
            self.assertNotRegex(rendered, r"[A-Za-z]:\\", "%s 渲染后仍有盘符路径" % path.name)
            if "<id>" in raw:
                self.assertIn(FIXTURE_ID, rendered, "%s 未把 <id> 渲染成 fixture" % path.name)

    # ---- 9. fixture 自身：含未知维度 + 显式排除维度 --------------------
    def test_90_fixture_has_unknown_and_excluded_dimension(self):
        # 未知维度：yaml 故意不写恢复/弹性类词
        for absent in ("服务中断", "恢复", "弹性", "多节点"):
            self.assertNotIn(absent, FIXTURE_DEMAND_YAML,
                             "fixture yaml 不应已包含未知维度词 %r" % absent)
        # 显式排除维度：存在逐字排除句
        self.assertIn(BY_SENTENCE, FIXTURE_DEMAND_YAML)
        # 题单三态齐备
        statuses = {q["expected_status"] for q in FIXTURE_QUESTIONS}
        self.assertEqual(statuses, {"answered", "unknown", "na"})

    # ---- 10. 确定性答案产出满足五条契约 -------------------------------
    def test_100_fixture_answers_satisfy_contract(self):
        answers = build_fixture_answers()
        self.assertEqual(len(answers), len(FIXTURE_QUESTIONS))
        by_qid = {a["qid"]: a for a in answers}
        self.assertEqual(set(by_qid), {q["qid"] for q in FIXTURE_QUESTIONS})

        for ans in answers:
            # 5. derivation 非空
            self.assertIsInstance(ans.get("derivation"), str)
            self.assertTrue(ans["derivation"].strip(),
                            "%s derivation 为空" % ans["qid"])

        # 3. unknown 必须带「已能推出 A；仍缺 B」
        unknown = [a for a in answers if a["status"] == "unknown"]
        self.assertTrue(unknown, "fixture 至少要有一条 unknown 答案")
        for ans in unknown:
            self.assertIn("已能推出 A；仍缺 B", ans["gap"],
                          "%s unknown gap 句式不符" % ans["qid"])
            self.assertGreater(len(ans["gap"]), len("已能推出 A；仍缺 B"))

        # 4. na 必须带逐字 by，且 by 逐字出现在 fixture yaml
        na = [a for a in answers if a["status"] == "na"]
        self.assertTrue(na, "fixture 至少要有一条 na 答案")
        for ans in na:
            self.assertTrue(ans.get("by", "").strip(), "%s na 缺 by" % ans["qid"])
            self.assertIn(ans["by"], FIXTURE_DEMAND_YAML,
                          "%s na 的 by 不是 fixture yaml 的逐字片段" % ans["qid"])

        # answered 必须有可代入 value
        answered = [a for a in answers if a["status"] == "answered"]
        self.assertTrue(answered)
        for ans in answered:
            self.assertTrue(ans.get("value", "").strip())

    # ---- 11. 答案产出同样不含条数预期 / 强制作答措辞 -------------------
    def test_110_fixture_output_has_no_banned_phrasing(self):
        blob = "\n".join(
            str(v) for a in build_fixture_answers() for v in a.values()
        )
        for pat in COUNT_EXPECTATION_PATTERNS + FORCED_ANSWER_PATTERNS:
            self.assertNotRegex(blob, pat, "fixture 产出命中禁用措辞 %r" % pat)


if __name__ == "__main__":
    unittest.main(verbosity=2)
