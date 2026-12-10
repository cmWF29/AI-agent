---
source: ai_new/modules/agent_test/private/test_demand_cases.py
hash: 47dd7fd19a40fc3bb6031a7fc27b42e9e77eea3b3d9ed25e7faea6a39458ff75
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

### `_run`（method）— 源码第 112 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:112`

### `_no_fake_success`（method）— 源码第 125 行
- 职责: 允许因缺少前置对象而结构化拒绝；但不许一边报成功一边什么都没写。
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:125`

### `_run`（method）— 源码第 139 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:139`

### `_run`（method）— 源码第 165 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:165`

### `setUpClass`（method）— 源码第 206 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:206`

### `tearDownClass`（method）— 源码第 211 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:211`

### `_run`（method）— 源码第 215 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:215`

### `_run`（method）— 源码第 242 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:242`

### `test_api_notify`（method）— 源码第 270 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:270`

### `test_api_snapshot`（method）— 源码第 274 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:274`

### `test_archive_gc`（method）— 源码第 278 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:278`

### `test_archive_observability`（method）— 源码第 282 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:282`

### `test_archive_transparent_read`（method）— 源码第 286 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:286`

### `test_artifacts_index`（method）— 源码第 290 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:290`

### `test_artifacts_list`（method）— 源码第 294 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:294`

### `test_artifacts_read`（method）— 源码第 298 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:298`

### `test_artifacts_stats`（method）— 源码第 302 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:302`

### `test_artifacts_write`（method）— 源码第 306 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:306`

### `test_asr_transcribe`（method）— 源码第 310 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:310`

### `test_auth_change_password`（method）— 源码第 314 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:314`

### `test_auth_login`（method）— 源码第 318 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:318`

### `test_auth_logout`（method）— 源码第 322 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:322`

### `test_auth_status`（method）— 源码第 326 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:326`

### `test_channel_list`（method）— 源码第 330 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:330`

### `test_channel_post`（method）— 源码第 334 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:334`

### `test_channel_since`（method）— 源码第 338 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:338`

### `test_channel_tail`（method）— 源码第 342 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:342`

### `test_click_machine`（method）— 源码第 346 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:346`

### `test_cloud_audit_list`（method）— 源码第 350 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:350`

### `test_cloud_configure`（method）— 源码第 354 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:354`

### `test_cloud_connection_test`（method）— 源码第 358 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:358`

### `test_cloud_probe_roundtrip`（method）— 源码第 362 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:362`

### `test_cloud_profile_delete`（method）— 源码第 366 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:366`

### `test_cloud_profile_get`（method）— 源码第 370 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:370`

### `test_cloud_profile_list`（method）— 源码第 374 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:374`

### `test_cloud_profile_save`（method）— 源码第 378 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:378`

### `test_cloud_profile_switch`（method）— 源码第 382 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:382`

### `test_cloud_project_status`（method）— 源码第 386 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:386`

### `test_cloud_provider_list`（method）— 源码第 390 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:390`

### `test_cloud_status`（method）— 源码第 394 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:394`

### `test_cloud_sync_plan`（method）— 源码第 398 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:398`

### `test_cloud_sync_run`（method）— 源码第 402 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:402`

### `test_code_docs_group`（method）— 源码第 406 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:406`

### `test_code_docs_read`（method）— 源码第 410 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:410`

### `test_code_docs`（method）— 源码第 414 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:414`

### `test_console_chrome`（method）— 源码第 418 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:418`

### `test_console_shell`（method）— 源码第 422 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:422`

### `test_decompose_deps`（method）— 源码第 426 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:426`

### `test_decompose_index`（method）— 源码第 430 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:430`

### `test_decompose_inspect`（method）— 源码第 434 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:434`

### `test_decompose_install`（method）— 源码第 438 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:438`

### `test_decompose_register`（method）— 源码第 442 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:442`

### `test_demands_list`（method）— 源码第 446 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:446`

### `test_demands_manifest`（method）— 源码第 450 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:450`

### `test_deploy_topology`（method）— 源码第 454 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:454`

### `test_health_live`（method）— 源码第 458 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:458`

### `test_health_self`（method）— 源码第 462 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:462`

### `test_knowledge_compose`（method）— 源码第 466 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:466`

### `test_knowledge_index`（method）— 源码第 470 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:470`

### `test_knowledge_list`（method）— 源码第 474 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:474`

### `test_knowledge_overview`（method）— 源码第 478 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:478`

### `test_knowledge_read`（method）— 源码第 482 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:482`

### `test_knowledge_remove_project`（method）— 源码第 486 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:486`

### `test_knowledge_search`（method）— 源码第 490 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:490`

### `test_knowledge_write`（method）— 源码第 494 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:494`

### `test_library_check`（method）— 源码第 498 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:498`

### `test_library_design`（method）— 源码第 502 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:502`

### `test_library_get`（method）— 源码第 506 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:506`

### `test_library_list`（method）— 源码第 510 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:510`

### `test_library_prompt_patch`（method）— 源码第 514 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:514`

### `test_library_role_prompt`（method）— 源码第 518 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:518`

### `test_library_summary`（method）— 源码第 522 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:522`

### `test_llm_chat_stream`（method）— 源码第 526 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:526`

### `test_llm_chat`（method）— 源码第 530 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:530`

### `test_logs_index`（method）— 源码第 534 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:534`

### `test_message_wire`（method）— 源码第 538 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:538`

### `test_node_bind`（method）— 源码第 542 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:542`

### `test_node_configure`（method）— 源码第 546 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:546`

### `test_nodes_acquire`（method）— 源码第 550 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:550`

### `test_nodes_backups`（method）— 源码第 554 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:554`

### `test_nodes_entry`（method）— 源码第 558 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:558`

### `test_nodes_fence_check`（method）— 源码第 562 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:562`

### `test_nodes_heartbeat`（method）— 源码第 566 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:566`

### `test_nodes_list`（method）— 源码第 570 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:570`

### `test_nodes_migrations`（method）— 源码第 574 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:574`

### `test_nodes_project_node`（method）— 源码第 578 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:578`

### `test_nodes_push_register`（method）— 源码第 582 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:582`

### `test_nodes_reassign`（method）— 源码第 586 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:586`

### `test_nodes_register`（method）— 源码第 590 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:590`

### `test_nodes_release`（method）— 源码第 594 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:594`

### `test_nodes_renew`（method）— 源码第 598 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:598`

### `test_nodes_role`（method）— 源码第 602 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:602`

### `test_ops_export`（method）— 源码第 606 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:606`

### `test_ops_logs`（method）— 源码第 610 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:610`

### `test_ops_overview`（method）— 源码第 614 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:614`

### `test_ops_record`（method）— 源码第 618 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:618`

### `test_ops_scan`（method）— 源码第 622 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:622`

### `test_position_get`（method）— 源码第 626 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:626`

### `test_position_list`（method）— 源码第 630 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:630`

### `test_position_tools`（method）— 源码第 634 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:634`

### `test_project_override_toggle`（method）— 源码第 638 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:638`

### `test_project_positions`（method）— 源码第 642 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:642`

### `test_project_skills`（method）— 源码第 646 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:646`

### `test_project_tools`（method）— 源码第 650 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:650`

### `test_project_tree`（method）— 源码第 654 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:654`

### `test_project_workspace`（method）— 源码第 658 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:658`

### `test_projects_archive`（method）— 源码第 662 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:662`

### `test_projects_create`（method）— 源码第 666 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:666`

### `test_projects_delete`（method）— 源码第 670 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:670`

### `test_projects_get`（method）— 源码第 674 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:674`

### `test_projects_list`（method）— 源码第 678 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:678`

### `test_projects_rename`（method）— 源码第 682 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:682`

### `test_projects_set_root`（method）— 源码第 686 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:686`

### `test_react_run`（method）— 源码第 690 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:690`

### `test_role_session_members`（method）— 源码第 694 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:694`

### `test_role_session_message`（method）— 源码第 698 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:698`

### `test_role_session_open`（method）— 源码第 702 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:702`

### `test_runtime_params`（method）— 源码第 706 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:706`

### `test_sandbox_capability`（method）— 源码第 710 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:710`

### `test_sandbox_plan`（method）— 源码第 714 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:714`

### `test_secretary_autoflush`（method）— 源码第 718 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:718`

### `test_secretary_discard`（method）— 源码第 722 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:722`

### `test_secretary_flush`（method）— 源码第 726 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:726`

### `test_secretary_index`（method）— 源码第 730 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:730`

### `test_secretary_intake`（method）— 源码第 734 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:734`

### `test_secretary_timers`（method）— 源码第 738 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:738`

### `test_session_ask`（method）— 源码第 742 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:742`

### `test_session_destroy`（method）— 源码第 746 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:746`

