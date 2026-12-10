---
source: ai_new/modules/agent_test/private/test_demand_cases.py
hash: 9c143f5d337e62f4b3c0a0f4cf478aa4d8a22122c6cb24a3432e7d0e7be470c4
symbols:
- _case
- _claims_write
- _shape
- _defects
- setUp
- tearDown
- _skip_known
- setUpClass
- tearDownClass
- _call
- _check_touched
- _run
- _no_fake_success
- _run
- _run
- setUpClass
- tearDownClass
- _run
- setUpClass
- tearDownClass
- _run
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

# test_demand_cases.py

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent_test-private.md 尚未写，按 docs/design/README.md 模板补）

## 概览

逐需求单点用例（正常/异常/并发/多节点/弹性）

## 符号

### `_case`（function）— 源码第 20 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:20`

### `_claims_write`（function）— 源码第 24 行
- 职责: 结果的返回值里自己声明了要写（effects/applied/written），才要求盘上有变化。
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:24`

### `_shape`（function）— 源码第 38 行
- 职责: 把一次调用的结果压成可比较的档位：ok:<类型> / err:<码> / crash:<异常>。
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:38`

### `_defects`（function）— 源码第 52 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:52`

### `setUp`（method）— 源码第 63 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:63`

### `tearDown`（method）— 源码第 72 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:72`

### `_skip_known`（method）— 源码第 79 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:79`

### `setUpClass`（method）— 源码第 84 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:84`

### `tearDownClass`（method）— 源码第 89 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:89`

### `_call`（method）— 源码第 93 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:93`

### `_check_touched`（method）— 源码第 96 行
- 职责: 这条需求动过的文件必须完整（JSON 能解析、非空），且不许留陈旧 tmp。
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:96`

### `_run`（method）— 源码第 113 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:113`

### `_no_fake_success`（method）— 源码第 126 行
- 职责: 允许因缺少前置对象而结构化拒绝；但不许一边报成功一边什么都没写。
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:126`

### `_run`（method）— 源码第 140 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:140`

### `_run`（method）— 源码第 166 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:166`

### `setUpClass`（method）— 源码第 207 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:207`

### `tearDownClass`（method）— 源码第 212 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:212`

### `_run`（method）— 源码第 216 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:216`

### `setUpClass`（method）— 源码第 248 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:248`

### `tearDownClass`（method）— 源码第 253 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:253`

### `_run`（method）— 源码第 257 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:257`

### `test_api_notify`（method）— 源码第 283 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:283`

### `test_api_snapshot`（method）— 源码第 287 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:287`

### `test_archive_gc`（method）— 源码第 291 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:291`

### `test_archive_observability`（method）— 源码第 295 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:295`

### `test_archive_transparent_read`（method）— 源码第 299 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:299`

### `test_artifacts_index`（method）— 源码第 303 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:303`

### `test_artifacts_list`（method）— 源码第 307 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:307`

### `test_artifacts_read`（method）— 源码第 311 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:311`

### `test_artifacts_stats`（method）— 源码第 315 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:315`

### `test_artifacts_write`（method）— 源码第 319 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:319`

### `test_asr_transcribe`（method）— 源码第 323 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:323`

### `test_auth_change_password`（method）— 源码第 327 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:327`

### `test_auth_login`（method）— 源码第 331 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:331`

### `test_auth_logout`（method）— 源码第 335 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:335`

### `test_auth_status`（method）— 源码第 339 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:339`

### `test_channel_list`（method）— 源码第 343 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:343`

### `test_channel_post`（method）— 源码第 347 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:347`

### `test_channel_since`（method）— 源码第 351 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:351`

### `test_channel_tail`（method）— 源码第 355 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:355`

### `test_click_machine`（method）— 源码第 359 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:359`

### `test_cloud_audit_list`（method）— 源码第 363 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:363`

### `test_cloud_configure`（method）— 源码第 367 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:367`

### `test_cloud_connection_test`（method）— 源码第 371 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:371`

### `test_cloud_probe_roundtrip`（method）— 源码第 375 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:375`

### `test_cloud_profile_delete`（method）— 源码第 379 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:379`

### `test_cloud_profile_get`（method）— 源码第 383 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:383`

### `test_cloud_profile_list`（method）— 源码第 387 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:387`

### `test_cloud_profile_save`（method）— 源码第 391 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:391`

### `test_cloud_profile_switch`（method）— 源码第 395 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:395`

### `test_cloud_project_status`（method）— 源码第 399 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:399`

### `test_cloud_provider_list`（method）— 源码第 403 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:403`

### `test_cloud_status`（method）— 源码第 407 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:407`

### `test_cloud_sync_plan`（method）— 源码第 411 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:411`

### `test_cloud_sync_run`（method）— 源码第 415 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:415`

### `test_code_docs_group`（method）— 源码第 419 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:419`

### `test_code_docs_read`（method）— 源码第 423 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:423`

### `test_code_docs`（method）— 源码第 427 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:427`

### `test_console_chrome`（method）— 源码第 431 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:431`

### `test_console_shell`（method）— 源码第 435 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:435`

### `test_decompose_deps`（method）— 源码第 439 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:439`

### `test_decompose_index`（method）— 源码第 443 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:443`

### `test_decompose_inspect`（method）— 源码第 447 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:447`

### `test_decompose_install`（method）— 源码第 451 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:451`

### `test_decompose_register`（method）— 源码第 455 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:455`

### `test_demands_list`（method）— 源码第 459 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:459`

### `test_demands_manifest`（method）— 源码第 463 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:463`

### `test_deploy_topology`（method）— 源码第 467 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:467`

### `test_health_live`（method）— 源码第 471 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:471`

### `test_health_self`（method）— 源码第 475 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:475`

### `test_knowledge_compose`（method）— 源码第 479 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:479`

### `test_knowledge_index`（method）— 源码第 483 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:483`

### `test_knowledge_list`（method）— 源码第 487 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:487`

### `test_knowledge_overview`（method）— 源码第 491 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:491`

### `test_knowledge_read`（method）— 源码第 495 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:495`

### `test_knowledge_remove_project`（method）— 源码第 499 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:499`

### `test_knowledge_search`（method）— 源码第 503 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:503`

### `test_knowledge_write`（method）— 源码第 507 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:507`

### `test_library_check`（method）— 源码第 511 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:511`

### `test_library_design`（method）— 源码第 515 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:515`

### `test_library_get`（method）— 源码第 519 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:519`

### `test_library_list`（method）— 源码第 523 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:523`

### `test_library_prompt_patch`（method）— 源码第 527 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:527`

### `test_library_role_prompt`（method）— 源码第 531 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:531`

### `test_library_summary`（method）— 源码第 535 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:535`

### `test_llm_chat_stream`（method）— 源码第 539 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:539`

### `test_llm_chat`（method）— 源码第 543 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:543`

### `test_logs_index`（method）— 源码第 547 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:547`

### `test_message_wire`（method）— 源码第 551 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:551`

### `test_node_bind`（method）— 源码第 555 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:555`

### `test_node_configure`（method）— 源码第 559 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:559`

### `test_nodes_acquire`（method）— 源码第 563 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:563`

### `test_nodes_backups`（method）— 源码第 567 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:567`

### `test_nodes_entry`（method）— 源码第 571 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:571`

### `test_nodes_fence_check`（method）— 源码第 575 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:575`

### `test_nodes_heartbeat`（method）— 源码第 579 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:579`

### `test_nodes_list`（method）— 源码第 583 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:583`

### `test_nodes_migrations`（method）— 源码第 587 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:587`

### `test_nodes_project_node`（method）— 源码第 591 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:591`

### `test_nodes_push_register`（method）— 源码第 595 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:595`

### `test_nodes_reassign`（method）— 源码第 599 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:599`

### `test_nodes_register`（method）— 源码第 603 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:603`

### `test_nodes_release`（method）— 源码第 607 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:607`

### `test_nodes_renew`（method）— 源码第 611 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:611`

### `test_nodes_role`（method）— 源码第 615 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:615`

### `test_ops_export`（method）— 源码第 619 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:619`

### `test_ops_logs`（method）— 源码第 623 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:623`

### `test_ops_overview`（method）— 源码第 627 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:627`

### `test_ops_record`（method）— 源码第 631 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:631`

### `test_ops_scan`（method）— 源码第 635 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:635`

### `test_position_get`（method）— 源码第 639 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:639`

### `test_position_list`（method）— 源码第 643 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:643`

### `test_position_tools`（method）— 源码第 647 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:647`

### `test_project_override_toggle`（method）— 源码第 651 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:651`

### `test_project_positions`（method）— 源码第 655 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:655`

### `test_project_skills`（method）— 源码第 659 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:659`

### `test_project_tools`（method）— 源码第 663 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:663`

### `test_project_tree`（method）— 源码第 667 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:667`

### `test_project_workspace`（method）— 源码第 671 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:671`

### `test_projects_archive`（method）— 源码第 675 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:675`

