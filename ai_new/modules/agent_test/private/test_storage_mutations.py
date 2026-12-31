"""Exercise storage interleavings through local demands and a second node's RPC adapter."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, contextmanager
from contextvars import Context as IsolatedContext
import http.client
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
from unittest.mock import Mock, patch

from hive_policy import Settings, execution_lease_path, load_policy, policy

from ai_new.modules.agent_common.boot.private._boot import Context, _build
from ai_new.modules.agent_common.demand_engine.private import _engine, _schema
from ai_new.modules.agent_common.http.private import _server
from ai_new.modules.agent_common.store.private import _files, _remote, _xlock
from ai_new.modules.agent_test.private.test_ticket_path import TicketFixture
from ai_new.modules.agent_test.private._prompt_fixture import user_input


class CreationRequests(TicketFixture):
    """Two independent HTTP consoles use one authenticated loopback storage server."""

    def setUp(self):
        super().setUp()
        self.invoke("projects-create", name="demo")
        self.invoke("projects-create", name="other")
        self.ctx.cfg["server"]["token"] = "fixture"
        _server.start(self.ctx, self.ctx.http)
        self.addCleanup(self.ctx.http.shutdown)
        origin = "http://127.0.0.1:%s" % self.ctx.http.server_port
        with patch.dict(os.environ, AI_NEW_STORE_URL=origin, AI_NEW_STORE_TOKEN="fixture",
                        AI_NEW_STORE_TLS_SHA256=""):
            self.first, self.second = self.worker("console-a"), self.worker("console-b")
        self.waiting = threading.Event()
        rpc = self.second.storage.rpc

        def observe(route, payload):
            result = rpc(route, payload)
            if route == "cluster.store.claim.acquire" and not result["acquired"] and result.get("epoch"):
                self.waiting.set()
            return result

        self.second.storage.rpc = observe
        self.timeout = policy.acceptance.join_seconds

    def worker(self, identity):
        node = Context(Path.cwd())
        with patch.dict(os.environ, AI_NEW_NODE_ID=identity):
            _build(node, start_phase=False)
        self.addCleanup(node.http.server_close)
        self.assertIsInstance(node.storage, _remote.RemoteStorage)
        self.assertEqual(node.cluster.register()["id"], identity)
        node.runtime.dispatch = Mock(return_value=dict(ok=True))
        _server.start(node, node.http)
        self.addCleanup(node.http.shutdown)
        return node

    def send(self, node, demand, data):
        connection = http.client.HTTPConnection(*node.http.server_address, timeout=self.timeout)
        connection.request("POST", "/api/rpc/demand_engine/run", json.dumps(dict(id=demand, input=data)),
                           {"Content-Type": "application/json"})
        return connection

    def post(self, node, demand, data):
        connection = self.send(node, demand, data)
        try:
            reply = connection.getresponse()
            body = self.ctx.codec.yaml_decode(reply.read().decode())["value"]
            return reply.status, body.get("result", {}).get("result", body)
        finally:
            connection.close()

    def test_delayed_project_creation_cannot_replace_a_committed_root(self):
        roots = [self.directory / name for name in ("original", "delayed")]
        for root in roots:
            root.mkdir()
        rpc = self.first.storage.rpc

        def delayed(route, payload):
            if route in ("store.write", "store.update") and payload["module"] == "agent/projects":
                prepared.set()
                self.assertTrue(commit.wait(self.timeout))
            return rpc(route, payload)

        def dispatch(data):
            entered.set()
            self.assertTrue(finish.wait(self.timeout))
            return dict(ok=True)

        cases = (("Shared Desk", "shared--desk", False), ("Office", "Office", True),
                 ("\u7814\u7a76", "\u7814\u7a76", False), ("\u9879\u76ee", " \u9879\u76ee ", True))
        for name, alias, busy in cases:
            with self.subTest(name=name), ThreadPoolExecutor() as clients:
                prepared, commit, entered, finish = [threading.Event() for _ in range(4)]
                self.waiting.clear()
                self.first.runtime.dispatch.side_effect = dispatch
                original = dict(name=name, root=str(roots[0]))
                stale = dict(name=alias, root=str(roots[1]))
                with patch.object(self.first.storage, "rpc", delayed):
                    late = clients.submit(self.post, self.first, "projects-create", stale)
                    try:
                        self.assertTrue(prepared.wait(self.timeout), late.result() if late.done() else name)
                        status, project = self.post(self.second, "projects-create", original)
                        self.assertEqual(status, 200, project)
                        pid = project["id"]
                        if busy:
                            first = clients.submit(self.post, self.first, "ticket-create", dict(project=pid, goal="A"))
                            self.assertTrue(entered.wait(self.timeout), first.result() if first.done() else name)
                            waiting = clients.submit(self.post, self.second, "ticket-create", dict(project=pid, goal="B"))
                            self.assertTrue(self.waiting.wait(self.timeout), waiting.result() if waiting.done() else name)
                        commit.set()
                        status, result = late.result(timeout=self.timeout)
                        self.assertEqual((status, result.get("code")), (409, "scope_busy" if busy else "exists"), result)
                    finally:
                        commit.set()
                        finish.set()
                if busy:
                    for request in (first, waiting):
                        status, ticket = request.result(timeout=self.timeout)
                        self.assertEqual((status, ticket.get("project")), (200, pid), ticket)
                status, repeat = self.post(self.first, "projects-create", original)
                self.assertEqual((status, repeat.get("code")), (409, "exists"), repeat)
                saved, = [p for p in self.invoke("projects-list")["items"] if p["id"] == pid]
                self.assertEqual((saved["name"], Path(saved["root"])), (name, roots[0]))

    def test_project_creation_does_not_replay_a_lost_commit(self):
        handler = self.ctx.http.RequestHandlerClass
        send = handler._json_ok
        rpc = self.ctx.node_rpc
        attempts, committed = [], []

        def observe(route, payload):
            if route in ("store.write", "store.update") and payload["module"] == "agent/projects":
                attempts.append(payload["path"])
            return rpc(route, payload)

        def lose(connection, body):
            if body["result"].get("written"):
                committed.append(body["result"]["path"])
                connection.close_connection = True
                return
            send(connection, body)

        with patch.object(self.ctx, "node_rpc", observe), patch.object(handler, "_json_ok", lose):
            status, failure = self.post(self.first, "projects-create", dict(name="Lost", root=str(self.directory)))
        self.assertEqual((status, failure.get("code")), (502, "apply_error"), failure)
        self.assertEqual((len(attempts), len(committed)), (1, 1))
        status, conflict = self.post(self.second, "projects-create", dict(name="lost"))
        self.assertEqual((status, conflict.get("code")), (409, "exists"), conflict)
        status, bad = self.post(self.second, "projects-create", dict(name="Other project", claim="lost"))
        self.assertEqual((status, bad.get("code")), (400, "bad_input"), bad)
        status, denied = self.post(self.ctx, "projects-create", dict(name="Unapproved"))
        self.assertEqual((status, denied.get("code")), (401, "unauthorized"), denied)
        saved = {p["id"]: p for p in self.invoke("projects-list")["items"]}
        self.assertEqual(set(saved), {"demo", "other", "lost"})
        self.assertEqual(Path(saved["lost"]["root"]), self.directory)

    def test_two_http_nodes_wait_only_for_matching_creations(self):
        for kind in ("distinct", "identical", "changed"):
            with self.subTest(kind=kind), ThreadPoolExecutor() as clients:
                entered, release = threading.Event(), threading.Event()
                self.waiting.clear()
                self.first.runtime.dispatch.reset_mock()
                self.second.runtime.dispatch.reset_mock()

                def dispatch(*args, **kwargs):
                    entered.set()
                    self.assertTrue(release.wait(self.timeout), "First dispatch timed out")
                    return dict(ok=True)

                self.first.runtime.dispatch.side_effect = dispatch
                original = dict(project="demo", goal=kind, request_id=kind)
                next_request = dict(original)
                if kind == "distinct":
                    next_request.update(request_id="another", goal="Second")
                if kind == "changed":
                    next_request.update(task="Changed input")
                first = clients.submit(self.post, self.first, "ticket-create", original)
                try:
                    self.assertTrue(entered.wait(self.timeout), first.result() if first.done() else kind)
                    second = clients.submit(self.post, self.second, "ticket-create", next_request)
                    self.assertTrue(self.waiting.wait(self.timeout), second.result() if second.done() else kind)
                    self.assertEqual(self.second.cluster.heartbeat_once()["id"], "console-b")
                    for demand, data in (("projects-delete", dict(id="demo", confirm="demo", purge=True, owners={})),
                                         ("projects-rename", dict(id="demo", name="Edited"))):
                        status, failure = self.post(self.second, demand, data)
                        self.assertEqual((status, failure.get("code")), (409, "scope_busy"), failure)
                    status, separate = self.post(self.second, "ticket-create", dict(original, project="other"))
                    self.assertEqual((status, separate.get("project")), (200, "other"), separate)
                    self.assertFalse(second.done())
                finally:
                    release.set()
                status, created = first.result()
                self.assertEqual(status, 200, created)
                self.first.runtime.dispatch.assert_called_once()
                status, result = second.result()
                if kind == "distinct":
                    self.assertEqual(status, 200, result)
                    self.assertNotEqual(result["id"], created["id"])
                    self.assertNotEqual(result["pm"], created["pm"])
                    self.assertEqual(self.invoke("ticket-get", id=result["id"])["goal"], "Second")
                    self.assertEqual(self.second.runtime.dispatch.call_count, 2)
                else:
                    self.second.runtime.dispatch.assert_called_once()  # Only the separate project.
                    if kind == "identical":
                        self.assertEqual((status, result.get("reused")), (200, True), result)
                        self.assertEqual((result["id"], result["pm"]), (created["id"], created["pm"]))
                    else:
                        self.assertEqual((status, result.get("code")), (409, "request_conflict"), result)
        self.assertEqual(len(self.invoke("ticket-list", project="demo")["items"]), 4)

    def test_deadline_and_disconnected_http_waiters_do_not_start(self):
        args = dict(project="demo", goal="Never started")
        directory = self.directory / "agent_common/demand_engine/demands"
        short = load_policy(directory, {"policy.storage.lock_seconds": 0.2, "policy.storage.lock_poll": 0.05})
        with self.ctx.storage.claim("agent/projects", "demo", queue=dict(group="ticket-create")) as active:
            self.assertTrue(active)
            with patch.object(_engine, "policy", short), patch.object(asyncio, "sleep", wraps=asyncio.sleep) as delay:
                status, failure = self.post(self.second, "ticket-create", args)
                self.assertTrue(self.waiting.is_set())
                self.assertEqual((status, failure.get("code")), (409, "scope_busy"), failure)
                delay.assert_any_await(short.storage.lock_poll)
            self.waiting.clear()
            finished = threading.Event()
            run = self.second.demand_engine.arun_callable

            async def observe(*args):
                try:
                    return await run(*args)
                finally:
                    finished.set()

            with patch.object(self.second.demand_engine, "arun_callable", observe):
                connection = self.send(self.second, "ticket-create", args)
                try:
                    self.assertTrue(self.waiting.wait(self.timeout))
                finally:
                    connection.close()
                self.assertTrue(finished.wait(self.timeout), "The disconnected request kept waiting")
        self.second.runtime.dispatch.assert_not_called()
        self.assertEqual(self.invoke("ticket-list", project="demo")["items"], [])

    def test_late_remote_acquire_response_is_unknown_and_never_retried(self):
        directory = self.directory / "agent_common/demand_engine/demands"
        short = load_policy(directory, {"policy.storage.lock_seconds": policy.acceptance.probe_interval})
        rpc = self.ctx.node_rpc

        def slow(route, payload):
            if route == target:
                attempts.append(payload.get("queue", payload)["timeout"])
                self.assertTrue(resume.wait(self.timeout))
                result = rpc(route, payload)
                completed.set()
                return result
            return rpc(route, payload)

        def create():
            return asyncio.run(self.second.demand_engine.arun_callable("ticket-create", dict(project="demo")))

        self.ctx.node_rpc = slow
        with ThreadPoolExecutor() as callers, patch.object(_engine, "policy", short):
            for target in ("store.id", "cluster.store.claim.acquire"):
                resume, completed = threading.Event(), threading.Event()
                attempts = []
                with self.ctx.storage.claim("agent/projects", "demo") as active:
                    self.assertTrue(active)
                    try:
                        with self.assertRaises(_remote.RpcError) as error:
                            callers.submit(create).result(timeout=policy.acceptance.worker_seconds)
                        self.assertEqual(error.exception.outcome_unknown, target != "store.id")
                    finally:
                        resume.set()
                    self.assertTrue(completed.wait(self.timeout))
                budget, = attempts
                self.assertGreater(budget, 0)
                self.assertLessEqual(budget, short.storage.lock_seconds)
        self.second.runtime.dispatch.assert_not_called()
        self.assertEqual(self.invoke("ticket-list", project="demo")["items"], [])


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

    def test_sync_wait_keeps_the_submitted_project_and_options(self):
        self.invoke("projects-create", name="other")
        args = dict(project="demo", request_id="stable", goal="Original", meta=dict(tool_access="read"))
        with ExitStack() as held:
            owner = self.peer.storage.claim("agent/projects", "demo", queue=dict(group="ticket-create"))
            self.assertTrue(held.enter_context(owner))

            def release(delay):
                args.update(project="other", request_id="changed", goal="Changed")
                args["meta"]["tool_access"] = "none"
                held.close()

            with patch.object(self.ctx.clock, "sleep", side_effect=release) as delay:
                response = self.ctx.demand_engine.run_callable("ticket-create", args)
            delay.assert_called_once_with(policy.storage.lock_poll)
        self.assertTrue(response["ok"], response)
        created = response["result"]
        self.assertEqual((created["project"], created["goal"]), ("demo", "Original"))
        replay = self.invoke("ticket-create", project="demo", request_id="stable", goal="Original",
                             meta=dict(tool_access="read"))
        self.assertEqual((replay["reused"], replay["id"]), (True, created["id"]))
        self.assertEqual(self.invoke("ticket-list", project="other")["items"], [])
        self.ctx.runtime.dispatch.assert_called_once()

    def test_sync_wait_stops_after_an_intervening_mutation(self):
        owner = dict(group="ticket-create")
        wait, proceed = threading.Event(), threading.Event()

        def pause(delay):
            self.assertEqual(delay, policy.storage.lock_poll)
            wait.set()
            self.assertTrue(proceed.wait(policy.acceptance.join_seconds))

        with ThreadPoolExecutor() as pool, patch.object(self.ctx.clock, "sleep", pause):
            try:
                with self.peer.storage.claim("agent/projects", "demo", queue=owner) as active:
                    self.assertTrue(active)
                    pending = pool.submit(self.ctx.demand_engine.run_callable, "ticket-create", dict(project="demo"))
                    self.assertTrue(wait.wait(policy.acceptance.join_seconds))
                self.invoke("projects-delete", id="demo", confirm="demo", purge=True, owners={})
                self.invoke("projects-create", name="demo")
                self.assertTrue(self.remote("ticket-create", project="demo")["ok"])
            finally:
                proceed.set()
            denied = pending.result()
        self.assertEqual((denied["calls"], denied["result"]["code"]), ([], "scope_busy"))
        self.ctx.runtime.dispatch.assert_not_called()
        self.peer.runtime.dispatch.assert_called_once()

    def test_invalid_admission_or_torn_marker_cannot_enable_waiting(self):
        rec = self.ctx.demand_engine._lookup("ticket-create")
        claim = rec["exclusive"]
        self.assertEqual(claim, dict(module="agent/projects", field="project", wait_for_same=True))
        for malformed in (dict(claim, wait_for_same="false"), dict(claim, wait_for_same=1),
                          dict(claim, wait_for_sam=True), dict(claim, field="missing")):
            with self.assertRaisesRegex(ValueError, "wait_for_same"):
                _schema.flatten(dict(rec, exclusive=malformed))
        path = _remote._claim_path(self.ctx, dict(module="agent/projects", key="demo"))
        queue = dict(group="ticket-create")
        with self.ctx.storage.claim("agent/projects", "demo", queue=dict(queue)) as active:
            self.assertTrue(active)
            with self.peer.storage.claim("agent/projects", "demo", queue=queue) as granted:
                self.assertFalse(granted)
            self.assertTrue(queue["epoch"])
            with _xlock._entry(path) as entry:
                entry.truncate(entry.seek(0, os.SEEK_END) - 1)
            with patch.object(self.ctx.clock, "sleep", side_effect=AssertionError):
                denied = self.ctx.demand_engine.run_callable("ticket-create", dict(project="demo"))
            self.assertEqual((denied["calls"], denied["result"]["code"]), ([], "scope_busy"))
        with self.peer.storage.claim("agent/projects", "demo", queue=queue) as granted:
            self.assertFalse(granted, "A truncated marker authorized a previous waiter")
            self.assertIsNone(queue.get("epoch"))
        with patch.object(_xlock, "_entry", side_effect=OSError("Cannot inspect the admission file")) as entry:
            with self.assertRaises(OSError):
                self.ctx.demand_engine.run_callable("ticket-create", dict(project="demo"))
            entry.assert_called_once()
        self.ctx.runtime.dispatch.assert_not_called()

    def test_async_steps_keep_the_renewed_claim_until_effects_finish(self):
        renewed = threading.Event()
        sent = []
        rpc = self.peer.storage.rpc

        def observe(route, payload):
            result = rpc(route, payload)
            if route == "cluster.store.claim.renew" and result["renewed"]:
                renewed.set()
            return result

        def writes(route, data):
            if route == "store.write" and data.get("module") == "agent/projects":
                sent.append(data["_claim"])

        self.intercept = writes
        self.peer.storage.rpc = observe
        rename = self.peer.api.route("projects.rename")["fn"]
        apply = self.peer.api.route("runtime.apply")["fn"]
        nodes = dict(policy.nodes.values(), renew_min_seconds=policy.storage.lock_poll,
                     renew_max_seconds=policy.storage.lock_poll)

        async def exercise():
            loop = asyncio.get_running_loop()
            waiting, proceed = asyncio.Event(), asyncio.Event()

            async def async_rename(ctx, data):
                self.assertIs(asyncio.get_running_loop(), loop)
                self.assertTrue(await asyncio.to_thread(renewed.wait, policy.acceptance.join_seconds))
                return await asyncio.to_thread(rename, ctx, data)

            async def async_effects(ctx, data):
                self.assertIs(asyncio.get_running_loop(), loop)
                waiting.set()
                await proceed.wait()
                return await asyncio.to_thread(apply, ctx, data)

            self.peer.api.substitute("projects.rename", async_rename)
            self.peer.api.substitute("runtime.apply", async_effects)
            run = self.peer.demand_engine.arun_callable("projects-rename", dict(id="demo", name="Changed"))
            task = asyncio.create_task(run)
            try:
                await asyncio.wait_for(waiting.wait(), timeout=policy.acceptance.join_seconds)
                task.cancel()
                denied = self.ctx.demand_engine.run_callable("ticket-create", dict(project="demo"))
                self.assertEqual((denied["calls"], denied["result"]["code"]), ([], "scope_busy"))
            finally:
                proceed.set()
            with self.assertRaises(asyncio.CancelledError):
                await task

        with patch.object(_remote, "policy", Settings(dict(policy.values(), nodes=nodes))):
            asyncio.run(exercise())
        saved, = sent
        self.assertEqual((saved["module"], saved["key"]), ("agent/projects", "demo"))
        self.assertEqual(self.invoke("projects-list")["items"][0]["name"], "Changed")
        self.invoke("ticket-create", project="demo")

    def test_sync_create_recovers_an_exited_creator_without_a_stale_lock(self):
        path = _remote._claim_path(self.ctx, dict(module="agent/projects", key="demo"))
        script = """
