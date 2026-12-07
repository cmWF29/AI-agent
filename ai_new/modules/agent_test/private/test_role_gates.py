"""岗位门禁契约测试：种子岗位/流程的清单完整性、唯一性、渲染一致性与迁移门禁。

覆盖：
- 每个非 ref 状态都有 gate，must 带稳定唯一 id、text 可执行可留证据，forbid 非空且具体；
- must id 全库唯一；提示词渲染出的清单与 gate 数据一致；
- 端到端桩验证：缺清单拒迁、交齐才迁、violations 拒迁；
- todo 工具在每个状态白名单内；ref 子流程契约正确展开。
"""
from __future__ import annotations

import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from ai_new.modules.agent.library.private import _pure as P  # noqa: E402

DATA = ROOT / "ai_new/modules/agent/library/data"
ID_RE = re.compile(r"^[a-z0-9]+(\.[a-z0-9]+)*\.m[0-9]+$")
# 空话词：清单条目不得用这类不可执行的措辞。
VAGUE = ("认真", "充分", "尽量", "积极", "努力", "大力", "多多")


def _load_seed():
    seed = yaml_safe_load(DATA / "seed.yaml")
    tpl = yaml_safe_load(DATA / "messages.yaml")
    return seed, tpl


def yaml_safe_load(path: Path):
    import yaml
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _iter_states(states):
    stack = list(states or [])
    while stack:
        s = stack.pop(0)
        yield s
        stack.extend(s.get("children") or [])


def _records(seed):
    """展开后的岗位与流程记录表（种子盖覆盖层后的生效形状）。"""
    roles = P._records({"seed": seed, "user": {}, "kind": "roles"})
    flows = P._records({"seed": seed, "user": {}, "kind": "flows"})
    return roles, flows


class RoleGatesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.seed, cls.tpl = _load_seed()
        cls.roles, cls.flows = _records(cls.seed)
        cls.refs = P.stage_refsp({"seed": cls.seed, "flows": {}})["refs"]

    # ---- 形状与完整性 ----

    def _gate_states(self, rec):
        return [s for s in _iter_states(rec.get("states") or []) if not s.get("ref")]

    def test_gate_present_must_and_forbid_well_formed(self):
        bad = []
        for rid, rec in list(self.roles.items()) + list(self.flows.items()):
            for s in self._gate_states(rec):
                gate = s.get("gate") or {}
                must = gate.get("must") or []
                forbid = gate.get("forbid") or []
                if not must:
                    bad.append("%s/%s: 缺 must" % (rid, s["id"]))
                if not forbid:
                    bad.append("%s/%s: 缺 forbid" % (rid, s["id"]))
                for m in must:
                    mid = str((m or {}).get("id") or "")
                    text = str((m or {}).get("text") or "").strip()
                    if not ID_RE.match(mid):
                        bad.append("%s/%s: must id 形状非法: %s" % (rid, s["id"], mid))
                    if len(text) < 8:
                        bad.append("%s/%s: must text 过短/为空: %r" % (rid, s["id"], text))
                    if any(w in text for w in VAGUE):
                        bad.append("%s/%s: must 含空话措辞: %r" % (rid, s["id"], text))
                for f in forbid:
                    if not str(f or "").strip():
                        bad.append("%s/%s: forbid 有空条目" % (rid, s["id"]))
        self.assertEqual(bad, [], "门禁形状问题: %s" % bad)

    def test_must_ids_unique_across_library(self):
        ids = []
        for rid, rec in list(self.roles.items()) + list(self.flows.items()):
            for s in self._gate_states(rec):
                for m in (s.get("gate") or {}).get("must") or []:
                    ids.append(m["id"])
        dup = sorted({x for x in ids if ids.count(x) > 1})
        self.assertEqual(dup, [], "must id 重复: %s" % dup)
        self.assertGreater(len(ids), 0, "没有任何 must 清单条目")

    def test_mirror_files_match_seed(self):
        """覆盖层镜像必须由种子派生：roles.yaml/flows.yaml 与 seed 深一致，防双源漂移。"""
        roles_mirror = yaml_safe_load(DATA / "roles.yaml")
        flows_mirror = yaml_safe_load(DATA / "flows.yaml")
        self.assertEqual(roles_mirror, {r["id"]: r for r in self.seed["roles"]})
        self.assertEqual(flows_mirror, {f["id"]: f for f in self.seed["flows"]})

    def test_todo_in_every_state_tools(self):
        misses = []
        for rid, rec in list(self.roles.items()) + list(self.flows.items()):
            for s in self._gate_states(rec):
                tools = s.get("tools")
                if isinstance(tools, list) and "todo" not in tools:
                    misses.append("%s/%s" % (rid, s["id"]))
        self.assertEqual(misses, [], "这些状态白名单漏了 todo: %s" % misses)

    def test_session_recall_in_every_state_tools(self):
        """回溯是通用只读能力，不能只在个别阶段可用，否则压缩后就会缺证据。"""
        misses = []
        for rid, rec in list(self.roles.items()) + list(self.flows.items()):
            # compressor 是平台内部岗位，只读工作记忆、不持有任何业务工具，
            # 因此不参与“每个业务角色都能回溯”的约束。
            if rid == "compressor":
                continue
            base = rec.get("tools")
            if isinstance(base, list) and "session_recall" not in base:
                misses.append("%s/role" % rid)
            for s in self._gate_states(rec):
                tools = s.get("tools")
                if isinstance(tools, list) and "session_recall" not in tools:
                    misses.append("%s/%s" % (rid, s["id"]))
        self.assertEqual(misses, [], "这些处缺 session_recall: %s" % misses)

    # ---- 渲染一致性 ----

    def _contract(self, rec):
        return P.stage_contractp({
            "states": rec.get("states"),
            "refs": self.refs,
            "checks": rec.get("checks"),
        })

    def test_rendered_checklist_matches_gate_data(self):
        for rid, rec in list(self.roles.items()) + list(self.flows.items()):
            contract = self._contract(rec)
            if not contract["states"]:
                continue
            active = [contract["initial"]]
            active_rec = contract["by_id"][contract["initial"]]
            out = P.flow_contextp({
                "contract": contract,
                "flow": {"id": rec["id"], "cn": rec.get("cn") or ""},
                "checks": rec.get("checks"),
                "active": active,
                "tpl": self.tpl,
            })
            content = out["content"]
            gate = active_rec.get("gate") or {}
            for m in gate.get("must") or []:
                self.assertIn(m["id"], content,
                              "%s: must id %s 未进渲染清单" % (rid, m["id"]))
                self.assertIn(m["text"], content,
                              "%s: must text 未进渲染清单: %r" % (rid, m["text"]))
            for tool in gate.get("required_tools") or []:
                self.assertIn("动作门禁", content)
                self.assertIn(tool, content)
            for f in gate.get("forbid") or []:
                self.assertIn(str(f), content,
                              "%s: forbid 未进渲染清单: %r" % (rid, f))
            block = P.stage_blockp({"contract": contract, "active": active, "tpl": self.tpl})
            for m in gate.get("must") or []:
                self.assertIn(m["id"], block["system"],
                              "%s: must id %s 未进 stage_block" % (rid, m["id"]))
            for tool in gate.get("required_tools") or []:
                self.assertIn(tool, block["system"],
                              "%s: required tool %s 未进 stage_block" % (rid, tool))

    # ---- 迁移门禁：缺清单拒迁 / 交齐才迁 / violations 拒迁 ----

    def _enforce(self, rec, src, dst):
        contract = self._contract(rec)
        checked = [m["id"] for s in self._gate_states(rec)
                   for m in (s.get("gate") or {}).get("must") or []
                   if s["id"] == src]
        tools = [m["evidence"]["tool"] for s in self._gate_states(rec)
                 for m in (s.get("gate") or {}).get("must") or []
                 if s["id"] == src and (m.get("evidence") or {}).get("tool")]
        arts = [{"path": "docs/probe.md", "size": 80}]
        # 1) 无真实动作证据拒迁（checklist 自证不再算数）
        miss = P.stage_transitionp({"contract": contract, "prev": src, "nxt": dst})
        self.assertFalse(miss["ok"])
        self.assertEqual(miss["code"], "checklist_unmet")
        self.assertEqual(sorted(miss["missing"]), sorted(checked))
        # 2) 真实动作/写盘证据齐了才迁
        ok = P.stage_transitionp({"contract": contract, "prev": src, "nxt": dst,
                                  "called_tools": tools, "artifacts": arts,
                                  "checked": checked})
        self.assertTrue(ok["ok"])
        self.assertEqual(ok["stage"], dst)
        # 3) violations 拒迁
        vio = P.stage_transitionp({"contract": contract, "prev": src, "nxt": dst,
                                   "called_tools": tools, "artifacts": arts,
                                   "checked": checked, "violations": ["直接改了业务代码"]})
        self.assertFalse(vio["ok"])
        self.assertEqual(vio["code"], "forbidden_hit")

    def test_developer_transition_gate(self):
        self._enforce(self.roles["developer"], "understand", "branch")

    def test_developer_understand_can_inspect_repo(self):
        """理解阶段必须能读真实仓库，否则只能对着交付件空转。"""
        states = {s["id"]: s for s in _iter_states(self.roles["developer"]["states"])}
        self.assertIn("shell", states["understand"].get("tools") or [])

    def test_requirement_owner_transition_gate(self):
        self._enforce(self.flows["requirement-owner"], "req.intake", "req.structure")

    def test_pm_starts_at_req_intake_and_intake_tools_are_scoped(self):
        """PM 不再有 owner 包装态：直接从需求受理起步，受理阶段拿不到派单工具。"""
        contract = self._contract(self.roles["pm"])
        self.assertEqual(contract["initial"], "req.intake")
        self.assertNotIn("owner", contract["by_id"])
        self.assertEqual(contract["by_id"]["req.intake"]["next"], ["req.structure"])
        self.assertEqual(contract["terminals"], ["req.close"])
        # 受理阶段只能做受理动作：role_spawn/role_task 不在授权清单
        tools = P.stage_toolsp({"contract": contract, "active": ["req.intake"],
                                "items": [{"name": n} for n in
                                          ("ticket_read_doc", "ticket_note", "todo",
                                           "artifact_write", "role_spawn", "role_task", "ticket_close")]})
        names = [t["name"] for t in tools["items"]]
        self.assertNotIn("role_spawn", names)
        self.assertNotIn("role_task", names)
        self.assertNotIn("ticket_close", names)
        self.assertIn("ticket_read_doc", names)
        # 新会话还没写 meta.stage 时，工具裁剪必须从契约 initial 起步
        first = P.stage_toolsp({"contract": contract, "items": [{"name": n} for n in
                                 ("ticket_read_doc", "role_spawn", "ticket_close")]})
        self.assertEqual([t["name"] for t in first["items"]], ["ticket_read_doc"])
        # 多跳仍允许，但中间态 must 一个不能少
        skip = P.stage_transitionp({"contract": contract, "prev": "req.intake",
                                    "nxt": "req.close"})
        self.assertFalse(skip["ok"])
        self.assertEqual(skip["code"], "checklist_unmet")

    def test_pm_close_requires_ticket_close_tool(self):
        """req.close 的动作门禁由状态机数据声明：没真调 ticket_close 就 finish 不通过。"""
        contract = self._contract(self.roles["pm"])
        gate = contract["by_id"]["req.close"]["gate"]
        self.assertEqual(gate.get("required_tools"), ["ticket_close"])
        self.assertTrue(gate.get("stay_gate"))
        block = P.stage_blockp({"contract": contract, "active": ["req.close"],
                                "tpl": self.tpl})["system"]
        self.assertIn("动作门禁", block)
        self.assertIn("ticket_close", block)
        # 模板缺动作门禁词条时不能抛错，渲染层静默跳过。
        bare = P.stage_blockp({"contract": contract, "active": ["req.close"],
                               "tpl": {}})["system"]
        self.assertNotIn("动作门禁", bare)
        checked = [m["id"] for m in gate.get("must") or []]
        miss = P.stage_transitionp({"contract": contract, "prev": "req.close",
                                    "nxt": "req.close", "checked": checked})
        self.assertFalse(miss["ok"])
        self.assertEqual(miss["code"], "checklist_unmet")
        self.assertIn("tool:ticket_close", miss["missing"])
        ok = P.stage_transitionp({"contract": contract, "prev": "req.close",
                                  "nxt": "req.close", "checked": checked,
                                  "called_tools": ["ticket_close"],
                                  "artifacts": [{"path": "docs/pm/plan.md", "size": 120}]})
        self.assertTrue(ok["ok"])
        self.assertEqual(ok["stage"], "req.close")

    # ---- skill-decomposer 第五批：全过程状态机与同源校验 ----

    DECOMPOSER_NEXT = {
        "sd.intake": ["sd.env", "sd.reject"],
        "sd.env": ["sd.deps", "sd.reject"],
        "sd.deps": ["sd.install", "sd.analyze"],
        "sd.install": ["sd.deps", "sd.analyze"],
        "sd.analyze": ["sd.roles"],
        "sd.roles": ["sd.tools"],
        "sd.tools": ["sd.flow"],
        "sd.flow": ["sd.verify"],
        "sd.verify": ["sd.roles", "sd.tools", "sd.flow", "sd.deliver"],
        "sd.deliver": [],
        "sd.reject": [],
    }

    def test_skill_decomposer_contract_and_transitions(self):
        dec = self.roles["skill-decomposer"]
        states = self._gate_states(dec)
        ids = [s["id"] for s in states]
        self.assertEqual(ids, list(self.DECOMPOSER_NEXT.keys()),
                         "拆解者状态链与契约不一致")
        by = {s["id"]: s for s in states}
        for sid, nxt in self.DECOMPOSER_NEXT.items():
            self.assertEqual(by[sid]["next"], nxt, "%s 迁移边不符" % sid)
        # 分支/回退条件必须落 when：缺依赖→install；install 失败→回 deps；
        # verify 不通过→回 roles/tools/flow；包非法→reject 终态。
        deps = by["sd.deps"]
        self.assertIn("缺失", deps["when"]["sd.install"])
        install = by["sd.install"]
        self.assertIn("失败", install["when"]["sd.deps"])
        verify = by["sd.verify"]
        self.assertIn("回退", verify["when"]["sd.roles"])
        self.assertIn("回退", verify["when"]["sd.tools"])
        self.assertIn("回退", verify["when"]["sd.flow"])
        self.assertIn("全过", verify["when"]["sd.deliver"])
        self.assertTrue(by["sd.reject"].get("terminal"))
        self.assertTrue(by["sd.deliver"].get("terminal"))
        # 必备门禁主题逐条可核对：来源/版本/许可证、环境探测、依赖比对、隔离锁版本、
        # 拆解结构、岗位/工具/流程登记、自检契约/引用/幂等、交付清单/审计/引用位置。
        must_text = " ".join(
            m["text"] for s in states for m in (s.get("gate") or {}).get("must") or [])
        for kw in ("许可证", "运行时", "requirements", "隔离", "验收",
                   "schema", "幂等", "审计", "引用位置"):
            self.assertIn(kw, must_text, "拆解者 must 缺主题: %s" % kw)
        install_forbid = (by["sd.install"].get("gate") or {}).get("forbid") or []
        for kw in ("提权", "拼命令", "锁版本", "脚本"):
            self.assertTrue(any(kw in f for f in install_forbid),
                            "install forbid 缺具体动作: %s" % kw)

    def test_prompts_are_prose_without_duplicated_checklist(self):
        """提示词只写 prose：不得复制 gate 清单（must id / 待办勾选框）。"""
        import re as _re
        prompts = sorted((DATA / "prompts" / "roles").glob("*.md"))
        prompts.append(ROOT / "ai_new/modules/agent/sessions/data/prompts/pm.md")
        id_pat = _re.compile(r"[a-z0-9]+(?:\.[a-z0-9]+)*\.m\d+")
        for path in prompts:
            if not path.exists():
                continue
            text = path.read_text(encoding="utf-8")
            self.assertFalse(id_pat.search(text),
                             "%s 复制了门禁 must id" % path.name)
            self.assertNotIn("- [ ]", text, "%s 内嵌了待办勾选清单" % path.name)

    def test_gate_must_is_the_single_checklist_source(self):
        """记录里不得另挂一份手写 todos 清单；强制清单只来自 gate.must。"""
        for rid, rec in list(self.roles.items()) + list(self.flows.items()):
            self.assertNotIn("todos", rec, "%s 另挂了待办清单字段" % rid)
            for s in self._gate_states(rec):
                gate = s.get("gate") or {}
                must_ids = [m["id"] for m in gate.get("must") or []]
                self.assertEqual(len(must_ids), len(set(must_ids)),
                                 "%s/%s must id 重复" % (rid, s["id"]))

    # ---- ref 子流程展开 ----

    # ---- 非 Python 项目流转回归（AC5）：源码改动只认 git 变更集，不看语言后缀 ----

    DATA_EXCLUDE = ["ai_new/modules/**/data/**/*"]
    GIT_ID = ["-c", "user.name=t", "-c", "user.email=t@example.com"]

    def _git(self, repo, *args):
        """真实 git 输出，不手写状态字符串。"""
        return subprocess.run(["git", "-C", str(repo)] + list(args), capture_output=True,
                              check=True).stdout.decode("utf-8")

    def _repo(self, files):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        repo = Path(tmp.name)
        for rel, text in files.items():
            target = repo / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8")
        self._git(repo, "init", "-q")
        self._git(repo, *self.GIT_ID, "add", "-A")
        self._git(repo, *self.GIT_ID, "commit", "-q", "-m", "base")
        return repo

    def _snapshot(self, repo):
        """与 react 采集同口径：状态项（未跟踪文件逐个列）+ 变更文件的内容指纹。"""
        entries = P.git_status_entries({"text": self._git(
            repo, "status", "--porcelain=v1", "-z", "--untracked-files=all")})["entries"]
        paths = P.git_hash_paths({"entries": entries})["paths"]
        prints = ""
        if paths:
            prints = subprocess.run(
                ["git", "-C", str(repo), "hash-object", "--stdin-paths"],
                input="\n".join(paths).encode("utf-8"), capture_output=True,
                check=True).stdout.decode("utf-8")
        return {"entries": entries, "fingerprints": P.git_fingerprints(
            {"paths": paths, "text": prints})["fingerprints"]}

    def _changes(self, repo, baseline):
        now = self._snapshot(repo)
        return P.workspace_changes({
            "baseline": baseline["entries"], "current": now["entries"],
            "base_fp": baseline["fingerprints"], "cur_fp": now["fingerprints"],
            "exclude": self.DATA_EXCLUDE})["changes"]

    def _at(self, contract, stage, tool, **kw):
        """动作点预检：这个动作在当前阶段能不能执行。"""
        return P.stage_forbiddenp(dict({"contract": contract, "stage": stage, "tool": tool}, **kw))

    def _move(self, contract, rid, src, dst, repo, baseline, cmds, **extra):
        """阶段迁移：清单/工具/命令证据按种子声明交齐，工作区变更按真实 git 差集带入。"""
        gate = self._state(rid, src).get("gate") or {}
        must = gate.get("must") or []
        tools = [(m.get("evidence") or {}).get("tool") for m in must]
        return P.stage_transitionp(dict({
            "contract": contract, "prev": src, "nxt": dst,
            "checked": [m["id"] for m in must],
            "called_tools": [t for t in tools if t] + ["shell"],
            "artifacts": [{"path": "docs/probe.md", "size": 80}],
            "commands": cmds, "todos": [1] if gate.get("todo_min") else [],
            "changes": self._changes(repo, baseline),
            "main_branches": ["master", "main"], "ticket": "T-1"}, **extra))

    def _branch(self, repo):
        return subprocess.run(["git", "-C", str(repo), "rev-parse", "--abbrev-ref", "HEAD"],
                              capture_output=True, check=True).stdout.decode("utf-8").strip()

    def _state(self, rid, sid):
        return {s["id"]: s for s in self._gate_states(self.roles[rid])}[sid]

    def test_existing_branch_satisfies_branch_gate(self):
        """分支证据死锁回归：分支早已存在（续跑/多棒/人工预建），不敲 checkout -b 也要能过。

        证据看仓库当前分支：在含工单号的特性分支上成立；站在主干上交不出 m1。
        """
        repo = self._repo({"src/main.c": "int main(void){return 0;}\n"})
        dev = self._contract(self.roles["developer"])
        base = self._snapshot(repo)
        out = self._move(dev, "developer", "understand", "branch", repo, base, [], conditions=False)
        self.assertTrue(out["ok"], out)
        # 分支在进入 branch 阶段之前就存在，本段没有任何建分支命令
        self._git(repo, "checkout", "-q", "-b", "T-1-existing")
        base = self._snapshot(repo)
        out = self._move(dev, "developer", "branch", "implement", repo, base, [],
                         conditions=False, branch=self._branch(repo))
        self.assertTrue(out["ok"], out)
        # 对照：同样的空命令序列，站在主干上交不出 branch.m1
        self._git(repo, "checkout", "-q", "master")
        base = self._snapshot(repo)
        out = self._move(dev, "developer", "branch", "implement", repo, base, [],
                         conditions=False, branch=self._branch(repo))
        self.assertFalse(out["ok"], out)
        self.assertIn("developer.branch.m1", out.get("missing") or [])

    def test_c_project_flows_through_developer_and_tester(self):
        self._assert_language_flow(
            files={"src/main.c": "int main(void){return 0;}\n",
                   "include/util.h": "#define N 1\n",
                   "Makefile": "all:\n\tcc -o app src/main.c\n"},
            edit="src/main.c", probe="src/util.c", build=["make", "-n"],
            test_cmd=["make", "-n", "test"], doc="docs/snapshot.c")

    def test_csharp_project_flows_through_developer_and_tester(self):
        self._assert_language_flow(
            files={"src/Program.cs": "class Program { static void Main() {} }\n",
                   "lib/Util.cs": "static class Util {}\n",
                   "app.sln": "solution\n"},
            edit="src/Program.cs", probe="lib/Extra.cs", build=["dotnet", "build", "--no-restore"],
            test_cmd=["dotnet", "test", "--no-build"], doc="docs/snapshot.cs")

    def _assert_language_flow(self, files, edit, probe, build, test_cmd, doc):
        repo = self._repo(files)
        dev = self._contract(self.roles["developer"])
        tester = self._contract(self.roles["tester"])
        base = self._snapshot(repo)
        self.assertEqual(base, {"entries": [], "fingerprints": {}})
        # developer.understand（no_code_write）：读源码、把源码快照写进工单 docs 都不算改码；
        # 明确的 shell 写动作仍然当场拦。
        self.assertTrue(self._at(dev, "understand", "shell", argv=["grep", "-n", "main", edit])["ok"])
        snapshot = self._at(dev, "understand", "artifact_write", path=doc)
        self.assertTrue(snapshot["ok"], snapshot)
        self.assertFalse(self._at(dev, "understand", "shell", argv=["sed", "-i", "s/a/b/", edit])["ok"])
        out = self._move(dev, "developer", "understand", "branch", repo, base, [], conditions=False)
        self.assertTrue(out["ok"], out)
        # developer.branch：拉特性分支不产生工作区变更
        self._git(repo, "checkout", "-q", "-b", "T-1-lang")
        base = self._snapshot(repo)
        out = self._move(dev, "developer", "branch", "implement", repo, base,
                         [{"stage": "branch", "ok": True,
                           "argv": ["git", "checkout", "-b", "T-1-lang"]}], conditions=False)
        self.assertTrue(out["ok"], out)
        # developer.implement：改非 Python 源码是本职；git 状态如实反映
        target = repo / edit
        target.write_text(target.read_text(encoding="utf-8") + "/* edited */\n", encoding="utf-8")
        self.assertEqual(self._changes(repo, base), [edit])
        base = self._snapshot(repo)
        self.assertEqual(list(base["fingerprints"]), [edit])
        out = self._move(dev, "developer", "implement", "verify", repo, base,
                         [{"stage": "implement", "ok": True,
                           "argv": ["python3", "-c", "open('%s','a').write('x')" % edit]}],
                         conditions=False)
        self.assertTrue(out["ok"], out)
        # developer.verify（no_code_write）：跑构建/测试不算改码；基线里已有的改动不算新改动
        self.assertTrue(self._at(dev, "verify", "shell", argv=build)["ok"])
        self.assertEqual(self._changes(repo, base), [])
        out = self._move(dev, "developer", "verify", "deliver", repo, base,
                         [{"stage": "verify", "ok": True, "argv": build}], conditions=False)
        self.assertTrue(out["ok"], out)
        # deliver：岗位报告存在且非空即达标，不看项目语言
        self.assertEqual(P._check_missing(self.roles["developer"]["checks"],
                                          ["docs/dev/report.md"], {}, self.tpl, None,
                                          {"docs/dev/report.md": 120}, None), [])
        # verify 里再动源码：任何语言都算改码，迁移当场拒绝（违规文本是种子里的规则文本）
        (repo / probe).write_text("touched\n", encoding="utf-8")
        self.assertEqual(self._changes(repo, base), [probe])
        out = self._move(dev, "developer", "verify", "deliver", repo, base, [], conditions=False)
        self.assertEqual(out["code"], "forbidden_hit")
        self.assertEqual(out["violations"], ["越权写了代码文件"])
        (repo / probe).unlink()
        # tester.design / tester.run（no_code_write）：跑被测项目的测试命令、写测试文档都不算改码
        tbase = self._snapshot(repo)
        self.assertTrue(self._at(tester, "design", "shell", argv=test_cmd)["ok"])
        snapshot = self._at(tester, "design", "artifact_write", path="tests/snapshot.py")
        self.assertTrue(snapshot["ok"], snapshot)
        out = self._move(tester, "tester", "design", "run", repo, tbase, [], conditions=False)
        self.assertTrue(out["ok"], out)
        out = self._move(tester, "tester", "run", "report", repo, tbase,
                         [{"stage": "run", "ok": True, "argv": test_cmd}], conditions=False)
        self.assertTrue(out["ok"], out)
        self.assertEqual(P._check_missing(self.roles["tester"]["checks"],
                                          ["tests/report.md"], {}, self.tpl, None,
                                          {"tests/report.md": 120}, None), [])
        # tester 在只读阶段动了被测源码：状态项没变（进阶段前已是“已修改”），靠内容指纹抓到
        (repo / edit).write_text("patched by tester\n", encoding="utf-8")
        self.assertEqual(tbase["entries"], self._snapshot(repo)["entries"])
        self.assertEqual(self._changes(repo, tbase), [edit])
        out = self._move(tester, "tester", "design", "run", repo, tbase, [], conditions=False)
        self.assertEqual(out["code"], "forbidden_hit")
        self.assertEqual(out["violations"], ["越权写了代码文件"])
    def test_ref_flow_expands_into_contract(self):
        pm = self._contract(self.roles["pm"])
        self.assertEqual(pm["initial"], "req.intake")
        self.assertIn("req.intake", [s["path"] for s in pm["states"]])
        self.assertEqual(pm["terminals"], ["req.close"])
        ops = self._contract(self.roles["ops"])
        self.assertIn("health.ops.diagnose", [s["path"] for s in ops["states"]])
        self.assertIn("requirement-owner", self.refs)
        self.assertIn("ticket-health", self.refs)