### `test_projects_create`（method）— 源码第 679 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:679`

### `test_projects_delete`（method）— 源码第 683 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:683`

### `test_projects_get`（method）— 源码第 687 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:687`

### `test_projects_list`（method）— 源码第 691 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:691`

### `test_projects_rename`（method）— 源码第 695 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:695`

### `test_projects_set_root`（method）— 源码第 699 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:699`

### `test_react_run`（method）— 源码第 703 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:703`

### `test_role_session_members`（method）— 源码第 707 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:707`

### `test_role_session_message`（method）— 源码第 711 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:711`

### `test_role_session_open`（method）— 源码第 715 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:715`

### `test_runtime_params`（method）— 源码第 719 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:719`

### `test_sandbox_capability`（method）— 源码第 723 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:723`

### `test_sandbox_plan`（method）— 源码第 727 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:727`

### `test_secretary_autoflush`（method）— 源码第 731 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:731`

### `test_secretary_discard`（method）— 源码第 735 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:735`

### `test_secretary_flush`（method）— 源码第 739 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:739`

### `test_secretary_index`（method）— 源码第 743 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:743`

### `test_secretary_intake`（method）— 源码第 747 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:747`

### `test_secretary_timers`（method）— 源码第 751 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:751`

### `test_session_ask`（method）— 源码第 755 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:755`

### `test_session_destroy`（method）— 源码第 759 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:759`

### `test_session_draft`（method）— 源码第 763 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:763`

### `test_session_finished`（method）— 源码第 767 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:767`

### `test_session_get`（method）— 源码第 771 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:771`

### `test_session_list`（method）— 源码第 775 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:775`

### `test_session_machine`（method）— 源码第 779 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:779`

### `test_session_resume`（method）— 源码第 783 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:783`

### `test_session_run`（method）— 源码第 787 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:787`

### `test_session_send`（method）— 源码第 791 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:791`

### `test_session_spawn`（method）— 源码第 795 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:795`

### `test_session_state`（method）— 源码第 799 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:799`

### `test_session_stuck_scan`（method）— 源码第 803 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:803`

### `test_session_wait`（method）— 源码第 807 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:807`

### `test_skill_disable`（method）— 源码第 811 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:811`

### `test_skill_enable`（method）— 源码第 815 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:815`

### `test_skill_uninstall`（method）— 源码第 819 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:819`

### `test_skills_list`（method）— 源码第 823 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:823`

### `test_store_tmp_sweep`（method）— 源码第 827 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:827`

### `test_ticket_close`（method）— 源码第 831 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:831`

### `test_ticket_create_audit`（method）— 源码第 835 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:835`

### `test_ticket_create`（method）— 源码第 839 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:839`

### `test_ticket_file`（method）— 源码第 843 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:843`

### `test_ticket_files`（method）— 源码第 847 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:847`

### `test_ticket_freeze`（method）— 源码第 851 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:851`

### `test_ticket_get`（method）— 源码第 855 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:855`

### `test_ticket_list`（method）— 源码第 859 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:859`

### `test_ticket_message`（method）— 源码第 863 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:863`

### `test_ticket_note`（method）— 源码第 867 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:867`

### `test_ticket_role_spawn`（method）— 源码第 871 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:871`

### `test_ticket_role_task`（method）— 源码第 875 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:875`

### `test_ticket_roles`（method）— 源码第 879 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:879`

### `test_ticket_split`（method）— 源码第 883 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:883`

### `test_ticket_stall_scan`（method）— 源码第 887 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:887`

### `test_ticket_thread`（method）— 源码第 891 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:891`

### `test_ticket_unfreeze`（method）— 源码第 895 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:895`

### `test_timer_create`（method）— 源码第 899 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:899`

### `test_timer_delete`（method）— 源码第 903 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:903`

### `test_timer_index`（method）— 源码第 907 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:907`

### `test_timer_list`（method）— 源码第 911 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:911`

### `test_timer_tick`（method）— 源码第 915 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:915`

### `test_timer_toggle`（method）— 源码第 919 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:919`

### `test_timer_update`（method）— 源码第 923 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:923`

### `test_todo_context`（method）— 源码第 927 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:927`

### `test_todo_write`（method）— 源码第 931 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:931`

### `test_tool_external_run`（method）— 源码第 935 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:935`

### `test_tools_deps`（method）— 源码第 939 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:939`

### `test_tools_install`（method）— 源码第 943 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:943`

### `test_tools_list`（method）— 源码第 947 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:947`

### `test_trace_get`（method）— 源码第 951 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:951`

### `test_trace_list`（method）— 源码第 955 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:955`

### `test_trace_slow`（method）— 源码第 959 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:959`

### `test_view_arch`（method）— 源码第 963 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:963`

### `test_view_architecture`（method）— 源码第 967 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:967`

### `test_view_artifacts`（method）— 源码第 971 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:971`

### `test_view_click_machine`（method）— 源码第 975 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:975`

### `test_view_cloud_info`（method）— 源码第 979 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:979`

### `test_view_cloud`（method）— 源码第 983 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:983`

### `test_view_code_doc`（method）— 源码第 987 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:987`

### `test_view_forms`（method）— 源码第 991 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:991`

### `test_view_knowledge_doc`（method）— 源码第 995 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:995`

### `test_view_knowledge`（method）— 源码第 999 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:999`

### `test_view_logs`（method）— 源码第 1003 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1003`

### `test_view_node_chat`（method）— 源码第 1007 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1007`

### `test_view_nodes`（method）— 源码第 1011 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1011`

### `test_view_ops`（method）— 源码第 1015 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1015`

### `test_view_position`（method）— 源码第 1019 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1019`

### `test_view_positions`（method）— 源码第 1023 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1023`

### `test_view_project_detail`（method）— 源码第 1027 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1027`

### `test_view_projects_list`（method）— 源码第 1031 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1031`

### `test_view_secretary_info`（method）— 源码第 1035 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1035`

### `test_view_secretary`（method）— 源码第 1039 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1039`

### `test_view_skill_chat`（method）— 源码第 1043 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1043`

### `test_view_skill_decompose`（method）— 源码第 1047 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1047`

### `test_view_skills`（method）— 源码第 1051 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1051`

### `test_view_spec`（method）— 源码第 1055 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1055`

### `test_view_ticket_thread`（method）— 源码第 1059 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1059`

### `test_view_tickets`（method）— 源码第 1063 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1063`

### `test_view_timer`（method）— 源码第 1067 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1067`

### `test_view_tools`（method）— 源码第 1071 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1071`

### `test_view_trace`（method）— 源码第 1075 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1075`

### `test_view_traces`（method）— 源码第 1079 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1079`

### `test_view_user`（method）— 源码第 1083 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1083`

### `test_views_index`（method）— 源码第 1087 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1087`

### `test_views_list`（method）— 源码第 1091 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1091`

### `test_web_chat_reply`（method）— 源码第 1095 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1095`

### `test_web_page`（method）— 源码第 1099 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1099`

### `test_api_notify`（method）— 源码第 1107 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1107`

### `test_api_snapshot`（method）— 源码第 1111 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1111`

### `test_archive_gc`（method）— 源码第 1115 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1115`

### `test_archive_observability`（method）— 源码第 1119 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1119`

### `test_archive_transparent_read`（method）— 源码第 1123 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1123`

### `test_artifacts_index`（method）— 源码第 1127 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1127`

### `test_artifacts_list`（method）— 源码第 1131 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1131`

### `test_artifacts_read`（method）— 源码第 1135 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1135`

### `test_artifacts_stats`（method）— 源码第 1139 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1139`

### `test_artifacts_write`（method）— 源码第 1143 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1143`

### `test_asr_transcribe`（method）— 源码第 1147 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1147`

### `test_auth_change_password`（method）— 源码第 1151 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1151`

### `test_auth_login`（method）— 源码第 1155 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1155`

### `test_auth_logout`（method）— 源码第 1159 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1159`

### `test_auth_status`（method）— 源码第 1163 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1163`

### `test_channel_list`（method）— 源码第 1167 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1167`

### `test_channel_post`（method）— 源码第 1171 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1171`

### `test_channel_since`（method）— 源码第 1175 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1175`

### `test_channel_tail`（method）— 源码第 1179 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1179`

### `test_click_machine`（method）— 源码第 1183 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1183`

### `test_cloud_audit_list`（method）— 源码第 1187 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1187`

### `test_cloud_configure`（method）— 源码第 1191 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1191`

### `test_cloud_connection_test`（method）— 源码第 1195 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1195`

### `test_cloud_probe_roundtrip`（method）— 源码第 1199 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1199`

### `test_cloud_profile_delete`（method）— 源码第 1203 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1203`

### `test_cloud_profile_get`（method）— 源码第 1207 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1207`

### `test_cloud_profile_list`（method）— 源码第 1211 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1211`

### `test_cloud_profile_save`（method）— 源码第 1215 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1215`

### `test_cloud_profile_switch`（method）— 源码第 1219 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1219`