### `test_session_draft`（method）— 源码第 750 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:750`

### `test_session_finished`（method）— 源码第 754 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:754`

### `test_session_get`（method）— 源码第 758 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:758`

### `test_session_list`（method）— 源码第 762 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:762`

### `test_session_machine`（method）— 源码第 766 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:766`

### `test_session_resume`（method）— 源码第 770 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:770`

### `test_session_run`（method）— 源码第 774 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:774`

### `test_session_send`（method）— 源码第 778 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:778`

### `test_session_spawn`（method）— 源码第 782 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:782`

### `test_session_state`（method）— 源码第 786 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:786`

### `test_session_stuck_scan`（method）— 源码第 790 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:790`

### `test_session_wait`（method）— 源码第 794 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:794`

### `test_skill_disable`（method）— 源码第 798 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:798`

### `test_skill_enable`（method）— 源码第 802 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:802`

### `test_skill_uninstall`（method）— 源码第 806 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:806`

### `test_skills_list`（method）— 源码第 810 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:810`

### `test_store_tmp_sweep`（method）— 源码第 814 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:814`

### `test_ticket_close`（method）— 源码第 818 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:818`

### `test_ticket_create_audit`（method）— 源码第 822 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:822`

### `test_ticket_create`（method）— 源码第 826 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:826`

### `test_ticket_file`（method）— 源码第 830 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:830`

### `test_ticket_files`（method）— 源码第 834 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:834`

### `test_ticket_freeze`（method）— 源码第 838 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:838`

### `test_ticket_get`（method）— 源码第 842 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:842`

### `test_ticket_list`（method）— 源码第 846 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:846`

### `test_ticket_message`（method）— 源码第 850 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:850`

### `test_ticket_note`（method）— 源码第 854 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:854`

### `test_ticket_role_spawn`（method）— 源码第 858 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:858`

### `test_ticket_role_task`（method）— 源码第 862 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:862`

### `test_ticket_roles`（method）— 源码第 866 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:866`

### `test_ticket_split`（method）— 源码第 870 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:870`

### `test_ticket_stall_scan`（method）— 源码第 874 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:874`

### `test_ticket_thread`（method）— 源码第 878 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:878`

### `test_ticket_unfreeze`（method）— 源码第 882 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:882`

### `test_timer_create`（method）— 源码第 886 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:886`

### `test_timer_delete`（method）— 源码第 890 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:890`

### `test_timer_index`（method）— 源码第 894 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:894`

### `test_timer_list`（method）— 源码第 898 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:898`

### `test_timer_tick`（method）— 源码第 902 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:902`

### `test_timer_toggle`（method）— 源码第 906 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:906`

### `test_timer_update`（method）— 源码第 910 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:910`

### `test_todo_context`（method）— 源码第 914 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:914`

### `test_todo_write`（method）— 源码第 918 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:918`

### `test_tool_external_run`（method）— 源码第 922 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:922`

### `test_tools_deps`（method）— 源码第 926 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:926`

### `test_tools_install`（method）— 源码第 930 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:930`

### `test_tools_list`（method）— 源码第 934 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:934`

### `test_trace_get`（method）— 源码第 938 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:938`

### `test_trace_list`（method）— 源码第 942 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:942`

### `test_trace_slow`（method）— 源码第 946 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:946`

### `test_view_arch`（method）— 源码第 950 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:950`

### `test_view_architecture`（method）— 源码第 954 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:954`

### `test_view_artifacts`（method）— 源码第 958 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:958`

### `test_view_click_machine`（method）— 源码第 962 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:962`

### `test_view_cloud_info`（method）— 源码第 966 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:966`

### `test_view_cloud`（method）— 源码第 970 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:970`

### `test_view_code_doc`（method）— 源码第 974 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:974`

### `test_view_forms`（method）— 源码第 978 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:978`

### `test_view_knowledge_doc`（method）— 源码第 982 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:982`

### `test_view_knowledge`（method）— 源码第 986 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:986`

### `test_view_logs`（method）— 源码第 990 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:990`

### `test_view_node_chat`（method）— 源码第 994 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:994`

### `test_view_nodes`（method）— 源码第 998 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:998`

### `test_view_ops`（method）— 源码第 1002 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1002`

### `test_view_position`（method）— 源码第 1006 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1006`

### `test_view_positions`（method）— 源码第 1010 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1010`

### `test_view_project_detail`（method）— 源码第 1014 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1014`

### `test_view_projects_list`（method）— 源码第 1018 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1018`

### `test_view_secretary_info`（method）— 源码第 1022 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1022`

### `test_view_secretary`（method）— 源码第 1026 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1026`

### `test_view_skill_chat`（method）— 源码第 1030 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1030`

### `test_view_skill_decompose`（method）— 源码第 1034 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1034`

### `test_view_skills`（method）— 源码第 1038 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1038`

### `test_view_spec`（method）— 源码第 1042 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1042`

### `test_view_ticket_thread`（method）— 源码第 1046 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1046`

### `test_view_tickets`（method）— 源码第 1050 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1050`

### `test_view_timer`（method）— 源码第 1054 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1054`

### `test_view_tools`（method）— 源码第 1058 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1058`

### `test_view_trace`（method）— 源码第 1062 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1062`

### `test_view_traces`（method）— 源码第 1066 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1066`

### `test_view_user`（method）— 源码第 1070 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1070`

### `test_views_index`（method）— 源码第 1074 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1074`

### `test_views_list`（method）— 源码第 1078 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1078`

### `test_web_chat_reply`（method）— 源码第 1082 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1082`

### `test_web_page`（method）— 源码第 1086 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1086`

### `test_api_notify`（method）— 源码第 1094 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1094`

### `test_api_snapshot`（method）— 源码第 1098 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1098`

### `test_archive_gc`（method）— 源码第 1102 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1102`

### `test_archive_observability`（method）— 源码第 1106 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1106`

### `test_archive_transparent_read`（method）— 源码第 1110 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1110`

### `test_artifacts_index`（method）— 源码第 1114 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1114`

### `test_artifacts_list`（method）— 源码第 1118 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1118`

### `test_artifacts_read`（method）— 源码第 1122 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1122`

### `test_artifacts_stats`（method）— 源码第 1126 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1126`

### `test_artifacts_write`（method）— 源码第 1130 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1130`

### `test_asr_transcribe`（method）— 源码第 1134 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1134`

### `test_auth_change_password`（method）— 源码第 1138 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1138`

### `test_auth_login`（method）— 源码第 1142 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1142`

### `test_auth_logout`（method）— 源码第 1146 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1146`

### `test_auth_status`（method）— 源码第 1150 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1150`

### `test_channel_list`（method）— 源码第 1154 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1154`

### `test_channel_post`（method）— 源码第 1158 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1158`

### `test_channel_since`（method）— 源码第 1162 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1162`

### `test_channel_tail`（method）— 源码第 1166 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1166`

### `test_click_machine`（method）— 源码第 1170 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1170`

### `test_cloud_audit_list`（method）— 源码第 1174 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1174`

### `test_cloud_configure`（method）— 源码第 1178 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1178`

### `test_cloud_connection_test`（method）— 源码第 1182 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1182`

### `test_cloud_probe_roundtrip`（method）— 源码第 1186 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1186`

### `test_cloud_profile_delete`（method）— 源码第 1190 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1190`

### `test_cloud_profile_get`（method）— 源码第 1194 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1194`

### `test_cloud_profile_list`（method）— 源码第 1198 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1198`

### `test_cloud_profile_save`（method）— 源码第 1202 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1202`

### `test_cloud_profile_switch`（method）— 源码第 1206 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1206`

### `test_cloud_project_status`（method）— 源码第 1210 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1210`

### `test_cloud_provider_list`（method）— 源码第 1214 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1214`

### `test_cloud_status`（method）— 源码第 1218 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1218`

### `test_cloud_sync_plan`（method）— 源码第 1222 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1222`

### `test_cloud_sync_run`（method）— 源码第 1226 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1226`

### `test_code_docs_group`（method）— 源码第 1230 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1230`

### `test_code_docs_read`（method）— 源码第 1234 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1234`

### `test_code_docs`（method）— 源码第 1238 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1238`

### `test_console_chrome`（method）— 源码第 1242 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1242`

### `test_console_shell`（method）— 源码第 1246 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1246`

### `test_decompose_deps`（method）— 源码第 1250 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1250`

### `test_decompose_index`（method）— 源码第 1254 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1254`

### `test_decompose_inspect`（method）— 源码第 1258 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1258`

### `test_decompose_install`（method）— 源码第 1262 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1262`

### `test_decompose_register`（method）— 源码第 1266 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1266`

### `test_demands_list`（method）— 源码第 1270 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1270`

### `test_demands_manifest`（method）— 源码第 1274 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1274`

