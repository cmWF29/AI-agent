---
source: ai_new/modules/agent_test/private/test_demand_restart.py
hash: f37263a550312176a273be182c2c69e888c0f75c564438e9acc9d0712a0dc1dd
symbols:
- _case
- setUpClass
- tearDownClass
- _run
- _body
- _shape
- test_api_notify
- test_api_snapshot
- test_archive_gc
- test_archive_observability
- test_archive_transparent_read
- test_artifacts_index
- test_artifacts_list
- test_artifacts_read
- test_artifacts_stats
- test_artifacts_write
- test_asr_transcribe
- test_auth_change_password
- test_auth_login
- test_auth_logout
- test_auth_status
- test_channel_list
- test_channel_post
- test_channel_since
- test_channel_tail
- test_click_machine
- test_cloud_audit_list
- test_cloud_configure
- test_cloud_connection_test
- test_cloud_probe_roundtrip
- test_cloud_profile_delete
- test_cloud_profile_get
- test_cloud_profile_list
- test_cloud_profile_save
- test_cloud_profile_switch
- test_cloud_project_status
- test_cloud_provider_list
- test_cloud_status
- test_cloud_sync_plan
- test_cloud_sync_run
- test_code_docs_group
- test_code_docs_read
- test_code_docs
- test_console_chrome
- test_console_shell
- test_decompose_deps
- test_decompose_index
- test_decompose_inspect
- test_decompose_install
- test_decompose_register
- test_demands_list
- test_demands_manifest
- test_deploy_topology
- test_health_live
- test_health_self
- test_knowledge_compose
- test_knowledge_index
- test_knowledge_list
- test_knowledge_overview
- test_knowledge_read
- test_knowledge_remove_project
- test_knowledge_search
- test_knowledge_write
- test_library_check
- test_library_design
- test_library_get
- test_library_list
- test_library_prompt_patch
- test_library_role_prompt
- test_library_summary
- test_llm_chat_stream
- test_llm_chat
- test_logs_index
- test_message_wire
- test_node_bind
- test_node_configure
- test_nodes_acquire
- test_nodes_backups
- test_nodes_entry
- test_nodes_fence_check
- test_nodes_heartbeat
- test_nodes_list
- test_nodes_migrations
- test_nodes_project_node
- test_nodes_push_register
- test_nodes_reassign
- test_nodes_register
- test_nodes_release
- test_nodes_renew
- test_nodes_role
- test_ops_export
- test_ops_logs
- test_ops_overview
- test_ops_record
- test_ops_scan
- test_position_get
- test_position_list
- test_position_tools
- test_project_override_toggle
- test_project_positions
- test_project_skills
- test_project_tools
- test_project_tree
- test_project_workspace
- test_projects_archive
- test_projects_create
- test_projects_delete
- test_projects_get
- test_projects_list
- test_projects_rename
- test_projects_set_root
- test_react_run
- test_role_session_members
- test_role_session_message
- test_role_session_open
- test_runtime_params
- test_sandbox_capability
- test_sandbox_plan
- test_secretary_autoflush
- test_secretary_discard
- test_secretary_flush
- test_secretary_index
- test_secretary_intake
- test_secretary_timers
- test_session_ask
- test_session_destroy
- test_session_draft
- test_session_finished
- test_session_get
- test_session_list
- test_session_machine
- test_session_resume
- test_session_run
- test_session_send
- test_session_spawn
- test_session_state
- test_session_stuck_scan
- test_session_wait
- test_skill_disable
- test_skill_enable
- test_skill_uninstall
- test_skills_list
- test_store_tmp_sweep
- test_ticket_close
- test_ticket_create_audit
- test_ticket_create
- test_ticket_file
- test_ticket_files
- test_ticket_freeze
- test_ticket_get
- test_ticket_list
- test_ticket_message
- test_ticket_note
- test_ticket_role_spawn
- test_ticket_role_task
- test_ticket_roles
- test_ticket_split
- test_ticket_stall_scan
- test_ticket_thread
- test_ticket_unfreeze
- test_timer_create
- test_timer_delete
- test_timer_index
- test_timer_list
- test_timer_tick
- test_timer_toggle
- test_timer_update
- test_todo_context
- test_todo_write
- test_tool_external_run
- test_tools_deps
- test_tools_install
- test_tools_list
- test_trace_get
- test_trace_list
- test_trace_slow
- test_view_arch
- test_view_architecture
- test_view_artifacts
- test_view_click_machine
- test_view_cloud_info
- test_view_cloud
- test_view_code_doc
- test_view_forms
- test_view_knowledge_doc
- test_view_knowledge
- test_view_logs
- test_view_node_chat
- test_view_nodes
- test_view_ops
- test_view_position
- test_view_positions
- test_view_project_detail
- test_view_projects_list
- test_view_secretary_info
- test_view_secretary
- test_view_skill_chat
- test_view_skill_decompose
- test_view_skills
- test_view_spec
- test_view_ticket_thread
- test_view_tickets
- test_view_timer
- test_view_tools
- test_view_trace
- test_view_traces
- test_view_user
- test_views_index
- test_views_list
- test_web_chat_reply
- test_web_page
generated: gen_docs.py v1
updated_at: '2026-12-10T11:55:29'
---