### `test_cloud_project_status`（method）— 源码第 1223 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1223`

### `test_cloud_provider_list`（method）— 源码第 1227 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1227`

### `test_cloud_status`（method）— 源码第 1231 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1231`

### `test_cloud_sync_plan`（method）— 源码第 1235 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1235`

### `test_cloud_sync_run`（method）— 源码第 1239 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1239`

### `test_code_docs_group`（method）— 源码第 1243 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1243`

### `test_code_docs_read`（method）— 源码第 1247 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1247`

### `test_code_docs`（method）— 源码第 1251 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1251`

### `test_console_chrome`（method）— 源码第 1255 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1255`

### `test_console_shell`（method）— 源码第 1259 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1259`

### `test_decompose_deps`（method）— 源码第 1263 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1263`

### `test_decompose_index`（method）— 源码第 1267 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1267`

### `test_decompose_inspect`（method）— 源码第 1271 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1271`

### `test_decompose_install`（method）— 源码第 1275 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1275`

### `test_decompose_register`（method）— 源码第 1279 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1279`

### `test_demands_list`（method）— 源码第 1283 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1283`

### `test_demands_manifest`（method）— 源码第 1287 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1287`

### `test_deploy_topology`（method）— 源码第 1291 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1291`

### `test_health_live`（method）— 源码第 1295 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1295`

### `test_health_self`（method）— 源码第 1299 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1299`

### `test_knowledge_compose`（method）— 源码第 1303 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1303`

### `test_knowledge_index`（method）— 源码第 1307 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1307`

### `test_knowledge_list`（method）— 源码第 1311 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1311`

### `test_knowledge_overview`（method）— 源码第 1315 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1315`

### `test_knowledge_read`（method）— 源码第 1319 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1319`

### `test_knowledge_remove_project`（method）— 源码第 1323 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1323`

### `test_knowledge_search`（method）— 源码第 1327 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1327`

### `test_knowledge_write`（method）— 源码第 1331 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1331`

### `test_library_check`（method）— 源码第 1335 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1335`

### `test_library_design`（method）— 源码第 1339 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1339`

### `test_library_get`（method）— 源码第 1343 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1343`

### `test_library_list`（method）— 源码第 1347 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1347`

### `test_library_prompt_patch`（method）— 源码第 1351 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1351`

### `test_library_role_prompt`（method）— 源码第 1355 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1355`

### `test_library_summary`（method）— 源码第 1359 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1359`

### `test_llm_chat_stream`（method）— 源码第 1363 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1363`

### `test_llm_chat`（method）— 源码第 1367 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1367`

### `test_logs_index`（method）— 源码第 1371 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1371`

### `test_message_wire`（method）— 源码第 1375 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1375`

### `test_node_bind`（method）— 源码第 1379 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1379`

### `test_node_configure`（method）— 源码第 1383 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1383`

### `test_nodes_acquire`（method）— 源码第 1387 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1387`

### `test_nodes_backups`（method）— 源码第 1391 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1391`

### `test_nodes_entry`（method）— 源码第 1395 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1395`

### `test_nodes_fence_check`（method）— 源码第 1399 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1399`

### `test_nodes_heartbeat`（method）— 源码第 1403 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1403`

### `test_nodes_list`（method）— 源码第 1407 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1407`

### `test_nodes_migrations`（method）— 源码第 1411 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1411`

### `test_nodes_project_node`（method）— 源码第 1415 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1415`

### `test_nodes_push_register`（method）— 源码第 1419 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1419`

### `test_nodes_reassign`（method）— 源码第 1423 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1423`

### `test_nodes_register`（method）— 源码第 1427 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1427`

### `test_nodes_release`（method）— 源码第 1431 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1431`

### `test_nodes_renew`（method）— 源码第 1435 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1435`

### `test_nodes_role`（method）— 源码第 1439 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1439`

### `test_ops_export`（method）— 源码第 1443 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1443`

### `test_ops_logs`（method）— 源码第 1447 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1447`

### `test_ops_overview`（method）— 源码第 1451 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1451`

### `test_ops_record`（method）— 源码第 1455 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1455`

### `test_ops_scan`（method）— 源码第 1459 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1459`

### `test_position_get`（method）— 源码第 1463 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1463`

### `test_position_list`（method）— 源码第 1467 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1467`

### `test_position_tools`（method）— 源码第 1471 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1471`

### `test_project_override_toggle`（method）— 源码第 1475 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1475`

### `test_project_positions`（method）— 源码第 1479 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1479`

### `test_project_skills`（method）— 源码第 1483 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1483`

### `test_project_tools`（method）— 源码第 1487 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1487`

### `test_project_tree`（method）— 源码第 1491 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1491`

### `test_project_workspace`（method）— 源码第 1495 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1495`

### `test_projects_archive`（method）— 源码第 1499 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1499`

### `test_projects_create`（method）— 源码第 1503 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1503`

### `test_projects_delete`（method）— 源码第 1507 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1507`

### `test_projects_get`（method）— 源码第 1511 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1511`

### `test_projects_list`（method）— 源码第 1515 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1515`

### `test_projects_rename`（method）— 源码第 1519 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1519`

### `test_projects_set_root`（method）— 源码第 1523 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1523`

### `test_react_run`（method）— 源码第 1527 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1527`

### `test_role_session_members`（method）— 源码第 1531 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1531`

### `test_role_session_message`（method）— 源码第 1535 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1535`

### `test_role_session_open`（method）— 源码第 1539 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1539`

### `test_runtime_params`（method）— 源码第 1543 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1543`

### `test_sandbox_capability`（method）— 源码第 1547 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1547`

### `test_sandbox_plan`（method）— 源码第 1551 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1551`

### `test_secretary_autoflush`（method）— 源码第 1555 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1555`

### `test_secretary_discard`（method）— 源码第 1559 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1559`

### `test_secretary_flush`（method）— 源码第 1563 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1563`

### `test_secretary_index`（method）— 源码第 1567 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1567`

### `test_secretary_intake`（method）— 源码第 1571 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1571`

### `test_secretary_timers`（method）— 源码第 1575 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1575`

### `test_session_ask`（method）— 源码第 1579 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1579`

### `test_session_destroy`（method）— 源码第 1583 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1583`

### `test_session_draft`（method）— 源码第 1587 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1587`

### `test_session_finished`（method）— 源码第 1591 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1591`

### `test_session_get`（method）— 源码第 1595 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1595`

### `test_session_list`（method）— 源码第 1599 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1599`

### `test_session_machine`（method）— 源码第 1603 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1603`

### `test_session_resume`（method）— 源码第 1607 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1607`

### `test_session_run`（method）— 源码第 1611 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1611`

### `test_session_send`（method）— 源码第 1615 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1615`

### `test_session_spawn`（method）— 源码第 1619 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1619`

### `test_session_state`（method）— 源码第 1623 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1623`

### `test_session_stuck_scan`（method）— 源码第 1627 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1627`

### `test_session_wait`（method）— 源码第 1631 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1631`

### `test_skill_disable`（method）— 源码第 1635 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1635`

### `test_skill_enable`（method）— 源码第 1639 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1639`

### `test_skill_uninstall`（method）— 源码第 1643 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1643`

### `test_skills_list`（method）— 源码第 1647 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1647`

### `test_store_tmp_sweep`（method）— 源码第 1651 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1651`

### `test_ticket_close`（method）— 源码第 1655 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1655`

### `test_ticket_create_audit`（method）— 源码第 1659 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1659`

### `test_ticket_create`（method）— 源码第 1663 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1663`

### `test_ticket_file`（method）— 源码第 1667 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1667`

### `test_ticket_files`（method）— 源码第 1671 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1671`

### `test_ticket_freeze`（method）— 源码第 1675 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1675`

### `test_ticket_get`（method）— 源码第 1679 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1679`

### `test_ticket_list`（method）— 源码第 1683 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1683`

### `test_ticket_message`（method）— 源码第 1687 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1687`

### `test_ticket_note`（method）— 源码第 1691 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1691`

### `test_ticket_role_spawn`（method）— 源码第 1695 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1695`

### `test_ticket_role_task`（method）— 源码第 1699 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1699`

### `test_ticket_roles`（method）— 源码第 1703 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1703`

### `test_ticket_split`（method）— 源码第 1707 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1707`

### `test_ticket_stall_scan`（method）— 源码第 1711 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1711`

### `test_ticket_thread`（method）— 源码第 1715 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1715`

### `test_ticket_unfreeze`（method）— 源码第 1719 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1719`

### `test_timer_create`（method）— 源码第 1723 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1723`

### `test_timer_delete`（method）— 源码第 1727 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1727`

### `test_timer_index`（method）— 源码第 1731 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1731`

### `test_timer_list`（method）— 源码第 1735 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1735`

### `test_timer_tick`（method）— 源码第 1739 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1739`

### `test_timer_toggle`（method）— 源码第 1743 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1743`

### `test_timer_update`（method）— 源码第 1747 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1747`