### `test_deploy_topology`（method）— 源码第 1278 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1278`

### `test_health_live`（method）— 源码第 1282 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1282`

### `test_health_self`（method）— 源码第 1286 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1286`

### `test_knowledge_compose`（method）— 源码第 1290 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1290`

### `test_knowledge_index`（method）— 源码第 1294 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1294`

### `test_knowledge_list`（method）— 源码第 1298 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1298`

### `test_knowledge_overview`（method）— 源码第 1302 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1302`

### `test_knowledge_read`（method）— 源码第 1306 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1306`

### `test_knowledge_remove_project`（method）— 源码第 1310 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1310`

### `test_knowledge_search`（method）— 源码第 1314 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1314`

### `test_knowledge_write`（method）— 源码第 1318 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1318`

### `test_library_check`（method）— 源码第 1322 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1322`

### `test_library_design`（method）— 源码第 1326 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1326`

### `test_library_get`（method）— 源码第 1330 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1330`

### `test_library_list`（method）— 源码第 1334 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1334`

### `test_library_prompt_patch`（method）— 源码第 1338 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1338`

### `test_library_role_prompt`（method）— 源码第 1342 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1342`

### `test_library_summary`（method）— 源码第 1346 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1346`

### `test_llm_chat_stream`（method）— 源码第 1350 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1350`

### `test_llm_chat`（method）— 源码第 1354 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1354`

### `test_logs_index`（method）— 源码第 1358 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1358`

### `test_message_wire`（method）— 源码第 1362 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1362`

### `test_node_bind`（method）— 源码第 1366 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1366`

### `test_node_configure`（method）— 源码第 1370 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1370`

### `test_nodes_acquire`（method）— 源码第 1374 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1374`

### `test_nodes_backups`（method）— 源码第 1378 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1378`

### `test_nodes_entry`（method）— 源码第 1382 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1382`

### `test_nodes_fence_check`（method）— 源码第 1386 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1386`

### `test_nodes_heartbeat`（method）— 源码第 1390 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1390`

### `test_nodes_list`（method）— 源码第 1394 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1394`

### `test_nodes_migrations`（method）— 源码第 1398 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1398`

### `test_nodes_project_node`（method）— 源码第 1402 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1402`

### `test_nodes_push_register`（method）— 源码第 1406 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1406`

### `test_nodes_reassign`（method）— 源码第 1410 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1410`

### `test_nodes_register`（method）— 源码第 1414 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1414`

### `test_nodes_release`（method）— 源码第 1418 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1418`

### `test_nodes_renew`（method）— 源码第 1422 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1422`

### `test_nodes_role`（method）— 源码第 1426 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1426`

### `test_ops_export`（method）— 源码第 1430 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1430`

### `test_ops_logs`（method）— 源码第 1434 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1434`

### `test_ops_overview`（method）— 源码第 1438 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1438`

### `test_ops_record`（method）— 源码第 1442 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1442`

### `test_ops_scan`（method）— 源码第 1446 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1446`

### `test_position_get`（method）— 源码第 1450 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1450`

### `test_position_list`（method）— 源码第 1454 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1454`

### `test_position_tools`（method）— 源码第 1458 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1458`

### `test_project_override_toggle`（method）— 源码第 1462 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1462`

### `test_project_positions`（method）— 源码第 1466 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1466`

### `test_project_skills`（method）— 源码第 1470 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1470`

### `test_project_tools`（method）— 源码第 1474 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1474`

### `test_project_tree`（method）— 源码第 1478 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1478`

### `test_project_workspace`（method）— 源码第 1482 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1482`

### `test_projects_archive`（method）— 源码第 1486 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1486`

### `test_projects_create`（method）— 源码第 1490 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1490`

### `test_projects_delete`（method）— 源码第 1494 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1494`

### `test_projects_get`（method）— 源码第 1498 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1498`

### `test_projects_list`（method）— 源码第 1502 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1502`

### `test_projects_rename`（method）— 源码第 1506 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1506`

### `test_projects_set_root`（method）— 源码第 1510 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1510`

### `test_react_run`（method）— 源码第 1514 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1514`

### `test_role_session_members`（method）— 源码第 1518 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1518`

### `test_role_session_message`（method）— 源码第 1522 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1522`

### `test_role_session_open`（method）— 源码第 1526 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1526`

### `test_runtime_params`（method）— 源码第 1530 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1530`

### `test_sandbox_capability`（method）— 源码第 1534 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1534`

### `test_sandbox_plan`（method）— 源码第 1538 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1538`

### `test_secretary_autoflush`（method）— 源码第 1542 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1542`

### `test_secretary_discard`（method）— 源码第 1546 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1546`

### `test_secretary_flush`（method）— 源码第 1550 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1550`

### `test_secretary_index`（method）— 源码第 1554 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1554`

### `test_secretary_intake`（method）— 源码第 1558 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1558`

### `test_secretary_timers`（method）— 源码第 1562 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1562`

### `test_session_ask`（method）— 源码第 1566 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1566`

### `test_session_destroy`（method）— 源码第 1570 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1570`

### `test_session_draft`（method）— 源码第 1574 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1574`

### `test_session_finished`（method）— 源码第 1578 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1578`

### `test_session_get`（method）— 源码第 1582 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1582`

### `test_session_list`（method）— 源码第 1586 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1586`

### `test_session_machine`（method）— 源码第 1590 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1590`

### `test_session_resume`（method）— 源码第 1594 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1594`

### `test_session_run`（method）— 源码第 1598 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1598`

### `test_session_send`（method）— 源码第 1602 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1602`

### `test_session_spawn`（method）— 源码第 1606 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1606`

### `test_session_state`（method）— 源码第 1610 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1610`

### `test_session_stuck_scan`（method）— 源码第 1614 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1614`

### `test_session_wait`（method）— 源码第 1618 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1618`

### `test_skill_disable`（method）— 源码第 1622 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1622`

### `test_skill_enable`（method）— 源码第 1626 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1626`

### `test_skill_uninstall`（method）— 源码第 1630 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1630`

### `test_skills_list`（method）— 源码第 1634 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1634`

### `test_store_tmp_sweep`（method）— 源码第 1638 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1638`

### `test_ticket_close`（method）— 源码第 1642 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1642`

### `test_ticket_create_audit`（method）— 源码第 1646 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1646`

### `test_ticket_create`（method）— 源码第 1650 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1650`

### `test_ticket_file`（method）— 源码第 1654 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1654`

### `test_ticket_files`（method）— 源码第 1658 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1658`

### `test_ticket_freeze`（method）— 源码第 1662 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1662`

### `test_ticket_get`（method）— 源码第 1666 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1666`

### `test_ticket_list`（method）— 源码第 1670 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1670`

### `test_ticket_message`（method）— 源码第 1674 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1674`

### `test_ticket_note`（method）— 源码第 1678 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1678`

### `test_ticket_role_spawn`（method）— 源码第 1682 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1682`

### `test_ticket_role_task`（method）— 源码第 1686 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1686`

### `test_ticket_roles`（method）— 源码第 1690 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1690`

### `test_ticket_split`（method）— 源码第 1694 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1694`

### `test_ticket_stall_scan`（method）— 源码第 1698 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1698`

### `test_ticket_thread`（method）— 源码第 1702 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1702`

### `test_ticket_unfreeze`（method）— 源码第 1706 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1706`

### `test_timer_create`（method）— 源码第 1710 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1710`

### `test_timer_delete`（method）— 源码第 1714 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1714`

### `test_timer_index`（method）— 源码第 1718 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1718`

### `test_timer_list`（method）— 源码第 1722 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1722`

### `test_timer_tick`（method）— 源码第 1726 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1726`

### `test_timer_toggle`（method）— 源码第 1730 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1730`

### `test_timer_update`（method）— 源码第 1734 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1734`

### `test_todo_context`（method）— 源码第 1738 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1738`

### `test_todo_write`（method）— 源码第 1742 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1742`

### `test_tool_external_run`（method）— 源码第 1746 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1746`

### `test_tools_deps`（method）— 源码第 1750 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1750`

### `test_tools_install`（method）— 源码第 1754 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1754`

### `test_tools_list`（method）— 源码第 1758 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1758`

### `test_trace_get`（method）— 源码第 1762 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1762`

### `test_trace_list`（method）— 源码第 1766 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1766`

### `test_trace_slow`（method）— 源码第 1770 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1770`

### `test_view_arch`（method）— 源码第 1774 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1774`

### `test_view_architecture`（method）— 源码第 1778 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1778`

### `test_view_artifacts`（method）— 源码第 1782 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1782`

### `test_view_click_machine`（method）— 源码第 1786 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1786`

### `test_view_cloud_info`（method）— 源码第 1790 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1790`

### `test_view_cloud`（method）— 源码第 1794 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1794`