class AuditRouteTest(unittest.TestCase):
    """核查类轻路径 understand→verify→deliver（2026-12-07 模板错配修复）。

    核查/验证类任务不出代码：developer 状态机必须让 understand 直达 verify，
    否则只读任务被逼进 branch/implement，门禁要"代码落盘"，只能造假改动面。
    """

    @classmethod
    def setUpClass(cls):
        cls.seed, cls.tpl = _load_seed()
        cls.roles, cls.flows = _records(cls.seed)
        cls.refs = P.stage_refsp({"seed": cls.seed, "flows": {}})["refs"]

    def _contract(self):
        rec = self.roles["developer"]
        return P.stage_contractp({
            "states": rec.get("states"),
            "refs": self.refs,
            "checks": rec.get("checks"),
        })

    def test_understand_declares_audit_route(self):
        rec = self.roles["developer"]
        st = next(s for s in _iter_states(rec.get("states") or [])
                  if s["id"] == "understand")
        self.assertIn("verify", st.get("next") or [])
        self.assertTrue(str((st.get("when") or {}).get("verify") or "").strip())

    def test_understand_to_verify_allowed_with_evidence(self):
        out = P.stage_transitionp({
            "contract": self._contract(), "prev": "understand", "nxt": "verify",
            "checked": ["developer.understand.m1", "developer.understand.m2"],
            "called_tools": ["ticket_read_doc", "shell"],
            "artifacts": [{"path": "docs/dev/audit.md", "size": 120}],
        })
        self.assertTrue(out.get("ok"), out)
        self.assertEqual(out.get("stage"), "verify")

    def test_understand_cannot_skip_to_implement(self):
        out = P.stage_transitionp({
            "contract": self._contract(), "prev": "understand", "nxt": "implement",
            "checked": ["developer.understand.m1", "developer.understand.m2"],
            "called_tools": ["ticket_read_doc", "shell"],
            "artifacts": [{"path": "docs/dev/audit.md", "size": 120}],
        })
        self.assertFalse(out.get("ok"), out)
        # 多跳要逐态交证据：understand→implement 的路径经 branch，
        # branch 的拉分支命令证据（developer.branch.m1）不交就过不去。
        self.assertEqual(out.get("code"), "checklist_unmet")
        self.assertIn("developer.branch.m1", out.get("missing") or [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
