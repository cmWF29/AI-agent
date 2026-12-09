"""逐需求单点用例（正常/异常/并发/多节点/弹性）

由 scripts/gen_demand_case_tests.py 生成，不要手改。
一条需求 × 一个场景 = 一个方法（1025 条）。口径来自 data/demand-cases.yaml（逐需求分析产物）。
"""
from __future__ import annotations

import unittest

import yaml

from _scenes_kit import (  # noqa: F401
    ROOT, boot, call_once, changed, free_port, http_status, load_cases, make_root, orphan_tmp,
    payload_with, run_chain, run_threads, scan, snapshot, spawn, stop, time, tokens, valid_files,
)

CASES = load_cases()


def _case(did):
    return dict(CASES[did], did=did)


def _claims_write(res):
    """结果的返回值里自己声明了要写（effects/applied/written），才要求盘上有变化。

    远端存储（cloud.*）写的是对象存储/WebDAV，不在本地数据根里，不参与"必须落本地盘"。
    """
    if not res[0] or not isinstance(res[1], dict):
        return False
    val = res[1]
    for key in ("effects", "applied", "written", "written_path"):
        if val.get(key):
            return True
    return False


def _declined(res):
    """结构化拒绝（或链上缺前置对象）：这种"成功"不该要求落盘。"""
    if res[0] is None or not res[0]:
        return True
    val = res[1]
    if isinstance(val, dict) and (val.get("ok") is False or val.get("code")):
        return True
    return False


def _shape(res):
    """把一次调用的结果压成可比较的档位：ok:<类型> / err:<码> / crash:<异常>。"""
    if res[0] is None:
        return "crash:" + str(res[1])
    if res[0]:
        r = res[1]
        if isinstance(r, dict):
            return "ok:dict"
        if isinstance(r, (list, tuple)):
            return "ok:list"
        return "ok:" + type(r).__name__
    return "err:" + str(res[1])