### `test_view_code_doc`（method）— 源码第 1798 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1798`

### `test_view_forms`（method）— 源码第 1802 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1802`

### `test_view_knowledge_doc`（method）— 源码第 1806 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1806`

### `test_view_knowledge`（method）— 源码第 1810 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1810`

### `test_view_logs`（method）— 源码第 1814 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1814`

### `test_view_node_chat`（method）— 源码第 1818 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1818`

### `test_view_nodes`（method）— 源码第 1822 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1822`

### `test_view_ops`（method）— 源码第 1826 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1826`

### `test_view_position`（method）— 源码第 1830 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1830`

### `test_view_positions`（method）— 源码第 1834 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1834`

### `test_view_project_detail`（method）— 源码第 1838 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1838`

### `test_view_projects_list`（method）— 源码第 1842 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1842`

### `test_view_secretary_info`（method）— 源码第 1846 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1846`

### `test_view_secretary`（method）— 源码第 1850 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1850`

### `test_view_skill_chat`（method）— 源码第 1854 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1854`

### `test_view_skill_decompose`（method）— 源码第 1858 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1858`

### `test_view_skills`（method）— 源码第 1862 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1862`

### `test_view_spec`（method）— 源码第 1866 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1866`

### `test_view_ticket_thread`（method）— 源码第 1870 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1870`

### `test_view_tickets`（method）— 源码第 1874 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1874`

### `test_view_timer`（method）— 源码第 1878 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1878`

### `test_view_tools`（method）— 源码第 1882 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1882`

### `test_view_trace`（method）— 源码第 1886 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1886`

### `test_view_traces`（method）— 源码第 1890 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1890`

### `test_view_user`（method）— 源码第 1894 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1894`

### `test_views_index`（method）— 源码第 1898 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1898`

### `test_views_list`（method）— 源码第 1902 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1902`

### `test_web_chat_reply`（method）— 源码第 1906 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1906`

### `test_web_page`（method）— 源码第 1910 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1910`

### `test_api_notify`（method）— 源码第 1918 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1918`

### `test_api_snapshot`（method）— 源码第 1922 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1922`

### `test_archive_gc`（method）— 源码第 1926 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1926`

### `test_archive_observability`（method）— 源码第 1930 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1930`

### `test_archive_transparent_read`（method）— 源码第 1934 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1934`

### `test_artifacts_index`（method）— 源码第 1938 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1938`

### `test_artifacts_list`（method）— 源码第 1942 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1942`

### `test_artifacts_read`（method）— 源码第 1946 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1946`

### `test_artifacts_stats`（method）— 源码第 1950 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1950`

### `test_artifacts_write`（method）— 源码第 1954 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1954`

### `test_asr_transcribe`（method）— 源码第 1958 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1958`

### `test_auth_change_password`（method）— 源码第 1962 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1962`

### `test_auth_login`（method）— 源码第 1966 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1966`

### `test_auth_logout`（method）— 源码第 1970 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1970`

### `test_auth_status`（method）— 源码第 1974 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1974`

### `test_channel_list`（method）— 源码第 1978 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1978`

### `test_channel_post`（method）— 源码第 1982 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1982`

### `test_channel_since`（method）— 源码第 1986 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1986`

### `test_channel_tail`（method）— 源码第 1990 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1990`

### `test_click_machine`（method）— 源码第 1994 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1994`

### `test_cloud_audit_list`（method）— 源码第 1998 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:1998`

### `test_cloud_configure`（method）— 源码第 2002 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2002`

### `test_cloud_connection_test`（method）— 源码第 2006 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2006`

### `test_cloud_probe_roundtrip`（method）— 源码第 2010 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2010`

### `test_cloud_profile_delete`（method）— 源码第 2014 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2014`

### `test_cloud_profile_get`（method）— 源码第 2018 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2018`

### `test_cloud_profile_list`（method）— 源码第 2022 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2022`

### `test_cloud_profile_save`（method）— 源码第 2026 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2026`

### `test_cloud_profile_switch`（method）— 源码第 2030 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2030`

### `test_cloud_project_status`（method）— 源码第 2034 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2034`

### `test_cloud_provider_list`（method）— 源码第 2038 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2038`

### `test_cloud_status`（method）— 源码第 2042 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2042`

### `test_cloud_sync_plan`（method）— 源码第 2046 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2046`

### `test_cloud_sync_run`（method）— 源码第 2050 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2050`

### `test_code_docs_group`（method）— 源码第 2054 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2054`

### `test_code_docs_read`（method）— 源码第 2058 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2058`

### `test_code_docs`（method）— 源码第 2062 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2062`

### `test_console_chrome`（method）— 源码第 2066 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2066`

### `test_console_shell`（method）— 源码第 2070 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2070`

### `test_decompose_deps`（method）— 源码第 2074 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2074`

### `test_decompose_index`（method）— 源码第 2078 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2078`

### `test_decompose_inspect`（method）— 源码第 2082 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2082`

### `test_decompose_install`（method）— 源码第 2086 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2086`

### `test_decompose_register`（method）— 源码第 2090 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2090`

### `test_demands_list`（method）— 源码第 2094 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2094`

### `test_demands_manifest`（method）— 源码第 2098 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2098`

### `test_deploy_topology`（method）— 源码第 2102 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2102`

### `test_health_live`（method）— 源码第 2106 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2106`

### `test_health_self`（method）— 源码第 2110 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2110`

### `test_knowledge_compose`（method）— 源码第 2114 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2114`

### `test_knowledge_index`（method）— 源码第 2118 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2118`

### `test_knowledge_list`（method）— 源码第 2122 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2122`

### `test_knowledge_overview`（method）— 源码第 2126 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2126`

### `test_knowledge_read`（method）— 源码第 2130 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2130`

### `test_knowledge_remove_project`（method）— 源码第 2134 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2134`

### `test_knowledge_search`（method）— 源码第 2138 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2138`

### `test_knowledge_write`（method）— 源码第 2142 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2142`

### `test_library_check`（method）— 源码第 2146 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2146`

### `test_library_design`（method）— 源码第 2150 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2150`

### `test_library_get`（method）— 源码第 2154 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2154`

### `test_library_list`（method）— 源码第 2158 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2158`

### `test_library_prompt_patch`（method）— 源码第 2162 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2162`

### `test_library_role_prompt`（method）— 源码第 2166 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2166`

### `test_library_summary`（method）— 源码第 2170 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2170`

### `test_llm_chat_stream`（method）— 源码第 2174 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2174`

### `test_llm_chat`（method）— 源码第 2178 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2178`

### `test_logs_index`（method）— 源码第 2182 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2182`

### `test_message_wire`（method）— 源码第 2186 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2186`

### `test_node_bind`（method）— 源码第 2190 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2190`

### `test_node_configure`（method）— 源码第 2194 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2194`

### `test_nodes_acquire`（method）— 源码第 2198 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2198`

### `test_nodes_backups`（method）— 源码第 2202 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2202`

### `test_nodes_entry`（method）— 源码第 2206 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2206`

### `test_nodes_fence_check`（method）— 源码第 2210 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2210`

### `test_nodes_heartbeat`（method）— 源码第 2214 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2214`

### `test_nodes_list`（method）— 源码第 2218 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2218`

### `test_nodes_migrations`（method）— 源码第 2222 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2222`

### `test_nodes_project_node`（method）— 源码第 2226 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2226`

### `test_nodes_push_register`（method）— 源码第 2230 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2230`

### `test_nodes_reassign`（method）— 源码第 2234 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2234`

### `test_nodes_register`（method）— 源码第 2238 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2238`

### `test_nodes_release`（method）— 源码第 2242 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2242`

### `test_nodes_renew`（method）— 源码第 2246 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2246`

### `test_nodes_role`（method）— 源码第 2250 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2250`

### `test_ops_export`（method）— 源码第 2254 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2254`

### `test_ops_logs`（method）— 源码第 2258 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2258`

### `test_ops_overview`（method）— 源码第 2262 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2262`

### `test_ops_record`（method）— 源码第 2266 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2266`

### `test_ops_scan`（method）— 源码第 2270 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2270`

### `test_position_get`（method）— 源码第 2274 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2274`

### `test_position_list`（method）— 源码第 2278 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2278`

### `test_position_tools`（method）— 源码第 2282 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2282`

### `test_project_override_toggle`（method）— 源码第 2286 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2286`

### `test_project_positions`（method）— 源码第 2290 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2290`

### `test_project_skills`（method）— 源码第 2294 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2294`

### `test_project_tools`（method）— 源码第 2298 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2298`

### `test_project_tree`（method）— 源码第 2302 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2302`

### `test_project_workspace`（method）— 源码第 2306 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2306`

### `test_projects_archive`（method）— 源码第 2310 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2310`

