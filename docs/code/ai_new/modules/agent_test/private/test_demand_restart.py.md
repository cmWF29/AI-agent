---
source: ai_new/modules/agent_test/private/test_demand_restart.py
hash: a5f2f8149704da084ddb1e5634a4469b18d8b4387750131b3eae12be47811ff0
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

### `_case`（function）— 源码第 23 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:23`

### `setUpClass`（method）— 源码第 29 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:29`

### `tearDownClass`（method）— 源码第 34 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:34`

### `_run`（method）— 源码第 38 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:38`

### `_body`（method）— 源码第 64 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:64`

### `_shape`（method）— 源码第 95 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:95`

### `test_api_notify`（method）— 源码第 108 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:108`

### `test_api_snapshot`（method）— 源码第 111 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:111`

### `test_archive_gc`（method）— 源码第 114 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:114`

### `test_archive_observability`（method）— 源码第 117 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:117`

### `test_archive_transparent_read`（method）— 源码第 120 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:120`

### `test_artifacts_index`（method）— 源码第 123 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:123`

### `test_artifacts_list`（method）— 源码第 126 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:126`

### `test_artifacts_read`（method）— 源码第 129 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:129`

### `test_artifacts_stats`（method）— 源码第 132 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:132`

### `test_artifacts_write`（method）— 源码第 135 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:135`

### `test_asr_transcribe`（method）— 源码第 138 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:138`

### `test_auth_change_password`（method）— 源码第 141 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:141`

### `test_auth_login`（method）— 源码第 144 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:144`

### `test_auth_logout`（method）— 源码第 147 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:147`

### `test_auth_status`（method）— 源码第 150 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:150`

### `test_channel_list`（method）— 源码第 153 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:153`

### `test_channel_post`（method）— 源码第 156 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:156`

### `test_channel_since`（method）— 源码第 159 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:159`

### `test_channel_tail`（method）— 源码第 162 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:162`

### `test_click_machine`（method）— 源码第 165 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:165`

### `test_cloud_audit_list`（method）— 源码第 168 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:168`

### `test_cloud_configure`（method）— 源码第 171 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:171`

### `test_cloud_connection_test`（method）— 源码第 174 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:174`

### `test_cloud_probe_roundtrip`（method）— 源码第 177 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:177`

### `test_cloud_profile_delete`（method）— 源码第 180 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:180`

### `test_cloud_profile_get`（method）— 源码第 183 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:183`

### `test_cloud_profile_list`（method）— 源码第 186 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:186`

### `test_cloud_profile_save`（method）— 源码第 189 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:189`

### `test_cloud_profile_switch`（method）— 源码第 192 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:192`

### `test_cloud_project_status`（method）— 源码第 195 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:195`

### `test_cloud_provider_list`（method）— 源码第 198 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:198`

### `test_cloud_status`（method）— 源码第 201 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:201`

### `test_cloud_sync_plan`（method）— 源码第 204 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:204`

### `test_cloud_sync_run`（method）— 源码第 207 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:207`

### `test_code_docs_group`（method）— 源码第 210 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:210`

### `test_code_docs_read`（method）— 源码第 213 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:213`

### `test_code_docs`（method）— 源码第 216 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:216`

### `test_console_chrome`（method）— 源码第 219 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:219`

### `test_console_shell`（method）— 源码第 222 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:222`

### `test_decompose_deps`（method）— 源码第 225 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:225`

### `test_decompose_index`（method）— 源码第 228 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:228`

### `test_decompose_inspect`（method）— 源码第 231 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:231`

### `test_decompose_install`（method）— 源码第 234 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:234`

### `test_decompose_register`（method）— 源码第 237 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:237`

### `test_demands_list`（method）— 源码第 240 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:240`

### `test_demands_manifest`（method）— 源码第 243 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:243`

### `test_deploy_topology`（method）— 源码第 246 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:246`

### `test_health_live`（method）— 源码第 249 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:249`

### `test_health_self`（method）— 源码第 252 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:252`

### `test_knowledge_compose`（method）— 源码第 255 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:255`

### `test_knowledge_index`（method）— 源码第 258 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:258`

### `test_knowledge_list`（method）— 源码第 261 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:261`

### `test_knowledge_overview`（method）— 源码第 264 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:264`

### `test_knowledge_read`（method）— 源码第 267 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:267`

### `test_knowledge_remove_project`（method）— 源码第 270 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:270`

### `test_knowledge_search`（method）— 源码第 273 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:273`

### `test_knowledge_write`（method）— 源码第 276 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:276`

### `test_library_check`（method）— 源码第 279 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:279`

### `test_library_design`（method）— 源码第 282 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:282`

### `test_library_get`（method）— 源码第 285 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:285`

### `test_library_list`（method）— 源码第 288 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:288`