# test_demand_restart.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

逐需求重启：每条需求各自 SIGKILL 一次真实服务进程。

## 符号

### `_case`（function）— 源码第 22 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:22`

### `setUpClass`（method）— 源码第 28 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:28`

### `tearDownClass`（method）— 源码第 33 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:33`

### `_run`（method）— 源码第 37 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:37`

### `_body`（method）— 源码第 63 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:63`

### `_shape`（method）— 源码第 94 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:94`

### `test_api_notify`（method）— 源码第 107 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:107`

### `test_api_snapshot`（method）— 源码第 110 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:110`

### `test_archive_gc`（method）— 源码第 113 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:113`

### `test_archive_observability`（method）— 源码第 116 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:116`

### `test_archive_transparent_read`（method）— 源码第 119 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:119`

### `test_artifacts_index`（method）— 源码第 122 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:122`

### `test_artifacts_list`（method）— 源码第 125 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:125`

### `test_artifacts_read`（method）— 源码第 128 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:128`

### `test_artifacts_stats`（method）— 源码第 131 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:131`

### `test_artifacts_write`（method）— 源码第 134 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:134`

### `test_asr_transcribe`（method）— 源码第 137 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:137`

### `test_auth_change_password`（method）— 源码第 140 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:140`

### `test_auth_login`（method）— 源码第 143 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:143`

### `test_auth_logout`（method）— 源码第 146 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:146`

### `test_auth_status`（method）— 源码第 149 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:149`

### `test_channel_list`（method）— 源码第 152 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:152`

### `test_channel_post`（method）— 源码第 155 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:155`

### `test_channel_since`（method）— 源码第 158 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:158`

### `test_channel_tail`（method）— 源码第 161 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:161`

### `test_click_machine`（method）— 源码第 164 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:164`

### `test_cloud_audit_list`（method）— 源码第 167 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:167`

### `test_cloud_configure`（method）— 源码第 170 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:170`

### `test_cloud_connection_test`（method）— 源码第 173 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:173`

### `test_cloud_probe_roundtrip`（method）— 源码第 176 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:176`

### `test_cloud_profile_delete`（method）— 源码第 179 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:179`

### `test_cloud_profile_get`（method）— 源码第 182 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:182`

### `test_cloud_profile_list`（method）— 源码第 185 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:185`

### `test_cloud_profile_save`（method）— 源码第 188 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:188`

### `test_cloud_profile_switch`（method）— 源码第 191 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:191`