### `test_projects_create`（method）— 源码第 2314 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2314`

### `test_projects_delete`（method）— 源码第 2318 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2318`

### `test_projects_get`（method）— 源码第 2322 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2322`

### `test_projects_list`（method）— 源码第 2326 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2326`

### `test_projects_rename`（method）— 源码第 2330 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2330`

### `test_projects_set_root`（method）— 源码第 2334 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2334`

### `test_react_run`（method）— 源码第 2338 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2338`

### `test_role_session_members`（method）— 源码第 2342 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2342`

### `test_role_session_message`（method）— 源码第 2346 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2346`

### `test_role_session_open`（method）— 源码第 2350 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2350`

### `test_runtime_params`（method）— 源码第 2354 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2354`

### `test_sandbox_capability`（method）— 源码第 2358 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2358`

### `test_sandbox_plan`（method）— 源码第 2362 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2362`

### `test_secretary_autoflush`（method）— 源码第 2366 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2366`

### `test_secretary_discard`（method）— 源码第 2370 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2370`

### `test_secretary_flush`（method）— 源码第 2374 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2374`

### `test_secretary_index`（method）— 源码第 2378 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2378`

### `test_secretary_intake`（method）— 源码第 2382 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2382`

### `test_secretary_timers`（method）— 源码第 2386 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2386`

### `test_session_ask`（method）— 源码第 2390 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2390`

### `test_session_destroy`（method）— 源码第 2394 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2394`

### `test_session_draft`（method）— 源码第 2398 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2398`

### `test_session_finished`（method）— 源码第 2402 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2402`

### `test_session_get`（method）— 源码第 2406 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2406`

### `test_session_list`（method）— 源码第 2410 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2410`

### `test_session_machine`（method）— 源码第 2414 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2414`

### `test_session_resume`（method）— 源码第 2418 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2418`

### `test_session_run`（method）— 源码第 2422 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2422`

### `test_session_send`（method）— 源码第 2426 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2426`

### `test_session_spawn`（method）— 源码第 2430 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2430`

### `test_session_state`（method）— 源码第 2434 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2434`

### `test_session_stuck_scan`（method）— 源码第 2438 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2438`

### `test_session_wait`（method）— 源码第 2442 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2442`

### `test_skill_disable`（method）— 源码第 2446 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2446`

### `test_skill_enable`（method）— 源码第 2450 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2450`

### `test_skill_uninstall`（method）— 源码第 2454 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2454`

### `test_skills_list`（method）— 源码第 2458 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2458`

### `test_store_tmp_sweep`（method）— 源码第 2462 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2462`

### `test_ticket_close`（method）— 源码第 2466 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2466`

### `test_ticket_create_audit`（method）— 源码第 2470 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2470`

### `test_ticket_create`（method）— 源码第 2474 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2474`

### `test_ticket_file`（method）— 源码第 2478 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2478`

### `test_ticket_files`（method）— 源码第 2482 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2482`

### `test_ticket_freeze`（method）— 源码第 2486 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2486`

### `test_ticket_get`（method）— 源码第 2490 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2490`

### `test_ticket_list`（method）— 源码第 2494 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2494`

### `test_ticket_message`（method）— 源码第 2498 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2498`

### `test_ticket_note`（method）— 源码第 2502 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2502`

### `test_ticket_role_spawn`（method）— 源码第 2506 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2506`

### `test_ticket_role_task`（method）— 源码第 2510 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2510`

### `test_ticket_roles`（method）— 源码第 2514 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2514`

### `test_ticket_split`（method）— 源码第 2518 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2518`

### `test_ticket_stall_scan`（method）— 源码第 2522 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2522`

### `test_ticket_thread`（method）— 源码第 2526 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2526`

### `test_ticket_unfreeze`（method）— 源码第 2530 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2530`

### `test_timer_create`（method）— 源码第 2534 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2534`

### `test_timer_delete`（method）— 源码第 2538 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2538`

### `test_timer_index`（method）— 源码第 2542 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2542`

### `test_timer_list`（method）— 源码第 2546 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2546`

### `test_timer_tick`（method）— 源码第 2550 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2550`

### `test_timer_toggle`（method）— 源码第 2554 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2554`

### `test_timer_update`（method）— 源码第 2558 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2558`

### `test_todo_context`（method）— 源码第 2562 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2562`

### `test_todo_write`（method）— 源码第 2566 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2566`

### `test_tool_external_run`（method）— 源码第 2570 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2570`

### `test_tools_deps`（method）— 源码第 2574 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2574`

### `test_tools_install`（method）— 源码第 2578 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2578`

### `test_tools_list`（method）— 源码第 2582 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2582`

### `test_trace_get`（method）— 源码第 2586 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2586`

### `test_trace_list`（method）— 源码第 2590 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2590`

### `test_trace_slow`（method）— 源码第 2594 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2594`

### `test_view_arch`（method）— 源码第 2598 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2598`

### `test_view_architecture`（method）— 源码第 2602 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2602`

### `test_view_artifacts`（method）— 源码第 2606 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2606`

### `test_view_click_machine`（method）— 源码第 2610 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2610`

### `test_view_cloud_info`（method）— 源码第 2614 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2614`

### `test_view_cloud`（method）— 源码第 2618 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2618`

### `test_view_code_doc`（method）— 源码第 2622 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2622`

### `test_view_forms`（method）— 源码第 2626 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2626`

### `test_view_knowledge_doc`（method）— 源码第 2630 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2630`

### `test_view_knowledge`（method）— 源码第 2634 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2634`

### `test_view_logs`（method）— 源码第 2638 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2638`

### `test_view_node_chat`（method）— 源码第 2642 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2642`

### `test_view_nodes`（method）— 源码第 2646 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2646`

### `test_view_ops`（method）— 源码第 2650 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2650`

### `test_view_position`（method）— 源码第 2654 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2654`

### `test_view_positions`（method）— 源码第 2658 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2658`

### `test_view_project_detail`（method）— 源码第 2662 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2662`

### `test_view_projects_list`（method）— 源码第 2666 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2666`

### `test_view_secretary_info`（method）— 源码第 2670 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2670`

### `test_view_secretary`（method）— 源码第 2674 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2674`

### `test_view_skill_chat`（method）— 源码第 2678 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2678`

### `test_view_skill_decompose`（method）— 源码第 2682 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2682`

### `test_view_skills`（method）— 源码第 2686 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2686`

### `test_view_spec`（method）— 源码第 2690 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2690`

### `test_view_ticket_thread`（method）— 源码第 2694 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2694`

### `test_view_tickets`（method）— 源码第 2698 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2698`

### `test_view_timer`（method）— 源码第 2702 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2702`

### `test_view_tools`（method）— 源码第 2706 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2706`

### `test_view_trace`（method）— 源码第 2710 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2710`

### `test_view_traces`（method）— 源码第 2714 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2714`

### `test_view_user`（method）— 源码第 2718 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2718`

### `test_views_index`（method）— 源码第 2722 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2722`

### `test_views_list`（method）— 源码第 2726 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2726`

### `test_web_chat_reply`（method）— 源码第 2730 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2730`

### `test_web_page`（method）— 源码第 2734 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2734`

### `test_api_notify`（method）— 源码第 2742 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2742`

### `test_api_snapshot`（method）— 源码第 2746 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2746`

### `test_archive_gc`（method）— 源码第 2750 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2750`

### `test_archive_observability`（method）— 源码第 2754 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2754`

### `test_archive_transparent_read`（method）— 源码第 2758 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2758`

### `test_artifacts_index`（method）— 源码第 2762 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2762`

### `test_artifacts_list`（method）— 源码第 2766 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2766`

### `test_artifacts_read`（method）— 源码第 2770 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2770`

### `test_artifacts_stats`（method）— 源码第 2774 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2774`

### `test_artifacts_write`（method）— 源码第 2778 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2778`

### `test_asr_transcribe`（method）— 源码第 2782 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2782`

### `test_auth_change_password`（method）— 源码第 2786 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2786`

### `test_auth_login`（method）— 源码第 2790 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2790`

### `test_auth_logout`（method）— 源码第 2794 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2794`

### `test_auth_status`（method）— 源码第 2798 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2798`

### `test_channel_list`（method）— 源码第 2802 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2802`

### `test_channel_post`（method）— 源码第 2806 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2806`

### `test_channel_since`（method）— 源码第 2810 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2810`

### `test_channel_tail`（method）— 源码第 2814 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2814`

### `test_click_machine`（method）— 源码第 2818 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2818`

### `test_cloud_audit_list`（method）— 源码第 2822 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2822`

### `test_cloud_configure`（method）— 源码第 2826 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2826`

### `test_cloud_connection_test`（method）— 源码第 2830 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2830`

### `test_cloud_probe_roundtrip`（method）— 源码第 2834 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2834`