import sys
from ai_new.modules.agent_common.store.private import _xlock
with _xlock.claim(sys.argv[1], queue=dict(group="ticket-create")) as active:
    print(active)
    input()
"""
        with subprocess.Popen([sys.executable, "-B", "-u", "-c", script, str(path)],
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as process:
            try:
                self.assertEqual(process.stdout.readline().strip(), "True")
                seen = dict(group="ticket-create")
                with self.peer.storage.claim("agent/projects", "demo", queue=seen) as granted:
                    self.assertFalse(granted)
                    self.assertTrue(seen.get("epoch"))
                with self.ctx.storage.claim("agent/projects", "demo") as granted:
                    self.assertFalse(granted)
            finally:
                process.kill()
                process.wait(timeout=policy.acceptance.process_seconds)
        self.invoke("ticket-create", project="demo")
        self.ctx.runtime.dispatch.assert_called_once()

    def test_entry_deadline_covers_process_mutex_and_os_lock(self):
        path = _remote._claim_path(self.ctx, dict(module="agent/projects", key="demo"))
        directory = self.directory / "agent_common/demand_engine/demands"
        short = load_policy(directory, {"policy.storage.lock_seconds": policy.acceptance.probe_interval})

        def assert_busy(node):
            pending = pool.submit(node.demand_engine.run_callable, "ticket-create", dict(project="demo"))
            denied = pending.result(timeout=policy.acceptance.worker_seconds)
            self.assertEqual((denied["calls"], denied["result"]["code"]), ([], "scope_busy"))
            node.runtime.dispatch.assert_not_called()

        with ThreadPoolExecutor() as pool, patch.object(_engine, "policy", short):
            self.assertTrue(_xlock.lease_acquire(path, "writer", policy.nodes.lease_ttl_seconds))
            try:
                with _xlock.lease_guard(path, "writer"):
                    assert_busy(self.ctx)
                    assert_busy(self.peer)
            finally:
                _xlock.lease_release(path, "writer")
            script = """
