# 测试断言的题库缺口（机器初筛）

由 `scripts/gate_test_gap.py` 生成。口径：测试里被断言、但题库里没有任何问题问到的键。
机器只做聚类，**判定哪些该成题由 AI/人来做**，不自动入库。

- 用例文件：85 个；test 函数：958 个；assert 语句：4103 条
- 被断言的键（去噪后）：498 个；其中题库没有对应问题：456 个

## 前 40 个缺口候选

| 键 | 次数 | 样例 | 建议题号 |
| --- | --- | --- | --- |
| `content` | 47 | test_channel_routes.py :: test_read_tail_defaults_from_config `self.assertEqual([m["content"] for m in got["messages"]], ["a", "b"])` | `Q.?content` |
| `ledger` | 45 | test_cloud.py :: test_sync_idempotent_second_run `self.assertTrue(first["ok"], first["ledger"])` | `Q.?ledger` |
| `meta` | 27 | test_console_pure.py :: test_ticket_chat_is_im_but_keeps_every_control `self.assertLessEqual(len(chat.get("meta") or []), 3)` | `Q.?meta` |
| `kind` | 26 | test_artifacts_routes.py :: test_save_root_workspace_mirror `self.assertIn("write_workspace_text", [e["kind"] for e in got["effects"]])` | `Q.?kind` |
| `failed` | 25 | test_cloud.py :: test_retry_then_success_and_backoff `self.assertEqual(res["ledger"]["failed"], [])` | `Q.?failed` |
| `stage` | 23 | test_cloud.py :: test_connection_and_probe_paths `self.assertEqual(put_fail["stage"], "put")` | `Q.?stage` |
| `role` | 22 | test_channel_routes.py :: test_no_hooks_still_posts `self.assertEqual(got["role"], "user")` | `Q.?role` |
| `reason` | 21 | test_archive.py :: test_cold_when_age_and_size_meet `self.assertEqual(out["reason"], "cold")` | `Q.?reason` |
| `messages` | 21 | test_channel_routes.py :: test_read_tail_defaults_from_config `self.assertEqual([m["content"] for m in got["messages"]], ["a", "b"])` | `Q.?messages` |
| `history` | 18 | test_core.py :: test_ticket_role_spawn_reuses_same_role_on_second_call `self.assertTrue(any(h.get("event") == "role_reuse" for h in got["history"]))` | `Q.?history` |
| `total` | 18 | test_core.py :: test_tools_deps_demand_runs_report `self.assertGreaterEqual(rep["total"], 1)` | `Q.?total` |
| `skipped` | 17 | test_cloud.py :: test_sync_idempotent_second_run `self.assertGreaterEqual(second["ledger"]["skipped"], 1)` | `Q.?skipped` |
| `new_messages` | 17 | test_loop_guard.py :: test_fail_note_injected_into_payload `self.assertEqual([m for m in got["new_messages"] if m.get("kind") == "fail-ledger"], [])` | `Q.?new_messages` |
| `active` | 16 | test_cloud.py :: test_multi_profile_isolation `self.assertEqual(status["active"], "co-b")` | `Q.?active` |
| `project` | 15 | test_artifacts_routes.py :: test_project_layer_ignores_ticket_record `self.assertEqual(got["project"], "p2")` | `Q.?project` |
| `reused` | 15 | test_core.py :: test_ticket_role_spawn_reuses_same_role_on_second_call `self.assertTrue(r2.get("reused"), "工单回执应标重复用")` | `Q.?reused` |
| `allow` | 14 | test_core.py :: test_click_machine_spec_covers_every_clickable_kind `self.assertTrue(k["allow"], "种类 %s 的 allow 不能为空" % k["key"])` | `Q.?allow` |
| `plan` | 13 | test_cloud.py :: test_sync_idempotent_second_run `self.assertEqual(len(plan["plan"]["to_push"]), 0)` | `Q.?plan` |
| `token` | 13 | test_core.py :: test_auth_login_success_issues_valid_session_with_default_ttl `self.assertTrue(inner.get("token"), inner)` | `Q.?token` |
| `entries` | 12 | test_cloud.py :: test_cloud_helper_edges_and_tools `self.assertEqual(list(res["entries"]), ["ok"])` | `Q.?entries` |
| `matches` | 12 | test_core.py :: test_session_recall_reads_raw_messages_after_compression `self.assertEqual(got["matches"][0]["index"], 1)` | `Q.?matches` |
| `fallback` | 11 | test_core.py :: test_react_stash_tool_output_branches `self.assertEqual(failed.get("fallback"), "write_failed")` | `Q.?fallback` |
| `digest` | 10 | test_cloud.py :: test_fake_provider_roundtrip_digest `self.assertEqual(got["digest"], dig["hex"])` | `Q.?digest` |
| `label` | 10 | test_console_pure.py :: test_ticket_chat_is_im_but_keeps_every_control `self.assertTrue(any(a.get("label") == "结单" for a in chat.get("actions") or []))` | `Q.?label` |
| `truncated` | 10 | test_core.py :: test_codec_decode_hex_utf8_and_binary `self.assertFalse(ok["truncated"])` | `Q.?truncated` |
| `summary` | 10 | test_core.py :: test_session_spawn_send_run_wait `self.assertEqual(rec.get("summary"), "本轮结论：验证通过")` | `Q.?summary` |
| `tools` | 10 | test_core.py :: test_decompose_run_reacts_with_restricted_tools `self.assertEqual(captured["tools"], ["fetch_url", "pip_install", "shell"])` | `Q.?tools` |
| `count` | 10 | test_demand_engine_edges.py :: test_manifest `self.assertEqual(got["count"], 5)` | `Q.?count` |
| `version` | 10 | test_knowledge_concurrency.py :: test_new_doc_writes_body_and_history `self.assertEqual(out["version"], 1)` | `Q.?version` |
| `system` | 9 | test_core.py :: test_project_tree_thread_and_positions `self.assertTrue(pm["system"])` | `Q.?system` |
| `by_id` | 9 | test_core.py :: test_spawn_pm_keeps_ref_contract `self.assertIn("req.intake", machine["by_id"])` | `Q.?by_id` |
| `auth.verify` | 9 | test_llm_auth.py :: test_setup_status_verify `self.assertTrue(hs["auth.verify"](ctx, {}).get("allow"))` | `Q.?auth.verify` |
| `fired` | 9 | test_timer.py :: test_cron_next_at_strictly_after_fire `self.assertEqual([f for f in again["fired"] if f["id"] == tid], [],` | `Q.?fired` |
| `tpl` | 8 | test_artifacts_routes.py :: test_as_handler_injects_tpl `self.assertEqual(seen["tpl"], {"x": 1})` | `Q.?tpl` |
| `detail` | 8 | test_cloud.py :: test_audit_list_shapes_four_fields_and_strips_credentials `self.assertIn("target=p-audit", normal["detail"])` | `Q.?detail` |
| `states` | 8 | test_core.py :: test_screen_machine_is_closed `self.assertEqual({s["id"] for s in runtime["states"]}, set(nodes),` | `Q.?states` |
| `children` | 8 | test_core.py :: test_knowledge_index_tree_groups_tickets_under_project `self.assertEqual(node["children"], [])` | `Q.?children` |
| `argv` | 8 | test_core.py :: test_react_records_artifact_and_shell_evidence `self.assertEqual([c["argv"] for c in result["stage_commands"]],` | `Q.?argv` |
| `click_machine` | 8 | test_demand_engine_routes.py :: test_click_machine_counts_edges_from_transitions `self.assertEqual(out["click_machine"]["edges"], 3)` | `Q.?click_machine` |
| `claimed` | 8 | test_idem.py :: test_first_claim_wins_and_second_sees_in_flight `self.assertTrue(first["claimed"])` | `Q.?claimed` |
