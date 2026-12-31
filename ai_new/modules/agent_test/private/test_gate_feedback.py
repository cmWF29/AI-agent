"""Exercise the acceptance entry point with isolated declarations and real unittest outcomes."""
from contextlib import redirect_stderr, redirect_stdout
from importlib import import_module
from io import StringIO
import os
from pathlib import Path
import sys
import logging
from tempfile import TemporaryDirectory
from types import ModuleType
import unittest
from unittest.mock import patch
import warnings

import yaml

from ai_new.modules import agent_test
from ai_new.modules.agent_test import source_snapshot
import test_start


class ExecutionMutations(unittest.TestCase):
    def verify_failure(self, name, *observations, check="ticket-execution", owner="TicketExecution"):
        """Run the real acceptance case against an in-memory production fault."""
        row, = [row for row in agent_test.checks() if row["id"] == check]
        case, = [case for case in row["cases"] if case["test"] == name]
        output = StringIO()
        with redirect_stdout(output):
            result = agent_test._run(row, [name])
        report = output.getvalue()
        self.assertIsNotNone(result, report)
        self.assertEqual((result.testsRun, result.failed), (1, True), report)
        for fragment in (*observations, case["asserts"], case["on_failure"], case["forbidden_fix"],
                         ", ".join(case["demands"]), f"test_start.py --only {check} --case {owner}.{name}"):
            self.assertIn(fragment, report)

    def test_dropping_prior_reasoning_fails_the_continuation_gate(self):
        from ai_new.modules.agent.todos.private import _frames
        load = _frames.load_reasoning

        def latest_only(ctx, frame, focus, previous, session):
            load(ctx, frame, focus, previous, session)
            if len(history := focus.get("reasoning", {})) > 1:
                del history[min(history)]

        with patch.object(_frames, "load_reasoning", latest_only):
            self.verify_failure("test_todo_keeps_entry_memory_and_appends_batches_through_recovery_and_rebuild",
                                "Lost the private channel for a retained native batch",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_dropping_repeated_reasoning_identity_fails_the_recovery_gate(self):
        from ai_new.modules.agent.todos.private import _execute
        identify = _execute.decision_payload

        def lost(turn):
            return None if turn.get("generation_digest") else identify(turn)

        with patch.object(_execute, "decision_payload", lost):
            self.verify_failure("test_repeated_reasoning_returns_counts_to_the_same_todo_before_any_dispatch",
                                "The fork accepted another retry of the identical interrupted token sequence",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_skipping_tool_repetition_fails_the_live_correction_gate(self):
        from ai_new.modules.agent_common import llm
        observe = llm._NativeStream.__call__

        def skip_tools(guard, event):
            if "tool_start_token" not in event:
                return observe(guard, event)

        with patch.object(llm._NativeStream, "__call__", skip_tools):
            self.verify_failure("test_repeated_tool_argument_rejects_prior_calls_and_reaches_correction_and_fork",
                                "Native tool repetition reached the end of the simulated stream",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_adding_focus_to_the_search_cue_fails_the_catalog_gate(self):
        from ai_new.modules.agent.todos.private import _recall
        key = _recall.checklist_document
        case = "test_shipped_vectors_cover_current_catalog_and_checklist_cues"
        with patch.object(_recall, "checklist_document", lambda row: key(row) + "\n" + row["focus"]):
            self.verify_failure(case, "Checklist search key must contain only path and situation",
                                check="tool-retrieval", owner="ToolRetrievalTest")

    def test_reweighting_a_single_trigger_fails_the_vector_gate(self):
        from ai_new.modules.agent.todos.private import _recall
        original = _recall.query_embedding

        async def duplicate_prefix(ctx, query, scope, trace):
            result, digest = await original(ctx, query, scope, trace)
            prefix, _, _ = query.partition("\n")
            anchor, _ = await original(ctx, prefix, scope, {})
            return _recall.unit([a + b for a, b in zip(result, anchor, strict=True)]), digest

        with patch.object(_recall, "query_embedding", duplicate_prefix):
            self.verify_failure("test_multiline_trigger_is_embedded_once_without_prefix_weight",
                                "The single trigger vector was reweighted", check="vectors", owner="VectorIndexTest")

    def test_losing_entry_memory_or_removing_the_first_batch_fails_the_provider_gate(self):
        from ai_new.modules.agent_common import llm
        from ai_new.modules.agent_test.private._prompt_fixture import prompt
        encode = llm._encode_request

        def omit(ctx, payload, stream, cfg, **options):
            # Mutate complete native messages after the provider pairs their reasoning.
            result = encode(ctx, payload, stream, cfg, **options)
            wire = result.get("payload", {})
            clean = wire.get("messages", ())
            if stream and wire.get("tools") and [m["role"] for m in clean] == ["system", "user"] + ["assistant", "tool"] * depth:
                if depth == 1:
                    clean[1]["content"] = clean[1]["content"].partition(prompt("recall.memory_title"))[0]
                else:
                    del clean[2:4]
            return result

        for depth, diagnosis in ((1, "Lost entry Memory on continuation"), (2, "Missing earlier batch in same Todo")):
            with patch.object(llm, "_encode_request", omit):
                self.verify_failure("test_todo_keeps_entry_memory_and_appends_batches_through_recovery_and_rebuild",
                                    diagnosis, check="ticket-path", owner="NativeProviderTicketTest")

    def test_receipt_selection_fails_the_provider_gate(self):
        from ai_new.modules.agent.todos.private import _recall
        original = _recall.triggers

        def leak(frame, text, parts):
            if frame.get("previous") and not frame.get("diagnostic"):
                return [dict(origin="assignment", query="Return leaked into retrieval")]
            return original(frame, text, parts)

        with patch.object(_recall, "triggers", leak):
            self.verify_failure("test_catalog_and_command_receipts_skip_selection_on_return_and_rebuild",
                                "Unexpected automatic tool_lookup after entry", check="ticket-path", owner="NativeProviderTicketTest")

    def test_dropping_assignment_context_fails_the_provider_gate(self):
        from ai_new.modules.agent.todos.private import _recall
        original = _recall.triggers

        def omit(frame, text, parts):
            return [r for r in original(frame, text, parts) if r["query"] != "CONTEXT-83"]

        with patch.object(_recall, "triggers", omit):
            self.verify_failure("test_automatic_recall_tracks_only_current_triggers_on_provider_and_rebuild",
                                "Unexpected automatic vector input", check="ticket-path", owner="NativeProviderTicketTest")

    def test_background_in_the_selector_fails_the_provider_gate(self):
        from ai_new.modules.agent.todos.private import _rerank
        original = _rerank.selector_query

        def leak(fragments, trace, **kwargs):
            text = original(fragments, trace, **kwargs)
            if any(row["query"] == "CHILD-72" for row in fragments):
                return "Previous reply\n" + text
            return text

        with patch.object(_rerank, "selector_query", leak):
            self.verify_failure("test_automatic_recall_tracks_only_current_triggers_on_provider_and_rebuild",
                                "Unexpected selector background", check="ticket-path", owner="NativeProviderTicketTest")

    def test_orphaned_fork_fails_the_private_workspace_gate(self):
        from ai_new.modules.agent.todos.private import _fork
        original = _fork.Forks.run

        async def forget(self, ctx, payload):
            row = await original(self, ctx, payload)
            if payload.get("cursor") and row.get("cursor"):
                self.waiting[row["cursor"]][1].discard_from = None
            return row

        with patch.object(_fork.Forks, "run", forget):
            self.verify_failure("test_lost_fork_response_discards_only_the_immediate_private_successor",
                                "A missing continuation response must not strand its private successor",
                                check="ticket-path", owner="TicketPathTest")

    def test_repeated_flat_fields_fail_the_native_menu_gate(self):
        from copy import deepcopy
        from ai_new.modules.agent_common.llm.private import _tool_grammar
        signatures = _tool_grammar._signatures

        def duplicate(name, forms):
            lines = signatures(name, forms)
            return lines + lines[-1:]

        with patch.object(_tool_grammar, "_signatures", duplicate):
            self.verify_failure("test_native_variants_share_only_identical_optional_fields_in_place",
                                "Shared optional fields must appear exactly once",
                                check="model-boundary", owner="RelayTest")

        render = _tool_grammar.module_text

        def omit_detail(module, key, /, **fields):
            if key == "qwen_argument":
                return fields["field"]
            return render(module, key, **fields)

        with patch.object(_tool_grammar, "module_text", omit_detail):
            self.verify_failure("test_native_template_matches_window_and_receipt_channels",
                                "Show each parameter description beside its field in a single form",
                                check="model-boundary", owner="RelayTest")

        menu = _tool_grammar.menu

        def share_across_tools(tools, serialize):
            tools = [deepcopy(tool) for tool in tools]
            seen = set()
            for tool in tools:
                for name, field in tool["function"]["parameters"]["properties"].items():
                    note = name, field.get("description")
                    if note in seen:
                        field.pop("description", None)
                    seen.add(note)
            return menu(tools, serialize)

        with patch.object(_tool_grammar, "menu", share_across_tools):
            self.verify_failure("test_native_template_matches_window_and_receipt_channels",
                                "A second tool must explain its own arguments",
                                check="model-boundary", owner="RelayTest")

    def test_skipping_resident_tokenization_fails_the_selector_gate(self):
        from ai_new.modules.agent_common import llm
        with patch.object(llm, "_local_count", return_value=None):
            self.verify_failure("test_all_selectors_check_the_complete_local_prompt_before_splitting",
                                "Each pressured selector must count its whole local request once",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_skipping_resident_tokenization_fails_the_receipt_gate(self):
        from ai_new.modules.agent_common import llm
        with patch.object(llm, "_local_count", return_value=None):
            self.verify_failure("test_resident_verifies_pressure_before_archiving_a_receipt_or_dropping_a_note",
                                "A fitting original receipt must survive an oversized estimate",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_skipping_final_resident_count_fails_the_reply_budget_gate(self):
        from ai_new.modules.agent_common import llm
        with patch.object(llm, "_local_count", return_value=None):
            self.verify_failure("test_fitted_resident_decisions_use_the_final_count_without_changing_exact_replay",
                                "A fitting final prompt needs its measured reply budget",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_reusing_the_recorded_budget_after_edits_fails_the_replay_gate(self):
        from ai_new.modules.agent.todos.private import _compare
        with patch.object(_compare, "edit_budget", return_value=None):
            self.verify_failure("test_edited_pc_replays_measure_the_submitted_prompt_and_preserve_the_reply_reserve",
                                "An edited replay needs one count of its final rendering",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_extra_fragment_embedding_fails_the_provider_gate(self):
        from ai_new.modules.agent.todos.private import _recall
        embed = _recall.query_embedding

        async def split(ctx, query, scope, trace):
            if scope in ("tools", "checklists") and "?" in query:
                await embed(ctx, query.partition("?")[0], scope, {})
            return await embed(ctx, query, scope, trace)

        with patch.object(_recall, "query_embedding", split):
            self.verify_failure("test_full_query_cosine_drives_root_child_and_rebuilt_requests",
                                "A fragment of the authored request was independently embedded",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_shared_reranker_instruction_fails_the_provider_gate(self):
        from ai_new.modules.agent.todos.private import _contract
        section = _contract.section

        def shared(name):
            data = section(name)
            return dict(data, memory=data["knowledge"]) if name == "reranker_instructions" else data

        with patch.object(_contract, "section", shared):
            self.verify_failure("test_default_recall_separates_vectors_from_memory_reranking",
                                "Incorrect memory ranking instruction",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_ignoring_the_vector_file_limit_fails_the_memory_gate(self):
        from ai_new.modules.agent_common.store.private import _vectors

        def unlimited(index):
            index.db.execute("PRAGMA auto_vacuum=FULL")
            return True

        with patch.object(_vectors.VectorIndex, "_fit_file", unlimited):
            self.verify_failure("test_memory_hot_budget_reheats_cold_vectors_without_losing_occurrences",
                                "A full SQLite file must evict rather than exceed its limit",
                                check="vectors", owner="VectorIndexTest")

    def test_losing_native_rejection_roles_fails_the_provider_gate(self):
        from ai_new.modules.agent.todos.private import _messages
        with patch.object(_messages, "rejected_actions", return_value=[]):
            self.verify_failure("test_native_rejected_batch_pairs_with_own_calls",
                                "The assistant submission must pair with a tool rejection for each native call",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_losing_memory_field_attribution_fails_the_provider_gate(self):
        from ai_new.modules.agent.todos.private import _content
        with patch.object(_content, "memory_fields", return_value=[]):
            self.verify_failure("test_memory_displays_named_assignment_ranges_and_actual_limit",
                                "A recalled Todo must preserve each authored field and quote",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_disabling_competing_memory_diversity_fails_the_provider_gate(self):
        from ai_new.modules.agent.todos.private import _rerank
        with patch.object(_rerank, "_memory_mmr", lambda candidates, scores, limit, trace: list(scores)[:limit]):
            self.verify_failure("test_competing_memory_passages_preserve_relevance_and_diversify_on_rebuild",
                                "Repetition displaced a qualified, distinct Memory passage",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_missing_memory_sentence_evidence_fails_the_provider_gate(self):
        from ai_new.modules.agent.todos.private import _rerank
        with patch.object(_rerank, "_sentence_ranges", lambda text: ()):
            self.verify_failure("test_sentence_score_nominates_one_original_memory_passage_on_entry_and_rebuild",
                                "A sentence score must nominate its parent passage exactly once",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_rounded_rank_order_fails_the_vector_gate(self):
        from ai_new.modules.agent.todos.private import _recall

        def rounded(scores):
            return sorted(scores, key=lambda key: (-round(scores[key], 4), key))

        with patch.object(_recall, "vector_order", rounded):
            self.verify_failure("test_vector_order_and_automatic_limits_follow_the_contract",
                                "Use full precision, then deterministic ties",
                                check="vectors", owner="VectorIndexTest")

    def test_automatic_operation_schema_or_missing_brief_fails_the_provider_gate(self):
        from ai_new.modules.agent.todos.private import _contract
        from ai_new.modules.agent_common.llm.private import _client
        grammar = _client.ollama_grammar
        reference = _contract.tool_reference

        def widened(schema):
            wire = grammar(schema)
            if isinstance(wire, dict) and "selected" in wire.get("properties", {}):
                wire["properties"]["operations"] = dict(type="array", items=dict(type="string"))
            return wire

        def bare_name(spec):
            if spec["name"] == "context" and reference(spec).startswith("ITEM "):
                return spec["name"]
            return reference(spec)

        with patch.object(_client, "ollama_grammar", widened):
            self.verify_failure("test_automatic_tool_choices_are_references_without_operation_authority",
                                "Automatic selection only accepts candidate positions",
                                check="ticket-path", owner="NativeProviderTicketTest")
        with patch.object(_contract, "tool_reference", bare_name):
            self.verify_failure("test_selected_capabilities_and_note_indices_share_one_directory",
                                "Missing ranked brief in the rebuilt directory",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_losing_a_ranked_knowledge_quote_fails_the_provider_gate(self):
        from ai_new.modules.agent.todos.private import _knowledge
        with patch.object(_knowledge, "quotes", return_value=None):
            self.verify_failure("test_project_knowledge_entry_explicit_read_branch_and_replacement",
                                "Missing exact ranked Knowledge excerpt on the provider wire",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_selector_text_outside_yaml_fails_the_provider_gate(self):
        from ai_new.modules.agent.todos.private import _contract
        section = _contract.section

        def inject(name):
            current = section(name)
            if name != "selector_collections":
                return current
            return {key: text + " UNBOUND_FRAGMENT" for key, text in current.items()}

        with patch.object(_contract, "section", inject):
            self.verify_failure("test_selector_thinking_forks_keep_wire_requests_and_usage_isolated",
                                "tool_lookup differs from the active YAML", "note_lookup differs from the active YAML",
                                "memory_lookup differs from the active YAML",
                                check="ticket-path", owner="DisclosurePathTest")

    def test_losing_the_user_input_with_a_rejected_response_fails_the_provider_gate(self):
        from ai_new.modules.agent.todos.private import _recall
        documents = _recall.memory_documents

        def discard(ctx, rec, turns, *args, **kwargs):
            # Keep the rejected calls indexable. Only the authored input disappears.
            rows = documents(ctx, rec, turns, *args, **kwargs)
            return {key: row for key, row in rows.items()
                    if not (row["origin"]["status"] == "rejected" and row["origin"]["origin"] == "user_input")}

        with patch.object(_recall, "memory_documents", discard):
            self.verify_failure("test_rejected_first_decision_preserves_one_authored_request_for_later_selection",
                                "Missing vector_rank for the original user input after a rejected first decision",
                                check="ticket-path", owner="NativeProviderTicketTest")
        with patch.object(_recall.literal, "hybrid", return_value=None):
            self.verify_failure("test_rejected_first_decision_preserves_one_authored_request_for_later_selection",
                                "Missing lexical_rank for the original user input after a rejected first decision",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_lost_command_argument_requirement_fails_the_provider_gate(self):
        from ai_new.modules.agent_common.tools.private import _commands
        parameters = _commands.parameters

        def optional(runner, requires_args=False):
            return parameters(runner, False)

        with patch.object(_commands, "parameters", optional):
            self.verify_failure("test_saved_command_required_arguments_reach_native_menu_and_correction",
                                "Saved command omitted the required extra arguments",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_missing_direct_dependency_fails_the_startup_gate(self):
        read = Path.read_text

        def without_validator(path, *args, **kwargs):
            text = read(path, *args, **kwargs)
            if path.name == "requirements.txt":
                return "\n".join(line for line in text.splitlines() if not line.startswith("jsonschema"))
            return text

        with patch.object(Path, "read_text", without_validator):
            self.verify_failure("test_direct_runtime_imports_have_requirements_and_release_pins",
                                "Direct runtime imports missing", "jsonschema", "_flat.py",
                                check="startup-guard", owner="RequirementsLockTest")

    def test_lost_remote_and_node_releases_fail_the_ownership_gate(self):
        from ai_new.modules.agent.nodes.private import _core as nodes
        from ai_new.modules.agent_common.store.private import _remote
        with patch.object(_remote.RemoteClaim, "_release", return_value=None):
            self.verify_failure("test_remote_success_arriving_after_deadline_releases_and_cancels",
                                "cluster.store.claim.release", "cluster.store.claim.renew",
                                check="cluster-safety", owner="Ownership")
        with patch.object(nodes.Cluster, "release", return_value={"ok": True, "released": True}):
            self.verify_failure("test_late_acquisition_and_renewal_release_only_their_own_token",
                                "held", "released", check="cluster-safety", owner="Ownership")

    def test_coerced_expiry_and_rereading_active_journals_fail_recovery_checks(self):
        from ai_new.modules.agent_common.store.private import _xlock
        from ai_new.modules.agent.tickets.private import _journal
        with patch.object(_xlock, "valid_lease_expiry", return_value=True):
            self.verify_failure("test_invalid_remote_expiry_never_releases_a_claim",
                                "Malformed expiry granted a local claim", check="remote-store", owner="RemoteStoreTest")
        recover = _journal.recover

        def read_active(ctx, payload):
            if payload.get("poll"):
                for sid in ctx.runtime.active_keys():
                    ctx.api.call("store.read", dict(module="agent/logs", path=_journal.path(ctx, sid)), caller=None)
            return recover(ctx, payload)

        with patch.object(_journal, "recover", read_active):
            self.verify_failure("test_idle_scheduler_rechecks_pending_work_and_due_messages",
                                "An active local journal was read", check="ticket-path", owner="TicketScheduleTest")

    def test_eager_fork_embeddings_and_lost_ownership_errors_fail_the_provider_gate(self):
        from ai_new.modules.agent.todos.private import _journal, _recall
        batch, conversation = _recall._range_batch, _recall.conversation

        async def eager(ctx, db, ranges, cache, **options):
            if not _journal.is_private():
                return await batch(ctx, db, ranges, cache, **options)
            keys = await _recall.index_documents(ctx, db, ranges, cache)
            return keys, set(keys.values())

        async def swallow(*args, **kwargs):
            try:
                return await conversation(*args, **kwargs)
            except _journal.WriteError:
                return dict(matches=[])

        with patch.object(_recall, "_range_batch", eager):
            self.verify_failure("test_rebuilt_fork_retries_one_private_range_batch_and_reads_the_unindexed_original",
                                "Detached lookups must index exactly one range batch per decision",
                                check="ticket-path", owner="NativeProviderTicketTest")
        with patch.object(_recall, "conversation", swallow):
            self.verify_failure("test_memory_conversation_propagates_owner_loss_but_preserves_literal_hits_on_outage",
                                "A failed owner check must stop session recall",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_unconfirmed_retry_and_duplicate_failure_bodies_fail_the_provider_gate(self):
        from ai_new.modules.agent.todos.private import _frames, _messages
        with patch.object(_frames, "repeat_confirmation", return_value=None):
            self.verify_failure("test_identical_failed_calls_require_an_explicit_retry_on_live_and_rebuilt_decisions",
                                "An unchanged third proposal must wait for explicit retry",
                                check="ticket-path", owner="NativeProviderTicketTest")
        render = _messages.visible_fragments

        def duplicate(focus):
            rows = render(focus)
            evidence = {part["invocation"]: text for part, text in rows
                        if part["kind"] == "evidence" and part.get("invocation")}
            for index, (part, text) in enumerate(rows):
                if (latest := part.get("shared_failure")) in evidence:
                    value = text + evidence[latest]
                    rows[index] = dict(part, length=len(value)), value
            return rows

        with patch.object(_messages, "visible_fragments", duplicate):
            self.verify_failure("test_delegated_retry_chain_shares_failed_evidence_and_keeps_latest_success",
                                "A caller must see one copy of a repeated failure",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_retry_pair_loss_and_rejection_recall_fail_the_provider_gate(self):
        from ai_new.modules.agent.todos.private import _messages, _recall
        bind, triggers = _messages.bind, _recall.triggers

        def omit_confirmation(focus):
            for row in focus.get("submissions", {}).values():
                row.pop("retry_fields", None)
            return bind(focus)

        def replay_rejection(frame, text, parts):
            if "diagnostic" in frame:
                return [dict(origin="assignment", query="Rejected again")]
            return triggers(frame, text, parts)

        with patch.object(_messages, "bind", omit_confirmation):
            self.verify_failure("test_identical_failed_calls_require_an_explicit_retry_on_live_and_rebuilt_decisions",
                                "The paired call must preserve the submitted retry field",
                                check="ticket-path", owner="NativeProviderTicketTest")
        with patch.object(_recall, "triggers", replay_rejection):
            self.verify_failure("test_automatic_recall_tracks_only_current_triggers_on_provider_and_rebuild",
                                "Unexpected automatic tool_lookup after entry",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_wrong_memory_file_path_fails_the_provider_gate(self):
        from ai_new.modules.agent.todos.private import _context
        render = _context._notice

        def wrong_file(focus, part, file=None, **options):
            if part.get("name") == "memory" and file and file.get("path"):
                file = dict(file, path="wrong-receipt.txt")
            return render(focus, part, file, **options)

        with patch.object(_context, "_notice", wrong_file):
            self.verify_failure("test_oversized_memory_result_stays_readable_by_exec_after_correction_and_rebuild",
                                "workspace file wrong-receipt.txt", "workspace file .hive-results/",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_ignored_receipt_limit_fails_the_provider_gate(self):
        from ai_new.modules.agent.todos.private import _context
        async def unlimited(*args, **kwargs):
            return False

        with patch.object(_context, "_page_batch", unlimited):
            self.verify_failure("test_provider_space_sizes_returning_receipts_on_return_and_rebuild",
                                "Missing workspace path for the original receipt on the provider request",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_shortened_receipt_coordinates_and_detached_ranges_fail_the_window_gate(self):
        from ai_new.modules.agent.todos.private import _context, _messages
        replace, compose = _context._replace, _messages.compose

        def corrupt(focus, first, end, source, **options):
            if source.get("evidence_count"):
                source = dict(source, length=sum(p["length"] for p in focus["parts"][first:end]))
            return replace(focus, first, end, source, **options)

        def detach(focus, system):
            parts = []
            for part in focus["parts"]:
                if part.get("original", {}).get("evidence_count"):
                    part = dict(part, original=dict(part["original"], checklist_call=None))
                parts.append(part)
            original = focus["parts"]
            try:
                focus["parts"] = parts
                return compose(focus, system)
            finally:
                focus["parts"] = original

        for module, method, fault, expected in (
                (_context, "_replace", corrupt, "Grouped ranges must use original boundaries"),
                (_messages, "compose", detach, "Archive the receipt range before the main return")):
            with patch.object(module, method, fault):
                self.verify_failure("test_deep_receipt_ranges_keep_the_main_reply_and_every_original", expected,
                                    check="todo-format", owner="TodoNoteTest")

    def test_candidate_only_paging_and_silent_page_priority_fail_the_trigger_gate(self):
        from ai_new.modules.agent.todos.private import _rerank
        with patch.object(_rerank, "_split", return_value=None):
            self.verify_failure("test_long_selector_input_keeps_every_source_and_position_on_all_three_routes",
                                "Trigger pages must keep a late model choice", check="todo-format",
                                owner="RecallSelectorTest")
        with patch.object(_rerank, "_compare_pages", return_value=[6, 3, 2]):
            self.verify_failure("test_one_oversized_trigger_preserves_offsets_and_lets_the_model_compare_its_picks",
                                "Only the model may resolve competing page selections", check="todo-format",
                                owner="RecallSelectorTest")

    def test_receipt_in_a_manual_fails_the_provider_gate(self):
        from ai_new.modules.agent.todos.private import _recall
        manual = _recall.manual

        def report_completion(spec, action=None):
            if action == "run":
                notes = spec["returns"]
                spec = dict(spec, returns=dict(notes, manual=notes["summary"]))
            return manual(spec, action)

        with patch.object(_recall, "manual", report_completion):
            self.verify_failure("test_qualified_manuals_offer_only_selected_actions_with_original_call_ids",
                                "Missing result description in checklist.run manual",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_missing_or_reordered_step_points_fail_the_provider_gate(self):
        from ai_new.modules.agent.todos.private import _context, _checklists, _recall, _schema
        select, blocks = _recall.select_recall, _context._note_blocks
        disclose = _schema.disclose

        def omit_discovery(*args, **options):
            return disclose(*args, **dict(options, discover=False))

        def omit_implicit_reader(*args, **options):
            if args[0]["name"] == "checklist" and not options.get("lookup") and not options.get("bindings"):
                options["discover"] = False
            return disclose(*args, **options)

        with patch.object(_schema, "disclose", omit_discovery):
            self.verify_failure("test_native_method_write_requires_complete_points_and_reaches_a_new_ticket",
                                "Missing method discovery hint", check="ticket-path", owner="NativeProviderTicketTest")
        with patch.object(_schema, "disclose", omit_implicit_reader):
            self.verify_failure("test_step_and_delegated_method_receipt_offer_only_the_bound_actions",
                                "Missing method discovery hint", check="ticket-path", owner="NativeProviderTicketTest")
        with patch.object(_checklists, "require_focus", return_value=None):
            self.verify_failure("test_method_focus_survives_library_edits_by_step_and_revision",
                                "A method with missing step headings was accepted",
                                check="ticket-path", owner="LibraryPathTest")

        async def omit_focus(ctx, kind, query, descriptions, audit):
            if kind == "notes":
                for row in descriptions:
                    row.pop("focus", None)
            return await select(ctx, kind, query, descriptions, audit)

        def reorder(matches):
            for match in matches:
                if match.get("focus"):
                    match["focus"] = list(reversed(match["focus"]))
            yield from blocks(matches)

        def omit_situation(matches):
            for match, note in blocks(matches):
                yield match, note.replace(match["overview"], "") if match.get("focus") else note

        case = "test_step_points_reach_the_selector_and_only_the_selected_note_in_execution_order"
        with patch.object(_recall, "select_recall", omit_focus):
            self.verify_failure(case, "Selector lost or reordered", check="ticket-path", owner="NativeProviderTicketTest")
        with patch.object(_context, "_note_blocks", reorder):
            self.verify_failure(case, "The Note lost or reordered", check="ticket-path", owner="NativeProviderTicketTest")
        with patch.object(_context, "_note_blocks", omit_situation):
            self.verify_failure(case, "The Note lost or exposed the wrong situation",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_leaked_caller_receipt_fails_the_explicit_assignment_gate(self):
        from ai_new.modules.agent.todos.private import _frames
        batch = _frames.checklist_batch

        def copy_receipt(parent, item, *args, **kwargs):
            result = batch(parent, item, *args, **kwargs)
            result["batch"][0]["input"] += "\nCALLER-RECEIPT"
            return result

        with patch.object(_frames, "checklist_batch", copy_receipt):
            self.verify_failure("test_explicit_checklist_fields_and_note_questions_survive_recovery_and_fork",
                                "The run copied unrelated context into a step",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_ignoring_active_callers_fails_the_native_handoff_gate(self):
        from ai_new.modules.agent.todos.private import _journal
        with patch.object(_journal, "active_frames", lambda stack: [stack[-1]]):
            self.verify_failure("test_active_ancestor_rejects_a_cycle_without_barring_a_returned_task",
                                "Only the return to a waiting ancestor should be rejected",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_lost_waiting_callers_and_repeated_briefs_fail_the_native_handoff_gate(self):
        from ai_new.modules.agent.todos.private import _content, _frames
        child, authored = _frames.child, _content.authored_inputs

        def forget_callers(frame):
            recipient = child(frame)
            recipient.pop("waiting_callers", None)
            return recipient

        def include_shared(turn, parts, *, visible_briefs=()):
            return authored(turn, parts)

        for module, method, fault, expected in (
                (_frames, "child", forget_callers, "The receiver must know how many callers"),
                (_content, "authored_inputs", include_shared, "An inherited brief must not compete")):
            with patch.object(module, method, fault):
                self.verify_failure("test_repeated_brief_through_steps_resume_and_rebuild_keeps_the_current_work_distinct",
                                    expected, check="ticket-path", owner="NativeProviderTicketTest")

        batch = _frames.checklist_batch

        def append_guide(*args, **kwargs):
            result = batch(*args, **kwargs)
            result["batch"][0]["input"] += "\nOptional guidance."
            return result

        with patch.object(_frames, "checklist_batch", append_guide):
            self.verify_failure("test_nested_runs_use_explicit_fields_and_only_the_matching_question",
                                "A nested run inherited unrelated instructions",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_memory_layout_regressions_fail_the_provider_gate(self):
        from ai_new.modules.agent.todos.private import _contract, _rerank
        case = "test_memory_selector_can_combine_sources_choose_a_reply_or_skip_all"
        section, request = _contract.section, _rerank.request

        def candidates_first(name):
            values = section(name)
            return dict(values, selector_memory=values["selector"]) if name == "recall" else values

        def source_last(profile, kind, query, candidates, sources, **kwargs):
            if kind == "memory":
                candidates = [dict(number=row["number"], description=row["description"]) | row for row in candidates]
            return request(profile, kind, query, candidates, sources, **kwargs)

        with patch.object(_contract, "section", candidates_first):
            self.verify_failure(case, "Memory needs the current fragments first",
                                check="ticket-path", owner="NativeProviderTicketTest")
        with patch.object(_rerank, "request", source_last):
            self.verify_failure(case, "Memory must identify each source before its text",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_single_source_monopoly_fails_the_automatic_memory_gate(self):
        from ai_new.modules.agent.todos.private import _recall

        nominate = _recall._memory_nominations

        def rank_only(ranking, considered, further=None):
            for index, hit in enumerate(ranking):
                considered[index] = _recall._nomination(hit)
                yield hit, considered[index]
            if further:
                yield from nominate(ranking, considered, further)

        with patch.object(_recall, "_memory_nominations", rank_only):
            self.verify_failure("test_automatic_memory_interleaves_sources_without_changing_explicit_ranks",
                                "Long ranges must share selector positions with other ranked sources",
                                check="ticket-path", owner="NativeProviderTicketTest")

        def practice_sides_only(ranking, considered, further=None):
            sides = [dict(hit, origin=None) for hit in ranking]
            for hit, row in nominate(sides, considered):
                original = ranking[hit["rank"]-1]
                row["origin"] = original.get("origin")
                yield original, row
            if further:
                yield from nominate(ranking, considered, further)

        with patch.object(_recall, "_memory_nominations", practice_sides_only):
            self.verify_failure("test_ranked_origins_share_automatic_memory_across_crowded_practices",
                                "Repeated practices must share selector positions with unseen ranked origins",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_dropping_pending_range_notifications_fails_the_provider_gate(self):
        from ai_new.modules.agent.todos.private import _context
        with patch.object(_context, "_memory_notice", return_value=None):
            self.verify_failure("test_partial_user_index_shows_the_pending_count_and_can_read_an_unindexed_range",
                                "A partial search must identify the pending practice without decoding its source",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_ignoring_foreground_embeddings_fails_the_vector_gate(self):
        from contextlib import nullcontext
        from ai_new.modules.agent_common.runtime.private._core import Runtime
        with patch.object(Runtime, "foreground_embedding", side_effect=lambda endpoint: nullcontext()):
            self.verify_failure("test_foreground_embedding_priority_rotates_sessions_without_starving_pages",
                                "A waiting index must leave workers free for foreground requests",
                                check="vectors", owner="VectorIndexTest")

    def test_linear_range_order_fails_the_provider_gate(self):
        from ai_new.modules.agent.todos.private import _recall
        ranges = _recall._source_ranges
        with patch.object(_recall, "_source_ranges", lambda raw: sorted(ranges(raw))):
            self.verify_failure("test_partial_user_index_shows_the_pending_count_and_can_read_an_unindexed_range",
                                "Start from the original midpoint",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_lost_range_failure_or_owner_fence_fails_the_provider_gate(self):
        from ai_new.modules.agent_common.store.private._vectors import VectorIndex
        from ai_new.modules.agent_common.runtime.private._core import Runtime
        with patch.object(VectorIndex, "range_failed", return_value=None):
            self.verify_failure("test_live_range_failure_reaches_only_the_next_matching_replay",
                                "Only the next matching live Replay may acknowledge a failed page",
                                check="ticket-path", owner="NativeProviderTicketTest")
        with patch.object(Runtime, "cancel_index", return_value=None):
            self.verify_failure("test_lost_owner_stops_admitted_index_before_releasing_the_session",
                                "Loss of ownership must fence the active page",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_fixed_width_slicing_fails_the_memory_gate(self):
        from ai_new.modules.agent.todos.private import _recall

        def fixed_width(raw):
            width = _recall.policy.recall.digest_chars
            for offset in range(0, len(raw), width):
                yield offset, raw[offset:offset + width]

        with patch.object(_recall, "_source_ranges", fixed_width):
            self.verify_failure("test_natural_ranges_preserve_boundaries_and_literal_coordinates",
                                "Use natural boundaries and preserve original character offsets",
                                check="memory-sources", owner="MemorySourcesTest")

    def test_dropped_literal_hit_fails_the_memory_gate(self):
        from ai_new.modules.agent.todos.private import _memory_text
        lookup = _memory_text.lookup

        def omit(*args, **kwargs):
            result = lookup(*args, **kwargs)
            return result if kwargs["automatic"] else dict(total=0, matches=[])

        with patch.object(_memory_text, "lookup", omit):
            self.verify_failure("test_literal_memory_fields_survive_cold_search_and_fork",
                                "Literal search lost an original across passage boundaries",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_collapsing_equal_ranges_fails_the_memory_gate(self):
        from ai_new.modules.agent.todos.private import _recall
        build = _recall.memory_documents

        def collapse(*args, **kwargs):
            docs = build(*args, **kwargs)
            return {row["text"]: row for row in docs.values()}

        with patch.object(_recall, "memory_documents", collapse):
            self.verify_failure("test_literal_ranges_preserve_equal_and_similar_records_without_copying_continuations",
                                "Every independently authored range must survive indexing",
                                check="memory-sources", owner="MemorySourcesTest")

    def test_internal_receipt_fields_fail_the_memory_gate(self):
        from ai_new.modules.agent.todos.private import _content
        fields = _content._preview_fields

        def leak(receipt, arguments, data, raw):
            yield from fields(receipt, arguments, data, raw)
            yield "error", data["internal"]

        with patch.object(_content, "_preview_fields", leak):
            self.verify_failure("test_public_receipt_excludes_private_fields_and_replayed_sources",
                                "SAMPLE_PLAN", "Internal result field reached Memory",
                                check="memory-sources", owner="MemorySourcesTest")

    def test_missing_receipt_detail_fails_the_memory_provider_gate(self):
        from ai_new.modules.agent_common import llm
        encode = llm._encode_request

        def hide_result(ctx, payload, stream, cfg, **options):
            result = encode(ctx, payload, stream, cfg, **options)
            schema = payload.get("response_format", {}).get("json_schema", {})
            if stream and schema.get("name") == "memory_selection":
                wire = result["payload"]
                message, = wire["messages"]
                lines = message["content"].split("\n")
                wire["messages"] = [dict(message, content="\n".join(
                    line.replace("WARN841", "") if line.startswith('{"number":') else line for line in lines))]
            return result

        with patch.object(llm, "_encode_request", hide_result):
            self.verify_failure("test_memory_receipts_reach_provider_on_followup_and_rebuild_only_when_selected",
                                "Memory candidate omitted recorded detail 'WARN841'",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_provider_gate_catches_passive_and_missing_native_definitions(self):
        from ai_new.modules.agent_common import llm
        encode = llm._encode_request

        def mutate(ctx, payload, stream, cfg, **options):
            result = encode(ctx, payload, stream, cfg, **options)
            wire = result.get("payload", {})
            if not stream or not wire.get("tools"):
                return result
            tools = wire["tools"]
            names = {tool["function"]["name"] for tool in tools}
            issued = {call["function"]["name"] for message in wire["messages"]
                      for call in message.get("tool_calls", ())}
            if fault == "selected":
                extra = dict(name="fetch_url", parameters=dict(type="object", properties={}))
                wire["tools"] = [*tools, dict(type="function", function=extra)]
            elif fault == "reference":
                extra = dict(name="ticket_note", parameters=dict(type="object", properties={}))
                wire["tools"] = [*tools, dict(type="function", function=extra)]
            elif fault == "manager" and issued == {"means"} and "aa_report" in names:
                manager = dict(name="project_tool", parameters=dict(type="object", properties={}))
                wire["tools"] = [*tools, dict(type="function", function=manager)]
            elif fault == "recent" and "context" in names and "aa_report" not in names:
                stale = dict(name="aa_report", parameters=dict(type="object", properties={}))
                wire["tools"] = [*tools, dict(type="function", function=stale)]
            elif fault == "lookup" and "aa_report" in names:
                wire["tools"] = [tool for tool in tools if tool["function"]["name"] != "aa_report"]
                # Keep the placement list valid so the public menu check sees the omission.
                tail = [name for name in wire.pop("native_tail_tools", ()) if name != "aa_report"]
                if tail:
                    wire["native_tail_tools"] = tail
            elif fault == "signature":
                from copy import deepcopy
                wire["tools"] = deepcopy(tools)
                for tool in wire["tools"]:
                    fn = tool["function"]
                    if fn["name"] == "checklist":
                        forms = fn["parameters"]["anyOf"]
                        for form in forms:
                            if form["properties"]["action"]["enum"] == ["run"]:
                                form["required"].remove("index")
            return result

        directory = "test_selected_capabilities_and_note_indices_share_one_directory"
        lookup = "test_explicit_search_loads_its_hits_on_return_and_rebuild"
        with patch.object(llm, "_encode_request", mutate):
            for fault, case, evidence in (
                ("selected", directory, "Unexpected or missing schemas in the main request"),
                ("reference", directory, "Unexpected or missing schemas in the main request"),
                ("signature", directory, "Missing native indexed run signature"),
                ("manager", lookup, "The native menu must include the explicit search hits and exclude implied managers"),
                ("lookup", lookup, "The native menu must include the explicit search hits and exclude implied managers"),
                ("recent", lookup, "The next native menu must reflect only explicit lookups and active bindings"),
            ):
                with self.subTest(fault=fault):
                    self.verify_failure(case, evidence, check="ticket-path", owner="NativeProviderTicketTest")

    def test_extra_required_call_fails_the_optional_note_gate(self):
        from ai_new.modules.agent.todos.private import _context
        from ai_new.modules.agent_common import llm
        from _prompt_fixture import prompt
        encode = llm._encode_request

        def inject(ctx, payload, stream, cfg, **options):
            result = encode(ctx, payload, stream, cfg, **options)
            wire = result.get("payload", {})
            if stream and wire.get("tools"):
                fn = dict(name="extra_acknowledgment", parameters=dict(type="object", properties={}))
                wire["tools"] = [dict(type="function", function=fn), *wire["tools"]]
            return result

        with patch.object(llm, "_encode_request", inject):
            self.verify_failure("test_visible_notes_allow_direct_text_and_native_actions",
                                "Unexpected or missing schemas in the main request",
                                check="ticket-path", owner="NativeProviderTicketTest")

        blocks = _context._note_blocks

        def omit_one_heading(matches):
            for match, note in blocks(matches):
                yield match, note.replace(prompt("recall.ranked"), "") if match["index"] == 2 else note

        with patch.object(_context, "_note_blocks", omit_one_heading):
            self.verify_failure("test_visible_notes_allow_direct_text_and_native_actions",
                                "Each automatic Note needs its own guidance and ordered questions",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_delivering_bare_parameter_lists_fails_the_correction_gate(self):
        from ai_new.modules.agent.todos.private import _format
        with patch.object(_format, "_argument_list", return_value=False):
            self.verify_failure("test_bare_parameter_lists_return_for_correction_before_native_delegation",
                                "Bare parameter lists must stay with the caller until a native submission",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_echoing_rejected_reply_text_fails_the_correction_gate(self):
        from ai_new.modules.agent.todos.private import _execute
        rejection = _execute.rejection

        def echo(*args, **kwargs):
            diagnostic = rejection(*args, **kwargs)
            diagnostic.pop("submitted_text", None)
            return diagnostic

        with patch.object(_execute, "rejection", echo):
            self.verify_failure("test_bare_call_correction_keeps_delimiters_in_the_native_template",
                                "A correction must omit the rejected reply text",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_root_only_delegation_guidance_fails_the_recursive_provider_gate(self):
        from ai_new.modules.agent.todos.private import _contract
        assemble = _contract.assemble

        def root_only(facts, values):
            if facts.get("child"):
                facts = dict(facts, organize=False)
            return assemble(facts, values)

        with patch.object(_contract, "assemble", root_only):
            self.verify_failure("test_recursive_delegation_survives_direct_tool_use_and_each_return",
                                "Unexpected delegation guidance for child with todo available=True",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_missing_step_ids_hidden_by_a_title_error_fail_the_native_gate(self):
        from ai_new.modules.agent.todos.private import _contract, _flat
        original = _flat._check_columns

        def titles_first(args):
            if "steps" in args and "step_ids" not in args:
                raise ValueError(_contract.text("flat", "focus"))
            original(args)

        with patch.object(_flat, "_check_columns", titles_first):
            self.verify_failure("test_native_method_column_diagnostics_and_corrected_retry",
                                "The correction must distinguish an omitted column from an empty list",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_unclosed_caller_quote_and_premature_retry_reply_fail_the_provider_gate(self):
        from ai_new.modules.agent.todos.private import _contract
        annotated = _contract.annotated
        assemble = _contract.assemble

        def leave_open(group, key, fields, **values):
            text, spans = annotated(group, key, fields, **values)
            if (group, key) == ("checklist_run", "scope"):
                span, = spans
                text = text[:span["start"] + span["length"]]
            return text, spans

        def release_on_retry(facts, values):
            if facts.get("pending_native") and facts.get("rejected"):
                facts = dict(facts, native=True)
            return assemble(facts, values)

        with patch.object(_contract, "annotated", leave_open):
            self.verify_failure("test_explicit_checklist_fields_and_note_questions_survive_recovery_and_fork",
                                "Close the caller's background before the active step",
                                check="ticket-path", owner="NativeProviderTicketTest")
        with patch.object(_contract, "assemble", release_on_retry):
            self.verify_failure("test_recovered_retry_allows_a_new_operation_without_confirmation",
                                "A retry correction cannot release a pending return",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_leaking_root_authority_or_losing_the_active_step_fails_the_provider_gate(self):
        from ai_new.modules.agent.todos.private import _contract, _execute
        environment = _execute.environment
        assemble = _contract.assemble

        async def grant_root(ctx, rec, policy, number, frame):
            return await environment(ctx, rec, policy, number, {})

        def omit_step(facts, values):
            return assemble(dict(facts, parent_step=False), values)

        for owner, key, fault, message in (
            (_execute, "environment", grant_root, "Non-root request offered ticket closure"),
            (_contract, "assemble", omit_step, "Active step must follow its delegated descendants only"),
        ):
            with self.subTest(key=key), patch.object(owner, key, fault):
                self.verify_failure("test_only_root_can_close_while_steps_and_children_can_deliver",
                                    message, check="ticket-path", owner="NativeProviderTicketTest")

    def test_expanding_the_bound_reader_fails_the_provider_gate(self):
        from ai_new.modules.agent.todos.private import _schema
        original = _schema.disclose

        def broaden(spec, requested=(), **options):
            if spec["name"] == "checklist" and requested == ["open"]:
                options["explicit"] = True
            return original(spec, requested, **options)

        with patch.object(_schema, "disclose", broaden):
            self.verify_failure("test_step_and_delegated_method_receipt_offer_only_the_bound_actions",
                                "Reader expanded unrelated Checklist operations",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_lost_failure_entries_and_stale_entry_references_fail_the_provider_gate(self):
        from ai_new.modules.agent.todos.private import _execute, _schema

        with patch.object(_schema, "issued_entries", return_value=()):
            self.verify_failure("test_failed_operation_keeps_only_its_issued_entry_on_recovery_correction_and_rebuild",
                                "The failed operation lost or expanded its issued entry actions",
                                check="ticket-path", owner="NativeProviderTicketTest")
        with patch.object(_execute, "entry_signature", return_value="unchanged"):
            self.verify_failure("test_automatic_context_reference_requires_explicit_lookup",
                                "Stale entry reference survived a changed brief",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_reusing_the_retired_todo_identity_fails_the_handoff_gate(self):
        from ai_new.modules.agent.todos.private import _frames
        successor = _frames.successor

        def reuse(frame, assignment, number):
            return dict(successor(frame, assignment, number), todo_id=frame["todo_id"])

        with patch.object(_frames, "successor", reuse):
            self.verify_failure("test_root_handoffs_replace_the_frame_keep_files_and_recall_only_new_fields",
                                "Every handoff needs a new Todo identity",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_losing_the_explicit_lookup_tail_fails_the_provider_gate(self):
        from ai_new.modules.agent.todos.private import _inputs

        with patch.object(_inputs, "resident_tail_tools", return_value=[]):
            self.verify_failure("test_automatic_context_reference_requires_explicit_lookup",
                                "The resident lost the task prefix during tool lookup",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_losing_an_opened_note_fails_the_provider_gate(self):
        from ai_new.modules.agent.todos.private import _execute
        with patch.object(_execute, "opened_notes", return_value=[]):
            self.verify_failure("test_opened_note_keeps_its_index_on_return_and_rebuild",
                                "Missing explicitly opened Note on return",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_nested_catalog_arguments_fail_the_provider_gate(self):
        from ai_new.modules.agent.todos.private import _schema
        native = _schema.native_signatures

        def mutate(specs):
            tools = native(specs)
            for item in tools:
                if item["function"]["name"] == "exec":
                    params = item["function"]["parameters"]
                    params["properties"]["argv"]["items"] = dict(type="array", items=dict(type="string"))
            return tools

        with patch.object(_schema, "native_signatures", mutate):
            self.verify_failure("test_every_registered_native_form_has_only_scalar_or_vector_arguments",
                                "Nested or unconstrained native parameter exec.argv[]",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_nested_wire_arguments_fail_even_with_a_flat_catalog(self):
        from ai_new.modules.agent_common import llm
        encode = llm._encode_request

        def mutate(ctx, payload, stream, cfg, **options):
            result = encode(ctx, payload, stream, cfg, **options)
            wire = result.get("payload", {})
            if stream and wire.get("tools"):
                from copy import deepcopy
                wire["tools"] = deepcopy(wire["tools"])
                for item in wire["tools"]:
                    if item["function"]["name"] == "todo":
                        fields = item["function"]["parameters"]["properties"]
                        fields["goal"] = dict(type="object", properties=dict(goal=dict(type="string")))
            return result

        with patch.object(llm, "_encode_request", mutate):
            self.verify_failure("test_native_provider_preserves_optional_notes_through_recovery_and_fork",
                                "Nested or unconstrained native parameter todo.goal",
                                check="ticket-path", owner="NativeProviderTicketTest")

    def test_restoring_the_entire_previous_menu_fails_the_correction_gate(self):
        from ai_new.modules.agent.todos.private import _execute
        with patch.object(_execute, "correction_tools", lambda previous, granted, calls: previous):
            self.verify_failure("test_repeated_action_rejections_keep_only_current_grants_and_named_tools",
                                "Unexpected correction menu in practice 4", "context",
                                check="ticket-path", owner="OptionalNoteTest")

    def test_line_clipping_fails_the_assignment_range_check(self):
        from ai_new.modules.agent.todos.private import _context
        project = _context.assignment_excerpt

        def clip(text, part):
            excerpt, spans = project(text, part)
            return excerpt.split("\n", 1)[0], spans

        with patch.object(_context, "assignment_excerpt", clip):
            self.verify_failure("test_multiline_assignment_excerpts_keep_configured_edges_and_source_offsets",
                                "Assignment excerpt differs from the configured character ranges.",
                                check="todo-format", owner="TodoToolSuggestionTest")

    def test_detached_checkpoint_fallback_fails_the_selected_revision_check(self):
        from contextlib import closing
        import sqlite3
        from ai_new.modules.agent_common.store.private._journal import Journal

        name = "test_missing_historical_rows_cannot_use_the_current_revision"
        read, available = Journal.read, Journal.available
        substituted, admitted = set(), set()

        def substitute(log, bucket, key=None):
            rows = read(log, bucket, key)
            if bucket == "decision" and not rows:
                rows = read(log, "detached", key)
                if rows:
                    substituted.add(bucket)
            if bucket == "ticket" and key is None and "state" not in rows:
                rows.update(read(log, "detached", "state"))
                if "state" in rows:
                    substituted.add(bucket)
            return rows

        def admit_detached(log, payload):
            # Simulate the same namespace error in the independent admission lookup.
            # Check the real anchors on an isolated copy. Never change the source journal.
            waiting = payload.get("waiting")
            if waiting is None or not read(log, "detached"):
                return available(log, payload)
            with TemporaryDirectory() as directory:
                shadow = Journal(Path(directory), payload["ref"])
                moved = set()
                with closing(sqlite3.connect(log.path)) as source, closing(sqlite3.connect(shadow.path)) as db:
                    source.backup(db)
                    with db:
                        for bucket, key in (("decision", str(waiting)), ("ticket", "state")):
                            if db.execute("UPDATE rows SET bucket=? WHERE bucket='detached' AND name=? AND rev=?",
                                          (bucket, key, log.revision)).rowcount:
                                moved.add(bucket)
                accepted = available(shadow, payload)
                if accepted:
                    admitted.update(moved)
                return accepted

        with patch.object(Journal, "read", substitute):
            # A faulty read alone cannot satisfy the independent commit check.
            row, = [row for row in agent_test.checks() if row["id"] == "ticket-execution"]
            output = StringIO()
            with redirect_stdout(output):
                result = agent_test._run(row, [name])
            self.assertIsNotNone(result, output.getvalue())
            self.assertEqual((result.testsRun, result.failed), (1, False), output.getvalue())
            self.assertEqual(substituted, {"decision"})
            substituted.clear()
            with patch.object(Journal, "available", admit_detached):
                self.verify_failure(name, "Fork accepted missing decision", "Fork accepted missing ticket")
            self.assertEqual(admitted, {"decision", "ticket"})
            self.assertEqual(substituted, admitted)

    def test_reordered_step_replies_fail_at_the_callers_request(self):
        from ai_new.modules.agent.todos.private import _frames
        collect = _frames.checklist_output

        def reverse(ctx, frame):
            return collect(ctx, dict(frame, returns=list(reversed(frame["returns"]))))

        with patch.object(_frames, "checklist_output", reverse):
            self.verify_failure("test_one_revision_through_run_recovery_and_forks",
                                "Initiating Checklist call collected replies out of order")


class GateFeedback(unittest.TestCase):
    def setUp(self):
        self.fixture = ModuleType("_feedback_probe")
        self.manifest = Path(self.enterContext(TemporaryDirectory())) / "checks.yaml"
        self.enterContext(patch.object(agent_test, "CHECKS", self.manifest))
        self.coverage = self.enterContext(patch.object(agent_test, "repository_issues", return_value=[]))
        self.snapshot = self.enterContext(patch.object(agent_test, "source_snapshot", return_value={}))
        self.enterContext(patch.dict(sys.modules, {self.fixture.__name__: self.fixture}))
        self.row = dict(id="probe", module=self.fixture.__name__, title="Probe", kind="unit",
                        demands=["ticket-run", "todo-prompt"], expect="Group expectation",
                        on_failure="Group location", forbidden_fix="Group boundary", cases=[])
        self.rows = [self.row]
        self.calls = []

    def test_preflight_cannot_be_disabled_by_removing_its_own_entry(self):
        self.suite(test_ok=lambda case: self.calls.append(case.id()))
        self.coverage.side_effect = lambda rows: list(agent_test.coverage_issues(
            rows, {self.fixture.__name__, "test_discovery"}, {"todo-infer"}, {"slots": {"assembled": "preparing"}}))
        for args in ((), ("--only", "probe"), ("--inspect-demand", "ticket-run")):
            with self.subTest(args=args):
                code, output = self.cli(*args)
                self.assertEqual(code, 2, output)
                for fragment in ("test_discovery has 0", "todo-infer", "assembled", "Expected", "Avoid", "test_start.py"):
                    self.assertIn(fragment, output)
        self.assertEqual(self.calls, [])

    def test_required_case_needs_an_executed_assertion_and_its_declared_events(self):
        from ai_new.modules.agent.todos.private import _frames
        from _prompt_fixture import bind_case

        def probe(case):
            bind_case(case)
            frame = _frames.create(dict(input="assignment"))
            _frames.transition(frame, "assembled")
            case.assertEqual(frame["state"], "preparing")

        self.suite(test_probe=probe, setUp=lambda case: case.assertTrue(True))
        link = dict(test="test_probe", demands=["ticket-run"], asserts="Enter preparation.", observes=["slots.assembled"])
        self.row["cases"] = [link]
        self.assertEqual(self.cli()[0], 0)
        apply = _frames.transition

        def change_target(frame, event, **details):
            target = apply(frame, event, **details)
            frame["events"][-1]["target"] = "different"
            return target

        with patch.object(_frames, "transition", change_target):
            code, text = self.cli()
        self.assertEqual(code, 1, text)
        for fragment in ("different", "preparing", "Inspect the frame transition", "Enter preparation."):
            self.assertIn(fragment, text)
        link["observes"] = ["preparing.request"]
        code, text = self.cli("--only", "probe", "--case", "test_probe")
        self.assertEqual(code, 1, text)
        for fragment in ("Missing frame events ['preparing.request']", "Observed ['slots.assembled']", "Enter preparation.",
                         "Group boundary", "test_start.py --only probe --case Probe.test_probe"):
            self.assertIn(fragment, text)
        del link["observes"]
        self.fixture.Probe.test_probe = lambda case: None
        code, text = self.cli()
        self.assertEqual(code, 1, text)
        self.assertIn("No unittest assertion ran", text)

    def test_context_assertions_require_a_successful_exit(self):
        def unused(case):
            case.assertRaises(ValueError)
            case.assertRaisesRegex(ValueError, "number")
            case.assertLogs()
            case.assertNoLogs()
            case.assertWarns(RuntimeWarning)

        def failed(case):
            try:
                with case.assertRaises(ValueError):
                    pass
            except AssertionError:
                pass

        def interrupted(case):
            try:
                with case.assertLogs():
                    raise RuntimeError("interrupted")
            except RuntimeError:
                pass

        def completed(case):
            with case.assertRaises(ValueError) as caught:
                raise ValueError("number")
            if str(caught.exception) != "number":
                case.fail("Lost the original context result")

        def logged(case):
            with case.assertLogs("probe") as records:
                logging.getLogger("probe").warning("warning")
            if records.output != ["WARNING:probe:warning"]:
                case.fail("Lost the recorded log message")

        for method in (unused, failed, interrupted):
            with self.subTest(method=method.__name__):
                self.suite(test_case=method)
                self.row["cases"][0]["asserts"] = "Check the observed failure."
                code, text = self.cli()
                self.assertEqual(code, 1, text)
                for detail in ("No unittest assertion ran", "Check the observed failure.", "Group boundary",
                               "test_start.py --only probe --case Probe.test_case"):
                    self.assertIn(detail, text)
        for method in (completed, logged, lambda case: case.assertRaises(ValueError, int, "invalid")):
            with self.subTest(method=method.__name__):
                self.suite(test_case=method)
                code, text = self.cli()
                self.assertEqual(code, 0, text)

    def test_frame_continuity_catches_dynamic_alias_writes_and_allows_request_rewind(self):
        from ai_new.modules.agent.todos.private import _frames
        from _prompt_fixture import bind_case

        def choose():
            return "waiting_model"

        def f(a):
            a["state"] = choose()

        def probe(case):
            bind_case(case)
            # Same path, distinct objects. Both source states accept block.
            first = _frames.create(dict(input="first"))
            second = _frames.create(dict(input="second"))
            _frames.transition(first, "assembled")
            _frames.take_events(first, {})
            _frames.transition(second, "assembled")
            _frames.transition(second, "request", practice=3)
            _frames.rewind_request(second, 3)
            _frames.transition(second, "request", practice=3)
            _frames.block(dict(stack=[second]))
            if mutation in {"between", "caught"}:
                f(first)
            if mutation == "caught":
                try:
                    _frames.block(dict(stack=[first]))
                except AssertionError:
                    first["state"] = "preparing"
            _frames.block(dict(stack=[first]))
            case.assertEqual(first["state"], second["state"])
            if mutation == "tail":
                f(second)

        self.suite(test_probe=probe)
        self.row["cases"] = [dict(test="test_probe", demands=["ticket-run"], asserts="Preserve frame ownership.",
                                  observes=["slots.assembled", "preparing.request", "waiting_model.block"])]
        mutation = None
        code, text = self.cli()
        self.assertEqual(code, 0, text)
        for mutation, expected in (("between", "Expected 'preparing' after slots.assembled"),
                                   ("caught", "Expected 'preparing' after slots.assembled"),
                                   ("tail", "Expected 'blocked' after waiting_model.block")):
            with self.subTest(mutation=mutation):
                code, text = self.cli("--only", "probe")
                self.assertEqual(code, 1, text)
                for fragment in (expected, "Observed 'waiting_model'", "Preserve frame ownership.",
                                 "Group boundary", "test_start.py --only probe --case Probe.test_probe"):
                    self.assertIn(fragment, text)
        mutation = None
        rewind = _frames.rewind_request

        def wrong_rewind(frame, number):
            rewind(frame, number)
            f(frame)

        with patch.object(_frames, "rewind_request", wrong_rewind):
            code, text = self.cli()
        self.assertEqual(code, 1, text)
        self.assertIn("Expected rewind of request 3", text)

    def test_changed_source_invalidates_the_final_result(self):
        directory = self.manifest.parent / "source"
        directory.mkdir()
        rules_path = directory / "rules.yaml"
        rules_path.write_text("version: original")

        def change_source(case):
            rules_path.write_text("version: changed")
            (directory / "new.py").write_text("pass")
            case.assertEqual(rules_path.read_text(), "version: changed")

        self.snapshot.side_effect = lambda root: source_snapshot(directory)
        self.suite(test_change=change_source)
        code, text = self.cli("--only", "probe")
        self.assertEqual(code, 1, text)
        self.assertIn("failed ['source-stability']", text.splitlines()[-1])
        for fragment in ("rules.yaml", "new.py", "Expected", "Inspect", "Avoid", "test_start.py --only probe"):
            self.assertIn(fragment, text)

    def suite(self, name="Probe", **methods):
        methods["__module__"] = self.fixture.__name__
        setattr(self.fixture, name, type(name, (unittest.TestCase,), methods))
        self.bind_fixture()

    def bind_fixture(self):
        suite = unittest.TestLoader().loadTestsFromModule(self.fixture)
        self.row["cases"] = [dict(test=case.id(), demands=["ticket-run"], asserts="Required evidence")
                             for case in agent_test.iter_tests(suite)]

    def record_call(self, case):
        self.calls.append(case.id())
        case.assertEqual(type(case).__module__, self.fixture.__name__)

    def cli(self, *args, **settings):
        self.manifest.write_text(yaml.safe_dump(dict(checks=self.rows, **settings)), encoding="utf-8")
        output = StringIO()
        with redirect_stdout(output), redirect_stderr(output):
            code = test_start.main(args)
        return code, output.getvalue()

    def parallel_probe(self):
        # Spawned workers need an importable suite. Exclusive records also detect duplicate execution.
        directory = self.manifest.parent
        name = "_parallel_probe"
        self.enterContext(patch.object(sys, "path", [str(directory), *sys.path]))
        (directory / f"{name}.py").write_text("""
import os
from pathlib import Path
import sys
import time
import unittest
from hive_policy import policy

root = Path(__file__).parent
if (root / "block-import").exists():
    raise RuntimeError("worker import failed")

class Probe(unittest.TestCase):
    def setUp(self):
        with (root / self._testMethodName).open("x") as record:
            record.write(str(os.getpid()))

    def meet(self, other):
        deadline = time.monotonic() + policy.acceptance.process_seconds
        while not (root / other).exists() and time.monotonic() < deadline:
            time.sleep(policy.acceptance.probe_interval)
        self.assertTrue((root / other).exists(), "No overlapping peer")

    def test_first(self):
        self.meet("test_second")
        print("first stdout")

    def test_second(self):
        self.meet("test_first")
        print("second stderr", file=sys.stderr)

    def test_a_fail(self):
        self.meet("test_c_pass")
        self.fail("late failure")

    def test_b_skip(self):
        self.skipTest("fixture unavailable")

    def test_c_pass(self):
        self.assertTrue((root / "test_c_pass").exists())

    def test_d_empty(self):
        pass
""", encoding="utf-8")
        self.fixture = import_module(name)
        self.row.update(module=name, parallel=True)
        self.bind_fixture()
        return directory

    def test_parallel_selection_overlaps_in_distinct_processes(self):
        directory = self.parallel_probe()
        with patch.object(test_start, "smoke", return_value=[]) as smoke:
            code, text = self.cli("--only", "probe", "--case", "test_second", "--case", "test_first",
                                  "--jobs", "3", "--smoke", jobs=1)
        self.assertEqual(code, 0, text)
        records = {path.name: int(path.read_text()) for path in directory.glob("test_*")}
        self.assertEqual(set(records), {"test_first", "test_second"}, text)
        self.assertEqual(len({os.getpid(), *records.values()}), 3, records)
        self.assertIn("2 cases in up to 2 worker processes", text)
        self.assertLess(text.index("first stdout"), text.index("second stderr"), text)
        self.assertIn("1 checks, 2 unittest cases, 0 skipped, smoke PASS, browser not run, failed []",
                      text.splitlines()[-1])
        smoke.assert_called_once_with()
        self.assertEqual(self.snapshot.call_count, 2)

    def test_parallel_failures_keep_discovery_order_evidence_and_totals(self):
        self.parallel_probe()
        # With two workers, B finishes before C can release A.
        selection = ["--only", "probe", "--case", "test_a_fail", "--case", "test_b_skip",
                     "--case", "test_d_empty", "--case", "test_c_pass"]
        code, text = self.cli(*selection, jobs=2)
        self.assertEqual(code, 1, text)
        self.assertIn("4 cases in up to 2 worker processes", text)
        self.assertEqual(text.count("test_start.py " + " ".join(selection) + " --jobs 2"), 1, text)
        self.assertIn("1 checks, 4 unittest cases, 1 skipped, smoke not run, browser not run, failed ['probe']",
                      text.splitlines()[-1])
        for fragment in ("late failure", "Skipped. fixture unavailable", "No unittest assertion ran"):
            self.assertIn(fragment, text)
        reports = text.split("FAIL case")[1:]
        self.assertEqual(len(reports), 3, text)
        for report, case in zip(reports, ("test_a_fail", "test_b_skip", "test_d_empty"), strict=True):
            for fragment in ("Required evidence", "Group location", "Group boundary",
                             f"test_start.py --only probe --case Probe.{case}"):
                self.assertIn(fragment, report)

    def test_worker_import_failure_cannot_credit_unexecuted_cases(self):
        directory = self.parallel_probe()
        (directory / "block-import").touch()
        code, text = self.cli("--only", "probe", "--case", "test_first", "--case", "test_second", jobs=2)
        self.assertEqual(code, 1, text)
        self.assertIn("worker import failed", text)
        self.assertIn("0 unittest cases, 0 skipped", text.splitlines()[-1])
        self.assertIn("failed ['probe']", text.splitlines()[-1])
        for case in ("test_first", "test_second"):
            self.assertIn(f"test_start.py --only probe --case Probe.{case}", text)
        self.assertEqual(list(directory.glob("test_*")), [])

    def test_parallel_opt_in_and_serial_overrides_preserve_local_execution(self):
        self.suite(test_first=lambda case: self.record_call(case), test_second=lambda case: self.record_call(case))
        for enabled, jobs, args in ((False, 2, ["--jobs", "2"]), (True, 2, ["--jobs", "1"]), (True, 1, []),
                                    (True, 2, ["--case", "test_first"])):
            with self.subTest(enabled=enabled, jobs=jobs, args=args):
                self.row["parallel"] = enabled
                self.calls.clear()
                code, text = self.cli("--only", "probe", *args, jobs=jobs)
                self.assertEqual(code, 0, text)
                wanted = ["test_first"] if "--case" in args else ["test_first", "test_second"]
                self.assertEqual(self.calls, [f"_feedback_probe.Probe.{name}" for name in wanted])

    def test_invalid_parallel_settings_and_mode_conflicts_block_execution(self):
        self.suite(test_first=lambda case: self.record_call(case), test_second=lambda case: self.record_call(case))
        self.row["parallel"] = True
        for settings in ({}, {"jobs": True}, {"jobs": 0}, {"jobs": -1}, {"jobs": "2"}):
            with self.subTest(settings=settings):
                code, text = self.cli("--only", "probe", **settings)
                self.assertEqual(code, 2, text)
                self.assertIn("jobs", text)
        for args in (("--jobs", "0"), ("--jobs", "-1"), ("--jobs", "2", "--inspect-demand", "ticket-run")):
            code, text = self.cli(*args, jobs=2)
            self.assertEqual(code, 2, text)
        with patch("ai_new.modules.agent_test.private._benchmark.main") as benchmark:
            code, text = self.cli("--jobs", "2", "--benchmark", "unused.json", "--base-url", "https://example.org",
                                  "--project", "probe", "--profile", "pc", "--results", "unused-results.json", jobs=2)
            self.assertEqual(code, 2, text)
            benchmark.assert_not_called()
        with patch.object(agent_test, "ProcessPoolExecutor", side_effect=ValueError("platform worker limit")):
            code, text = self.cli("--only", "probe", "--jobs", "2", jobs=1)
        self.assertEqual(code, 1, text)
        for message in ("platform worker limit", "Reduce --jobs", "test_start.py --only probe --jobs 2"):
            self.assertIn(message, text)
        for invalid in (dict(parallel="false"), dict(parallel=True, browser=True)):
            self.row.update(invalid)
            code, text = self.cli("--only", "probe", jobs=2)
            self.assertEqual(code, 2, text)
            self.assertIn("parallel", text)
        self.assertEqual(self.calls, [])

    def test_subtests_keep_diff_and_case_guidance_once(self):
        def mismatch(case):
            with case.subTest(stage="write"):
                for name in ("first", "second"):
                    with case.subTest(name=name):
                        case.assertEqual("actual\nbody", "wanted\nbody")

        self.suite(test_compare=mismatch)
        self.row["cases"] = [dict(test="test_compare", demands=["ticket-run"], asserts="Case expectation",
                                  on_failure="Case location", forbidden_fix="Case boundary")]
        code, text = self.cli()
        self.assertEqual(code, 1, text)
        for fragment in ("Probe.test_compare", "stage='write'", "name='first'", "name='second'",
                         "- actual", "+ wanted", "Case location", "Case boundary", "ticket-run",
                         "-B test_start.py --only probe --case Probe.test_compare"):
            self.assertIn(fragment, text)
        self.assertEqual(text.count("Traceback (most recent call last)"), 2)
        self.assertEqual(text.count("Case expectation"), 1)
        self.assertNotIn("todo-prompt", text)
        self.assertNotIn("Group", text)
        self.assertLess(text.index("AssertionError"), text.index("Traceback"))

    def test_errors_keep_case_demands_and_inherit_repair_guidance(self):
        def broken(case):
            self.calls.append(case.id())
            raise RuntimeError("original cause")

        self.suite(test_one=broken, test_two=broken)
        self.row["cases"][0]["asserts"] = "One expectation"
        code, text = self.cli("--only", "probe")
        self.assertEqual(code, 1, text)
        self.assertEqual(len(self.calls), 2)
        for fragment in ("One expectation", "Required evidence", "Group location", "Group boundary",
                         "Affected demands", "ticket-run", "RuntimeError: original cause", "Traceback"):
            self.assertIn(fragment, text)
        self.assertNotIn("Suite only", text)
        self.assertNotIn("todo-prompt", text)
        repeat = next(line for line in text.splitlines() if " --case Probe.test_two" in line)
        self.calls.clear()
        self.assertEqual(self.cli(*repeat.split("test_start.py ")[1].split())[0], 1)
        self.assertEqual(self.calls, ["_feedback_probe.Probe.test_two"])

    def test_only_unique_selected_cases_run(self):
        def collect(case):
            self.record_call(case)

        self.suite(test_shared=collect, test_distinct=collect)
        self.suite("Other", test_shared=collect)
        for selectors, reason in ((["missing"], "No discovered case"), (["test_shared"], "Ambiguous"),
                                  (["test_distinct", "Probe.test_distinct"], "Duplicate")):
            with self.subTest(selectors=selectors):
                args = [arg for selector in selectors for arg in ("--case", selector)]
                code, text = self.cli("--only", "probe", *args)
                self.assertNotEqual(code, 0)
                self.assertIn(reason, text)
        self.assertEqual(self.cli("--case", "test_distinct")[0], 2)
        self.assertEqual(self.calls, [])
        self.assertEqual(self.cli("--only", "probe", "--case", "Probe.test_shared", "--case", "test_distinct")[0], 0)
        self.assertCountEqual(self.calls, ["_feedback_probe.Probe.test_shared", "_feedback_probe.Probe.test_distinct"])

    def test_async_cases_cannot_pass_without_execution(self):
        async def probe(case):
            self.calls.append(case.id())
            case.fail("executed failure")

        def fail_sync(case):
            case.fail("sync failure")

        self.suite(test_async=probe, test_sync=lambda case: self.record_call(case), test_fail=fail_sync)
        for args in ((), ("--only", "probe", "--case", "Probe.test_async")):
            code, text = self.cli(*args)
            self.assertEqual(code, 1, text)
            for phrase in ("will not await", "IsolatedAsyncioTestCase", "Expected", "Inspect", "Avoid",
                           "--only probe --case _feedback_probe.Probe.test_async"):
                self.assertIn(phrase, text)
            self.assertNotIn("was never awaited", text)
        self.assertEqual(self.calls, [])
        self.assertEqual(self.cli("--only", "probe", "--case", "Probe.test_sync")[0], 0)
        code, text = self.cli("--only", "probe", "--case", "Probe.test_fail")
        self.assertEqual(code, 1, text)
        self.assertIn("in fail_sync", text)
        self.fixture.Probe = type("Probe", (unittest.IsolatedAsyncioTestCase,),
                                  dict(__module__=self.fixture.__name__, test_async=probe))
        self.bind_fixture()
        code, text = self.cli()
        self.assertEqual(code, 1, text)
        self.assertIn("executed failure", text)
        self.assertIn("in probe", text)
        self.assertEqual(self.calls, ["_feedback_probe.Probe.test_sync", "_feedback_probe.Probe.test_async"])

        async def stream(case):
            yield case.fail("unconsumed stream")

        async def nested(case):
            return probe(case)

        async def complete(case):
            self.record_call(case)

        self.calls.clear()
        for base in (unittest.TestCase, unittest.IsolatedAsyncioTestCase):
            methods = dict(test_deferred=lambda case: probe(case),
                           test_lazy=lambda case: (case.fail("unconsumed") for _ in range(1)),
                           test_expected=unittest.expectedFailure(lambda case: probe(case)),
                           test_stream=lambda case: stream(case))
            if base is unittest.IsolatedAsyncioTestCase:
                methods.update(test_nested=nested, test_complete=complete)
            self.fixture.Probe = type("Probe", (base,), dict(__module__=self.fixture.__name__, **methods))
            self.bind_fixture()
            with self.subTest(runner=base.__name__), warnings.catch_warnings(record=True) as seen:
                warnings.simplefilter("always", RuntimeWarning)
                code, text = self.cli("--only", "probe")
                self.assertEqual(code, 1, text)
                for name in sorted(methods.keys() - {"test_complete"}):
                    reason = "returned a generator" if name in ("test_lazy", "test_stream") else "returned an awaitable"
                    self.assertIn(f"--only probe --case Probe.{name}", text)
                    case = self.fixture.Probe(name)
                    result = agent_test.GateResult()
                    case.run(result)
                    self.assertFalse(result.passed)
                    self.assertIn(reason, "\n".join(result.problems(set())[case.id()]))
                    self.assertNotIn("_callTestMethod", vars(case))
                self.assertFalse([w for w in seen if "was never awaited" in str(w.message)])
        self.assertEqual(self.calls, ["_feedback_probe.Probe.test_complete"])

    def test_required_skip_never_passes_beside_a_success(self):
        def skip(case):
            raise unittest.SkipTest("fixture unavailable")

        def partial(case):
            with case.subTest(step="lookup"):
                case.assertIs(self.fixture.Probe, type(case))
            with case.subTest(step="open"):
                skip(case)

        self.suite(test_pass=lambda case: self.record_call(case), test_skip=skip, test_partial=partial)
        self.suite("Blocked", setUpClass=classmethod(skip), test_blocked=lambda case: None)
        code, text = self.cli()
        self.assertEqual(code, 1, text)
        self.assertEqual(self.calls, ["_feedback_probe.Probe.test_pass"])
        self.assertNotIn("No unittest assertion ran", text)
        for name in ("test_skip", "test_partial", "test_blocked"):
            with self.subTest(name=name):
                for fragment in (name, "Required evidence", "fixture unavailable", "--case"):
                    self.assertIn(fragment, text)
        self.assertEqual(self.cli("--only", "probe", "--case", "test_skip")[0], 1)

    def test_unbound_sibling_or_repeated_discovery_blocks_selection(self):
        self.suite(test_ok=lambda case: self.record_call(case), test_new=lambda case: self.record_call(case))
        missing = self.row["cases"].pop(0)
        for args in ((), ("--only", "probe", "--case", "test_ok")):
            code, text = self.cli(*args)
            self.assertEqual(code, 1, text)
            for fragment in ("Unbound unittest", missing["test"], "Expected", "Inspect", "Avoid", "--only probe"):
                self.assertIn(fragment, text)
        self.row["cases"].append(missing)
        self.fixture.load_tests = lambda loader, suite, pattern: unittest.TestSuite([suite, suite])
        code, text = self.cli()
        self.assertEqual(code, 1, text)
        self.assertIn("Repeated unittest IDs", text)
        self.assertEqual(self.calls, [])

    def test_bad_manifest_and_loader_errors_are_actionable(self):
        self.suite(test_duplicate=lambda case: self.calls.append(case.id()))
        self.suite("Other", test_duplicate=lambda case: None)
        valid = self.row["cases"][0]
        for cases, reason in (
            ("test_typo", "must be a list"), ([None], "requires a case"), ([{}], ".test"),
            ([dict(test="x", assertz="typo")], "assertz"), ([dict(test="x", asserts=[])], ".asserts"),
            ([], "cannot be empty"), ([dict(test="x")], ".asserts"), ([dict(valid, asserts=" ")], ".asserts"),
            ([dict(test="x", asserts="Probe")], ".demands"), ([dict(valid, demands=[])], ".demands"),
            ([dict(valid, demands=["ticket-run"] * 2)], ".demands"),
            ([dict(valid, demands="ticket-run")], ".demands"),
            ([dict(valid, demands=["ticket-fork"])], "ticket-fork"),
            ([dict(valid, test="missing", asserts="Lost expectation")], "Lost expectation"),
            ([dict(valid, test="test_duplicate")], "Ambiguous case"),
            ([valid, dict(valid, test="Other.test_duplicate")], "Duplicate case binding"),
        ):
            with self.subTest(cases=cases):
                self.row["cases"] = cases
                code, text = self.cli()
                self.assertNotEqual(code, 0, text)
                self.assertIn(reason, text)
                self.assertIn("checks.yaml", text)
        self.row.update(module="_absent_probe_module", cases=[valid])
        code, text = self.cli()
        self.assertEqual(code, 1)
        self.assertIn("ModuleNotFoundError", text)
        self.assertIn("--only probe", text)
        self.assertEqual(self.calls, [])

    def test_inspection_reads_only_declared_links(self):
        self.row["cases"] = [dict(test="test_mapped", demands=["ticket-run"], asserts="Explicit expectation")]
        self.rows.append(dict(self.row, id="broad", demands=["ticket-run", "todo-infer"],
                              cases=[dict(test="test_other", demands=["todo-infer"], asserts="Other expectation")]))
        with patch.object(unittest.TestLoader, "loadTestsFromName", side_effect=AssertionError), \
                patch.object(test_start, "smoke") as smoke, patch.object(test_start, "browser") as browser:
            code, text = self.cli("--inspect-demand", "ticket-run")
            self.assertEqual(code, 0)
            for fragment in ("no tests run", "Explicit expectation", "--only probe --case test_mapped",
                             "Suite only [broad]", "--only broad"):
                self.assertIn(fragment, text)
            self.assertNotIn("test_other", text)
            self.assertIn("No explicit case mapping", self.cli("--inspect-demand=todo-prompt")[1])
            for args in (["--only", "probe"], ["--case", "test_mapped"], ["--smoke"], ["--browser"]):
                self.assertEqual(self.cli("--inspect-demand=ticket-run", *args)[0], 2)
            for name in ("ticket-fork", "unknown"):
                self.assertEqual(self.cli("--inspect-demand", name)[0], 2)
            smoke.assert_not_called()
            browser.assert_not_called()

    def test_browser_declaration_prints_a_runnable_command_and_separate_result(self):
        self.suite(test_ok=lambda case: self.record_call(case))
        self.row.update(browser=True, cases=[dict(test="test_ok", demands=["ticket-run"], asserts="Check dispatch.")])
        self.rows.append(dict(self.row, id="offline", browser=False))
        with patch.object(test_start, "browser") as browser, patch.object(test_start, "smoke") as smoke:
            browser.return_value = None
            for demand, selection in (("ticket-run", " --case test_ok"), ("todo-prompt", "")):
                code, text = self.cli("--inspect-demand", demand)
                self.assertEqual(code, 0, text)
                lines = [line for line in text.splitlines() if "test_start.py " in line]
                self.assertTrue(lines[0].endswith("--only probe" + selection + " --browser"), text)
                self.assertTrue(lines[1].endswith("--only offline" + selection), text)
            self.assertEqual(self.calls, [])
            code, text = self.cli("--only", "probe")
            self.assertEqual(code, 0, text)
            self.assertIn("unittest", text)
            self.assertIn("browser not run", text)
            browser.assert_not_called()
            code, text = self.cli(*lines[0].split("test_start.py ")[1].split())
            self.assertEqual(code, 0, text)
            browser.assert_called_once_with()
            smoke.assert_not_called()
            self.assertIn("browser PASS", text.splitlines()[-1])
            self.assertEqual(self.calls, ["_feedback_probe.Probe.test_ok"] * 2)
        self.row["browser"] = "false"
        code, text = self.cli("--inspect-demand", "ticket-run")
        self.assertEqual(code, 2)
        self.assertIn("probe.browser", text)

    def test_smoke_and_browser_failures_preserve_their_boundary(self):
        self.suite(test_ok=lambda case: self.record_call(case))
        with patch.object(test_start, "smoke", return_value=["missing bootstrap"]), \
                patch.object(test_start, "browser", side_effect=RuntimeError("browser error")):
            code, text = self.cli("--only", "probe", "--case", "test_ok", "--smoke", "--browser")
        self.assertEqual(code, 1)
        self.assertNotIn("failed []", text)
        self.assertIn("failed ['smoke', 'browser']", text.splitlines()[-1])
        for name in ("smoke", "browser"):
            self.assertIn(name + " FAIL", text.splitlines()[-1])
        for fragment in ("missing bootstrap", "RuntimeError: browser error", "Traceback", "agent_start.py",
                         "test_web_panel.py", "--only probe --case test_ok --smoke", "--only probe --case test_ok --browser"):
            self.assertIn(fragment, text)

    def test_extra_pass_does_not_clear_failed_unittest_or_other_checks(self):
        self.suite(test_ok=lambda case: self.record_call(case), test_failed=lambda case: case.fail("failed probe"))
        with patch.object(test_start, "smoke", return_value=[]), \
                patch.object(test_start, "browser", side_effect=RuntimeError("failed interaction")):
            code, text = self.cli("--only", "probe", "--smoke", "--browser")
        self.assertEqual(code, 1)
        last = text.splitlines()[-1]
        self.assertIn("failed ['probe', 'browser']", last)
        self.assertIn("smoke PASS", last)
        self.assertIn("browser FAIL", last)