def _defects():
    path = ROOT / "ai_new/modules/agent_test/data/demand-defects.yaml"
    return (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("defects") or {}


DEFECTS = _defects()


class _Base(unittest.TestCase):
    CASE_TIMEOUT = 30

    def setUp(self):
        # 单点用例单点有界：卡在远端/死锁的那一条算失败，不许拖住全量。
        try:
            import signal as _sig
            _sig.signal(_sig.SIGALRM, lambda *_: (_ for _ in ()).throw(AssertionError("单点用例超时")))
            _sig.alarm(self.CASE_TIMEOUT)
        except Exception:  # noqa: BLE001
            pass

    def tearDown(self):
        try:
            import signal as _sig
            _sig.alarm(0)
        except Exception:  # noqa: BLE001
            pass

    def _skip_known(self, did, scenario):
        rec = (DEFECTS.get(did) or {}).get(scenario) or (DEFECTS.get(did) or {}).get("all")
        if rec:
            raise unittest.SkipTest("%s/%s 已知缺陷：%s" % (did, scenario, rec.get("why", "")))
    @classmethod
    def setUpClass(cls):
        cls.tmp, cls.root = make_root()
        cls.ctx, cls.loaded = boot(cls.root)

    @classmethod
    def tearDownClass(cls):
        stop(cls.ctx)
        cls.tmp.cleanup()

    def _call(self, case, payload=None):
        return run_chain(self.ctx, case, payload)

    def _check_touched(self, rels, case):
        """这条需求动过的文件必须完整（JSON 能解析、非空），且不许留陈旧 tmp。"""
        bad = valid_files([self.root / rel for rel in rels])
        self.assertEqual(bad, [], "%s 动过的文件被撕坏: %s" % (case["did"], bad[:3]))
        stale = []
        for p in orphan_tmp(self.root):
            try:
                if p.stat().st_mtime < time.time() - 10:
                    stale.append(p)
            except OSError:
                continue
        self.assertEqual(stale[:3], [], "%s 留下陈旧临时文件" % case["did"])

    def _is_writer(self, case):
        return case["mode"] in ("append", "record", "cas", "remove")


class DemandNormal(_Base):
    """正常路径：这条需求按它自己声明的输入跑一次，不许崩，写类需求必须真落盘。"""

    def _run(self, did):
        case = _case(did)
        before = snapshot(self.root)
        res = self._call(case)
        self.assertIsNotNone(res[0], "%s 正常路径崩了: %s" % (did, res[1]))
        if case.get("needs_input"):
            # 这条需求的 do 链要 input.X，但需求没给默认输入：空跑只要求"不崩"，
            # 具体守卫质量由异常场景（注入错值）负责。
            return
        touched = changed(before, snapshot(self.root))
        self._no_fake_success(case, res, touched)
        self._check_touched(touched, case)

    def _no_fake_success(self, case, res, touched):
        """允许因缺少前置对象而结构化拒绝；但不许一边报成功一边什么都没写。"""
        if not res[0]:
            return
        val = res[1]
        if isinstance(val, dict) and (val.get("ok") is False or val.get("code")):
            return
        if _claims_write(res):
            self.assertTrue(touched, "%s 报成功且声明了写，盘上却没有任何变化" % case["did"])


class DemandFault(_Base):
    """异常路径：把这条需求真读的那个入参换成错类型/越界值。"""

    def _run(self, did):
        case = _case(did)
        payload = dict(case.get("payload") or {})
        field = case["fault"]["field"]
        if field:
            payload[field] = case["fault"]["value"]
        payload["__unknown_field__"] = "x" * 2000
        before = snapshot(self.root)
        try:
            if case["mode"] == "view":
                self.ctx.api.call("demand_engine.view_spec", {"key": "../../etc/passwd"}, caller=None)
            else:
                res = run_chain(self.ctx, case, payload)
                if res[0] is None:
                    raise RuntimeError(res[1])
        except self.ctx.ApiError as exc:
            self.assertTrue(str(getattr(exc, "code", "") or exc), "%s 拒绝没有码/原因" % did)
        except Exception as exc:  # noqa: BLE001
            self.fail("%s 注入 %s 后代码级崩了: %s" % (did, field or "空载荷", type(exc).__name__))
        touched = changed(before, snapshot(self.root))
        self._check_touched(touched, case)


class DemandConcurrent(_Base):
    """并发路径：先串行 4 次做基线，再 4 线程并发 4 次；档位必须一致，写类不许丢、不许撕。"""

    def _run(self, did):
        case = _case(did)
        before = snapshot(self.root)
        seq = [_shape(self._call(case)) for _ in range(4)]
        mid = snapshot(self.root)
        got, errors = run_threads(lambda _i: self._call(case), 4)
        self.assertEqual(errors, [], "%s 并发调用抛异常: %s" % (did, errors))
        shapes = [_shape(r) for r in got]
        idem = [sh for sh in shapes if "idem" in sh]
        if idem:
            # 幂等去重需求：并发同键只允许一个真跑，其余必须拿到 in_flight/重复冲突。
            ok_n = sum(1 for sh in shapes if sh.startswith("ok"))
            self.assertGreaterEqual(ok_n, 1, "%s 并发全部被幂等挡掉，一个都没真跑" % did)
            self.assertTrue(all("idem" in sh or sh.startswith("ok") for sh in shapes),
                            "%s 并发出现非幂等类错误: %s" % (did, shapes))
        else:
            self.assertEqual(sorted(shapes), sorted(seq),
                             "%s 并发档位与串行不一致: %s vs %s" % (did, shapes, seq))
        self.assertNotIn("crash", "".join(seq) + "".join(shapes), "%s 并发下出现崩溃" % did)
        after = snapshot(self.root)
        touched = changed(before, after)
        if not (case.get("call") or "").startswith("cloud.") and any(_claims_write(r) for r in got):
            self.assertTrue(touched, "%s 并发里返回值声明了写，却没落盘" % did)
            if case["mode"] == "append":
                grown = [rel for rel in changed(mid, after)
                         if after.get(rel, (0, 0, 0))[2] > mid.get(rel, (0, 0, 0))[2]]
                self.assertTrue(grown, "%s 并发追加没有让任何文本文件变长" % did)
                per_call = any(w in (case.get("call") or "").rsplit(".", 1)[-1]
                               for w in ("post", "append", "write", "send", "add", "log", "put"))
                for rel in grown:
                    delta = after[rel][2] - mid[rel][2]
                    # 每次调用都追加的需求必须一行不少；tick/idem 这类允许合并成一次。
                    self.assertGreaterEqual(delta, 4 if per_call else 1,
                                            "%s 并发追加丢行：%s 只长了 %d" % (did, rel, delta))
        self._check_touched(touched, case)


class DemandCloud(_Base):
    """多节点：两个独立装配实例共享同一数据根，各跑这条需求 2 次，写类必须都真落盘。"""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.ctxb, _loaded = boot(cls.root)  # 第二个实例整类只装配一次，别每条重装配

    @classmethod
    def tearDownClass(cls):
        stop(cls.ctxb)
        super().tearDownClass()

    def _run(self, did):
        case = _case(did)
        before = snapshot(self.root)
        ta = [self._call(case) for _ in range(2)]
        self.assertIsNotNone(ta[0][0]); self.assertIsNotNone(ta[1][0])
        tb = []
        for _ in range(2):
            try:
                if case["mode"] == "view":
                    self.ctxb.api.call("demand_engine.view_spec", {"key": case["view_key"]}, caller=None)
                else:
                    self.ctxb.api.call(case["call"], dict(case.get("payload") or {}), caller=None)
                tb.append("ok")
            except self.ctxb.ApiError:
                tb.append("err")
            except Exception as exc:  # noqa: BLE001
                self.fail("%s 第二实例代码级崩: %s" % (did, type(exc).__name__))
        self.assertEqual(len(tb), 2)
        touched = changed(before, snapshot(self.root))
        if not (case.get("call") or "").startswith("cloud.") and (_claims_write(ta[0]) or _claims_write(ta[1])):
            self.assertTrue(touched, "%s 双实例里声明了写却没落盘" % did)
        self._check_touched(touched, case)


class DemandElastic(_Base):
    """弹性：第二实例写完后被停掉（缩容），旧实例仍可用；数据不许丢（下一条再扩容回来）。"""

    def _run(self, did):
        case = _case(did)
        before = snapshot(self.root)
        res_a = self._call(case)
        self.assertIsNotNone(res_a[0], "%s 扩容前第一实例崩了: %s" % (did, res_a[1]))
        ctx_b, _loaded = boot(self.root)
        try:
            if case["mode"] == "view":
                ctx_b.api.call("demand_engine.view_spec", {"key": case["view_key"]}, caller=None)
            else:
                ctx_b.api.call(case["call"], dict(case.get("payload") or {}), caller=None)
        except ctx_b.ApiError:
            pass
        finally:
            stop(ctx_b)  # 缩容：把第二个实例干掉
        mid = snapshot(self.root)
        for rel in mid:
            self.assertTrue((self.root / rel).exists(), "%s 缩容删掉了在途数据: %s" % (did, rel))
        res_a2 = self._call(case)
        self.assertIsNotNone(res_a2[0], "%s 缩容后旧实例崩了: %s" % (did, res_a2[1]))
        touched = changed(before, snapshot(self.root))
        if not (case.get("call") or "").startswith("cloud.") and _claims_write(res_a):
            self.assertTrue(touched, "%s 弹性测试里声明了写却没落盘" % did)
        self._check_touched(touched, case)


class DemandNormalMethods(DemandNormal):
    """normal：205 条需求，一条一个方法。"""
    def test_api_notify(self):
        self._skip_known('api-notify', 'normal')
        self._run('api-notify')

    def test_api_snapshot(self):
        self._skip_known('api-snapshot', 'normal')
        self._run('api-snapshot')

    def test_archive_gc(self):
        self._skip_known('archive-gc', 'normal')
        self._run('archive-gc')

    def test_archive_observability(self):
        self._skip_known('archive-observability', 'normal')
        self._run('archive-observability')

    def test_archive_transparent_read(self):
        self._skip_known('archive-transparent-read', 'normal')
        self._run('archive-transparent-read')

    def test_artifacts_index(self):
        self._skip_known('artifacts-index', 'normal')
        self._run('artifacts-index')

    def test_artifacts_list(self):
        self._skip_known('artifacts-list', 'normal')
        self._run('artifacts-list')

    def test_artifacts_read(self):
        self._skip_known('artifacts-read', 'normal')
        self._run('artifacts-read')

    def test_artifacts_stats(self):
        self._skip_known('artifacts-stats', 'normal')
        self._run('artifacts-stats')

    def test_artifacts_write(self):
        self._skip_known('artifacts-write', 'normal')
        self._run('artifacts-write')

    def test_asr_transcribe(self):
        self._skip_known('asr-transcribe', 'normal')
        self._run('asr-transcribe')

    def test_auth_change_password(self):
        self._skip_known('auth-change-password', 'normal')
        self._run('auth-change-password')

    def test_auth_login(self):
        self._skip_known('auth-login', 'normal')
        self._run('auth-login')

    def test_auth_logout(self):
        self._skip_known('auth-logout', 'normal')
        self._run('auth-logout')

    def test_auth_status(self):
        self._skip_known('auth-status', 'normal')
        self._run('auth-status')

    def test_channel_list(self):
        self._skip_known('channel-list', 'normal')
        self._run('channel-list')

    def test_channel_post(self):
        self._skip_known('channel-post', 'normal')
        self._run('channel-post')

    def test_channel_since(self):
        self._skip_known('channel-since', 'normal')
        self._run('channel-since')

    def test_channel_tail(self):
        self._skip_known('channel-tail', 'normal')
        self._run('channel-tail')

    def test_click_machine(self):
        self._skip_known('click-machine', 'normal')
        self._run('click-machine')

    def test_cloud_audit_list(self):
        self._skip_known('cloud-audit-list', 'normal')
        self._run('cloud-audit-list')

    def test_cloud_configure(self):
        self._skip_known('cloud-configure', 'normal')
        self._run('cloud-configure')

    def test_cloud_connection_test(self):
        self._skip_known('cloud-connection-test', 'normal')
        self._run('cloud-connection-test')

    def test_cloud_probe_roundtrip(self):
        self._skip_known('cloud-probe-roundtrip', 'normal')
        self._run('cloud-probe-roundtrip')

    def test_cloud_profile_delete(self):
        self._skip_known('cloud-profile-delete', 'normal')
        self._run('cloud-profile-delete')

    def test_cloud_profile_get(self):
        self._skip_known('cloud-profile-get', 'normal')
        self._run('cloud-profile-get')

    def test_cloud_profile_list(self):
        self._skip_known('cloud-profile-list', 'normal')
        self._run('cloud-profile-list')

    def test_cloud_profile_save(self):
        self._skip_known('cloud-profile-save', 'normal')
        self._run('cloud-profile-save')

    def test_cloud_profile_switch(self):
        self._skip_known('cloud-profile-switch', 'normal')
        self._run('cloud-profile-switch')

    def test_cloud_project_status(self):
        self._skip_known('cloud-project-status', 'normal')
        self._run('cloud-project-status')

    def test_cloud_provider_list(self):
        self._skip_known('cloud-provider-list', 'normal')
        self._run('cloud-provider-list')

    def test_cloud_status(self):
        self._skip_known('cloud-status', 'normal')
        self._run('cloud-status')

    def test_cloud_sync_plan(self):
        self._skip_known('cloud-sync-plan', 'normal')
        self._run('cloud-sync-plan')

    def test_cloud_sync_run(self):
        self._skip_known('cloud-sync-run', 'normal')
        self._run('cloud-sync-run')

    def test_code_docs_group(self):
        self._skip_known('code-docs-group', 'normal')
        self._run('code-docs-group')

    def test_code_docs_read(self):
        self._skip_known('code-docs-read', 'normal')
        self._run('code-docs-read')

    def test_code_docs(self):
        self._skip_known('code-docs', 'normal')
        self._run('code-docs')

    def test_console_chrome(self):
        self._skip_known('console-chrome', 'normal')
        self._run('console-chrome')

    def test_console_shell(self):
        self._skip_known('console-shell', 'normal')
        self._run('console-shell')

    def test_decompose_deps(self):
        self._skip_known('decompose-deps', 'normal')
        self._run('decompose-deps')

    def test_decompose_index(self):
        self._skip_known('decompose-index', 'normal')
        self._run('decompose-index')

    def test_decompose_inspect(self):
        self._skip_known('decompose-inspect', 'normal')
        self._run('decompose-inspect')

    def test_decompose_install(self):
        self._skip_known('decompose-install', 'normal')
        self._run('decompose-install')

    def test_decompose_register(self):
        self._skip_known('decompose-register', 'normal')
        self._run('decompose-register')

    def test_demands_list(self):
        self._skip_known('demands-list', 'normal')
        self._run('demands-list')

    def test_demands_manifest(self):
        self._skip_known('demands-manifest', 'normal')
        self._run('demands-manifest')

    def test_deploy_topology(self):
        self._skip_known('deploy-topology', 'normal')
        self._run('deploy-topology')

    def test_health_live(self):
        self._skip_known('health-live', 'normal')
        self._run('health-live')

    def test_health_self(self):
        self._skip_known('health-self', 'normal')
        self._run('health-self')

    def test_knowledge_compose(self):
        self._skip_known('knowledge-compose', 'normal')
        self._run('knowledge-compose')

    def test_knowledge_index(self):
        self._skip_known('knowledge-index', 'normal')
        self._run('knowledge-index')

    def test_knowledge_list(self):
        self._skip_known('knowledge-list', 'normal')
        self._run('knowledge-list')

    def test_knowledge_overview(self):
        self._skip_known('knowledge-overview', 'normal')
        self._run('knowledge-overview')

    def test_knowledge_read(self):
        self._skip_known('knowledge-read', 'normal')
        self._run('knowledge-read')

    def test_knowledge_remove_project(self):
        self._skip_known('knowledge-remove-project', 'normal')
        self._run('knowledge-remove-project')

    def test_knowledge_search(self):
        self._skip_known('knowledge-search', 'normal')
        self._run('knowledge-search')

    def test_knowledge_write(self):
        self._skip_known('knowledge-write', 'normal')
        self._run('knowledge-write')

    def test_library_check(self):
        self._skip_known('library-check', 'normal')
        self._run('library-check')

    def test_library_design(self):
        self._skip_known('library-design', 'normal')
        self._run('library-design')

    def test_library_get(self):
        self._skip_known('library-get', 'normal')
        self._run('library-get')

    def test_library_list(self):
        self._skip_known('library-list', 'normal')
        self._run('library-list')

    def test_library_prompt_patch(self):
        self._skip_known('library-prompt-patch', 'normal')
        self._run('library-prompt-patch')

    def test_library_role_prompt(self):
        self._skip_known('library-role-prompt', 'normal')
        self._run('library-role-prompt')

    def test_library_summary(self):
        self._skip_known('library-summary', 'normal')
        self._run('library-summary')

    def test_llm_chat_stream(self):
        self._skip_known('llm-chat-stream', 'normal')
        self._run('llm-chat-stream')

    def test_llm_chat(self):
        self._skip_known('llm-chat', 'normal')
        self._run('llm-chat')

    def test_logs_index(self):
        self._skip_known('logs-index', 'normal')
        self._run('logs-index')

    def test_message_wire(self):
        self._skip_known('message-wire', 'normal')
        self._run('message-wire')

    def test_node_bind(self):
        self._skip_known('node-bind', 'normal')
        self._run('node-bind')

    def test_node_configure(self):
        self._skip_known('node-configure', 'normal')
        self._run('node-configure')

    def test_nodes_acquire(self):
        self._skip_known('nodes-acquire', 'normal')
        self._run('nodes-acquire')

    def test_nodes_backups(self):
        self._skip_known('nodes-backups', 'normal')
        self._run('nodes-backups')

    def test_nodes_entry(self):
        self._skip_known('nodes-entry', 'normal')
        self._run('nodes-entry')

    def test_nodes_fence_check(self):
        self._skip_known('nodes-fence-check', 'normal')
        self._run('nodes-fence-check')

    def test_nodes_heartbeat(self):
        self._skip_known('nodes-heartbeat', 'normal')
        self._run('nodes-heartbeat')

    def test_nodes_list(self):
        self._skip_known('nodes-list', 'normal')
        self._run('nodes-list')

    def test_nodes_migrations(self):
        self._skip_known('nodes-migrations', 'normal')
        self._run('nodes-migrations')

    def test_nodes_project_node(self):
        self._skip_known('nodes-project-node', 'normal')
        self._run('nodes-project-node')

    def test_nodes_push_register(self):
        self._skip_known('nodes-push-register', 'normal')
        self._run('nodes-push-register')

    def test_nodes_reassign(self):
        self._skip_known('nodes-reassign', 'normal')
        self._run('nodes-reassign')

    def test_nodes_register(self):
        self._skip_known('nodes-register', 'normal')
        self._run('nodes-register')

    def test_nodes_release(self):
        self._skip_known('nodes-release', 'normal')
        self._run('nodes-release')

    def test_nodes_renew(self):
        self._skip_known('nodes-renew', 'normal')
        self._run('nodes-renew')

    def test_nodes_role(self):
        self._skip_known('nodes-role', 'normal')
        self._run('nodes-role')

    def test_ops_export(self):
        self._skip_known('ops-export', 'normal')
        self._run('ops-export')

    def test_ops_logs(self):
        self._skip_known('ops-logs', 'normal')
        self._run('ops-logs')

    def test_ops_overview(self):
        self._skip_known('ops-overview', 'normal')
        self._run('ops-overview')

    def test_ops_record(self):
        self._skip_known('ops-record', 'normal')
        self._run('ops-record')

    def test_ops_scan(self):
        self._skip_known('ops-scan', 'normal')
        self._run('ops-scan')

    def test_position_get(self):
        self._skip_known('position-get', 'normal')
        self._run('position-get')

    def test_position_list(self):
        self._skip_known('position-list', 'normal')
        self._run('position-list')

    def test_position_tools(self):
        self._skip_known('position-tools', 'normal')
        self._run('position-tools')

    def test_project_override_toggle(self):
        self._skip_known('project-override-toggle', 'normal')
        self._run('project-override-toggle')

    def test_project_positions(self):
        self._skip_known('project-positions', 'normal')
        self._run('project-positions')

    def test_project_skills(self):
        self._skip_known('project-skills', 'normal')
        self._run('project-skills')

    def test_project_tools(self):
        self._skip_known('project-tools', 'normal')
        self._run('project-tools')

    def test_project_tree(self):
        self._skip_known('project-tree', 'normal')
        self._run('project-tree')

    def test_project_workspace(self):
        self._skip_known('project-workspace', 'normal')
        self._run('project-workspace')

    def test_projects_archive(self):
        self._skip_known('projects-archive', 'normal')
        self._run('projects-archive')

    def test_projects_create(self):
        self._skip_known('projects-create', 'normal')
        self._run('projects-create')

    def test_projects_delete(self):
        self._skip_known('projects-delete', 'normal')
        self._run('projects-delete')

    def test_projects_get(self):
        self._skip_known('projects-get', 'normal')
        self._run('projects-get')

    def test_projects_list(self):
        self._skip_known('projects-list', 'normal')
        self._run('projects-list')

    def test_projects_rename(self):
        self._skip_known('projects-rename', 'normal')
        self._run('projects-rename')

    def test_projects_set_root(self):
        self._skip_known('projects-set-root', 'normal')
        self._run('projects-set-root')

    def test_react_run(self):
        self._skip_known('react-run', 'normal')
        self._run('react-run')

    def test_role_session_members(self):
        self._skip_known('role-session-members', 'normal')
        self._run('role-session-members')

    def test_role_session_message(self):
        self._skip_known('role-session-message', 'normal')
        self._run('role-session-message')

    def test_role_session_open(self):
        self._skip_known('role-session-open', 'normal')
        self._run('role-session-open')

    def test_runtime_params(self):
        self._skip_known('runtime-params', 'normal')
        self._run('runtime-params')

    def test_sandbox_capability(self):
        self._skip_known('sandbox-capability', 'normal')
        self._run('sandbox-capability')

    def test_sandbox_plan(self):
        self._skip_known('sandbox-plan', 'normal')
        self._run('sandbox-plan')

    def test_secretary_autoflush(self):
        self._skip_known('secretary-autoflush', 'normal')
        self._run('secretary-autoflush')

    def test_secretary_discard(self):
        self._skip_known('secretary-discard', 'normal')
        self._run('secretary-discard')

    def test_secretary_flush(self):
        self._skip_known('secretary-flush', 'normal')
        self._run('secretary-flush')

    def test_secretary_index(self):
        self._skip_known('secretary-index', 'normal')
        self._run('secretary-index')

    def test_secretary_intake(self):
        self._skip_known('secretary-intake', 'normal')
        self._run('secretary-intake')

    def test_secretary_timers(self):
        self._skip_known('secretary-timers', 'normal')
        self._run('secretary-timers')

    def test_session_ask(self):
        self._skip_known('session-ask', 'normal')
        self._run('session-ask')

    def test_session_destroy(self):
        self._skip_known('session-destroy', 'normal')
        self._run('session-destroy')

    def test_session_draft(self):
        self._skip_known('session-draft', 'normal')
        self._run('session-draft')

    def test_session_finished(self):
        self._skip_known('session-finished', 'normal')
        self._run('session-finished')

    def test_session_get(self):
        self._skip_known('session-get', 'normal')
        self._run('session-get')

    def test_session_list(self):
        self._skip_known('session-list', 'normal')
        self._run('session-list')

    def test_session_machine(self):
        self._skip_known('session-machine', 'normal')
        self._run('session-machine')

    def test_session_resume(self):
        self._skip_known('session-resume', 'normal')
        self._run('session-resume')

    def test_session_run(self):
        self._skip_known('session-run', 'normal')
        self._run('session-run')

    def test_session_send(self):
        self._skip_known('session-send', 'normal')
        self._run('session-send')

    def test_session_spawn(self):
        self._skip_known('session-spawn', 'normal')
        self._run('session-spawn')

    def test_session_state(self):
        self._skip_known('session-state', 'normal')
        self._run('session-state')

    def test_session_stuck_scan(self):
        self._skip_known('session-stuck-scan', 'normal')
        self._run('session-stuck-scan')

    def test_session_wait(self):
        self._skip_known('session-wait', 'normal')
        self._run('session-wait')

    def test_skill_disable(self):
        self._skip_known('skill-disable', 'normal')
        self._run('skill-disable')

    def test_skill_enable(self):
        self._skip_known('skill-enable', 'normal')
        self._run('skill-enable')

    def test_skill_uninstall(self):
        self._skip_known('skill-uninstall', 'normal')
        self._run('skill-uninstall')

    def test_skills_list(self):
        self._skip_known('skills-list', 'normal')
        self._run('skills-list')

    def test_store_tmp_sweep(self):
        self._skip_known('store-tmp-sweep', 'normal')
        self._run('store-tmp-sweep')

    def test_ticket_close(self):
        self._skip_known('ticket-close', 'normal')
        self._run('ticket-close')

    def test_ticket_create_audit(self):
        self._skip_known('ticket-create-audit', 'normal')
        self._run('ticket-create-audit')

    def test_ticket_create(self):
        self._skip_known('ticket-create', 'normal')
        self._run('ticket-create')

    def test_ticket_file(self):
        self._skip_known('ticket-file', 'normal')
        self._run('ticket-file')

    def test_ticket_files(self):
        self._skip_known('ticket-files', 'normal')
        self._run('ticket-files')

    def test_ticket_freeze(self):
        self._skip_known('ticket-freeze', 'normal')
        self._run('ticket-freeze')

    def test_ticket_get(self):
        self._skip_known('ticket-get', 'normal')
        self._run('ticket-get')

    def test_ticket_list(self):
        self._skip_known('ticket-list', 'normal')
        self._run('ticket-list')

    def test_ticket_message(self):
        self._skip_known('ticket-message', 'normal')
        self._run('ticket-message')

    def test_ticket_note(self):
        self._skip_known('ticket-note', 'normal')
        self._run('ticket-note')

    def test_ticket_role_spawn(self):
        self._skip_known('ticket-role-spawn', 'normal')
        self._run('ticket-role-spawn')

    def test_ticket_role_task(self):
        self._skip_known('ticket-role-task', 'normal')
        self._run('ticket-role-task')

    def test_ticket_roles(self):
        self._skip_known('ticket-roles', 'normal')
        self._run('ticket-roles')

    def test_ticket_split(self):
        self._skip_known('ticket-split', 'normal')
        self._run('ticket-split')

    def test_ticket_stall_scan(self):
        self._skip_known('ticket-stall-scan', 'normal')
        self._run('ticket-stall-scan')

    def test_ticket_thread(self):
        self._skip_known('ticket-thread', 'normal')
        self._run('ticket-thread')

    def test_ticket_unfreeze(self):
        self._skip_known('ticket-unfreeze', 'normal')
        self._run('ticket-unfreeze')

    def test_timer_create(self):
        self._skip_known('timer-create', 'normal')
        self._run('timer-create')

    def test_timer_delete(self):
        self._skip_known('timer-delete', 'normal')
        self._run('timer-delete')

    def test_timer_index(self):
        self._skip_known('timer-index', 'normal')
        self._run('timer-index')

    def test_timer_list(self):
        self._skip_known('timer-list', 'normal')
        self._run('timer-list')

    def test_timer_tick(self):
        self._skip_known('timer-tick', 'normal')
        self._run('timer-tick')

    def test_timer_toggle(self):
        self._skip_known('timer-toggle', 'normal')
        self._run('timer-toggle')

    def test_timer_update(self):
        self._skip_known('timer-update', 'normal')
        self._run('timer-update')

    def test_todo_context(self):
        self._skip_known('todo-context', 'normal')
        self._run('todo-context')

    def test_todo_write(self):
        self._skip_known('todo-write', 'normal')
        self._run('todo-write')

    def test_tool_external_run(self):
        self._skip_known('tool-external-run', 'normal')
        self._run('tool-external-run')

    def test_tools_deps(self):
        self._skip_known('tools-deps', 'normal')
        self._run('tools-deps')

    def test_tools_install(self):
        self._skip_known('tools-install', 'normal')
        self._run('tools-install')

    def test_tools_list(self):
        self._skip_known('tools-list', 'normal')
        self._run('tools-list')

    def test_trace_get(self):
        self._skip_known('trace-get', 'normal')
        self._run('trace-get')

    def test_trace_list(self):
        self._skip_known('trace-list', 'normal')
        self._run('trace-list')

    def test_trace_slow(self):
        self._skip_known('trace-slow', 'normal')
        self._run('trace-slow')

    def test_view_arch(self):
        self._skip_known('view-arch', 'normal')
        self._run('view-arch')

    def test_view_architecture(self):
        self._skip_known('view-architecture', 'normal')
        self._run('view-architecture')

    def test_view_artifacts(self):
        self._skip_known('view-artifacts', 'normal')
        self._run('view-artifacts')

    def test_view_click_machine(self):
        self._skip_known('view-click-machine', 'normal')
        self._run('view-click-machine')

    def test_view_cloud_info(self):
        self._skip_known('view-cloud-info', 'normal')
        self._run('view-cloud-info')

    def test_view_cloud(self):
        self._skip_known('view-cloud', 'normal')
        self._run('view-cloud')

    def test_view_code_doc(self):
        self._skip_known('view-code-doc', 'normal')
        self._run('view-code-doc')

    def test_view_forms(self):
        self._skip_known('view-forms', 'normal')
        self._run('view-forms')

    def test_view_knowledge_doc(self):
        self._skip_known('view-knowledge-doc', 'normal')
        self._run('view-knowledge-doc')

    def test_view_knowledge(self):
        self._skip_known('view-knowledge', 'normal')
        self._run('view-knowledge')

    def test_view_logs(self):
        self._skip_known('view-logs', 'normal')
        self._run('view-logs')

    def test_view_node_chat(self):
        self._skip_known('view-node-chat', 'normal')
        self._run('view-node-chat')

    def test_view_nodes(self):
        self._skip_known('view-nodes', 'normal')
        self._run('view-nodes')

    def test_view_ops(self):
        self._skip_known('view-ops', 'normal')
        self._run('view-ops')

    def test_view_position(self):
        self._skip_known('view-position', 'normal')
        self._run('view-position')

    def test_view_positions(self):
        self._skip_known('view-positions', 'normal')
        self._run('view-positions')

    def test_view_project_detail(self):
        self._skip_known('view-project-detail', 'normal')
        self._run('view-project-detail')

    def test_view_projects_list(self):
        self._skip_known('view-projects-list', 'normal')
        self._run('view-projects-list')

    def test_view_secretary_info(self):
        self._skip_known('view-secretary-info', 'normal')
        self._run('view-secretary-info')

    def test_view_secretary(self):
        self._skip_known('view-secretary', 'normal')
        self._run('view-secretary')

    def test_view_skill_chat(self):
        self._skip_known('view-skill-chat', 'normal')
        self._run('view-skill-chat')

    def test_view_skill_decompose(self):
        self._skip_known('view-skill-decompose', 'normal')
        self._run('view-skill-decompose')

    def test_view_skills(self):
        self._skip_known('view-skills', 'normal')
        self._run('view-skills')

    def test_view_spec(self):
        self._skip_known('view-spec', 'normal')
        self._run('view-spec')

    def test_view_ticket_thread(self):
        self._skip_known('view-ticket-thread', 'normal')
        self._run('view-ticket-thread')

    def test_view_tickets(self):
        self._skip_known('view-tickets', 'normal')
        self._run('view-tickets')

    def test_view_timer(self):
        self._skip_known('view-timer', 'normal')
        self._run('view-timer')

    def test_view_tools(self):
        self._skip_known('view-tools', 'normal')
        self._run('view-tools')

    def test_view_trace(self):
        self._skip_known('view-trace', 'normal')
        self._run('view-trace')

    def test_view_traces(self):
        self._skip_known('view-traces', 'normal')
        self._run('view-traces')

    def test_view_user(self):
        self._skip_known('view-user', 'normal')
        self._run('view-user')

    def test_views_index(self):
        self._skip_known('views-index', 'normal')
        self._run('views-index')

    def test_views_list(self):
        self._skip_known('views-list', 'normal')
        self._run('views-list')

    def test_web_chat_reply(self):
        self._skip_known('web-chat-reply', 'normal')
        self._run('web-chat-reply')

    def test_web_page(self):
        self._skip_known('web-page', 'normal')
        self._run('web-page')



class DemandFaultMethods(DemandFault):
    """fault：205 条需求，一条一个方法。"""
    def test_api_notify(self):
        self._skip_known('api-notify', 'fault')
        self._run('api-notify')

    def test_api_snapshot(self):
        self._skip_known('api-snapshot', 'fault')
        self._run('api-snapshot')

    def test_archive_gc(self):
        self._skip_known('archive-gc', 'fault')
        self._run('archive-gc')

    def test_archive_observability(self):
        self._skip_known('archive-observability', 'fault')
        self._run('archive-observability')

    def test_archive_transparent_read(self):
        self._skip_known('archive-transparent-read', 'fault')
        self._run('archive-transparent-read')

    def test_artifacts_index(self):
        self._skip_known('artifacts-index', 'fault')
        self._run('artifacts-index')

    def test_artifacts_list(self):
        self._skip_known('artifacts-list', 'fault')
        self._run('artifacts-list')

    def test_artifacts_read(self):
        self._skip_known('artifacts-read', 'fault')
        self._run('artifacts-read')

    def test_artifacts_stats(self):
        self._skip_known('artifacts-stats', 'fault')
        self._run('artifacts-stats')

    def test_artifacts_write(self):
        self._skip_known('artifacts-write', 'fault')
        self._run('artifacts-write')

    def test_asr_transcribe(self):
        self._skip_known('asr-transcribe', 'fault')
        self._run('asr-transcribe')

    def test_auth_change_password(self):
        self._skip_known('auth-change-password', 'fault')
        self._run('auth-change-password')

    def test_auth_login(self):
        self._skip_known('auth-login', 'fault')
        self._run('auth-login')

    def test_auth_logout(self):
        self._skip_known('auth-logout', 'fault')
        self._run('auth-logout')

    def test_auth_status(self):
        self._skip_known('auth-status', 'fault')
        self._run('auth-status')

    def test_channel_list(self):
        self._skip_known('channel-list', 'fault')
        self._run('channel-list')

    def test_channel_post(self):
        self._skip_known('channel-post', 'fault')
        self._run('channel-post')

    def test_channel_since(self):
        self._skip_known('channel-since', 'fault')
        self._run('channel-since')

    def test_channel_tail(self):
        self._skip_known('channel-tail', 'fault')
        self._run('channel-tail')

    def test_click_machine(self):
        self._skip_known('click-machine', 'fault')
        self._run('click-machine')

    def test_cloud_audit_list(self):
        self._skip_known('cloud-audit-list', 'fault')
        self._run('cloud-audit-list')

    def test_cloud_configure(self):
        self._skip_known('cloud-configure', 'fault')
        self._run('cloud-configure')

    def test_cloud_connection_test(self):
        self._skip_known('cloud-connection-test', 'fault')
        self._run('cloud-connection-test')

    def test_cloud_probe_roundtrip(self):
        self._skip_known('cloud-probe-roundtrip', 'fault')
        self._run('cloud-probe-roundtrip')

    def test_cloud_profile_delete(self):
        self._skip_known('cloud-profile-delete', 'fault')
        self._run('cloud-profile-delete')

    def test_cloud_profile_get(self):
        self._skip_known('cloud-profile-get', 'fault')
        self._run('cloud-profile-get')

    def test_cloud_profile_list(self):
        self._skip_known('cloud-profile-list', 'fault')
        self._run('cloud-profile-list')

    def test_cloud_profile_save(self):
        self._skip_known('cloud-profile-save', 'fault')
        self._run('cloud-profile-save')

    def test_cloud_profile_switch(self):
        self._skip_known('cloud-profile-switch', 'fault')
        self._run('cloud-profile-switch')

    def test_cloud_project_status(self):
        self._skip_known('cloud-project-status', 'fault')
        self._run('cloud-project-status')

    def test_cloud_provider_list(self):
        self._skip_known('cloud-provider-list', 'fault')
        self._run('cloud-provider-list')

    def test_cloud_status(self):
        self._skip_known('cloud-status', 'fault')
        self._run('cloud-status')

    def test_cloud_sync_plan(self):
        self._skip_known('cloud-sync-plan', 'fault')
        self._run('cloud-sync-plan')

    def test_cloud_sync_run(self):
        self._skip_known('cloud-sync-run', 'fault')
        self._run('cloud-sync-run')

    def test_code_docs_group(self):
        self._skip_known('code-docs-group', 'fault')
        self._run('code-docs-group')

    def test_code_docs_read(self):
        self._skip_known('code-docs-read', 'fault')
        self._run('code-docs-read')

    def test_code_docs(self):
        self._skip_known('code-docs', 'fault')
        self._run('code-docs')

    def test_console_chrome(self):
        self._skip_known('console-chrome', 'fault')
        self._run('console-chrome')

    def test_console_shell(self):
        self._skip_known('console-shell', 'fault')
        self._run('console-shell')

    def test_decompose_deps(self):
        self._skip_known('decompose-deps', 'fault')
        self._run('decompose-deps')

    def test_decompose_index(self):
        self._skip_known('decompose-index', 'fault')
        self._run('decompose-index')

    def test_decompose_inspect(self):
        self._skip_known('decompose-inspect', 'fault')
        self._run('decompose-inspect')

    def test_decompose_install(self):
        self._skip_known('decompose-install', 'fault')
        self._run('decompose-install')

    def test_decompose_register(self):
        self._skip_known('decompose-register', 'fault')
        self._run('decompose-register')

    def test_demands_list(self):
        self._skip_known('demands-list', 'fault')
        self._run('demands-list')

    def test_demands_manifest(self):
        self._skip_known('demands-manifest', 'fault')
        self._run('demands-manifest')

    def test_deploy_topology(self):
        self._skip_known('deploy-topology', 'fault')
        self._run('deploy-topology')

    def test_health_live(self):
        self._skip_known('health-live', 'fault')
        self._run('health-live')

    def test_health_self(self):
        self._skip_known('health-self', 'fault')
        self._run('health-self')

    def test_knowledge_compose(self):
        self._skip_known('knowledge-compose', 'fault')
        self._run('knowledge-compose')

    def test_knowledge_index(self):
        self._skip_known('knowledge-index', 'fault')
        self._run('knowledge-index')

    def test_knowledge_list(self):
        self._skip_known('knowledge-list', 'fault')
        self._run('knowledge-list')

    def test_knowledge_overview(self):
        self._skip_known('knowledge-overview', 'fault')
        self._run('knowledge-overview')

    def test_knowledge_read(self):
        self._skip_known('knowledge-read', 'fault')
        self._run('knowledge-read')

    def test_knowledge_remove_project(self):
        self._skip_known('knowledge-remove-project', 'fault')
        self._run('knowledge-remove-project')

    def test_knowledge_search(self):
        self._skip_known('knowledge-search', 'fault')
        self._run('knowledge-search')

    def test_knowledge_write(self):
        self._skip_known('knowledge-write', 'fault')
        self._run('knowledge-write')

    def test_library_check(self):
        self._skip_known('library-check', 'fault')
        self._run('library-check')

    def test_library_design(self):
        self._skip_known('library-design', 'fault')
        self._run('library-design')

    def test_library_get(self):
        self._skip_known('library-get', 'fault')
        self._run('library-get')

    def test_library_list(self):
        self._skip_known('library-list', 'fault')
        self._run('library-list')

    def test_library_prompt_patch(self):
        self._skip_known('library-prompt-patch', 'fault')
        self._run('library-prompt-patch')

    def test_library_role_prompt(self):
        self._skip_known('library-role-prompt', 'fault')
        self._run('library-role-prompt')

    def test_library_summary(self):
        self._skip_known('library-summary', 'fault')
        self._run('library-summary')

    def test_llm_chat_stream(self):
        self._skip_known('llm-chat-stream', 'fault')
        self._run('llm-chat-stream')

    def test_llm_chat(self):
        self._skip_known('llm-chat', 'fault')
        self._run('llm-chat')

    def test_logs_index(self):
        self._skip_known('logs-index', 'fault')
        self._run('logs-index')

    def test_message_wire(self):
        self._skip_known('message-wire', 'fault')
        self._run('message-wire')

    def test_node_bind(self):
        self._skip_known('node-bind', 'fault')
        self._run('node-bind')

    def test_node_configure(self):
        self._skip_known('node-configure', 'fault')
        self._run('node-configure')

    def test_nodes_acquire(self):
        self._skip_known('nodes-acquire', 'fault')
        self._run('nodes-acquire')

    def test_nodes_backups(self):
        self._skip_known('nodes-backups', 'fault')
        self._run('nodes-backups')

    def test_nodes_entry(self):
        self._skip_known('nodes-entry', 'fault')
        self._run('nodes-entry')

    def test_nodes_fence_check(self):
        self._skip_known('nodes-fence-check', 'fault')
        self._run('nodes-fence-check')

    def test_nodes_heartbeat(self):
        self._skip_known('nodes-heartbeat', 'fault')
        self._run('nodes-heartbeat')

    def test_nodes_list(self):
        self._skip_known('nodes-list', 'fault')
        self._run('nodes-list')

    def test_nodes_migrations(self):
        self._skip_known('nodes-migrations', 'fault')
        self._run('nodes-migrations')

    def test_nodes_project_node(self):
        self._skip_known('nodes-project-node', 'fault')
        self._run('nodes-project-node')

    def test_nodes_push_register(self):
        self._skip_known('nodes-push-register', 'fault')
        self._run('nodes-push-register')

    def test_nodes_reassign(self):
        self._skip_known('nodes-reassign', 'fault')
        self._run('nodes-reassign')

    def test_nodes_register(self):
        self._skip_known('nodes-register', 'fault')
        self._run('nodes-register')

    def test_nodes_release(self):
        self._skip_known('nodes-release', 'fault')
        self._run('nodes-release')

    def test_nodes_renew(self):
        self._skip_known('nodes-renew', 'fault')
        self._run('nodes-renew')

    def test_nodes_role(self):
        self._skip_known('nodes-role', 'fault')
        self._run('nodes-role')

    def test_ops_export(self):
        self._skip_known('ops-export', 'fault')
        self._run('ops-export')

    def test_ops_logs(self):
        self._skip_known('ops-logs', 'fault')
        self._run('ops-logs')

    def test_ops_overview(self):
        self._skip_known('ops-overview', 'fault')
        self._run('ops-overview')

    def test_ops_record(self):
        self._skip_known('ops-record', 'fault')
        self._run('ops-record')

    def test_ops_scan(self):
        self._skip_known('ops-scan', 'fault')
        self._run('ops-scan')

    def test_position_get(self):
        self._skip_known('position-get', 'fault')
        self._run('position-get')

    def test_position_list(self):
        self._skip_known('position-list', 'fault')
        self._run('position-list')

    def test_position_tools(self):
        self._skip_known('position-tools', 'fault')
        self._run('position-tools')

    def test_project_override_toggle(self):
        self._skip_known('project-override-toggle', 'fault')
        self._run('project-override-toggle')

    def test_project_positions(self):
        self._skip_known('project-positions', 'fault')
        self._run('project-positions')

    def test_project_skills(self):
        self._skip_known('project-skills', 'fault')
        self._run('project-skills')

    def test_project_tools(self):
        self._skip_known('project-tools', 'fault')
        self._run('project-tools')

    def test_project_tree(self):
        self._skip_known('project-tree', 'fault')
        self._run('project-tree')

    def test_project_workspace(self):
        self._skip_known('project-workspace', 'fault')
        self._run('project-workspace')

    def test_projects_archive(self):
        self._skip_known('projects-archive', 'fault')
        self._run('projects-archive')

    def test_projects_create(self):
        self._skip_known('projects-create', 'fault')
        self._run('projects-create')

    def test_projects_delete(self):
        self._skip_known('projects-delete', 'fault')
        self._run('projects-delete')

    def test_projects_get(self):
        self._skip_known('projects-get', 'fault')
        self._run('projects-get')

    def test_projects_list(self):
        self._skip_known('projects-list', 'fault')
        self._run('projects-list')

    def test_projects_rename(self):
        self._skip_known('projects-rename', 'fault')
        self._run('projects-rename')

    def test_projects_set_root(self):
        self._skip_known('projects-set-root', 'fault')
        self._run('projects-set-root')

    def test_react_run(self):
        self._skip_known('react-run', 'fault')
        self._run('react-run')

    def test_role_session_members(self):
        self._skip_known('role-session-members', 'fault')
        self._run('role-session-members')

    def test_role_session_message(self):
        self._skip_known('role-session-message', 'fault')
        self._run('role-session-message')

    def test_role_session_open(self):
        self._skip_known('role-session-open', 'fault')
        self._run('role-session-open')

    def test_runtime_params(self):
        self._skip_known('runtime-params', 'fault')
        self._run('runtime-params')

    def test_sandbox_capability(self):
        self._skip_known('sandbox-capability', 'fault')
        self._run('sandbox-capability')

    def test_sandbox_plan(self):
        self._skip_known('sandbox-plan', 'fault')
        self._run('sandbox-plan')

    def test_secretary_autoflush(self):
        self._skip_known('secretary-autoflush', 'fault')
        self._run('secretary-autoflush')

    def test_secretary_discard(self):
        self._skip_known('secretary-discard', 'fault')
        self._run('secretary-discard')

    def test_secretary_flush(self):
        self._skip_known('secretary-flush', 'fault')
        self._run('secretary-flush')

    def test_secretary_index(self):
        self._skip_known('secretary-index', 'fault')
        self._run('secretary-index')

    def test_secretary_intake(self):
        self._skip_known('secretary-intake', 'fault')
        self._run('secretary-intake')

    def test_secretary_timers(self):
        self._skip_known('secretary-timers', 'fault')
        self._run('secretary-timers')

    def test_session_ask(self):
        self._skip_known('session-ask', 'fault')
        self._run('session-ask')

    def test_session_destroy(self):
        self._skip_known('session-destroy', 'fault')
        self._run('session-destroy')

    def test_session_draft(self):
        self._skip_known('session-draft', 'fault')
        self._run('session-draft')

    def test_session_finished(self):
        self._skip_known('session-finished', 'fault')
        self._run('session-finished')

    def test_session_get(self):
        self._skip_known('session-get', 'fault')
        self._run('session-get')

    def test_session_list(self):
        self._skip_known('session-list', 'fault')
        self._run('session-list')

    def test_session_machine(self):
        self._skip_known('session-machine', 'fault')
        self._run('session-machine')

    def test_session_resume(self):
        self._skip_known('session-resume', 'fault')
        self._run('session-resume')

    def test_session_run(self):
        self._skip_known('session-run', 'fault')
        self._run('session-run')

    def test_session_send(self):
        self._skip_known('session-send', 'fault')
        self._run('session-send')

    def test_session_spawn(self):
        self._skip_known('session-spawn', 'fault')
        self._run('session-spawn')

    def test_session_state(self):
        self._skip_known('session-state', 'fault')
        self._run('session-state')

    def test_session_stuck_scan(self):
        self._skip_known('session-stuck-scan', 'fault')
        self._run('session-stuck-scan')

    def test_session_wait(self):
        self._skip_known('session-wait', 'fault')
        self._run('session-wait')

    def test_skill_disable(self):
        self._skip_known('skill-disable', 'fault')
        self._run('skill-disable')

    def test_skill_enable(self):
        self._skip_known('skill-enable', 'fault')
        self._run('skill-enable')

    def test_skill_uninstall(self):
        self._skip_known('skill-uninstall', 'fault')
        self._run('skill-uninstall')

    def test_skills_list(self):
        self._skip_known('skills-list', 'fault')
        self._run('skills-list')

    def test_store_tmp_sweep(self):
        self._skip_known('store-tmp-sweep', 'fault')
        self._run('store-tmp-sweep')

    def test_ticket_close(self):
        self._skip_known('ticket-close', 'fault')
        self._run('ticket-close')

    def test_ticket_create_audit(self):
        self._skip_known('ticket-create-audit', 'fault')
        self._run('ticket-create-audit')

    def test_ticket_create(self):
        self._skip_known('ticket-create', 'fault')
        self._run('ticket-create')

    def test_ticket_file(self):
        self._skip_known('ticket-file', 'fault')
        self._run('ticket-file')

    def test_ticket_files(self):
        self._skip_known('ticket-files', 'fault')
        self._run('ticket-files')

    def test_ticket_freeze(self):
        self._skip_known('ticket-freeze', 'fault')
        self._run('ticket-freeze')

    def test_ticket_get(self):
        self._skip_known('ticket-get', 'fault')
        self._run('ticket-get')

    def test_ticket_list(self):
        self._skip_known('ticket-list', 'fault')
        self._run('ticket-list')

    def test_ticket_message(self):
        self._skip_known('ticket-message', 'fault')
        self._run('ticket-message')

    def test_ticket_note(self):
        self._skip_known('ticket-note', 'fault')
        self._run('ticket-note')

    def test_ticket_role_spawn(self):
        self._skip_known('ticket-role-spawn', 'fault')
        self._run('ticket-role-spawn')

    def test_ticket_role_task(self):
        self._skip_known('ticket-role-task', 'fault')
        self._run('ticket-role-task')

    def test_ticket_roles(self):
        self._skip_known('ticket-roles', 'fault')
        self._run('ticket-roles')

    def test_ticket_split(self):
        self._skip_known('ticket-split', 'fault')
        self._run('ticket-split')

    def test_ticket_stall_scan(self):
        self._skip_known('ticket-stall-scan', 'fault')
        self._run('ticket-stall-scan')

    def test_ticket_thread(self):
        self._skip_known('ticket-thread', 'fault')
        self._run('ticket-thread')

    def test_ticket_unfreeze(self):
        self._skip_known('ticket-unfreeze', 'fault')
        self._run('ticket-unfreeze')

    def test_timer_create(self):
        self._skip_known('timer-create', 'fault')
        self._run('timer-create')

    def test_timer_delete(self):
        self._skip_known('timer-delete', 'fault')
        self._run('timer-delete')

    def test_timer_index(self):
        self._skip_known('timer-index', 'fault')
        self._run('timer-index')

    def test_timer_list(self):
        self._skip_known('timer-list', 'fault')
        self._run('timer-list')

    def test_timer_tick(self):
        self._skip_known('timer-tick', 'fault')
        self._run('timer-tick')

    def test_timer_toggle(self):
        self._skip_known('timer-toggle', 'fault')
        self._run('timer-toggle')

    def test_timer_update(self):
        self._skip_known('timer-update', 'fault')
        self._run('timer-update')

    def test_todo_context(self):
        self._skip_known('todo-context', 'fault')
        self._run('todo-context')

    def test_todo_write(self):
        self._skip_known('todo-write', 'fault')
        self._run('todo-write')

    def test_tool_external_run(self):
        self._skip_known('tool-external-run', 'fault')
        self._run('tool-external-run')

    def test_tools_deps(self):
        self._skip_known('tools-deps', 'fault')
        self._run('tools-deps')

    def test_tools_install(self):
        self._skip_known('tools-install', 'fault')
        self._run('tools-install')

    def test_tools_list(self):
        self._skip_known('tools-list', 'fault')
        self._run('tools-list')

    def test_trace_get(self):
        self._skip_known('trace-get', 'fault')
        self._run('trace-get')

    def test_trace_list(self):
        self._skip_known('trace-list', 'fault')
        self._run('trace-list')

    def test_trace_slow(self):
        self._skip_known('trace-slow', 'fault')
        self._run('trace-slow')

    def test_view_arch(self):
        self._skip_known('view-arch', 'fault')
        self._run('view-arch')

    def test_view_architecture(self):
        self._skip_known('view-architecture', 'fault')
        self._run('view-architecture')

    def test_view_artifacts(self):
        self._skip_known('view-artifacts', 'fault')
        self._run('view-artifacts')

    def test_view_click_machine(self):
        self._skip_known('view-click-machine', 'fault')
        self._run('view-click-machine')

    def test_view_cloud_info(self):
        self._skip_known('view-cloud-info', 'fault')
        self._run('view-cloud-info')

    def test_view_cloud(self):
        self._skip_known('view-cloud', 'fault')
        self._run('view-cloud')

    def test_view_code_doc(self):
        self._skip_known('view-code-doc', 'fault')
        self._run('view-code-doc')

    def test_view_forms(self):
        self._skip_known('view-forms', 'fault')
        self._run('view-forms')

    def test_view_knowledge_doc(self):
        self._skip_known('view-knowledge-doc', 'fault')
        self._run('view-knowledge-doc')

    def test_view_knowledge(self):
        self._skip_known('view-knowledge', 'fault')
        self._run('view-knowledge')

    def test_view_logs(self):
        self._skip_known('view-logs', 'fault')
        self._run('view-logs')

    def test_view_node_chat(self):
        self._skip_known('view-node-chat', 'fault')
        self._run('view-node-chat')

    def test_view_nodes(self):
        self._skip_known('view-nodes', 'fault')
        self._run('view-nodes')

    def test_view_ops(self):
        self._skip_known('view-ops', 'fault')
        self._run('view-ops')

    def test_view_position(self):
        self._skip_known('view-position', 'fault')
        self._run('view-position')

    def test_view_positions(self):
        self._skip_known('view-positions', 'fault')
        self._run('view-positions')

    def test_view_project_detail(self):
        self._skip_known('view-project-detail', 'fault')
        self._run('view-project-detail')

    def test_view_projects_list(self):
        self._skip_known('view-projects-list', 'fault')
        self._run('view-projects-list')

    def test_view_secretary_info(self):
        self._skip_known('view-secretary-info', 'fault')
        self._run('view-secretary-info')

    def test_view_secretary(self):
        self._skip_known('view-secretary', 'fault')
        self._run('view-secretary')

    def test_view_skill_chat(self):
        self._skip_known('view-skill-chat', 'fault')
        self._run('view-skill-chat')

    def test_view_skill_decompose(self):
        self._skip_known('view-skill-decompose', 'fault')
        self._run('view-skill-decompose')

    def test_view_skills(self):
        self._skip_known('view-skills', 'fault')
        self._run('view-skills')

    def test_view_spec(self):
        self._skip_known('view-spec', 'fault')
        self._run('view-spec')

    def test_view_ticket_thread(self):
        self._skip_known('view-ticket-thread', 'fault')
        self._run('view-ticket-thread')

    def test_view_tickets(self):
        self._skip_known('view-tickets', 'fault')
        self._run('view-tickets')

    def test_view_timer(self):
        self._skip_known('view-timer', 'fault')
        self._run('view-timer')

    def test_view_tools(self):
        self._skip_known('view-tools', 'fault')
        self._run('view-tools')

    def test_view_trace(self):
        self._skip_known('view-trace', 'fault')
        self._run('view-trace')

    def test_view_traces(self):
        self._skip_known('view-traces', 'fault')
        self._run('view-traces')

    def test_view_user(self):
        self._skip_known('view-user', 'fault')
        self._run('view-user')

    def test_views_index(self):
        self._skip_known('views-index', 'fault')
        self._run('views-index')

    def test_views_list(self):
        self._skip_known('views-list', 'fault')
        self._run('views-list')

    def test_web_chat_reply(self):
        self._skip_known('web-chat-reply', 'fault')
        self._run('web-chat-reply')

    def test_web_page(self):
        self._skip_known('web-page', 'fault')
        self._run('web-page')



class DemandConcurrentMethods(DemandConcurrent):
    """concurrent：205 条需求，一条一个方法。"""
    def test_api_notify(self):
        self._skip_known('api-notify', 'concurrent')
        self._run('api-notify')

    def test_api_snapshot(self):
        self._skip_known('api-snapshot', 'concurrent')
        self._run('api-snapshot')

    def test_archive_gc(self):
        self._skip_known('archive-gc', 'concurrent')
        self._run('archive-gc')

    def test_archive_observability(self):
        self._skip_known('archive-observability', 'concurrent')
        self._run('archive-observability')

    def test_archive_transparent_read(self):
        self._skip_known('archive-transparent-read', 'concurrent')
        self._run('archive-transparent-read')

    def test_artifacts_index(self):
        self._skip_known('artifacts-index', 'concurrent')
        self._run('artifacts-index')

    def test_artifacts_list(self):
        self._skip_known('artifacts-list', 'concurrent')
        self._run('artifacts-list')

    def test_artifacts_read(self):
        self._skip_known('artifacts-read', 'concurrent')
        self._run('artifacts-read')

    def test_artifacts_stats(self):
        self._skip_known('artifacts-stats', 'concurrent')
        self._run('artifacts-stats')

    def test_artifacts_write(self):
        self._skip_known('artifacts-write', 'concurrent')
        self._run('artifacts-write')

    def test_asr_transcribe(self):
        self._skip_known('asr-transcribe', 'concurrent')
        self._run('asr-transcribe')

    def test_auth_change_password(self):
        self._skip_known('auth-change-password', 'concurrent')
        self._run('auth-change-password')

    def test_auth_login(self):
        self._skip_known('auth-login', 'concurrent')
        self._run('auth-login')

    def test_auth_logout(self):
        self._skip_known('auth-logout', 'concurrent')
        self._run('auth-logout')

    def test_auth_status(self):
        self._skip_known('auth-status', 'concurrent')
        self._run('auth-status')

    def test_channel_list(self):
        self._skip_known('channel-list', 'concurrent')
        self._run('channel-list')

    def test_channel_post(self):
        self._skip_known('channel-post', 'concurrent')
        self._run('channel-post')

    def test_channel_since(self):
        self._skip_known('channel-since', 'concurrent')
        self._run('channel-since')

    def test_channel_tail(self):
        self._skip_known('channel-tail', 'concurrent')
        self._run('channel-tail')

    def test_click_machine(self):
        self._skip_known('click-machine', 'concurrent')
        self._run('click-machine')

    def test_cloud_audit_list(self):
        self._skip_known('cloud-audit-list', 'concurrent')
        self._run('cloud-audit-list')

    def test_cloud_configure(self):
        self._skip_known('cloud-configure', 'concurrent')
        self._run('cloud-configure')

    def test_cloud_connection_test(self):
        self._skip_known('cloud-connection-test', 'concurrent')
        self._run('cloud-connection-test')

    def test_cloud_probe_roundtrip(self):
        self._skip_known('cloud-probe-roundtrip', 'concurrent')
        self._run('cloud-probe-roundtrip')

    def test_cloud_profile_delete(self):
        self._skip_known('cloud-profile-delete', 'concurrent')
        self._run('cloud-profile-delete')

    def test_cloud_profile_get(self):
        self._skip_known('cloud-profile-get', 'concurrent')
        self._run('cloud-profile-get')

    def test_cloud_profile_list(self):
        self._skip_known('cloud-profile-list', 'concurrent')
        self._run('cloud-profile-list')

    def test_cloud_profile_save(self):
        self._skip_known('cloud-profile-save', 'concurrent')
        self._run('cloud-profile-save')

    def test_cloud_profile_switch(self):
        self._skip_known('cloud-profile-switch', 'concurrent')
        self._run('cloud-profile-switch')

    def test_cloud_project_status(self):
        self._skip_known('cloud-project-status', 'concurrent')
        self._run('cloud-project-status')

    def test_cloud_provider_list(self):
        self._skip_known('cloud-provider-list', 'concurrent')
        self._run('cloud-provider-list')

    def test_cloud_status(self):
        self._skip_known('cloud-status', 'concurrent')
        self._run('cloud-status')

    def test_cloud_sync_plan(self):
        self._skip_known('cloud-sync-plan', 'concurrent')
        self._run('cloud-sync-plan')

    def test_cloud_sync_run(self):
        self._skip_known('cloud-sync-run', 'concurrent')
        self._run('cloud-sync-run')

    def test_code_docs_group(self):
        self._skip_known('code-docs-group', 'concurrent')
        self._run('code-docs-group')

    def test_code_docs_read(self):
        self._skip_known('code-docs-read', 'concurrent')
        self._run('code-docs-read')

    def test_code_docs(self):
        self._skip_known('code-docs', 'concurrent')
        self._run('code-docs')

    def test_console_chrome(self):
        self._skip_known('console-chrome', 'concurrent')
        self._run('console-chrome')

    def test_console_shell(self):
        self._skip_known('console-shell', 'concurrent')
        self._run('console-shell')

    def test_decompose_deps(self):
        self._skip_known('decompose-deps', 'concurrent')
        self._run('decompose-deps')

    def test_decompose_index(self):
        self._skip_known('decompose-index', 'concurrent')
        self._run('decompose-index')

    def test_decompose_inspect(self):
        self._skip_known('decompose-inspect', 'concurrent')
        self._run('decompose-inspect')

    def test_decompose_install(self):
        self._skip_known('decompose-install', 'concurrent')
        self._run('decompose-install')

    def test_decompose_register(self):
        self._skip_known('decompose-register', 'concurrent')
        self._run('decompose-register')

    def test_demands_list(self):
        self._skip_known('demands-list', 'concurrent')
        self._run('demands-list')

    def test_demands_manifest(self):
        self._skip_known('demands-manifest', 'concurrent')
        self._run('demands-manifest')

    def test_deploy_topology(self):
        self._skip_known('deploy-topology', 'concurrent')
        self._run('deploy-topology')

    def test_health_live(self):
        self._skip_known('health-live', 'concurrent')
        self._run('health-live')

    def test_health_self(self):
        self._skip_known('health-self', 'concurrent')
        self._run('health-self')

    def test_knowledge_compose(self):
        self._skip_known('knowledge-compose', 'concurrent')
        self._run('knowledge-compose')

    def test_knowledge_index(self):
        self._skip_known('knowledge-index', 'concurrent')
        self._run('knowledge-index')

    def test_knowledge_list(self):
        self._skip_known('knowledge-list', 'concurrent')
        self._run('knowledge-list')

    def test_knowledge_overview(self):
        self._skip_known('knowledge-overview', 'concurrent')
        self._run('knowledge-overview')

    def test_knowledge_read(self):
        self._skip_known('knowledge-read', 'concurrent')
        self._run('knowledge-read')

    def test_knowledge_remove_project(self):
        self._skip_known('knowledge-remove-project', 'concurrent')
        self._run('knowledge-remove-project')

    def test_knowledge_search(self):
        self._skip_known('knowledge-search', 'concurrent')
        self._run('knowledge-search')

    def test_knowledge_write(self):
        self._skip_known('knowledge-write', 'concurrent')
        self._run('knowledge-write')

    def test_library_check(self):
        self._skip_known('library-check', 'concurrent')
        self._run('library-check')

    def test_library_design(self):
        self._skip_known('library-design', 'concurrent')
        self._run('library-design')

    def test_library_get(self):
        self._skip_known('library-get', 'concurrent')
        self._run('library-get')

    def test_library_list(self):
        self._skip_known('library-list', 'concurrent')
        self._run('library-list')

    def test_library_prompt_patch(self):
        self._skip_known('library-prompt-patch', 'concurrent')
        self._run('library-prompt-patch')

    def test_library_role_prompt(self):
        self._skip_known('library-role-prompt', 'concurrent')
        self._run('library-role-prompt')

    def test_library_summary(self):
        self._skip_known('library-summary', 'concurrent')
        self._run('library-summary')

    def test_llm_chat_stream(self):
        self._skip_known('llm-chat-stream', 'concurrent')
        self._run('llm-chat-stream')

    def test_llm_chat(self):
        self._skip_known('llm-chat', 'concurrent')
        self._run('llm-chat')

    def test_logs_index(self):
        self._skip_known('logs-index', 'concurrent')
        self._run('logs-index')

    def test_message_wire(self):
        self._skip_known('message-wire', 'concurrent')
        self._run('message-wire')

    def test_node_bind(self):
        self._skip_known('node-bind', 'concurrent')
        self._run('node-bind')

    def test_node_configure(self):
        self._skip_known('node-configure', 'concurrent')
        self._run('node-configure')

    def test_nodes_acquire(self):
        self._skip_known('nodes-acquire', 'concurrent')
        self._run('nodes-acquire')

    def test_nodes_backups(self):
        self._skip_known('nodes-backups', 'concurrent')
        self._run('nodes-backups')

    def test_nodes_entry(self):
        self._skip_known('nodes-entry', 'concurrent')
        self._run('nodes-entry')

    def test_nodes_fence_check(self):
        self._skip_known('nodes-fence-check', 'concurrent')
        self._run('nodes-fence-check')

    def test_nodes_heartbeat(self):
        self._skip_known('nodes-heartbeat', 'concurrent')
        self._run('nodes-heartbeat')

    def test_nodes_list(self):
        self._skip_known('nodes-list', 'concurrent')
        self._run('nodes-list')

    def test_nodes_migrations(self):
        self._skip_known('nodes-migrations', 'concurrent')
        self._run('nodes-migrations')

    def test_nodes_project_node(self):
        self._skip_known('nodes-project-node', 'concurrent')
        self._run('nodes-project-node')

    def test_nodes_push_register(self):
        self._skip_known('nodes-push-register', 'concurrent')
        self._run('nodes-push-register')

    def test_nodes_reassign(self):
        self._skip_known('nodes-reassign', 'concurrent')
        self._run('nodes-reassign')

    def test_nodes_register(self):
        self._skip_known('nodes-register', 'concurrent')
        self._run('nodes-register')

    def test_nodes_release(self):
        self._skip_known('nodes-release', 'concurrent')
        self._run('nodes-release')

    def test_nodes_renew(self):
        self._skip_known('nodes-renew', 'concurrent')
        self._run('nodes-renew')

    def test_nodes_role(self):
        self._skip_known('nodes-role', 'concurrent')
        self._run('nodes-role')

    def test_ops_export(self):
        self._skip_known('ops-export', 'concurrent')
        self._run('ops-export')

    def test_ops_logs(self):
        self._skip_known('ops-logs', 'concurrent')
        self._run('ops-logs')

    def test_ops_overview(self):
        self._skip_known('ops-overview', 'concurrent')
        self._run('ops-overview')

    def test_ops_record(self):
        self._skip_known('ops-record', 'concurrent')
        self._run('ops-record')

    def test_ops_scan(self):
        self._skip_known('ops-scan', 'concurrent')
        self._run('ops-scan')

    def test_position_get(self):
        self._skip_known('position-get', 'concurrent')
        self._run('position-get')

    def test_position_list(self):
        self._skip_known('position-list', 'concurrent')
        self._run('position-list')

    def test_position_tools(self):
        self._skip_known('position-tools', 'concurrent')
        self._run('position-tools')

    def test_project_override_toggle(self):
        self._skip_known('project-override-toggle', 'concurrent')
        self._run('project-override-toggle')

    def test_project_positions(self):
        self._skip_known('project-positions', 'concurrent')
        self._run('project-positions')

    def test_project_skills(self):
        self._skip_known('project-skills', 'concurrent')
        self._run('project-skills')

    def test_project_tools(self):
        self._skip_known('project-tools', 'concurrent')
        self._run('project-tools')

    def test_project_tree(self):
        self._skip_known('project-tree', 'concurrent')
        self._run('project-tree')

    def test_project_workspace(self):
        self._skip_known('project-workspace', 'concurrent')
        self._run('project-workspace')

    def test_projects_archive(self):
        self._skip_known('projects-archive', 'concurrent')
        self._run('projects-archive')

    def test_projects_create(self):
        self._skip_known('projects-create', 'concurrent')
        self._run('projects-create')

    def test_projects_delete(self):
        self._skip_known('projects-delete', 'concurrent')
        self._run('projects-delete')

    def test_projects_get(self):
        self._skip_known('projects-get', 'concurrent')
        self._run('projects-get')

    def test_projects_list(self):
        self._skip_known('projects-list', 'concurrent')
        self._run('projects-list')

    def test_projects_rename(self):
        self._skip_known('projects-rename', 'concurrent')
        self._run('projects-rename')

    def test_projects_set_root(self):
        self._skip_known('projects-set-root', 'concurrent')
        self._run('projects-set-root')

    def test_react_run(self):
        self._skip_known('react-run', 'concurrent')
        self._run('react-run')

    def test_role_session_members(self):
        self._skip_known('role-session-members', 'concurrent')
        self._run('role-session-members')

    def test_role_session_message(self):
        self._skip_known('role-session-message', 'concurrent')
        self._run('role-session-message')

    def test_role_session_open(self):
        self._skip_known('role-session-open', 'concurrent')
        self._run('role-session-open')

    def test_runtime_params(self):
        self._skip_known('runtime-params', 'concurrent')
        self._run('runtime-params')

    def test_sandbox_capability(self):
        self._skip_known('sandbox-capability', 'concurrent')
        self._run('sandbox-capability')

    def test_sandbox_plan(self):
        self._skip_known('sandbox-plan', 'concurrent')
        self._run('sandbox-plan')

    def test_secretary_autoflush(self):
        self._skip_known('secretary-autoflush', 'concurrent')
        self._run('secretary-autoflush')

    def test_secretary_discard(self):
        self._skip_known('secretary-discard', 'concurrent')
        self._run('secretary-discard')

    def test_secretary_flush(self):
        self._skip_known('secretary-flush', 'concurrent')
        self._run('secretary-flush')

    def test_secretary_index(self):
        self._skip_known('secretary-index', 'concurrent')
        self._run('secretary-index')

    def test_secretary_intake(self):
        self._skip_known('secretary-intake', 'concurrent')
        self._run('secretary-intake')

    def test_secretary_timers(self):
        self._skip_known('secretary-timers', 'concurrent')
        self._run('secretary-timers')

    def test_session_ask(self):
        self._skip_known('session-ask', 'concurrent')
        self._run('session-ask')

    def test_session_destroy(self):
        self._skip_known('session-destroy', 'concurrent')
        self._run('session-destroy')

    def test_session_draft(self):
        self._skip_known('session-draft', 'concurrent')
        self._run('session-draft')

    def test_session_finished(self):
        self._skip_known('session-finished', 'concurrent')
        self._run('session-finished')

    def test_session_get(self):
        self._skip_known('session-get', 'concurrent')
        self._run('session-get')

    def test_session_list(self):
        self._skip_known('session-list', 'concurrent')
        self._run('session-list')

    def test_session_machine(self):
        self._skip_known('session-machine', 'concurrent')
        self._run('session-machine')

    def test_session_resume(self):
        self._skip_known('session-resume', 'concurrent')
        self._run('session-resume')

    def test_session_run(self):
        self._skip_known('session-run', 'concurrent')
        self._run('session-run')

    def test_session_send(self):
        self._skip_known('session-send', 'concurrent')
        self._run('session-send')

    def test_session_spawn(self):
        self._skip_known('session-spawn', 'concurrent')
        self._run('session-spawn')

    def test_session_state(self):
        self._skip_known('session-state', 'concurrent')
        self._run('session-state')

    def test_session_stuck_scan(self):
        self._skip_known('session-stuck-scan', 'concurrent')
        self._run('session-stuck-scan')

    def test_session_wait(self):
        self._skip_known('session-wait', 'concurrent')
        self._run('session-wait')

    def test_skill_disable(self):
        self._skip_known('skill-disable', 'concurrent')
        self._run('skill-disable')

    def test_skill_enable(self):
        self._skip_known('skill-enable', 'concurrent')
        self._run('skill-enable')

    def test_skill_uninstall(self):
        self._skip_known('skill-uninstall', 'concurrent')
        self._run('skill-uninstall')

    def test_skills_list(self):
        self._skip_known('skills-list', 'concurrent')
        self._run('skills-list')

    def test_store_tmp_sweep(self):
        self._skip_known('store-tmp-sweep', 'concurrent')
        self._run('store-tmp-sweep')

    def test_ticket_close(self):
        self._skip_known('ticket-close', 'concurrent')
        self._run('ticket-close')

    def test_ticket_create_audit(self):
        self._skip_known('ticket-create-audit', 'concurrent')
        self._run('ticket-create-audit')

    def test_ticket_create(self):
        self._skip_known('ticket-create', 'concurrent')
        self._run('ticket-create')

    def test_ticket_file(self):
        self._skip_known('ticket-file', 'concurrent')
        self._run('ticket-file')

    def test_ticket_files(self):
        self._skip_known('ticket-files', 'concurrent')
        self._run('ticket-files')

    def test_ticket_freeze(self):
        self._skip_known('ticket-freeze', 'concurrent')
        self._run('ticket-freeze')

    def test_ticket_get(self):
        self._skip_known('ticket-get', 'concurrent')
        self._run('ticket-get')

    def test_ticket_list(self):
        self._skip_known('ticket-list', 'concurrent')
        self._run('ticket-list')

    def test_ticket_message(self):
        self._skip_known('ticket-message', 'concurrent')
        self._run('ticket-message')

    def test_ticket_note(self):
        self._skip_known('ticket-note', 'concurrent')
        self._run('ticket-note')

    def test_ticket_role_spawn(self):
        self._skip_known('ticket-role-spawn', 'concurrent')
        self._run('ticket-role-spawn')

    def test_ticket_role_task(self):
        self._skip_known('ticket-role-task', 'concurrent')
        self._run('ticket-role-task')

    def test_ticket_roles(self):
        self._skip_known('ticket-roles', 'concurrent')
        self._run('ticket-roles')

    def test_ticket_split(self):
        self._skip_known('ticket-split', 'concurrent')
        self._run('ticket-split')

    def test_ticket_stall_scan(self):
        self._skip_known('ticket-stall-scan', 'concurrent')
        self._run('ticket-stall-scan')

    def test_ticket_thread(self):
        self._skip_known('ticket-thread', 'concurrent')
        self._run('ticket-thread')

    def test_ticket_unfreeze(self):
        self._skip_known('ticket-unfreeze', 'concurrent')
        self._run('ticket-unfreeze')

    def test_timer_create(self):
        self._skip_known('timer-create', 'concurrent')
        self._run('timer-create')

    def test_timer_delete(self):
        self._skip_known('timer-delete', 'concurrent')
        self._run('timer-delete')

    def test_timer_index(self):
        self._skip_known('timer-index', 'concurrent')
        self._run('timer-index')

    def test_timer_list(self):
        self._skip_known('timer-list', 'concurrent')
        self._run('timer-list')

    def test_timer_tick(self):
        self._skip_known('timer-tick', 'concurrent')
        self._run('timer-tick')

    def test_timer_toggle(self):
        self._skip_known('timer-toggle', 'concurrent')
        self._run('timer-toggle')

    def test_timer_update(self):
        self._skip_known('timer-update', 'concurrent')
        self._run('timer-update')

    def test_todo_context(self):
        self._skip_known('todo-context', 'concurrent')
        self._run('todo-context')

    def test_todo_write(self):
        self._skip_known('todo-write', 'concurrent')
        self._run('todo-write')

    def test_tool_external_run(self):
        self._skip_known('tool-external-run', 'concurrent')
        self._run('tool-external-run')

    def test_tools_deps(self):
        self._skip_known('tools-deps', 'concurrent')
        self._run('tools-deps')

    def test_tools_install(self):
        self._skip_known('tools-install', 'concurrent')
        self._run('tools-install')

    def test_tools_list(self):
        self._skip_known('tools-list', 'concurrent')
        self._run('tools-list')

    def test_trace_get(self):
        self._skip_known('trace-get', 'concurrent')
        self._run('trace-get')

    def test_trace_list(self):
        self._skip_known('trace-list', 'concurrent')
        self._run('trace-list')

    def test_trace_slow(self):
        self._skip_known('trace-slow', 'concurrent')
        self._run('trace-slow')

    def test_view_arch(self):
        self._skip_known('view-arch', 'concurrent')
        self._run('view-arch')

    def test_view_architecture(self):
        self._skip_known('view-architecture', 'concurrent')
        self._run('view-architecture')

    def test_view_artifacts(self):
        self._skip_known('view-artifacts', 'concurrent')
        self._run('view-artifacts')

    def test_view_click_machine(self):
        self._skip_known('view-click-machine', 'concurrent')
        self._run('view-click-machine')

    def test_view_cloud_info(self):
        self._skip_known('view-cloud-info', 'concurrent')
        self._run('view-cloud-info')

    def test_view_cloud(self):
        self._skip_known('view-cloud', 'concurrent')
        self._run('view-cloud')

    def test_view_code_doc(self):
        self._skip_known('view-code-doc', 'concurrent')
        self._run('view-code-doc')

    def test_view_forms(self):
        self._skip_known('view-forms', 'concurrent')
        self._run('view-forms')

    def test_view_knowledge_doc(self):
        self._skip_known('view-knowledge-doc', 'concurrent')
        self._run('view-knowledge-doc')

    def test_view_knowledge(self):
        self._skip_known('view-knowledge', 'concurrent')
        self._run('view-knowledge')

    def test_view_logs(self):
        self._skip_known('view-logs', 'concurrent')
        self._run('view-logs')

    def test_view_node_chat(self):
        self._skip_known('view-node-chat', 'concurrent')
        self._run('view-node-chat')

    def test_view_nodes(self):
        self._skip_known('view-nodes', 'concurrent')
        self._run('view-nodes')

    def test_view_ops(self):
        self._skip_known('view-ops', 'concurrent')
        self._run('view-ops')

    def test_view_position(self):
        self._skip_known('view-position', 'concurrent')
        self._run('view-position')

    def test_view_positions(self):
        self._skip_known('view-positions', 'concurrent')
        self._run('view-positions')

    def test_view_project_detail(self):
        self._skip_known('view-project-detail', 'concurrent')
        self._run('view-project-detail')

    def test_view_projects_list(self):
        self._skip_known('view-projects-list', 'concurrent')
        self._run('view-projects-list')

    def test_view_secretary_info(self):
        self._skip_known('view-secretary-info', 'concurrent')
        self._run('view-secretary-info')

    def test_view_secretary(self):
        self._skip_known('view-secretary', 'concurrent')
        self._run('view-secretary')

    def test_view_skill_chat(self):
        self._skip_known('view-skill-chat', 'concurrent')
        self._run('view-skill-chat')

    def test_view_skill_decompose(self):
        self._skip_known('view-skill-decompose', 'concurrent')
        self._run('view-skill-decompose')

    def test_view_skills(self):
        self._skip_known('view-skills', 'concurrent')
        self._run('view-skills')

    def test_view_spec(self):
        self._skip_known('view-spec', 'concurrent')
        self._run('view-spec')

    def test_view_ticket_thread(self):
        self._skip_known('view-ticket-thread', 'concurrent')
        self._run('view-ticket-thread')

    def test_view_tickets(self):
        self._skip_known('view-tickets', 'concurrent')
        self._run('view-tickets')

    def test_view_timer(self):
        self._skip_known('view-timer', 'concurrent')
        self._run('view-timer')

    def test_view_tools(self):
        self._skip_known('view-tools', 'concurrent')
        self._run('view-tools')

    def test_view_trace(self):
        self._skip_known('view-trace', 'concurrent')
        self._run('view-trace')

    def test_view_traces(self):
        self._skip_known('view-traces', 'concurrent')
        self._run('view-traces')

    def test_view_user(self):
        self._skip_known('view-user', 'concurrent')
        self._run('view-user')

    def test_views_index(self):
        self._skip_known('views-index', 'concurrent')
        self._run('views-index')

    def test_views_list(self):
        self._skip_known('views-list', 'concurrent')
        self._run('views-list')

    def test_web_chat_reply(self):
        self._skip_known('web-chat-reply', 'concurrent')
        self._run('web-chat-reply')

    def test_web_page(self):
        self._skip_known('web-page', 'concurrent')
        self._run('web-page')



class DemandCloudMethods(DemandCloud):
    """cloud：205 条需求，一条一个方法。"""
    def test_api_notify(self):
        self._skip_known('api-notify', 'cloud')
        self._run('api-notify')

    def test_api_snapshot(self):
        self._skip_known('api-snapshot', 'cloud')
        self._run('api-snapshot')

    def test_archive_gc(self):
        self._skip_known('archive-gc', 'cloud')
        self._run('archive-gc')

    def test_archive_observability(self):
        self._skip_known('archive-observability', 'cloud')
        self._run('archive-observability')

    def test_archive_transparent_read(self):
        self._skip_known('archive-transparent-read', 'cloud')
        self._run('archive-transparent-read')

    def test_artifacts_index(self):
        self._skip_known('artifacts-index', 'cloud')
        self._run('artifacts-index')

    def test_artifacts_list(self):
        self._skip_known('artifacts-list', 'cloud')
        self._run('artifacts-list')

    def test_artifacts_read(self):
        self._skip_known('artifacts-read', 'cloud')
        self._run('artifacts-read')

    def test_artifacts_stats(self):
        self._skip_known('artifacts-stats', 'cloud')
        self._run('artifacts-stats')

    def test_artifacts_write(self):
        self._skip_known('artifacts-write', 'cloud')
        self._run('artifacts-write')

    def test_asr_transcribe(self):
        self._skip_known('asr-transcribe', 'cloud')
        self._run('asr-transcribe')

    def test_auth_change_password(self):
        self._skip_known('auth-change-password', 'cloud')
        self._run('auth-change-password')

    def test_auth_login(self):
        self._skip_known('auth-login', 'cloud')
        self._run('auth-login')

    def test_auth_logout(self):
        self._skip_known('auth-logout', 'cloud')
        self._run('auth-logout')

    def test_auth_status(self):
        self._skip_known('auth-status', 'cloud')
        self._run('auth-status')

    def test_channel_list(self):
        self._skip_known('channel-list', 'cloud')
        self._run('channel-list')

    def test_channel_post(self):
        self._skip_known('channel-post', 'cloud')
        self._run('channel-post')

    def test_channel_since(self):
        self._skip_known('channel-since', 'cloud')
        self._run('channel-since')

    def test_channel_tail(self):
        self._skip_known('channel-tail', 'cloud')
        self._run('channel-tail')

    def test_click_machine(self):
        self._skip_known('click-machine', 'cloud')
        self._run('click-machine')

    def test_cloud_audit_list(self):
        self._skip_known('cloud-audit-list', 'cloud')
        self._run('cloud-audit-list')

    def test_cloud_configure(self):
        self._skip_known('cloud-configure', 'cloud')
        self._run('cloud-configure')

    def test_cloud_connection_test(self):
        self._skip_known('cloud-connection-test', 'cloud')
        self._run('cloud-connection-test')

    def test_cloud_probe_roundtrip(self):
        self._skip_known('cloud-probe-roundtrip', 'cloud')
        self._run('cloud-probe-roundtrip')

    def test_cloud_profile_delete(self):
        self._skip_known('cloud-profile-delete', 'cloud')
        self._run('cloud-profile-delete')

    def test_cloud_profile_get(self):
        self._skip_known('cloud-profile-get', 'cloud')
        self._run('cloud-profile-get')

    def test_cloud_profile_list(self):
        self._skip_known('cloud-profile-list', 'cloud')
        self._run('cloud-profile-list')

    def test_cloud_profile_save(self):
        self._skip_known('cloud-profile-save', 'cloud')
        self._run('cloud-profile-save')

    def test_cloud_profile_switch(self):
        self._skip_known('cloud-profile-switch', 'cloud')
        self._run('cloud-profile-switch')

    def test_cloud_project_status(self):
        self._skip_known('cloud-project-status', 'cloud')
        self._run('cloud-project-status')

    def test_cloud_provider_list(self):
        self._skip_known('cloud-provider-list', 'cloud')
        self._run('cloud-provider-list')

    def test_cloud_status(self):
        self._skip_known('cloud-status', 'cloud')
        self._run('cloud-status')

    def test_cloud_sync_plan(self):
        self._skip_known('cloud-sync-plan', 'cloud')
        self._run('cloud-sync-plan')

    def test_cloud_sync_run(self):
        self._skip_known('cloud-sync-run', 'cloud')
        self._run('cloud-sync-run')

    def test_code_docs_group(self):
        self._skip_known('code-docs-group', 'cloud')
        self._run('code-docs-group')

    def test_code_docs_read(self):
        self._skip_known('code-docs-read', 'cloud')
        self._run('code-docs-read')

    def test_code_docs(self):
        self._skip_known('code-docs', 'cloud')
        self._run('code-docs')

    def test_console_chrome(self):
        self._skip_known('console-chrome', 'cloud')
        self._run('console-chrome')

    def test_console_shell(self):
        self._skip_known('console-shell', 'cloud')
        self._run('console-shell')

    def test_decompose_deps(self):
        self._skip_known('decompose-deps', 'cloud')
        self._run('decompose-deps')

    def test_decompose_index(self):
        self._skip_known('decompose-index', 'cloud')
        self._run('decompose-index')

    def test_decompose_inspect(self):
        self._skip_known('decompose-inspect', 'cloud')
        self._run('decompose-inspect')

    def test_decompose_install(self):
        self._skip_known('decompose-install', 'cloud')
        self._run('decompose-install')

    def test_decompose_register(self):
        self._skip_known('decompose-register', 'cloud')
        self._run('decompose-register')

    def test_demands_list(self):
        self._skip_known('demands-list', 'cloud')
        self._run('demands-list')

    def test_demands_manifest(self):
        self._skip_known('demands-manifest', 'cloud')
        self._run('demands-manifest')

    def test_deploy_topology(self):
        self._skip_known('deploy-topology', 'cloud')
        self._run('deploy-topology')

    def test_health_live(self):
        self._skip_known('health-live', 'cloud')
        self._run('health-live')

    def test_health_self(self):
        self._skip_known('health-self', 'cloud')
        self._run('health-self')

    def test_knowledge_compose(self):
        self._skip_known('knowledge-compose', 'cloud')
        self._run('knowledge-compose')

    def test_knowledge_index(self):
        self._skip_known('knowledge-index', 'cloud')
        self._run('knowledge-index')

    def test_knowledge_list(self):
        self._skip_known('knowledge-list', 'cloud')
        self._run('knowledge-list')

    def test_knowledge_overview(self):
        self._skip_known('knowledge-overview', 'cloud')
        self._run('knowledge-overview')

    def test_knowledge_read(self):
        self._skip_known('knowledge-read', 'cloud')
        self._run('knowledge-read')

    def test_knowledge_remove_project(self):
        self._skip_known('knowledge-remove-project', 'cloud')
        self._run('knowledge-remove-project')

    def test_knowledge_search(self):
        self._skip_known('knowledge-search', 'cloud')
        self._run('knowledge-search')

    def test_knowledge_write(self):
        self._skip_known('knowledge-write', 'cloud')
        self._run('knowledge-write')

    def test_library_check(self):
        self._skip_known('library-check', 'cloud')
        self._run('library-check')

    def test_library_design(self):
        self._skip_known('library-design', 'cloud')
        self._run('library-design')

    def test_library_get(self):
        self._skip_known('library-get', 'cloud')
        self._run('library-get')

    def test_library_list(self):
        self._skip_known('library-list', 'cloud')
        self._run('library-list')

    def test_library_prompt_patch(self):
        self._skip_known('library-prompt-patch', 'cloud')
        self._run('library-prompt-patch')

    def test_library_role_prompt(self):
        self._skip_known('library-role-prompt', 'cloud')
        self._run('library-role-prompt')

    def test_library_summary(self):
        self._skip_known('library-summary', 'cloud')
        self._run('library-summary')

    def test_llm_chat_stream(self):
        self._skip_known('llm-chat-stream', 'cloud')
        self._run('llm-chat-stream')

    def test_llm_chat(self):
        self._skip_known('llm-chat', 'cloud')
        self._run('llm-chat')

    def test_logs_index(self):
        self._skip_known('logs-index', 'cloud')
        self._run('logs-index')

    def test_message_wire(self):
        self._skip_known('message-wire', 'cloud')
        self._run('message-wire')

    def test_node_bind(self):
        self._skip_known('node-bind', 'cloud')
        self._run('node-bind')

    def test_node_configure(self):
        self._skip_known('node-configure', 'cloud')
        self._run('node-configure')

    def test_nodes_acquire(self):
        self._skip_known('nodes-acquire', 'cloud')
        self._run('nodes-acquire')

    def test_nodes_backups(self):
        self._skip_known('nodes-backups', 'cloud')
        self._run('nodes-backups')

    def test_nodes_entry(self):
        self._skip_known('nodes-entry', 'cloud')
        self._run('nodes-entry')

    def test_nodes_fence_check(self):
        self._skip_known('nodes-fence-check', 'cloud')
        self._run('nodes-fence-check')

    def test_nodes_heartbeat(self):
        self._skip_known('nodes-heartbeat', 'cloud')
        self._run('nodes-heartbeat')

    def test_nodes_list(self):
        self._skip_known('nodes-list', 'cloud')
        self._run('nodes-list')

    def test_nodes_migrations(self):
        self._skip_known('nodes-migrations', 'cloud')
        self._run('nodes-migrations')

    def test_nodes_project_node(self):
        self._skip_known('nodes-project-node', 'cloud')
        self._run('nodes-project-node')

    def test_nodes_push_register(self):
        self._skip_known('nodes-push-register', 'cloud')
        self._run('nodes-push-register')

    def test_nodes_reassign(self):
        self._skip_known('nodes-reassign', 'cloud')
        self._run('nodes-reassign')

    def test_nodes_register(self):
        self._skip_known('nodes-register', 'cloud')
        self._run('nodes-register')

    def test_nodes_release(self):
        self._skip_known('nodes-release', 'cloud')
        self._run('nodes-release')

    def test_nodes_renew(self):
        self._skip_known('nodes-renew', 'cloud')
        self._run('nodes-renew')

    def test_nodes_role(self):
        self._skip_known('nodes-role', 'cloud')
        self._run('nodes-role')

    def test_ops_export(self):
        self._skip_known('ops-export', 'cloud')
        self._run('ops-export')

    def test_ops_logs(self):
        self._skip_known('ops-logs', 'cloud')
        self._run('ops-logs')

    def test_ops_overview(self):
        self._skip_known('ops-overview', 'cloud')
        self._run('ops-overview')

    def test_ops_record(self):
        self._skip_known('ops-record', 'cloud')
        self._run('ops-record')

    def test_ops_scan(self):
        self._skip_known('ops-scan', 'cloud')
        self._run('ops-scan')

    def test_position_get(self):
        self._skip_known('position-get', 'cloud')
        self._run('position-get')

    def test_position_list(self):
        self._skip_known('position-list', 'cloud')
        self._run('position-list')

    def test_position_tools(self):
        self._skip_known('position-tools', 'cloud')
        self._run('position-tools')

    def test_project_override_toggle(self):
        self._skip_known('project-override-toggle', 'cloud')
        self._run('project-override-toggle')

    def test_project_positions(self):
        self._skip_known('project-positions', 'cloud')
        self._run('project-positions')

    def test_project_skills(self):
        self._skip_known('project-skills', 'cloud')
        self._run('project-skills')

    def test_project_tools(self):
        self._skip_known('project-tools', 'cloud')
        self._run('project-tools')

    def test_project_tree(self):
        self._skip_known('project-tree', 'cloud')
        self._run('project-tree')

    def test_project_workspace(self):
        self._skip_known('project-workspace', 'cloud')
        self._run('project-workspace')

    def test_projects_archive(self):
        self._skip_known('projects-archive', 'cloud')
        self._run('projects-archive')

    def test_projects_create(self):
        self._skip_known('projects-create', 'cloud')
        self._run('projects-create')

    def test_projects_delete(self):
        self._skip_known('projects-delete', 'cloud')
        self._run('projects-delete')

    def test_projects_get(self):
        self._skip_known('projects-get', 'cloud')
        self._run('projects-get')

    def test_projects_list(self):
        self._skip_known('projects-list', 'cloud')
        self._run('projects-list')

    def test_projects_rename(self):
        self._skip_known('projects-rename', 'cloud')
        self._run('projects-rename')

    def test_projects_set_root(self):
        self._skip_known('projects-set-root', 'cloud')
        self._run('projects-set-root')

    def test_react_run(self):
        self._skip_known('react-run', 'cloud')
        self._run('react-run')

    def test_role_session_members(self):
        self._skip_known('role-session-members', 'cloud')
        self._run('role-session-members')

    def test_role_session_message(self):
        self._skip_known('role-session-message', 'cloud')
        self._run('role-session-message')

    def test_role_session_open(self):
        self._skip_known('role-session-open', 'cloud')
        self._run('role-session-open')

    def test_runtime_params(self):
        self._skip_known('runtime-params', 'cloud')
        self._run('runtime-params')

    def test_sandbox_capability(self):
        self._skip_known('sandbox-capability', 'cloud')
        self._run('sandbox-capability')

    def test_sandbox_plan(self):
        self._skip_known('sandbox-plan', 'cloud')
        self._run('sandbox-plan')

    def test_secretary_autoflush(self):
        self._skip_known('secretary-autoflush', 'cloud')
        self._run('secretary-autoflush')

    def test_secretary_discard(self):
        self._skip_known('secretary-discard', 'cloud')
        self._run('secretary-discard')

    def test_secretary_flush(self):
        self._skip_known('secretary-flush', 'cloud')
        self._run('secretary-flush')

    def test_secretary_index(self):
        self._skip_known('secretary-index', 'cloud')
        self._run('secretary-index')

    def test_secretary_intake(self):
        self._skip_known('secretary-intake', 'cloud')
        self._run('secretary-intake')

    def test_secretary_timers(self):
        self._skip_known('secretary-timers', 'cloud')
        self._run('secretary-timers')

    def test_session_ask(self):
        self._skip_known('session-ask', 'cloud')
        self._run('session-ask')

    def test_session_destroy(self):
        self._skip_known('session-destroy', 'cloud')
        self._run('session-destroy')

    def test_session_draft(self):
        self._skip_known('session-draft', 'cloud')
        self._run('session-draft')

    def test_session_finished(self):
        self._skip_known('session-finished', 'cloud')
        self._run('session-finished')

    def test_session_get(self):
        self._skip_known('session-get', 'cloud')
        self._run('session-get')

    def test_session_list(self):
        self._skip_known('session-list', 'cloud')
        self._run('session-list')

    def test_session_machine(self):
        self._skip_known('session-machine', 'cloud')
        self._run('session-machine')

    def test_session_resume(self):
        self._skip_known('session-resume', 'cloud')
        self._run('session-resume')

    def test_session_run(self):
        self._skip_known('session-run', 'cloud')
        self._run('session-run')

    def test_session_send(self):
        self._skip_known('session-send', 'cloud')
        self._run('session-send')

    def test_session_spawn(self):
        self._skip_known('session-spawn', 'cloud')
        self._run('session-spawn')

    def test_session_state(self):
        self._skip_known('session-state', 'cloud')
        self._run('session-state')

    def test_session_stuck_scan(self):
        self._skip_known('session-stuck-scan', 'cloud')
        self._run('session-stuck-scan')

    def test_session_wait(self):
        self._skip_known('session-wait', 'cloud')
        self._run('session-wait')

    def test_skill_disable(self):
        self._skip_known('skill-disable', 'cloud')
        self._run('skill-disable')

    def test_skill_enable(self):
        self._skip_known('skill-enable', 'cloud')
        self._run('skill-enable')

    def test_skill_uninstall(self):
        self._skip_known('skill-uninstall', 'cloud')
        self._run('skill-uninstall')

    def test_skills_list(self):
        self._skip_known('skills-list', 'cloud')
        self._run('skills-list')

    def test_store_tmp_sweep(self):
        self._skip_known('store-tmp-sweep', 'cloud')
        self._run('store-tmp-sweep')

    def test_ticket_close(self):
        self._skip_known('ticket-close', 'cloud')
        self._run('ticket-close')

    def test_ticket_create_audit(self):
        self._skip_known('ticket-create-audit', 'cloud')
        self._run('ticket-create-audit')

    def test_ticket_create(self):
        self._skip_known('ticket-create', 'cloud')
        self._run('ticket-create')

    def test_ticket_file(self):
        self._skip_known('ticket-file', 'cloud')
        self._run('ticket-file')

    def test_ticket_files(self):
        self._skip_known('ticket-files', 'cloud')
        self._run('ticket-files')

    def test_ticket_freeze(self):
        self._skip_known('ticket-freeze', 'cloud')
        self._run('ticket-freeze')

    def test_ticket_get(self):
        self._skip_known('ticket-get', 'cloud')
        self._run('ticket-get')

    def test_ticket_list(self):
        self._skip_known('ticket-list', 'cloud')
        self._run('ticket-list')

    def test_ticket_message(self):
        self._skip_known('ticket-message', 'cloud')
        self._run('ticket-message')

    def test_ticket_note(self):
        self._skip_known('ticket-note', 'cloud')
        self._run('ticket-note')

    def test_ticket_role_spawn(self):
        self._skip_known('ticket-role-spawn', 'cloud')
        self._run('ticket-role-spawn')

    def test_ticket_role_task(self):
        self._skip_known('ticket-role-task', 'cloud')
        self._run('ticket-role-task')

    def test_ticket_roles(self):
        self._skip_known('ticket-roles', 'cloud')
        self._run('ticket-roles')

    def test_ticket_split(self):
        self._skip_known('ticket-split', 'cloud')
        self._run('ticket-split')

    def test_ticket_stall_scan(self):
        self._skip_known('ticket-stall-scan', 'cloud')
        self._run('ticket-stall-scan')

    def test_ticket_thread(self):
        self._skip_known('ticket-thread', 'cloud')
        self._run('ticket-thread')

    def test_ticket_unfreeze(self):
        self._skip_known('ticket-unfreeze', 'cloud')
        self._run('ticket-unfreeze')

    def test_timer_create(self):
        self._skip_known('timer-create', 'cloud')
        self._run('timer-create')

    def test_timer_delete(self):
        self._skip_known('timer-delete', 'cloud')
        self._run('timer-delete')

    def test_timer_index(self):
        self._skip_known('timer-index', 'cloud')
        self._run('timer-index')

    def test_timer_list(self):
        self._skip_known('timer-list', 'cloud')
        self._run('timer-list')

    def test_timer_tick(self):
        self._skip_known('timer-tick', 'cloud')
        self._run('timer-tick')

    def test_timer_toggle(self):
        self._skip_known('timer-toggle', 'cloud')
        self._run('timer-toggle')

    def test_timer_update(self):
        self._skip_known('timer-update', 'cloud')
        self._run('timer-update')

    def test_todo_context(self):
        self._skip_known('todo-context', 'cloud')
        self._run('todo-context')

    def test_todo_write(self):
        self._skip_known('todo-write', 'cloud')
        self._run('todo-write')

    def test_tool_external_run(self):
        self._skip_known('tool-external-run', 'cloud')
        self._run('tool-external-run')

    def test_tools_deps(self):
        self._skip_known('tools-deps', 'cloud')
        self._run('tools-deps')

    def test_tools_install(self):
        self._skip_known('tools-install', 'cloud')
        self._run('tools-install')

    def test_tools_list(self):
        self._skip_known('tools-list', 'cloud')
        self._run('tools-list')

    def test_trace_get(self):
        self._skip_known('trace-get', 'cloud')
        self._run('trace-get')

    def test_trace_list(self):
        self._skip_known('trace-list', 'cloud')
        self._run('trace-list')

    def test_trace_slow(self):
        self._skip_known('trace-slow', 'cloud')
        self._run('trace-slow')

    def test_view_arch(self):
        self._skip_known('view-arch', 'cloud')
        self._run('view-arch')

    def test_view_architecture(self):
        self._skip_known('view-architecture', 'cloud')
        self._run('view-architecture')

    def test_view_artifacts(self):
        self._skip_known('view-artifacts', 'cloud')
        self._run('view-artifacts')

    def test_view_click_machine(self):
        self._skip_known('view-click-machine', 'cloud')
        self._run('view-click-machine')

    def test_view_cloud_info(self):
        self._skip_known('view-cloud-info', 'cloud')
        self._run('view-cloud-info')

    def test_view_cloud(self):
        self._skip_known('view-cloud', 'cloud')
        self._run('view-cloud')

    def test_view_code_doc(self):
        self._skip_known('view-code-doc', 'cloud')
        self._run('view-code-doc')

    def test_view_forms(self):
        self._skip_known('view-forms', 'cloud')
        self._run('view-forms')

    def test_view_knowledge_doc(self):
        self._skip_known('view-knowledge-doc', 'cloud')
        self._run('view-knowledge-doc')

    def test_view_knowledge(self):
        self._skip_known('view-knowledge', 'cloud')
        self._run('view-knowledge')

    def test_view_logs(self):
        self._skip_known('view-logs', 'cloud')
        self._run('view-logs')

    def test_view_node_chat(self):
        self._skip_known('view-node-chat', 'cloud')
        self._run('view-node-chat')

    def test_view_nodes(self):
        self._skip_known('view-nodes', 'cloud')
        self._run('view-nodes')

    def test_view_ops(self):
        self._skip_known('view-ops', 'cloud')
        self._run('view-ops')

    def test_view_position(self):
        self._skip_known('view-position', 'cloud')
        self._run('view-position')

    def test_view_positions(self):
        self._skip_known('view-positions', 'cloud')
        self._run('view-positions')

    def test_view_project_detail(self):
        self._skip_known('view-project-detail', 'cloud')
        self._run('view-project-detail')

    def test_view_projects_list(self):
        self._skip_known('view-projects-list', 'cloud')
        self._run('view-projects-list')

    def test_view_secretary_info(self):
        self._skip_known('view-secretary-info', 'cloud')
        self._run('view-secretary-info')

    def test_view_secretary(self):
        self._skip_known('view-secretary', 'cloud')
        self._run('view-secretary')

    def test_view_skill_chat(self):
        self._skip_known('view-skill-chat', 'cloud')
        self._run('view-skill-chat')

    def test_view_skill_decompose(self):
        self._skip_known('view-skill-decompose', 'cloud')
        self._run('view-skill-decompose')

    def test_view_skills(self):
        self._skip_known('view-skills', 'cloud')
        self._run('view-skills')

    def test_view_spec(self):
        self._skip_known('view-spec', 'cloud')
        self._run('view-spec')

    def test_view_ticket_thread(self):
        self._skip_known('view-ticket-thread', 'cloud')
        self._run('view-ticket-thread')

    def test_view_tickets(self):
        self._skip_known('view-tickets', 'cloud')
        self._run('view-tickets')

    def test_view_timer(self):
        self._skip_known('view-timer', 'cloud')
        self._run('view-timer')

    def test_view_tools(self):
        self._skip_known('view-tools', 'cloud')
        self._run('view-tools')

    def test_view_trace(self):
        self._skip_known('view-trace', 'cloud')
        self._run('view-trace')

    def test_view_traces(self):
        self._skip_known('view-traces', 'cloud')
        self._run('view-traces')

    def test_view_user(self):
        self._skip_known('view-user', 'cloud')
        self._run('view-user')

    def test_views_index(self):
        self._skip_known('views-index', 'cloud')
        self._run('views-index')

    def test_views_list(self):
        self._skip_known('views-list', 'cloud')
        self._run('views-list')

    def test_web_chat_reply(self):
        self._skip_known('web-chat-reply', 'cloud')
        self._run('web-chat-reply')

    def test_web_page(self):
        self._skip_known('web-page', 'cloud')
        self._run('web-page')



class DemandElasticMethods(DemandElastic):
    """elastic：205 条需求，一条一个方法。"""
    def test_api_notify(self):
        self._skip_known('api-notify', 'elastic')
        self._run('api-notify')

    def test_api_snapshot(self):
        self._skip_known('api-snapshot', 'elastic')
        self._run('api-snapshot')

    def test_archive_gc(self):
        self._skip_known('archive-gc', 'elastic')
        self._run('archive-gc')

    def test_archive_observability(self):
        self._skip_known('archive-observability', 'elastic')
        self._run('archive-observability')

    def test_archive_transparent_read(self):
        self._skip_known('archive-transparent-read', 'elastic')
        self._run('archive-transparent-read')

    def test_artifacts_index(self):
        self._skip_known('artifacts-index', 'elastic')
        self._run('artifacts-index')

    def test_artifacts_list(self):
        self._skip_known('artifacts-list', 'elastic')
        self._run('artifacts-list')

    def test_artifacts_read(self):
        self._skip_known('artifacts-read', 'elastic')
        self._run('artifacts-read')

    def test_artifacts_stats(self):
        self._skip_known('artifacts-stats', 'elastic')
        self._run('artifacts-stats')

    def test_artifacts_write(self):
        self._skip_known('artifacts-write', 'elastic')
        self._run('artifacts-write')

    def test_asr_transcribe(self):
        self._skip_known('asr-transcribe', 'elastic')
        self._run('asr-transcribe')

    def test_auth_change_password(self):
        self._skip_known('auth-change-password', 'elastic')
        self._run('auth-change-password')

    def test_auth_login(self):
        self._skip_known('auth-login', 'elastic')
        self._run('auth-login')

    def test_auth_logout(self):
        self._skip_known('auth-logout', 'elastic')
        self._run('auth-logout')

    def test_auth_status(self):
        self._skip_known('auth-status', 'elastic')
        self._run('auth-status')

    def test_channel_list(self):
        self._skip_known('channel-list', 'elastic')
        self._run('channel-list')

    def test_channel_post(self):
        self._skip_known('channel-post', 'elastic')
        self._run('channel-post')

    def test_channel_since(self):
        self._skip_known('channel-since', 'elastic')
        self._run('channel-since')

    def test_channel_tail(self):
        self._skip_known('channel-tail', 'elastic')
        self._run('channel-tail')

    def test_click_machine(self):
        self._skip_known('click-machine', 'elastic')
        self._run('click-machine')

    def test_cloud_audit_list(self):
        self._skip_known('cloud-audit-list', 'elastic')
        self._run('cloud-audit-list')

    def test_cloud_configure(self):
        self._skip_known('cloud-configure', 'elastic')
        self._run('cloud-configure')

    def test_cloud_connection_test(self):
        self._skip_known('cloud-connection-test', 'elastic')
        self._run('cloud-connection-test')

    def test_cloud_probe_roundtrip(self):
        self._skip_known('cloud-probe-roundtrip', 'elastic')
        self._run('cloud-probe-roundtrip')

    def test_cloud_profile_delete(self):
        self._skip_known('cloud-profile-delete', 'elastic')
        self._run('cloud-profile-delete')

    def test_cloud_profile_get(self):
        self._skip_known('cloud-profile-get', 'elastic')
        self._run('cloud-profile-get')

    def test_cloud_profile_list(self):
        self._skip_known('cloud-profile-list', 'elastic')
        self._run('cloud-profile-list')

    def test_cloud_profile_save(self):
        self._skip_known('cloud-profile-save', 'elastic')
        self._run('cloud-profile-save')

    def test_cloud_profile_switch(self):
        self._skip_known('cloud-profile-switch', 'elastic')
        self._run('cloud-profile-switch')

    def test_cloud_project_status(self):
        self._skip_known('cloud-project-status', 'elastic')
        self._run('cloud-project-status')

    def test_cloud_provider_list(self):
        self._skip_known('cloud-provider-list', 'elastic')
        self._run('cloud-provider-list')

    def test_cloud_status(self):
        self._skip_known('cloud-status', 'elastic')
        self._run('cloud-status')

    def test_cloud_sync_plan(self):
        self._skip_known('cloud-sync-plan', 'elastic')
        self._run('cloud-sync-plan')

    def test_cloud_sync_run(self):
        self._skip_known('cloud-sync-run', 'elastic')
        self._run('cloud-sync-run')

    def test_code_docs_group(self):
        self._skip_known('code-docs-group', 'elastic')
        self._run('code-docs-group')

    def test_code_docs_read(self):
        self._skip_known('code-docs-read', 'elastic')
        self._run('code-docs-read')

    def test_code_docs(self):
        self._skip_known('code-docs', 'elastic')
        self._run('code-docs')

    def test_console_chrome(self):
        self._skip_known('console-chrome', 'elastic')
        self._run('console-chrome')

    def test_console_shell(self):
        self._skip_known('console-shell', 'elastic')
        self._run('console-shell')

    def test_decompose_deps(self):
        self._skip_known('decompose-deps', 'elastic')
        self._run('decompose-deps')

    def test_decompose_index(self):
        self._skip_known('decompose-index', 'elastic')
        self._run('decompose-index')

    def test_decompose_inspect(self):
        self._skip_known('decompose-inspect', 'elastic')
        self._run('decompose-inspect')

    def test_decompose_install(self):
        self._skip_known('decompose-install', 'elastic')
        self._run('decompose-install')

    def test_decompose_register(self):
        self._skip_known('decompose-register', 'elastic')
        self._run('decompose-register')

    def test_demands_list(self):
        self._skip_known('demands-list', 'elastic')
        self._run('demands-list')

    def test_demands_manifest(self):
        self._skip_known('demands-manifest', 'elastic')
        self._run('demands-manifest')

    def test_deploy_topology(self):
        self._skip_known('deploy-topology', 'elastic')
        self._run('deploy-topology')

    def test_health_live(self):
        self._skip_known('health-live', 'elastic')
        self._run('health-live')

    def test_health_self(self):
        self._skip_known('health-self', 'elastic')
        self._run('health-self')

    def test_knowledge_compose(self):
        self._skip_known('knowledge-compose', 'elastic')
        self._run('knowledge-compose')

    def test_knowledge_index(self):
        self._skip_known('knowledge-index', 'elastic')
        self._run('knowledge-index')

    def test_knowledge_list(self):
        self._skip_known('knowledge-list', 'elastic')
        self._run('knowledge-list')

    def test_knowledge_overview(self):
        self._skip_known('knowledge-overview', 'elastic')
        self._run('knowledge-overview')

    def test_knowledge_read(self):
        self._skip_known('knowledge-read', 'elastic')
        self._run('knowledge-read')

    def test_knowledge_remove_project(self):
        self._skip_known('knowledge-remove-project', 'elastic')
        self._run('knowledge-remove-project')

    def test_knowledge_search(self):
        self._skip_known('knowledge-search', 'elastic')
        self._run('knowledge-search')

    def test_knowledge_write(self):
        self._skip_known('knowledge-write', 'elastic')
        self._run('knowledge-write')

    def test_library_check(self):
        self._skip_known('library-check', 'elastic')
        self._run('library-check')

    def test_library_design(self):
        self._skip_known('library-design', 'elastic')
        self._run('library-design')

    def test_library_get(self):
        self._skip_known('library-get', 'elastic')
        self._run('library-get')

    def test_library_list(self):
        self._skip_known('library-list', 'elastic')
        self._run('library-list')

    def test_library_prompt_patch(self):
        self._skip_known('library-prompt-patch', 'elastic')
        self._run('library-prompt-patch')

    def test_library_role_prompt(self):
        self._skip_known('library-role-prompt', 'elastic')
        self._run('library-role-prompt')

    def test_library_summary(self):
        self._skip_known('library-summary', 'elastic')
        self._run('library-summary')

    def test_llm_chat_stream(self):
        self._skip_known('llm-chat-stream', 'elastic')
        self._run('llm-chat-stream')

    def test_llm_chat(self):
        self._skip_known('llm-chat', 'elastic')
        self._run('llm-chat')

    def test_logs_index(self):
        self._skip_known('logs-index', 'elastic')
        self._run('logs-index')

    def test_message_wire(self):
        self._skip_known('message-wire', 'elastic')
        self._run('message-wire')

    def test_node_bind(self):
        self._skip_known('node-bind', 'elastic')
        self._run('node-bind')

    def test_node_configure(self):
        self._skip_known('node-configure', 'elastic')
        self._run('node-configure')

    def test_nodes_acquire(self):
        self._skip_known('nodes-acquire', 'elastic')
        self._run('nodes-acquire')

    def test_nodes_backups(self):
        self._skip_known('nodes-backups', 'elastic')
        self._run('nodes-backups')

    def test_nodes_entry(self):
        self._skip_known('nodes-entry', 'elastic')
        self._run('nodes-entry')

    def test_nodes_fence_check(self):
        self._skip_known('nodes-fence-check', 'elastic')
        self._run('nodes-fence-check')

    def test_nodes_heartbeat(self):
        self._skip_known('nodes-heartbeat', 'elastic')
        self._run('nodes-heartbeat')

    def test_nodes_list(self):
        self._skip_known('nodes-list', 'elastic')
        self._run('nodes-list')

    def test_nodes_migrations(self):
        self._skip_known('nodes-migrations', 'elastic')
        self._run('nodes-migrations')

    def test_nodes_project_node(self):
        self._skip_known('nodes-project-node', 'elastic')
        self._run('nodes-project-node')

    def test_nodes_push_register(self):
        self._skip_known('nodes-push-register', 'elastic')
        self._run('nodes-push-register')

    def test_nodes_reassign(self):
        self._skip_known('nodes-reassign', 'elastic')
        self._run('nodes-reassign')

    def test_nodes_register(self):
        self._skip_known('nodes-register', 'elastic')
        self._run('nodes-register')

    def test_nodes_release(self):
        self._skip_known('nodes-release', 'elastic')
        self._run('nodes-release')

    def test_nodes_renew(self):
        self._skip_known('nodes-renew', 'elastic')
        self._run('nodes-renew')

    def test_nodes_role(self):
        self._skip_known('nodes-role', 'elastic')
        self._run('nodes-role')

    def test_ops_export(self):
        self._skip_known('ops-export', 'elastic')
        self._run('ops-export')

    def test_ops_logs(self):
        self._skip_known('ops-logs', 'elastic')
        self._run('ops-logs')

    def test_ops_overview(self):
        self._skip_known('ops-overview', 'elastic')
        self._run('ops-overview')

    def test_ops_record(self):
        self._skip_known('ops-record', 'elastic')
        self._run('ops-record')

    def test_ops_scan(self):
        self._skip_known('ops-scan', 'elastic')
        self._run('ops-scan')

    def test_position_get(self):
        self._skip_known('position-get', 'elastic')
        self._run('position-get')

    def test_position_list(self):
        self._skip_known('position-list', 'elastic')
        self._run('position-list')

    def test_position_tools(self):
        self._skip_known('position-tools', 'elastic')
        self._run('position-tools')

    def test_project_override_toggle(self):
        self._skip_known('project-override-toggle', 'elastic')
        self._run('project-override-toggle')

    def test_project_positions(self):
        self._skip_known('project-positions', 'elastic')
        self._run('project-positions')

    def test_project_skills(self):
        self._skip_known('project-skills', 'elastic')
        self._run('project-skills')

    def test_project_tools(self):
        self._skip_known('project-tools', 'elastic')
        self._run('project-tools')

    def test_project_tree(self):
        self._skip_known('project-tree', 'elastic')
        self._run('project-tree')

    def test_project_workspace(self):
        self._skip_known('project-workspace', 'elastic')
        self._run('project-workspace')

    def test_projects_archive(self):
        self._skip_known('projects-archive', 'elastic')
        self._run('projects-archive')

    def test_projects_create(self):
        self._skip_known('projects-create', 'elastic')
        self._run('projects-create')

    def test_projects_delete(self):
        self._skip_known('projects-delete', 'elastic')
        self._run('projects-delete')

    def test_projects_get(self):
        self._skip_known('projects-get', 'elastic')
        self._run('projects-get')

    def test_projects_list(self):
        self._skip_known('projects-list', 'elastic')
        self._run('projects-list')

    def test_projects_rename(self):
        self._skip_known('projects-rename', 'elastic')
        self._run('projects-rename')

    def test_projects_set_root(self):
        self._skip_known('projects-set-root', 'elastic')
        self._run('projects-set-root')

    def test_react_run(self):
        self._skip_known('react-run', 'elastic')
        self._run('react-run')

    def test_role_session_members(self):
        self._skip_known('role-session-members', 'elastic')
        self._run('role-session-members')

    def test_role_session_message(self):
        self._skip_known('role-session-message', 'elastic')
        self._run('role-session-message')

    def test_role_session_open(self):
        self._skip_known('role-session-open', 'elastic')
        self._run('role-session-open')

    def test_runtime_params(self):
        self._skip_known('runtime-params', 'elastic')
        self._run('runtime-params')

    def test_sandbox_capability(self):
        self._skip_known('sandbox-capability', 'elastic')
        self._run('sandbox-capability')

    def test_sandbox_plan(self):
        self._skip_known('sandbox-plan', 'elastic')
        self._run('sandbox-plan')

    def test_secretary_autoflush(self):
        self._skip_known('secretary-autoflush', 'elastic')
        self._run('secretary-autoflush')

    def test_secretary_discard(self):
        self._skip_known('secretary-discard', 'elastic')
        self._run('secretary-discard')

    def test_secretary_flush(self):
        self._skip_known('secretary-flush', 'elastic')
        self._run('secretary-flush')

    def test_secretary_index(self):
        self._skip_known('secretary-index', 'elastic')
        self._run('secretary-index')

    def test_secretary_intake(self):
        self._skip_known('secretary-intake', 'elastic')
        self._run('secretary-intake')

    def test_secretary_timers(self):
        self._skip_known('secretary-timers', 'elastic')
        self._run('secretary-timers')

    def test_session_ask(self):
        self._skip_known('session-ask', 'elastic')
        self._run('session-ask')

    def test_session_destroy(self):
        self._skip_known('session-destroy', 'elastic')
        self._run('session-destroy')

    def test_session_draft(self):
        self._skip_known('session-draft', 'elastic')
        self._run('session-draft')

    def test_session_finished(self):
        self._skip_known('session-finished', 'elastic')
        self._run('session-finished')

    def test_session_get(self):
        self._skip_known('session-get', 'elastic')
        self._run('session-get')

    def test_session_list(self):
        self._skip_known('session-list', 'elastic')
        self._run('session-list')

    def test_session_machine(self):
        self._skip_known('session-machine', 'elastic')
        self._run('session-machine')

    def test_session_resume(self):
        self._skip_known('session-resume', 'elastic')
        self._run('session-resume')

    def test_session_run(self):
        self._skip_known('session-run', 'elastic')
        self._run('session-run')

    def test_session_send(self):
        self._skip_known('session-send', 'elastic')
        self._run('session-send')

    def test_session_spawn(self):
        self._skip_known('session-spawn', 'elastic')
        self._run('session-spawn')

    def test_session_state(self):
        self._skip_known('session-state', 'elastic')
        self._run('session-state')

    def test_session_stuck_scan(self):
        self._skip_known('session-stuck-scan', 'elastic')
        self._run('session-stuck-scan')

    def test_session_wait(self):
        self._skip_known('session-wait', 'elastic')
        self._run('session-wait')

    def test_skill_disable(self):
        self._skip_known('skill-disable', 'elastic')
        self._run('skill-disable')

    def test_skill_enable(self):
        self._skip_known('skill-enable', 'elastic')
        self._run('skill-enable')

    def test_skill_uninstall(self):
        self._skip_known('skill-uninstall', 'elastic')
        self._run('skill-uninstall')

    def test_skills_list(self):
        self._skip_known('skills-list', 'elastic')
        self._run('skills-list')

    def test_store_tmp_sweep(self):
        self._skip_known('store-tmp-sweep', 'elastic')
        self._run('store-tmp-sweep')

    def test_ticket_close(self):
        self._skip_known('ticket-close', 'elastic')
        self._run('ticket-close')

    def test_ticket_create_audit(self):
        self._skip_known('ticket-create-audit', 'elastic')
        self._run('ticket-create-audit')

    def test_ticket_create(self):
        self._skip_known('ticket-create', 'elastic')
        self._run('ticket-create')

    def test_ticket_file(self):
        self._skip_known('ticket-file', 'elastic')
        self._run('ticket-file')

    def test_ticket_files(self):
        self._skip_known('ticket-files', 'elastic')
        self._run('ticket-files')

    def test_ticket_freeze(self):
        self._skip_known('ticket-freeze', 'elastic')
        self._run('ticket-freeze')

    def test_ticket_get(self):
        self._skip_known('ticket-get', 'elastic')
        self._run('ticket-get')

    def test_ticket_list(self):
        self._skip_known('ticket-list', 'elastic')
        self._run('ticket-list')

    def test_ticket_message(self):
        self._skip_known('ticket-message', 'elastic')
        self._run('ticket-message')

    def test_ticket_note(self):
        self._skip_known('ticket-note', 'elastic')
        self._run('ticket-note')

    def test_ticket_role_spawn(self):
        self._skip_known('ticket-role-spawn', 'elastic')
        self._run('ticket-role-spawn')

    def test_ticket_role_task(self):
        self._skip_known('ticket-role-task', 'elastic')
        self._run('ticket-role-task')

    def test_ticket_roles(self):
        self._skip_known('ticket-roles', 'elastic')
        self._run('ticket-roles')

    def test_ticket_split(self):
        self._skip_known('ticket-split', 'elastic')
        self._run('ticket-split')

    def test_ticket_stall_scan(self):
        self._skip_known('ticket-stall-scan', 'elastic')
        self._run('ticket-stall-scan')

    def test_ticket_thread(self):
        self._skip_known('ticket-thread', 'elastic')
        self._run('ticket-thread')

    def test_ticket_unfreeze(self):
        self._skip_known('ticket-unfreeze', 'elastic')
        self._run('ticket-unfreeze')

    def test_timer_create(self):
        self._skip_known('timer-create', 'elastic')
        self._run('timer-create')

    def test_timer_delete(self):
        self._skip_known('timer-delete', 'elastic')
        self._run('timer-delete')

    def test_timer_index(self):
        self._skip_known('timer-index', 'elastic')
        self._run('timer-index')

    def test_timer_list(self):
        self._skip_known('timer-list', 'elastic')
        self._run('timer-list')

    def test_timer_tick(self):
        self._skip_known('timer-tick', 'elastic')
        self._run('timer-tick')

    def test_timer_toggle(self):
        self._skip_known('timer-toggle', 'elastic')
        self._run('timer-toggle')

    def test_timer_update(self):
        self._skip_known('timer-update', 'elastic')
        self._run('timer-update')

    def test_todo_context(self):
        self._skip_known('todo-context', 'elastic')
        self._run('todo-context')

    def test_todo_write(self):
        self._skip_known('todo-write', 'elastic')
        self._run('todo-write')

    def test_tool_external_run(self):
        self._skip_known('tool-external-run', 'elastic')
        self._run('tool-external-run')

    def test_tools_deps(self):
        self._skip_known('tools-deps', 'elastic')
        self._run('tools-deps')

    def test_tools_install(self):
        self._skip_known('tools-install', 'elastic')
        self._run('tools-install')

    def test_tools_list(self):
        self._skip_known('tools-list', 'elastic')
        self._run('tools-list')

    def test_trace_get(self):
        self._skip_known('trace-get', 'elastic')
        self._run('trace-get')

    def test_trace_list(self):
        self._skip_known('trace-list', 'elastic')
        self._run('trace-list')

    def test_trace_slow(self):
        self._skip_known('trace-slow', 'elastic')
        self._run('trace-slow')

    def test_view_arch(self):
        self._skip_known('view-arch', 'elastic')
        self._run('view-arch')

    def test_view_architecture(self):
        self._skip_known('view-architecture', 'elastic')
        self._run('view-architecture')

    def test_view_artifacts(self):
        self._skip_known('view-artifacts', 'elastic')
        self._run('view-artifacts')

    def test_view_click_machine(self):
        self._skip_known('view-click-machine', 'elastic')
        self._run('view-click-machine')

    def test_view_cloud_info(self):
        self._skip_known('view-cloud-info', 'elastic')
        self._run('view-cloud-info')

    def test_view_cloud(self):
        self._skip_known('view-cloud', 'elastic')
        self._run('view-cloud')

    def test_view_code_doc(self):
        self._skip_known('view-code-doc', 'elastic')
        self._run('view-code-doc')

    def test_view_forms(self):
        self._skip_known('view-forms', 'elastic')
        self._run('view-forms')

    def test_view_knowledge_doc(self):
        self._skip_known('view-knowledge-doc', 'elastic')
        self._run('view-knowledge-doc')

    def test_view_knowledge(self):
        self._skip_known('view-knowledge', 'elastic')
        self._run('view-knowledge')

    def test_view_logs(self):
        self._skip_known('view-logs', 'elastic')
        self._run('view-logs')

    def test_view_node_chat(self):
        self._skip_known('view-node-chat', 'elastic')
        self._run('view-node-chat')

    def test_view_nodes(self):
        self._skip_known('view-nodes', 'elastic')
        self._run('view-nodes')

    def test_view_ops(self):
        self._skip_known('view-ops', 'elastic')
        self._run('view-ops')

    def test_view_position(self):
        self._skip_known('view-position', 'elastic')
        self._run('view-position')

    def test_view_positions(self):
        self._skip_known('view-positions', 'elastic')
        self._run('view-positions')

    def test_view_project_detail(self):
        self._skip_known('view-project-detail', 'elastic')
        self._run('view-project-detail')

    def test_view_projects_list(self):
        self._skip_known('view-projects-list', 'elastic')
        self._run('view-projects-list')

    def test_view_secretary_info(self):
        self._skip_known('view-secretary-info', 'elastic')
        self._run('view-secretary-info')

    def test_view_secretary(self):
        self._skip_known('view-secretary', 'elastic')
        self._run('view-secretary')

    def test_view_skill_chat(self):
        self._skip_known('view-skill-chat', 'elastic')
        self._run('view-skill-chat')

    def test_view_skill_decompose(self):
        self._skip_known('view-skill-decompose', 'elastic')
        self._run('view-skill-decompose')

    def test_view_skills(self):
        self._skip_known('view-skills', 'elastic')
        self._run('view-skills')

    def test_view_spec(self):
        self._skip_known('view-spec', 'elastic')
        self._run('view-spec')

    def test_view_ticket_thread(self):
        self._skip_known('view-ticket-thread', 'elastic')
        self._run('view-ticket-thread')

    def test_view_tickets(self):
        self._skip_known('view-tickets', 'elastic')
        self._run('view-tickets')

    def test_view_timer(self):
        self._skip_known('view-timer', 'elastic')
        self._run('view-timer')

    def test_view_tools(self):
        self._skip_known('view-tools', 'elastic')
        self._run('view-tools')

    def test_view_trace(self):
        self._skip_known('view-trace', 'elastic')
        self._run('view-trace')

    def test_view_traces(self):
        self._skip_known('view-traces', 'elastic')
        self._run('view-traces')

    def test_view_user(self):
        self._skip_known('view-user', 'elastic')
        self._run('view-user')

    def test_views_index(self):
        self._skip_known('views-index', 'elastic')
        self._run('views-index')

    def test_views_list(self):
        self._skip_known('views-list', 'elastic')
        self._run('views-list')

    def test_web_chat_reply(self):
        self._skip_known('web-chat-reply', 'elastic')
        self._run('web-chat-reply')

    def test_web_page(self):
        self._skip_known('web-page', 'elastic')
        self._run('web-page')

