"""Exercise storage interleavings through local demands and a second node's RPC adapter."""
import asyncio
from contextvars import Context as IsolatedContext
import json
import os
from pathlib import Path
from unittest.mock import Mock, patch

from ai_new.modules.agent_common.boot.private._boot import Context, _build
from ai_new.modules.agent_common.store.private import _files, _remote
from ai_new.modules.agent_test.private.test_ticket_path import TicketFixture


class StorageMutations(TicketFixture):
    def setUp(self):
        super().setUp()
        self.invoke("projects-create", name="demo")
        self.intercept = None

        def connection():
            # Stub only the transport. Preserve the remote claim envelope, server
            # validation and response codec. Give the receiver its own call context.
            conn = Mock()

            def send(method, path, *, body, headers):
                data = json.loads(body)
                route, payload = data["route"], data["payload"]
                if self.intercept:
                    IsolatedContext().run(self.intercept, route, payload)
                result = IsolatedContext().run(self.ctx.node_rpc, route, payload)
                encoded = self.ctx.codec.yaml_encode_flow(dict(ok=True, result=result))
                conn.getresponse.return_value.status = 200
                conn.getresponse.return_value.read.return_value = encoded["text"].encode()

            conn.request.side_effect = send
            return conn

        self.enterContext(patch.object(_remote.Client, "_connection", side_effect=connection))
        with patch.dict(os.environ, AI_NEW_STORE_URL="http://127.0.0.1", AI_NEW_STORE_TOKEN="fixture",
                        AI_NEW_STORE_TLS_SHA256=""):
            self.peer = Context(Path.cwd())
            _build(self.peer, start_phase=False)
        self.addCleanup(self.peer.http.server_close)
        self.peer.runtime.dispatch = Mock(return_value=dict(ok=True))
        self.assertIsInstance(self.peer.storage, _remote.RemoteStorage)

    def remote(self, name, /, **args):
        return asyncio.run(self.peer.demand_engine.arun_callable(name, args))

    def test_schedule_reconciles_before_view_edit_and_cancel(self):
        self.peer.cluster.id = "schedule-peer"
        self.assertIsNotNone(self.peer.cluster.register())
        now = int(self.ctx.clock.now()["ts"])
        for node in (self.ctx, self.peer):
            node.cfg["llm"]["profiles"]["pc"] = dict(model="fixture")
            node.api.substitute("clock.now", lambda c, p: dict(ts=now, iso=c.clock.iso(now)))

        def lose_progress(route, payload):
            if route == "store.cas" and payload["path"].startswith("schedules/"):
                raise OSError("Lost progress write")

        for action in ("get", "cancel", "repeat", "save"):
            with self.subTest(action=action):
                ticket = self.invoke("ticket-create", project="demo", goal="Start")
                tid, owner = ticket["id"], ticket["pm"]
                self.steps = iter(["Original", "Follow-up"])
                self.ctx.runtime._run_demand("ticket-run", {"id": owner})
                self.ctx.runtime.dispatch.reset_mock()
                self.peer.runtime.dispatch.reset_mock()
                initial = self.invoke("ticket-schedule", id=tid, action="get")
                args = dict(id=tid, action="save", revision=initial["revision"], text="Check once " + action,
                            llm_profile="pc", after_seconds=5)
                if action == "repeat":
                    args["interval_seconds"] = 7
                saved = self.invoke("ticket-schedule", **args)
                now += args["after_seconds"]
                with patch.object(self, "intercept", lose_progress):
                    failed = self.remote("ticket-due")["result"]
                self.assertEqual(failed["issues"][0]["reason"], "schedule_failed")
                self.peer.runtime.dispatch.assert_called_once()
                if action != "cancel":
                    self.ctx.runtime._run_demand("ticket-run", {"id": owner})
                    self.assertEqual(self.current_input(self.requests[-1]), "[User input]\n" + args["text"])
                edit = dict(args, revision=saved["revision"], after_seconds=2)
                if action in ("save", "cancel"):
                    change = edit if action == "save" else dict(id=tid, action="cancel", revision=saved["revision"])
                    rejected = self.ctx.demand_engine.run_callable("ticket-schedule", change)
                    self.assertFalse(rejected["ok"], "A consumed or queued one-time message supersedes its old revision")
                    self.assertEqual(rejected["result"]["code"], "schedule_changed")
                view = self.invoke("ticket-schedule", id=tid, action="get")
                self.assertEqual(view.get("last_at"), saved["due_at"])
                self.assertEqual(view["enabled"], action == "repeat")
                if action == "repeat":
                    self.assertEqual(view["revision"], saved["revision"])
                    self.assertEqual(view["due_at"], self.ctx.clock.iso(now + args["interval_seconds"]))
                    updated = self.invoke("ticket-schedule", **edit)
                    self.invoke("ticket-schedule", id=tid, action="cancel", revision=updated["revision"])
                else:
                    self.assertNotEqual(view["revision"], saved["revision"])
                now += edit["after_seconds"]
                self.assertEqual(self.invoke("ticket-due"), dict(accepted=[], issues=[]))
                self.ctx.runtime.dispatch.assert_not_called()
                self.peer.runtime.dispatch.assert_called_once()
                journal = self.ctx.api.call("tickets.journal", dict(id=owner))["value"]
                self.assertEqual([m["content"] for m in journal["messages"] if m["kind"] == "human"], [args["text"]])
            self.invoke("ticket-close", id=tid, verdict="accepted")

    def test_schedule_competing_nodes_and_lost_progress_across_restart(self):
        ticket = self.invoke("ticket-create", project="demo", goal="Start")
        tid, owner = ticket["id"], ticket["pm"]
        self.steps = iter(["Original", "Follow-up"])
        self.ctx.runtime._run_demand("ticket-run", {"id": owner})
        self.ctx.runtime.dispatch.reset_mock()
        self.peer.cluster.id = "schedule-peer"
        self.assertIsNotNone(self.peer.cluster.register())
        self.peer.cfg["llm"]["model"] = "fixture"
        now = int(self.ctx.clock.now()["ts"])
        for node in (self.ctx, self.peer):
            node.api.substitute("clock.now", lambda c, p: dict(ts=now, iso=c.clock.iso(now)))
        initial = self.invoke("ticket-schedule", id=tid, action="get")
        args = dict(id=tid, action="save", revision=initial["revision"], text="Private marker",
                    llm_profile="default", after_seconds=1)
        saved = self.remote("ticket-schedule", **args)["result"]
        now += args["after_seconds"]
        traces = []

        def compete(route, payload):
            if route == "store.update" and payload["fn"] == "tickets.append":
                traces.append(self.invoke("ticket-due"))
                for demand, change in (
                        ("ticket-schedule", dict(action="cancel", id=tid, revision=saved["revision"])),
                        ("ticket-schedule", dict(args, revision=saved["revision"], text="New edit")),
                        ("ticket-close", dict(id=tid, verdict="accepted")),
                        ("ticket-freeze", dict(id=tid)),
                        ("projects-archive", dict(id="demo", archived=True)),
                        ("ticket-delete", dict(project="demo", ids=[tid], permanent=True, owners={tid: owner}))):
                    reply = self.ctx.demand_engine.run_callable(demand, change)
                    traces.append(reply["result"].get("code"))
            if route == "store.cas" and payload["path"].startswith("schedules/"):
                # Simulate termination after append and dispatch, before the progress write.
                raise OSError(args["text"])

        self.intercept = compete
        result = self.remote("ticket-due")
        self.intercept = None
        self.assertEqual(traces, [dict(accepted=[], issues=[]), "schedule_changed", "schedule_changed",
                                  "scope_busy", "scope_busy", "scope_busy", "scope_busy"])
        self.assertEqual(result["result"]["issues"][0]["reason"], "schedule_failed")
        self.assertNotIn(args["text"], str(result))
        self.peer.runtime.dispatch.assert_called_once()
        self.ctx.runtime.dispatch.assert_not_called()
        self.ctx.runtime._run_demand("ticket-run", {"id": owner})
        self.assertEqual(self.current_input(self.requests[-1]), "[User input]\n" + args["text"])

        restarted = Context(Path.cwd())
        _build(restarted, start_phase=False)
        self.addCleanup(restarted.http.server_close)
        self.assertIsNotNone(restarted.cluster.register())
        restarted.runtime.dispatch = Mock(return_value=dict(ok=True))
        now += 1
        restarted.api.substitute("clock.now", lambda c, p: dict(ts=now, iso=c.clock.iso(now)))
        recovered = restarted.demand_engine.run_callable("ticket-due", {})
        self.assertEqual(recovered["result"], dict(accepted=[tid], issues=[]))
        self.assertFalse(self.invoke("ticket-schedule", id=tid, action="get")["enabled"])
        self.assertFalse(self.remote("ticket-due")["result"]["accepted"])
        restarted.runtime.dispatch.assert_not_called()
        self.peer.runtime.dispatch.assert_called_once()
        journal = self.ctx.api.call("tickets.journal", dict(id=owner))["value"]
        self.assertEqual([m["content"] for m in journal["messages"] if m["kind"] == "human"], [args["text"]])

    def test_purge_holds_project_through_final_effect_and_creation_holds_it_through_dispatch(self):
        purge = dict(id="demo", confirm="demo", purge=True, owners={})
        attempts = []

        def before_ticket_write(route, payload):
            if route == "store.write" and payload["module"] == "agent/tickets":
                attempts.append(self.ctx.demand_engine.run_callable("projects-delete", purge))

        self.intercept = before_ticket_write
        response = self.remote("ticket-create", project="demo", goal="New")
        self.assertTrue(response["ok"], response)
        ticket = response["result"]
        self.assertEqual([x["result"].get("code") for x in attempts], ["scope_busy"])
        self.assertFalse(self.ctx.demand_engine.run_callable("projects-delete", purge)["ok"])
        self.assertEqual(self.invoke("ticket-get", id=ticket["id"])["pm"], ticket["pm"])
        purge["owners"] = {ticket["id"]: ticket["pm"]}
        attempts.clear()

        def before_project_remove(route, payload):
            if route == "store.remove" and payload["module"] == "agent/projects":
                attempts.append(self.ctx.demand_engine.run_callable("ticket-create", dict(project="demo")))

        self.intercept = before_project_remove
        removed = self.remote("projects-delete", **purge)
        self.assertTrue(removed["ok"], removed)
        self.assertEqual([x["result"].get("code") for x in attempts], ["scope_busy"])
        self.ctx.runtime.dispatch.assert_not_called()
        self.assertEqual(self.invoke("projects-list")["items"], [])
        self.assertEqual(self.invoke("ticket-list", project="demo")["items"], [])

    def test_project_alias_cannot_change_a_claimed_record(self):
        self.invoke("projects-create", name="demo-id")
        with self.ctx.storage.claim("agent/projects", "demo-id") as active:
            self.assertTrue(active)
            response = self.remote("projects-rename", id="demo--id", name="Attempts alias")
            self.assertEqual(response["result"].get("code"), "scope_busy", response)
            unaffected = self.remote("ticket-create", project="demo")
            self.assertTrue(unaffected["ok"], unaffected)

    def test_revoked_project_claim_fences_delete_inside_journal_claim(self):
        ticket = self.invoke("ticket-create", project="demo")
        revoked = []

        def revoke(route, payload):
            if route == "store.update" and payload["module"] == "agent/artifacts":
                outer, = payload["_outer_claims"]
                self.assertEqual(outer["module"], "agent/projects")
                revoked.append(self.ctx.node_rpc("cluster.store.claim.release", outer)["released"])

        self.intercept = revoke
        result = self.remote("projects-delete", id="demo", confirm="demo", purge=True,
                             owners={ticket["id"]: ticket["pm"]})
        self.assertEqual(revoked, [True], result)
        self.assertFalse(result["ok"], result)
        self.assertEqual(self.invoke("ticket-get", id=ticket["id"])["pm"], ticket["pm"])
        self.assertTrue(self.ctx.api.call("tickets.journal", dict(id=ticket["pm"]))["value"])

    def test_failed_journal_write_is_never_acknowledged_on_retry(self):
        args = dict(project="demo", request_id="same", goal="Open")
        attempted = []

        def fail_write(route, payload):
            if route == "store.write" and payload["module"] == "agent/logs":
                attempted.append(payload["value"])
                raise OSError("injected journal write failure")

        self.intercept = fail_write
        result = self.remote("ticket-create", **args)
        self.assertFalse(result["ok"], result)
        journal, = attempted
        self.assertEqual(self.invoke("ticket-get", id=journal["ticket"])["pm"], journal["id"])
        retry = self.ctx.demand_engine.run_callable("ticket-create", args)
        self.assertFalse(retry["ok"], retry)
        self.assertEqual((retry["result"]["code"], retry["result"]["status"]), ("request_incomplete", 409))
        self.assertIn(journal["ticket"], retry["result"]["error"])
        self.assertEqual(len(self.invoke("ticket-list", project="demo")["items"]), 1)
        self.ctx.runtime.dispatch.assert_not_called()
        self.peer.runtime.dispatch.assert_not_called()

    def test_sender_profile_policy_and_accepted_retries_cross_storage_nodes(self):
        profiles = self.peer.cfg["llm"].setdefault("profiles", {})
        profiles["worker-only"] = dict(model="worker", api_key="secret-fixture")
        self.ctx.cfg["llm"].setdefault("profiles", {})["host-only"] = dict(model="host")
        local = self.invoke("ticket-create", project="demo", goal="Host", meta=dict(llm_profile="host-only"))
        args = dict(project="demo", goal="Worker", request_id="create", meta=dict(llm_profile="worker-only"))
        created = self.remote("ticket-create", **args)
        self.assertTrue(created["ok"], created)
        ticket = created["result"]
        sent = []

        def inspect(route, body):
            if route == "store.update" and body["fn"] == "tickets.append":
                sent.append(body["args"])

        self.intercept = inspect
        inherited = dict(id=ticket["id"], request_id="inherit", text="Inherited")
        explicit = dict(id=ticket["id"], request_id="choose", text="Explicit", llm_profile="worker-only")
        for message in (inherited, explicit):
            response = self.remote("ticket-message", **message)
            self.assertTrue(response["ok"], response)
        self.assertIn("worker-only", sent[0]["available_profiles"])
        self.assertIn("default", sent[0]["available_profiles"])
        self.assertNotIn("host-only", sent[0]["available_profiles"])
        self.assertNotIn("secret-fixture", str(sent))
        count = self.peer.runtime.dispatch.call_count
        for fields in ({}, dict(llm_profile="host-only")):
            response = self.remote("ticket-message", id=local["id"], text="No", **fields)
            self.assertFalse(response["ok"], response)
            failure = response["result"]
            self.assertEqual((failure["code"], failure["status"]), ("invalid_llm_profile", 400), failure)
        self.assertEqual(self.peer.runtime.dispatch.call_count, count)
        self.assertEqual(self.ctx.api.call("tickets.journal", dict(id=local["pm"]))["value"]["messages"], [])

        del profiles["worker-only"]
        reused = self.remote("ticket-create", **args)
        self.assertTrue(reused["ok"], reused)
        self.assertTrue(reused["result"]["reused"])
        self.assertEqual(reused["result"]["id"], ticket["id"])
        self.assertEqual(self.peer.runtime.dispatch.call_count, count)
        self.assertEqual(self.remote("ticket-create", **dict(args, request_id="new"))["result"]["code"],
                         "invalid_llm_profile")
        for message in (inherited, explicit):
            replay = self.remote("ticket-message", **message)
            self.assertTrue(replay["ok"], replay)
            denied = self.remote("ticket-message", **dict(message, request_id="new"))
            self.assertEqual(denied["result"]["code"], "invalid_llm_profile", denied)
        conflict = self.remote("ticket-message", **dict(explicit, text="Different"))
        self.assertEqual((conflict["result"]["code"], conflict["result"]["status"]), ("message_conflict", 409))
        journal = self.ctx.api.call("tickets.journal", dict(id=ticket["pm"]))["value"]
        self.assertEqual([m["request_id"] for m in journal["messages"]], ["inherit", "choose"])
        self.assertNotIn("available_profiles", str(journal))
        self.assertTrue(self.remote("ticket-message", id=local["id"], text="Yes", llm_profile="default")["ok"])

    def test_reuse_checks_the_exact_saved_checkpoint_without_recreating_it(self):
        args = dict(project="demo", goal="Checkpoint", request_id="original")
        ticket = self.invoke("ticket-create", **args)
        self.steps = iter(["Reply"])
        self.ctx.runtime._run_demand("ticket-run", {"id": ticket["pm"]})
        self.assertEqual(self.invoke("ticket-replay", id=ticket["id"])["messages"][-1]["content"], "Reply")
        journal = self.ctx.api.call("tickets.journal", dict(id=ticket["pm"]))
        head = journal["value"]
        ref = head["journal"]
        path = self.ctx.storage.journal("agent/logs", ref).path
        original = path.read_bytes()
        self.assertTrue(self.remote("ticket-create", **args)["result"]["reused"])

        def reject():
            result = self.remote("ticket-create", **args)
            failure = result["result"]
            self.assertEqual((result["ok"], failure.get("code"), failure.get("status")),
                             (False, "request_incomplete", 409), failure.get("error"))
            self.assertIn(ticket["id"], failure["error"])

        displaced = path.with_suffix(".removed")
        path.rename(displaced)
        reject()
        self.assertFalse(path.exists())
        displaced.rename(path)
        for broken in (dict(ref, revision=ref["revision"] + 1), dict(ref, id="broken"),
                       dict(ref, depth=ref["depth"] + 1), dict(ref, last=ref["last"] + 1)):
            self.ctx.api.call("store.write", dict(module="agent/logs", path=journal["path"],
                                                 value=dict(head, journal=broken)))
            reject()
        self.ctx.api.call("store.write", dict(module="agent/logs", path=journal["path"], value=head))
        self.assertTrue(self.remote("ticket-create", **args)["result"]["reused"])
        self.assertEqual(path.read_bytes(), original)
        self.ctx.runtime.dispatch.assert_called_once()
        self.peer.runtime.dispatch.assert_not_called()

    def test_creation_retry_distinguishes_legacy_and_witnessed_header_only_commits(self):
        args = dict(project="demo", goal="Legacy", request_id="retry")
        ticket = self.invoke("ticket-create", **args)
        initial = self.ctx.api.call("tickets.journal", dict(id=ticket["pm"]))
        path, head = initial["path"], initial["value"]
        log = self.ctx.storage.journal("agent/logs")
        turn = dict(practice_id=1, input_kind="user", status="done")

        def publish(before, changes):
            ref = dict(log.reference(), depth=0, last=1)
            current = dict(before, journal=ref, status="idle",
                           meta=dict(before["meta"], serial=True, practice_seq=1))
            saved = self.ctx.storage.publish("agent/logs", path, log, before, current, changes)
            self.assertTrue(saved["ok"])
            return current

        def retry():
            original = log.path.read_bytes()
            result = self.remote("ticket-create", **args)
            self.assertEqual(log.path.read_bytes(), original)
            return result

        # Reproduce the old writer's on-disk format in the temporary fixture.
        stage = log._stage

        def legacy(changes):
            stage(row for row in changes if row[0] != "checkpoint")

        with patch.object(log, "_stage", legacy):
            head = publish(head, [("practice", 1, turn), ("timeline", 1, turn)])
            self.assertTrue(retry()["result"]["reused"])
            head = publish(head, [])
            rejected = retry()["result"]
            self.assertEqual((rejected["code"], rejected["status"]), ("request_incomplete", 409))
            self.assertEqual(self.invoke("ticket-replay", id=ticket["id"])["turns"][0]["number"], 1)
        publish(head, [])
        self.assertTrue(retry()["result"]["reused"])
        self.peer.runtime.dispatch.assert_not_called()

    def test_note_and_verdict_are_bound_to_current_ticket_at_commit(self):
        ticket = self.invoke("ticket-create", project="demo")
        tid = ticket["id"]

        def edit(route, payload):
            if route == "store.update" and payload["module"] == "agent/tickets":
                self.invoke("ticket-edit", id=tid, project="demo", owner=ticket["pm"],
                            version=0, title="New title", note="Edited")
                self.invoke("ticket-note", id=tid, text="Earlier")

        self.intercept = edit
        noted = self.remote("ticket-note", id=tid, text="Later")
        self.assertTrue(noted["ok"], noted)
        current = self.invoke("ticket-get", id=tid)
        self.assertEqual(current["title"], "New title")
        self.assertEqual(noted["result"]["history_count"], len(current["history"]))
        self.assertEqual([h["text"] for h in current["history"][-2:]], ["Earlier", "Later"])

        def close(route, payload):
            if route == "store.update" and payload["module"] == "agent/tickets":
                self.invoke("ticket-close", id=tid, verdict="accepted")

        self.intercept = close
        late = self.remote("ticket-note", id=tid, text="Too late")
        self.assertEqual(late["result"].get("code"), "ticket_closed", late)
        closed = self.invoke("ticket-get", id=tid)
        self.assertEqual(closed["status"], "closed")
        self.assertNotIn("Too late", str(closed["history"]))
        second = self.invoke("ticket-create", project="demo")
        tid = second["id"]
        conflict = self.remote("ticket-close", id=tid, verdict="rejected")
        self.assertEqual(conflict["result"].get("code"), "ticket_closed", conflict)
        self.assertEqual(self.invoke("ticket-get", id=tid)["verdict"], "accepted")

    def test_publication_applies_current_index_and_rolls_back_on_index_error(self):
        first, second = [self.invoke("ticket-create", project="demo") for _ in range(2)]
        args = dict(project="demo", layer="ticket", ticket=first["id"], path="out.txt")
        other = dict(args, ticket=second["id"])
        indexes = []

        def publish(route, payload):
            if route == "store.update" and payload["module"] == "agent/artifacts":
                indexes.append(dict(module=payload["module"], path=payload["path"]))
                self.invoke("artifacts-write", **other, content="unrelated")
                self.invoke("artifacts-write", **args, content="earlier")

        self.intercept = publish
        saved = self.remote("artifacts-write", **args, content="later")
        self.assertTrue(saved["ok"], saved)
        self.intercept = None
        index, = indexes

        def entries():
            return self.ctx.api.call("store.read", index)["value"]["entries"]

        def contents():
            return bytes.fromhex(self.invoke("ticket-download", id=first["id"], path="out.txt")["hex"])

        self.assertEqual({row["ticket"] for row in entries()}, {first["id"].lower(), second["id"].lower()})
        self.assertEqual(contents(), b"later")
        before = entries()
        with patch.object(_files, "write_text_atomic", side_effect=OSError("injected index failure")):
            result = self.remote("artifacts-write", **args, content="never committed")
        self.assertFalse(result["ok"], result)
        self.assertEqual(contents(), b"later")
        self.assertEqual(entries(), before)

        def another(route, payload):
            if route == "store.update" and payload["module"] == "agent/artifacts":
                self.invoke("artifacts-write", **dict(other, path="keep.txt"), content="keep")

        self.intercept = another
        deleted = self.remote("ticket-delete", project="demo", ids=[first["id"]],
                             owners={first["id"]: first["pm"]}, permanent=True)
        self.assertTrue(deleted["ok"], deleted)
        self.assertEqual(sorted(row["name"] for row in entries()), ["keep.txt", "out.txt"])
        self.assertEqual({row["ticket"] for row in entries()}, {second["id"].lower()})