### `test_cloud_profile_delete`（method）— 源码第 2838 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2838`

### `test_cloud_profile_get`（method）— 源码第 2842 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2842`

### `test_cloud_profile_list`（method）— 源码第 2846 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2846`

### `test_cloud_profile_save`（method）— 源码第 2850 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2850`

### `test_cloud_profile_switch`（method）— 源码第 2854 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2854`

### `test_cloud_project_status`（method）— 源码第 2858 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2858`

### `test_cloud_provider_list`（method）— 源码第 2862 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2862`

### `test_cloud_status`（method）— 源码第 2866 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2866`

### `test_cloud_sync_plan`（method）— 源码第 2870 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2870`

### `test_cloud_sync_run`（method）— 源码第 2874 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2874`

### `test_code_docs_group`（method）— 源码第 2878 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2878`

### `test_code_docs_read`（method）— 源码第 2882 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2882`

### `test_code_docs`（method）— 源码第 2886 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2886`

### `test_console_chrome`（method）— 源码第 2890 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2890`

### `test_console_shell`（method）— 源码第 2894 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2894`

### `test_decompose_deps`（method）— 源码第 2898 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2898`

### `test_decompose_index`（method）— 源码第 2902 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2902`

### `test_decompose_inspect`（method）— 源码第 2906 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2906`

### `test_decompose_install`（method）— 源码第 2910 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2910`

### `test_decompose_register`（method）— 源码第 2914 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2914`

### `test_demands_list`（method）— 源码第 2918 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2918`

### `test_demands_manifest`（method）— 源码第 2922 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2922`

### `test_deploy_topology`（method）— 源码第 2926 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2926`

### `test_health_live`（method）— 源码第 2930 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2930`

### `test_health_self`（method）— 源码第 2934 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2934`

### `test_knowledge_compose`（method）— 源码第 2938 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2938`

### `test_knowledge_index`（method）— 源码第 2942 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2942`

### `test_knowledge_list`（method）— 源码第 2946 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2946`

### `test_knowledge_overview`（method）— 源码第 2950 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2950`

### `test_knowledge_read`（method）— 源码第 2954 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2954`

### `test_knowledge_remove_project`（method）— 源码第 2958 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2958`

### `test_knowledge_search`（method）— 源码第 2962 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2962`

### `test_knowledge_write`（method）— 源码第 2966 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2966`

### `test_library_check`（method）— 源码第 2970 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2970`

### `test_library_design`（method）— 源码第 2974 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2974`

### `test_library_get`（method）— 源码第 2978 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2978`

### `test_library_list`（method）— 源码第 2982 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2982`

### `test_library_prompt_patch`（method）— 源码第 2986 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2986`

### `test_library_role_prompt`（method）— 源码第 2990 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2990`

### `test_library_summary`（method）— 源码第 2994 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2994`

### `test_llm_chat_stream`（method）— 源码第 2998 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:2998`

### `test_llm_chat`（method）— 源码第 3002 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3002`

### `test_logs_index`（method）— 源码第 3006 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3006`

### `test_message_wire`（method）— 源码第 3010 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3010`

### `test_node_bind`（method）— 源码第 3014 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3014`

### `test_node_configure`（method）— 源码第 3018 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3018`

### `test_nodes_acquire`（method）— 源码第 3022 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3022`

### `test_nodes_backups`（method）— 源码第 3026 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3026`

### `test_nodes_entry`（method）— 源码第 3030 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3030`

### `test_nodes_fence_check`（method）— 源码第 3034 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3034`

### `test_nodes_heartbeat`（method）— 源码第 3038 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3038`

### `test_nodes_list`（method）— 源码第 3042 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3042`

### `test_nodes_migrations`（method）— 源码第 3046 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3046`

### `test_nodes_project_node`（method）— 源码第 3050 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3050`

### `test_nodes_push_register`（method）— 源码第 3054 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3054`

### `test_nodes_reassign`（method）— 源码第 3058 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3058`

### `test_nodes_register`（method）— 源码第 3062 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3062`

### `test_nodes_release`（method）— 源码第 3066 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3066`

### `test_nodes_renew`（method）— 源码第 3070 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3070`

### `test_nodes_role`（method）— 源码第 3074 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3074`

### `test_ops_export`（method）— 源码第 3078 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3078`

### `test_ops_logs`（method）— 源码第 3082 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3082`

### `test_ops_overview`（method）— 源码第 3086 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3086`

### `test_ops_record`（method）— 源码第 3090 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3090`

### `test_ops_scan`（method）— 源码第 3094 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3094`

### `test_position_get`（method）— 源码第 3098 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3098`

### `test_position_list`（method）— 源码第 3102 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3102`

### `test_position_tools`（method）— 源码第 3106 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3106`

### `test_project_override_toggle`（method）— 源码第 3110 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3110`

### `test_project_positions`（method）— 源码第 3114 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3114`

### `test_project_skills`（method）— 源码第 3118 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3118`

### `test_project_tools`（method）— 源码第 3122 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3122`

### `test_project_tree`（method）— 源码第 3126 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3126`

### `test_project_workspace`（method）— 源码第 3130 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3130`

### `test_projects_archive`（method）— 源码第 3134 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3134`

### `test_projects_create`（method）— 源码第 3138 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3138`

### `test_projects_delete`（method）— 源码第 3142 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3142`

### `test_projects_get`（method）— 源码第 3146 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3146`

### `test_projects_list`（method）— 源码第 3150 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3150`

### `test_projects_rename`（method）— 源码第 3154 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3154`

### `test_projects_set_root`（method）— 源码第 3158 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3158`

### `test_react_run`（method）— 源码第 3162 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3162`

### `test_role_session_members`（method）— 源码第 3166 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3166`

### `test_role_session_message`（method）— 源码第 3170 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3170`

### `test_role_session_open`（method）— 源码第 3174 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3174`

### `test_runtime_params`（method）— 源码第 3178 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3178`

### `test_sandbox_capability`（method）— 源码第 3182 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3182`

### `test_sandbox_plan`（method）— 源码第 3186 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3186`

### `test_secretary_autoflush`（method）— 源码第 3190 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3190`

### `test_secretary_discard`（method）— 源码第 3194 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3194`

### `test_secretary_flush`（method）— 源码第 3198 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3198`

### `test_secretary_index`（method）— 源码第 3202 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3202`

### `test_secretary_intake`（method）— 源码第 3206 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3206`

### `test_secretary_timers`（method）— 源码第 3210 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3210`

### `test_session_ask`（method）— 源码第 3214 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3214`

### `test_session_destroy`（method）— 源码第 3218 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3218`

### `test_session_draft`（method）— 源码第 3222 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3222`

### `test_session_finished`（method）— 源码第 3226 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3226`

### `test_session_get`（method）— 源码第 3230 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3230`

### `test_session_list`（method）— 源码第 3234 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3234`

### `test_session_machine`（method）— 源码第 3238 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3238`

### `test_session_resume`（method）— 源码第 3242 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3242`

### `test_session_run`（method）— 源码第 3246 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3246`

### `test_session_send`（method）— 源码第 3250 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3250`

### `test_session_spawn`（method）— 源码第 3254 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3254`

### `test_session_state`（method）— 源码第 3258 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3258`

### `test_session_stuck_scan`（method）— 源码第 3262 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3262`

### `test_session_wait`（method）— 源码第 3266 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3266`

### `test_skill_disable`（method）— 源码第 3270 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3270`

### `test_skill_enable`（method）— 源码第 3274 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3274`

### `test_skill_uninstall`（method）— 源码第 3278 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3278`

### `test_skills_list`（method）— 源码第 3282 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3282`

### `test_store_tmp_sweep`（method）— 源码第 3286 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3286`

### `test_ticket_close`（method）— 源码第 3290 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3290`

### `test_ticket_create_audit`（method）— 源码第 3294 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3294`

### `test_ticket_create`（method）— 源码第 3298 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3298`

### `test_ticket_file`（method）— 源码第 3302 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3302`

### `test_ticket_files`（method）— 源码第 3306 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3306`

### `test_ticket_freeze`（method）— 源码第 3310 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3310`

### `test_ticket_get`（method）— 源码第 3314 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3314`

### `test_ticket_list`（method）— 源码第 3318 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3318`

### `test_ticket_message`（method）— 源码第 3322 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3322`

### `test_ticket_note`（method）— 源码第 3326 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3326`

### `test_ticket_role_spawn`（method）— 源码第 3330 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3330`

### `test_ticket_role_task`（method）— 源码第 3334 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3334`

### `test_ticket_roles`（method）— 源码第 3338 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3338`

### `test_ticket_split`（method）— 源码第 3342 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3342`

### `test_ticket_stall_scan`（method）— 源码第 3346 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3346`