import sys
from ai_new.modules.agent_common.store.private import _xlock
with _xlock._entry(sys.argv[1]):
    print("writing")
    input()
"""
            with subprocess.Popen([sys.executable, "-B", "-u", "-c", script, str(path)],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as process:
                try:
                    self.assertEqual(process.stdout.readline().strip(), "writing")
                    assert_busy(self.ctx)
                    assert_busy(self.peer)
                finally:
                    process.kill()
                    process.wait(timeout=policy.acceptance.process_seconds)
        self.assertEqual(self.invoke("ticket-list", project="demo")["items"], [])

    def test_old_descriptor_closes_before_local_grant_and_remote_probe(self):
        path = _remote._claim_path(self.ctx, dict(module="agent/projects", key="demo"))
        unlocked, close, ready, done = (threading.Event() for _ in range(4))
        claiming, inspecting = threading.Event(), threading.Event()
        release = _xlock.plat.ExclusiveLock.release
        timeout = policy.acceptance.join_seconds

        def pause_after_unlock(lock):
            release(lock)
            if lock._path == os.path.normcase(os.path.abspath(path)) and not unlocked.is_set():
                unlocked.set()
                self.assertTrue(close.wait(timeout))

        def previous():
            with _xlock.claim(path) as granted:
                self.assertTrue(granted)

        def successor():
            claiming.set()
            with _xlock.claim(path) as granted:
                self.assertTrue(granted)
                ready.set()
                self.assertTrue(done.wait(timeout))

        def probe():
            inspecting.set()
            return _xlock.lease_acquire(path, "probe", policy.nodes.lease_ttl_seconds, inspecting=True)

        with ThreadPoolExecutor() as workers, patch.object(_xlock.plat.ExclusiveLock, "release", pause_after_unlock):
            try:
                first = workers.submit(previous)
                self.assertTrue(unlocked.wait(timeout))
                second, remote = workers.submit(successor), workers.submit(probe)
                self.assertTrue(claiming.wait(timeout) and inspecting.wait(timeout))
                early_grant = ready.wait(policy.acceptance.probe_interval)
                early_probe = remote.done()
                close.set()
                first.result(timeout=timeout)
                self.assertTrue(ready.wait(timeout))
                remote.result(timeout=timeout)
                script = """