### `test_cloud_project_status`（method）— 源码第 194 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:194`

### `test_cloud_provider_list`（method）— 源码第 197 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:197`

### `test_cloud_status`（method）— 源码第 200 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:200`

### `test_cloud_sync_plan`（method）— 源码第 203 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:203`

### `test_cloud_sync_run`（method）— 源码第 206 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:206`

### `test_code_docs_group`（method）— 源码第 209 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:209`

### `test_code_docs_read`（method）— 源码第 212 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:212`

### `test_code_docs`（method）— 源码第 215 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:215`

### `test_console_chrome`（method）— 源码第 218 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:218`

### `test_console_shell`（method）— 源码第 221 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:221`

### `test_decompose_deps`（method）— 源码第 224 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:224`

### `test_decompose_index`（method）— 源码第 227 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:227`

### `test_decompose_inspect`（method）— 源码第 230 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:230`

### `test_decompose_install`（method）— 源码第 233 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:233`

### `test_decompose_register`（method）— 源码第 236 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:236`

### `test_demands_list`（method）— 源码第 239 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:239`

### `test_demands_manifest`（method）— 源码第 242 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:242`

### `test_deploy_topology`（method）— 源码第 245 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:245`

### `test_health_live`（method）— 源码第 248 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:248`

### `test_health_self`（method）— 源码第 251 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:251`

### `test_knowledge_compose`（method）— 源码第 254 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:254`

### `test_knowledge_index`（method）— 源码第 257 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:257`

### `test_knowledge_list`（method）— 源码第 260 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:260`

### `test_knowledge_overview`（method）— 源码第 263 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:263`

### `test_knowledge_read`（method）— 源码第 266 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:266`

### `test_knowledge_remove_project`（method）— 源码第 269 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:269`

### `test_knowledge_search`（method）— 源码第 272 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:272`

### `test_knowledge_write`（method）— 源码第 275 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:275`

### `test_library_check`（method）— 源码第 278 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:278`

### `test_library_design`（method）— 源码第 281 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:281`

### `test_library_get`（method）— 源码第 284 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:284`

### `test_library_list`（method）— 源码第 287 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:287`

### `test_library_prompt_patch`（method）— 源码第 290 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:290`

### `test_library_role_prompt`（method）— 源码第 293 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:293`

### `test_library_summary`（method）— 源码第 296 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:296`

### `test_llm_chat_stream`（method）— 源码第 299 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:299`

### `test_llm_chat`（method）— 源码第 302 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:302`

### `test_logs_index`（method）— 源码第 305 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:305`

### `test_message_wire`（method）— 源码第 308 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:308`

### `test_node_bind`（method）— 源码第 311 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:311`

### `test_node_configure`（method）— 源码第 314 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:314`

### `test_nodes_acquire`（method）— 源码第 317 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:317`

### `test_nodes_backups`（method）— 源码第 320 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:320`

### `test_nodes_entry`（method）— 源码第 323 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:323`

### `test_nodes_fence_check`（method）— 源码第 326 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:326`

### `test_nodes_heartbeat`（method）— 源码第 329 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:329`

### `test_nodes_list`（method）— 源码第 332 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:332`

### `test_nodes_migrations`（method）— 源码第 335 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:335`

### `test_nodes_project_node`（method）— 源码第 338 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:338`

### `test_nodes_push_register`（method）— 源码第 341 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:341`

### `test_nodes_reassign`（method）— 源码第 344 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:344`

### `test_nodes_register`（method）— 源码第 347 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:347`

### `test_nodes_release`（method）— 源码第 350 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:350`

### `test_nodes_renew`（method）— 源码第 353 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:353`

### `test_nodes_role`（method）— 源码第 356 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:356`

### `test_ops_export`（method）— 源码第 359 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:359`

### `test_ops_logs`（method）— 源码第 362 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:362`

### `test_ops_overview`（method）— 源码第 365 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:365`

