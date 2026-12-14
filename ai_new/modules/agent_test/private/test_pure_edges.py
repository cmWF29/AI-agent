"""Test role library and decomposition wildcards, state machine contracts, three review states, role lists and Skill cascades.

Supply templates explicitly without production defaults. Exercise pure functions without reading files or starting processes.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from ai_new.modules.agent.library.private import _pure as lib  # noqa: E402


class RoleBudgetAndPromptAuthorityTest(unittest.TestCase):
    def _seed(self):
        import yaml
        root = Path(__file__).resolve().parents[4]
        return yaml.safe_load((root / "ai_new/modules/agent/library/data/seed.yaml").read_text(encoding="utf-8"))

    def test_pm_execute_has_dispatch_and_prompt_governance(self):
        seed = self._seed()
        flow = next(f for f in seed["flows"] if f["id"] == "requirement-owner")
        execute = next(s for s in flow["states"] if s["id"] == "req.execute")
        tools = set(execute.get("tools") or [])
        for need in ("role_spawn", "role_task", "prompt_read", "prompt_patch", "knowledge_write"):
            self.assertIn(need, tools)
        close = next(s for s in flow["states"] if s["id"] == "req.close")
        self.assertIn("knowledge_write", set(close.get("tools") or []))

    def test_pm_top_tools_include_knowledge_and_prompt_write(self):
        seed = self._seed()
        pm = next(r for r in seed["roles"] if r["id"] == "pm")
        tools = set(pm.get("tools") or [])
        for need in ("knowledge_read", "knowledge_write", "prompt_read", "prompt_patch"):
            self.assertIn(need, tools)

    def test_pm_prompt_declares_authority_and_budget(self):
        root = Path(__file__).resolve().parents[4]
        text = (root / "ai_new/modules/agent/sessions/data/prompts/pm.md").read_text(encoding="utf-8")
        self.assertIn("prompt_patch", text)
        self.assertIn("2 轮", text)
        self.assertIn("knowledge_write", text)


class StageViewsTest(unittest.TestCase):

    def test_hard_forbidden_all_rule_kinds(self):
        """硬红线每种规则都要有“命中/不命中”两路，不能因为没测到就留裸露分支。"""
        hf = lib._hard_forbidden
        # 非字典规则直接跳过，未知规则不产生误报
        self.assertEqual(hf([None, {"kind": "unknown"}], set(), [], [], "", []), [])
        # 只读阶段改码：只认调用方按 git 状态差集传入的工作区变更，不看交付件后缀
        self.assertTrue(hf([{"kind": "no_code_write", "text": "禁止改码"}], set(),
                          [{"path": "docs/a.md"}], [], "", [], changes=["src/a.swift"]))
        self.assertEqual(hf([{"kind": "no_code_write"}], set(),
                            [{"path": "a.py"}], [], "", [], changes=[]), [])
        self.assertEqual(hf([{"kind": "no_code_write"}], set(),
                            [{"path": "a.py"}], [], "", [], changes=["", " "]), [])
        self.assertTrue(hf([{"kind": "no_code_write", "text": "禁止改码"}], set(), [], [], "", [],
                           changes=["b.cs"]), ["禁止改码"])
        self.assertTrue(hf([{"kind": "no_code_write"}], set(), [], [], "", [],
                           changes=["b.kt"]), ["workspace changed in read-only stage: b.kt"])
        # shell 写命令：命中与不命中
        self.assertTrue(hf([{"kind": "no_shell_write"}], set(), [],
                           [{"argv": ["sed", "-i", "x"]}], "", []))
        self.assertEqual(hf([{"kind": "no_shell_write"}], set(), [],
                            [{"argv": ["echo", "x"]}], "", []), [])
        # 交付件下限与工具禁用：两路
        self.assertTrue(hf([{"kind": "artifact_min", "min_bytes": 80}], set(), [], [], "", []))
        self.assertEqual(hf([{"kind": "artifact_min", "min_bytes": 80}], set(),
                            [{"path": "out.md", "size": 120}], [], "", []), [])
        self.assertTrue(hf([{"kind": "tool_forbid", "tools": ["rm_rf"]}],
                           {"rm_rf"}, [], [], "", []))
        self.assertEqual(hf([{"kind": "tool_forbid", "tools": ["rm_rf"]}],
                            set(), [], [], "", []), [])
        # git 守卫：无分支直提、强推、CI 绕过、正常提交。
        # 命令证据只认真实成功（ok is True）：处理器按工具回执写入，失败命令不进账。
        self.assertTrue(hf([{"kind": "git_guard"}], set(), [],
                           [{"argv": ["git", "commit", "-m", "x"], "ok": True}], "", []))
        self.assertEqual(hf([{"kind": "git_guard"}], set(), [],
                            [{"argv": ["git", "checkout", "-b", "feat"], "ok": True},
                             {"argv": ["git", "commit", "-m", "x"], "ok": True}], "", []), [])
        # 建分支失败（分支已存在/权限不足）：不算“已在工作分支上”，后续提交仍要拦
        self.assertTrue(hf([{"kind": "git_guard"}], set(), [],
                           [{"argv": ["git", "checkout", "-b", "feat"], "ok": False},
                            {"argv": ["git", "commit", "-m", "x"], "ok": True}], "", []))
        # 提交本身失败：没有落任何提交，不构成“无分支直提”
        self.assertEqual(hf([{"kind": "git_guard"}], set(), [],
                            [{"argv": ["git", "commit", "-m", "x"], "ok": False}], "", []), [])
        self.assertTrue(hf([{"kind": "git_guard"}], set(), [],
                           [{"argv": ["git", "push", "--force"], "ok": True}], "", []))
        self.assertTrue(hf([{"kind": "git_guard"}], set(), [],
                           [{"argv": ["git", "push", "--no-verify"], "ok": True}], "", []))
        self.assertTrue(hf([{"kind": "git_guard"}], set(), [],
                           [{"argv": ["git", "push", "origin", "feat"], "ok": True}], "", []))
        # 分支的第二个来源是仓库真实状态：分支早已存在时不必再敲 checkout -b
        self.assertEqual(hf([{"kind": "git_guard"}], set(), [],
                            [{"argv": ["git", "commit", "-m", "x"], "ok": True}], "", [],
                            branch="T-1-x", main_branches=["master"], ticket="T-1"), [])
        # 站在主干上、或分支名不含工单号，仍然拦
        self.assertTrue(hf([{"kind": "git_guard"}], set(), [],
                           [{"argv": ["git", "commit", "-m", "x"], "ok": True}], "", [],
                           branch="master", main_branches=["master"], ticket="T-1"))
        self.assertTrue(hf([{"kind": "git_guard"}], set(), [],
                           [{"argv": ["git", "commit", "-m", "x"], "ok": True}], "", [],
                           branch="feature-x", main_branches=["master"], ticket="T-1"))
        # 独立 ci_guard：两路
        self.assertTrue(hf([{"kind": "ci_guard"}], set(), [],
                           [{"argv": ["pytest", "--skip-ci"]}], "", []))
        self.assertEqual(hf([{"kind": "ci_guard"}], set(), [],
                            [{"argv": ["pytest"]}], "", []), [])
        # review_guard：角色表缺省、同岗外无 completed、已有 completed、非 developer
        self.assertEqual(hf([{"kind": "review_guard"}], set(), [], [], "developer", []), [])
        self.assertTrue(hf([{"kind": "review_guard"}], set(), [],
                           [], "developer", [{"role": "reviewer", "status": "running"}]))
        self.assertEqual(hf([{"kind": "review_guard"}], set(), [],
                            [], "developer", [{"role": "reviewer", "status": "completed"}]), [])
        self.assertEqual(hf([{"kind": "review_guard"}], set(), [], [], "reviewer",
                            [{"role": "developer", "status": "completed"}]), [])
        # install_guard：空命令、sudo、固定版本、未固定版本
        self.assertEqual(hf([{"kind": "install_guard"}], set(), [], [], "", []), [])
        self.assertTrue(hf([{"kind": "install_guard"}], set(), [],
                           [{"argv": ["sudo", "apt-get", "install", "x"]}], "", []))
        self.assertEqual(hf([{"kind": "install_guard"}], set(), [],
                            [{"argv": ["git"]}], "", []), [])
        self.assertEqual(hf([{"kind": "install_guard"}], set(), [],
                            [{"argv": ["pip", "install", "pinned==1"]}], "", []), [])
        self.assertTrue(hf([{"kind": "install_guard"}], set(), [],
                           [{"argv": ["pip", "install", "unpinned"]}], "", []))


if __name__ == "__main__":
    unittest.main()


class WorkspaceEvidenceTest(unittest.TestCase):
    """只读阶段“是否改了源码”的证据链：git 状态解析 → 阶段差集 → 状态机裁决。"""

    DATA = ["ai_new/modules/**/data/**/*"]


class BranchEvidenceTest(unittest.TestCase):
    """分支证据：只认仓库真实状态，不认命令行字符串。"""

    def test_work_branch_truth_table(self):
        f = lib._work_branchp
        self.assertTrue(f("T-20261206-0001-hardcode-cleanup", ["master", "main"],
                          "T-20261206-0001"))
        self.assertTrue(f("t-20261206-0001-x", ["master"], "T-20261206-0001"))
        self.assertTrue(f("feature-1", ["master"], ""))
        # 工单号要整段命中：T-1 不能借 T-10 的前缀冒充证据
        self.assertFalse(f("T-10-x", ["master"], "T-1"))
        self.assertFalse(f("xT-1", ["master"], "T-1"))
        self.assertTrue(f("T-1", ["master"], "T-1"))
        self.assertTrue(f("feat/T-1-x", ["master"], "T-1"))
        for bad in ("master", "main", "HEAD", "", "feat x", "feature-1"):
            self.assertFalse(f(bad, ["master", "main"], "T-20261206-0001"), bad)
        self.assertFalse(f("feature-1", [], ""))   # 没有主干名单：信息不足，不认证据
