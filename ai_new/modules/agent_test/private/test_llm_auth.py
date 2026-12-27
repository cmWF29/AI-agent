"""Test LLM routes, the authentication gate, login and throttling."""
import asyncio
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from unittest import mock

from ai_new.modules.agent_common import llm
from ai_new.modules.agent_common.llm.private import _client
from ai_new.modules.agent import auth


class RelayTest(unittest.TestCase):
    def test_native_endpoint_default_respects_overrides_and_local_profiles(self):
        import yaml
        from ai_new.modules.agent_common.config.private import _loader

        config = Path(__file__).resolve().parents[2] / "agent_common/config/data"
        base = yaml.safe_load((config / "config.default.yaml").read_bytes())
        remote = dict(base_url=_client.DEEPSEEK + "/")
        profiles = dict(explicit=dict(remote, schema_first=True), other=dict(base_url="http://localhost"))
        selected = _loader.resolve(base, {"llm": dict(remote, profiles=profiles)}, {})["llm"]
        self.assertFalse(selected["schema_first"])
        self.assertTrue(selected["profiles"]["explicit"]["schema_first"])
        self.assertNotIn("schema_first", selected["profiles"]["other"])
        base["llm"]["native_tool_endpoints"] = []
        self.assertNotIn("schema_first", _loader.resolve(base, {"llm": remote}, {})["llm"])

    def selection_fixture(self, route):
        import yaml
        from ai_new.modules.agent_common.config.private import _loader

        config = Path(__file__).resolve().parents[2] / "agent_common/config/data"
        defaults = yaml.safe_load((config / "config.default.yaml").read_bytes())
        profile = yaml.safe_load((config / "pc-model.yaml").read_bytes())
        profile["llm"]["profiles"]["pc"]["think"] = True
        ctx = Ctx()
        ctx.cfg = _loader.resolve(defaults, {"pc_route": route}, profile)
        ctx.routes["config.get"] = lambda _request: self.fail("A selector must never read a remote credential.")
        choices = dict(type="array", items=dict(type="integer", enum=[1, 2]), uniqueItems=True, maxItems=2)
        schema = dict(type="object", properties=dict(requested_capability=dict(type="string"), selected=choices),
                      required=["requested_capability", "selected"], additionalProperties=False)
        payload = dict(local_only=True, llm_profile="pc",
                       messages=[dict(role="user", content="Selection input")],
                       response_format=dict(type="json_schema", json_schema=dict(name="note_selection",
                                                                                strict=True, schema=schema)))
        return ctx, payload

    def test_independent_selection_keeps_the_pc_route_and_ticket_settings_separate(self):
        for route in ("local", "relay"):
            with self.subTest(route=route):
                ctx, request = self.selection_fixture(route)
                profile = ctx.cfg["llm"]["profiles"]["pc"]
                if route == "relay":
                    ctx.cfg["llm"].update(base_url=_client.DEEPSEEK, model="remote", api_key="unused")
                requests = []
                selected = json.dumps(dict(requested_capability="Sample", selected=[2]))

                def stream(data):
                    requests.append(data)
                    return dict(ok=True, items=[dict(done=True, done_reason="stop",
                                                     message=dict(content=selected, thinking="hidden fixture"))])

                ctx.routes["net"] = stream
                estimate = asyncio.run(llm._input_size(ctx, request))
                self.assertEqual(estimate["capacity"], profile["context_length"])
                self.assertGreater(estimate["input_tokens"], 0)
                self.assertFalse(estimate["exact"])
                self.assertEqual(requests, [])
                for value in (False, True, None):
                    choice = dict(request, local_think=value)
                    reply = asyncio.run(llm._route_chat(ctx, choice))
                    self.assertEqual(reply["content"], selected)
                    data = requests[-1]
                    self.assertEqual(data["url"], profile["base_url"].removesuffix("/v1") + "/api/chat")
                    self.assertNotIn("Authorization", data["headers"])
                    body = json.loads(data["body"])
                    self.assertEqual(body["messages"], request["messages"])
                    self.assertEqual(body["model"], profile["model"])
                    self.assertEqual(body["format"], request["response_format"]["json_schema"]["schema"])
                    self.assertIs(body["think"], value is not False)
                    self.assertNotIn("tools", body)
                ordinary = dict(request, local_only=False)
                summary = dict(request, local_think=False, messages=[
                    dict(role="system", content="Summarize."), *request["messages"]])
                summary_body = llm._encode_call(ctx, summary, True)["payload"]
                self.assertIs(summary_body["think"], False)
                self.assertEqual(summary_body["messages"], summary["messages"])
                self.assertIs(llm._encode_call(ctx, ordinary, True)["payload"]["think"], True)
                self.assertFalse(llm._encode_call(ctx, dict(ordinary, local_think=False), True)["ok"])
                self.assertEqual(len(requests), 3)

    def test_independent_selection_fails_closed_before_credentials_or_transport(self):
        ctx, request = self.selection_fixture("relay")
        ctx.routes["net"] = lambda _: self.fail("A rejected request reached the network.")

        def reject(payload):
            for operation in (llm._input_size, llm._route_chat):
                answer = asyncio.run(operation(ctx, payload))
                self.assertFalse(answer["ok"])

        for override in (dict(llm_profile="default"), dict(llm_profile="missing"),
                         dict(tools=[{}]), dict(base_url=_client.DEEPSEEK),
                         dict(messages=[dict(role="system", content="previous")]),
                         dict(messages=request["messages"] * 2)):
            reject(dict(request, **override))
        self.assertFalse(asyncio.run(llm._route_chat(ctx, dict(request, response_format=None)))["ok"])
        pc = ctx.cfg["llm"]["profiles"]["pc"]
        for override in (dict(base_url=_client.DEEPSEEK), dict(model="fixture:cloud"),
                         dict(api_key="unexpected"), dict(context_length=None)):
            with mock.patch.dict(pc, override):
                reject(request)
        ctx.cfg.pop("pc_route")
        reject(request)

    def test_resident_relay_and_native_request_use_the_same_pc_profile(self):
        from scripts import pc_model
        from ai_new.modules.agent_common.config.private import _loader
        import yaml

        config = Path(__file__).resolve().parents[2] / "agent_common/config/data"
        defaults = yaml.safe_load((config / "config.default.yaml").read_bytes())
        profile = yaml.safe_load((config / "pc-model.yaml").read_bytes())
        ctx = Ctx()
        ctx.cfg = _loader.resolve(defaults, {"pc_route": "relay"}, profile)
        tools = [dict(type="function", function=dict(name="test", parameters=dict(type="object")))]
        request = dict(llm_profile="pc", messages=[dict(role="user", content="Probe")], tools=tools)
        wire = llm._encode_call(ctx, request, True)["payload"]
        warmup = pc_model.resident_settings()["warmup"]
        for field in ("model", "options", "keep_alive"):
            self.assertEqual(warmup[field], wire[field])
        effective = ctx.cfg["llm"]["profiles"]["pc"]
        self.assertEqual(wire["options"]["num_ctx"], effective["context_length"])
        self.assertEqual(wire["keep_alive"], effective["keep_alive"])
        self.assertIs(wire["think"], profile["llm"]["profiles"]["pc"]["think"])
        self.assertEqual(wire["tools"], tools)
        self.assertEqual(pc_model.Inference.models, {
            "/api/chat": wire["model"], "/api/embed": profile["todos"]["embedding_model"]})

    def test_resident_has_one_launch_and_refuses_a_concurrent_owner(self):
        import os
        import subprocess
        import tempfile
        import uuid
        root = Path(__file__).resolve().parents[4]
        source = (root / "scripts/resident.ps1").read_text()
        self.assertEqual(source.count("Start-Process"), 1)
        self.assertLess(source.index("WaitOne("), source.index("Get-CimInstance"))
        self.assertLess(source.index("Get-CimInstance"), source.index("Start-Process"))
        self.assertIn("$ports.ollama", source)
        if sys.platform != "win32":
            return
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.CreateMutexW.restype = wintypes.HANDLE
        kernel.CreateMutexW.argtypes = (wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR)
        kernel.ReleaseMutex.argtypes = kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
        name = "Local\\HiveTest" + uuid.uuid4().hex
        handle = kernel.CreateMutexW(None, True, name)
        self.assertTrue(handle)
        try:
            with tempfile.TemporaryDirectory() as directory:
                script = Path(directory) / "resident.ps1"
                source = source.replace("Global\\HiveOllamaResident", name).replace(
                    "$PSScriptRoot", "'" + str(root / "scripts").replace("'", "''") + "'")
                script.write_text(source)
                result = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy",
                    "Bypass", "-File", str(script), "-Ollama", str(Path(directory) / "never.exe"),
                    "-Models", directory, "-Python", sys.executable], capture_output=True,
                    env={k:v for k,v in os.environ.items() if not k.startswith("AI_NEW_")},
                    creationflags=subprocess.CREATE_NO_WINDOW)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(b"already manages", result.stderr)
        finally:
            kernel.ReleaseMutex(handle)
            kernel.CloseHandle(handle)

    def test_pc_route_resolves_nonstandard_ports_and_rejects_duplicate_values(self):
        from ai_new.modules.agent_common.config.private import _loader
        import yaml

        profile = yaml.safe_load((Path(__file__).resolve().parents[2] /
                                  "agent_common/config/data/pc-model.yaml").read_bytes())
        profile["ports"].update(ollama=23010, forwarded=23012)
        for extra in (dict(chat=23011), dict(embedding=23011), dict(relay=23010)):
            with self.assertRaises(ValueError):
                _loader.resolve({}, {"pc_route": "local"}, dict(profile, ports={**profile["ports"], **extra}))
        with self.assertRaisesRegex(ValueError, "Split Ollama"):
            _loader.resolve({}, {"pc_route": "local", "pc_single_server": False}, profile)
        profile["llm"]["profiles"]["pc"].update(model="fixture", think=False, num_batch=127)
        for route, port in (("local", 23010), ("relay", 23012)):
            ctx = Ctx()
            ctx.cfg = _loader.resolve({"llm": {"model": "existing"}}, {"pc_route": route}, profile)
            self.assertEqual(ctx.cfg["llm"]["model"], "fixture" if route == "local" else "existing")
            self.assertEqual(ctx.cfg["todos"]["embedding_url"],
                             f"http://127.0.0.1:{port}/api/embed")
            for name in (("default", "pc") if route == "local" else ("pc",)):
                request = dict(llm_profile=name, messages=[dict(role="user", content="Probe")],
                               tools=[dict(type="function", function=dict(name="test", parameters=dict(type="object")))])
                call = llm._encode_call(ctx, request, True)
                self.assertEqual(call["url"], f"http://127.0.0.1:{port}/api/chat")
                self.assertIs(call["payload"]["think"], False)
                self.assertEqual(call["payload"]["options"]["num_batch"], 127)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            _loader.resolve({}, {"pc_route": "local", "llm": {"model": "stale"}}, profile)
        with self.assertRaisesRegex(ValueError, "pc-model"):
            _loader.resolve({}, {"pc_route": "relay"}, {})
        cfg = _loader.resolve({}, {"pc_route": "local", "pc_timeout": 1234}, profile)
        self.assertEqual(cfg["llm"]["timeout"], 1234)
        self.assertEqual(cfg["llm"]["profiles"]["pc"]["timeout"], 1234)
        profile["llm"]["profiles"]["pc"]["tool_delimiters"] = dict(start="x", end="x", error="invalid")
        with self.assertRaisesRegex(ValueError, "tool_delimiters"):
            _loader.resolve({}, {"pc_route": "local"}, profile)

    def test_failed_launch_and_disconnect_only_reconnect_the_link(self):
        from scripts import pc_model
        process = mock.MagicMock()
        process.__enter__.return_value.wait.return_value = 1
        with mock.patch.object(pc_model.subprocess, "Popen", side_effect=[OSError("offline"), process, process]) as start, \
                mock.patch.object(pc_model, "time") as clock, self.assertLogs(level="WARNING"):
            clock.monotonic.side_effect = [0, 0, 1, 1, 3, 3 + pc_model.RELAY["retry_reset"]]
            clock.sleep.side_effect = [None, None, StopIteration()]
            with self.assertRaises(StopIteration):
                pc_model.reconnect(["test-link"])
            delay = pc_model.RELAY["retry_initial"]
            self.assertEqual([call.args for call in start.call_args_list], [(["test-link"],)] * 3)
            self.assertEqual(clock.sleep.call_args_list,
                             [mock.call(delay), mock.call(min(delay * 2, pc_model.RELAY["retry_max"])), mock.call(delay)])

    def test_short_upstream_body_never_claims_successful_completion(self):
        from scripts import pc_model
        from io import BytesIO
        handler = mock.Mock(command="GET", path="/api/ps", wfile=BytesIO())
        with mock.patch.object(pc_model, "HTTPConnection") as connection:
            reply = connection.return_value.getresponse.return_value
            reply.read1.side_effect = [b"part", b""]
            reply.length = 10
            pc_model.Inference.forward(handler, None)
            self.assertEqual(connection.call_args.args, ("127.0.0.1", pc_model.PORTS["ollama"]))
            self.assertIs(handler.close_connection, True)
            self.assertEqual(handler.wfile.getvalue(), b"4\r\npart\r\n")
            handler.path = "/api/tags"
            reply.read1.side_effect = [b"{}", b""]
            reply.length = 0
            handler.wfile = BytesIO()
            pc_model.Inference.forward(handler, None)
            self.assertEqual(connection.call_args.args, ("127.0.0.1", pc_model.PORTS["ollama"]))
            self.assertTrue(handler.wfile.getvalue().endswith(b"0\r\n\r\n"))