### `test_ops_record`（method）— 源码第 368 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:368`

### `test_ops_scan`（method）— 源码第 371 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:371`

### `test_position_get`（method）— 源码第 374 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:374`

### `test_position_list`（method）— 源码第 377 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:377`

### `test_position_tools`（method）— 源码第 380 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:380`

### `test_project_override_toggle`（method）— 源码第 383 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:383`

### `test_project_positions`（method）— 源码第 386 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:386`

### `test_project_skills`（method）— 源码第 389 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:389`

### `test_project_tools`（method）— 源码第 392 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:392`

### `test_project_tree`（method）— 源码第 395 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:395`

### `test_project_workspace`（method）— 源码第 398 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:398`

### `test_projects_archive`（method）— 源码第 401 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:401`

### `test_projects_create`（method）— 源码第 404 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:404`

### `test_projects_delete`（method）— 源码第 407 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:407`

### `test_projects_get`（method）— 源码第 410 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:410`

### `test_projects_list`（method）— 源码第 413 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:413`

### `test_projects_rename`（method）— 源码第 416 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:416`

### `test_projects_set_root`（method）— 源码第 419 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:419`

### `test_react_run`（method）— 源码第 422 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:422`

### `test_role_session_members`（method）— 源码第 425 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:425`

### `test_role_session_message`（method）— 源码第 428 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:428`

### `test_role_session_open`（method）— 源码第 431 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:431`

### `test_runtime_params`（method）— 源码第 434 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:434`

### `test_sandbox_capability`（method）— 源码第 437 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:437`

### `test_sandbox_plan`（method）— 源码第 440 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:440`

### `test_secretary_autoflush`（method）— 源码第 443 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:443`

### `test_secretary_discard`（method）— 源码第 446 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:446`

### `test_secretary_flush`（method）— 源码第 449 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:449`

### `test_secretary_index`（method）— 源码第 452 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:452`

### `test_secretary_intake`（method）— 源码第 455 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:455`

### `test_secretary_timers`（method）— 源码第 458 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:458`

### `test_session_ask`（method）— 源码第 461 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:461`

### `test_session_destroy`（method）— 源码第 464 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:464`

### `test_session_draft`（method）— 源码第 467 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:467`

### `test_session_finished`（method）— 源码第 470 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:470`

### `test_session_get`（method）— 源码第 473 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:473`

### `test_session_list`（method）— 源码第 476 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:476`

### `test_session_machine`（method）— 源码第 479 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:479`

### `test_session_resume`（method）— 源码第 482 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:482`

### `test_session_run`（method）— 源码第 485 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:485`

### `test_session_send`（method）— 源码第 488 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:488`

### `test_session_spawn`（method）— 源码第 491 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:491`

### `test_session_state`（method）— 源码第 494 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:494`

### `test_session_stuck_scan`（method）— 源码第 497 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:497`

### `test_session_wait`（method）— 源码第 500 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:500`

### `test_skill_disable`（method）— 源码第 503 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:503`

### `test_skill_enable`（method）— 源码第 506 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:506`

### `test_skill_uninstall`（method）— 源码第 509 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:509`

### `test_skills_list`（method）— 源码第 512 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:512`

### `test_store_tmp_sweep`（method）— 源码第 515 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:515`

### `test_ticket_close`（method）— 源码第 518 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:518`

### `test_ticket_create_audit`（method）— 源码第 521 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:521`

### `test_ticket_create`（method）— 源码第 524 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:524`

### `test_ticket_file`（method）— 源码第 527 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:527`

### `test_ticket_files`（method）— 源码第 530 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:530`

### `test_ticket_freeze`（method）— 源码第 533 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:533`

### `test_ticket_get`（method）— 源码第 536 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:536`

### `test_ticket_list`（method）— 源码第 539 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:539`

### `test_ticket_message`（method）— 源码第 542 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:542`