### `test_library_prompt_patch`（method）— 源码第 291 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:291`

### `test_library_role_prompt`（method）— 源码第 294 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:294`

### `test_library_summary`（method）— 源码第 297 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:297`

### `test_llm_chat_stream`（method）— 源码第 300 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:300`

### `test_llm_chat`（method）— 源码第 303 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:303`

### `test_logs_index`（method）— 源码第 306 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:306`

### `test_message_wire`（method）— 源码第 309 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:309`

### `test_node_bind`（method）— 源码第 312 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:312`

### `test_node_configure`（method）— 源码第 315 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:315`

### `test_nodes_acquire`（method）— 源码第 318 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:318`

### `test_nodes_backups`（method）— 源码第 321 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:321`

### `test_nodes_entry`（method）— 源码第 324 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:324`

### `test_nodes_fence_check`（method）— 源码第 327 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:327`

### `test_nodes_heartbeat`（method）— 源码第 330 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:330`

### `test_nodes_list`（method）— 源码第 333 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:333`

### `test_nodes_migrations`（method）— 源码第 336 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:336`

### `test_nodes_project_node`（method）— 源码第 339 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:339`

### `test_nodes_push_register`（method）— 源码第 342 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:342`

### `test_nodes_reassign`（method）— 源码第 345 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:345`

### `test_nodes_register`（method）— 源码第 348 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:348`

### `test_nodes_release`（method）— 源码第 351 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:351`

### `test_nodes_renew`（method）— 源码第 354 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:354`

### `test_nodes_role`（method）— 源码第 357 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:357`

### `test_ops_export`（method）— 源码第 360 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:360`

### `test_ops_logs`（method）— 源码第 363 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:363`

### `test_ops_overview`（method）— 源码第 366 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:366`

### `test_ops_record`（method）— 源码第 369 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:369`

### `test_ops_scan`（method）— 源码第 372 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:372`

### `test_position_get`（method）— 源码第 375 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:375`

### `test_position_list`（method）— 源码第 378 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:378`

### `test_position_tools`（method）— 源码第 381 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:381`

### `test_project_override_toggle`（method）— 源码第 384 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:384`

### `test_project_positions`（method）— 源码第 387 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:387`

### `test_project_skills`（method）— 源码第 390 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:390`

### `test_project_tools`（method）— 源码第 393 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:393`

### `test_project_tree`（method）— 源码第 396 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:396`

### `test_project_workspace`（method）— 源码第 399 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:399`

### `test_projects_archive`（method）— 源码第 402 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:402`

### `test_projects_create`（method）— 源码第 405 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:405`

### `test_projects_delete`（method）— 源码第 408 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:408`

### `test_projects_get`（method）— 源码第 411 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:411`

### `test_projects_list`（method）— 源码第 414 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:414`

### `test_projects_rename`（method）— 源码第 417 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:417`

### `test_projects_set_root`（method）— 源码第 420 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:420`

### `test_react_run`（method）— 源码第 423 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:423`

### `test_role_session_members`（method）— 源码第 426 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:426`

### `test_role_session_message`（method）— 源码第 429 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:429`

### `test_role_session_open`（method）— 源码第 432 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:432`

### `test_runtime_params`（method）— 源码第 435 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:435`

### `test_sandbox_capability`（method）— 源码第 438 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:438`

### `test_sandbox_plan`（method）— 源码第 441 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:441`

### `test_secretary_autoflush`（method）— 源码第 444 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:444`

### `test_secretary_discard`（method）— 源码第 447 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:447`

### `test_secretary_flush`（method）— 源码第 450 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:450`

### `test_secretary_index`（method）— 源码第 453 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:453`

### `test_secretary_intake`（method）— 源码第 456 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:456`

### `test_secretary_timers`（method）— 源码第 459 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:459`

### `test_session_ask`（method）— 源码第 462 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:462`

### `test_session_destroy`（method）— 源码第 465 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:465`

### `test_session_draft`（method）— 源码第 468 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:468`

### `test_session_finished`（method）— 源码第 471 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:471`

### `test_session_get`（method）— 源码第 474 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:474`

### `test_session_list`（method）— 源码第 477 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:477`

### `test_session_machine`（method）— 源码第 480 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:480`

### `test_session_resume`（method）— 源码第 483 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:483`

### `test_session_run`（method）— 源码第 486 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:486`

### `test_session_send`（method）— 源码第 489 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:489`

### `test_session_spawn`（method）— 源码第 492 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:492`

### `test_session_state`（method）— 源码第 495 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:495`

### `test_session_stuck_scan`（method）— 源码第 498 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:498`

### `test_session_wait`（method）— 源码第 501 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:501`

### `test_skill_disable`（method）— 源码第 504 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:504`