### `test_todo_context`（method）— 源码第 1751 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1751`

### `test_todo_write`（method）— 源码第 1755 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1755`

### `test_tool_external_run`（method）— 源码第 1759 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1759`

### `test_tools_deps`（method）— 源码第 1763 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1763`

### `test_tools_install`（method）— 源码第 1767 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1767`

### `test_tools_list`（method）— 源码第 1771 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1771`

### `test_trace_get`（method）— 源码第 1775 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1775`

### `test_trace_list`（method）— 源码第 1779 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1779`

### `test_trace_slow`（method）— 源码第 1783 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1783`

### `test_view_arch`（method）— 源码第 1787 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1787`

### `test_view_architecture`（method）— 源码第 1791 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1791`

### `test_view_artifacts`（method）— 源码第 1795 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1795`

### `test_view_click_machine`（method）— 源码第 1799 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1799`

### `test_view_cloud_info`（method）— 源码第 1803 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1803`

### `test_view_cloud`（method）— 源码第 1807 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1807`

### `test_view_code_doc`（method）— 源码第 1811 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1811`

### `test_view_forms`（method）— 源码第 1815 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1815`

### `test_view_knowledge_doc`（method）— 源码第 1819 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1819`

### `test_view_knowledge`（method）— 源码第 1823 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1823`

### `test_view_logs`（method）— 源码第 1827 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1827`

### `test_view_node_chat`（method）— 源码第 1831 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1831`

### `test_view_nodes`（method）— 源码第 1835 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1835`

### `test_view_ops`（method）— 源码第 1839 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1839`

### `test_view_position`（method）— 源码第 1843 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1843`

### `test_view_positions`（method）— 源码第 1847 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1847`

### `test_view_project_detail`（method）— 源码第 1851 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1851`

### `test_view_projects_list`（method）— 源码第 1855 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1855`

### `test_view_secretary_info`（method）— 源码第 1859 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1859`

### `test_view_secretary`（method）— 源码第 1863 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1863`

### `test_view_skill_chat`（method）— 源码第 1867 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1867`

### `test_view_skill_decompose`（method）— 源码第 1871 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1871`

### `test_view_skills`（method）— 源码第 1875 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1875`

### `test_view_spec`（method）— 源码第 1879 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1879`

### `test_view_ticket_thread`（method）— 源码第 1883 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1883`

### `test_view_tickets`（method）— 源码第 1887 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1887`

### `test_view_timer`（method）— 源码第 1891 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1891`

### `test_view_tools`（method）— 源码第 1895 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1895`

### `test_view_trace`（method）— 源码第 1899 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1899`

### `test_view_traces`（method）— 源码第 1903 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1903`

### `test_view_user`（method）— 源码第 1907 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1907`

### `test_views_index`（method）— 源码第 1911 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1911`

### `test_views_list`（method）— 源码第 1915 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1915`

### `test_web_chat_reply`（method）— 源码第 1919 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1919`

### `test_web_page`（method）— 源码第 1923 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1923`

### `test_api_notify`（method）— 源码第 1931 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1931`

### `test_api_snapshot`（method）— 源码第 1935 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1935`

### `test_archive_gc`（method）— 源码第 1939 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1939`

### `test_archive_observability`（method）— 源码第 1943 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1943`

### `test_archive_transparent_read`（method）— 源码第 1947 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1947`

### `test_artifacts_index`（method）— 源码第 1951 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1951`

### `test_artifacts_list`（method）— 源码第 1955 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1955`

### `test_artifacts_read`（method）— 源码第 1959 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1959`

### `test_artifacts_stats`（method）— 源码第 1963 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1963`

### `test_artifacts_write`（method）— 源码第 1967 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1967`

### `test_asr_transcribe`（method）— 源码第 1971 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1971`

### `test_auth_change_password`（method）— 源码第 1975 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1975`

### `test_auth_login`（method）— 源码第 1979 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1979`

### `test_auth_logout`（method）— 源码第 1983 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1983`

### `test_auth_status`（method）— 源码第 1987 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1987`

### `test_channel_list`（method）— 源码第 1991 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1991`

### `test_channel_post`（method）— 源码第 1995 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1995`

### `test_channel_since`（method）— 源码第 1999 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1999`

### `test_channel_tail`（method）— 源码第 2003 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2003`

### `test_click_machine`（method）— 源码第 2007 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2007`

### `test_cloud_audit_list`（method）— 源码第 2011 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2011`

### `test_cloud_configure`（method）— 源码第 2015 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2015`

### `test_cloud_connection_test`（method）— 源码第 2019 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2019`

### `test_cloud_probe_roundtrip`（method）— 源码第 2023 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2023`

### `test_cloud_profile_delete`（method）— 源码第 2027 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2027`

### `test_cloud_profile_get`（method）— 源码第 2031 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2031`

### `test_cloud_profile_list`（method）— 源码第 2035 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2035`

### `test_cloud_profile_save`（method）— 源码第 2039 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2039`

### `test_cloud_profile_switch`（method）— 源码第 2043 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2043`

### `test_cloud_project_status`（method）— 源码第 2047 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2047`

### `test_cloud_provider_list`（method）— 源码第 2051 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2051`

### `test_cloud_status`（method）— 源码第 2055 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2055`

### `test_cloud_sync_plan`（method）— 源码第 2059 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2059`

### `test_cloud_sync_run`（method）— 源码第 2063 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2063`

### `test_code_docs_group`（method）— 源码第 2067 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2067`

### `test_code_docs_read`（method）— 源码第 2071 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2071`

### `test_code_docs`（method）— 源码第 2075 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2075`

### `test_console_chrome`（method）— 源码第 2079 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2079`

### `test_console_shell`（method）— 源码第 2083 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2083`

### `test_decompose_deps`（method）— 源码第 2087 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2087`

### `test_decompose_index`（method）— 源码第 2091 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2091`

### `test_decompose_inspect`（method）— 源码第 2095 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2095`

### `test_decompose_install`（method）— 源码第 2099 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2099`

### `test_decompose_register`（method）— 源码第 2103 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2103`

### `test_demands_list`（method）— 源码第 2107 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2107`

### `test_demands_manifest`（method）— 源码第 2111 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2111`

### `test_deploy_topology`（method）— 源码第 2115 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2115`

### `test_health_live`（method）— 源码第 2119 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2119`

### `test_health_self`（method）— 源码第 2123 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2123`

### `test_knowledge_compose`（method）— 源码第 2127 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2127`

### `test_knowledge_index`（method）— 源码第 2131 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2131`

### `test_knowledge_list`（method）— 源码第 2135 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2135`

### `test_knowledge_overview`（method）— 源码第 2139 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2139`

### `test_knowledge_read`（method）— 源码第 2143 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2143`

### `test_knowledge_remove_project`（method）— 源码第 2147 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2147`

### `test_knowledge_search`（method）— 源码第 2151 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2151`

### `test_knowledge_write`（method）— 源码第 2155 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2155`

### `test_library_check`（method）— 源码第 2159 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2159`

### `test_library_design`（method）— 源码第 2163 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2163`

### `test_library_get`（method）— 源码第 2167 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2167`

### `test_library_list`（method）— 源码第 2171 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2171`

### `test_library_prompt_patch`（method）— 源码第 2175 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2175`

### `test_library_role_prompt`（method）— 源码第 2179 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2179`

### `test_library_summary`（method）— 源码第 2183 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2183`

### `test_llm_chat_stream`（method）— 源码第 2187 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2187`

### `test_llm_chat`（method）— 源码第 2191 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2191`

### `test_logs_index`（method）— 源码第 2195 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2195`

### `test_message_wire`（method）— 源码第 2199 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2199`

### `test_node_bind`（method）— 源码第 2203 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2203`

### `test_node_configure`（method）— 源码第 2207 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2207`

### `test_nodes_acquire`（method）— 源码第 2211 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2211`

### `test_nodes_backups`（method）— 源码第 2215 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2215`

### `test_nodes_entry`（method）— 源码第 2219 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2219`

### `test_nodes_fence_check`（method）— 源码第 2223 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2223`

### `test_nodes_heartbeat`（method）— 源码第 2227 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2227`

### `test_nodes_list`（method）— 源码第 2231 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2231`

### `test_nodes_migrations`（method）— 源码第 2235 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2235`

### `test_nodes_project_node`（method）— 源码第 2239 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2239`

### `test_nodes_push_register`（method）— 源码第 2243 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2243`

### `test_nodes_reassign`（method）— 源码第 2247 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2247`

### `test_nodes_register`（method）— 源码第 2251 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2251`

### `test_nodes_release`（method）— 源码第 2255 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2255`

### `test_nodes_renew`（method）— 源码第 2259 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2259`

### `test_nodes_role`（method）— 源码第 2263 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2263`

### `test_ops_export`（method）— 源码第 2267 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2267`

### `test_ops_logs`（method）— 源码第 2271 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2271`

### `test_ops_overview`（method）— 源码第 2275 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2275`