class ApiError(Exception):
    def __init__(self, msg, code="bad", status=400):
        super().__init__(msg)
        self.message = msg
        self.code = code
        self.status = status


class Ctx:
    ApiError = ApiError

    def __init__(self):
        self.cfg = {"llm": {"base_url": "http://x", "api_key": "k", "model": "m",
                            "ollama_ports": [11434, 11435], "context_length": 16384},
                    "server": {"auth": {"enabled": False}}}
        from ai_new.modules.agent_common.codec.private import _codec
        self.codec = _codec
        self.clock = mock.Mock()
        self.clock.monotonic.return_value = {"ts": 10}
        self.clock.now.return_value = {"ts": 10}
        self.api = mock.Mock()
        self.api.call = self._call
        self.api.acall = self._acall
        self.api.register = mock.Mock()
        self.routes = {}
        self.throttle = {}
        self.cas_seq = []
        self.store_exc = False
        self.runtime = mock.Mock()
        self.runtime.active_keys.return_value = []

    def _call(self, name, payload=None, caller=None):
        p = payload or {}
        fn = self.routes.get(name)
        if fn:
            return fn(p)
        if name == "config.get":
            if p.get("key") == "server.auth":
                return {"value": self.cfg["server"].get("auth") or {}}
            if p.get("key") == "auth.paths":
                return {"value": {"session": "auth/{token}.yaml"}}
            if p.get("key") == "logs.paths":
                return {"value": {"tool": "projects/{project}/logs/{fid}.txt"}}
            if p.get("key") == "sessions.context.tool_output_chars":
                return {"value": 10}
            if p.get("key") == "sessions.react_cap":
                return {"value": 0}
            return {"value": None}
        if name == "codec.digest":
            return {"hex": "d"}
        if name == "llm.encode":
            return llm._route_encode(self, p)
        if name == "clock.now":
            return {"ts": 10}
        if name == "auth.session_valid":
            return {"valid": True, "username": "u"}
        if name == "auth.session_path":
            return {"path": "auth/t.yaml"}
        if name == "auth.login":
            return {}
        if name == "llm.decode_sse":
            return {"ok": True, "content": "", "tool_calls": None}
        if name == "codec.json_encode":
            return {"ok": True, "text": json.dumps(p.get("value"))}
        if name == "codec.json_decode":
            try:
                return {"ok": True, "value": json.loads(p.get("text") or "null")}
            except ValueError:
                return {"ok": False}
        if name == "codec.nonce":
            return {"token": "tok"}
        if name == "store.read":
            if self.store_exc:
                raise RuntimeError("x")
            if p.get("path") == "login-throttle.json":
                return {"value": self.throttle}
            return {"exists": True, "value": {"token": "t", "username": "u",
                                              "issued": 0, "expires": 100}}
        if name == "store.cas":
            if self.cas_seq:
                return self.cas_seq.pop(0)
            return {"ok": True}
        if name in ("auth.build_session", "auth.session_view"):
            return {"token": "t", "username": "u", "ttl": 1}
        if name == "auth.credentials_ok":
            return {"ok": False}
        raise AssertionError(name)

    async def _acall(self, name, payload=None, caller=None):
        p = payload or {}
        if name == "net.request_stream":
            return self.routes.get("net", lambda x: {"ok": True, "items": []})(p)
        if name == "net.request":
            return self.routes.get("net", lambda x: {"ok": True, "text": ""})(p)
        raise AssertionError(name)


