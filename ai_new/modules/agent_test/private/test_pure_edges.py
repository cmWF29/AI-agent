"""岗位库/拆解纯函数边界：通配、状态机契约、评审三态、岗位清单与 Skill 级联。

这里只打纯函数，不读盘、不起进程；所有模板由用例显式传入，不依赖生产默认值。
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from ai_new.modules.agent.library.private import _pure as lib  # noqa: E402


class GlobTest(unittest.TestCase):
    def test_glob_one_star_question_literal(self):
        self.assertTrue(lib._glob_one("abc", "a*"))
        self.assertTrue(lib._glob_one("abc", "a?c"))
        self.assertFalse(lib._glob_one("", "a?"))
        self.assertFalse(lib._glob_one("abc", "b"))
        self.assertTrue(lib._glob_one("", ""))
        self.assertTrue(lib._glob_one("abc", "*"))
        self.assertFalse(lib._glob_one("abc", "a*z"))
        self.assertFalse(lib._glob_one("abc", "?z"))

    def test_glob_double_star_and_empty_segments(self):
        self.assertTrue(lib._glob("a/b/c", "**/c"))
        self.assertTrue(lib._glob("a/b", "a/*"))
        self.assertFalse(lib._glob("a/b", "a/c"))
        self.assertTrue(lib._glob("", "."))
        self.assertFalse(lib._glob("a", "**/x"))


class NoteAndDescTest(unittest.TestCase):
    def test_note_ok_dict_text_and_event(self):
        self.assertFalse(lib._note_ok([{"event": "system", "text": "应忽略"}], 2))
        self.assertTrue(lib._note_ok([{"event": "note", "text": " 结论 "}], 2))
        self.assertTrue(lib._note_ok(["短", "足够长的结论"], 3))
        self.assertFalse(lib._note_ok(None, 0))

    def test_check_desc_variants(self):
        tpl = {"check_contains": "含 {text}", "check_note": "备注",
               "check_any": "任一 {paths}", "check_all": "全部 {paths}",
               "check_min_bytes": "且 >= {minb}"}
        self.assertEqual(lib._check_desc({"kind": "contains", "text": "X"}, tpl), "含 X且 >= None"
                         .replace("且 >= None", ""))
        self.assertEqual(lib._check_desc({"kind": "note"}, tpl), "备注")
        self.assertEqual(lib._check_desc({"kind": "glob", "match": "any",
                                          "paths": ["a", "b"]}, tpl), "任一 a、b")
        self.assertEqual(lib._check_desc({"kind": "glob", "paths": ["a"], "min_bytes": 5},
                                        tpl), "全部 a且 >= 5")


class ReviewTest(unittest.TestCase):
    def test_three_verdicts(self):
        self.assertEqual(lib.reviewp({"missing": [], "retries": 0, "max_retries": 2})["verdict"],
                         "pass")
        out = lib.reviewp({"missing": [{"path": "a"}], "retries": 0, "max_retries": 2})
        self.assertEqual((out["verdict"], out["retries"], out["missing_text"]),
                         ("repush", 1, "a"))
        out = lib.reviewp({"missing": [{"text": "b"}], "retries": 2, "max_retries": 2})
        self.assertEqual((out["verdict"], out["retries"]), ("exhausted", 2))
        for gap, want in [("s", "s"), ({"path": "p"}, "p"), ({"text": "t"}, "t"),
                          ({"reason": "r"}, "r"), ({"paths": ["a", "b"]}, "['a', 'b']")]:
            self.assertEqual(lib.reviewp({"missing": [gap], "max_retries": 9})["missing_text"], want)


class PromptFoldTest(unittest.TestCase):
    def test_append_keeps_old_and_adds_rule(self):
        out = lib.prompt_fold({"old": "旧规则\n", "append": "新规则", "mode": "append"})
        self.assertTrue(out["changed"])
        self.assertTrue(out["text"].startswith("旧规则"))
        self.assertEqual(out["text"], "旧规则\n\n新规则\n")
        self.assertGreater(out["new_chars"], out["old_chars"])

    def test_replace_replaces_whole_prompt(self):
        out = lib.prompt_fold({"old": "旧规则\n", "text": "新全文", "mode": "replace"})
        self.assertEqual(out["text"], "新全文\n")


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


class ContractTest(unittest.TestCase):
    def _states(self):
        return [
            {"id": "start", "cn": "开始", "next": ["mid"], "checks": [],
             "gate": {"must": [{"id": "m1", "text": "交付"}]}},
            {"id": "mid", "cn": "中间", "children": [
                {"id": "sub", "cn": "子", "ref": "R"}]},
            {"id": "done", "cn": "完成", "terminal": True},
        ]

    def test_flatten_children_and_ref(self):
        refs = {"R": [{"id": "a", "next": ["b"]}, {"id": "b", "terminal": True}]}
        c = lib.stage_contractp({"states": self._states(), "refs": refs})
        self.assertEqual(c["initial"], "start")
        self.assertEqual(c["terminals"], ["mid.sub.b", "done"])
        self.assertEqual(c["parents"]["mid.sub.a"], "mid.sub")
        self.assertEqual(c["by_id"]["start"]["next"], ["mid"])
        self.assertIn("mid.sub", c["children"])

    def test_transition_guards(self):
        c = lib.stage_contractp({"states": self._states(), "refs": {}})
        self.assertEqual(lib.stage_transitionp({"contract": c})["code"], "unset")
        strict = lib.stage_transitionp({"contract": c, "require_stage": True})
        self.assertFalse(strict["ok"])
        self.assertEqual(strict["code"], "stage_unset")
        self.assertEqual(lib.stage_transitionp({"contract": c, "nxt": "nope"})["code"],
                         "unknown_stage")
        self.assertEqual(lib.stage_transitionp({"contract": c, "nxt": "done"})["code"],
                         "illegal_start")
        self.assertEqual(lib.stage_transitionp({"contract": c, "nxt": "done", "prev": "start"})["code"],
                         "illegal_edge")
        self.assertEqual(lib.stage_transitionp({"contract": c, "nxt": "mid", "prev": "start",
                                                "violations": ["红线"]})["code"], "forbidden_hit")
        self.assertEqual(lib.stage_transitionp({"contract": c, "nxt": "mid", "prev": "start",
                                                "checked": []})["code"], "checklist_unmet")
        c2 = lib.stage_contractp({"states": [
            {"id": "start", "next": ["done"],
             "checks": [{"kind": "glob", "paths": ["out.md"]}]},
            {"id": "done", "terminal": True}]})
        self.assertEqual(lib.stage_transitionp({"contract": c2, "nxt": "done",
                                                "prev": "start", "files": []})["code"],
                         "condition_unmet")
        self.assertEqual(lib.stage_transitionp({"contract": c2, "nxt": "done",
                                                "prev": "start", "files": ["out.md"]})["code"],
                         "ok")

    def test_terminal_stay_is_verified_without_redeclaring_target(self):
        """已在终态时纯正文结束不能白拿完成：系统按当前终态原地核验交付件。"""
        c = lib.stage_contractp({"states": [
            {"id": "a", "next": ["done"]},
            {"id": "done", "terminal": True, "check_on_enter": True,
             "gate": {"must": [{"id": "done.m1", "evidence": {"artifact": True, "min_bytes": 80}}],
                      "hard": [{"kind": "artifact_min", "min_bytes": 40}]}}]})
        plain = lib.stage_transitionp({"contract": c, "prev": "done", "active": ["done"]})
        self.assertEqual(plain["code"], "unset")
        self.assertTrue(plain["ok"])
        blocked = lib.stage_transitionp({"contract": c, "prev": "done", "active": ["done"],
                                         "stay_terminal": True})
        self.assertFalse(blocked["ok"])
        self.assertIn(blocked["code"], ("forbidden_hit", "checklist_unmet"))
        done = lib.stage_transitionp({"contract": c, "prev": "done", "active": ["done"],
                                      "stay_terminal": True,
                                      "artifacts": [{"path": "out.md", "size": 120}]})
        self.assertTrue(done["ok"], done)
        self.assertEqual(done["stage"], "done")

    def test_transition_parallel_and_terminal_drop(self):
        c = lib.stage_contractp({"states": [
            {"id": "a", "next": ["b", "c"]},
            {"id": "b", "next": ["d"]}, {"id": "c"},
            {"id": "d", "next": ["b", "c"], "terminal": True}]})
        out = lib.stage_transitionp({"contract": c, "prev": "d", "nxt": ["b", "c"]})
        self.assertTrue(out["ok"])
        self.assertNotIn("d", out["active"])

    def test_transition_lists_start_and_in_place(self):
        c = lib.stage_contractp({"states": [
            {"id": "s", "next": ["t"], "gate": {"must": [{"id": "m"}]}},
            {"id": "t", "terminal": True}]})
        self.assertEqual(lib.stage_transitionp({"contract": c, "nxt": "s"})["code"], "ok")
        # 列表形式的 prev/active：非终态原地“迁移”是空操作，拒绝并带回下一步（19f5272b），
        # 不再回 ok 让模型把空操作当成推进。
        out = lib.stage_transitionp({"contract": c, "active": ["s", "t"],
                                     "prev": ["s", "t"], "nxt": ["s"]})
        self.assertEqual(out["code"], "already_at_stage")
        self.assertEqual(out["next"], ["t"])
        self.assertEqual(out["active"], ["s", "t"])
        self.assertEqual(lib.stage_transitionp({"contract": c, "prev": ["s"], "nxt": ["s"],
                                                "checked": []})["code"], "already_at_stage")
        # 声明了 stay_gate 的节点原地核验：清单交齐才 ok
        stay = lib.stage_contractp({"states": [
            {"id": "s", "next": ["t"], "gate": {"stay_gate": True, "must": [{"id": "m"}]}},
            {"id": "t", "terminal": True}]})
        unmet = lib.stage_transitionp({"contract": stay, "prev": "s", "nxt": "s"})
        self.assertEqual(unmet["code"], "checklist_unmet")
        self.assertEqual(unmet["missing"], ["m"])
        held = lib.stage_transitionp({"contract": stay, "prev": "s", "nxt": "s", "checked": ["m"]})
        self.assertEqual(held["code"], "ok")
        self.assertEqual(held["stage"], "s")
        self.assertEqual(lib.stage_transitionp({"contract": c, "prev": "s", "nxt": ["s"],
                                                "checked": []})["code"], "already_at_stage")

    def test_branch_matrix(self):
        c = lib.stage_contractp({"checks": [
            {"kind": "glob", "paths": ["x"]},
            {"kind": "glob", "paths": ["x"], "match": "any"},
            {"kind": "contains", "text": "t"},
            {"kind": "unknown"}], "states": [{"id": "s", "next": ["t"]},
                                              {"id": "t", "terminal": True}]})
        out = lib.stage_conditionsp({"contract": c, "active": ["t"], "files": [],
                                     "contents": {}, "tpl": {}})
        self.assertEqual(len(out["missing"]), 3)
        ok = lib.stage_conditionsp({"contract": lib.stage_contractp({"checks": [
            {"kind": "glob", "paths": ["*.md"], "match": "any"},
            {"kind": "contains", "text": "t"}], "states": [{"id": "t", "terminal": True}]}),
            "active": ["t"], "files": ["a.md"], "contents": {"a.md": "t"}, "tpl": {}})
        self.assertEqual(ok["missing"], [])
        over = lib.stage_apply_overridesp({"states": [{"id": "a"}],
            "add": ["bad", {"id": "b"}], "remove": ["z"],
            "edges": [["a", "b"], ["a", "a"], "bad"]})
        self.assertEqual({x["id"] for x in over["states"]}, {"a", "b"})
        gate = lib.stage_contractp({"states": [
            {"id": "s", "next": ["t"], "gate": {"must": [{}, {"id": "m"}]}},
            {"id": "t", "terminal": True}]})
        self.assertEqual(lib.stage_transitionp({"contract": gate, "prev": "s",
                                                "nxt": "t", "checked": []})["missing"],
                         ["m"])
        self.assertEqual(lib.stage_transitionp({"contract": gate, "prev": "s",
                                                "nxt": "t", "checked": ["m"]})["code"],
                         "ok")
        for chk, files, contents, notes in [
            ({"kind": "glob", "paths": ["*.md"]}, ["a.md"], {}, []),
            ({"kind": "glob", "paths": ["*.md"]}, [], {}, []),
            ({"kind": "glob", "paths": ["*.md"], "match": "any"}, ["a.md"], {}, []),
            ({"kind": "contains", "text": "x"}, ["a"], {"a": "x"}, []),
            ({"kind": "contains", "text": "x"}, ["a"], {"a": ""}, []),
            ({"kind": "note", "min_len": 2}, ["a"], {}, ["好"]),
            ({"kind": "note", "min_len": 2}, ["a"], {}, []),
            ({"kind": "unknown"}, [], {}, [])]:
            self.assertEqual(lib.checkp({"rec": {"checks": [chk]}, "files": files,
                                         "contents": contents, "notes": notes,
                                         "tpl": {}})["missing"], []) if chk["kind"] == "unknown" else None
        self.assertEqual(lib.stage_blockp({"contract": c, "active": ["s"], "tpl": {}})["system"], "")
        self.assertEqual(lib.flow_contextp({"contract": c, "active": ["s"], "tpl": {},
                                            "flow": {}, "checks": []})["content"].strip(), "")
        self.assertEqual(lib.skill_uninstallp({"id": "s", "skills": {"s": {}},
                                               "roles": {"r": {}}, "flows": {"f": {}},
                                               "tools": {"t": {"skill": "s"}}, "tpl": {}})["removed"],
                         {"role": "", "flow": "", "tools": []})

    def test_minimal_templates_terminal(self):
        c = lib.stage_contractp({"states": [{"id": "s", "next": ["t"]},
                                            {"id": "t", "terminal": True}]})
        self.assertEqual(lib.stage_blockp({"contract": c, "active": ["t"], "tpl": {}})["system"], "")
        self.assertEqual(lib.stage_blockp({"contract": c, "active": ["nope"], "tpl": {}})["system"], "")
        self.assertEqual(lib.flow_contextp({"contract": c, "active": ["t"], "tpl": {},
                                            "flow": {}, "checks": []})["content"].strip(), "")

    def test_apply_overrides_add_remove_edges(self):
        out = lib.stage_apply_overridesp({"states": [{"id": "a", "next": ["b"]},
                                                    {"id": "b"}],
                                        "remove": ["b"], "add": [{"id": "c"}],
                                        "edges": [["a", "c"], ["a", "c"], ["z", "a"]]})
        by = {x["id"]: x for x in out["states"]}
        self.assertEqual(by["a"]["next"], ["c"])
        self.assertNotIn("b", by)

    def test_apply_overrides_keeps_ref_nodes(self):
        ref = {"ref": "R"}
        out = lib.stage_apply_overridesp({"states": [ref], "remove": []})
        self.assertEqual(out["states"], [ref])
        contract = lib.stage_contractp({"states": out["states"],
                                        "refs": {"R": [{"id": "a", "next": ["b"]},
                                                       {"id": "b", "terminal": True}]}})
        self.assertEqual(contract["initial"], "a")
        self.assertIn("b", contract["by_id"])

    def test_collect_skips_bad_nodes_and_rewrites_ref_next(self):
        c = lib.stage_contractp({"states": ["bad", {"no": "id"},
            {"id": "r", "ref": "R", "next": ["R"]}],
            "refs": {"R": [{"id": "a"}, {"id": "b"}]}})
        self.assertEqual(c["initial"], "r")
        self.assertEqual(c["by_id"]["r"]["next"], ["r.a"])

    def test_refs_and_flow_to_states(self):
        out = lib.stage_refsp({"flows": {"p": {"kind": "process", "states": [{"id": "a"}]}},
                               "seed": {"flows": [{"id": "q", "kind": "role"}]}})
        self.assertEqual(out["refs"], {"p": [{"id": "a"}]})
        st = lib.flow_to_statesp({"nodes": ["a", "b"], "edges": [["a", "b"], ["a", "b"], "bad"]})
        self.assertEqual(st["states"][0]["next"], ["b"])
        self.assertTrue(st["states"][1]["terminal"])


class StageViewsTest(unittest.TestCase):
    def test_conditions_and_tools(self):
        c = lib.stage_contractp({"checks": [
            {"kind": "note", "min_len": 2},
            {"kind": "glob", "paths": ["*.md"], "match": "any"},
            {"kind": "contains", "text": "结论"}],
                                 "states": [
            {"id": "s", "cn": "开始", "desc": "做", "next": ["t"], "when": {"t": "满足"},
             "tools": ["x"], "checks": [{"kind": "note", "min_len": 2}],
             "gate": {"must": [{"id": "m", "text": "交"}], "forbid": ["跳"]}},
            {"id": "t", "cn": "结束", "terminal": True, "checks": [
                {"kind": "note", "min_len": 2}]}]})
        tpl = {"missing_note": "缺备注"}
        out = lib.stage_conditionsp({"contract": c, "active": ["s"], "notes": [], "tpl": tpl})
        self.assertEqual(len(out["missing"]), 1)   # 非终态只查本态，不拿岗位级交付件回催
        self.assertEqual(len(lib.stage_conditionsp({
            "contract": c, "active": ["t"], "notes": [], "tpl": tpl})["missing"]), 4)
        self.assertEqual(lib.stage_toolsp({"contract": c, "active": ["s"],
                                          "items": [{"name": "x"}, {"name": "y"}]}),
                         {"items": [{"name": "x"}]})
        self.assertEqual(lib.stage_toolsp({"contract": c, "active": ["unknown"],
                                          "items": ["z"]}), {"items": ["z"]})

    def test_wrapper_tools_give_up_beyond_hop_limit(self):
        """包装态沿 next 连跳超过上限仍无 tools：不死循环，回退调用方清单。"""
        c = lib.stage_contractp({"states": [
            {"id": "w", "cn": "包装", "next": ["a"]},
            {"id": "a", "cn": "A", "next": ["b"]},
            {"id": "b", "cn": "B", "next": ["c"]},
            {"id": "c", "cn": "C", "next": ["d"]},
            {"id": "d", "cn": "D", "tools": ["late"]}]})
        self.assertEqual(lib.stage_toolsp({"contract": c, "active": ["w"],
                                          "items": ["x", "y"]}),
                         {"items": ["x", "y"]})

    def test_stage_block_and_flow_context(self):
        c = lib.stage_contractp({"states": [
            {"id": "s", "cn": "开始", "desc": "做", "next": ["t"],
             "gate": {"must": [{"id": "m", "text": "交"}], "forbid": ["跳"]}},
            {"id": "t", "cn": "结束", "terminal": True}]})
        tpl = {"heading_stage": "阶段", "stage_current": "{cn}({id})",
               "stage_desc": "说明 {desc}", "stage_next": "下一步 {next}",
               "stage_terminal": "终态", "gate_must": "必做 {id}:{text}",
               "gate_forbid": "禁止 {text}", "heading_gate": "清单",
               "gate_rule": "规则", "heading_flow_context": "流程",
               "flow_name": "名称 {cn}/{id}", "heading_state_machine": "全貌",
               "machine_state": "状态 {cn}", "machine_state_cur": "当前 {cn}",
               "machine_edge": "边 {cn}", "machine_edge_plain": "平边 {cn}",
               "heading_checks": "检查", "check_note": "备注"}
        self.assertEqual(lib.stage_blockp({"contract": {}, "tpl": tpl}), {"system": ""})
        out = lib.stage_blockp({"contract": c, "active": ["s"], "tpl": tpl})["system"]
        for s in ("阶段", "开始(s)", "下一步 结束", "必做 m:交", "禁止 跳", "规则"):
            self.assertIn(s, out)
        ctx = lib.flow_contextp({"contract": c, "active": [], "tpl": tpl,
                                "flow": {"id": "F", "cn": "流"},
                                "checks": [{"kind": "note"}]})
        for s in ("流程", "名称 流/F", "全貌", "边 结束", "检查", "备注"):
            self.assertIn(s, ctx["content"])
        self.assertEqual(ctx["checks"][0]["kind"], "note")
        empty = lib.flow_contextp({"contract": c, "active": [], "tpl": {},
                                  "flow": {}, "checks": []})
        self.assertEqual(empty["content"].strip(), "")

    def test_gaps_and_prompt_blocks(self):
        c = lib.stage_contractp({"states": [{"id": "s", "cn": "开始", "next": ["t"]},
                                            {"id": "t", "terminal": True}]})
        out = lib.stage_gapsp({"contract": c, "active": ["s"], "base": [{"path": "b"}],
                              "stage_alert": {"code": "E"}, "tpl": {
                                  "stage_not_terminal": "未终 {cn}/{id}",
                                  "stage_alert": "告警 {code}"}})
        self.assertEqual(len([g for g in out["missing"] if g.get("kind") == "stage"]), 1)
        gate = lib.stage_gapsp({"contract": c, "active": ["s"],
                                "base": [{"path": "旧阶段缺项"}],
                                "gate_alert": {"code": "forbidden_hit",
                                               "missing": ["done.m1"],
                                               "violations": ["终态没有真实写盘交付件"]},
                                "tpl": {"stage_alert": "告警 {code}"}})
        texts = [g.get("text") for g in gate["missing"]]
        self.assertIn("终态没有真实写盘交付件", texts)
        self.assertIn("done.m1", texts)
        self.assertNotIn("旧阶段缺项", texts, "具体门禁告警必须顶掉上一阶段旧缺项")
        self.assertEqual(lib.stage_gapsp({"contract": {}})["missing"], [])
        self.assertEqual(lib.prompt_blocks({"tpl": {}})["system"], "")
        out = lib.prompt_blocks({"text": "正文", "must_dos": ["甲"], "forbidden": ["乙"],
                                 "stage": "阶段", "tpl": {}})["system"]
        self.assertIn("- 甲", out)
        self.assertIn("- 乙", out)
        out = lib.prompt_blocks({"must_dos": ["甲"], "forbidden": ["乙"],
                                 "tpl": {"heading_must": "必做", "heading_forbidden": "禁止"}})["system"]
        self.assertIn("必做\n- 甲", out)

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

    def test_stage_transition_recorded_artifacts_and_duplicate_must(self):
        """本轮动作/写盘账本要并进证据；同一条 must 重复出现只记一次缺口。"""
        c = lib.stage_contractp({"states": [
            {"id": "a", "next": ["done"],
             "gate": {"must": [{"id": "dup"}, {"id": "dup"}]}},
            {"id": "done", "terminal": True}]})
        out = lib.stage_transitionp({
            "contract": c, "prev": "a", "nxt": "done",
            "recorded_artifacts": [{"path": "x.md"}, {"path": "x.md"}, "y.md", "y.md"]})
        self.assertEqual(out["code"], "checklist_unmet")
        self.assertEqual(out["missing"], ["dup"])
        # 空 id 的 must 不产生缺口；已勾选的同一 id 也不重复记
        c2 = lib.stage_contractp({"states": [
            {"id": "a", "next": ["done"],
             "gate": {"must": [{"id": ""}, {"id": "m"}]}},
            {"id": "done", "terminal": True}]})
        ok = lib.stage_transitionp({"contract": c2, "prev": "a", "nxt": "done",
                                    "checked": ["m"]})
        self.assertTrue(ok["ok"], ok)


class RecordsTest(unittest.TestCase):
    def test_bind_tools_and_position(self):
        out = lib.bind_tools({"items": [{"tools": ["a", "b"], "stages": [{"cn": "开"}, {}]}],
                              "disabled": ["b"], "kind": "roles"})["items"][0]
        self.assertEqual(out["tools_sum"], "1/2")
        self.assertEqual(out["tools_text"], "a")
        self.assertEqual(out["stage_text"], "开 → ")
        self.assertEqual(len(out["bound_tools"]), 2)
        self.assertEqual(lib.positionp({"tpl": {"position_missing": "无 {id}"}, "id": "x"}),
                         {"ok": False, "code": "not_found", "status": 404, "error": "无 x"})

    def test_positions_list_get_design_summary(self):
        roles = {"seed": {"roles": [{"id": "r1", "cn": "内置", "system": True,
                                     "tools": ["a"], "states": [{"id": "s"}]}, {}]},
                 "user": {"r2": {"id": "r2", "cn": "自建", "skill": "dead"},
                          "r3": {"id": "r3", "cn": "可停"},
                          "r4": {"id": "r4", "cn": "内部", "service": True}},
                 "skills": {"dead": {"status": "disabled"}},
                 "disabled_roles": ["r1", "r3"],
                 "tpl": {"label_disabled_project": "停", "label_enabled": "启",
                         "kind_missing": "缺 {kind}/{id}"}}
        out = lib.positionsp(roles)
        self.assertEqual(len(out["items"]), 2)
        by = {x["id"]: x for x in out["items"]}
        self.assertNotIn("r4", by, "service 岗位不应出现在岗位池")
        self.assertTrue(by["r1"]["locked"])
        self.assertFalse(by["r1"]["disabled"])
        self.assertEqual(by["r1"]["disabled_text"], "启")
        self.assertTrue(by["r3"]["disabled"])
        self.assertEqual(by["r3"]["disabled_text"], "停")
        rec = lib.getp({"seed": roles["seed"], "user": roles["user"],
                        "kind": "roles", "id": "r1"})
        self.assertTrue(rec["item"]["builtin"])
        self.assertEqual(lib.getp({"kind": "roles", "id": "none", "tpl": {"kind_missing": "缺"}})["status"],
                         404)
        self.assertEqual(lib.listp({"seed": {}, "kind": "tools"})["kind"], "tools")
        self.assertEqual(lib.designp({"tpl": {"id_required": "要 id"}})["code"], "missing_id")
        self.assertEqual(lib.designp({"kind": "roles", "id": "r1", "record": {"builtin": True},
                                      "fields": {"prompt": "x"},
                                      "tpl": {"builtin_role_protected": "保护"}})["code"],
                         "builtin_protected")
        out = lib.designp({"kind": "roles", "id": "r9", "record": {}, "fields": {"cn": "新"},
                           "now": "T"})
        self.assertEqual((out["id"], out["cn"], out["updated"]), ("r9", "新", "T"))
        sm = lib.summaryp({"seed": {"roles": [{"id": "a", "states": [{"id": "s"}]}]},
                           "user": {"roles": {"b": {"id": "b"}}},
                           "user_skills": {"s1": {}, "s2": "bad"}})
        self.assertEqual(sm["counts"], {"roles": 2, "flows": 1, "skills": 1})

    def test_prompt_and_checkp(self):
        nf = lib.promptp({"role": "r", "rec": {}})
        self.assertEqual(nf["code"], "no_prompt_file")
        self.assertEqual(nf["error"], "")
        self.assertEqual(lib.promptp({"role": "r", "rec": {"prompt_file": "p.md"},
                                      "text": "hi"})["prompt"], "hi")
        tpl = {"missing_any": "任一", "missing_contains": "包含", "missing_note": "备注"}
        out = lib.checkp({"rec": {"checks": [
            {"kind": "glob", "paths": ["a", "b"], "match": "any"},
            {"kind": "contains", "text": "x"},
            {"kind": "note", "min_len": 3}]},
            "files": [], "contents": {}, "notes": [], "tpl": tpl})
        self.assertEqual([m["kind"] for m in out["missing"]], ["glob", "contains", "note"])
        out = lib.checkp({"rec": {"checks": [{"kind": "glob", "paths": ["*.md"],
                                              "match": "any"}]},
                          "files": ["b.txt"], "tpl": {}})
        self.assertEqual(out["missing"][0]["reason"], "")
        out = lib.checkp({"rec": {"checks": [{"kind": "glob", "paths": ["a"]}]},
                          "files": [], "tpl": {}})
        self.assertEqual(out["missing"][0]["path"], "a")
        self.assertEqual(out["checked"], 1)
        ok = lib.checkp({"rec": {"checks": [
            {"kind": "glob", "paths": ["*.md"], "match": "any"},
            {"kind": "contains", "text": "结论"},
            {"kind": "note", "min_len": 2}]},
            "files": ["a.md"], "contents": {"a.md": "结论"},
            "notes": ["够了"]})
        self.assertEqual(ok["missing"], [])
        rec_ok = lib.positionp({"rec": {"id": "r", "cn": "岗", "checks": [
            {"kind": "glob", "paths": ["x"]}]}, "tpl": {}})
        self.assertEqual(rec_ok["must_outputs"], ["x"])

    def test_kind_file_prompt_path_save(self):
        self.assertEqual(lib.kind_file({"paths": {"record": "d/{kind}.yaml"}, "kind": "roles"}),
                         {"path": "d/roles.yaml"})
        self.assertEqual(lib.kind_file({}), {"path": ""})
        self.assertEqual(lib.prompt_path({"rec": {"prompt_module": "agent/sessions",
                                                  "prompt_file": "p.md"}}),
                         {"module": "agent/sessions", "path": "p.md"})
        self.assertEqual(lib.prompt_path({"rec": {"prompt_file": "p.md"},
                                          "paths": {"prompt": "x/{file}"}}),
                         {"module": "agent/library", "path": "x/p.md"})
        self.assertEqual(lib.prompt_path({}), {"module": "agent/library", "path": ""})
        self.assertEqual(lib.save_record({"user": {"a": {"id": "a"}},
                                          "rec": {"id": "a", "cn": "n"}})["value"]["a"]["cn"], "n")
        self.assertEqual(lib.save_record({"user": {}, "rec": {}})["value"], {})


class SkillTest(unittest.TestCase):
    def test_skills_list_status_uninstall(self):
        skills = {"s1": {"id": "s1", "cn": "甲", "role": "r1", "flow": "f1",
                         "tools": ["t1"], "status": "disabled", "builtin": False,
                         "created": "2"},
                  "s2": {"id": "s2", "cn": "乙", "builtin": True, "created": "1"}}
        roles = {"r1": {"cn": "岗位", "states": [{"id": "s"}]}}
        out = lib.skills_listp({"skills": skills, "roles": roles, "disabled": ["s1"],
                                "tpl": {"label_disabled": "停", "label_enabled": "启",
                                        "label_disabled_project": "项目停",
                                        "label_has_flow": "有", "label_no_flow": "无"}})
        row = out["items"][0]
        self.assertEqual((row["status_text"], row["disabled_text"], row["flow_text"]),
                         ("停", "项目停", "有"))
        self.assertEqual(row["tools"], "t1")
        self.assertFalse(lib.disabled_p({"skills": {}})["ids"])
        self.assertEqual(len(lib.skills_listp({"skills": {"bad": "x"}})["items"]), 0)
        self.assertEqual(lib.skill_statusp({"tpl": {"id_required": "id"}})["code"], "missing_id")
        self.assertEqual(lib.skill_statusp({"id": "s1", "record": {"builtin": True},
                                            "tpl": {"builtin_skill_protected": "保护"}})["code"],
                         "builtin_protected")
        self.assertEqual(lib.skill_statusp({"id": "s1", "record": {}, "status": "disabled",
                                            "now": "T"})["status"], "disabled")
        self.assertEqual(lib.skill_uninstallp({"tpl": {"id_required": "id"}})["code"], "missing_id")
        self.assertEqual(lib.skill_uninstallp({"id": "x", "tpl": {"skill_missing": "无 {id}"}})["code"],
                         "not_found")
        self.assertEqual(lib.skill_uninstallp({"id": "s2",
                                               "skills": skills,
                                               "tpl": {"builtin_skill_uninstall_protected": "保护"}})["code"],
                         "builtin_protected")
        removed = lib.skill_uninstallp({"id": "s1", "skills": skills, "roles": roles,
                                        "flows": {"f1": {}}, "tools": {"t1": {}, "t2": {"skill": "s1"}},
                                        "tpl": {}})
        self.assertEqual(removed["removed"], {"role": "r1", "flow": "f1", "tools": ["t1"]})
        self.assertEqual(removed["skills"], {"s2": skills["s2"]})
        self.assertEqual(removed["roles"], {})
        self.assertEqual(removed["flows"], {})
        self.assertEqual(removed["tools"], {})


if __name__ == "__main__":
    unittest.main()


class StageConditionsLayerTest(unittest.TestCase):
    """内环只看图与清单；交付件必须带真实文件在收尾复核，不能拿空列表误拒。"""

    def test_react_structural_check_skips_files(self):
        c = {"initial": "a", "by_id": {
            "a": {"next": ["b"], "gate": {"must": [{"id": "m1"}]},
                  "checks": [{"kind": "glob", "paths": ["docs/x.md"], "min_bytes": 1}]},
            "b": {"terminal": True}}}
        ok = lib.stage_transitionp({
            "contract": c, "prev": "a", "active": ["a"], "nxt": "b",
            "checked": ["m1"], "conditions": False})
        self.assertTrue(ok["ok"])
        strict = lib.stage_transitionp({
            "contract": c, "prev": "a", "active": ["a"], "nxt": "b",
            "checked": ["m1"]})
        self.assertEqual(strict["code"], "condition_unmet")


class MechanicalEdgeTest(unittest.TestCase):
    """机械边角：解析器/渲染器/红线预检的分支补面。"""

    def test_stage_slice_skips_non_dict_items(self):
        out = lib._stage_slice(["x", {"stage": "a"}, {"stage": ""}], "a")
        self.assertEqual([x.get("stage") for x in out], ["a", ""])

    def test_git_sub_global_options_variants(self):
        self.assertEqual(lib._git_sub(["git", "-C"]), ("", []))
        self.assertEqual(lib._git_sub([]), ("", []))
        self.assertEqual(lib._git_sub(["git", "-C", "/w", "checkout", "-b", "x"]),
                         ("checkout", ["-b", "x"]))
        self.assertEqual(lib._git_sub(["git", "--git-dir=/d", "status"]), ("status", []))

    def test_open_write_targets_edge_parsing(self):
        self.assertEqual(lib._open_write_targets("open("), [])
        self.assertEqual(lib._open_write_targets("f='a.txt'\nopen(f, 'w')"), ["a.txt"])
        self.assertEqual(lib._open_write_targets('g="b.txt"\nopen(g, "w")'), ["b.txt"])
        # 变量赋值引号未闭合：两个引号族都解析不到就记空串，不编造路径
        self.assertEqual(lib._open_write_targets("h='oops; open(h, \"w\")"), [""])
        # 读模式不是写目标；表达式既非字符串也非标识符时记空串
        self.assertEqual(lib._open_write_targets("f='a.txt'\nopen(f, 'r')"), [])
        self.assertEqual(lib._open_write_targets("open(obj.name, 'w')"), [""])

    def test_need_item_min_count_and_need_line_no_need(self):
        got = lib._need_item("g1", "t", {"artifact": True, "min_count": 2}, {})
        self.assertIn("min_count=2", got["need"])
        self.assertEqual(lib._need_line({"id": "x", "text": ""}, {}), "x")
        self.assertIn("fix:", lib._need_line({"id": "x", "need": "n"}, {}))

    def test_parallel_targets_both_merge_into_kept(self):
        c = {"initial": "a", "by_id": {
            "a": {"next": ["b", "c"]},
            "b": {"next": []},
            "c": {"next": []}}}
        # b 已在活跃集：并行目标里已有的不重复并入，缺的照补
        out = lib.stage_transitionp({"contract": c, "prev": ["a", "b"],
                                     "active": ["a", "b"], "nxt": ["b", "c"]})
        self.assertTrue(out["ok"], out)
        self.assertEqual(sorted(out["active"]), ["b", "c"])

    def test_condition_unmet_renders_artifact_and_contains(self):
        c = {"initial": "a", "by_id": {
            "a": {"next": ["b"],
                  "checks": [{"kind": "artifact", "min_bytes": 10, "min_count": 2},
                             {"kind": "contains", "text": "必需句"}]},
            "b": {}}}
        out = lib.stage_transitionp({"contract": c, "prev": "a", "active": ["a"], "nxt": "b"})
        self.assertFalse(out["ok"])
        self.assertEqual(out["code"], "condition_unmet")
        texts = " ".join(x["text"] for x in out["missing"])
        self.assertIn("artifact", texts)
        self.assertIn("必需句", texts)

    def test_forbiddenp_git_guard_skips_non_shell_tool(self):
        c = {"initial": "a", "by_id": {
            "a": {"next": [], "gate": {"hard": [{"kind": "git_guard", "text": "禁"}]}}}}
        out = lib.stage_forbiddenp({"contract": c, "stage": "a", "tool": "demo.echo",
                                    "commands": [], "artifacts": []})
        self.assertTrue(out["ok"], out)
        self.assertEqual(out["hits"], [])

    def test_stage_blockp_renders_evidence_command_hint(self):
        c = lib.stage_contractp({"states": [
            {"id": "a", "cn": "甲", "next": [],
             "gate": {"must": [{"id": "m1", "text": "T",
                                "evidence": {"command": "branch"}}]}}]})
        tpl = {"heading_stage": "阶段", "stage_current": "{cn}({id})",
               "heading_gate": "清单", "gate_must": "- {id} {text}"}
        out = lib.stage_blockp({"contract": c, "active": ["a"], "tpl": tpl})["system"]
        self.assertIn("run branch command", out)


class WorkspaceEvidenceTest(unittest.TestCase):
    """只读阶段“是否改了源码”的证据链：git 状态解析 → 阶段差集 → 状态机裁决。"""

    DATA = ["ai_new/modules/**/data/**/*"]

    def test_git_status_entries_parses_nul_format(self):
        # porcelain=v1 -z：NUL 分隔；改名/复制项是“新路径 NUL 旧路径”两段，只留新路径
        text = " M src/a b.c\0?? docs/new/\0RM n.cs\0o.cs\0!! ig.c\0MM src/x.py\0"
        self.assertEqual(lib.git_status_entries({"text": text})["entries"], [
            " M src/a b.c", "?? docs/new/", "RM n.cs", "!! ig.c", "MM src/x.py"])
        self.assertEqual(lib.git_status_entries({})["entries"], [])
        # 不足 4 字符的碎片（结尾空段、残片）直接丢弃
        self.assertEqual(lib.git_status_entries({"text": "\0ab\0abc\0"})["entries"], [])

    def test_workspace_changes_is_difference_minus_data_layer(self):
        out = lib.workspace_changes({
            "baseline": [" M ai_new/modules/agent/logs/data/index.yaml", "?? docs/qa/"],
            "current": [" M ai_new/modules/agent/logs/data/index.yaml", "?? docs/qa/",
                        " M src/app.cs", " M src/app.kt", "?? new/main.swift",
                        " M ai_new/modules/agent/logs/data/sessions/role-1.yaml",
                        "?? ai_new/modules/agent/secretary/data/idem/"],
            "exclude": self.DATA})
        self.assertEqual(out["changes"], ["new/main.swift", "src/app.cs", "src/app.kt"])
        # 基线里的状态项消失（被还原/提交）不算本阶段新改动
        self.assertEqual(lib.workspace_changes({
            "baseline": [" M a.cs"], "current": [], "exclude": self.DATA})["changes"], [])
        self.assertEqual(lib.workspace_changes({})["changes"], [])
        # 没给排除项：数据层也如实算变更，纯函数不内置任何路径
        self.assertEqual(lib.workspace_changes({
            "current": [" M ai_new/modules/x/data/i.yaml"], "exclude": []})["changes"],
            ["ai_new/modules/x/data/i.yaml"])
        # 路径分隔符不影响通配
        self.assertEqual(lib.workspace_changes({
            "current": [" M ai_new\\modules\\x\\data\\i.yaml"],
            "exclude": self.DATA})["changes"], [])
        # 进入阶段前已是“已修改”的文件：状态项不变，内容指纹变了才算改动
        same = {"baseline": [" M a.cs", "?? n.kt"], "base_fp": {"a.cs": "1" * 40, "n.kt": "2" * 40},
                "current": [" M a.cs", "?? n.kt"]}
        self.assertEqual(lib.workspace_changes(dict(same, cur_fp={
            "a.cs": "1" * 40, "n.kt": "2" * 40}))["changes"], [])
        self.assertEqual(lib.workspace_changes(dict(same, cur_fp={
            "a.cs": "1" * 40, "n.kt": "9" * 40}))["changes"], ["n.kt"])
        # 指纹里的数据层文件同样被排除；已经算在状态项差集里的不重复
        self.assertEqual(lib.workspace_changes({
            "current": [" M ai_new/modules/x/data/i.yaml", "?? s.cs"],
            "cur_fp": {"ai_new/modules/x/data/i.yaml": "3" * 40, "s.cs": "4" * 64},
            "exclude": self.DATA})["changes"], ["s.cs"])

    def test_transition_echoes_unchecked_evidence(self):
        c = lib.stage_contractp({"states": [
            {"id": "u", "next": ["i"],
             "gate": {"hard": [{"kind": "no_code_write", "text": "只读红线"}]}},
            {"id": "i", "next": ["v"],
             "gate": {"hard": [{"kind": "no_code_write", "text": "验收红线"}]}},
            {"id": "v", "terminal": True}]})
        # git 不可用：不判违规，但如实带 unchecked，不冒充“已核实未改”
        out = lib.stage_transitionp({"contract": c, "prev": "u", "nxt": "i",
                                     "changes_unchecked": "git_unavailable"})
        self.assertTrue(out["ok"], out)
        self.assertEqual(out["unchecked"], ["no_code_write:git_unavailable"])
        self.assertEqual(lib.stage_transitionp({"contract": c, "prev": "u", "nxt": "i"})["unchecked"], [])
        hit = lib.stage_transitionp({"contract": c, "prev": "u", "nxt": "i",
                                     "changes": ["Program.cs", " "], "changes_unchecked": "x"})
        self.assertEqual(hit["code"], "forbidden_hit")
        self.assertEqual(hit["violations"], ["只读红线"])
        self.assertEqual(hit["unchecked"], ["no_code_write:x"])
        # changes 只属于当前阶段：多跳经过的中间态不拿它当证据
        jump = lib.stage_transitionp({"contract": c, "prev": "u", "nxt": "v",
                                      "changes": ["Program.cs"]})
        self.assertEqual(jump["violations"], ["只读红线"])
        # 类型不对的输入按“没有证据”处理，不抛错也不当成有改动
        for bad in ("src/a.cs", {"a": 1}, 3):
            self.assertTrue(lib.stage_transitionp({
                "contract": c, "prev": "u", "nxt": "i", "changes": bad})["ok"])

    def test_hash_paths_skips_deleted_unmerged_and_dirs(self):
        pick = lib.git_hash_paths({"entries": [
            " M a.cs", "?? b.swift", "M  c.kt", "AM d.rb", " D gone.c", "D  staged.c",
            "UU conflict.c", "?? dir/", "!! ignored.log", "ab"]})["paths"]
        self.assertEqual(pick, ["a.cs", "b.swift", "c.kt", "d.rb"])
        self.assertEqual(lib.git_hash_paths({})["paths"], [])

    def test_fingerprints_must_line_up_with_paths(self):
        same = {"baseline": [" M a.cs", "?? n.kt"],
                "base_fp": {"a.cs": "1" * 40, "n.kt": "2" * 40},
                "current": [" M a.cs", "?? n.kt"]}
        sha = ["1" * 40, "2" * 64]
        self.assertEqual(lib.git_fingerprints(
            {"paths": ["a.cs", "b d.kt"], "text": sha[0] + "\n" + sha[1] + "\n"}),
            {"fingerprints": {"a.cs": sha[0], "b d.kt": sha[1]}})
        self.assertEqual(lib.git_fingerprints({"paths": [], "text": ""}), {"fingerprints": {}})
        # 行数对不上 / 不是十六进制 / 长度不对：整表作废回 None，不把错位的指纹当证据，
        # 也不能回空表（空表会被读成“内容都没变”）
        for text in (sha[0] + "\n", sha[0] + "\n" + sha[1] + "\n" + "3" * 40 + "\n",
                     sha[0] + "\n" + "z" * 40, sha[0] + "\n" + "1" * 39, "garbage\n"):
            self.assertIsNone(lib.git_fingerprints({"paths": ["a.cs", "b.kt"], "text": text})[
                "fingerprints"])
        self.assertEqual(lib.git_fingerprints({})["fingerprints"], {})
        # 没采到指纹（None）时只比状态项；调用方负责别把“未采”当成“已核”
        self.assertEqual(lib.workspace_changes(dict(same, cur_fp=None))["changes"], [])


class BranchEvidenceTest(unittest.TestCase):
    """分支证据：只认仓库真实状态，不认命令行字符串。"""

    def test_git_branch_parses_abbrev_ref(self):
        self.assertEqual(lib.git_branch({"text": "T-20261206-0001-feat\n"}),
                         {"branch": "T-20261206-0001-feat", "detached": False})
        # 游离头、空输出、git 报错文本、带空格的行都不是分支名
        self.assertEqual(lib.git_branch({"text": "HEAD\n"}), {"branch": "", "detached": True})
        self.assertEqual(lib.git_branch({"text": ""}), {"branch": "", "detached": False})
        self.assertEqual(lib.git_branch({"text": "fatal: not a git repository\n"}),
                         {"branch": "", "detached": False})
        self.assertEqual(lib.git_branch({}), {"branch": "", "detached": False})
        # 多行只取第一行
        self.assertEqual(lib.git_branch({"text": "T-1-a\nnoise\n"}),
                         {"branch": "T-1-a", "detached": False})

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

    def test_must_branch_evidence_accepts_existing_branch(self):
        c = {"initial": "b", "by_id": {
            "b": {"cn": "建分支", "next": ["i"], "checks": [],
                  "gate": {"must": [{"id": "b.m1", "text": "拉特性分支",
                                     "evidence": {"command": "branch"}}]}},
            "i": {"cn": "实现", "next": [], "checks": [], "terminal": True}}}
        base = {"contract": c, "prev": "b", "nxt": "i", "checked": ["b.m1"],
                "called_tools": [], "artifacts": [], "commands": [],
                "main_branches": ["master"], "ticket": "T-20261206-0001"}
        # 分支早已存在：本阶段没有再敲 checkout -b，证据仍然成立
        self.assertTrue(lib.stage_transitionp(dict(base, branch="T-20261206-0001-feat"))["ok"])
        # 命令证据只认 ok is True：失败的 checkout -b 不能当“已建分支”
        failed = lib.stage_transitionp(dict(base, commands=[
            {"argv": ["git", "checkout", "-b", "feat"], "ok": False}]))
        self.assertFalse(failed["ok"])
        self.assertEqual(failed["missing"], ["b.m1"])
        # 不在工作分支上：m1 交不出证据，迁移被拒
        out = lib.stage_transitionp(dict(base, branch="master"))
        self.assertFalse(out["ok"])
        self.assertEqual(out["code"], "checklist_unmet")
        self.assertEqual(out["missing"], ["b.m1"])

    def test_command_evidence_kinds_are_the_declared_ones(self):
        """表与实现同源：声明的每种 command 证据都能被实现识别，未声明的不会被误认。"""
        ok = {"branch": ["git", "checkout", "-b", "x"],
              "write": ["python3", "-c", "open('a.py','w')"],
              "commit": ["git", "commit", "-m", "x"]}
        for kind in lib.COMMAND_EVIDENCE_KINDS:
            self.assertTrue(lib._is_command_evidence(ok[kind], kind), kind)
        self.assertEqual(set(lib.COMMAND_EVIDENCE_KINDS), set(ok))
        self.assertFalse(lib._is_command_evidence(["git", "commit", "-m", "x"], "deploy"))
        self.assertFalse(lib._is_command_evidence([], ""))
        self.assertEqual(set(lib.EVIDENCE_KINDS), {"tool", "artifact", "command"})