### `test_ops_record`（method）— 源码第 2279 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2279`

### `test_ops_scan`（method）— 源码第 2283 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2283`

### `test_position_get`（method）— 源码第 2287 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2287`

### `test_position_list`（method）— 源码第 2291 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2291`

### `test_position_tools`（method）— 源码第 2295 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2295`

### `test_project_override_toggle`（method）— 源码第 2299 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2299`

### `test_project_positions`（method）— 源码第 2303 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2303`

### `test_project_skills`（method）— 源码第 2307 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2307`

### `test_project_tools`（method）— 源码第 2311 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2311`

### `test_project_tree`（method）— 源码第 2315 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2315`

### `test_project_workspace`（method）— 源码第 2319 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2319`

### `test_projects_archive`（method）— 源码第 2323 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2323`

### `test_projects_create`（method）— 源码第 2327 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2327`

### `test_projects_delete`（method）— 源码第 2331 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2331`

### `test_projects_get`（method）— 源码第 2335 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2335`

### `test_projects_list`（method）— 源码第 2339 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2339`

### `test_projects_rename`（method）— 源码第 2343 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2343`

### `test_projects_set_root`（method）— 源码第 2347 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2347`

### `test_react_run`（method）— 源码第 2351 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2351`

### `test_role_session_members`（method）— 源码第 2355 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2355`

### `test_role_session_message`（method）— 源码第 2359 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2359`

### `test_role_session_open`（method）— 源码第 2363 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2363`

### `test_runtime_params`（method）— 源码第 2367 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2367`

### `test_sandbox_capability`（method）— 源码第 2371 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2371`

### `test_sandbox_plan`（method）— 源码第 2375 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2375`

### `test_secretary_autoflush`（method）— 源码第 2379 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2379`

### `test_secretary_discard`（method）— 源码第 2383 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2383`

### `test_secretary_flush`（method）— 源码第 2387 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2387`

### `test_secretary_index`（method）— 源码第 2391 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2391`

### `test_secretary_intake`（method）— 源码第 2395 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2395`

### `test_secretary_timers`（method）— 源码第 2399 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2399`

### `test_session_ask`（method）— 源码第 2403 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2403`

### `test_session_destroy`（method）— 源码第 2407 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2407`

### `test_session_draft`（method）— 源码第 2411 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2411`

### `test_session_finished`（method）— 源码第 2415 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2415`

### `test_session_get`（method）— 源码第 2419 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2419`

### `test_session_list`（method）— 源码第 2423 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2423`

### `test_session_machine`（method）— 源码第 2427 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2427`

### `test_session_resume`（method）— 源码第 2431 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2431`

### `test_session_run`（method）— 源码第 2435 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2435`

### `test_session_send`（method）— 源码第 2439 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2439`

### `test_session_spawn`（method）— 源码第 2443 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2443`

### `test_session_state`（method）— 源码第 2447 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2447`

### `test_session_stuck_scan`（method）— 源码第 2451 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2451`

### `test_session_wait`（method）— 源码第 2455 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2455`

### `test_skill_disable`（method）— 源码第 2459 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2459`

### `test_skill_enable`（method）— 源码第 2463 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2463`

### `test_skill_uninstall`（method）— 源码第 2467 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2467`

### `test_skills_list`（method）— 源码第 2471 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2471`

### `test_store_tmp_sweep`（method）— 源码第 2475 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2475`

### `test_ticket_close`（method）— 源码第 2479 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2479`

### `test_ticket_create_audit`（method）— 源码第 2483 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2483`

### `test_ticket_create`（method）— 源码第 2487 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2487`

### `test_ticket_file`（method）— 源码第 2491 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2491`

### `test_ticket_files`（method）— 源码第 2495 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2495`

### `test_ticket_freeze`（method）— 源码第 2499 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2499`

### `test_ticket_get`（method）— 源码第 2503 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2503`

### `test_ticket_list`（method）— 源码第 2507 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2507`

### `test_ticket_message`（method）— 源码第 2511 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2511`

### `test_ticket_note`（method）— 源码第 2515 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2515`

### `test_ticket_role_spawn`（method）— 源码第 2519 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2519`

### `test_ticket_role_task`（method）— 源码第 2523 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2523`

### `test_ticket_roles`（method）— 源码第 2527 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2527`

### `test_ticket_split`（method）— 源码第 2531 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2531`

### `test_ticket_stall_scan`（method）— 源码第 2535 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2535`

### `test_ticket_thread`（method）— 源码第 2539 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2539`

### `test_ticket_unfreeze`（method）— 源码第 2543 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2543`

### `test_timer_create`（method）— 源码第 2547 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2547`

### `test_timer_delete`（method）— 源码第 2551 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2551`

### `test_timer_index`（method）— 源码第 2555 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2555`

### `test_timer_list`（method）— 源码第 2559 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2559`

### `test_timer_tick`（method）— 源码第 2563 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2563`

### `test_timer_toggle`（method）— 源码第 2567 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2567`

### `test_timer_update`（method）— 源码第 2571 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2571`

### `test_todo_context`（method）— 源码第 2575 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2575`

### `test_todo_write`（method）— 源码第 2579 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2579`

### `test_tool_external_run`（method）— 源码第 2583 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2583`

### `test_tools_deps`（method）— 源码第 2587 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2587`

### `test_tools_install`（method）— 源码第 2591 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2591`

### `test_tools_list`（method）— 源码第 2595 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2595`

### `test_trace_get`（method）— 源码第 2599 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2599`

### `test_trace_list`（method）— 源码第 2603 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2603`

### `test_trace_slow`（method）— 源码第 2607 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2607`

### `test_view_arch`（method）— 源码第 2611 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2611`

### `test_view_architecture`（method）— 源码第 2615 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2615`

### `test_view_artifacts`（method）— 源码第 2619 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2619`

### `test_view_click_machine`（method）— 源码第 2623 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2623`

### `test_view_cloud_info`（method）— 源码第 2627 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2627`

### `test_view_cloud`（method）— 源码第 2631 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2631`

### `test_view_code_doc`（method）— 源码第 2635 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2635`

### `test_view_forms`（method）— 源码第 2639 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2639`

### `test_view_knowledge_doc`（method）— 源码第 2643 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2643`

### `test_view_knowledge`（method）— 源码第 2647 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2647`

### `test_view_logs`（method）— 源码第 2651 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2651`

### `test_view_node_chat`（method）— 源码第 2655 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2655`

### `test_view_nodes`（method）— 源码第 2659 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2659`

### `test_view_ops`（method）— 源码第 2663 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2663`

### `test_view_position`（method）— 源码第 2667 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2667`

### `test_view_positions`（method）— 源码第 2671 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2671`

### `test_view_project_detail`（method）— 源码第 2675 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2675`

### `test_view_projects_list`（method）— 源码第 2679 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2679`

### `test_view_secretary_info`（method）— 源码第 2683 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2683`

### `test_view_secretary`（method）— 源码第 2687 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2687`

### `test_view_skill_chat`（method）— 源码第 2691 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2691`

### `test_view_skill_decompose`（method）— 源码第 2695 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2695`

### `test_view_skills`（method）— 源码第 2699 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2699`

### `test_view_spec`（method）— 源码第 2703 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2703`

### `test_view_ticket_thread`（method）— 源码第 2707 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2707`

### `test_view_tickets`（method）— 源码第 2711 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2711`

### `test_view_timer`（method）— 源码第 2715 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2715`

### `test_view_tools`（method）— 源码第 2719 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2719`

### `test_view_trace`（method）— 源码第 2723 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2723`

### `test_view_traces`（method）— 源码第 2727 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2727`

### `test_view_user`（method）— 源码第 2731 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2731`

### `test_views_index`（method）— 源码第 2735 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2735`

### `test_views_list`（method）— 源码第 2739 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2739`

### `test_web_chat_reply`（method）— 源码第 2743 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2743`

### `test_web_page`（method）— 源码第 2747 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2747`

### `test_api_notify`（method）— 源码第 2755 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2755`

### `test_api_snapshot`（method）— 源码第 2759 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2759`

### `test_archive_gc`（method）— 源码第 2763 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2763`

### `test_archive_observability`（method）— 源码第 2767 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2767`

### `test_archive_transparent_read`（method）— 源码第 2771 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2771`

### `test_artifacts_index`（method）— 源码第 2775 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2775`

### `test_artifacts_list`（method）— 源码第 2779 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2779`

### `test_artifacts_read`（method）— 源码第 2783 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2783`

### `test_artifacts_stats`（method）— 源码第 2787 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2787`

### `test_artifacts_write`（method）— 源码第 2791 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2791`

### `test_asr_transcribe`（method）— 源码第 2795 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2795`

### `test_auth_change_password`（method）— 源码第 2799 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2799`

### `test_auth_login`（method）— 源码第 2803 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2803`

### `test_auth_logout`（method）— 源码第 2807 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2807`

### `test_auth_status`（method）— 源码第 2811 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2811`

