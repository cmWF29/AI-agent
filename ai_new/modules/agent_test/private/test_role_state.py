"""岗位终态与角色状态裁决：系统判定，不让模型自称完成。"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from ai_new.modules.agent.library.private import _pure as L  # noqa: E402
from ai_new.modules.agent.sessions.private import _run_pure as R  # noqa: E402
from ai_new.modules.agent.tickets.private import _pure as T  # noqa: E402


def _terminal_contract():
    return L.stage_contractp({"states": [
        {"id": "work",
         "gate": {"must": [{"id": "w.m1", "text": "完成实现并落盘"}],
                  "forbid": ["不伪造结果"]},
         "next": ["done"]},
        {"id": "done", "terminal": True, "check_on_enter": True,
         "gate": {"must": [{"id": "d.m1", "text": "交付报告已落盘"}],
                  "forbid": ["不交付空报告"]},
         "checks": [{"kind": "glob", "paths": ["docs/dev/report.md"],
                     "match": "any", "min_bytes": 80}]},
    ]})


class RoleStateTest(unittest.TestCase):
    def test_enter_terminal_requires_terminal_gate(self):
        c = _terminal_contract()
        miss = L.stage_transitionp({
            "contract": c, "prev": "work", "nxt": "done",
            "checked": ["w.m1"], "check_target_terminal": True,
            "files": ["docs/dev/report.md"]})
        self.assertFalse(miss["ok"])
        self.assertEqual(miss["code"], "checklist_unmet")
        self.assertIn("d.m1", miss["missing"])

    def test_enter_terminal_with_evidence_passes(self):
        c = _terminal_contract()
        ok = L.stage_transitionp({
            "contract": c, "prev": "work", "nxt": "done",
            "checked": ["w.m1", "d.m1"], "check_target_terminal": True,
            "files": ["docs/dev/report.md"],
            "sizes": {"docs/dev/report.md": 120}})
        self.assertTrue(ok["ok"], ok)

    def test_enter_terminal_empty_report_is_condition_unmet(self):
        c = _terminal_contract()
        bad = L.stage_transitionp({
            "contract": c, "prev": "work", "nxt": "done",
            "checked": ["w.m1", "d.m1"], "check_target_terminal": True,
            "files": ["docs/dev/report.md"],
            "sizes": {"docs/dev/report.md": 12}})
        self.assertFalse(bad["ok"])
        self.assertEqual(bad["code"], "condition_unmet")

    def test_enter_terminal_without_report_is_condition_unmet(self):
        c = _terminal_contract()
        bad = L.stage_transitionp({
            "contract": c, "prev": "work", "nxt": "done",
            "checked": ["w.m1", "d.m1"], "check_target_terminal": True,
            "files": []})
        self.assertFalse(bad["ok"])
        self.assertEqual(bad["code"], "condition_unmet")

    def test_terminal_must_evidence_replaces_model_checklist(self):
        c = L.stage_contractp({"states": [
            {"id": "work", "gate": {"must": [{"id": "w.m1"}]}, "next": ["done"]},
            {"id": "done", "terminal": True, "check_on_enter": True,
             "gate": {"must": [{"id": "d.m1",
                                "evidence": {"artifact": True, "min_bytes": 40}}]},
             "checks": [{"kind": "artifact", "min_bytes": 40}]},
        ]})
        ok = L.stage_transitionp({
            "contract": c, "prev": "work", "nxt": "done",
            "checked": ["w.m1"], "check_target_terminal": True,
            "artifacts": [{"path": "docs/dev/report.md", "size": 120}]})
        self.assertTrue(ok["ok"], ok)

    def test_terminal_must_evidence_rejects_short_artifact_even_if_checked(self):
        c = L.stage_contractp({"states": [
            {"id": "work", "gate": {"must": [{"id": "w.m1"}]}, "next": ["done"]},
            {"id": "done", "terminal": True, "check_on_enter": True,
             "gate": {"must": [{"id": "d.m1",
                                "evidence": {"artifact": True, "min_bytes": 40}}]},
             "checks": [{"kind": "artifact", "min_bytes": 40}]},
        ]})
        bad = L.stage_transitionp({
            "contract": c, "prev": "work", "nxt": "done",
            "checked": ["w.m1", "d.m1"], "check_target_terminal": True,
            "artifacts": [{"path": "docs/dev/report.md", "size": 4}]})
        self.assertFalse(bad["ok"])
        self.assertEqual(bad["code"], "checklist_unmet")
        self.assertIn("d.m1", bad["missing"])

    def test_terminal_must_evidence_tool_requires_real_call(self):
        c = L.stage_contractp({"states": [
            {"id": "work", "next": ["done"]},
            {"id": "done", "terminal": True, "check_on_enter": True,
             "gate": {"must": [{"id": "d.m1", "evidence": {"tool": "nodes_view"}}]},
             "checks": []},
        ]})
        bad = L.stage_transitionp({
            "contract": c, "prev": "work", "nxt": "done",
            "check_target_terminal": True, "called_tools": []})
        self.assertFalse(bad["ok"])
        ok = L.stage_transitionp({
            "contract": c, "prev": "work", "nxt": "done",
            "check_target_terminal": True, "called_tools": ["nodes_view"]})
        self.assertTrue(ok["ok"], ok)

    def test_artifact_check_accepts_only_sized_receipts(self):
        rule = [{"kind": "artifact", "min_bytes": 40}]
        tpl = {"missing_artifact": "缺写盘"}
        self.assertTrue(L._check_missing(
            rule, [], {}, tpl, [], {}, [{"path": "a.md", "size": 4}]))
        self.assertFalse(L._check_missing(
            rule, [], {}, tpl, [], {}, [{"path": "a.md", "size": 40}]))
        self.assertFalse(L._artifact_ok(["a.md"], 40))
        self.assertFalse(L._artifact_ok([{"path": "a.md", "size": 4}], 40))

    def test_stage_block_marks_evidence_musts(self):
        c = L.stage_contractp({"states": [
            {"id": "s", "gate": {"must": [
                {"id": "s.m1", "text": "有证据", "evidence": {"artifact": True}},
                {"id": "s.m3", "text": "有工具", "evidence": {"tool": "ticket_note"}},
                {"id": "s.m2", "text": "仍清单"}]}, "next": ["t"]},
            {"id": "t", "terminal": True},
        ]})
        out = L.stage_blockp({
            "contract": c, "active": ["s"],
            "tpl": {"heading_stage": "阶段", "gate_must": "- {text}",
                    "gate_must_evidence": "（系统证据）", "heading_gate": "门禁",
                    "gate_ev_tool": "工具 {tool}",
                    "gate_ev_artifact": "真实写盘≥{minb}字节{count}",
                    "gate_ev_count": "、{count}个"}})
        self.assertIn("有证据（系统证据）：真实写盘≥0字节", out["system"])
        self.assertIn("有工具（系统证据）：工具 ticket_note", out["system"])
        self.assertIn("仍清单", out["system"])

    def test_hard_git_guard_blocks_direct_commit_and_force_push(self):
        # 命令回执按 react.stage_commands 的形状给：ok 必须显式，缺失不算成功

        c = L.stage_contractp({"states": [
            {"id": "work", "next": ["done"],
             "gate": {"forbid": ["不直接在主干预"], "hard": [
                 {"kind": "git_guard", "text": "git 红线"}]}},
            {"id": "done", "terminal": True},
        ]})
        bad = L.stage_transitionp({
            "contract": c, "prev": "work", "nxt": "done",
            "commands": [{"argv": ["git", "commit", "-m", "x"], "code": 0, "ok": True}]})
        self.assertFalse(bad["ok"])
        self.assertEqual(bad["code"], "forbidden_hit")
        self.assertIn("git 红线", bad["violations"])
        force = L.stage_transitionp({
            "contract": c, "prev": "work", "nxt": "done",
            "commands": [{"argv": ["git", "checkout", "-b", "feat/x"], "code": 0, "ok": True},
                         {"argv": ["git", "push", "-f", "origin", "feat/x"], "code": 0,
                          "ok": True}]})
        self.assertFalse(force["ok"])
        self.assertIn("git 红线", force["violations"])
        ok = L.stage_transitionp({
            "contract": c, "prev": "work", "nxt": "done",
            "commands": [{"argv": ["git", "checkout", "-b", "feat/x"], "code": 0, "ok": True},
                         {"argv": ["git", "commit", "-m", "x"], "code": 0, "ok": True}]})
        self.assertTrue(ok["ok"], ok)

    def test_hard_review_guard_requires_other_completed_role(self):
        c = L.stage_contractp({"states": [
            {"id": "merge", "terminal": True, "check_on_enter": True,
             "gate": {"forbid": ["不自审自合"],
                      "hard": [{"kind": "review_guard", "text": "缺评审"}]},
             "checks": [{"kind": "artifact", "min_bytes": 40}]},
        ]})
        bad = L.stage_transitionp({
            "contract": c, "prev": "merge", "nxt": "merge",
            "role": "developer", "roles": [{"role": "developer", "role_state": "completed"}],
            "artifacts": [{"path": "docs/merge.md", "size": 80}]})
        self.assertFalse(bad["ok"])
        self.assertEqual(bad["code"], "forbidden_hit")
        ok = L.stage_transitionp({
            "contract": c, "prev": "merge", "nxt": "merge",
            "role": "developer",
            "roles": {"r1": {"role": "developer", "role_state": "completed"},
                      "r2": {"role": "reviewer", "role_state": "completed"}},
            "artifacts": [{"path": "docs/merge.md", "size": 80}]})
        # stay_gate 未开，原地不检；显式进入同一终态不重入，硬规则仍不应误伤已有评审。
        self.assertTrue(ok["ok"], ok)

    def test_hard_install_and_code_guards(self):
        c = L.stage_contractp({"states": [
            {"id": "work", "next": ["done"],
             "gate": {"forbid": ["不提权"], "hard": [
                 {"kind": "install_guard", "text": "安装红线"},
                 {"kind": "no_code_write", "text": "代码红线"}]}},
            {"id": "done", "terminal": True},
        ]})
        bad = L.stage_transitionp({
            "contract": c, "prev": "work", "nxt": "done",
            "commands": [{"argv": ["sudo", "pip", "install", "x"], "code": 0}],
            "artifacts": [{"path": "a.py", "size": 10}],
            "changes": ["src/a.cs"]})
        self.assertFalse(bad["ok"])
        self.assertEqual(bad["code"], "forbidden_hit")
        self.assertTrue(any("安装红线" in x for x in bad["violations"]))
        self.assertTrue(any("代码红线" in x for x in bad["violations"]))
        # 工单交付件里的 .py 快照不算改码：只约束真实仓库工作区（AC4）
        clean = L.stage_transitionp({
            "contract": c, "prev": "work", "nxt": "done",
            "commands": [{"argv": ["sudo", "pip", "install", "x"], "code": 0}],
            "artifacts": [{"path": "docs/snapshot.py", "size": 10}], "changes": []})
        self.assertEqual(clean["violations"], ["安装红线"])

    def test_hard_ci_guard_and_artifact_min(self):
        c = L.stage_contractp({"states": [
            {"id": "work", "next": ["done"],
             "gate": {"forbid": ["不绕 CI"], "hard": [
                 {"kind": "ci_guard", "text": "CI 红线"},
                 {"kind": "artifact_min", "text": "交付红线", "min_bytes": 40}]}},
            {"id": "done", "terminal": True},
        ]})
        bad = L.stage_transitionp({
            "contract": c, "prev": "work", "nxt": "done",
            "commands": [{"argv": ["git", "push", "--no-verify"], "code": 0}],
            "artifacts": [{"path": "a.md", "size": 4}]})
        self.assertFalse(bad["ok"])
        self.assertEqual(bad["code"], "forbidden_hit")
        self.assertTrue(any("CI 红线" in x for x in bad["violations"]))
        self.assertTrue(any("交付红线" in x for x in bad["violations"]))

    def test_hard_tool_forbid(self):
        c = L.stage_contractp({"states": [
            {"id": "work", "next": ["done"],
             "gate": {"forbid": ["不越权"], "hard": [
                 {"kind": "tool_forbid", "text": "工具红线", "tools": ["ticket_close"]}]}},
            {"id": "done", "terminal": True},
        ]})
        bad = L.stage_transitionp({
            "contract": c, "prev": "work", "nxt": "done",
            "called_tools": ["ticket_close"]})
        self.assertFalse(bad["ok"])
        self.assertEqual(bad["code"], "forbidden_hit")

    def test_write_command_classifier_covers_shell_shapes(self):
        self.assertFalse(L._is_write_cmd([]))
        self.assertTrue(L._is_write_cmd(["rm", "a.py"]))
        self.assertTrue(L._is_write_cmd(["sed", "-i", "s/a/b/", "a.py"]))
        self.assertFalse(L._is_write_cmd(["sed", "s/a/b/", "a.py"]))
        self.assertTrue(L._is_write_cmd(["python3", "-c", "open('a','w')"]))
        self.assertTrue(L._is_write_cmd(
            ["python3", "-c", "import shutil;shutil.copy('a','b')"]))
        self.assertFalse(L._is_write_cmd(
            ["python3", "-c", "print(open('a').read())"]))
        self.assertFalse(L._is_write_cmd(
            ["python3", "-c", "import subprocess;print(subprocess.run(['git','status'])"]))
        # 禁写阶段里不靠后缀猜“这不是源码”：写到运行数据目录之外就算写，
        # .log/.txt 与 .py/.cs/.kt/.swift 一视同仁；数据层路径由调用方显式排除。
        self.assertTrue(L._is_write_cmd(
            ["python3", "-c", "open('/tmp/run.log','wb').write(b'x')"]))
        self.assertTrue(L._is_write_cmd(
            ["python3", "-c", "open('/w/agent.py','w').write('x')"]))
        data = ["ai_new/modules/**/data/**/*"]
        self.assertFalse(L._is_write_cmd(
            ["python3", "-c", "open('ai_new/modules/agent/logs/data/a.yaml','w')"], data))
        self.assertFalse(L._is_write_cmd(
            ["python3", "-c", "open('ai_new/modules/x/data/a.cs','w');"
             "open('ai_new/modules/x/data/i.yaml','w')"], data))
        self.assertTrue(L._is_write_cmd(
            ["python3", "-c", "open('/w/Program.cs','w');open('ai_new/modules/x/data/i.yaml','w')"], data))
        # 没有可解析的 open 目标：只要出现写调用就算写，不再要求文本里出现某个后缀
        self.assertTrue(L._is_write_cmd(
            ["python3", "-c", "import pathlib;pathlib.Path('/w/a.kt').write_text('x')"]))
        self.assertTrue(L._is_write_cmd(
            ["python3", "-c", "import os;os.remove(p)"]))
        self.assertTrue(L._is_write_cmd(["python3", "-c", "open(f,'w')"]))
        self.assertFalse(L._is_write_cmd(["python3", "x.py"]))
        self.assertFalse(L._is_write_cmd(["pytest", "tests"]))

    def test_hard_no_shell_write_blocks_test_file_edits(self):
        c = L.stage_contractp({"states": [
            {"id": "run", "next": ["done"],
             "gate": {"forbid": ["不修改被测文件"], "hard": [
                 {"kind": "no_shell_write", "text": "测试文件写红线"}]}},
            {"id": "done", "terminal": True},
        ]})
        bad = L.stage_transitionp({
            "contract": c, "prev": "run", "nxt": "done",
            "commands": [{"argv": ["sed", "-i", "s/a/b/", "tests/x.py"], "code": 0}]})
        self.assertFalse(bad["ok"])
        self.assertIn("测试文件写红线", bad["violations"])

    def test_ticket_paths_ignores_non_dict_items(self):
        self.assertEqual(T.paths({"items": [{"path": "a"}, "bad", {}]}),
                         {"paths": ["a"], "sizes": {"a": 0}})

    def test_report_size_evidence_is_objective(self):
        tpl = {"missing_any": "缺任意", "missing_contains": "缺内容", "missing_note": "缺备注",
               "check_min_bytes": "；不少于 {minb} 字节"}
        rule = [{"kind": "glob", "paths": ["docs/dev/report.md"], "match": "any",
                 "min_bytes": 80}]
        self.assertTrue(L._check_missing(rule, ["docs/dev/report.md"], {}, tpl, [], {}))
        self.assertFalse(L._check_missing(
            rule, ["docs/dev/report.md"], {}, tpl, [], {"docs/dev/report.md": 120}))
        self.assertFalse(L._check_missing(
            rule, ["docs/dev/report.md"], {"docs/dev/report.md": "x" * 80}, tpl, [], {}))
        self.assertFalse(L._check_missing(
            [{"kind": "glob", "paths": ["docs/dev/report.md"], "match": "any"}],
            ["docs/dev/report.md"], {}, tpl, [], {}))

    def test_contract_edit_ignores_bad_nodes_and_replaces_duplicate_add(self):
        out = L.stage_apply_overridesp({
            "states": [{"id": "a", "next": []}, "bad"],
            "add": [{"id": "a", "cn": "覆盖"}, {"id": "b", "next": []}, "bad"]})
        self.assertEqual([s["id"] for s in out["states"]], ["a", "b"])
        self.assertEqual(out["states"][0]["cn"], "覆盖")

    def test_enter_terminal_without_check_on_enter_only_needs_source_gate(self):
        c = L.stage_contractp({"states": [
            {"id": "work", "gate": {"must": [{"id": "w.m1"}]}, "next": ["done"]},
            {"id": "done", "terminal": True},
        ]})
        ok = L.stage_transitionp({
            "contract": c, "prev": "work", "nxt": "done",
            "checked": ["w.m1"], "check_target_terminal": True})
        self.assertTrue(ok["ok"], ok)

    def test_terminal_completed_only_with_passed_gate(self):
        meta = {"machine": {"terminals": ["done"]}}
        self.assertEqual(R._role_state("done", meta, {"ok": True, "code": "ok"}, False),
                         ("completed", ""))
        self.assertNotIn("terminal_turns", meta)

    def test_terminal_without_progress_blocks_after_two_turns(self):
        meta = {"machine": {"terminals": ["done"]}}
        self.assertEqual(R._role_state("done", meta, {"ok": False, "code": "unset"}, False),
                         ("working", ""))
        self.assertEqual(R._role_state("done", meta, {"ok": False, "code": "unset"}, False),
                         ("blocked", "terminal_stall"))

    def test_terminal_gate_rejection_is_blocked(self):
        meta = {"machine": {"terminals": ["done"]}}
        self.assertEqual(
            R._role_state("done", meta, {"ok": False, "code": "checklist_unmet"}, False),
            ("blocked", "checklist_unmet"))

    def test_failed_run_is_failed(self):
        meta = {"machine": {"terminals": ["done"]}}
        self.assertEqual(R._role_state("done", meta, {"ok": True, "code": "ok"}, True),
                         ("failed", "run_failed"))

    def test_blocked_role_does_not_auto_redispatch(self):
        rec = {"id": "role-1", "kind": "role", "status": "running", "messages": [],
               "meta": {"role_state": "blocked", "stage": "merge",
                        "machine": {"terminals": ["merge"]}, "retries": 0}}
        plan = R.flow_plan({"rec": rec, "review": {"verdict": "pass"}, "ticket": "T-1",
                            "now": 1, "paths": {"session": "sessions/{id}.yaml"}})
        self.assertEqual(plan["verdict"], "blocked")
        self.assertFalse(any(e.get("kind") == "dispatch" for e in plan["effects"]))
        self.assertEqual(plan["rec"]["status"], "idle")

    def test_finish_persists_completed_state(self):
        rec = {"id": "role-1", "kind": "role", "messages": [],
               "meta": {"stage": "work", "machine": {"terminals": ["done"]}}}
        done = R.finish({"rec": rec, "out": {"stage": "done", "last": {"content": "ok"}},
                         "stage_check": {"ok": True, "code": "ok"},
                         "now": 1, "result_chars": 10, "wire_keep": 0})
        self.assertEqual(done["meta"]["role_state"], "completed")
        self.assertNotIn("blocked", done["meta"])

    def test_finish_persists_blocked_state(self):
        rec = {"id": "role-1", "kind": "role", "messages": [],
               "meta": {"stage": "work", "machine": {"terminals": ["done"]}}}
        done = R.finish({"rec": rec, "out": {"stage": "merge", "last": {"content": "blocked"}},
                         "stage_check": {"ok": False, "code": "checklist_unmet",
                                         "missing": ["review"]},
                         "now": 1, "result_chars": 10, "wire_keep": 0})
        self.assertEqual(done["meta"]["role_state"], "blocked")
        self.assertEqual(done["meta"]["blocked"]["reason"], "checklist_unmet")

    def test_ticket_role_row_receives_system_state(self):
        rec = {"id": "T-1", "roles": [{"session": "role-1", "role": "developer",
                                       "status": "spawned"}]}
        out = T.review_mark({"rec": rec, "verdict": "pass", "session": "role-1",
                             "role_state": "completed", "stage": "deliver",
                             "now": 1})
        self.assertEqual(out["roles"][0]["status"], "completed")
        self.assertEqual(out["roles"][0]["stage"], "deliver")


    def test_ticket_role_row_receives_explicit_role(self):
        rec = {"id": "T-1", "roles": [{"session": "role-1", "status": "spawned"}]}
        out = T.review_mark({"rec": rec, "verdict": "pass", "session": "role-1",
                             "role_state": "completed", "stage": "deliver",
                             "role": "developer", "now": 1})
        self.assertEqual(out["roles"][0]["role"], "developer")

    def test_usage_mark_non_int_usage_counts_zero(self):
        out = T.usage_mark({"rec": {}, "session": "s1", "role": "developer",
                            "usage": {"prompt_tokens": "x", "completion_tokens": 2}})
        entry = out["usage"]["roles"]["s1"]
        self.assertEqual(entry["prompt_tokens"], 0)  # 非法值不猜测，记 0
        self.assertEqual(entry["completion_tokens"], 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
