"""Exercise console reads and writes against isolated deployments and a fresh process."""
import json
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

import yaml

from hive_policy import policy
from _fixtures import ROOT, stage, write_config
from ai_new.modules.agent_common.boot.private._boot import Context, _build


class ConsoleSettings(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.root = stage(Path(folder))
        self.config = self.root / "agent_common/config"
        self.file = self.config / "console-overrides.yaml"
        for key in ("AI_NEW_DATA", "AI_NEW_NODE_CONFIG", "AI_NEW_NODE_NAME", "AI_NEW_NODE_ID",
                    "AI_NEW_NODE_ENDPOINT", "AI_NEW_PORT", "AI_NEW_LLM_BASE_URL", "AI_NEW_STORE_URL"):
            if key in os.environ:
                self.addCleanup(os.environ.__setitem__, key, os.environ.pop(key))
            else:
                self.addCleanup(os.environ.pop, key, None)
        os.environ["AI_NEW_DATA"] = folder

    def start(self, **extra):
        self.original = write_config(self.root, dict(server=dict(host="127.0.0.1", port=0,
                                                                token="private-token"), **extra))
        self.ctx = Context(ROOT)
        _build(self.ctx, start_phase=False)
        self.addCleanup(self.ctx.http.server_close)
        self.saved = self.original.read_bytes()
        self.get()

    def get(self, **payload):
        result = self.ctx.demand_engine.run_callable("settings-control", payload)
        self.assertTrue(result["ok"], result.get("failed"))
        self.view = result["result"]
        self.fields = {field["key"]: field for field in self.view["fields"]}
        self.assertNotIn("private-", str(self.view))

    def save(self, **edits):
        self.get(revision=self.view["revision"], changes=[dict(key=k, value=v) for k, v in edits.items()])

    def reject(self, **payload):
        before = self.file.read_bytes() if self.file.exists() else None
        result = self.ctx.demand_engine.run_callable("settings-control", payload)
        self.assertFalse(result["ok"])
        self.assertEqual(self.file.read_bytes() if self.file.exists() else None, before)

    def test_public_setting_descriptions_and_runtime_constraints(self):
        import hive_policy
        from ai_new.modules.agent_common.config.private._settings import Invalid, _catalog

        self.start(pc_route="local")
        for field in self.fields.values():
            self.assertTrue(field["label"].strip() and field["description"].strip() and field["section"].strip())
            if field["kind"] in ("int", "number"):
                self.assertTrue(field["unit"], field["key"])
                if field["next"] is not None:
                    self.assertLessEqual(field["min"], field["next"], field["key"])
                    self.assertLessEqual(field["next"], field["max"], field["key"])
        self.assertIn("DeepSeek", self.fields["pricing"]["next"])
        self.assertNotEqual(self.fields["policy.storage.read_bytes"]["label"],
                            self.fields["policy.command.read_bytes"]["label"])
        self.assertTrue(self.fields["policy.storage.read_bytes"]["advanced"])
        self.assertNotIn("policy.console.summary_chars", self.fields)
        recovery_label = self.fields["sessions.context.resume_on_boot"]["label"].lower()
        for key, terms in {
            "artifacts.max_bytes": ("read page", "bytes", "downloads"),
            "policy.storage.log_gzip_min_bytes": ("journal", "wire", "context", "bytes"),
            "policy.storage.log_gzip_level": ("gzip", "cpu"),
            "policy.context.active_ancestors": ("cache", "current frame", "journal", "frames"),
            "policy.context.receipt_divisor": ("retained prefix", "output reserve", "batch", "private files"),
            "sessions.context.resume_on_boot": ("startup", "periodic", "cluster"),
            "sessions.reconcile.enabled": ("requires " + recovery_label,),
            "runtime.future_timeout": ("stop request", "pending"),
            "policy.recall.dialogue_page": ("user turns",),
            "policy.recall.query_chars": (
                "retrieval", "reranking", "characters", "todo entry", "authored input fields",
                "results", "corrections", "retries start no automatic search",
                "explicit searches", "original text",
            ),
        }.items():
            with self.subTest(key=key):
                field = self.fields[key]
                text = " ".join(field.get(part, "") for part in ("label", "description", "unit")).lower()
                for term in terms:
                    self.assertIn(term, text, f"Check {key} against its runtime consumer")
        controls = hive_policy.controls(hive_policy.demand_directory())
        controls["config"]["Recovery"]["runtime.undocumented"] = "workers"
        with self.assertRaisesRegex(Invalid, "Document every setting"):
            _catalog(controls)
        padding = "policy.context.schema_padding_percent"
        self.assertEqual(self.fields[padding]["min"], 0)
        self.save(**{padding: 0})
        self.assertEqual(self.fields[padding]["next"], 0)
        self.assertEqual(hive_policy.load_policy(hive_policy.demand_directory()).context.schema_padding_percent, 0)
        for name in ("log_gzip_min_bytes", "log_gzip_level"):
            field = self.fields["policy.storage." + name]
            self.assertTrue(field["advanced"])
            self.assertEqual(field["next"], getattr(policy.storage, name))
            self.reject(revision=self.view["revision"], changes=[dict(key=field["key"], value=field["max"] + 1)])
        nodes = policy.nodes
        for key, value in (("heartbeat_seconds", nodes.ttl_seconds),
                           ("lease_ttl_seconds", nodes.ttl_seconds - 1),
                           ("renew_min_seconds", nodes.renew_max_seconds + 1),
                           ("renew_max_seconds", max(nodes.claim_ttl_floor_seconds,
                                                     nodes.lease_ttl_seconds * nodes.lease_claim_factor))):
            with self.subTest(key=key):
                self.reject(revision=self.view["revision"], changes=[dict(key="policy.nodes." + key, value=value)])

    def test_company_profile_uses_deployed_binding_and_retires_summary_controls(self):
        company = dict(base_url="https://private-provider.example/v1", model="chat", api_key="private-credential")
        self.start(pc_route="local", pc_single_server=True, llm=dict(profiles=dict(company=company)))
        self.assertIn("company", self.view["sources"])
        self.assertNotIn("profile.pc.wire_schema", self.fields)
        self.get(revision=self.view["revision"], create=dict(name="team", source="company"))
        self.save(**{"profile.team.model": "new-model"})
        self.assertEqual(self.fields["profile.team.model"]["next"], "new-model")
        self.assertFalse(any(key.endswith(".wire_schema") or key.startswith(("policy.recall.summary_", "todos.summary_")) for key in self.fields))
        self.reject(revision=self.view["revision"], changes=[dict(key="todos.summary_profile", value="team")])
        self.assertNotIn("private-", self.file.read_text())

    def test_route_alias_and_restarted_fresh_process(self):
        self.start(pc_route="local")
        self.assertNotIn("pc_single_server", self.fields)
        self.assertFalse(self.view["pending"])
        self.assertEqual(self.view["sources"], ["pc"])
        self.assertEqual(self.fields["profile.default.provider"]["source"], "Alias of pc")
        self.assertTrue(self.fields["profile.pc.think"]["next"])
        self.assertFalse(any(key.endswith((".schema_retry", ".schema_first")) for key in self.fields))
        self.get(revision=self.view["revision"], create=dict(name="local-test", source="pc"))
        workers = self.fields["runtime.session_workers"]["current"]
        self.assertEqual(workers, self.ctx.cfg["runtime"]["session_workers"])
        self.assertNotEqual(workers, 3)
        self.save(**{"profile.pc.model": "fixture-chat", "profile.pc.think": False,
                     "profile.local-test.num_batch": 83, "policy.recall.checklists": 4,
                     "policy.recall.candidates": 23, "todos.recall_selector.think": True,
                     "policy.recall.automatic_tools": 1, "policy.recall.automatic_notes": 2,
                     "policy.recall.automatic_memory": 5, "policy.recall.query_chars": 715,
                     "todos.embedding_model": "fixture-embedding",
                     "policy.console.poll_ms": 810, "policy.command.timeout_seconds": 17,
                     "policy.storage.log_gzip_min_bytes": 1200, "policy.storage.log_gzip_level": 1,
                     "runtime.session_workers": 3,
                     "sessions.context.resume_on_boot": False, "policy.fork.until_return": False})
        self.assertTrue(self.view["pending"])
        self.assertEqual(self.ctx.cfg["runtime"]["session_workers"], workers)
        self.assertEqual(self.fields["runtime.session_workers"]["next"], 3)
        self.assertNotEqual(self.ctx.cfg["llm"]["model"], "fixture-chat")
        self.assertEqual(self.original.read_bytes(), self.saved)
        code = """
from pathlib import Path
from hive_policy import policy, console_settings
from ai_new.modules.agent_common.boot.private._boot import Context, _build
from ai_new.modules.agent_common.llm import _encode_call
from scripts.pc_model import resident_settings
ctx = Context(Path.cwd())
_build(ctx, start_phase=False)
try:
    view = ctx.demand_engine.run_callable("settings-control", {})["result"]
    assert not view["pending"]
    cfg, todos = ctx.cfg["llm"], ctx.cfg["todos"]
    assert cfg["model"] == cfg["profiles"]["pc"]["model"] == "fixture-chat"
    assert todos["embedding_model"] == "fixture-embedding"
    assert resident_settings()["models"] == {"/api/chat":"fixture-chat", "/api/embed":"fixture-embedding"}
    assert policy.recall.candidates == 23 and policy.recall.checklists == 4
    assert policy.recall.query_chars == 715
    from ai_new.modules.agent.todos.private import _rerank
    assert [_rerank.selection_limit(kind, policy.recall.candidates)
            for kind in ("tools", "notes", "memory")] == [1, 2, 5]
    assert todos["recall_selector"]["think"]
    assert not any(key.startswith("summary_") for key in todos)
    assert ctx.runtime._session_pool._max_workers == 3
    assert not ctx.cfg["sessions"]["context"]["resume_on_boot"]
    assert policy.command.timeout_seconds == 17
    import gzip
    for length, expected in ((1199, b"a" * 1199), (1200, gzip.compress(b"a" * 1200, compresslevel=1, mtime=0))):
        address = dict(module="agent/logs", path="wire/S/practice-1.jsonl")
        saved = ctx.api.call("store.write_text", dict(address, text="a" * length))
        assert Path(saved["path"]).read_bytes() == expected
        assert ctx.api.call("store.read_text", address)["value"] == "a" * length
    public = console_settings(policy)
    assert public["poll_ms"] == 810 and not public["until_return"]
    tools = [dict(type="function", function=dict(name="done", parameters=dict(type="object")))]
    request = _encode_call(ctx, dict(llm_profile="local-test", messages=[dict(role="user",content="fixture")],
                                     tools=tools), True)
    assert request["payload"]["tools"] == tools and "format" not in request["payload"]
    assert request["payload"]["options"]["num_batch"] == 83
    assert request["payload"]["think"] is False
finally:
    ctx.http.server_close()
"""
        result = subprocess.run([sys.executable, "-B", "-c", code], cwd=ROOT, capture_output=True,
                                text=True, timeout=policy.acceptance.startup_seconds)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.get(revision=self.view["revision"], remove="local-test")
        self.assertNotIn("local-test", self.view["custom"])
        self.save(pc_route="relay")
        self.assertEqual(self.fields["profile.pc.provider"]["source"], "Managed relay")
        self.assertEqual(self.fields["profile.default.provider"]["next"], "Unconfigured")
        self.assertEqual(self.fields["profile.default.model"]["next"], "")
        self.assertEqual(self.fields["profile.default.model"]["kind"], "read")
        self.assertNotIn("options", self.fields["profile.default.model"])
        self.assertNotIn("todos.summary_profile", self.fields)

    def test_pc_copy_follows_active_decoder_and_keeps_a_smaller_budget(self):
        self.start(pc_route="local")
        self.get(revision=self.view["revision"], create=dict(name="copy", source="pc"))
        native = self.fields["profile.pc.model"]["next"]
        batch = self.fields["profile.pc.num_batch"]["next"]
        capacity = self.fields["profile.pc.context_length"]["next"]
        limit = capacity // 2
        for key in ("profile.copy.num_batch", "profile.copy.keep_alive", "profile.pc.keep_alive"):
            self.assertEqual(self.fields[key]["kind"], "read")
            self.reject(revision=self.view["revision"], changes=[dict(key=key, value=1)])
        self.assertEqual(self.fields["profile.copy.context_length"]["upper_bound"],
                         dict(against="profile.pc.context_length", strict=False))
        self.reject(revision=self.view["revision"],
                    changes=[dict(key="profile.copy.context_length", value=capacity + 1)])
        self.save(**{"profile.pc.num_batch": batch + 1, "profile.copy.context_length": limit,
                     "profile.copy.timeout": 87})
        self.assertEqual(self.fields["profile.copy.num_batch"]["next"], batch + 1)
        self.assertEqual(self.fields["profile.copy.context_length"]["next"], limit)
        code = """
import json, sys
from pathlib import Path
from ai_new.modules.agent_common.boot.private._boot import Context, _build
from ai_new.modules.agent_test.private._prompt_fixture import decoder_evidence
from scripts import native_chat
ctx = Context(Path.cwd())
_build(ctx, start_phase=False)
try:
    active = sys.argv[1] == "native"
    settings = native_chat.SETTINGS
    assert settings["native"] is active
    pc = ctx.cfg["llm"]["profiles"]["pc"]
    copy = ctx.cfg["llm"]["profiles"]["copy"]
    assert copy["context_length"] == int(sys.argv[2])
    assert settings["warmup"]["options"]["num_ctx"] == pc["context_length"]
    assert copy["timeout"] == 87
    assert copy["model"] == ctx.cfg["llm"]["native_model"]
    address = copy["base_url"].removesuffix("/v1")
    if active and ctx.cfg["pc_route"] == "local":
        address = f'http://127.0.0.1:{settings["ports"]["native"]}'
    probes, streams = [], []
    async def probe(ctx, req):
        probes.append(req["url"])
        return dict(ok=True, text=json.dumps(dict(models=[dict(model=copy["model"])])))
    async def stream(ctx, req):
        wire = json.loads(req["body"])
        streams.append((req["url"], wire))
        events = [dict(message=dict(content="Reply"), done=True, done_reason="stop")]
        decoder_evidence(wire, events)
        return dict(ok=True, status=200, items=events, raw=json.dumps(events[-1]))
    ctx.api.substitute("net.request", probe)
    ctx.api.substitute("net.request_stream", stream)
    result = ctx.demand_engine.run_callable("ticket-models", dict(probe="copy"))
    assert result["ok"] and address + "/api/ps" in probes, (result, probes)
    label = next(i for i in result["result"]["items"] if i["profile"] == "copy")
    assert label["capacity"] == copy["context_length"] and label["generation"]["state"] == "resident"
    tools = [dict(type="function", function=dict(name="done", parameters=dict(type="object", properties={})))]
    request = dict(llm_profile="copy", messages=[dict(role="user", content="Inspect.")], tools=tools)
    measured = ctx.api.call("llm.input_size", request, caller=None)
    result = ctx.api.call("llm.chat", request, caller=None)
    assert result["ok"] and result["content"] == "Reply", result
    (url, wire), = streams
    assert url == address + "/api/chat", url
    assert wire["think"] is True and wire["tools"] == tools and "format" not in wire
    if active:
        assert "keep_alive" not in wire and wire["native"]["grammar_lazy"]
        assert measured["capacity"] == copy["context_length"]
        expected = copy["context_length"] - measured["input_tokens"]
        assert wire["options"] == dict(settings["warmup"]["options"], num_predict=expected)
        assert native_chat.completion(wire)["n_predict"] == expected
    else:
        assert "native" not in wire and wire["keep_alive"] == 37
        assert wire["options"] == dict(num_ctx=copy["context_length"], num_batch=43)
finally:
    ctx.http.server_close()
"""
        def restart(mode):
            result = subprocess.run([sys.executable, "-B", "-c", code, mode, str(limit)], cwd=ROOT, capture_output=True,
                                    text=True, timeout=policy.acceptance.startup_seconds)
            self.assertEqual(result.returncode, 0, result.stderr)

        restart("native")
        self.save(**{"profile.pc.model": "other", "profile.copy.model": native,
                     "profile.copy.keep_alive": 37, "profile.copy.num_batch": 43})
        restart("ollama")
        self.save(**{"pc_route": "relay", "profile.pc.model": native})
        for key in ("profile.copy.num_batch", "profile.copy.keep_alive"):
            self.assertEqual(self.fields[key]["kind"], "read")
            self.assertIn("inactive", self.fields[key]["source"])
            self.assertIn(str(yaml.safe_load(self.file.read_bytes())[key]), self.fields[key]["description"])
        restart("native")
        self.save(**{"pc_route": "local", "profile.pc.model": "other"})
        self.assertEqual(self.fields["profile.copy.num_batch"]["next"], 43)
        self.assertEqual(self.fields["profile.copy.keep_alive"]["next"], 37)
        self.save(**{"profile.pc.model": native})
        self.get(revision=self.view["revision"], changes=[dict(key="profile.copy.num_batch", reset=True)])
        self.assertFalse(self.fields["profile.copy.num_batch"]["override"])
        self.assertEqual(self.fields["profile.pc.context_length"]["kind"], "read")
        self.reject(revision=self.view["revision"], changes=[dict(key="profile.pc.context_length", value=limit - 1)])
        self.assertEqual(self.fields["profile.copy.context_length"]["next"], limit)

    def test_model_windows_follow_selected_service_and_ignore_legacy_overrides(self):
        import hive_policy

        windows = yaml.safe_load((self.root / "agent_common/demand_engine/demands/platform-contract.yaml")
                                 .read_bytes())["settings"]["model_windows"]
        provider = dict(base_url=hive_policy.DEEPSEEK_MESSAGES, model="deepseek-v4-pro", context_length=8192,
                        api_key="private-test")
        self.file.write_text(yaml.safe_dump({"profile.deepseek.model": "deepseek-flash",
                                           "profile.deepseek.context_length": 4096,
                                           "profile.pc.context_length": 2048}))
        self.start(pc_route="local", llm=dict(profiles=dict(
            deepseek=provider, custom=dict(provider, base_url="https://gateway.invalid/v1"))))
        pc = self.fields["profile.pc.model"]["current"]
        local = windows["native"][pc]["context_length"]
        remote = windows["deepseek"]["deepseek-flash"]["context_length"]
        self.assertEqual(self.ctx.cfg["llm"]["context_length"], local)
        for name, expected in (("pc", local), ("deepseek", remote)):
            key = "profile." + name + ".context_length"
            field = self.fields[key]
            self.assertEqual((field["kind"], field["current"], field["next"]), ("read", expected, expected))
            self.assertIn("inactive", field["source"])
            self.reject(revision=self.view["revision"], changes=[dict(key=key, value=expected // 2)])
            self.assertEqual(self.ctx.cfg["llm"]["profiles"][name]["context_length"], expected)
        self.assertEqual(self.fields["profile.custom.context_length"]["current"], provider["context_length"])
        result = self.ctx.demand_engine.run_callable("ticket-models", {})
        self.assertTrue(result["ok"], result.get("failed"))
        capacities = {item["profile"]: item["capacity"] for item in result["result"]["items"]}
        self.assertEqual((capacities["pc"], capacities["deepseek"]), (local, remote))
        self.save(**{"profile.deepseek.model": "other", "profile.pc.model": "other"})
        self.assertEqual(self.fields["profile.deepseek.context_length"]["next"], 4096)
        self.assertEqual(self.fields["profile.pc.context_length"]["next"], 2048)
        self.save(**{"profile.deepseek.model": provider["model"], "profile.pc.model": pc})
        self.assertEqual(self.fields["profile.deepseek.context_length"]["next"], remote)
        self.assertEqual(self.fields["profile.pc.context_length"]["next"], local)

    def test_relay_copies_follow_the_pc_model_through_switch_and_restart(self):
        self.start(pc_route="relay")
        self.get(revision=self.view["revision"], create=dict(name="copy", source="pc"))
        key = "profile.copy.model"
        self.assertEqual(self.fields[key]["kind"], "read")
        self.reject(revision=self.view["revision"], changes=[dict(key=key, value="different")])
        self.save(pc_route="local")
        self.assertEqual(self.fields[key]["kind"], "model")
        self.save(**{key: "local-only"})
        self.reject(revision=self.view["revision"], changes=[dict(key="pc_route", value="relay"),
                                                             dict(key=key, value="different")])
        self.save(pc_route="relay")
        self.save(**{"profile.pc.model": "chat-v2", "profile.copy.num_batch": 43})
        self.assertEqual(self.fields[key]["next"], "chat-v2")
        self.assertIn("inactive", self.fields[key]["source"])
        code = """
import io, json
from http.client import HTTPMessage
from pathlib import Path
from types import SimpleNamespace
from ai_new.modules.agent_common.boot.private._boot import Context, _build
from ai_new.modules.agent_common.llm import _encode_call
from scripts.pc_model import Inference
ctx = Context(Path.cwd())
_build(ctx, start_phase=False)
try:
    models = ctx.demand_engine.run_callable("ticket-models", {})["result"]["items"]
    assert {p["profile"]:p["model"] for p in models} == {"copy":"chat-v2", "pc":"chat-v2"}
    tools = [dict(type="function", function=dict(name="done", parameters=dict(type="object")))]
    wire = _encode_call(ctx, dict(llm_profile="copy", messages=[dict(role="user",content="fixture")],
                                  tools=tools), True)
    assert wire["payload"]["tools"] == tools and "format" not in wire["payload"]
    assert wire["payload"]["think"] is True
    assert wire["payload"]["options"]["num_batch"] == 43
    assert wire["url"].endswith("/api/chat")
    body = json.dumps(wire["payload"]).encode()
    accepted, errors = [], []
    headers = HTTPMessage()
    headers["Content-Length"] = str(len(body))
    handler = SimpleNamespace(path="/api/chat", models=Inference.models, headers=headers,
                              rfile=io.BytesIO(body), forward=accepted.append, send_error=lambda *args:errors.append(args))
    Inference.do_POST(handler)
    assert accepted == [body] and not errors
finally:
    ctx.http.server_close()
"""
        result = subprocess.run([sys.executable, "-B", "-c", code], cwd=ROOT, capture_output=True,
                                text=True, timeout=policy.acceptance.startup_seconds)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.save(pc_route="local")
        self.assertEqual(self.fields[key]["next"], "local-only")
        self.save(pc_route="relay")
        self.get(revision=self.view["revision"], changes=[dict(key=key, reset=True)])
        self.assertFalse(self.fields[key]["override"])
        self.save(pc_route="local")
        self.assertEqual(self.fields[key]["next"], "chat-v2")

    def test_deployment_secrets_and_conflicting_writes(self):
        node = self.root / "node.yaml"
        node.write_text(yaml.safe_dump(dict(pc_route="relay", runtime=dict(api_workers=7),
                                            nodes=dict(endpoint="https://private-node/"),
                                            llm=dict(base_url="https://private-provider/api?key=private-secret",
                                                     api_key="private-key", model="deployed"))), encoding="utf8")
        os.environ["AI_NEW_NODE_CONFIG"] = str(node)
        self.start()
        self.assertEqual(self.fields["profile.default.model"]["kind"], "read")
        self.assertEqual(self.fields["runtime.api_workers"]["kind"], "read")
        revision = self.view["revision"]
        for key, value in (("server.auth.enabled", False), ("server.token", "fake"),
                           ("profile.default.base_url", "http://localhost"), ("todos.embedding_url", "url"),
                           ("pc_route", "local"), ("runtime.api_workers", 4),
                           ("runtime.session_workers", True), ("policy.nodes.ttl_seconds", 1),
                           ("policy.console.poll_ms", -1), ("todos.summary_profile", "missing"),
                           ("todos.recall_selector.profile", "default"), ("web.bundle", "fake"),
                           ("profile.pc.model", "x-cloud"), ("../../config.yaml", 1)):
            with self.subTest(key=key):
                self.reject(revision=revision, changes=[dict(key=key, value=value)])
        self.reject(revision=revision, create=dict(name="../bad", source="default"))
        self.reject(revision=revision, create=dict(name="pc", source="default"))
        self.get(revision=revision, create=dict(name="service", source="default"))
        self.assertNotIn("private-", self.file.read_text(encoding="utf8"))
        self.reject(revision=revision, remove="service")
        self.save(**{"profile.service.timeout": 65})
        self.get(revision=self.view["revision"], changes=[dict(key="profile.service.timeout", reset=True)])
        self.assertFalse(self.fields["profile.service.timeout"]["override"])
        self.assertEqual(self.saved, self.original.read_bytes())
        node.write_text(node.read_text(encoding="utf8") + "pc_timeout: 51\n", encoding="utf8")
        self.reject(revision=self.view["revision"], remove="service")

    def test_cross_origin_and_unauthenticated_host(self):
        self.start()
        host = self.ctx.http
        threading.Thread(target=host.serve_forever, daemon=True).start()
        self.addCleanup(host.shutdown)
        url = f"http://127.0.0.1:{host.server_address[1]}/api/rpc/demand_engine/run"
        request = urllib.request.Request(url, data=b'{"id":"settings-control"}',
                                         headers={"Content-Type": "application/yaml", "X-Auth-Token": "private-token"})
        with self.assertRaises(urllib.error.HTTPError) as denied:
            urllib.request.urlopen(request, timeout=policy.acceptance.api_seconds)
        self.assertEqual(denied.exception.code, 401)
        self.ctx.cfg["server"]["token"] = ""
        for headers in ({"Origin": "https://foreign.invalid"}, {"Sec-Fetch-Site": "cross-site"},
                        {"Host": "foreign.invalid"}, {"Content-Type": "text/plain"}):
            request = urllib.request.Request(url, data=json.dumps(dict(id="settings-control")).encode(),
                                             headers={"Content-Type": "application/yaml", **headers})
            with self.assertRaises(urllib.error.HTTPError) as error:
                urllib.request.urlopen(request, timeout=policy.acceptance.api_seconds)
            self.assertEqual(error.exception.code, 403)

    def test_restart_needs_idle_current_revision_without_edits(self):
        from unittest.mock import Mock, patch
        self.start()
        revision = self.view["revision"]
        self.reject(restart=True, revision=revision)
        self.ctx.request_restart = Mock()
        self.reject(restart=True, revision="stale")
        self.reject(restart=True, revision=revision, changes=[])
        with patch.object(self.ctx.runtime, "active_keys", return_value={"busy"}):
            self.reject(restart=True, revision=revision)
        self.get(restart=True, revision=revision)
        self.assertTrue(self.view["restarting"])
        self.ctx.request_restart.assert_not_called()

    def test_one_writer_per_revision_and_node_precedence(self):
        self.start()
        revision = self.view["revision"]
        barrier = threading.Barrier(2)

        def save(workers):
            barrier.wait(timeout=policy.acceptance.join_seconds)
            payload = dict(revision=revision, changes=[dict(key="runtime.session_workers", value=workers)])
            return workers, self.ctx.demand_engine.run_callable("settings-control", payload)

        with ThreadPoolExecutor(max_workers=2) as pool:
            writes = dict(pool.map(save, (9, 10)))
        self.assertCountEqual([reply["ok"] for reply in writes.values()], [True, False])
        winner, = [value for value, reply in writes.items() if reply["ok"]]
        conflict, = [reply["result"] for reply in writes.values() if not reply["ok"]]
        self.assertEqual((conflict["status"], conflict["code"]), (409, "settings_conflict"))
        self.assertEqual(yaml.safe_load(self.file.read_bytes()), {"runtime.session_workers": winner})
        self.get()
        self.assertEqual(self.fields["runtime.session_workers"]["next"], winner)
        self.assertNotEqual(self.view["revision"], revision)
        self.assertEqual(self.view["revision"], writes[winner]["result"]["revision"])
        node = self.root / "node.yaml"
        node.write_text("runtime: {session_workers: 11}\n", encoding="utf8")
        os.environ["AI_NEW_NODE_CONFIG"] = str(node)
        self.get()
        field = self.fields["runtime.session_workers"]
        self.assertEqual(field["next"], 11)
        self.assertEqual(field["kind"], "read")
        self.get(revision=self.view["revision"], changes=[dict(key=field["key"], reset=True)])
        self.assertEqual(yaml.safe_load(self.file.read_bytes()), {})

    def test_local_alias_preserves_the_environment_and_rejects_linked_overrides(self):
        os.environ["AI_NEW_LLM_BASE_URL"] = "http://private-stub.invalid/v1"
        self.start(pc_route="local")
        self.assertEqual(self.ctx.cfg["llm"]["base_url"], os.environ["AI_NEW_LLM_BASE_URL"])
        self.assertEqual(self.fields["profile.default.provider"]["source"], "AI_NEW_LLM_BASE_URL")
        self.assertNotEqual(self.ctx.cfg["llm"]["profiles"]["pc"]["base_url"], os.environ["AI_NEW_LLM_BASE_URL"])
        os.link(self.original, self.file)
        self.reject(revision=self.view["revision"], changes=[dict(key="runtime.session_workers", value=8)])
        self.assertEqual(self.original.read_bytes(), self.saved)


def browser_settings(page, case):
    """Run with the recorded round still open and restore the staged source afterward."""
    from playwright.sync_api import expect
    page.locator("#open-settings").click()
    dialog = page.locator("#systemSettings")
    expect(dialog).to_be_visible()
    search = page.locator("#ssFind")
    search.fill("model name")
    expect(dialog.locator(".ss-context").first).to_contain_text("Profile")
    expect(dialog.locator("#ssBody")).to_contain_text("Embedding service")
    search.fill("schema_padding_percent")
    padding = dialog.locator('[data-key="policy.context.schema_padding_percent"]')
    expect(padding).to_be_visible()
    expect(dialog.locator(".ss-range")).to_contain_text("percent")
    padding.fill("invalid number")
    search.fill("session_workers")
    page.locator("#ssSave").click()
    expect(padding).to_be_focused()
    expect(padding).to_have_value("invalid number")
    expect(padding).to_have_attribute("aria-invalid", "true")
    expect(dialog.locator("#ssStatus")).to_contain_text("Tool schema padding")
    search.fill("session_workers")
    workers = dialog.locator('[data-key="runtime.session_workers"]')
    workers.fill(str(int(workers.input_value()) + 1))
    expect(dialog.locator("#ssStatus")).to_contain_text("Tool schema padding")
    dialog.locator("#ssLocate").click()
    expect(padding).to_be_focused()
    search.fill("schema_padding_percent")
    expect(padding).to_have_attribute("aria-invalid", "true")
    expect(dialog.locator(".ss-error")).to_contain_text("Whole numbers")
    if page.viewport_size["width"] <= policy.console.mobile_px:
        dialog.locator("#ssChoose").select_option(label="Recovery")
        dialog.locator("#ssChoose").select_option(label="Inference")
    else:
        dialog.locator('[data-section="Recovery"]').click()
        dialog.locator('[data-section="Inference"]').click()
    expect(padding).to_have_attribute("aria-invalid", "true")
    expect(padding).to_have_value("invalid number")
    padding.fill("0")
    expect(padding).not_to_have_attribute("aria-invalid", "true")
    expect(dialog.locator("#ssStatus")).not_to_contain_text("Tool schema padding")
    search.fill("heartbeat_seconds")
    heartbeat = dialog.locator('[data-key="policy.nodes.heartbeat_seconds"]')
    heartbeat.fill(str(policy.nodes.ttl_seconds))
    search.fill("price")
    page.locator("#ssSave").click()
    expect(heartbeat).to_be_focused()
    expect(dialog.locator("#ssStatus")).to_contain_text("Heartbeat interval")
    case.assertTrue(heartbeat.evaluate("""el=>{
        const rect=el.getBoundingClientRect();
        return document.elementFromPoint(rect.x+rect.width/2,rect.y+rect.height/2)===el;
    }"""))
    search.fill("policy.nodes.ttl_seconds")
    expiry = dialog.locator('[data-key="policy.nodes.ttl_seconds"]')
    expiry.fill(str(policy.nodes.ttl_seconds + 1))
    expect(dialog.locator("#ssStatus")).not_to_contain_text("Heartbeat interval")
    search.fill("heartbeat_seconds")
    expect(heartbeat).not_to_have_attribute("aria-invalid", "true")
    page.locator("#ssUndo").click()
    expect(dialog.locator("#ssSave")).to_be_disabled()
    search.fill("pricing")
    expect(dialog.locator("#ssBody")).to_contain_text("DeepSeek usage estimates")
    expect(dialog.locator("#ssBody")).not_to_contain_text("No billing consumer")
    page.locator("#ssFind").fill("session_workers")
    field = dialog.locator('[data-key="runtime.session_workers"]')
    expect(field).to_be_visible()
    previous = int(field.input_value())
    field.fill(str(previous + 1))
    page.locator("#ssSave").click()
    expect(dialog.locator("#ssStatus")).to_contain_text("Restart Hive")
    page.locator("#ssClose").click()
    page.locator("#open-settings").click()
    page.locator("#ssFind").fill("session_workers")
    expect(field).to_have_value(str(previous + 1))
    expect(dialog.locator(".ss-pending b")).to_have_text(str(previous))
    case.assertTrue(dialog.evaluate("d=>d.scrollWidth<=d.clientWidth"))
    case.assertTrue(dialog.locator("#ssBody").evaluate("d=>d.scrollWidth<=d.clientWidth"))
    dialog.locator("[data-reset]").click()
    page.locator("#ssSave").click()
    expect(field).to_have_value(str(previous))
    page.locator("#ssClose").click()