import sys
from ai_new.modules.agent_common.store.private import _xlock
with _xlock.claim(sys.argv[1]) as granted:
    print(granted)
"""
                result = subprocess.run([sys.executable, "-B", "-c", script, str(path)], check=True,
                                        capture_output=True, text=True, timeout=policy.acceptance.process_seconds)
                self.assertEqual((early_grant, early_probe, result.stdout.strip()), (False, False, "False"))
            finally:
                close.set()
                done.set()
            second.result(timeout=timeout)

    def test_cancellation_during_claim_rpc_releases_without_execution(self):
        started, resume, released = threading.Event(), threading.Event(), threading.Event()

        def pause(route, payload):
            if route == "cluster.store.claim.acquire":
                started.set()
                self.assertTrue(resume.wait(policy.acceptance.join_seconds))
            if route == "cluster.store.claim.release":
                released.set()

        self.intercept = pause

        async def cancel():
            create = self.peer.demand_engine.arun_callable("ticket-create", dict(project="demo"))
            task = asyncio.create_task(create)
            try:
                self.assertTrue(await asyncio.to_thread(started.wait, policy.acceptance.join_seconds))
                task.cancel()
                await asyncio.sleep(0)
                task.cancel()
                resume.set()
                with self.assertRaises(asyncio.CancelledError):
                    await task
            finally:
                resume.set()

        asyncio.run(cancel())
        self.assertTrue(released.is_set())
        self.assertEqual(self.invoke("ticket-list", project="demo")["items"], [])
        self.peer.runtime.dispatch.assert_not_called()
        self.invoke("projects-rename", id="demo", name="Renamed")

    def shutdown_during_creation(self, node, blocked, resume):
        async def release_after_shutdown_starts():
            try:
                await asyncio.Event().wait()
            finally:
                # Let asyncio.run cancel both the caller and its children first.
                await asyncio.sleep(0)
                await asyncio.sleep(0)
                resume.set()

        async def main():
            create = node.demand_engine.arun_callable("ticket-create", dict(project="demo", request_id="closing"))
            pending = asyncio.create_task(create)
            shutdown = asyncio.create_task(release_after_shutdown_starts())
            self.assertTrue(await asyncio.to_thread(blocked.wait, policy.acceptance.join_seconds))
            return pending, shutdown

        pending, shutdown = asyncio.run(main())
        self.assertTrue(shutdown.cancelled())
        self.assertTrue(pending.cancelled())

    def test_loop_shutdown_releases_late_local_and_remote_grants(self):
        for node in (self.ctx, self.peer):
            with self.subTest(storage=type(node.storage).__name__):
                blocked, resume = threading.Event(), threading.Event()
                acquire = node.storage.claim
                events = []

                @contextmanager
                def late(*args, **kwargs):
                    blocked.set()
                    self.assertTrue(resume.wait(policy.acceptance.join_seconds))
                    with acquire(*args, **kwargs) as granted:
                        events.append(granted)
                        yield granted
                    events.append("released")

                with patch.object(node.storage, "claim", late):
                    self.shutdown_during_creation(node, blocked, resume)
                self.assertEqual(events, [True, "released"])
                with self.ctx.storage.claim("agent/projects", "demo") as granted:
                    self.assertTrue(granted)
                node.runtime.dispatch.assert_not_called()
                self.assertEqual(self.invoke("ticket-list", project="demo")["items"], [])

    def test_loop_shutdown_keeps_the_claim_through_running_effects(self):
        blocked, resume, completed = threading.Event(), threading.Event(), threading.Event()
        apply = self.peer.api.route("runtime.apply")["fn"]
        order = []

        def effects(ctx, data):
            blocked.set()
            self.assertTrue(resume.wait(policy.acceptance.join_seconds))
            try:
                result = apply(ctx, data)
                order.append("applied")
                return result
            finally:
                completed.set()

        def observe(route, payload):
            if route == "cluster.store.claim.release":
                order.append("release")

        self.intercept = observe
        self.peer.api.substitute("runtime.apply", effects)
        self.shutdown_during_creation(self.peer, blocked, resume)
        self.assertTrue(completed.wait(policy.acceptance.join_seconds))
        self.assertEqual(order, ["applied", "release"])
        self.peer.runtime.dispatch.assert_called_once()
        replay = self.invoke("ticket-create", project="demo", request_id="closing")
        self.assertTrue(replay["reused"])
        self.ctx.runtime.dispatch.assert_not_called()

    def test_unknown_claim_or_write_result_is_never_retried(self):
        attempts = []

        def lose_reply(route, payload):
            if route == target and (target != "store.write" or payload.get("module") == "agent/logs"):
                attempts.append(dict(payload))
                self.ctx.node_rpc(route, payload)
                raise OSError("Connection lost after the storage node committed")

        args = dict(project="demo", request_id="once")
        with patch.object(self.peer.storage, "claim_ttl", 0):
            with self.assertRaisesRegex(_remote.RpcError, "ownership lost"):
                self.remote("ticket-create", **args)
        with self.ctx.storage.claim("agent/projects", "demo") as granted:
            self.assertTrue(granted, "An expired but acknowledged grant was left behind")
        self.intercept = lose_reply
        target = "cluster.store.claim.acquire"
        with self.assertRaises(_remote.RpcError) as failure:
            self.remote("ticket-create", **args)
        self.assertTrue(failure.exception.outcome_unknown)
        claim, = attempts
        self.assertTrue(self.ctx.node_rpc("cluster.store.claim.release", claim)["released"])
        self.assertEqual(self.invoke("ticket-list", project="demo")["items"], [])
        attempts.clear()
        target = "store.write"
        self.assertFalse(self.remote("ticket-create", **args)["ok"])
        write, = attempts
        saved = self.ctx.api.call("tickets.journal", dict(id=write["value"]["id"]))
        self.assertEqual(saved["value"]["ticket"], write["value"]["ticket"])
        self.assertEqual(len(self.invoke("ticket-list", project="demo")["items"]), 1)
        self.peer.runtime.dispatch.assert_not_called()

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
                    self.assertEqual(self.current_input(self.requests[-1]), user_input(args["text"]))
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

    def test_schedule_generations_survive_other_readers_and_notification_failure(self):
        from ai_new.modules.agent_common.store.private import _changes

        tid = self.invoke("ticket-create", project="demo", goal="Initial")["id"]
        initial = self.invoke("ticket-schedule", id=tid, action="get")
        args = dict(id=tid, action="save", text="Future message", llm_profile="default", after_seconds=60)
        saved = self.invoke("ticket-schedule", revision=initial["revision"], **args)
        address = dict(module="agent/tickets", pattern="schedules/*.yaml")

        def read(ctx, previous=""):
            return ctx.api.call("store.glob", dict(address, if_revision=previous))

        first = read(self.ctx)
        self.assertEqual(first, read(self.peer))
        self.assertTrue(read(self.peer, first["revision"])["unchanged"])
        folder = self.directory / "agent/tickets/schedules"
        before = folder.stat()
        self.invoke("ticket-schedule", revision=saved["revision"], **dict(args, after_seconds=10))
        if os.name == "nt":
            # An atomic replacement can share the previous directory timestamp.
            os.utime(folder, ns=(before.st_atime_ns, before.st_mtime_ns))
        changed = read(self.ctx, first["revision"])
        self.assertNotEqual(first["revision"], changed["revision"])
        self.assertNotEqual(first["versions"], changed["versions"])
        # A single atomic update can signal creation and rename separately.
        remote = read(self.peer, first["revision"])
        self.assertNotEqual(remote["revision"], first["revision"])
        self.assertEqual(remote["versions"], changed["versions"])
        with patch.object(_changes._Directory, "check", side_effect=OSError("Change notification unavailable")):
            fallback = read(self.peer, changed["revision"])
        self.assertFalse(fallback.get("unchanged"))
        self.assertEqual(fallback["items"], changed["items"])
        self.assertNotEqual(read(self.ctx)["revision"], changed["revision"])

        # Exercise the timestamp-only storage path independently of the test host.
        with patch.object(_changes, "os", Mock(name="platform", scandir=os.scandir)) as platform, \
                patch.object(_changes, "time") as clock, \
                patch.object(self.ctx.storage, "listings", _changes.Listings()):
            platform.name = "posix"
            clock.monotonic.return_value = 0
            initial = read(self.ctx)
            self.assertTrue(read(self.ctx, initial["revision"])["unchanged"])
            clock.monotonic.return_value = policy.nodes.poll_seconds
            verified = read(self.peer, initial["revision"])
            self.assertEqual(verified["versions"], initial["versions"])
            self.assertNotEqual(verified["revision"], initial["revision"])
            clock.monotonic.return_value += policy.nodes.poll_seconds
            self.assertTrue(read(self.ctx, verified["revision"])["unchanged"])

    def test_manual_append_during_remote_delivery_keeps_project_exclusion(self):
        ticket = self.invoke("ticket-create", project="demo", goal="Start")
        tid, owner = ticket["id"], ticket["pm"]
        self.steps = iter(["Original", "First response", "Second response"])
        self.run_ticket(owner)
        self.ctx.runtime.dispatch.reset_mock()
        self.peer.cluster.id = "schedule-peer"
        self.assertIsNotNone(self.peer.cluster.register())
        self.peer.cfg["llm"]["model"] = "fixture"
        now = int(self.ctx.clock.now()["ts"])
        for node in (self.ctx, self.peer):
            node.api.substitute("clock.now", lambda c, p: dict(ts=now, iso=c.clock.iso(now)))
        initial = self.invoke("ticket-schedule", id=tid, action="get")
        self.invoke("ticket-schedule", id=tid, action="save", revision=initial["revision"],
                    text="Scheduled second", llm_profile="default", after_seconds=1)
        now += 1

        def manual(route, payload):
            if route == "store.update" and payload.get("fn") == "tickets.append":
                self.invoke("ticket-message", id=tid, text="Manual first")

        with patch.object(self, "intercept", manual):
            self.assertFalse(self.remote("ticket-due")["result"]["accepted"])
        self.ctx.runtime.dispatch.assert_called_once()
        self.peer.runtime.dispatch.assert_not_called()
        self.assertEqual(self.invoke("ticket-replay", id=tid)["queued"], 1)
        self.run_ticket(owner)
        self.assertEqual(self.current_input(self.requests[-1]), user_input("Manual first"))
        with self.ctx.storage.claim("agent/projects", "demo") as held:
            self.assertTrue(held)
            blocked = self.remote("ticket-message", id=tid, text="Blocked")
            self.assertEqual(blocked["result"]["code"], "scope_busy", blocked)
        self.assertEqual(self.remote("ticket-due")["result"]["accepted"], [tid])
        self.peer.runtime.dispatch.assert_called_once()
        self.run_ticket(owner)
        self.assertEqual(self.current_input(self.requests[-1]), user_input("Scheduled second"))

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
        self.assertEqual(self.current_input(self.requests[-1]), user_input(args["text"]))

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

    def test_knowledge_revision_lifetime_across_storage_nodes(self):
        import sqlite3
        from hive_policy import knowledge_path

        self.invoke("projects-create", name="neighbor")
        self.peer.cfg["todos"].update(self.ctx.cfg["todos"])
        self.peer.api.substitute("net.request", self.ctx.api.route("net.request")["fn"])
        root = self.directory / "agent/logs/vectors/knowledge"

        def save(project, text, *, failed=False):
            request = dict(section="knowledge", project=project)
            revision = self.invoke("library-control", **request)["revision"]
            change = dict(confirm=True, revision=revision, action="save", name="guide.md", text=text)
            response = self.remote("library-control", **request, change=change)
            self.assertEqual(response["ok"], not failed, response)
            record = self.ctx.api.call("store.read", dict(module="agent/projects",
                                       path=knowledge_path(project)))["value"]
            return record, next(root.rglob(record["revision"] + ".sqlite3"))

        first, path = save("demo", "First")
        other, neighbor = save("neighbor", "First")
        self.assertNotEqual(first["revision"], other["revision"])
        self.assertNotEqual(path.parent, neighbor.parent)
        with sqlite3.connect(path) as reader:
            _, kind, identity, dimensions = json.loads(reader.execute("SELECT identity FROM state").fetchone()[0])
        reader.close()
        self.assertEqual(identity[-1], ["demo", first["revision"]])
        target = dict(module="agent/projects", path=knowledge_path("demo"))
        copy = self.ctx.api.call("store.read", target)["value"]
        copy["sources"][0]["text"] = "Changed only in the caller"
        self.assertEqual(self.ctx.api.call("store.read", target)["value"], first)
        with sqlite3.connect(path) as reader:
            key, = reader.execute("SELECT digest FROM content").fetchone()
        reader.close()
        for node in (self.ctx, self.peer):
            with node.storage.vectors("agent/logs", kind, identity, dimensions).detached() as private:
                self.assertIn(key, private.known([key]))
                private.update({"private": [0.0] * dimensions})
            with node.storage.vectors("agent/logs", kind, identity, dimensions) as live:
                self.assertFalse(live.known(["private"]))
        for forged in (other, dict(first, width=first["width"] + 1), dict(first, sources=[])):
            refused = self.peer.api.call("store.cas", dict(target, expected=first, value=forged))
            self.assertEqual(refused.get("code"), "knowledge_identity")

        def conflict(route, payload):
            if route == "store.cas" and payload["path"] == target["path"]:
                payload["expected"] = None

        with patch.object(self, "intercept", conflict):
            self.assertEqual(save("demo", "Unpublished", failed=True), (first, path))
        self.assertEqual(set(root.rglob("*.sqlite3")), {path, neighbor})
        saved, current = save("demo", "Replacement")
        self.assertEqual(saved["sources"][0]["text"], "Replacement")
        with self.assertRaises(ValueError):
            self.peer.storage.prune_knowledge("demo", first["revision"])
        for node in (self.ctx, self.peer):
            retired = node.storage.vectors("agent/logs", kind, identity, dimensions)
            retired.existing = True
            with self.assertRaises(sqlite3.OperationalError), retired as db:
                db.known(["stale"])
            with retired.detached() as private:
                self.assertFalse(private.known([key]))
        self.assertEqual(set(root.rglob("*.sqlite3")), {current, neighbor})
        deleted = self.remote("projects-delete", id="demo", confirm="demo", purge=True, owners={})
        self.assertTrue(deleted["ok"], deleted)
        self.assertFalse(self.ctx.api.call("store.read", target)["exists"])
        self.assertFalse(current.parent.exists())
        self.assertEqual(set(root.rglob("*.sqlite3")), {neighbor})
        self.assertEqual(self.peer.api.call("store.read", dict(target, path=knowledge_path("neighbor")))["value"], other)

    def test_purge_holds_project_through_final_effect_and_creation_holds_it_through_dispatch(self):
        purge = dict(id="demo", confirm="demo", purge=True, owners={})
        attempts = []

        def before_ticket_write(route, payload):
            if route == "store.write" and payload["module"] == "agent/tickets":
                attempts.append(self.ctx.demand_engine.run_callable("projects-delete", purge))

        def during_dispatch(_request):
            attempts.append(IsolatedContext().run(self.ctx.demand_engine.run_callable, "projects-delete", purge))
            return dict(ok=True)

        self.intercept = before_ticket_write
        self.peer.runtime.dispatch.side_effect = during_dispatch
        response = self.remote("ticket-create", project="demo", goal="New")
        self.assertTrue(response["ok"], response)
        ticket = response["result"]
        self.peer.runtime.dispatch.assert_called_once()
        self.assertEqual([x["result"].get("code") for x in attempts], ["scope_busy", "scope_busy"])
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
        record = dict(module="agent/projects", path="demo-id.yaml")
        original = self.ctx.api.call("store.read", record)["value"]
        self.assertEqual(original["name"], "demo-id")
        rename = dict(id="demo--id", name="Attempts alias")
        with self.ctx.storage.claim("agent/projects", "demo-id") as active:
            self.assertTrue(active)
            response = self.remote("projects-rename", **rename)
            self.assertFalse(response["ok"], response)
            self.assertEqual(response["result"].get("code"), "scope_busy", response)
            self.assertEqual(self.ctx.api.call("store.read", record)["value"], original)
            unaffected = self.remote("ticket-create", project="demo")
            self.assertTrue(unaffected["ok"], unaffected)
        self.assertEqual(self.ctx.api.call("store.read", record)["value"], original)
        response = self.remote("projects-rename", **rename)
        self.assertTrue(response["ok"], response)
        saved = self.ctx.api.call("store.read", record)["value"]
        self.assertEqual((saved["id"], saved["name"]), ("demo-id", rename["name"]))

    def test_local_and_remote_deletion_wait_for_admitted_embedding_after_return(self):
        first = "a" * policy.recall.digest_chars
        self.steps = iter(["Delivered", "Delivered"])
        for remote in (False, True):
            entered, release, inspected = threading.Event(), threading.Event(), threading.Event()

            def hold(inputs):
                if first in inputs:
                    entered.set()
                    release.wait(policy.defaults.runtime.future_timeout)

            def observe(route, payload):
                if route == "cluster.store.claim.acquire" and payload.get("key") == "index-page/" + sid:
                    inspected.set()

            self.embedding_error = hold
            ticket = self.invoke("ticket-create", project="demo", goal=first + "tail")
            tid, sid = ticket["id"], ticket["pm"]
            request = dict(project="demo", ids=[tid], owners={tid: sid}, permanent=True)
            with ThreadPoolExecutor() as pool:
                try:
                    self.run_ticket(sid)
                    self.assertTrue(entered.wait(policy.acceptance.join_seconds))
                    stopped = self.ctx.runtime._indexing[sid]["stop"]
                    with patch.object(self, "intercept", observe):
                        operation = self.remote if remote else self.invoke
                        deleted = pool.submit(operation, "ticket-delete", **request)
                        self.assertTrue((inspected if remote else stopped).wait(policy.acceptance.join_seconds))
                        self.assertFalse(deleted.done(), "Removal must wait for the outstanding page")
                        self.assertEqual(self.ctx.api.call("tickets.journal", dict(id=sid))["value"]["id"], sid)
                finally:
                    release.set()
                result = deleted.result(timeout=policy.acceptance.join_seconds)
                self.assertEqual((result["result"] if remote else result)["deleted"], [tid])
                self.assertFalse(self.ctx.storage.vector_inventory("agent/logs", ["memory"], ["demo", tid, sid]))

    def test_claimed_deletion_reclaims_verified_private_files_and_idle_locks(self):
        ticket = self.invoke("ticket-create", project="demo", request_id="cleanup", goal="Collect one result")
        tid, sid = ticket["id"], ticket["pm"]
        self.steps = iter(["Collected"])
        head = self.run_ticket(sid)
        uid = head["journal"]["id"]
        agent = self.directory / "agent"
        logs = agent / "logs"
        call = self.ctx.api.call
        for marker in (f"context/{uid}/owned.json", f"wire/{sid}/practice-99.jsonl"):
            call("store.write_text", dict(module="agent/logs", path=marker, text="owned"))
            old = logs / ".locks" / (_files.safe_id(marker) + ".lock")
            self.assertFalse(old.exists(), "A normal writer left a per-file lock")
            old.touch()
        unrelated = logs / ".locks" / "wire-retained-practice-1.jsonl.lock"
        unrelated.touch()
        lease = dict(module="agent/nodes", path="leases/test-owned.yaml")
        value = dict(project="demo", owner=sid, ticket=tid, token="owned", node="test", epoch=1, state="held",
                     expires_at=self.ctx.clock.now()["ts"] + policy.nodes.lease_ttl_seconds)
        self.assertTrue(call("store.cas", dict(lease, expected=None, value=value))["ok"])
        inputs = dict(project="demo", ids=[tid], owners={tid: sid}, permanent=True)
        self.assertEqual(self.ctx.demand_engine.run_callable("ticket-delete", inputs)["result"]["code"], "delete_conflict")
        self.assertEqual(call("store.read", lease)["value"], value)
        self.assertTrue(call("store.cas", dict(lease, expected=value, value=dict(value, state="released")))["ok"])
        canonical = dict(module="agent/nodes", path=execution_lease_path(sid))
        original = call("store.read", canonical)["value"]
        for damaged in (dict(value, expires_at=True), {}, ["unreadable"]):
            self.assertTrue(call("store.cas", dict(canonical, expected=original, value=damaged))["ok"])
            denied = self.ctx.demand_engine.run_callable("ticket-delete", inputs)["result"]
            self.assertEqual(denied["code"], "delete_conflict")
            self.assertIn("lease_corrupt", denied["error"])
            self.assertEqual(call("store.read", canonical)["value"], damaged)
            self.assertTrue(call("store.cas", dict(canonical, expected=damaged, value=original))["ok"])
        for module, key in (("agent/tickets", tid), ("agent/logs", sid)):
            with self.ctx.storage.claim(module, key) as granted:
                self.assertTrue(granted)
                self.assertEqual(self.ctx.demand_engine.run_callable("ticket-delete", inputs)["result"]["code"], "delete_conflict")
                self.assertEqual(self.invoke("ticket-get", id=tid)["pm"], sid)
        self.invoke("ticket-delete", **inputs)
        self.assertTrue(unrelated.is_file())
        for rel in ("logs/.locks", "logs/sessions", "logs/wire", "logs/context", "logs/summaries",
                    "logs/journals", "tickets/.locks/claims", "tickets/requests", "tickets/deletions", "nodes/leases"):
            self.assertEqual([p for p in (agent / rel).rglob("*") if p.is_file() and p != unrelated], [], rel)
        self.assertTrue(any((agent / "tickets/.locks/sequences").iterdir()))

    def test_recovery_resumes_confirmed_deletion_without_rebinding(self):
        self.invoke("projects-create", name="kept")
        kept = self.invoke("ticket-create", project="kept", request_id="retained")
        for project, purge in (("demo", False), ("remove", True)):
            if purge:
                self.invoke("projects-create", name=project)
            batch = [self.invoke("ticket-create", project=project, request_id=name)
                     for name in ("first", "second")]
            owners = {ticket["id"]: ticket["pm"] for ticket in batch}
            active = []

            def interrupt(route, payload):
                if route == "store.remove_dir" and payload["module"] == "agent/tickets":
                    active.append(payload["path"])
                    if len(active) == 2:
                        raise OSError("Interrupted while purging private directories")

            self.intercept = interrupt
            if purge:
                result = self.remote("projects-delete", id=project, confirm=project, owners=owners, purge=True)
            else:
                result = self.remote("ticket-delete", project=project, ids=list(owners), owners=owners, permanent=True)
            self.intercept = None
            self.assertFalse(result["ok"], result)
            self.assertEqual(len(active), 2, result)
            pending = self.directory / "agent/tickets/deletions" / (project + ".yaml")
            self.assertTrue(pending.exists())
            self.assertEqual(len(self.invoke("ticket-list", project=project)["items"]), 1)
            reply = self.invoke("ticket-recover")
            self.assertFalse(reply.get("issues"), reply)
            self.assertFalse(pending.exists())
            self.assertEqual(self.invoke("ticket-list", project=project)["items"], [])
            self.assertEqual(project in {row["id"] for row in self.invoke("projects-list")["items"]}, not purge)
            self.assertEqual(self.invoke("ticket-get", id=kept["id"])["pm"], kept["pm"])
            self.assertFalse(self.invoke("ticket-recover").get("issues"))

    def test_recovery_releases_project_name_after_final_purge_write(self):
        marker = self.directory / "agent/tickets/deletions/demo.yaml"

        def interrupt(route, payload):
            if route == "store.remove" and payload.get("path") == "deletions/demo.yaml":
                raise OSError("Final intent removal interrupted")

        self.intercept = interrupt
        result = self.remote("projects-delete", id="demo", confirm="demo", owners={}, purge=True)
        self.intercept = None
        self.assertFalse(result["ok"], result)
        self.assertTrue(marker.exists())
        self.assertNotIn("demo", {row["id"] for row in self.invoke("projects-list")["items"]})
        for denied in (self.remote("projects-create", name="demo"),
                       self.ctx.demand_engine.run_callable("projects-create", dict(name="demo"))):
            self.assertFalse(denied["ok"], denied)
            self.assertEqual(denied["result"].get("code"), "scope_busy", denied)
        self.assertFalse(self.invoke("ticket-recover").get("issues"))
        self.assertFalse(marker.exists())
        self.invoke("projects-create", name="demo")
        ticket = self.invoke("ticket-create", project="demo")
        self.assertFalse(self.invoke("ticket-recover").get("issues"))
        self.assertEqual(self.invoke("ticket-get", id=ticket["id"])["pm"], ticket["pm"])

    def test_revoked_project_claim_fences_delete_inside_journal_claim(self):
        ticket = self.invoke("ticket-create", project="demo")
        revoked = []

        def revoke(route, payload):
            if route == "store.update" and payload["module"] == "agent/artifacts":
                outer, ticket_claim, journal = payload["_outer_claims"]
                self.assertEqual((journal["module"], journal["key"]), ("agent/logs", ticket["pm"]))
                self.assertEqual(payload["_claim"]["key"], "index-purge/" + ticket["pm"])
                self.assertEqual(ticket_claim["module"], "agent/tickets")
                self.assertEqual(outer["module"], "agent/projects")
                revoked.append(self.ctx.node_rpc("cluster.store.claim.release", outer)["released"])

        self.intercept = revoke
        result = self.remote("projects-delete", id="demo", confirm="demo", purge=True,
                             owners={ticket["id"]: ticket["pm"]})
        self.assertEqual(revoked, [True], result)
        self.assertFalse(result["ok"], result)
        self.assertEqual(self.invoke("ticket-get", id=ticket["id"])["pm"], ticket["pm"])
        self.assertTrue(self.ctx.api.call("tickets.journal", dict(id=ticket["pm"]))["value"])

    def test_initial_write_recovery_uses_the_same_request_and_never_rebuilds_deleted_work(self):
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
        self.ctx.runtime.dispatch.assert_not_called()
        self.peer.runtime.dispatch.assert_not_called()
        conflict = self.ctx.demand_engine.run_callable("ticket-create", dict(args, goal="Different"))
        self.assertEqual(conflict["result"]["code"], "request_conflict")
        ticket = self.invoke("ticket-create", **args)
        self.assertEqual((ticket["id"], ticket["pm"]), (journal["ticket"], journal["id"]))
        self.assertEqual(self.ctx.api.call("tickets.journal", dict(id=ticket["pm"]))["value"], journal)
        self.assertTrue(self.invoke("ticket-create", **args)["reused"])
        self.ctx.runtime.dispatch.assert_called_once()
        self.assertEqual(len(self.invoke("ticket-list", project="demo")["items"]), 1)
        self.invoke("ticket-delete", project="demo", ids=[ticket["id"]], permanent=True,
                    owners={ticket["id"]: ticket["pm"]})

        def fail_ticket(route, payload):
            if route == "store.write" and payload["module"] == "agent/tickets":
                delayed.append(payload)
                raise OSError("injected ticket write failure")

        delayed = []
        self.intercept = fail_ticket
        args.update(request_id="first", goal="Recover first write")
        self.assertFalse(self.remote("ticket-create", **args)["ok"])
        first = self.invoke("ticket-create", **args)
        self.assertEqual(first["id"], delayed[0]["value"]["id"])
        self.assertTrue(self.invoke("ticket-create", **args)["reused"])
        self.assertFalse(self.remote("ticket-create", **dict(args, request_id="abandoned"))["ok"])
        self.invoke("projects-delete", id="demo", confirm="demo", purge=True, owners={first["id"]: first["pm"]})
        self.invoke("projects-create", name="demo")
        for write in delayed:
            replay = {k: v for k, v in write.items() if not k.startswith("_")}
            self.assertFalse(self.ctx.api.call("store.write", replay)["ok"])
        self.invoke("ticket-recover")
        for folder in ("tickets/requests", "tickets/deletions", "logs/sessions"):
            self.assertFalse(list((self.directory / "agent" / folder).rglob("*")))
        self.assertEqual(self.invoke("ticket-list", project="demo")["items"], [])

    def test_ticket_writers_recheck_project_at_commit_and_do_not_resume_after_archive(self):
        self.steps = iter(["Done"])
        ticket = self.invoke("ticket-create", project="demo", goal="Start")
        tid, sid = ticket["id"], ticket["pm"]
        self.run_ticket(sid)
        pending = self.invoke("ticket-create", project="demo", goal="Wait")
        self.invoke("ticket-freeze", id=pending["id"])
        self.ctx.runtime.dispatch.reset_mock()
        for name, args in (
            ("ticket-note", dict(id=tid, text="Late note")),
            ("ticket-edit", dict(id=tid, project="demo", owner=sid, version=0, title="Late", note="")),
            ("ticket-edit", dict(id=tid, project="demo", owner=sid, version=0, archived=True)),
            ("ticket-close", dict(id=tid, verdict="accepted")),
            ("ticket-freeze", dict(id=tid)),
            ("ticket-unfreeze", dict(id=pending["id"])),
        ):
            with self.subTest(action=name, archive=args.get("archived")):
                target = args["id"]
                before = self.invoke("ticket-get", id=target)
                journal = self.ctx.api.call("tickets.journal", dict(id=before["pm"]))["value"]
                def archive(route, payload):
                    if route == "store.update" and payload["module"] == "agent/tickets":
                        self.invoke("projects-archive", id="demo", archived=True)

                with patch.object(self, "intercept", archive):
                    denied = self.remote(name, **args)
                self.assertFalse(denied["ok"], denied)
                self.assertEqual(denied["result"].get("code"), "project_archived", denied)
                self.invoke("projects-archive", id="demo", archived=False)
                self.assertEqual(self.invoke("ticket-get", id=target), before)
                self.assertEqual(self.ctx.api.call("tickets.journal", dict(id=before["pm"]))["value"], journal)
                self.ctx.runtime.dispatch.assert_not_called()
                self.peer.runtime.dispatch.assert_not_called()

    def test_idle_project_never_bypasses_project_admission(self):
        self.peer.cluster.id = "idle-peer"
        self.assertIsNotNone(self.peer.cluster.register())
        self.peer.cfg["llm"]["model"] = "fixture"
        self.steps = iter(["Done"])
        ticket = self.invoke("ticket-create", project="demo", goal="Start")
        tid, sid = ticket["id"], ticket["pm"]
        self.run_ticket(sid)
        self.ctx.runtime.dispatch.reset_mock()
        request = dict(id=tid, text="Not a scheduled send", llm_profile="default", idle_project="demo")
        journal = self.ctx.api.call("tickets.journal", dict(id=sid))["value"]
        before = self.invoke("ticket-get", id=tid)
        for holder, sender in ((self.ctx, self.peer), (self.peer, self.ctx), (self.peer, self.peer)):
            with holder.storage.claim("agent/projects", "demo") as acquired:
                self.assertTrue(acquired)
                for name, payload in (("ticket-message", request), ("ticket-note", dict(id=tid, text="Late"))):
                    result = sender.demand_engine.run_callable(name, payload)
                    self.assertFalse(result["ok"], result)
                    self.assertEqual(result["result"]["code"], "scope_busy", result)
        self.assertEqual(self.ctx.api.call("tickets.journal", dict(id=sid))["value"], journal)
        self.assertEqual(self.invoke("ticket-get", id=tid), before)
        self.ctx.runtime.dispatch.assert_not_called()
        self.peer.runtime.dispatch.assert_not_called()
        self.assertTrue(self.remote("ticket-message", **request)["ok"])
        self.peer.runtime.dispatch.assert_called_once()

    def test_delayed_input_rechecks_close_pause_and_archive_before_commit(self):
        self.steps = iter(["Done", "Consumed"] * 3)
        for action, error in (("ticket-close", "ticket_closed"), ("ticket-freeze", "ticket_frozen"),
                              ("projects-archive", "project_archived")):
            with self.subTest(action=action):
                ticket = self.invoke("ticket-create", project="demo", goal="First")
                tid, sid = ticket["id"], ticket["pm"]
                self.run_ticket(sid)
                accepted = dict(id=tid, text="More", request_id="accepted")
                self.invoke("ticket-message", **accepted)
                self.run_ticket(sid)
                self.ctx.runtime.dispatch.reset_mock()

                def change(route, payload):
                    if route != "store.update" or payload.get("fn") != "tickets.append":
                        return
                    if action == "projects-archive":
                        self.invoke(action, id="demo", archived=True)
                    elif action == "ticket-close":
                        self.invoke(action, id=tid, verdict="accepted")
                    else:
                        self.invoke(action, id=tid)

                self.intercept = change
                delayed = self.remote("ticket-message", id=tid, text="Do not commit", request_id="late")
                self.intercept = None
                self.assertFalse(delayed["ok"], delayed)
                self.assertEqual(delayed["result"]["code"], error)
                self.assertEqual(self.invoke("ticket-message", **accepted)["effects"], [])
                messages = self.ctx.api.call("tickets.journal", dict(id=sid))["value"]["messages"]
                self.assertEqual([m["content"] for m in messages if m.get("kind") == "human"], ["More"])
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

    def test_creation_retry_requires_ownership_at_the_exact_committed_revision(self):
        args = dict(project="demo", goal="Check ownership", request_id="retry")
        ticket = self.invoke("ticket-create", **args)
        self.steps = iter(["Reply"])
        self.run_ticket(ticket["pm"])
        initial = self.ctx.api.call("tickets.journal", dict(id=ticket["pm"]))
        path, head = initial["path"], initial["value"]
        log = self.ctx.storage.journal("agent/logs", head["journal"])
        number = head["journal"]["last"]
        changes = [(bucket, number, log.read(bucket, number)[str(number)]) for bucket in ("practice", "timeline")]

        def publish(before, changes):
            current = dict(before, journal=dict(before["journal"], **log.reference()))
            saved = self.ctx.storage.publish("agent/logs", path, log, before, current, changes)
            self.assertTrue(saved["ok"])
            return current

        def retry():
            original = log.path.read_bytes()
            result = self.remote("ticket-create", **args)
            self.assertEqual(log.path.read_bytes(), original)
            return result

        stage = log._stage

        def without_owner(changes, *, identity):
            self.assertIsNotNone(identity)
            stage(changes)

        self.assertTrue(retry()["result"]["reused"])
        with patch.object(log, "_stage", without_owner):
            head = publish(head, changes)
            rejected = retry()["result"]
            self.assertEqual((rejected["code"], rejected["status"]), ("request_incomplete", 409))
            head = publish(head, [])
            rejected = retry()["result"]
            self.assertEqual((rejected["code"], rejected["status"]), ("request_incomplete", 409))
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

    def test_root_workspace_rechecks_superseded_publication_and_invalid_base64(self):
        root = self.directory / "workspace"
        root.mkdir()
        self.invoke("projects-set-root", id="demo", root=str(root))
        ticket = self.invoke("ticket-create", project="demo")
        args = dict(project="demo", layer="ticket", ticket=ticket["id"], path="out.txt")
        plan = self.ctx.api.call("artifacts.save", dict(args, content="Old"))
        first, delayed = plan["effects"]
        self.assertTrue(self.ctx.runtime.apply(dict(effect=first))["ok"])
        result = self.invoke("artifacts-write", **args, content="New")
        target = root / result["workspace_path"]
        self.assertEqual(target.read_bytes(), b"New")
        old = self.ctx.runtime.apply(dict(effect=delayed))["applied"][0]
        self.assertEqual((old["written"], old["superseded"]), (False, True))
        for text in ("Q!UJD", "Q", "AA==#"):
            failure = self.ctx.demand_engine.run_callable("artifacts-write", dict(args, encoding="base64", content=text))
            self.assertFalse(failure["ok"])
            self.assertEqual((failure["result"]["status"], failure["result"]["code"]), (400, "invalid_base64"))
        self.assertEqual(target.read_bytes(), b"New")
        download = self.invoke("ticket-download", id=ticket["id"], path=args["path"])
        self.assertEqual(bytes.fromhex(download["hex"]), b"New")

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
        for path, expected in (("keep.txt", b"keep"), ("out.txt", b"unrelated")):
            kept = self.invoke("ticket-download", id=second["id"], path=path)
            self.assertEqual(bytes.fromhex(kept["hex"]), expected)