### `test_channel_list`（method）— 源码第 2815 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2815`

### `test_channel_post`（method）— 源码第 2819 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2819`

### `test_channel_since`（method）— 源码第 2823 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2823`

### `test_channel_tail`（method）— 源码第 2827 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2827`

### `test_click_machine`（method）— 源码第 2831 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2831`

### `test_cloud_audit_list`（method）— 源码第 2835 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2835`

### `test_cloud_configure`（method）— 源码第 2839 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2839`

### `test_cloud_connection_test`（method）— 源码第 2843 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2843`

### `test_cloud_probe_roundtrip`（method）— 源码第 2847 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2847`

### `test_cloud_profile_delete`（method）— 源码第 2851 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2851`

### `test_cloud_profile_get`（method）— 源码第 2855 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2855`

### `test_cloud_profile_list`（method）— 源码第 2859 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2859`

### `test_cloud_profile_save`（method）— 源码第 2863 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2863`

### `test_cloud_profile_switch`（method）— 源码第 2867 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2867`

### `test_cloud_project_status`（method）— 源码第 2871 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2871`

### `test_cloud_provider_list`（method）— 源码第 2875 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2875`

### `test_cloud_status`（method）— 源码第 2879 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2879`

### `test_cloud_sync_plan`（method）— 源码第 2883 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2883`

### `test_cloud_sync_run`（method）— 源码第 2887 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2887`

### `test_code_docs_group`（method）— 源码第 2891 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2891`

### `test_code_docs_read`（method）— 源码第 2895 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2895`

### `test_code_docs`（method）— 源码第 2899 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2899`

### `test_console_chrome`（method）— 源码第 2903 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2903`

### `test_console_shell`（method）— 源码第 2907 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2907`

### `test_decompose_deps`（method）— 源码第 2911 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2911`

### `test_decompose_index`（method）— 源码第 2915 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2915`

### `test_decompose_inspect`（method）— 源码第 2919 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2919`

### `test_decompose_install`（method）— 源码第 2923 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2923`

### `test_decompose_register`（method）— 源码第 2927 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2927`

### `test_demands_list`（method）— 源码第 2931 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2931`

### `test_demands_manifest`（method）— 源码第 2935 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2935`

### `test_deploy_topology`（method）— 源码第 2939 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2939`

### `test_health_live`（method）— 源码第 2943 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2943`

### `test_health_self`（method）— 源码第 2947 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2947`

### `test_knowledge_compose`（method）— 源码第 2951 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2951`

### `test_knowledge_index`（method）— 源码第 2955 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2955`

### `test_knowledge_list`（method）— 源码第 2959 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2959`

### `test_knowledge_overview`（method）— 源码第 2963 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2963`

### `test_knowledge_read`（method）— 源码第 2967 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2967`

### `test_knowledge_remove_project`（method）— 源码第 2971 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2971`

### `test_knowledge_search`（method）— 源码第 2975 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2975`

### `test_knowledge_write`（method）— 源码第 2979 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2979`

### `test_library_check`（method）— 源码第 2983 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2983`

### `test_library_design`（method）— 源码第 2987 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2987`

### `test_library_get`（method）— 源码第 2991 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2991`

### `test_library_list`（method）— 源码第 2995 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2995`

### `test_library_prompt_patch`（method）— 源码第 2999 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2999`

### `test_library_role_prompt`（method）— 源码第 3003 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3003`

### `test_library_summary`（method）— 源码第 3007 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3007`

### `test_llm_chat_stream`（method）— 源码第 3011 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3011`

### `test_llm_chat`（method）— 源码第 3015 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3015`

### `test_logs_index`（method）— 源码第 3019 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3019`

### `test_message_wire`（method）— 源码第 3023 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3023`

### `test_node_bind`（method）— 源码第 3027 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3027`

### `test_node_configure`（method）— 源码第 3031 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3031`

### `test_nodes_acquire`（method）— 源码第 3035 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3035`

### `test_nodes_backups`（method）— 源码第 3039 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3039`

### `test_nodes_entry`（method）— 源码第 3043 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3043`

### `test_nodes_fence_check`（method）— 源码第 3047 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3047`

### `test_nodes_heartbeat`（method）— 源码第 3051 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3051`

### `test_nodes_list`（method）— 源码第 3055 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3055`

### `test_nodes_migrations`（method）— 源码第 3059 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3059`

### `test_nodes_project_node`（method）— 源码第 3063 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3063`

### `test_nodes_push_register`（method）— 源码第 3067 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3067`

### `test_nodes_reassign`（method）— 源码第 3071 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3071`

### `test_nodes_register`（method）— 源码第 3075 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3075`

### `test_nodes_release`（method）— 源码第 3079 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3079`

### `test_nodes_renew`（method）— 源码第 3083 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3083`

### `test_nodes_role`（method）— 源码第 3087 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3087`

### `test_ops_export`（method）— 源码第 3091 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3091`

### `test_ops_logs`（method）— 源码第 3095 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3095`

### `test_ops_overview`（method）— 源码第 3099 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3099`

### `test_ops_record`（method）— 源码第 3103 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3103`

### `test_ops_scan`（method）— 源码第 3107 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3107`

### `test_position_get`（method）— 源码第 3111 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3111`

### `test_position_list`（method）— 源码第 3115 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3115`

### `test_position_tools`（method）— 源码第 3119 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3119`

### `test_project_override_toggle`（method）— 源码第 3123 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3123`

### `test_project_positions`（method）— 源码第 3127 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3127`

### `test_project_skills`（method）— 源码第 3131 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3131`

### `test_project_tools`（method）— 源码第 3135 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3135`

### `test_project_tree`（method）— 源码第 3139 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3139`

### `test_project_workspace`（method）— 源码第 3143 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3143`

### `test_projects_archive`（method）— 源码第 3147 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3147`

### `test_projects_create`（method）— 源码第 3151 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3151`

### `test_projects_delete`（method）— 源码第 3155 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3155`

### `test_projects_get`（method）— 源码第 3159 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3159`

### `test_projects_list`（method）— 源码第 3163 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3163`

### `test_projects_rename`（method）— 源码第 3167 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3167`

### `test_projects_set_root`（method）— 源码第 3171 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3171`

### `test_react_run`（method）— 源码第 3175 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3175`

### `test_role_session_members`（method）— 源码第 3179 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3179`

### `test_role_session_message`（method）— 源码第 3183 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3183`

### `test_role_session_open`（method）— 源码第 3187 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3187`

### `test_runtime_params`（method）— 源码第 3191 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3191`

### `test_sandbox_capability`（method）— 源码第 3195 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3195`

### `test_sandbox_plan`（method）— 源码第 3199 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3199`

### `test_secretary_autoflush`（method）— 源码第 3203 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3203`

### `test_secretary_discard`（method）— 源码第 3207 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3207`

### `test_secretary_flush`（method）— 源码第 3211 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3211`

### `test_secretary_index`（method）— 源码第 3215 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3215`

### `test_secretary_intake`（method）— 源码第 3219 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3219`

### `test_secretary_timers`（method）— 源码第 3223 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3223`

### `test_session_ask`（method）— 源码第 3227 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3227`

### `test_session_destroy`（method）— 源码第 3231 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3231`

### `test_session_draft`（method）— 源码第 3235 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3235`

### `test_session_finished`（method）— 源码第 3239 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3239`

### `test_session_get`（method）— 源码第 3243 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3243`

### `test_session_list`（method）— 源码第 3247 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3247`

### `test_session_machine`（method）— 源码第 3251 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3251`

### `test_session_resume`（method）— 源码第 3255 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3255`

### `test_session_run`（method）— 源码第 3259 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3259`

### `test_session_send`（method）— 源码第 3263 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3263`

### `test_session_spawn`（method）— 源码第 3267 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3267`

### `test_session_state`（method）— 源码第 3271 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3271`

### `test_session_stuck_scan`（method）— 源码第 3275 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3275`

### `test_session_wait`（method）— 源码第 3279 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3279`

### `test_skill_disable`（method）— 源码第 3283 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3283`

### `test_skill_enable`（method）— 源码第 3287 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3287`

### `test_skill_uninstall`（method）— 源码第 3291 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3291`

### `test_skills_list`（method）— 源码第 3295 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3295`

### `test_store_tmp_sweep`（method）— 源码第 3299 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3299`

### `test_ticket_close`（method）— 源码第 3303 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3303`

### `test_ticket_create_audit`（method）— 源码第 3307 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3307`

### `test_ticket_create`（method）— 源码第 3311 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3311`

### `test_ticket_file`（method）— 源码第 3315 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3315`

### `test_ticket_files`（method）— 源码第 3319 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3319`

### `test_ticket_freeze`（method）— 源码第 3323 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3323`

### `test_ticket_get`（method）— 源码第 3327 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3327`

### `test_ticket_list`（method）— 源码第 3331 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3331`

### `test_ticket_message`（method）— 源码第 3335 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3335`