class LlmTest(unittest.TestCase):
    def ctx(self):
        return Ctx()

    def test_replay_refuses_model_or_setting_drift_before_inference(self):
        ctx = self.ctx()
        ctx.routes["net"] = mock.Mock(side_effect=AssertionError("Drifted request reached inference"))
        ctx.cfg["llm"].update(profiles={"pc": dict(base_url="http://localhost:11435/v1", model="recorded")},
                              ollama_reasoning_effort={"recorded": True})
        args = dict(llm_profile="pc", messages=[dict(role="user", content="Hello")],
                    tools=[dict(type="function", function=dict(name="test", parameters={}))])
        body = llm._encode_call(ctx, args, True)["payload"]
        for patch in (dict(think=False), dict(model="other"), dict(options={}), dict(messages=[])):
            with self.assertRaisesRegex(ApiError, "differ"):
                asyncio.run(llm._route_chat(ctx, dict(args, replay_request=dict(body, **patch))))
        ctx.routes["net"].assert_not_called()

    def test_ticket_profiles_keep_credentials_and_windows_separate(self):
        ctx = self.ctx()
        cfg = ctx.cfg["llm"]
        cfg.update(base_url="http://localhost:11434/v1", model="local", context_length=16384,
                   profiles=dict(remote=dict(base_url=_client.DEEPSEEK, model="remote", api_key="test",
                                             context_length=8192)))
        schema = dict(type="object", properties=dict(output=dict(type="string")))
        tool = dict(type="function", function=dict(name="archive", parameters=schema))
        payload = dict(messages=[dict(role="user", content="Read.")], tools=[tool])
        for profile in ("remote", "default", "remote"):
            request = llm._encode_call(ctx, dict(payload, llm_profile=profile, output_tokens=5000), True)
            body = request["payload"]
            if profile == "remote":
                self.assertEqual(body["tools"][0]["input_schema"], schema)
                self.assertEqual(body["tools"][0]["name"], "archive")
                self.assertNotIn("tool_choice", body)
                self.assertEqual(body["model"], "remote")
                self.assertNotIn("options", body)
            else:
                self.assertEqual(body["options"], dict(num_ctx=16384, num_predict=5000))
                self.assertEqual(body["tools"], [tool])
                self.assertNotIn("format", body)
                self.assertNotIn("test", str(request["headers"]))
        self.assertEqual(cfg["model"], "local")
        cfg["num_batch"] = 1024
        tuned = llm._encode_call(ctx, payload, True)
        self.assertEqual(tuned["payload"]["options"], dict(num_ctx=16384, num_batch=1024))
        remote = llm._encode_call(ctx, dict(payload, llm_profile="remote"), True)
        self.assertNotIn("options", remote["payload"])
        cfg["num_batch"] = 0
        self.assertFalse(llm._encode_call(ctx, payload, True)["ok"])
        self.assertFalse(llm._encode_call(ctx, dict(payload, llm_profile="missing"), True)["ok"])

    def test_sse_cannot_splice_different_choices(self):
        def fragment(index, text):
            call = dict(index=0, function=dict(name="todo", arguments=text))
            return dict(choices=[dict(index=index, delta=dict(tool_calls=[call]))])
        first = fragment(0, '{"input":"a')
        last = fragment(0, 'c"}')
        last["choices"][0]["finish_reason"] = "tool_calls"
        valid = _client.decode_sse([first, fragment(0, "b"), last, dict(choices=[], usage=dict(total_tokens=1))])
        self.assertEqual(valid["tool_calls"][0]["function"]["arguments"], '{"input":"abc"}')
        misplaced = dict(choices=[dict(delta=dict(tool_calls=[dict(index=0, arguments="b")]))])
        misplaced_function = dict(choices=[dict(delta=dict(function=dict(arguments="b")))])
        for bad in (misplaced, misplaced_function, fragment(0, None), fragment(1, "b"), dict(delta=dict(content="b")), dict(choices=[{}, {}]),
                    dict(choices=[dict(delta=dict(arguments="b"))]), dict(choices=[], usage={}, delta={})):
            self.assertFalse(_client.decode_sse([first, bad, last])["ok"])

    def test_local_proxy_counts_compact_tools_and_messages_without_inference(self):
        ctx = self.ctx()
        ctx.routes["net"] = mock.Mock(side_effect=AssertionError("Proxy sizing contacted the model"))
        ctx.cfg["llm"].update(model="fixture", input_estimator="o200k_base", context_length=16384)
        ctx.oss_encoding = mock.Mock(return_value=None)
        ctx.codec = json
        payload = dict(messages=[dict(role="user", content="hello")], tools=[dict(name="sample")])
        fallback = asyncio.run(llm._input_size(ctx, payload))
        self.assertFalse(fallback["exact"])
        self.assertNotIn("input_tokens", fallback)
        vocab = mock.Mock()
        vocab.encode_ordinary.side_effect = lambda text: list(text)
        ctx.oss_encoding.return_value = vocab
        size = asyncio.run(llm._input_size(ctx, payload))
        self.assertFalse(size["exact"])
        self.assertIn("proxy", size["method"])
        self.assertEqual(size["capacity"], 16384)
        self.assertEqual(vocab.encode_ordinary.call_args_list, [mock.call("hello"), mock.call('[{"name":"sample"}]')])
        self.assertGreater(size["input_tokens"], 5 + len('[{"name":"sample"}]'))
        payload["messages"].append(dict(role="assistant", content="", tool_calls=[
            dict(id="a1", function=dict(name="example", arguments=dict(value="A" * 1024)))]))
        payload["messages"].append(dict(role="tool", tool_call_id="a1", content=""))
        native = asyncio.run(llm._input_size(ctx, payload))
        self.assertGreater(native["input_tokens"], size["input_tokens"] + 1024)
        ctx.routes["net"].assert_not_called()

    def test_oss_input_measurement_counts_content_without_an_inference_request(self):
        ctx = self.ctx()
        ctx.routes["net"] = mock.Mock(side_effect=AssertionError("Local sizing contacted the model"))
        ctx.cfg["llm"].update(model="fixture", input_tokenizer="o200k_base", context_length=16384)
        content = "ledger " * 21097
        payload = dict(messages=[dict(role="user", content=content)])
        ctx.oss_encoding = mock.Mock(return_value=None)
        bound = asyncio.run(llm._input_size(ctx, payload))
        self.assertGreater(bound["input_tokens"], len(content.encode()))
        vocab = mock.Mock()
        vocab.encode_ordinary.return_value = range(21097)
        ctx.oss_encoding.return_value = vocab
        measured = asyncio.run(llm._input_size(ctx, payload))
        vocab.encode_ordinary.assert_called_once_with(content)
        self.assertGreater(measured["input_tokens"], measured["capacity"])
        self.assertLess(measured["input_tokens"], bound["input_tokens"])
        ctx.routes["net"].assert_not_called()

    def test_local_native_calls_keep_reasoning_and_never_force_a_decision(self):
        ctx = self.ctx()
        ctx.cfg["llm"].update(model="gpt-oss:20b", base_url="http://127.0.0.1:11435/v1",
                              context_length=16384, ollama_reasoning_effort={"gpt-oss:20b": "low"})
        tools = [dict(type="function", function=dict(name=name, parameters=dict(type="object")))
                 for name in ("todo", "archive")]
        payload = dict(messages=[dict(role="user", content="Read.")], tools=tools)
        encoded = llm._encode_call(ctx, payload, True)
        self.assertEqual(encoded["url"], "http://127.0.0.1:11435/api/chat")
        body = encoded["payload"]
        self.assertEqual(body["tools"], tools)
        self.assertEqual((body["think"], body["options"]["num_ctx"]), ("low", 16384))
        self.assertNotIn("format", body)
        self.assertNotIn("tool_choice", body)

    def test_completed_calls_keep_their_ids_and_arguments_on_each_transport(self):
        ctx = self.ctx()
        args = dict(text="Line 1\nLine 2", value=4)
        fn = dict(name="example", arguments=args)
        call = dict(type="function", id="c1", function=fn)
        messages = [dict(role="system", content="Background"), dict(role="user", content="Read."),
                    dict(role="assistant", content="Check", tool_calls=[call]),
                    dict(role="tool", content="full body", tool_call_id="c1", tool_name="example")]
        tools = [dict(type="function", function=dict(name="example", parameters=dict(type="object")))]
        def send(base):
            ctx.cfg["llm"].update(base_url=base, api_key="test", model="fixture", context_length=16384)
            return llm._encode_call(ctx, dict(messages=messages, tools=tools), True)["payload"]["messages"]
        native = send("http://localhost:11435/v1")
        self.assertEqual(native, messages)
        generic = send("https://example.invalid/v1")
        self.assertEqual(json.loads(generic[2]["tool_calls"][0]["function"]["arguments"]), args)
        self.assertEqual(generic[3], dict(role="tool", content="full body", tool_call_id="c1"))
        remote = send(_client.DEEPSEEK)
        self.assertEqual(remote[1]["content"][-1], dict(type="tool_use", id="c1", name="example", input=args))
        self.assertEqual(remote[2]["content"][0], dict(type="tool_result", tool_use_id="c1", content="full body"))
        self.assertEqual(fn["arguments"], args)

    def test_ollama_structured_output_keeps_thinking_and_original_messages(self):
        ctx = self.ctx()
        messages = [dict(role="user", content="Read.")]
        schema = dict(type="object", properties=dict(here=dict(type="array")))
        payload = dict(messages=messages, response_format=dict(json_schema=dict(schema=schema)))
        cfg = ctx.cfg["llm"]
        cfg.update(base_url="http://localhost:11434/v1", model="gpt-oss:20b", keep_alive=-1,
                   ollama_reasoning_effort={"test-nonthinking": "none"})
        self.assertNotIn("think", llm._encode_call(ctx, payload, True)["payload"])
        for effort in ("low", "medium", "high"):
            cfg["ollama_reasoning_effort"]["gpt-oss:20b"] = effort
            request = llm._encode_call(ctx, payload, True)["payload"]
            self.assertEqual(request["messages"], messages)
            self.assertEqual(request["think"], effort)
            self.assertEqual(request["format"], schema)
            self.assertNotIn("tools", request)
        self.assertEqual(len(messages), 1)
        plain = llm._encode_call(ctx, dict(messages=messages), True)["payload"]
        self.assertEqual(plain["messages"], messages)
        cfg["base_url"] = "http://127.0.0.1:11435/v1"
        dedicated = llm._encode_call(ctx, payload, True)
        self.assertEqual(dedicated["url"], "http://127.0.0.1:11435/api/chat")
        self.assertEqual(dedicated["payload"]["keep_alive"], -1)
        self.assertEqual(dedicated["payload"]["think"], "high")
        cfg["model"] = "test-nonthinking"
        request = llm._encode_call(ctx, payload, True)["payload"]
        self.assertEqual(request["messages"], messages)
        self.assertIs(request["think"], False)

    def test_only_a_reserved_unpaired_terminal_fragment_rejects_native_submission(self):
        ctx = self.ctx()
        boundary = dict(start="<begin>", end="<end>", error="Orphan native terminator")
        ctx.cfg["llm"].update(base_url="http://127.0.0.1:11435/v1", model="fixture",
                              tool_delimiters=boundary)
        tool = dict(type="function", function=dict(name="sample", parameters=dict(type="object")))
        payload = dict(messages=[dict(role="user", content="Check")], tools=[tool])
        def stream(*fragments):
            return [dict(message=dict(content=s), done=False) for s in fragments] + [
                dict(message=dict(content=""), done=True, done_reason="stop", eval_count=9)]
        items = stream("partial", "<end>")
        ctx.routes["net"] = lambda request: dict(ok=True, items=items)
        for prefix in ([], [dict(function=dict(name="sample", arguments={}))]):
            items[0]["message"]["tool_calls"] = prefix
            result = asyncio.run(llm._route_chat(ctx, payload))
            self.assertFalse(result["ok"])
            self.assertFalse(result.get("tool_calls"))
            self.assertEqual(result["content"], "partial<end>")
            self.assertEqual(result["usage"]["completion_tokens"], 9)
            self.assertEqual(result["code"], "ollama_tool_parse")
        for segments in (("quote <end>",), ("<begin>", "example", "<end>"),
                         ("<end>", " more"), ('{"todo":{}}',)):
            items = stream(*segments)
            result = asyncio.run(llm._route_chat(ctx, payload))
            self.assertTrue(result["ok"], result)
            self.assertEqual(result["content"], "".join(segments))
        items = stream("partial", "<end>")
        items[-1]["done_reason"] = "length"
        self.assertEqual(_client._ollama(items, boundary)["finish"], "length")
        items[-1]["done_reason"] = "stop"
        del ctx.cfg["llm"]["tool_delimiters"]
        self.assertTrue(asyncio.run(llm._route_chat(ctx, payload))["ok"])

    def test_native_parser_rejection_never_dispatches_an_incomplete_batch(self):
        ctx = self.ctx()
        ctx.cfg["llm"].update(base_url="http://127.0.0.1:11435/v1", model="gpt-oss:20b",
                              ollama_reasoning_effort={"gpt-oss:20b": "low"})
        tool = dict(type="function", function=dict(name="exec", parameters=dict(type="object")))
        payload = dict(messages=[dict(role="user", content="Check")], tools=[tool])
        start = dict(message=dict(content="", thinking="private", tool_calls=[dict(function=dict(
            name="exec", arguments=dict(argv=["partial"])))]), done=False)
        parse = dict(error="error parsing tool call: raw='{}', err=invalid character")
        for items in ([parse], [start, parse], [start, dict(error="connection closed")]):
            ctx.routes["net"] = lambda request: dict(ok=True, items=items)
            result = asyncio.run(llm._route_chat(ctx, payload))
            self.assertFalse(result["ok"])
            self.assertEqual(result["code"], "ollama_tool_parse" if items[-1] is parse else "ollama_stream_error")
            self.assertNotIn("private", result["error"])
            self.assertFalse(result.get("tool_calls"))
            self.assertEqual(result["wire"]["inference"], dict(think="low"))
        last = dict(message=dict(content=""), done=True, done_reason="stop", prompt_eval_count=10,
                    eval_count=6, load_duration=500000, prompt_eval_duration=10000000, eval_duration=250000000)
        ctx.routes["net"] = lambda request: dict(ok=True, items=[last])
        stats = asyncio.run(llm._route_chat(ctx, payload))["wire"]["inference"]
        self.assertEqual(stats, dict(think="low", load_ms=0.5, prompt_ms=10, generation_ms=250,
                                     generated_tokens=6, tokens_per_second=24))

    def test_gateway_can_forward_public_schema_without_changing_native_or_messages_routes(self):
        ctx = self.ctx()
        base = "https://gateway.example.invalid/v1"
        service = dict(base_url=base, api_key="fixture", model="company-model")
        ctx.cfg["llm"]["profiles"] = {"company": service}
        fmt = dict(type="json_schema", json_schema=dict(name="decision", strict=True,
                   schema={"type": "object", "x-hive-tools": ["private"]}))
        request = dict(llm_profile="company", response_format=fmt, messages=[dict(role="user", content="Hello")])
        self.assertNotIn("response_format", llm._encode_call(ctx, request, True)["payload"])
        service["wire_schema"] = True
        enc = llm._encode_call(ctx, request, True)
        self.assertEqual(enc["url"], base + "/chat/completions")
        self.assertEqual(enc["headers"]["Authorization"], "Bearer fixture")
        self.assertEqual(enc["payload"]["response_format"]["json_schema"]["schema"], {"type": "object"})
        self.assertNotIn("tools", enc["payload"])
        self.assertIn("x-hive-tools", fmt["json_schema"]["schema"])
        opts = dict(request, response_format=None, tools=[dict(type="function", function=dict(name="sample"))])
        self.assertEqual(llm._encode_call(ctx, opts, True)["payload"]["tools"], opts["tools"])

    def test_schema_prompt_and_projection_survive_ollama_and_deepseek_transport(self):
        from ai_new.modules.agent.todos.private import _schema
        from ai_new.modules.agent_test.private._prompt_fixture import MODULES, bind_case, load
        bind_case(self)
        ctx = self.ctx()
        local = dict(base_url="http://localhost:11435/v1", model="local")
        remote = dict(base_url=_client.DEEPSEEK, model="remote", api_key="unused")
        ctx.cfg["llm"].update(profiles=dict(pc=local, remote=remote), ollama_reasoning_effort={"local": True})
        checklist = dict(name="checklist", **load(MODULES / "agent/todos/data/builtins.yaml")["checklist"])
        command = dict(name="exec", **load(MODULES / "agent_common/tools/data/builtins.yaml")["exec"])
        for selected in ([], ["save"]):
            subset = _schema.disclose(checklist, selected)
            subset = _schema.checklist_choices(subset, [dict(index=1), dict(index=2)])
            fmt = _schema.correction(_schema.signatures([command, subset]))
            help_fields = load(MODULES / "agent/todos/data/execution.yaml")["model_input"]["signature_help"]
            forms = _schema.decision_forms(fmt["json_schema"]["schema"], help_fields)
            self.assertEqual(forms.count("argv:string[]"), 1)
            self.assertIn("index=1|2", forms)
            self.assertIn("input:{goal,context,constraints,expected_output}", forms)
            self.assertEqual("checklist(action='save'" in forms, bool(selected))
            messages = [dict(role="system", content=forms), dict(role="user", content="Inspect.")]
            def send(profile):
                request = dict(llm_profile=profile, response_format=fmt, messages=messages)
                return llm._encode_call(ctx, request, True)["payload"]
            pc, api = send("pc"), send("remote")
            self.assertTrue(pc["think"])
            self.assertIn("format", pc)
            self.assertNotIn("format", api)
            self.assertNotIn("tools", api)
            self.assertNotIn("tools", pc)
            self.assertEqual(pc["messages"][0]["content"], api["system"])
            self.assertEqual(pc["messages"][1:], api["messages"])
            self.assertEqual(pc["format"], _client.ollama_grammar(fmt["json_schema"]["schema"]))

    def test_public_note_questions_reach_the_submitted_provider_request(self):
        from ai_new.modules.agent.todos.private import _context, _format, _schema
        from ai_new.modules.agent_test.private._prompt_fixture import bind_case
        bind_case(self)
        ctx = self.ctx()
        ctx.cfg["llm"].update(profiles={
            "pc": dict(base_url="http://localhost:11435/v1", model="local"),
            "remote": dict(base_url=_client.DEEPSEEK, model="remote", api_key="unused")})
        matches = [dict(id="first", index=2, revision="one", method="reranked", source="user", overview='An "exact" value.'),
                   dict(id="other", index=5, revision="two", method="reranked", source="user", overview="Another situation.")]
        questions = _context.note_questions(matches)
        tools = _schema.signatures([dict(name="probe", params=[
            dict(name="query", required=True, desc="Internal parameter annotation")])])
        fmt = _schema.correction(tools, [2, 5], note_questions=questions)
        prompt = _context.compact_notes(matches, note_responses=True)
        messages = [dict(role="system", content=prompt), dict(role="user", content="Inspect.")]
        responses = {"2": dict(applies_to_current_practice="yes", use_checklist="no", how=None),
                     "5": dict(applies_to_current_practice="undecided", use_checklist="yes", how="Review.")}
        output = json.dumps(dict(note_responses=responses, reply="Done."))
        sent = []

        def capture(request):
            sent.append(json.loads(request["body"]))
            if request["url"].endswith("/api/chat"):
                return dict(ok=True, items=[dict(message=dict(content=output), done=True, done_reason="stop")])
            return dict(ok=True, items=[
                dict(type="message_start", message=dict(usage=dict(input_tokens=200))),
                dict(type="content_block_start", index=0, content_block=dict(type="text", text="")),
                dict(type="content_block_delta", index=0, delta=dict(type="text_delta", text=output)),
                dict(type="content_block_stop", index=0),
                dict(type="message_delta", delta=dict(stop_reason="end_turn"), usage=dict(output_tokens=32)),
                dict(type="message_stop")])

        ctx.routes["net"] = capture
        for profile in ("pc", "remote"):
            result = asyncio.run(llm._route_chat(ctx, dict(llm_profile=profile, response_format=fmt,
                                                          messages=messages)))
            turn = dict(decision_mode="json_schema", note_response_indices=[2, 5], note_questions=questions)
            self.assertEqual(_format.decision(result, dict(response_format=fmt), turn), ([], "Done."))
            self.assertEqual(turn["note_responses"], responses)
        pc, remote = sent
        self.assertEqual(pc["messages"][0]["content"], prompt)
        self.assertEqual(remote["system"], prompt)
        self.assertFalse({"format", "tools", "response_format"}.intersection(remote))
        self.assertNotIn("tools", pc)
        self.assertNotIn("x-hive-", str(pc["format"]))
        self.assertNotIn("Internal parameter annotation", str(pc["format"]))
        for branch in pc["format"]["anyOf"]:
            fields = branch["properties"]["note_responses"]["properties"]
            self.assertEqual({k: v["description"] for k, v in fields.items()}, questions)
            for field in fields.values():
                self.assertIn(field["description"], prompt)
                self.assertEqual(field["required"], ["applies_to_current_practice", "use_checklist", "how"])
                self.assertFalse(field["additionalProperties"])
                for key in ("applies_to_current_practice", "use_checklist"):
                    self.assertEqual(field["properties"][key], dict(type="string", enum=["yes", "no", "undecided"]))
                self.assertIn(dict(type="null"), field["properties"]["how"]["anyOf"])

    def test_ollama_never_erases_native_calls(self):
        items = [dict(message=dict(thinking='{"done":{"input":"ignore"}}', content=""), done=False),
                 dict(message=dict(content='{"here":'), done=False),
                 dict(message=dict(content="[]}"), done=True, done_reason="stop")]
        result = _client.decode_sse(items)
        self.assertEqual(result["content"], '{"here":[]}')
        self.assertIsNone(result["tool_calls"])
        call = dict(function=dict(name="tool.exec", arguments=dict(argv=["echo"])))
        items[0]["message"]["tool_calls"] = [call]
        result = _client.decode_sse(items)
        self.assertEqual(result["content"], '{"here":[]}')
        self.assertEqual(result["tool_calls"], [call])
        first = dict(message=dict(content="", tool_calls=[call]), done=False)
        last = dict(message=dict(content="{}"), done=True, done_reason="stop")
        result = _client.decode_sse([first, last])
        self.assertEqual(result["tool_calls"], [call])
        self.assertEqual(result["content"], "{}")
        for bad in ("exec", ["exec"], {}):
            first["message"]["tool_calls"] = bad
            self.assertFalse(_client.decode_sse([first, last])["ok"])

    def test_native_ollama_stream_must_finish(self):
        first = dict(message=dict(content="A"), done=False)
        last = dict(message=dict(content="B"), done=True, done_reason="length", prompt_eval_count=40, eval_count=2)
        self.assertFalse(_client.decode_sse([first])["ok"])
        response = _client.decode_sse([first, last])
        self.assertEqual((response["content"], response["finish"], response["usage"]["total_tokens"]),
                         ("AB", "length", 42))
        self.assertIsNone(response["usage"]["cache_miss_tokens"])
        self.assertIsNone(response["usage"]["cache_hit_tokens"])
        usage = _client.decode_sse([first, dict(last, prompt_eval_cached_count=31)])["usage"]
        self.assertEqual((usage["prompt_tokens"], usage["cache_hit_tokens"], usage["cache_miss_tokens"],
                          usage["completion_tokens"], usage["total_tokens"]), (40, 31, 9, 2, 42))

    def test_ollama_grammar_preserves_operation_specific_arguments(self):
        from ai_new.modules.agent.todos.private import _schema

        def op(name, key):
            return dict(name=name, params=[dict(name=key, required=True, type="string")])

        tools = _schema.signatures([op("publish", "path"), op("means", "query")])
        schema = _schema.correction(tools)["json_schema"]["schema"]
        grammar = _client.ollama_grammar(schema)
        self.assertNotIn("x-hive-tools", grammar)
        import fastjsonschema
        validate = fastjsonschema.compile(grammar)
        call = dict(name="publish", arguments=dict(path="result.txt"))
        for valid in (dict(calls=[call]), dict(reply="ok")):
            self.assertEqual(validate(valid), valid)
        for invalid in ({}, dict(calls=[call], reply="ok"), dict(calls=[]),
                        dict(calls=[dict(name="publish", arguments=dict(query="other"))])):
            with self.assertRaises(fastjsonschema.JsonSchemaException):
                validate(invalid)
        fields = {k: v for item in grammar["anyOf"] for k, v in item["properties"].items()}
        old = dict(type="object", properties=fields, minProperties=1, maxProperties=1, additionalProperties=False)
        from ai_new.modules.agent_test.private._prompt_fixture import bind_case
        bind_case(self)
        with self.assertRaises(ValueError):
            _schema.correction_tools(old)
        choices = fields["calls"]["items"]["anyOf"]
        self.assertEqual(len(choices), len(tools))
        for choice, (name, field) in zip(choices, [("publish", "path"), ("means", "query")]):
            self.assertEqual(choice["properties"]["name"]["enum"], [name])
            args = choice["properties"]["arguments"]
            self.assertEqual(args["required"], [field])
            self.assertEqual(list(args["properties"]), [field])
            self.assertFalse(args["additionalProperties"])

    def test_provider_cache_counts_require_a_consistent_measurement(self):
        for fields, expected in [
            (dict(prompt_cache_hit_tokens=0), (0, 40)),
            (dict(prompt_cache_miss_tokens=10), (30, 10)),
            (dict(prompt_tokens_details={"cached_tokens": 7}), (7, 33)),
            (dict(prompt_cache_hit_tokens=41), (None, None)),
            (dict(prompt_cache_hit_tokens=2, prompt_cache_miss_tokens=6), (None, None)),
        ]:
            row = _client.usage_norm(dict(prompt_tokens=40, **fields))
            self.assertEqual((row["cache_hit_tokens"], row["cache_miss_tokens"]), expected)
        self.assertIsNone(_client.usage_norm(dict(input_tokens=40))["cache_hit_tokens"])

    def test_deepseek_sizing_is_offline_and_only_generation_uses_network(self):
        ctx = self.ctx()
        decoder = mock.patch.object(llm, "_route_decode_sse", side_effect=lambda _, p: ctx.routes["llm.decode_sse"](p))
        decoder.start()
        self.addCleanup(decoder.stop)
        ctx.cfg["llm"].update(base_url=_client.DEEPSEEK, context_length=8192, model="deepseek-v4-pro")
        schema = dict(type="object", properties={})
        tools = [dict(type="function", function=dict(name=n, parameters=schema)) for n in ("archive", "todo")]
        payload = dict(messages=[dict(role="user", content="Read.")], tools=tools)
        net = mock.Mock(return_value=dict(ok=True, status=200, items=[]))
        ctx.routes["net"] = net
        ctx.routes["llm.decode_sse"] = lambda p: dict(ok=True, usage=dict(prompt_tokens=100, total_tokens=120))

        async def run():
            for length in (42000, 25000, 100):
                payload["messages"][0]["content"] = "x" * length
                measured = await llm._input_size(ctx, payload)
                self.assertFalse(measured["exact"])
                self.assertEqual(measured["method"], "local_estimate")
                net.assert_not_called()
            result = await llm._route_chat(ctx, payload)
            self.assertTrue(result["ok"])
            return measured
        measured = asyncio.run(run())
        net.assert_called_once()
        request = net.call_args.args[0]
        self.assertEqual(request["url"], _client.DEEPSEEK + "/v1/messages")
        body = json.loads(request["body"])
        self.assertEqual(body["max_tokens"], 8192 - measured["input_tokens"])
        self.assertGreater(body["max_tokens"], 1)
        self.assertTrue(body["stream"])
        self.assertEqual([t["name"] for t in body["tools"]], ["archive", "todo"])
        self.assertNotIn("tool_choice", body)
        self.assertNotIn("response_format", body)
        self.assertEqual(body["messages"], payload["messages"])
        both = dict(payload, response_format=dict(json_schema=dict(schema=schema)))
        self.assertFalse(asyncio.run(llm._prepare_call(ctx, both))["ok"])
        net.assert_called_once()
        structured = dict(messages=[dict(role="user", content="Read.")],
                          response_format=dict(json_schema=dict(schema=schema)))
        prepared = asyncio.run(llm._prepare_call(ctx, structured))
        self.assertTrue(prepared["ok"])
        self.assertEqual(prepared["url"], _client.DEEPSEEK + "/v1/messages")
        self.assertNotIn("tools", prepared["payload"])
        self.assertNotIn("response_format", prepared["payload"])
        self.assertNotIn("format", prepared["payload"])
        self.assertGreater(prepared["payload"]["max_tokens"], 1)
        net.assert_called_once()

    def test_local_counter_includes_tool_schema_and_never_loads_a_remote_tokenizer(self):
        ctx = self.ctx()
        ctx.cfg["llm"].update(base_url=_client.DEEPSEEK, context_length=8192,
                              model="deepseek-v4-pro", tokenizer_path="offline.json")
        net = mock.Mock(side_effect=AssertionError("Sizing must stay offline."))
        ctx.routes["net"] = net
        tokenizer = mock.Mock()
        tokenizer.encode.side_effect = lambda text, **kw: mock.Mock(ids=range(len(text)))
        args = dict(messages=[dict(role="user", content="Read.")], tools=[])
        tool = dict(type="function", function=dict(name="read", parameters=dict(type="object")))
        with mock.patch.object(llm, "_offline_tokenizer", return_value=tokenizer):
            plain = asyncio.run(llm._input_size(ctx, args))
            sized = asyncio.run(llm._input_size(ctx, dict(args, tools=[tool])))
        self.assertEqual(sized["method"], "local_tokenizer")
        self.assertGreater(sized["input_tokens"], plain["input_tokens"])
        ctx.cfg["llm"]["tokenizer_path"] = str(Path(__file__).with_name("absent-tokenizer.json"))
        fallback = asyncio.run(llm._input_size(ctx, args))
        self.assertEqual(fallback["method"], "local_estimate")
        self.assertFalse(fallback["exact"])
        net.assert_not_called()

    def test_deepseek_window(self):
        ctx = self.ctx()
        ctx.cfg["llm"].update(base_url=_client.DEEPSEEK, context_length=8192, model="deepseek-v4-pro")
        events = [
            dict(type="message_start", message=dict(usage=dict(input_tokens=500, cache_read_input_tokens=7300))),
            dict(type="content_block_start", index=0, content_block=dict(type="tool_use", id="a", name="read")),
            dict(type="content_block_delta", index=0, delta=dict(type="input_json_delta", partial_json='{"id":')),
            dict(type="content_block_delta", index=0, delta=dict(type="input_json_delta", partial_json='1}')),
            dict(type="content_block_stop", index=0),
            dict(type="message_delta", delta=dict(stop_reason="tool_use"), usage=dict(output_tokens=18)),
            dict(type="message_stop"),
        ]
        requests = []

        def net(p):
            requests.append(json.loads(p["body"]))
            return dict(ok=True, items=events)

        ctx.routes["net"] = net
        tool = dict(type="function", function=dict(name="read", parameters=dict(type="object")))
        payload = dict(messages=[dict(role="user", content="Read.")], tools=[tool],
                       tool_choice=dict(type="function", function=dict(name="read")))
        async def request_pair():
            measured = await llm._input_size(ctx, payload)
            self.assertEqual((measured["input_tokens"], measured["capacity"]), (7800, 8192))
            return await llm._route_chat(ctx, payload)
        with mock.patch.object(llm, "_estimate_input", return_value=7800):
            result = asyncio.run(request_pair())
        self.assertEqual(len(requests), 1)
        self.assertEqual(requests[0]["tool_choice"], dict(type="tool", name="read"))
        self.assertEqual(requests[0]["max_tokens"], 392)
        self.assertEqual(result["usage"]["cache_hit_tokens"], 7300)
        self.assertEqual(result["usage"]["total_tokens"], 7818)
        self.assertEqual(result["tool_calls"][0]["function"]["arguments"], '{"id":1}')
        self.assertEqual(result["wire"]["headers"]["Authorization"], "***")
        self.assertFalse(_client.decode_sse(events[:-1])["ok"])

    def test_deepseek_rejects_unavailable_or_full_window(self):
        ctx = self.ctx()
        ctx.cfg["llm"].update(base_url=_client.DEEPSEEK, context_length=8192)
        net = mock.Mock(side_effect=AssertionError("No request is allowed for a full window."))
        ctx.routes["net"] = net
        for capacity in (8192, 8304, None, -1, False):
            ctx.cfg["llm"]["context_length"] = capacity
            result = asyncio.run(llm._route_chat(ctx, dict(messages=[dict(role="user", content="x" * 30000)])))
            self.assertFalse(result["ok"])
            self.assertEqual(result["code"], "context_length_exceeded" if capacity in (8192, 8304)
                             else "bad_context_length")
        net.assert_not_called()

    def test_encode(self):
        ctx = self.ctx()
        self.assertTrue(llm.setup(ctx))
        registrations = ctx.api.register.call_args_list
        self.assertEqual(len(registrations), 3)
        routes = {call.args[0]: call.args[1] for call in registrations}
        self.assertEqual(routes, {"llm.chat": llm._route_chat, "llm.input_size": llm._input_size,
                                  "llm.ollama_grammar": llm._ollama_grammar})
        grammar, = [call for call in registrations if call.args[0] == "llm.ollama_grammar"]
        self.assertIs(grammar.kwargs["internal"], True)
        fields = {"1": dict(type="string", enum=["yes", "no"], description="Apply here?")}
        schema = {"type": "object", "properties": fields, "x-hive-public-descriptions": True,
                  "description": "Private annotation", "x-hive-tools": [{"name": "internal"}]}
        projected = routes["llm.ollama_grammar"](None, dict(schema=schema))
        self.assertEqual(projected, dict(format=dict(type="object", properties=fields)))
        self.assertEqual(projected["format"], _client.ollama_grammar(schema))
        out = llm._route_encode(ctx, {"base_url": "http://x", "stream": True,
                                      "messages": [{"role": "user", "content": "a"}],
                                      "tools": [], "temperature": 0.2})
        self.assertTrue(out["ok"])
        self.assertTrue(out["payload"]["stream"])
        with mock.patch.object(llm._client, "encode", side_effect=ApiError("bad")):
            self.assertEqual(llm._route_encode(ctx, {})["code"], "bad")
        self.assertEqual(llm._route_decode_sse(ctx, {})["tool_calls"], None)
        self.assertEqual(llm.encode(ctx, base_url="http://x")["ok"], True)
        self.assertTrue(llm.decode(ctx, {})["ok"] is False)
        self.assertTrue(llm.decode_sse(ctx, [])["ok"])

    def test_encode_call_fail_wire(self):
        ctx = self.ctx()
        enc = llm._encode_call(ctx, {"base_url": "http://y", "tools": [],
                                     "tool_choice": "auto", "temperature": 1}, False)
        self.assertEqual(enc["url"], "http://y/chat/completions")
        self.assertFalse(enc["payload"]["stream"])
        ctx.cfg["llm"] = {}
        enc = llm._encode_call(ctx, {}, True)
        self.assertEqual(enc["code"], "llm_not_configured")
        self.assertEqual(llm._fail(ctx, {"error": "{\"error\":{\"code\":\"up\"}}",
                                         "code": "n"})["code"], "up")
        self.assertEqual(llm._fail(ctx, {"error": "[1]", "code": "n"})["code"], "n")
        self.assertEqual(llm._fail(ctx, {"error": "x"})["code"], "net_error")
        self.assertEqual(llm._fail(ctx, {})["error"], None)
        wire = llm._wire(ctx, {"url": "u", "headers": {"Authorization": "x"},
                               "payload": {"model": "m"}},
                         {"error": "e"}, {"text": "b"}, True)
        self.assertEqual(wire["headers"]["Authorization"], "***")
        self.assertEqual(wire["response"], "e")

    def test_chat(self):
        ctx = self.ctx()
        decoder = mock.patch.object(llm, "_route_decode_sse", side_effect=lambda _, p: ctx.routes["llm.decode_sse"](p))
        decoder.start()
        self.addCleanup(decoder.stop)
        encoder = mock.patch.object(llm, "_route_encode", side_effect=lambda _, p: ctx.routes["llm.encode"](p))
        encoder.start()
        self.addCleanup(encoder.stop)
        ctx.routes["llm.encode"] = lambda p: {"ok": False, "code": "x"}
        self.assertEqual(asyncio.run(llm._route_chat(ctx, {}))["code"], "x")
        ctx.routes["llm.encode"] = lambda p: {"ok": True, "url": "u", "headers": {},
                                               "payload": {}}
        ctx.routes["net"] = lambda p: {"ok": False, "code": "net", "error": "e"}
        out = asyncio.run(llm._route_chat(ctx, {"cancel": {"id": "c"}}))
        self.assertEqual(out["code"], "net")
        self.assertIn("wire", out)
        self.assertEqual(ctx.runtime.model_call.call_args_list, [mock.call("c", 1), mock.call("c", -1)])
        ctx.routes["net"] = lambda p: {"ok": True, "items": [{"a": 1}]}
        ctx.routes["llm.decode_sse"] = lambda p: {"ok": True}
        out = asyncio.run(llm._route_chat(ctx, {}))
        self.assertTrue(out["ok"])
        self.assertIn("wire", out)

    def test_timeout_from_config_and_payload_wins(self):
        """Caller timeout takes precedence, then llm.timeout, then the default."""
        ctx = self.ctx()
        encoder = mock.patch.object(llm, "_route_encode", side_effect=lambda _, p: ctx.routes["llm.encode"](p))
        encoder.start()
        self.addCleanup(encoder.stop)
        ctx.routes["llm.encode"] = lambda p: {"ok": True, "url": "u", "headers": {},
                                               "payload": {}}
        seen = {}

        def net(p):
            seen["timeout"] = p.get("timeout")
            return {"ok": True, "items": []}
        ctx.routes["net"] = net
        ctx.cfg["llm"]["timeout"] = 7
        asyncio.run(llm._route_chat(ctx, {}))
        self.assertEqual(seen["timeout"], 7)
        asyncio.run(llm._route_chat(ctx, {"timeout": 2}))
        self.assertEqual(seen["timeout"], 2)
        asyncio.run(llm._route_chat(ctx, {"timeout": ""}))
        self.assertEqual(seen["timeout"], 7)
        ctx.cfg["llm"].pop("timeout")
        asyncio.run(llm._route_chat(ctx, {"timeout": ""}))
        self.assertIsNone(seen["timeout"])
        ctx.cfg["llm"]["timeout"] = 5
        asyncio.run(llm._route_chat(ctx, {}))
        self.assertEqual(seen["timeout"], 5)
        self.assertEqual(llm._limit(ctx, {"timeout": 3}), 3)