### `test_skill_enable`（method）— 源码第 507 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:507`

### `test_skill_uninstall`（method）— 源码第 510 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:510`

### `test_skills_list`（method）— 源码第 513 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:513`

### `test_store_tmp_sweep`（method）— 源码第 516 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:516`

### `test_ticket_close`（method）— 源码第 519 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:519`

### `test_ticket_create_audit`（method）— 源码第 522 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:522`

### `test_ticket_create`（method）— 源码第 525 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:525`

### `test_ticket_file`（method）— 源码第 528 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:528`

### `test_ticket_files`（method）— 源码第 531 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:531`

### `test_ticket_freeze`（method）— 源码第 534 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:534`

### `test_ticket_get`（method）— 源码第 537 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:537`

### `test_ticket_list`（method）— 源码第 540 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:540`

### `test_ticket_message`（method）— 源码第 543 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:543`

### `test_ticket_note`（method）— 源码第 546 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:546`

### `test_ticket_role_spawn`（method）— 源码第 549 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:549`

### `test_ticket_role_task`（method）— 源码第 552 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:552`

### `test_ticket_roles`（method）— 源码第 555 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:555`

### `test_ticket_split`（method）— 源码第 558 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:558`

### `test_ticket_stall_scan`（method）— 源码第 561 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:561`

### `test_ticket_thread`（method）— 源码第 564 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:564`

### `test_ticket_unfreeze`（method）— 源码第 567 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:567`

### `test_timer_create`（method）— 源码第 570 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:570`

### `test_timer_delete`（method）— 源码第 573 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:573`

### `test_timer_index`（method）— 源码第 576 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:576`

### `test_timer_list`（method）— 源码第 579 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:579`

### `test_timer_tick`（method）— 源码第 582 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:582`

### `test_timer_toggle`（method）— 源码第 585 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:585`

### `test_timer_update`（method）— 源码第 588 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:588`

### `test_todo_context`（method）— 源码第 591 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:591`

### `test_todo_write`（method）— 源码第 594 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:594`

### `test_tool_external_run`（method）— 源码第 597 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:597`

### `test_tools_deps`（method）— 源码第 600 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:600`

### `test_tools_install`（method）— 源码第 603 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:603`

### `test_tools_list`（method）— 源码第 606 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:606`

### `test_trace_get`（method）— 源码第 609 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:609`

### `test_trace_list`（method）— 源码第 612 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:612`

### `test_trace_slow`（method）— 源码第 615 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:615`

### `test_view_arch`（method）— 源码第 618 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:618`

### `test_view_architecture`（method）— 源码第 621 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:621`

### `test_view_artifacts`（method）— 源码第 624 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:624`

### `test_view_click_machine`（method）— 源码第 627 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:627`

### `test_view_cloud_info`（method）— 源码第 630 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:630`

### `test_view_cloud`（method）— 源码第 633 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:633`

### `test_view_code_doc`（method）— 源码第 636 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:636`

### `test_view_forms`（method）— 源码第 639 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:639`

### `test_view_knowledge_doc`（method）— 源码第 642 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:642`

### `test_view_knowledge`（method）— 源码第 645 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:645`

### `test_view_logs`（method）— 源码第 648 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:648`

### `test_view_node_chat`（method）— 源码第 651 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:651`

### `test_view_nodes`（method）— 源码第 654 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:654`

### `test_view_ops`（method）— 源码第 657 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:657`

### `test_view_position`（method）— 源码第 660 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:660`

### `test_view_positions`（method）— 源码第 663 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:663`

### `test_view_project_detail`（method）— 源码第 666 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:666`

### `test_view_projects_list`（method）— 源码第 669 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:669`

### `test_view_secretary_info`（method）— 源码第 672 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:672`

### `test_view_secretary`（method）— 源码第 675 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:675`

### `test_view_skill_chat`（method）— 源码第 678 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:678`

### `test_view_skill_decompose`（method）— 源码第 681 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:681`

### `test_view_skills`（method）— 源码第 684 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:684`

### `test_view_spec`（method）— 源码第 687 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:687`

### `test_view_ticket_thread`（method）— 源码第 690 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:690`

### `test_view_tickets`（method）— 源码第 693 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:693`

### `test_view_timer`（method）— 源码第 696 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:696`

### `test_view_tools`（method）— 源码第 699 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:699`

### `test_view_trace`（method）— 源码第 702 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:702`

### `test_view_traces`（method）— 源码第 705 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:705`

### `test_view_user`（method）— 源码第 708 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:708`

### `test_views_index`（method）— 源码第 711 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:711`

### `test_views_list`（method）— 源码第 714 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:714`

### `test_web_chat_reply`（method）— 源码第 717 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:717`

### `test_web_page`（method）— 源码第 720 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_restart.py:720`