### `test_ticket_note`（method）— 源码第 3339 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3339`

### `test_ticket_role_spawn`（method）— 源码第 3343 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3343`

### `test_ticket_role_task`（method）— 源码第 3347 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3347`

### `test_ticket_roles`（method）— 源码第 3351 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3351`

### `test_ticket_split`（method）— 源码第 3355 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3355`

### `test_ticket_stall_scan`（method）— 源码第 3359 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3359`

### `test_ticket_thread`（method）— 源码第 3363 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3363`

### `test_ticket_unfreeze`（method）— 源码第 3367 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3367`

### `test_timer_create`（method）— 源码第 3371 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3371`

### `test_timer_delete`（method）— 源码第 3375 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3375`

### `test_timer_index`（method）— 源码第 3379 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3379`

### `test_timer_list`（method）— 源码第 3383 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3383`

### `test_timer_tick`（method）— 源码第 3387 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3387`

### `test_timer_toggle`（method）— 源码第 3391 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3391`

### `test_timer_update`（method）— 源码第 3395 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3395`

### `test_todo_context`（method）— 源码第 3399 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3399`

### `test_todo_write`（method）— 源码第 3403 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3403`

### `test_tool_external_run`（method）— 源码第 3407 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3407`

### `test_tools_deps`（method）— 源码第 3411 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3411`

### `test_tools_install`（method）— 源码第 3415 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3415`

### `test_tools_list`（method）— 源码第 3419 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3419`

### `test_trace_get`（method）— 源码第 3423 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3423`

### `test_trace_list`（method）— 源码第 3427 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3427`

### `test_trace_slow`（method）— 源码第 3431 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3431`

### `test_view_arch`（method）— 源码第 3435 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3435`

### `test_view_architecture`（method）— 源码第 3439 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3439`

### `test_view_artifacts`（method）— 源码第 3443 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3443`

### `test_view_click_machine`（method）— 源码第 3447 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3447`

### `test_view_cloud_info`（method）— 源码第 3451 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3451`

### `test_view_cloud`（method）— 源码第 3455 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3455`

### `test_view_code_doc`（method）— 源码第 3459 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3459`

### `test_view_forms`（method）— 源码第 3463 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3463`

### `test_view_knowledge_doc`（method）— 源码第 3467 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3467`

### `test_view_knowledge`（method）— 源码第 3471 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3471`

### `test_view_logs`（method）— 源码第 3475 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3475`

### `test_view_node_chat`（method）— 源码第 3479 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3479`

### `test_view_nodes`（method）— 源码第 3483 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3483`

### `test_view_ops`（method）— 源码第 3487 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3487`

### `test_view_position`（method）— 源码第 3491 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3491`

### `test_view_positions`（method）— 源码第 3495 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3495`

### `test_view_project_detail`（method）— 源码第 3499 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3499`

### `test_view_projects_list`（method）— 源码第 3503 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3503`

### `test_view_secretary_info`（method）— 源码第 3507 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3507`

### `test_view_secretary`（method）— 源码第 3511 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3511`

### `test_view_skill_chat`（method）— 源码第 3515 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3515`

### `test_view_skill_decompose`（method）— 源码第 3519 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3519`

### `test_view_skills`（method）— 源码第 3523 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3523`

### `test_view_spec`（method）— 源码第 3527 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3527`

### `test_view_ticket_thread`（method）— 源码第 3531 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3531`

### `test_view_tickets`（method）— 源码第 3535 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3535`

### `test_view_timer`（method）— 源码第 3539 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3539`

### `test_view_tools`（method）— 源码第 3543 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3543`

### `test_view_trace`（method）— 源码第 3547 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3547`

### `test_view_traces`（method）— 源码第 3551 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3551`

### `test_view_user`（method）— 源码第 3555 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3555`

### `test_views_index`（method）— 源码第 3559 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3559`

### `test_views_list`（method）— 源码第 3563 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3563`

### `test_web_chat_reply`（method）— 源码第 3567 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3567`

### `test_web_page`（method）— 源码第 3571 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3571`

### `test_api_notify`（method）— 源码第 3579 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3579`

### `test_api_snapshot`（method）— 源码第 3583 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3583`

### `test_archive_gc`（method）— 源码第 3587 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3587`

### `test_archive_observability`（method）— 源码第 3591 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3591`

### `test_archive_transparent_read`（method）— 源码第 3595 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3595`

### `test_artifacts_index`（method）— 源码第 3599 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3599`

### `test_artifacts_list`（method）— 源码第 3603 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3603`

### `test_artifacts_read`（method）— 源码第 3607 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3607`

### `test_artifacts_stats`（method）— 源码第 3611 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3611`

### `test_artifacts_write`（method）— 源码第 3615 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3615`

### `test_asr_transcribe`（method）— 源码第 3619 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3619`

### `test_auth_change_password`（method）— 源码第 3623 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3623`

### `test_auth_login`（method）— 源码第 3627 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3627`

### `test_auth_logout`（method）— 源码第 3631 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3631`

### `test_auth_status`（method）— 源码第 3635 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3635`

### `test_channel_list`（method）— 源码第 3639 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3639`

### `test_channel_post`（method）— 源码第 3643 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3643`

### `test_channel_since`（method）— 源码第 3647 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3647`

### `test_channel_tail`（method）— 源码第 3651 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3651`

### `test_click_machine`（method）— 源码第 3655 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3655`

### `test_cloud_audit_list`（method）— 源码第 3659 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3659`

### `test_cloud_configure`（method）— 源码第 3663 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3663`

### `test_cloud_connection_test`（method）— 源码第 3667 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3667`

### `test_cloud_probe_roundtrip`（method）— 源码第 3671 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3671`

### `test_cloud_profile_delete`（method）— 源码第 3675 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3675`

### `test_cloud_profile_get`（method）— 源码第 3679 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3679`

### `test_cloud_profile_list`（method）— 源码第 3683 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3683`

### `test_cloud_profile_save`（method）— 源码第 3687 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3687`

### `test_cloud_profile_switch`（method）— 源码第 3691 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3691`

### `test_cloud_project_status`（method）— 源码第 3695 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3695`

### `test_cloud_provider_list`（method）— 源码第 3699 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3699`

### `test_cloud_status`（method）— 源码第 3703 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3703`

### `test_cloud_sync_plan`（method）— 源码第 3707 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3707`

### `test_cloud_sync_run`（method）— 源码第 3711 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3711`

### `test_code_docs_group`（method）— 源码第 3715 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3715`

### `test_code_docs_read`（method）— 源码第 3719 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3719`

### `test_code_docs`（method）— 源码第 3723 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3723`

### `test_console_chrome`（method）— 源码第 3727 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3727`

### `test_console_shell`（method）— 源码第 3731 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3731`

### `test_decompose_deps`（method）— 源码第 3735 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3735`

### `test_decompose_index`（method）— 源码第 3739 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3739`

### `test_decompose_inspect`（method）— 源码第 3743 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3743`

### `test_decompose_install`（method）— 源码第 3747 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3747`

### `test_decompose_register`（method）— 源码第 3751 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3751`

### `test_demands_list`（method）— 源码第 3755 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3755`

### `test_demands_manifest`（method）— 源码第 3759 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3759`

### `test_deploy_topology`（method）— 源码第 3763 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3763`

### `test_health_live`（method）— 源码第 3767 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3767`

### `test_health_self`（method）— 源码第 3771 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3771`

### `test_knowledge_compose`（method）— 源码第 3775 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3775`

### `test_knowledge_index`（method）— 源码第 3779 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3779`

### `test_knowledge_list`（method）— 源码第 3783 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3783`

### `test_knowledge_overview`（method）— 源码第 3787 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3787`

### `test_knowledge_read`（method）— 源码第 3791 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3791`

### `test_knowledge_remove_project`（method）— 源码第 3795 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3795`

### `test_knowledge_search`（method）— 源码第 3799 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3799`

### `test_knowledge_write`（method）— 源码第 3803 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3803`

### `test_library_check`（method）— 源码第 3807 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3807`

### `test_library_design`（method）— 源码第 3811 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3811`

### `test_library_get`（method）— 源码第 3815 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3815`

### `test_library_list`（method）— 源码第 3819 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3819`

### `test_library_prompt_patch`（method）— 源码第 3823 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3823`

### `test_library_role_prompt`（method）— 源码第 3827 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3827`

### `test_library_summary`（method）— 源码第 3831 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3831`

### `test_llm_chat_stream`（method）— 源码第 3835 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3835`

### `test_llm_chat`（method）— 源码第 3839 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3839`

### `test_logs_index`（method）— 源码第 3843 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3843`

### `test_message_wire`（method）— 源码第 3847 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3847`

### `test_node_bind`（method）— 源码第 3851 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3851`

### `test_node_configure`（method）— 源码第 3855 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3855`

### `test_nodes_acquire`（method）— 源码第 3859 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3859`

### `test_nodes_backups`（method）— 源码第 3863 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3863`