### `test_ticket_note`（method）— 源码第 545 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:545`

### `test_ticket_role_spawn`（method）— 源码第 548 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:548`

### `test_ticket_role_task`（method）— 源码第 551 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:551`

### `test_ticket_roles`（method）— 源码第 554 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:554`

### `test_ticket_split`（method）— 源码第 557 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:557`

### `test_ticket_stall_scan`（method）— 源码第 560 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:560`

### `test_ticket_thread`（method）— 源码第 563 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:563`

### `test_ticket_unfreeze`（method）— 源码第 566 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:566`

### `test_timer_create`（method）— 源码第 569 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:569`

### `test_timer_delete`（method）— 源码第 572 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:572`

### `test_timer_index`（method）— 源码第 575 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:575`

### `test_timer_list`（method）— 源码第 578 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:578`

### `test_timer_tick`（method）— 源码第 581 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:581`

### `test_timer_toggle`（method）— 源码第 584 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:584`

### `test_timer_update`（method）— 源码第 587 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:587`

### `test_todo_context`（method）— 源码第 590 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:590`

### `test_todo_write`（method）— 源码第 593 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:593`

### `test_tool_external_run`（method）— 源码第 596 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:596`

### `test_tools_deps`（method）— 源码第 599 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:599`

### `test_tools_install`（method）— 源码第 602 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:602`

### `test_tools_list`（method）— 源码第 605 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:605`

### `test_trace_get`（method）— 源码第 608 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:608`

### `test_trace_list`（method）— 源码第 611 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:611`

### `test_trace_slow`（method）— 源码第 614 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:614`

### `test_view_arch`（method）— 源码第 617 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:617`

### `test_view_architecture`（method）— 源码第 620 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:620`

### `test_view_artifacts`（method）— 源码第 623 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:623`

### `test_view_click_machine`（method）— 源码第 626 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:626`

### `test_view_cloud_info`（method）— 源码第 629 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:629`

### `test_view_cloud`（method）— 源码第 632 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:632`

### `test_view_code_doc`（method）— 源码第 635 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:635`

### `test_view_forms`（method）— 源码第 638 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:638`

### `test_view_knowledge_doc`（method）— 源码第 641 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:641`

### `test_view_knowledge`（method）— 源码第 644 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:644`

### `test_view_logs`（method）— 源码第 647 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:647`

### `test_view_node_chat`（method）— 源码第 650 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:650`

### `test_view_nodes`（method）— 源码第 653 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:653`

### `test_view_ops`（method）— 源码第 656 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:656`

### `test_view_position`（method）— 源码第 659 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:659`

### `test_view_positions`（method）— 源码第 662 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:662`

### `test_view_project_detail`（method）— 源码第 665 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:665`

### `test_view_projects_list`（method）— 源码第 668 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:668`

### `test_view_secretary_info`（method）— 源码第 671 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:671`

### `test_view_secretary`（method）— 源码第 674 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:674`

### `test_view_skill_chat`（method）— 源码第 677 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:677`

### `test_view_skill_decompose`（method）— 源码第 680 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:680`

### `test_view_skills`（method）— 源码第 683 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:683`

### `test_view_spec`（method）— 源码第 686 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:686`

### `test_view_ticket_thread`（method）— 源码第 689 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:689`

### `test_view_tickets`（method）— 源码第 692 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:692`

### `test_view_timer`（method）— 源码第 695 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:695`

### `test_view_tools`（method）— 源码第 698 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:698`

### `test_view_trace`（method）— 源码第 701 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:701`

### `test_view_traces`（method）— 源码第 704 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:704`

### `test_view_user`（method）— 源码第 707 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:707`

### `test_views_index`（method）— 源码第 710 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:710`

### `test_views_list`（method）— 源码第 713 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:713`

### `test_web_chat_reply`（method）— 源码第 716 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:716`

### `test_web_page`（method）— 源码第 719 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:719`