class AuthTest(unittest.TestCase):
    def ctx(self, **cfg):
        c = Ctx()
        c.cfg["server"] = cfg.get("server") or cfg or {"auth": {"enabled": False}}
        return c

    def handlers(self, ctx):
        auth.setup(ctx)
        return {call.args[0]: call.args[1] for call in ctx.api.register.call_args_list}

    def test_setup_status_verify(self):
        ctx = self.ctx(server={"auth": {"enabled": False}, "token": ""})
        with mock.patch.object(auth, "_default_warning", side_effect=RuntimeError("x")):
            self.handlers(ctx)
        hs = self.handlers(ctx)
        self.assertTrue(hs["auth.verify"](ctx, {}).get("allow"))
        self.assertEqual(hs["auth.status"](ctx, {})["warning"], "")
        ctx.cfg["server"] = {"token": "node-only"}
        self.assertFalse(hs["auth.verify"](ctx, {"token": "node-only"})["allow"])
        self.assertFalse(hs["auth.verify"](ctx, {})["allow"])
        self.assertEqual(hs["auth.verify"](ctx, {"token": "x"})["reason"], "unauthorized")
        ctx.cfg["server"]["auth"] = {"enabled": True}
        self.assertFalse(hs["auth.verify"](ctx, {"token": "node-only"})["allow"])
        self.assertEqual(set(hs["auth.status"](ctx, {})), {"enabled", "username", "warning", "default_password"})
        self.assertEqual(hs["auth.verify"](ctx, {"token": "../x"})["reason"], "unauthorized")
        ctx.cfg["auth_paths"] = {"session": ""}
        ctx.routes["config.get"] = lambda p: ({"value": ""} if p.get("key") == "auth.paths"
                                               else {"value": ctx.cfg["server"].get("auth")})
        self.assertEqual(hs["auth.verify"](ctx, {"token": "ok"})["reason"], "unauthorized")
        ctx.routes["config.get"] = lambda p: ({"value": {"session": "auth/{token}.yaml"}}
                                               if p.get("key") == "auth.paths"
                                               else {"value": ctx.cfg["server"].get("auth")})
        ctx.store_exc = True
        self.assertEqual(hs["auth.verify"](ctx, {"token": "ok"})["reason"], "unauthorized")
        ctx.store_exc = False
        hs2 = self.handlers(ctx)
        self.assertEqual(hs2["auth.verify"](ctx, {"token": "ok"})["allow"], True)
        ctx.routes["store.read"] = lambda p: {"exists": True, "value": {"token": "t"}}
        hs3 = self.handlers(ctx)
        self.assertEqual(hs3["auth.verify"](ctx, {"token": "ok"})["allow"], False)
        ctx.routes["auth.build_session"] = lambda p: {"token": "t"}
        ctx.routes["auth.session_view"] = lambda p: {"token": "t"}
        hs4 = self.handlers(ctx)
        ctx.cfg["server"] = {"auth": {"enabled": True, "username": "u"}}
        self.assertTrue(hs4["auth.status"](ctx, {})["enabled"])
        ctx.cfg["server"] = {"auth": {"enabled": True}}
        with mock.patch.object(auth, "_default_warning", side_effect=RuntimeError("x")):
            self.assertFalse(hs4["auth.status"](ctx, {})["default_password"])
        with mock.patch.object(auth, "_default_warning",
                               return_value={"default": True, "reason": "empty"}):
            self.assertTrue(hs4["auth.status"](ctx, {})["default_password"])
        self.assertEqual(hs4["auth.session_path"](ctx, {"token": "t"})["path"],
                         "auth/t.yaml")
        self.assertEqual(hs4["auth.session_path"](
            ctx, {"token": "t", "paths": {"session": "x/{token}.yaml"}})["path"],
            "auth/t.yaml")
        ctx.routes["store.read"] = lambda p: {"exists": False, "value": None}
        self.assertEqual(hs4["auth.verify"](ctx, {"token": "ok"})["reason"], "unauthorized")

    def test_throttle(self):
        ctx = self.ctx(server={"auth": {"login_guard": {"enabled": True}}})
        ctx.throttle = {"a": {"failures": 0, "last": 0}}
        self.assertEqual(auth._throttle_mutate(ctx, [], True)["entries"], ctx.throttle)
        out = auth._throttle_mutate(ctx, ["k"], False)
        self.assertEqual(out["entries"]["k"]["failures"], 1)
        ctx.throttle = {"k": {"failures": 5, "last": 10}}
        ctx.cas_seq = [{"ok": False, "conflict": True}, {"ok": True}]
        self.assertNotIn("error", auth._throttle_mutate(ctx, ["k"], False))
        self.assertEqual(ctx.cas_seq, [])
        ctx.cas_seq = [{"ok": False, "code": "bad"}]
        self.assertEqual(auth._throttle_mutate(ctx, ["k"], False)["error"], "bad")
        ctx.cas_seq = [{"ok": False, "conflict": True}] * auth.policy.session.write_attempts
        self.assertEqual(auth._throttle_mutate(ctx, ["k"], False)["error"],
                         "guard_conflict_exhausted")
        self.assertEqual(ctx.cas_seq, [])
        ctx.throttle = []
        self.assertEqual(auth._throttle_read(ctx), {})
        self.assertFalse(auth._guard_cfg(ctx)["enabled"] is False)

    def test_login_change(self):
        ctx = self.ctx(server={"auth": {"enabled": True,
                                             "login_guard": {"enabled": False},
                                             "salt": "s", "username": "u",
                                             "password_hash": "h", "ttl": "x"}})
        ctx.cfg["server"]["auth"]["login_guard"] = {"enabled": True}
        with mock.patch.object(auth._pure, "throttle_check",
                               return_value={"blocked": True, "retry_after": 1}):
            self.assertEqual(auth._route_login(ctx, {})["code"], "too_many_attempts")
        ctx.cfg["server"]["auth"]["login_guard"] = {"enabled": False}
        self.assertEqual(auth._route_login(ctx, {})["code"], "bad_credentials")
        ctx.cfg["server"]["auth"]["login_guard"] = {"enabled": True}
        with mock.patch.object(auth, "_throttle_mutate",
                               return_value={"error": "e"}):
            self.assertEqual(auth._route_login(ctx, {})["code"], "login_guard_unavailable")
        with mock.patch.object(auth, "_throttle_mutate",
                               return_value={"blocked": True, "retry_after": 2}):
            self.assertEqual(auth._route_login(ctx, {})["retry_after"], 2)
        ctx.cfg["server"]["auth"]["login_guard"] = {"enabled": False}
        checks = mock.patch.object(auth._pure, "credentials_ok", return_value={"ok": True})
        checks.start()
        self.addCleanup(checks.stop)
        for lifetime in (None, "x", 0, -1):
            with self.subTest(lifetime=lifetime):
                ctx.cfg["server"]["auth"]["ttl"] = lifetime
                out = auth._route_login(ctx, {})
                self.assertEqual(out["token"], "tok")
                self.assertEqual(out["effects"][0]["path"], "auth/tok.yaml")
                self.assertEqual(out["effects"][0]["value"]["expires"], 10 + auth.policy.defaults.server.auth.ttl)
                record = auth._pure.build_session(dict(token="tok", issued=10, ttl=lifetime))
                self.assertEqual(record["expires"], 9 if lifetime == -1 else 10)
                self.assertTrue(auth._pure.session_valid(dict(record=record, now=10))["expired"])
        ctx.cfg["server"]["auth"]["ttl"] = 100
        configured = auth._route_login(ctx, {})
        self.assertEqual(configured["token"], "tok")
        self.assertEqual(configured["effects"][0]["value"]["expires"], 110)
        ctx.cfg["server"]["auth"]["ttl"] = "x"
        ctx.cfg["server"]["auth"]["login_guard"] = {"enabled": True}
        with mock.patch.object(auth, "_throttle_mutate", return_value={"error": "e"}):
            self.assertEqual(auth._route_login(ctx, {})["code"],
                             "login_guard_unavailable")
        ctx.cfg["server"]["auth"]["login_guard"] = {"enabled": False}
        self.assertEqual(auth._too_many(1)["message"], "登录失败次数过多，请 1 分钟后再试")


if __name__ == "__main__":
    unittest.main()