### `test_ticket_thread`（method）— 源码第 3350 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3350`

### `test_ticket_unfreeze`（method）— 源码第 3354 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3354`

### `test_timer_create`（method）— 源码第 3358 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3358`

### `test_timer_delete`（method）— 源码第 3362 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3362`

### `test_timer_index`（method）— 源码第 3366 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3366`

### `test_timer_list`（method）— 源码第 3370 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3370`

### `test_timer_tick`（method）— 源码第 3374 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3374`

### `test_timer_toggle`（method）— 源码第 3378 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3378`

### `test_timer_update`（method）— 源码第 3382 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3382`

### `test_todo_context`（method）— 源码第 3386 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3386`

### `test_todo_write`（method）— 源码第 3390 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3390`

### `test_tool_external_run`（method）— 源码第 3394 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3394`

### `test_tools_deps`（method）— 源码第 3398 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3398`

### `test_tools_install`（method）— 源码第 3402 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3402`

### `test_tools_list`（method）— 源码第 3406 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3406`

### `test_trace_get`（method）— 源码第 3410 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3410`

### `test_trace_list`（method）— 源码第 3414 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3414`

### `test_trace_slow`（method）— 源码第 3418 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3418`

### `test_view_arch`（method）— 源码第 3422 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3422`

### `test_view_architecture`（method）— 源码第 3426 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3426`

### `test_view_artifacts`（method）— 源码第 3430 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3430`

### `test_view_click_machine`（method）— 源码第 3434 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3434`

### `test_view_cloud_info`（method）— 源码第 3438 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3438`

### `test_view_cloud`（method）— 源码第 3442 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3442`

### `test_view_code_doc`（method）— 源码第 3446 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3446`

### `test_view_forms`（method）— 源码第 3450 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3450`

### `test_view_knowledge_doc`（method）— 源码第 3454 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3454`

### `test_view_knowledge`（method）— 源码第 3458 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3458`

### `test_view_logs`（method）— 源码第 3462 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3462`

### `test_view_node_chat`（method）— 源码第 3466 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3466`

### `test_view_nodes`（method）— 源码第 3470 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3470`

### `test_view_ops`（method）— 源码第 3474 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3474`

### `test_view_position`（method）— 源码第 3478 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3478`

### `test_view_positions`（method）— 源码第 3482 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3482`

### `test_view_project_detail`（method）— 源码第 3486 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3486`

### `test_view_projects_list`（method）— 源码第 3490 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3490`

### `test_view_secretary_info`（method）— 源码第 3494 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3494`

### `test_view_secretary`（method）— 源码第 3498 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3498`

### `test_view_skill_chat`（method）— 源码第 3502 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3502`

### `test_view_skill_decompose`（method）— 源码第 3506 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3506`

### `test_view_skills`（method）— 源码第 3510 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3510`

### `test_view_spec`（method）— 源码第 3514 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3514`

### `test_view_ticket_thread`（method）— 源码第 3518 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3518`

### `test_view_tickets`（method）— 源码第 3522 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3522`

### `test_view_timer`（method）— 源码第 3526 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3526`

### `test_view_tools`（method）— 源码第 3530 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3530`

### `test_view_trace`（method）— 源码第 3534 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3534`

### `test_view_traces`（method）— 源码第 3538 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3538`

### `test_view_user`（method）— 源码第 3542 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3542`

### `test_views_index`（method）— 源码第 3546 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3546`

### `test_views_list`（method）— 源码第 3550 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3550`

### `test_web_chat_reply`（method）— 源码第 3554 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3554`

### `test_web_page`（method）— 源码第 3558 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3558`

### `test_api_notify`（method）— 源码第 3566 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3566`

### `test_api_snapshot`（method）— 源码第 3570 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3570`

### `test_archive_gc`（method）— 源码第 3574 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3574`

### `test_archive_observability`（method）— 源码第 3578 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3578`

### `test_archive_transparent_read`（method）— 源码第 3582 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3582`

### `test_artifacts_index`（method）— 源码第 3586 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3586`

### `test_artifacts_list`（method）— 源码第 3590 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3590`

### `test_artifacts_read`（method）— 源码第 3594 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3594`

### `test_artifacts_stats`（method）— 源码第 3598 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3598`

### `test_artifacts_write`（method）— 源码第 3602 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3602`

### `test_asr_transcribe`（method）— 源码第 3606 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3606`

### `test_auth_change_password`（method）— 源码第 3610 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3610`

### `test_auth_login`（method）— 源码第 3614 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3614`

### `test_auth_logout`（method）— 源码第 3618 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3618`

### `test_auth_status`（method）— 源码第 3622 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3622`

### `test_channel_list`（method）— 源码第 3626 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3626`

### `test_channel_post`（method）— 源码第 3630 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3630`

### `test_channel_since`（method）— 源码第 3634 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3634`

### `test_channel_tail`（method）— 源码第 3638 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3638`

### `test_click_machine`（method）— 源码第 3642 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3642`

### `test_cloud_audit_list`（method）— 源码第 3646 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3646`

### `test_cloud_configure`（method）— 源码第 3650 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3650`

### `test_cloud_connection_test`（method）— 源码第 3654 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3654`

### `test_cloud_probe_roundtrip`（method）— 源码第 3658 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3658`

### `test_cloud_profile_delete`（method）— 源码第 3662 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3662`

### `test_cloud_profile_get`（method）— 源码第 3666 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3666`

### `test_cloud_profile_list`（method）— 源码第 3670 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3670`

### `test_cloud_profile_save`（method）— 源码第 3674 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3674`

### `test_cloud_profile_switch`（method）— 源码第 3678 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3678`

### `test_cloud_project_status`（method）— 源码第 3682 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3682`

### `test_cloud_provider_list`（method）— 源码第 3686 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3686`

### `test_cloud_status`（method）— 源码第 3690 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3690`

### `test_cloud_sync_plan`（method）— 源码第 3694 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3694`

### `test_cloud_sync_run`（method）— 源码第 3698 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3698`

### `test_code_docs_group`（method）— 源码第 3702 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3702`

### `test_code_docs_read`（method）— 源码第 3706 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3706`

### `test_code_docs`（method）— 源码第 3710 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3710`

### `test_console_chrome`（method）— 源码第 3714 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3714`

### `test_console_shell`（method）— 源码第 3718 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3718`

### `test_decompose_deps`（method）— 源码第 3722 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3722`

### `test_decompose_index`（method）— 源码第 3726 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3726`

### `test_decompose_inspect`（method）— 源码第 3730 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3730`

### `test_decompose_install`（method）— 源码第 3734 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3734`

### `test_decompose_register`（method）— 源码第 3738 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3738`

### `test_demands_list`（method）— 源码第 3742 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3742`

### `test_demands_manifest`（method）— 源码第 3746 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3746`

### `test_deploy_topology`（method）— 源码第 3750 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3750`

### `test_health_live`（method）— 源码第 3754 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3754`

### `test_health_self`（method）— 源码第 3758 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3758`

### `test_knowledge_compose`（method）— 源码第 3762 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3762`

### `test_knowledge_index`（method）— 源码第 3766 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3766`

### `test_knowledge_list`（method）— 源码第 3770 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3770`

### `test_knowledge_overview`（method）— 源码第 3774 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3774`

### `test_knowledge_read`（method）— 源码第 3778 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3778`

### `test_knowledge_remove_project`（method）— 源码第 3782 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3782`

### `test_knowledge_search`（method）— 源码第 3786 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3786`

### `test_knowledge_write`（method）— 源码第 3790 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3790`

### `test_library_check`（method）— 源码第 3794 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3794`

### `test_library_design`（method）— 源码第 3798 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3798`

### `test_library_get`（method）— 源码第 3802 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3802`

### `test_library_list`（method）— 源码第 3806 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3806`

### `test_library_prompt_patch`（method）— 源码第 3810 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3810`

### `test_library_role_prompt`（method）— 源码第 3814 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3814`

### `test_library_summary`（method）— 源码第 3818 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3818`

### `test_llm_chat_stream`（method）— 源码第 3822 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3822`

### `test_llm_chat`（method）— 源码第 3826 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3826`

### `test_logs_index`（method）— 源码第 3830 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3830`

### `test_message_wire`（method）— 源码第 3834 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3834`

### `test_node_bind`（method）— 源码第 3838 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3838`

### `test_node_configure`（method）— 源码第 3842 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3842`

### `test_nodes_acquire`（method）— 源码第 3846 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3846`

### `test_nodes_backups`（method）— 源码第 3850 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3850`

### `test_nodes_entry`（method）— 源码第 3854 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3854`

### `test_nodes_fence_check`（method）— 源码第 3858 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3858`

### `test_nodes_heartbeat`（method）— 源码第 3862 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3862`

