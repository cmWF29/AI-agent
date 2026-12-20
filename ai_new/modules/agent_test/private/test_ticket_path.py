"""Offline integration through the real demand, storage, return and replay boundaries."""
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from _fixtures import stage, write_config
from ai_new.modules.agent_common.boot.private._boot import Context, _build


class TicketPathTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        stage(self.directory)
        write_config(self.directory, dict(server=dict(host="127.0.0.1", port=0, token=""),
                                         api=dict(internal_call_mode="enforce")))
        self.enterContext(patch.dict(os.environ, AI_NEW_DATA=str(self.directory)))
        self.ctx = Context(Path.cwd())
        _build(self.ctx, start_phase=False)
        self.addCleanup(self.ctx.http.server_close)
        self.ctx.runtime.dispatch = Mock(return_value=dict(ok=True))
        self.ctx.cfg["llm"].update(model="fixture", base_url="http://localhost:11434/v1")
        self.ctx.cfg["todos"]["embedding_model"] = "fixture"
        self.requests = []
        self.steps = iter([dict(todos=[dict(input="child", tools=[])]),
                           dict(done=dict(input="returned")), dict(done=dict(input="delivered"))])

        async def fake_chat(ctx, payload):
            messages = payload["messages"]
            self.requests.append(messages[-1]["content"])
            content = json.dumps(next(self.steps))
            return dict(content=content, finish="stop", wire=dict(request=json.dumps(messages), response=content))

        async def offline(ctx, payload):
            if payload["method"] == "GET":
                return dict(ok=True, text=json.dumps(dict(models=[dict(name="fixture", digest="offline")])))
            batch = json.loads(payload["body"])["input"]
            return dict(ok=True, text=json.dumps(dict(embeddings=[[1.0, 0.0] for item in batch])))

        self.ctx.api.substitute("net.request", offline)
        self.ctx.api.substitute("net.request_stream", offline)
        self.ctx.api.substitute("llm.chat", fake_chat)

    def invoke(self, name, /, **payload):
        response = self.ctx.demand_engine.run_callable(name, payload)
        self.assertTrue(response.get("ok"), str(response)[:800])
        return response["result"]

    def test_pause_preflights_the_entire_batch_before_writing(self):
        self.invoke("projects-create", name="demo")
        ticket = self.invoke("ticket-create", project="demo", goal="Test", title="Test")
        tid, owner = ticket["id"], ticket["pm"]
        plan = self.ctx.api.call("tickets.freeze", {"id": tid})
        self.assertEqual(len(plan["effects"]), 2)
        del plan["effects"][1]["args"]["now"]
        with self.assertRaisesRegex(self.ctx.ApiError, "apply_freeze.in.now"):
            self.ctx.api.call("runtime.apply", {"effect": plan["effects"]})
        self.assertFalse(self.invoke("ticket-get", id=tid)["frozen"])
        self.assertEqual(self.invoke("ticket-freeze", id=tid)["locked"], [owner])
        self.ctx.runtime.dispatch.reset_mock()
        self.assertEqual(self.invoke("ticket-unfreeze", id=tid)["released"], [owner])
        self.ctx.runtime.dispatch.assert_called_once()

    def test_model_stream_through_registered_transport(self):
        from unittest.mock import AsyncMock
        from ai_new.modules.agent_common import llm, net
        from ai_new.modules.agent_common.net.private import _client
        from ai_new.modules.agent_test.private.test_net_client import Reader, Writer

        self.ctx.api.substitute("net.request_stream", net._route_request_stream)
        self.ctx.api.substitute("llm.chat", llm._route_chat)
        fragments = [b'{"message":{"content":"hel"},"done":false}\n',
                     b'{"message":{"content":"lo"},"done":true,"done_reason":"stop"}\n']
        observed = []
        with patch.object(_client, "_connect", AsyncMock(return_value=(Reader(fragments), Writer()))), \
             patch.object(_client, "_read_status", AsyncMock(return_value=(200, {}))):
            reply = self.ctx.api.call("llm.chat", dict(messages=[dict(role="user", content="hello")],
                                                       cancel=dict(id="session", since=0), stop_when=observed.append,
                                                       response_format=dict(type="json_schema", json_schema=dict(
                                                           name="answer", schema=dict(type="object")))))
        self.assertTrue(reply.get("ok"), reply.get("error"))
        self.assertEqual(reply["content"], "hello")
        self.assertEqual(observed, ["hel", "lo"])

    def test_declared_input_precedes_side_effects(self):
        with self.assertRaisesRegex(self.ctx.ApiError, "ticket-create.input.meta"):
            self.invoke("ticket-create", project="demo", meta={"profiel": "pc"})
        with self.assertRaisesRegex(self.ctx.ApiError, "interrupt"):
            self.invoke("ticket-message", id="unknown", text="hello", interrupt=1)
        self.ctx.runtime.dispatch.assert_not_called()

    def test_login_and_logout(self):
        account = self.ctx.cfg["server"]["auth"]
        account.update(enabled=True, username="owner", salt="fixture",
                       password_hash=hashlib.sha256(b"fixture:example").hexdigest())
        self.assertTrue(self.invoke("auth-status")["enabled"])
        session = self.invoke("auth-login", username="owner", password="example", peer="local")
        self.assertEqual(session["username"], "owner")
        self.assertTrue(self.invoke("auth-logout", token=session["token"])["removed"])

    def test_project_and_ticket_management(self):
        self.invoke("projects-create", name="demo")
        self.invoke("projects-rename", id="demo", name="renamed")
        self.assertEqual(self.invoke("projects-list")["items"][0]["name"], "renamed")
        workspace = self.directory / "workspace"
        workspace.mkdir()
        self.invoke("projects-set-root", id="demo", root=str(workspace))
        self.assertIn("fixture", [item["model"] for item in self.invoke("ticket-models")["items"]])
        ticket = self.invoke("ticket-create", project="demo", title="Test")
        tid, owner = ticket["id"], ticket["pm"]
        self.invoke("ticket-edit", id=tid, project="demo", owner=owner, version=0, title="Edited", note="Note")
        self.assertEqual(self.invoke("ticket-list", project="demo")["items"][0]["title"], "Edited")
        self.assertEqual(self.invoke("ticket-note", id=tid, text="saved")["note"], "saved")
        self.invoke("ticket-delete", project="demo", ids=[tid], owners={tid: owner}, permanent=True)
        self.assertFalse(self.invoke("ticket-list", project="demo")["items"])
        self.assertTrue(workspace.is_dir())

    def test_cleanup_requires_the_reviewed_batch(self):
        path = self.directory / "agent/logs/sessions/.yaml"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("status: idle\n", encoding="utf8")
        report = self.invoke("ticket-storage")
        self.assertEqual(report["counts"]["unbound"], 1)
        denied = self.ctx.demand_engine.run_callable("ticket-history-cleanup", {"review": "stale"})
        self.assertFalse(denied["ok"])
        self.assertTrue(path.exists())
        self.invoke("ticket-history-cleanup", review=report["review"])
        self.assertFalse(path.exists())

    def test_ticket_round_trip(self):
        self.invoke("projects-create", name="demo")
        ticket = self.invoke("ticket-create", project="demo", goal="Test", title="Test", request_id="r1")
        self.ctx.runtime.dispatch.assert_called_once()
        result = self.ctx.runtime._run_demand("ticket-run", {"id": ticket["pm"]})
        self.assertTrue(result["ok"])
        self.assertEqual(len(self.requests), 3, result["result"]["rec"]["meta"])
        self.assertEqual(self.requests[0], "[User input]\nTest")
        self.assertEqual(self.requests[1], "[Parent assignment]\nchild")
        self.assertIn("returned", self.requests[2])
        tid = ticket["id"]
        replay = self.invoke("ticket-replay", id=tid)
        self.assertEqual([turn["depth"] for turn in replay["turns"]], [0, 1, 0])
        self.assertEqual([msg["content"] for msg in replay["messages"]], ["delivered"])
        self.invoke("projects-delete", id="demo", purge=True, confirm="demo", owners={tid: ticket["pm"]})
        self.assertEqual([f for f in self.directory.rglob("*") if f.is_file()
                          and tid.lower() in str(f).lower() and f.suffix != ".lock"], [])

    def test_followup_starts_with_its_own_input(self):
        self.invoke("projects-create", name="demo")
        args = dict(project="demo", goal="Original", title="Original", request_id="r1")
        ticket = self.invoke("ticket-create", **args)
        tid = ticket["id"]
        self.assertEqual(self.invoke("ticket-create", **args)["id"], tid)
        self.ctx.runtime.dispatch.assert_called_once()
        self.steps = iter([dict(done=dict(input="first")), dict(done=dict(input="second"))])
        self.ctx.runtime._run_demand("ticket-run", {"id": ticket["pm"]})
        self.assertTrue(self.invoke("ticket-freeze", id=tid)["frozen"])
        self.assertFalse(self.invoke("ticket-unfreeze", id=tid)["frozen"])
        self.invoke("ticket-message", id=tid, text="Followup")
        self.ctx.runtime._run_demand("ticket-run", {"id": ticket["pm"]})
        self.assertEqual(self.requests, ["[User input]\nOriginal", "[User input]\nFollowup"])
        replay = self.invoke("ticket-replay", id=tid)
        self.assertEqual([m["content"] for m in replay["messages"] if m["kind"] == "delivery"],
                         ["first", "second"])

    def test_selected_tool_returns_the_written_deliverable(self):
        self.invoke("projects-create", name="demo")
        ticket = self.invoke("ticket-create", project="demo", goal="Test", title="Test", request_id="r1")
        self.steps = iter([dict(todos=[dict(input="save", tools=[
            dict(name="artifact_write", arguments=dict(path="result.txt", content="partial"))])]),
            dict(done=dict(input="saved")), dict(done=dict(input="delivered"))])
        response = self.ctx.runtime._run_demand("ticket-run", {"id": ticket["pm"]})
        self.assertEqual(len(self.requests), 3, response["result"]["rec"]["meta"])
        self.assertIn("result.txt", self.requests[1])
        self.assertIn("saved", self.requests[2])
        saved = self.invoke("ticket-file", id=ticket["id"], path="result.txt")
        self.assertEqual(saved["result"]["text"], "partial")
        self.assertEqual(self.invoke("ticket-files", id=ticket["id"])["items"][0]["path"], "result.txt")
        download = self.invoke("ticket-download", id=ticket["id"], path="result.txt")
        self.assertEqual(bytes.fromhex(download["hex"]), b"partial")
        self.invoke("ticket-close", id=ticket["id"], verdict="accepted")
        self.assertEqual(self.invoke("ticket-get", id=ticket["id"])["status"], "closed")
        self.assertEqual(len(self.invoke("ticket-replay", id=ticket["id"])["turns"]), 3)

    def test_failed_persistence_prevents_dispatch(self):
        self.invoke("projects-create", name="demo")
        self.ctx.api.substitute("store.write", lambda ctx, p: dict(ok=False, code="disk_error"))
        response = self.ctx.demand_engine.run_callable("ticket-create",
                    dict(project="demo", goal="Test", title="Test", request_id="r1"))
        self.assertFalse(response["ok"])
        self.ctx.runtime.dispatch.assert_not_called()
        self.assertFalse(self.requests)

    def test_registered_routes_have_exactly_one_contract(self):
        import yaml

        declared = []
        for path in self.directory.glob("agent*/*/api.yaml"):
            declared.extend(yaml.safe_load(path.read_text(encoding="utf8"))["routes"])
        self.assertCountEqual(declared, self.ctx.api._routes.keys())

    def test_console_denies_internal_requests(self):
        handler = object.__new__(self.ctx.http.RequestHandlerClass)
        for path, name in (("/api/rpc/store/read", "ticket-get"),
                           ("/api/rpc/demand_engine/run", "ticket-run"),
                           ("/api/rpc/demand_engine/run", "todo-operation")):
            body = json.dumps(dict(id=name)).encode()
            handler.headers = {"Content-Length": str(len(body))}
            handler.rfile = io.BytesIO(body)
            with self.assertRaises(self.ctx.ApiError) as failure:
                handler._api("POST", path, None)
            self.assertEqual(failure.exception.code, "no_route")
        self.ctx.runtime.dispatch.assert_not_called()
