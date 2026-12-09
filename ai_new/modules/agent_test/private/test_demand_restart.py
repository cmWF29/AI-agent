
"""逐需求重启：每条需求各自 SIGKILL 一次真实服务进程。

由 scripts/gen_demand_case_tests.py 生成，不要手改。
全量 205 次冷启动很慢（本地约半小时），默认跳过；CI 远端长跑设 AI_NEW_E2E_FULL=1 才跑。
整类只装配一次（写证据/读档位都复用同一个 ctx），把每条需求的成本压到"两次起服务"。
"""
from __future__ import annotations

import os
import signal
import unittest

from _scenes_kit import (  # noqa: F401
    ROOT, boot, free_port, http_status, load_cases, make_root, scan, spawn, stop, tokens,
)

CASES = load_cases()
FULL = os.environ.get("AI_NEW_E2E_FULL") == "1"


def _case(did):
    return dict(CASES[did], did=did)


class DemandRestart(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp, cls.root = make_root()
        cls.ctx, _loaded = boot(cls.root)

    @classmethod
    def tearDownClass(cls):
        stop(cls.ctx)
        cls.tmp.cleanup()

    def _run(self, did):
        if not FULL:
            raise unittest.SkipTest("重启全量用例由 CI 远端长跑触发（AI_NEW_E2E_FULL=1）")
        done_file = os.environ.get("AI_NEW_RESTART_STATE") or ""
        if done_file and os.path.exists(done_file):
            with open(done_file, encoding="utf-8") as fh:
                if did in fh.read().split():
                    print(chr(10) + "[resume] %s 已跑过，跳过" % did, flush=True)
                    return
        print(chr(10) + "[case] %s" % did, flush=True)

        def _alarm(signum, frame):
            raise AssertionError("%s 超过 90s 未返回" % did)

        if hasattr(signal, "SIGALRM"):  # Windows 没有 SIGALRM，靠各网络调用自身超时
            signal.signal(signal.SIGALRM, _alarm)
            signal.alarm(90)
        try:
            self._body(did)
        finally:
            if hasattr(signal, "SIGALRM"):
                signal.alarm(0)
        if done_file:
            with open(done_file, "a", encoding="utf-8") as fh:
                fh.write(did + chr(10))

    def _body(self, did):
        case = _case(did)
        token = tokens(case, "restart")[0] if tokens(case, "restart") else "tk|%s|restart|0" % did
        # 1) 这条需求自己的证据经真实 store 落盘，并记下重启前档位
        self.ctx.api.call("store.append_text",
                          {"module": "agent/logs", "path": "scenes/%s.log" % did,
                           "text": token + "\n"}, caller=None)
        before = self._shape(self.ctx, case)
        # 2) 起真服务 → 真 SIGKILL（这一条需求自己的一次中断）
        port = free_port()
        proc, log = spawn(self.root, port)
        proc.kill()
        proc.wait(timeout=15)
        log.close()
        self.assertNotEqual(proc.returncode, 0, "%s 的 SIGKILL 没生效" % did)
        # 3) 再拉起来，就绪必须绿
        proc2, log2 = spawn(self.root, port)
        try:
            code, body = http_status(port, "/api/health/ready")
            self.assertEqual(code, 200, "%s 重启后未就绪: %s" % (did, body[:200]))
        finally:
            proc2.kill()
            proc2.wait(timeout=15)
            log2.close()
        # 4) 重启后这条需求档位不许变，它自己的证据不许丢
        after = self._shape(self.ctx, case)
        hits, _f = scan(self.root, token)
        self.assertEqual(after, before, "%s 重启后档位变了: %s -> %s" % (did, before, after))
        self.assertGreaterEqual(hits, 1, "%s 重启把盘上证据丢了" % did)

    @staticmethod
    def _shape(ctx, case):
        try:
            if case["mode"] == "view":
                ctx.api.call("demand_engine.view_spec", {"key": case["view_key"]}, caller=None)
                return "ok"
            ctx.api.call(case["call"], dict(case.get("payload") or {}), caller=None)
            return "ok"
        except ctx.ApiError:
            return "err"
        except Exception as exc:  # noqa: BLE001
            return "crash:" + type(exc).__name__


    def test_api_notify(self):
        self._run('api-notify')

    def test_api_snapshot(self):
        self._run('api-snapshot')

    def test_archive_gc(self):
        self._run('archive-gc')

    def test_archive_observability(self):
        self._run('archive-observability')

    def test_archive_transparent_read(self):
        self._run('archive-transparent-read')

    def test_artifacts_index(self):
        self._run('artifacts-index')

    def test_artifacts_list(self):
        self._run('artifacts-list')

    def test_artifacts_read(self):
        self._run('artifacts-read')

    def test_artifacts_stats(self):
        self._run('artifacts-stats')

    def test_artifacts_write(self):
        self._run('artifacts-write')

    def test_asr_transcribe(self):
        self._run('asr-transcribe')

    def test_auth_change_password(self):
        self._run('auth-change-password')

    def test_auth_login(self):
        self._run('auth-login')

    def test_auth_logout(self):
        self._run('auth-logout')

    def test_auth_status(self):
        self._run('auth-status')

    def test_channel_list(self):
        self._run('channel-list')

    def test_channel_post(self):
        self._run('channel-post')

    def test_channel_since(self):
        self._run('channel-since')

    def test_channel_tail(self):
        self._run('channel-tail')

    def test_click_machine(self):
        self._run('click-machine')

    def test_cloud_audit_list(self):
        self._run('cloud-audit-list')

    def test_cloud_configure(self):
        self._run('cloud-configure')

    def test_cloud_connection_test(self):
        self._run('cloud-connection-test')

    def test_cloud_probe_roundtrip(self):
        self._run('cloud-probe-roundtrip')

    def test_cloud_profile_delete(self):
        self._run('cloud-profile-delete')

    def test_cloud_profile_get(self):
        self._run('cloud-profile-get')

    def test_cloud_profile_list(self):
        self._run('cloud-profile-list')

    def test_cloud_profile_save(self):
        self._run('cloud-profile-save')

    def test_cloud_profile_switch(self):
        self._run('cloud-profile-switch')

    def test_cloud_project_status(self):
        self._run('cloud-project-status')

    def test_cloud_provider_list(self):
        self._run('cloud-provider-list')

    def test_cloud_status(self):
        self._run('cloud-status')

    def test_cloud_sync_plan(self):
        self._run('cloud-sync-plan')

    def test_cloud_sync_run(self):
        self._run('cloud-sync-run')

    def test_code_docs_group(self):
        self._run('code-docs-group')

    def test_code_docs_read(self):
        self._run('code-docs-read')

    def test_code_docs(self):
        self._run('code-docs')

    def test_console_chrome(self):
        self._run('console-chrome')

    def test_console_shell(self):
        self._run('console-shell')

    def test_decompose_deps(self):
        self._run('decompose-deps')

    def test_decompose_index(self):
        self._run('decompose-index')

    def test_decompose_inspect(self):
        self._run('decompose-inspect')

    def test_decompose_install(self):
        self._run('decompose-install')

    def test_decompose_register(self):
        self._run('decompose-register')

    def test_demands_list(self):
        self._run('demands-list')

    def test_demands_manifest(self):
        self._run('demands-manifest')

    def test_deploy_topology(self):
        self._run('deploy-topology')

    def test_health_live(self):
        self._run('health-live')

    def test_health_self(self):
        self._run('health-self')

    def test_knowledge_compose(self):
        self._run('knowledge-compose')

    def test_knowledge_index(self):
        self._run('knowledge-index')

    def test_knowledge_list(self):
        self._run('knowledge-list')

    def test_knowledge_overview(self):
        self._run('knowledge-overview')

    def test_knowledge_read(self):
        self._run('knowledge-read')

    def test_knowledge_remove_project(self):
        self._run('knowledge-remove-project')

    def test_knowledge_search(self):
        self._run('knowledge-search')

    def test_knowledge_write(self):
        self._run('knowledge-write')

    def test_library_check(self):
        self._run('library-check')

    def test_library_design(self):
        self._run('library-design')

    def test_library_get(self):
        self._run('library-get')

    def test_library_list(self):
        self._run('library-list')

    def test_library_prompt_patch(self):
        self._run('library-prompt-patch')

    def test_library_role_prompt(self):
        self._run('library-role-prompt')

    def test_library_summary(self):
        self._run('library-summary')

    def test_llm_chat_stream(self):
        self._run('llm-chat-stream')

    def test_llm_chat(self):
        self._run('llm-chat')

    def test_logs_index(self):
        self._run('logs-index')

    def test_message_wire(self):
        self._run('message-wire')

    def test_node_bind(self):
        self._run('node-bind')

    def test_node_configure(self):
        self._run('node-configure')

    def test_nodes_acquire(self):
        self._run('nodes-acquire')

    def test_nodes_backups(self):
        self._run('nodes-backups')

    def test_nodes_entry(self):
        self._run('nodes-entry')

    def test_nodes_fence_check(self):
        self._run('nodes-fence-check')

    def test_nodes_heartbeat(self):
        self._run('nodes-heartbeat')

    def test_nodes_list(self):
        self._run('nodes-list')

    def test_nodes_migrations(self):
        self._run('nodes-migrations')

    def test_nodes_project_node(self):
        self._run('nodes-project-node')

    def test_nodes_push_register(self):
        self._run('nodes-push-register')

    def test_nodes_reassign(self):
        self._run('nodes-reassign')

    def test_nodes_register(self):
        self._run('nodes-register')

    def test_nodes_release(self):
        self._run('nodes-release')

    def test_nodes_renew(self):
        self._run('nodes-renew')

    def test_nodes_role(self):
        self._run('nodes-role')

    def test_ops_export(self):
        self._run('ops-export')

    def test_ops_logs(self):
        self._run('ops-logs')

    def test_ops_overview(self):
        self._run('ops-overview')

    def test_ops_record(self):
        self._run('ops-record')

    def test_ops_scan(self):
        self._run('ops-scan')

    def test_position_get(self):
        self._run('position-get')

    def test_position_list(self):
        self._run('position-list')

    def test_position_tools(self):
        self._run('position-tools')

    def test_project_override_toggle(self):
        self._run('project-override-toggle')

    def test_project_positions(self):
        self._run('project-positions')

    def test_project_skills(self):
        self._run('project-skills')

    def test_project_tools(self):
        self._run('project-tools')

    def test_project_tree(self):
        self._run('project-tree')

    def test_project_workspace(self):
        self._run('project-workspace')

    def test_projects_archive(self):
        self._run('projects-archive')

    def test_projects_create(self):
        self._run('projects-create')

    def test_projects_delete(self):
        self._run('projects-delete')

    def test_projects_get(self):
        self._run('projects-get')

    def test_projects_list(self):
        self._run('projects-list')

    def test_projects_rename(self):
        self._run('projects-rename')

    def test_projects_set_root(self):
        self._run('projects-set-root')

    def test_react_run(self):
        self._run('react-run')

    def test_role_session_members(self):
        self._run('role-session-members')

    def test_role_session_message(self):
        self._run('role-session-message')

    def test_role_session_open(self):
        self._run('role-session-open')

    def test_runtime_params(self):
        self._run('runtime-params')

    def test_sandbox_capability(self):
        self._run('sandbox-capability')

    def test_sandbox_plan(self):
        self._run('sandbox-plan')

    def test_secretary_autoflush(self):
        self._run('secretary-autoflush')

    def test_secretary_discard(self):
        self._run('secretary-discard')

    def test_secretary_flush(self):
        self._run('secretary-flush')

    def test_secretary_index(self):
        self._run('secretary-index')

    def test_secretary_intake(self):
        self._run('secretary-intake')

    def test_secretary_timers(self):
        self._run('secretary-timers')

    def test_session_ask(self):
        self._run('session-ask')

    def test_session_destroy(self):
        self._run('session-destroy')

    def test_session_draft(self):
        self._run('session-draft')

    def test_session_finished(self):
        self._run('session-finished')

    def test_session_get(self):
        self._run('session-get')

    def test_session_list(self):
        self._run('session-list')

    def test_session_machine(self):
        self._run('session-machine')

    def test_session_resume(self):
        self._run('session-resume')

    def test_session_run(self):
        self._run('session-run')

    def test_session_send(self):
        self._run('session-send')

    def test_session_spawn(self):
        self._run('session-spawn')

    def test_session_state(self):
        self._run('session-state')

    def test_session_stuck_scan(self):
        self._run('session-stuck-scan')

    def test_session_wait(self):
        self._run('session-wait')

    def test_skill_disable(self):
        self._run('skill-disable')

    def test_skill_enable(self):
        self._run('skill-enable')

    def test_skill_uninstall(self):
        self._run('skill-uninstall')

    def test_skills_list(self):
        self._run('skills-list')

    def test_store_tmp_sweep(self):
        self._run('store-tmp-sweep')

    def test_ticket_close(self):
        self._run('ticket-close')

    def test_ticket_create_audit(self):
        self._run('ticket-create-audit')

    def test_ticket_create(self):
        self._run('ticket-create')

    def test_ticket_file(self):
        self._run('ticket-file')

    def test_ticket_files(self):
        self._run('ticket-files')

    def test_ticket_freeze(self):
        self._run('ticket-freeze')

    def test_ticket_get(self):
        self._run('ticket-get')

    def test_ticket_list(self):
        self._run('ticket-list')

    def test_ticket_message(self):
        self._run('ticket-message')

    def test_ticket_note(self):
        self._run('ticket-note')

    def test_ticket_role_spawn(self):
        self._run('ticket-role-spawn')

    def test_ticket_role_task(self):
        self._run('ticket-role-task')

    def test_ticket_roles(self):
        self._run('ticket-roles')

    def test_ticket_split(self):
        self._run('ticket-split')

    def test_ticket_stall_scan(self):
        self._run('ticket-stall-scan')

    def test_ticket_thread(self):
        self._run('ticket-thread')

    def test_ticket_unfreeze(self):
        self._run('ticket-unfreeze')

    def test_timer_create(self):
        self._run('timer-create')

    def test_timer_delete(self):
        self._run('timer-delete')

    def test_timer_index(self):
        self._run('timer-index')

    def test_timer_list(self):
        self._run('timer-list')

    def test_timer_tick(self):
        self._run('timer-tick')

    def test_timer_toggle(self):
        self._run('timer-toggle')

    def test_timer_update(self):
        self._run('timer-update')

    def test_todo_context(self):
        self._run('todo-context')

    def test_todo_write(self):
        self._run('todo-write')

    def test_tool_external_run(self):
        self._run('tool-external-run')

    def test_tools_deps(self):
        self._run('tools-deps')

    def test_tools_install(self):
        self._run('tools-install')

    def test_tools_list(self):
        self._run('tools-list')

    def test_trace_get(self):
        self._run('trace-get')

    def test_trace_list(self):
        self._run('trace-list')

    def test_trace_slow(self):
        self._run('trace-slow')

    def test_view_arch(self):
        self._run('view-arch')

    def test_view_architecture(self):
        self._run('view-architecture')

    def test_view_artifacts(self):
        self._run('view-artifacts')

    def test_view_click_machine(self):
        self._run('view-click-machine')

    def test_view_cloud_info(self):
        self._run('view-cloud-info')

    def test_view_cloud(self):
        self._run('view-cloud')

    def test_view_code_doc(self):
        self._run('view-code-doc')

    def test_view_forms(self):
        self._run('view-forms')

    def test_view_knowledge_doc(self):
        self._run('view-knowledge-doc')

    def test_view_knowledge(self):
        self._run('view-knowledge')

    def test_view_logs(self):
        self._run('view-logs')

    def test_view_node_chat(self):
        self._run('view-node-chat')

    def test_view_nodes(self):
        self._run('view-nodes')

    def test_view_ops(self):
        self._run('view-ops')

    def test_view_position(self):
        self._run('view-position')

    def test_view_positions(self):
        self._run('view-positions')

    def test_view_project_detail(self):
        self._run('view-project-detail')

    def test_view_projects_list(self):
        self._run('view-projects-list')

    def test_view_secretary_info(self):
        self._run('view-secretary-info')

    def test_view_secretary(self):
        self._run('view-secretary')

    def test_view_skill_chat(self):
        self._run('view-skill-chat')

    def test_view_skill_decompose(self):
        self._run('view-skill-decompose')

    def test_view_skills(self):
        self._run('view-skills')

    def test_view_spec(self):
        self._run('view-spec')

    def test_view_ticket_thread(self):
        self._run('view-ticket-thread')

    def test_view_tickets(self):
        self._run('view-tickets')

    def test_view_timer(self):
        self._run('view-timer')

    def test_view_tools(self):
        self._run('view-tools')

    def test_view_trace(self):
        self._run('view-trace')

    def test_view_traces(self):
        self._run('view-traces')

    def test_view_user(self):
        self._run('view-user')

    def test_views_index(self):
        self._run('views-index')

    def test_views_list(self):
        self._run('views-list')

    def test_web_chat_reply(self):
        self._run('web-chat-reply')

    def test_web_page(self):
        self._run('web-page')