### `test_nodes_list`（method）— 源码第 3866 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3866`

### `test_nodes_migrations`（method）— 源码第 3870 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3870`

### `test_nodes_project_node`（method）— 源码第 3874 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3874`

### `test_nodes_push_register`（method）— 源码第 3878 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3878`

### `test_nodes_reassign`（method）— 源码第 3882 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3882`

### `test_nodes_register`（method）— 源码第 3886 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3886`

### `test_nodes_release`（method）— 源码第 3890 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3890`

### `test_nodes_renew`（method）— 源码第 3894 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3894`

### `test_nodes_role`（method）— 源码第 3898 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3898`

### `test_ops_export`（method）— 源码第 3902 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3902`

### `test_ops_logs`（method）— 源码第 3906 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3906`

### `test_ops_overview`（method）— 源码第 3910 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3910`

### `test_ops_record`（method）— 源码第 3914 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3914`

### `test_ops_scan`（method）— 源码第 3918 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3918`

### `test_position_get`（method）— 源码第 3922 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3922`

### `test_position_list`（method）— 源码第 3926 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3926`

### `test_position_tools`（method）— 源码第 3930 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3930`

### `test_project_override_toggle`（method）— 源码第 3934 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3934`

### `test_project_positions`（method）— 源码第 3938 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3938`

### `test_project_skills`（method）— 源码第 3942 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3942`

### `test_project_tools`（method）— 源码第 3946 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3946`

### `test_project_tree`（method）— 源码第 3950 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3950`

### `test_project_workspace`（method）— 源码第 3954 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3954`

### `test_projects_archive`（method）— 源码第 3958 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3958`

### `test_projects_create`（method）— 源码第 3962 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3962`

### `test_projects_delete`（method）— 源码第 3966 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3966`

### `test_projects_get`（method）— 源码第 3970 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3970`

### `test_projects_list`（method）— 源码第 3974 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3974`

### `test_projects_rename`（method）— 源码第 3978 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3978`

### `test_projects_set_root`（method）— 源码第 3982 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3982`

### `test_react_run`（method）— 源码第 3986 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3986`

### `test_role_session_members`（method）— 源码第 3990 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3990`

### `test_role_session_message`（method）— 源码第 3994 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3994`

### `test_role_session_open`（method）— 源码第 3998 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:3998`

### `test_runtime_params`（method）— 源码第 4002 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4002`

### `test_sandbox_capability`（method）— 源码第 4006 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4006`

### `test_sandbox_plan`（method）— 源码第 4010 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4010`

### `test_secretary_autoflush`（method）— 源码第 4014 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4014`

### `test_secretary_discard`（method）— 源码第 4018 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4018`

### `test_secretary_flush`（method）— 源码第 4022 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4022`

### `test_secretary_index`（method）— 源码第 4026 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4026`

### `test_secretary_intake`（method）— 源码第 4030 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4030`

### `test_secretary_timers`（method）— 源码第 4034 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4034`

### `test_session_ask`（method）— 源码第 4038 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4038`

### `test_session_destroy`（method）— 源码第 4042 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4042`

### `test_session_draft`（method）— 源码第 4046 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4046`

### `test_session_finished`（method）— 源码第 4050 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4050`

### `test_session_get`（method）— 源码第 4054 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4054`

### `test_session_list`（method）— 源码第 4058 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4058`

### `test_session_machine`（method）— 源码第 4062 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4062`

### `test_session_resume`（method）— 源码第 4066 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4066`

### `test_session_run`（method）— 源码第 4070 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4070`

### `test_session_send`（method）— 源码第 4074 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4074`

### `test_session_spawn`（method）— 源码第 4078 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4078`

### `test_session_state`（method）— 源码第 4082 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4082`

### `test_session_stuck_scan`（method）— 源码第 4086 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4086`

### `test_session_wait`（method）— 源码第 4090 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4090`

### `test_skill_disable`（method）— 源码第 4094 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4094`

### `test_skill_enable`（method）— 源码第 4098 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4098`

### `test_skill_uninstall`（method）— 源码第 4102 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4102`

### `test_skills_list`（method）— 源码第 4106 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4106`

### `test_store_tmp_sweep`（method）— 源码第 4110 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4110`

### `test_ticket_close`（method）— 源码第 4114 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4114`

### `test_ticket_create_audit`（method）— 源码第 4118 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4118`

### `test_ticket_create`（method）— 源码第 4122 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4122`

### `test_ticket_file`（method）— 源码第 4126 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4126`

### `test_ticket_files`（method）— 源码第 4130 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4130`

### `test_ticket_freeze`（method）— 源码第 4134 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4134`

### `test_ticket_get`（method）— 源码第 4138 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4138`

### `test_ticket_list`（method）— 源码第 4142 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4142`

### `test_ticket_message`（method）— 源码第 4146 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4146`

### `test_ticket_note`（method）— 源码第 4150 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4150`

### `test_ticket_role_spawn`（method）— 源码第 4154 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4154`

### `test_ticket_role_task`（method）— 源码第 4158 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4158`

### `test_ticket_roles`（method）— 源码第 4162 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4162`

### `test_ticket_split`（method）— 源码第 4166 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4166`

### `test_ticket_stall_scan`（method）— 源码第 4170 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4170`

### `test_ticket_thread`（method）— 源码第 4174 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4174`

### `test_ticket_unfreeze`（method）— 源码第 4178 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4178`

### `test_timer_create`（method）— 源码第 4182 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4182`

### `test_timer_delete`（method）— 源码第 4186 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4186`

### `test_timer_index`（method）— 源码第 4190 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4190`

### `test_timer_list`（method）— 源码第 4194 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4194`

### `test_timer_tick`（method）— 源码第 4198 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4198`

### `test_timer_toggle`（method）— 源码第 4202 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4202`

### `test_timer_update`（method）— 源码第 4206 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4206`

### `test_todo_context`（method）— 源码第 4210 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4210`

### `test_todo_write`（method）— 源码第 4214 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4214`

### `test_tool_external_run`（method）— 源码第 4218 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4218`

### `test_tools_deps`（method）— 源码第 4222 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4222`

### `test_tools_install`（method）— 源码第 4226 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4226`

### `test_tools_list`（method）— 源码第 4230 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4230`

### `test_trace_get`（method）— 源码第 4234 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4234`

### `test_trace_list`（method）— 源码第 4238 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4238`

### `test_trace_slow`（method）— 源码第 4242 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4242`

### `test_view_arch`（method）— 源码第 4246 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4246`

### `test_view_architecture`（method）— 源码第 4250 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4250`

### `test_view_artifacts`（method）— 源码第 4254 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4254`

### `test_view_click_machine`（method）— 源码第 4258 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4258`

### `test_view_cloud_info`（method）— 源码第 4262 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4262`

### `test_view_cloud`（method）— 源码第 4266 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4266`

### `test_view_code_doc`（method）— 源码第 4270 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4270`

### `test_view_forms`（method）— 源码第 4274 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4274`

### `test_view_knowledge_doc`（method）— 源码第 4278 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4278`

### `test_view_knowledge`（method）— 源码第 4282 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4282`

### `test_view_logs`（method）— 源码第 4286 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4286`

### `test_view_node_chat`（method）— 源码第 4290 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4290`

### `test_view_nodes`（method）— 源码第 4294 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4294`

### `test_view_ops`（method）— 源码第 4298 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4298`

### `test_view_position`（method）— 源码第 4302 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4302`

### `test_view_positions`（method）— 源码第 4306 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4306`

### `test_view_project_detail`（method）— 源码第 4310 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4310`

### `test_view_projects_list`（method）— 源码第 4314 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4314`

### `test_view_secretary_info`（method）— 源码第 4318 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4318`

### `test_view_secretary`（method）— 源码第 4322 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4322`

### `test_view_skill_chat`（method）— 源码第 4326 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4326`

### `test_view_skill_decompose`（method）— 源码第 4330 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4330`

### `test_view_skills`（method）— 源码第 4334 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4334`

### `test_view_spec`（method）— 源码第 4338 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4338`

### `test_view_ticket_thread`（method）— 源码第 4342 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4342`

### `test_view_tickets`（method）— 源码第 4346 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4346`

### `test_view_timer`（method）— 源码第 4350 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4350`

### `test_view_tools`（method）— 源码第 4354 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4354`

### `test_view_trace`（method）— 源码第 4358 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4358`

### `test_view_traces`（method）— 源码第 4362 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4362`

### `test_view_user`（method）— 源码第 4366 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4366`

### `test_views_index`（method）— 源码第 4370 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4370`

### `test_views_list`（method）— 源码第 4374 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4374`

### `test_web_chat_reply`（method）— 源码第 4378 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4378`

### `test_web_page`（method）— 源码第 4382 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent_test/private/test_demand_cases.py:4382`