### `test_nodes_entry`（method）— 源码第 3867 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3867`

### `test_nodes_fence_check`（method）— 源码第 3871 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3871`

### `test_nodes_heartbeat`（method）— 源码第 3875 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3875`

### `test_nodes_list`（method）— 源码第 3879 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3879`

### `test_nodes_migrations`（method）— 源码第 3883 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3883`

### `test_nodes_project_node`（method）— 源码第 3887 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3887`

### `test_nodes_push_register`（method）— 源码第 3891 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3891`

### `test_nodes_reassign`（method）— 源码第 3895 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3895`

### `test_nodes_register`（method）— 源码第 3899 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3899`

### `test_nodes_release`（method）— 源码第 3903 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3903`

### `test_nodes_renew`（method）— 源码第 3907 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3907`

### `test_nodes_role`（method）— 源码第 3911 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3911`

### `test_ops_export`（method）— 源码第 3915 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3915`

### `test_ops_logs`（method）— 源码第 3919 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3919`

### `test_ops_overview`（method）— 源码第 3923 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3923`

### `test_ops_record`（method）— 源码第 3927 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3927`

### `test_ops_scan`（method）— 源码第 3931 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3931`

### `test_position_get`（method）— 源码第 3935 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3935`

### `test_position_list`（method）— 源码第 3939 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3939`

### `test_position_tools`（method）— 源码第 3943 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3943`

### `test_project_override_toggle`（method）— 源码第 3947 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3947`

### `test_project_positions`（method）— 源码第 3951 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3951`

### `test_project_skills`（method）— 源码第 3955 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3955`

### `test_project_tools`（method）— 源码第 3959 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3959`

### `test_project_tree`（method）— 源码第 3963 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3963`

### `test_project_workspace`（method）— 源码第 3967 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3967`

### `test_projects_archive`（method）— 源码第 3971 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3971`

### `test_projects_create`（method）— 源码第 3975 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3975`

### `test_projects_delete`（method）— 源码第 3979 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3979`

### `test_projects_get`（method）— 源码第 3983 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3983`

### `test_projects_list`（method）— 源码第 3987 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3987`

### `test_projects_rename`（method）— 源码第 3991 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3991`

### `test_projects_set_root`（method）— 源码第 3995 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3995`

### `test_react_run`（method）— 源码第 3999 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3999`

### `test_role_session_members`（method）— 源码第 4003 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4003`

### `test_role_session_message`（method）— 源码第 4007 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4007`

### `test_role_session_open`（method）— 源码第 4011 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4011`

### `test_runtime_params`（method）— 源码第 4015 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4015`

### `test_sandbox_capability`（method）— 源码第 4019 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4019`

### `test_sandbox_plan`（method）— 源码第 4023 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4023`

### `test_secretary_autoflush`（method）— 源码第 4027 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4027`

### `test_secretary_discard`（method）— 源码第 4031 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4031`

### `test_secretary_flush`（method）— 源码第 4035 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4035`

### `test_secretary_index`（method）— 源码第 4039 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4039`

### `test_secretary_intake`（method）— 源码第 4043 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4043`

### `test_secretary_timers`（method）— 源码第 4047 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4047`

### `test_session_ask`（method）— 源码第 4051 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4051`

### `test_session_destroy`（method）— 源码第 4055 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4055`

### `test_session_draft`（method）— 源码第 4059 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4059`

### `test_session_finished`（method）— 源码第 4063 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4063`

### `test_session_get`（method）— 源码第 4067 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4067`

### `test_session_list`（method）— 源码第 4071 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4071`

### `test_session_machine`（method）— 源码第 4075 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4075`

### `test_session_resume`（method）— 源码第 4079 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4079`

### `test_session_run`（method）— 源码第 4083 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4083`

### `test_session_send`（method）— 源码第 4087 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4087`

### `test_session_spawn`（method）— 源码第 4091 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4091`

### `test_session_state`（method）— 源码第 4095 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4095`

### `test_session_stuck_scan`（method）— 源码第 4099 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4099`

### `test_session_wait`（method）— 源码第 4103 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4103`

### `test_skill_disable`（method）— 源码第 4107 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4107`

### `test_skill_enable`（method）— 源码第 4111 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4111`

### `test_skill_uninstall`（method）— 源码第 4115 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4115`

### `test_skills_list`（method）— 源码第 4119 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4119`

### `test_store_tmp_sweep`（method）— 源码第 4123 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4123`

### `test_ticket_close`（method）— 源码第 4127 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4127`

### `test_ticket_create_audit`（method）— 源码第 4131 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4131`

### `test_ticket_create`（method）— 源码第 4135 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4135`

### `test_ticket_file`（method）— 源码第 4139 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4139`

### `test_ticket_files`（method）— 源码第 4143 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4143`

### `test_ticket_freeze`（method）— 源码第 4147 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4147`

### `test_ticket_get`（method）— 源码第 4151 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4151`

### `test_ticket_list`（method）— 源码第 4155 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4155`

### `test_ticket_message`（method）— 源码第 4159 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4159`

### `test_ticket_note`（method）— 源码第 4163 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4163`

### `test_ticket_role_spawn`（method）— 源码第 4167 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4167`

### `test_ticket_role_task`（method）— 源码第 4171 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4171`

### `test_ticket_roles`（method）— 源码第 4175 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4175`

### `test_ticket_split`（method）— 源码第 4179 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4179`

### `test_ticket_stall_scan`（method）— 源码第 4183 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4183`

### `test_ticket_thread`（method）— 源码第 4187 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4187`

### `test_ticket_unfreeze`（method）— 源码第 4191 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4191`

### `test_timer_create`（method）— 源码第 4195 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4195`

### `test_timer_delete`（method）— 源码第 4199 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4199`

### `test_timer_index`（method）— 源码第 4203 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4203`

### `test_timer_list`（method）— 源码第 4207 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4207`

### `test_timer_tick`（method）— 源码第 4211 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4211`

### `test_timer_toggle`（method）— 源码第 4215 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4215`

### `test_timer_update`（method）— 源码第 4219 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4219`

### `test_todo_context`（method）— 源码第 4223 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4223`

### `test_todo_write`（method）— 源码第 4227 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4227`

### `test_tool_external_run`（method）— 源码第 4231 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4231`

### `test_tools_deps`（method）— 源码第 4235 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4235`

### `test_tools_install`（method）— 源码第 4239 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4239`

### `test_tools_list`（method）— 源码第 4243 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4243`

### `test_trace_get`（method）— 源码第 4247 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4247`

### `test_trace_list`（method）— 源码第 4251 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4251`

### `test_trace_slow`（method）— 源码第 4255 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4255`

### `test_view_arch`（method）— 源码第 4259 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4259`

### `test_view_architecture`（method）— 源码第 4263 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4263`

### `test_view_artifacts`（method）— 源码第 4267 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4267`

### `test_view_click_machine`（method）— 源码第 4271 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4271`

### `test_view_cloud_info`（method）— 源码第 4275 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4275`

### `test_view_cloud`（method）— 源码第 4279 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4279`

### `test_view_code_doc`（method）— 源码第 4283 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4283`

### `test_view_forms`（method）— 源码第 4287 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4287`

### `test_view_knowledge_doc`（method）— 源码第 4291 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4291`

### `test_view_knowledge`（method）— 源码第 4295 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4295`

### `test_view_logs`（method）— 源码第 4299 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4299`

### `test_view_node_chat`（method）— 源码第 4303 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4303`

### `test_view_nodes`（method）— 源码第 4307 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4307`

### `test_view_ops`（method）— 源码第 4311 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4311`

### `test_view_position`（method）— 源码第 4315 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4315`

### `test_view_positions`（method）— 源码第 4319 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4319`

### `test_view_project_detail`（method）— 源码第 4323 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4323`

### `test_view_projects_list`（method）— 源码第 4327 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4327`

### `test_view_secretary_info`（method）— 源码第 4331 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4331`

### `test_view_secretary`（method）— 源码第 4335 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4335`

### `test_view_skill_chat`（method）— 源码第 4339 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4339`

### `test_view_skill_decompose`（method）— 源码第 4343 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4343`

### `test_view_skills`（method）— 源码第 4347 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4347`

### `test_view_spec`（method）— 源码第 4351 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4351`

### `test_view_ticket_thread`（method）— 源码第 4355 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4355`

### `test_view_tickets`（method）— 源码第 4359 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4359`

### `test_view_timer`（method）— 源码第 4363 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4363`

### `test_view_tools`（method）— 源码第 4367 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4367`

### `test_view_trace`（method）— 源码第 4371 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4371`

### `test_view_traces`（method）— 源码第 4375 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4375`

### `test_view_user`（method）— 源码第 4379 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4379`

### `test_views_index`（method）— 源码第 4383 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4383`

### `test_views_list`（method）— 源码第 4387 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4387`

### `test_web_chat_reply`（method）— 源码第 4391 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4391`

### `test_web_page`（method）— 源码第 4395 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4395`
