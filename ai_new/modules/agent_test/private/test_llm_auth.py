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


def managed_context(route):
    import yaml
    from ai_new.modules.agent_common.config.private import _loader

    config = Path(__file__).resolve().parents[2] / "agent_common/config/data"
    defaults = yaml.safe_load((config / "config.default.yaml").read_bytes())
    profile = yaml.safe_load((config / "pc-model.yaml").read_bytes())
    ctx = Ctx()
    ctx.cfg = _loader.resolve(defaults, {"pc_route": route}, profile)
    return ctx


class RelayTest(unittest.TestCase):
    def _registered_window(self):
        import os
        import tempfile
        from ai_new.modules.agent_common.boot.private._boot import Context, _build, _shutdown
        from ai_new.modules.agent_test.private._fixtures import stage, write_config

        root = stage(self.enterContext(tempfile.TemporaryDirectory()))
        write_config(root, dict(pc_route="local", server=dict(host="127.0.0.1", port=0),
                                api=dict(internal_call_mode="enforce")))
        self.enterContext(mock.patch.dict(os.environ, AI_NEW_DATA=str(root)))
        ctx = Context(Path.cwd())
        _build(ctx, start_phase=False)
        self.addCleanup(_shutdown, ctx)
        profiles = ctx.cfg["llm"]["profiles"]
        pc = profiles["pc"]
        limit = pc["context_length"] // 2
        profiles["small"] = dict(pc, context_length=limit)
        tools = [dict(type="function", function=dict(name="done", parameters=dict(type="object", properties={})))]
        return ctx, root, limit, tools

    def test_registered_chat_keeps_local_count_keys_in_the_sizing_contract(self):
        from ai_new.modules.agent_test.private._prompt_fixture import decoder_evidence

        ctx, _, limit, tools = self._registered_window()
        pc = ctx.cfg["llm"]["profiles"]["pc"]
        body = dict(llm_profile="small", tools=tools, output_tokens=limit,
                    messages=[dict(role="user", content="Read.")])
        probes, streams = [], []

        async def tokenize(ctx, request):
            probes.append((request["url"], json.loads(request["body"])))
            return dict(ok=True, status=200, text=json.dumps(dict(tokens=[1] * (limit // 2))))

        async def stream(ctx, request):
            wire = json.loads(request["body"])
            streams.append(wire)
            events = [dict(message=dict(content="Reply"), done=True, done_reason="stop")]
            decoder_evidence(wire, events)
            return dict(ok=True, status=200, items=events, raw=json.dumps(events))

        ctx.api.substitute("net.request", tokenize)
        ctx.api.substitute("net.request_stream", stream)
        size = ctx.api.call("llm.input_size", body, caller=None)
        self.assertFalse(size["exact"])
        self.assertFalse(probes)
        keyed = dict(body, verify_local_count=size["local_count_key"])
        with self.assertRaises(ctx.ApiError) as denied:
            ctx.api.call("llm.chat", keyed, caller=None)
        self.assertEqual(denied.exception.code, "bad_payload")
        with ctx.resident_counts():
            checked = ctx.api.call("llm.input_size", keyed, caller=None)
            self.assertEqual((checked["exact"], checked["input_tokens"]), (True, limit // 2))
            self.assertEqual(checked, ctx.api.call("llm.input_size", body, caller=None))
            for edit in (dict(verify_local_count="stale"), dict(messages=[dict(role="user", content="Edit.")]),
                         dict(tools=[]), dict(llm_profile="pc"), dict(api_key="fixture")):
                self.assertFalse(ctx.api.call("llm.input_size", dict(keyed, **edit), caller=None)["exact"])
            with mock.patch.dict(ctx.cfg, pc_route="relay"):
                self.assertFalse(ctx.api.call("llm.input_size", keyed, caller=None)["exact"])
        self.assertFalse(ctx.api.call("llm.input_size", body, caller=None)["exact"])
        self.assertEqual(len(probes), 1)
        self.assertFalse(streams)
        result = ctx.demand_engine.bind_internal().run_callable("todo-infer", body)
        self.assertTrue(result["ok"], result.get("failed"))
        self.assertEqual(result["result"]["content"], "Reply")
        wire, = streams
        archived = result["result"]["wire"]["request"]
        self.assertEqual(json.loads(archived), wire)
        self.assertEqual(wire["tools"], tools)
        self.assertEqual((wire["options"]["num_ctx"], wire["options"]["num_predict"]),
                         (pc["context_length"], limit - checked["input_tokens"]))
        for private in ("verify_local_count", "local_count_key", size["local_count_key"]):
            self.assertNotIn(private, archived)
        prompt = llm.native_prompt(wire, pc["tool_delimiters"], ctx.codec)
        target = f"http://127.0.0.1:{ctx.cfg['llm']['decoder_port']}/tokenize"
        self.assertEqual(probes, [(target, dict(content=prompt, add_special=True, parse_special=True))] * 2)

    def test_full_window_reports_exact_counts_and_fallback_estimates(self):
        from string import Template
        from ai_new.modules.agent_test.private._prompt_fixture import load

        ctx, root, limit, tools = self._registered_window()
        messages = load(root / "agent_common/llm/messages.yaml")
        self.assertNotEqual(messages["context_exact"], messages["context_estimated"])
        body = dict(llm_profile="small", tools=tools, messages=[dict(role="user", content="界" * limit)])
        probes, streams = [], []

        async def tokenize(ctx, request):
            probes.append(request["url"])
            return dict(ok=True, status=200, text=json.dumps(dict(tokens=tokens)))

        async def stream(ctx, request):
            streams.append(request)
            raise AssertionError("A full window must block generation.")

        ctx.api.substitute("net.request", tokenize)
        ctx.api.substitute("net.request_stream", stream)
        engine = ctx.demand_engine.bind_internal()
        size = ctx.api.call("llm.input_size", body, caller=None)
        self.assertGreater(size["input_tokens"], limit)
        for tokens, basis, used in (([1] * limit, "context_exact", limit),
                                    ([False], "context_estimated", size["input_tokens"])):
            with self.subTest(basis=basis):
                result = engine.run_callable("todo-infer", body)
                self.assertFalse(result["ok"])
                expected = Template(messages["context_exceeded"]).substitute(
                    basis=messages[basis], used=used, limit=limit)
                failure = result["failed"]
                self.assertEqual((failure["code"], failure["error"]), ("context_length_exceeded", expected))
        self.assertEqual(probes, [f"http://127.0.0.1:{ctx.cfg['llm']['decoder_port']}/tokenize"] * 2)
        self.assertFalse(streams)

    def test_only_matching_local_native_prompts_can_verify_a_logical_window(self):
        ctx = managed_context("local")
        cfg = ctx.cfg["llm"]
        pc = cfg["profiles"]["pc"]
        limit = pc["context_length"] // 2
        cfg["profiles"]["small"] = dict(pc, context_length=limit)
        body = dict(llm_profile="small", messages=[dict(role="user", content="界" * limit)], output_tokens=limit // 2)
        ctx.routes["net"] = mock.Mock(return_value=dict(ok=True, status=200,
                                                       text=json.dumps(dict(tokens=[1] * (limit // 2)))))
        size = asyncio.run(llm._input_size(ctx, body))
        self.assertGreater(size["input_tokens"], limit)
        key = size["local_count_key"]
        for changed in (dict(messages=[dict(role="user", content="Edited")]), dict(llm_profile="pc"),
                        dict(model="external"), dict(base_url="https://provider.invalid"), dict(api_key="fixture")):
            probe = asyncio.run(llm._input_size(ctx, {**body, **changed, "verify_local_count": key}))
            self.assertFalse(probe["exact"])
        for route in ("relay", "local"):
            other = managed_context(route)
            other.routes["net"] = ctx.routes["net"]
            if route == "local":
                other.cfg["llm"]["profiles"]["pc"]["base_url"] = "https://provider.invalid"
            probe = asyncio.run(llm._input_size(other, dict(body, llm_profile="pc", verify_local_count=key)))
            self.assertNotIn("local_count_key", probe)
        ctx.routes["net"].assert_not_called()
        call = asyncio.run(llm._prepare_call(ctx, body))
        self.assertTrue(call["ok"])
        self.assertEqual(call["payload"]["options"]["num_predict"], body["output_tokens"])
        ctx.routes["net"].assert_called_once()
        self.assertEqual(ctx.routes["net"].call_args.args[0]["url"], f"http://127.0.0.1:{cfg['decoder_port']}/tokenize")

    def test_pc_defaults_submit_native_tools_with_thinking_on_local_and_relay_routes(self):
        for route, profile in (("local", "default"), ("local", "pc"), ("relay", "pc")):
            with self.subTest(route=route, profile=profile):
                ctx = managed_context(route)
                provider = ctx.cfg["llm"]
                self.assertFalse({"native_tool_endpoints", "schema_first", "schema_retry"}.intersection(provider))
                self.assertFalse({"schema_first", "schema_retry"}.intersection(provider["profiles"]["pc"]))
                params = dict(type="object", properties={"input": dict(type="string")}, required=["input"])
                tools = [dict(type="function", function=dict(name="done", parameters=params))]
                payload = dict(llm_profile=profile, tools=tools, messages=[dict(role="user", content="Read.")])
                encoded = llm._encode_call(ctx, payload, True)
                base = provider["profiles"]["pc"]["base_url"].removesuffix("/v1")
                if route == "local":
                    base = f"http://127.0.0.1:{provider['native_port']}"
                self.assertEqual(encoded["url"], base + "/api/chat")
                self.assertIs(encoded["payload"]["think"], True)
                self.assertEqual(encoded["payload"]["tools"], tools)
                bound = encoded["payload"]["native"]
                self.assertTrue(bound["grammar_lazy"])
                for key in ("done", "input"):
                    self.assertIn(json.dumps(json.dumps(key)), bound["grammar"])
                self.assertEqual(bound["grammar_triggers"][0]["value"],
                                 provider["profiles"]["pc"]["tool_delimiters"]["start"])
                self.assertFalse({"format", "response_format", "tool_choice"}.intersection(encoded["payload"]))

    def _resident_stream(self):
        import yaml
        from ai_new.modules.agent_test.private.test_net_client import Reader, Writer
        from ai_new.modules.agent_common.net.private import _client as transport
        from scripts import native_chat

        ctx, root, _, tools = self._registered_window()
        platform = yaml.safe_load((root / "agent_common/demand_engine/demands/platform-contract.yaml").read_bytes())
        end_id = platform["settings"]["pc"]["decoder"]["thinking_end_token"]
        demand = ctx.demand_engine.bind_internal()
        request = dict(llm_profile="pc", messages=[dict(role="user", content="Check.")], tools=tools)
        opening, closing = llm.thinking_markers()
        markers = ctx.cfg["llm"]["profiles"]["pc"]["tool_delimiters"]
        begin, end = markers["start"], markers["end"]

        def generate(pieces, *, finish="eos", merged=False, **options):
            reader = Reader([b"HTTP/1.1 200 OK\r\n", b"\r\n"])
            writer = Writer()

            async def drain():
                wire = json.loads(writer.data.partition(b"\r\n\r\n")[2])
                body = native_chat.completion(wire)
                kept = {s: i for i, s in enumerate(body["preserved_tokens"])}
                if closing in kept:
                    kept[closing] = end_id
                settings = dict(grammar=body["grammar"], grammar_lazy=True,
                                grammar_triggers=[dict(body["grammar_triggers"][0], type=0, token=kept[begin])],
                                preserved_tokens=list(kept.values()))
                rows = [dict(content=s, tokens=[kept[s]] if s in kept and not tokens else tokens, stop=False)
                        for s, tokens in pieces]
                if merged:
                    predicted = 0
                    for item in rows:
                        predicted += len(item["tokens"])
                        item.update(tokens=item["tokens"][-1:], tokens_predicted=predicted)
                rows.append(dict(content="", tokens=[], stop=True, stop_type=finish, generation_settings=settings,
                                 tokens_predicted=sum(len(row["tokens"]) for row in rows), tokens_evaluated=30))
                reader.lines.extend((json.dumps(e) + "\n").encode() for e in native_chat.stream(body, rows))

            writer.drain = drain
            with mock.patch.object(transport, "_open", return_value=(reader, writer)) as opened:
                outcome = demand.run_callable("todo-infer", dict(request, **options))
            self.assertTrue(outcome["ok"], outcome.get("failed"))
            opened.assert_awaited_once()
            self.assertTrue(writer.closed)
            result = outcome["result"]
            self.assertEqual(bool(reader.lines), result["finish"] == "intercepted")
            return result

        return ctx, root, generate, (opening, []), (closing, []), begin, end

    def test_native_stream_routes_an_implicit_thought_before_visible_callbacks(self):
        import yaml
        from hive_policy import load_policy
        from scripts import native_chat

        ctx, root, generate, head, tail, begin, end = self._resident_stream()
        closing = tail[0]
        seen = []
        prefix = [("\ufffd", [7]), ("private", [8])]
        answer = [("\n\n", [9]), ("answer", [10])]
        recovered = generate([*prefix, tail, *answer], stop_when=seen.append)
        self.assertEqual(seen, [part for part, _ in answer])
        self.assertEqual(recovered["content"], "\n\nanswer")
        raw = list(map(json.loads, recovered["wire"]["response"].splitlines()))
        self.assertEqual([item["decoder_event"]["content"] for item in raw],
                         [part for part, _ in [*prefix, tail, *answer]] + [""])
        self.assertEqual([item["message"].get("thinking") for item in raw[:2]], ["\ufffd", "private"])
        self.assertEqual(recovered["usage"]["completion_tokens"], 5)
        call = [(begin, []), ('{"name":"done","arguments":{}}', [11]), (end, [])]
        invoked = generate([*prefix, tail, *call])
        self.assertEqual(invoked["content"], "")
        self.assertEqual(invoked["reasoning_blocks"], [dict(type="thinking", thinking="\ufffdprivate")])
        self.assertNotIn("reasoning_blocks", recovered)
        self.assertEqual(invoked["tool_calls"][0]["function"]["name"], "done")
        for pieces in [answer, [*answer, (closing[:1], [11]), (closing[1:], [12])],
                       [("quote " + closing, [12])], [*answer, (closing, [12])]]:
            self.assertEqual(generate(pieces)["content"], "".join(part for part, _ in pieces))
        self.assertEqual(generate([head, tail, *answer, tail])["content"], "\n\nanswer" + closing)
        decoder = raw[0]["decoder_request"]
        opened = dict(content=head[0], tokens=[0])
        thinking = dict(content="private", tokens=[8])
        with self.subTest("A normal thinking stream emits each packet without waiting for closure"):
            source = iter([opened, thinking])
            stream = native_chat.stream(decoder, source)
            self.assertEqual(next(stream)["decoder_event"], opened)
            self.assertEqual(next(source), thinking)
        for failure in [[], [dict(error="upstream failed")]]:
            packets = list(native_chat.stream(decoder, [thinking, *failure]))
            self.assertEqual(packets[0]["decoder_event"], thinking)
            self.assertEqual(packets[0]["message"]["content"], "")
            self.assertTrue(packets[-1]["error"])
        platform = root / "agent_common/demand_engine/demands/platform-contract.yaml"
        config = yaml.safe_load(platform.read_bytes())
        config["settings"]["pc"]["decoder"]["thinking_end_token"] = 12
        platform.write_text(yaml.safe_dump(config), encoding="utf8")
        with mock.patch.object(native_chat, "policy", load_policy(platform.parent, {})):
            self.assertEqual(generate([*prefix, (closing, [12]), *answer])["content"], "\n\nanswer")
        model = ctx.cfg["llm"]["profiles"]["pc"]["model"]
        with mock.patch.dict(ctx.cfg["llm"]["ollama_reasoning_effort"], {model: False}):
            self.assertEqual(generate([*answer, tail])["content"], "\n\nanswer" + closing)

    def test_native_stream_interrupts_only_exact_contiguous_reasoning(self):
        from hive_policy import load_policy

        ctx, root, generate, head, tail, begin, end = self._resident_stream()
        unit = [("part", [7]), ("other", [8])]
        loop = [head, *unit * 6, tail, ("answer", [9])]
        self.assertEqual(generate(loop)["content"], "answer")
        configured = load_policy(root / "agent_common/demand_engine/demands",
                                 {"policy.context.repeated_generation_tokens": 6, "policy.context.repetition_count": 4})
        with mock.patch.object(llm, "policy", configured):
            cut = generate(loop)
            self.assertEqual((cut["finish"], cut["content"], cut.get("tool_calls")), ("intercepted", "", None))
            info = cut["interruption"]
            self.assertEqual(info, dict(kind="reasoning_repetition", copies=4, period_tokens=2, generated_tokens=9,
                                       digest=ctx.codec.digest(json.dumps([0] + [7, 8] * 4, separators=(",", ":")))["hex"]))
            self.assertEqual(cut["usage"], dict(completion_tokens=9))
            wire = cut["wire"]
            self.assertEqual(wire["inference"]["generated_tokens"], 9)
            self.assertIn("total_to_end", wire["timing_ms"])
            raw = list(map(json.loads, wire["response"].splitlines()))
            self.assertEqual(len(raw), 9)
            self.assertFalse(raw[-1]["done"])
            self.assertEqual(raw[-1]["message"]["thinking"], "other")
            self.assertEqual(generate([head, ("prefix", [6]), *unit * 6])["interruption"]["period_tokens"], 2)
            # Only the exact token sequence matters, not the provider's chunk boundaries.
            joined = generate([head, ("partother", [7, 8])] + unit * 5)
            self.assertEqual(joined["interruption"]["digest"], info["digest"])
            for gap in [[("gap", [])], [tail, head], [("different", [10])]]:
                result = generate([head, *unit * 3, *gap, *unit * 3, tail, ("reply", [9])])
                self.assertEqual(result["content"], "reply")
            long = generate([head, *[("part", [n]) for n in range(40)], tail, *unit * 6])
            self.assertEqual(long["content"], "partother" * 6)
            limited = generate([head, *unit], finish="limit")
            self.assertEqual(limited["finish"], "length")
            self.assertNotEqual(limited["generation_digest"], info["digest"])
            self.assertNotIn("generation_digest", generate([head, ("gap", []), *unit], finish="limit"))
            self.assertNotIn("digest", generate([head, ("gap", []), *unit * 5])["interruption"])
            self.assertEqual(generate([head, *unit, tail, ("visible", [9])],
                                      stop_when=lambda text: text)["interruption"], "visible")

    def test_native_tool_repetition_rejects_batch_without_crossing_call_boundaries(self):
        from hive_policy import load_policy

        ctx, root, generate, head, tail, begin, end = self._resident_stream()
        call = [(begin, []), ('{"name":"done","arguments":{}}', [6]), (end, [])]
        prefix = [(begin, []), ('{"name":"means","arguments":{"query":"', [7])]
        suffix = [('"}}', [8]), (end, [])]
        period = [("part", [9]), ("word", [10])]
        repeated = [*call, *prefix, *period * 9, *suffix]
        self.assertEqual(len(generate(repeated)["tool_calls"]), 2)
        settings = load_policy(root / "agent_common/demand_engine/demands",
                               {"policy.context.repeated_generation_tokens": 8})
        with mock.patch.object(llm, "policy", settings):
            for think in (True, False):
                model = ctx.cfg["llm"]["profiles"]["pc"]["model"]
                with mock.patch.dict(ctx.cfg["llm"]["ollama_reasoning_effort"], {model: think}):
                    cut = generate(repeated)
                    self.assertEqual(cut["finish"], "intercepted")
                    self.assertFalse(cut.get("tool_calls") or cut["content"])
                    self.assertEqual(cut["interruption"]["kind"], "tool_repetition")
                    self.assertEqual(cut["interruption"]["period_tokens"], 2)
                    self.assertEqual(len(generate(call * 6)["tool_calls"]), 6)
            joint = [("joint", [1, 2]), ("other", [3, 4])]
            cut = generate([*prefix, *joint * 5, *suffix], merged=True)
            self.assertEqual(cut["interruption"]["period_tokens"], 4)
            self.assertEqual(cut["usage"]["completion_tokens"], 14)
            different = [(str(n), [n, 2]) for n in range(12)]
            self.assertTrue(generate([*prefix, *different, *suffix], merged=True)["tool_calls"])
            self.assertTrue(generate([*prefix, *period * 3, ("gap", []), *period * 3, *suffix])["tool_calls"])
            self.assertEqual(generate([head, tail, *period * 5])["content"], "partword" * 5)

    def test_native_chat_waits_before_transport_and_releases_cancelled_waiters(self):
        import yaml
        from ai_new.modules.agent_test.private._prompt_fixture import decoder_evidence
        from hive_policy import load_policy

        ctx, root, _, tools = self._registered_window()
        platform = root / "agent_common/demand_engine/demands/platform-contract.yaml"
        config = yaml.safe_load(platform.read_bytes())
        config["settings"]["pc"]["resident"]["parallel"] = 1
        platform.write_text(yaml.safe_dump(config), encoding="utf8")
        limits = load_policy(platform.parent, {})
        sent = []

        async def exercise():
            listening, release = asyncio.Event(), asyncio.Event()

            async def stream(ctx, request):
                wire = json.loads(request["body"])
                tag = wire["messages"][-1]["content"]
                sent.append(tag)
                if tag == "first":
                    listening.set()
                    await release.wait()
                events = [dict(message=dict(content="Reply"), done=True, done_reason="stop")]
                decoder_evidence(wire, events)
                return dict(ok=True, status=200, items=events, raw=json.dumps(events),
                            timing_ms={"prior_attempts": 0})

            ctx.api.substitute("net.request_stream", stream)

            def call(tag):
                return asyncio.create_task(ctx.api.acall("llm.chat", dict(
                    llm_profile="pc", tools=tools, cancel=dict(id=tag, since=0),
                    messages=[dict(role="user", content=tag)]), caller=None))

            first = call("first")
            await listening.wait()
            interrupted, next_call, cancelled, last = map(call, ("interrupted", "next", "cancelled", "last"))
            await asyncio.sleep(0)
            self.assertEqual(sent, ["first"], "Queued native calls started transport before admission")
            interrupted.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await interrupted
            ctx.runtime.signal_stop("cancelled")
            release.set()
            answers = await asyncio.gather(first, next_call, cancelled, last)
            self.assertEqual(sent, ["first", "next", "last"])
            self.assertEqual(answers[2]["code"], "cancelled")
            for answer in (answers[0], answers[1], answers[3]):
                self.assertEqual(answer["content"], "Reply")
                timings = answer["wire"]["timing_ms"]
                self.assertEqual(timings["prior_attempts"], 0)
                self.assertGreaterEqual(timings["queue_ms"], 0)

        with mock.patch.object(llm, "policy", limits):
            asyncio.run(asyncio.wait_for(exercise(), timeout=limits.defaults.runtime.future_timeout))

    def test_native_thinking_sampling_follows_the_demand_only_for_main_decisions(self):
        import tempfile
        import yaml
        from hive_policy import load_policy
        from scripts import native_chat

        ctx, selector = self.selection_fixture("local")
        llm.setup(ctx)
        handler = next(call.args[1] for call in ctx.api.register.call_args_list if call.args[0] == "llm.chat")
        params = dict(type="object", properties=dict(text=dict(type="string")), required=["text"])
        main = dict(llm_profile="pc", messages=[dict(role="user", content="Read.")],
                    tools=[dict(type="function", function=dict(name="done", parameters=params))])

        requests = []

        def transport(request):
            requests.append(json.loads(request["body"]))
            body = native_chat.completion(requests[-1])
            observed = dict(preserved_tokens=list(range(len(body["preserved_tokens"]))))
            if "grammar" in body:
                observed.update(grammar=body["grammar"], grammar_lazy=body["grammar_lazy"])
                observed["grammar_triggers"] = [dict(body["grammar_triggers"][0], type=0, token=1)]
            chunks = [dict(content="{}", stop=True, stop_type="eos", generation_settings=observed)]
            items = list(native_chat.stream(body, chunks))
            return dict(ok=True, status=200, items=items, raw="\n".join(map(json.dumps, items)))

        ctx.routes["net"] = transport

        def submitted(payload):
            result = asyncio.run(handler(ctx, payload))
            self.assertTrue(result["ok"], result.get("error"))
            return json.loads(result["wire"]["response"].splitlines()[0])["decoder_request"]

        demands = Path(__file__).resolve().parents[2] / "agent_common/demand_engine/data/demands"
        platform = yaml.safe_load((demands / "platform-contract.yaml").read_bytes())
        decoder = platform["settings"]["pc"]["decoder"]
        sampling = decoder["thinking"]
        baseline = submitted(main)
        recorded = requests[0]
        self.assertNotIn("temperature", recorded["options"])
        self.assertEqual({k: recorded["native"][k] for k in sampling}, sampling)
        self.assertEqual(recorded["native"]["repeat_penalty"], decoder["repeat_penalty"])
        self.assertEqual(submitted(dict(main, replay_request=recorded)), baseline)
        self.assertEqual({k: baseline[k] for k in sampling}, sampling)
        self.assertEqual(baseline["repeat_penalty"], decoder["repeat_penalty"])
        self.assertEqual(submitted(dict(main, temperature=0)), dict(baseline, temperature=0))
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "ticket-fork.yaml").write_bytes((demands / "ticket-fork.yaml").read_bytes())

            def reload_policy():
                (root / "platform-contract.yaml").write_text(yaml.safe_dump(platform), encoding="utf8")
                return load_policy(root, {})

            sampling.update(temperature=0.47, top_p=0.81, top_k=31, min_p=0.09)
            decoder["repeat_penalty"] += 0.1
            updated = reload_policy()
            with mock.patch.object(native_chat, "policy", updated):
                with self.assertRaisesRegex(ValueError, "sampling"):
                    native_chat.completion(recorded)
            with mock.patch.object(native_chat, "policy", updated), mock.patch.object(llm, "policy", updated):
                with mock.patch.dict(ctx.routes, net=mock.Mock()) as routes:
                    with self.assertRaisesRegex(ApiError, "differ"):
                        submitted(dict(main, replay_request=recorded))
                    routes["net"].assert_not_called()
                self.assertEqual(submitted(main), dict(baseline, repeat_penalty=decoder["repeat_penalty"], **sampling))
                model = ctx.cfg["llm"]["profiles"]["pc"]["model"]
                with mock.patch.dict(ctx.cfg["llm"]["ollama_reasoning_effort"], {model: False}):
                    ordinary = submitted(main)
                for body in (ordinary, submitted(dict(selector, local_think=False)),
                             submitted(dict(selector, local_think=True))):
                    for key in ("temperature", "top_k", "repeat_penalty"):
                        self.assertEqual(body[key], decoder[key])
                    self.assertFalse({"top_p", "min_p"}.intersection(body))
            for key, value in (("temperature", 0), ("top_p", 1.1), ("top_k", 1.5), ("min_p", -1),
                               ("min_p", True), ("min_p", 2)):
                with mock.patch.dict(sampling, {key: value}), self.assertRaisesRegex(ValueError, key):
                    reload_policy()
            del sampling["min_p"]
            with self.assertRaisesRegex(ValueError, "min_p"):
                reload_policy()

    def test_native_template_matches_window_and_receipt_channels(self):
        from string import Template
        from scripts import native_chat
        import yaml

        catalog = yaml.safe_load((Path(__file__).resolve().parents[2] /
                                  "agent_common/llm/data/messages.yaml").read_bytes())
        ctx = managed_context("local")
        config = ctx.cfg["llm"]["profiles"]["pc"]
        markers = config["tool_delimiters"]
        vocab = mock.Mock()
        vocab.encode_ordinary.side_effect = list
        ctx.oss_encoding = lambda: vocab
        ctx.routes["net"] = mock.Mock(side_effect=AssertionError("Sizing must not call the model."))
        system = dict(role="system", content="Fixture $text")
        task = dict(role="user", content="Current assignment")
        receipt = dict(role="tool", content="Evidence $body", tool_call_id="first")
        same = dict(role="tool", content="Second", tool_call_id="second")
        fn = dict(name="sample", arguments=dict(path="d"))
        action = dict(role="assistant", content="Preface", tool_calls=[
            dict(function=fn), dict(function=dict(fn, arguments=json.dumps(fn["arguments"])))])
        def section(key, /, **values):
            return Template(catalog[key]).substitute(values)

        def turn(role, content):
            return section("qwen_message", role=role, body=content)

        def request(messages, **fields):
            value = dict(llm_profile="pc", messages=messages, **fields)
            encoded = llm._encode_call(ctx, value, True)["payload"]
            body = native_chat.completion(encoded)
            used = asyncio.run(llm._input_size(ctx, value))
            self.assertFalse(used["exact"])
            self.assertEqual(used["input_tokens"], len(body["prompt"]))
            self.assertEqual(vocab.encode_ordinary.call_args, mock.call(body["prompt"]))
            return body

        prefix = turn("system", system["content"]) + turn("user", task["content"])
        suffix = catalog["qwen_generate"]
        record = turn("user", "\n".join(section("qwen_receipt", body=row["content"])
                                        for row in (receipt, same)))
        call = section("qwen_call", start=markers["start"], end=markers["end"],
                       body=json.dumps(fn, separators=(",", ":")))
        prior = turn("assistant", "\n".join([action["content"], call, call]))
        for rows, expected in (([], ""), ([action], prior)):
            body = request([system, task, *rows, receipt, same])
            self.assertEqual(body["prompt"], prefix + expected + record + suffix)
        from hive_policy import bind_messages
        props = dict(extra=dict(type="array", minItems=1, items=dict(type=["number", "boolean"])),
                     mode=dict(type="string", enum=["open", "run"], description="Use $key here."),
                     slot=dict(type="integer", minimum=1, enum=[True, 0, 1, 3]),
                     text=dict(type="string", minLength=1, pattern=r"\S"))
        forms = [
            dict(properties=dict(mode=dict(enum=["open"]), slot={}), required=["slot"], additionalProperties=False),
            dict(properties=dict(extra={}, mode=dict(enum=["run"]), text={}),
                 required=["text"], additionalProperties=False)]
        schema = dict(type="object", properties=props, required=["mode"], anyOf=forms, additionalProperties=False)
        tools = [dict(type="function", function=dict(name="example", parameters=schema, description="A $detail."))]
        snapshot = json.dumps(tools)
        for changed in (False, True):
            if changed:
                catalog.update(qwen_tools="BOUNDARY " + catalog["qwen_tools"],
                               qwen_thinking_history="HISTORY " + catalog["qwen_thinking_history"],
                               qwen_tail_tools="TAIL " + catalog["qwen_tail_tools"],
                               qwen_parameter="PARAM $key $detail", qwen_argument="ARG $field $detail",
                               qwen_array="LIST($item)",
                               qwen_nonblank="FILLED", qwen_boolean="FLAG", qwen_nonempty="SOME $kind")
            with bind_messages(mock.Mock(message_catalog=lambda _: catalog)):
                rendered = request([system, task, action, receipt], tools=tools)
            self.assertIs(rendered["cache_prompt"], native_chat.policy.pc.decoder.cache_prompt)
            array = section("qwen_array", item="number|" + section("qwen_boolean"))
            array = section("qwen_nonempty", kind=array)
            nonblank = section("qwen_nonblank")
            notes = section("qwen_parameter", key="mode", detail=props["mode"]["description"])
            definitions = (f'example\n(mode:"open",slot:1|3)\n(mode:"run",text:{nonblank},'
                           f'extra?:{array})\nA $detail.\n{notes}')
            example = section("qwen_call", start=markers["start"], end=markers["end"], body=catalog["qwen_example"])
            menu = section("qwen_tools", definitions=definitions, example=example)
            current = turn("system", menu + "\n\n" + system["content"]) + turn("user", task["content"])
            evidence = turn("user", section("qwen_receipt", body=receipt["content"]))
            self.assertEqual(rendered["prompt"], current + prior + evidence + suffix)
            history = [dict(type="thinking", thinking="\nprivate $body\n")]
            for visible in ("\n\n", "\n\nPreface", ""):
                prior_call = dict(action, content=visible, reasoning_blocks=history)
                with bind_messages(mock.Mock(message_catalog=lambda _: catalog)):
                    continued = request([system, task, prior_call, receipt, same], tools=tools)
                public = "\n".join(filter(None, [visible.lstrip("\n"), call, call]))
                joined = section("qwen_thinking_history", opening=catalog["qwen_think_start"],
                                 closing=catalog["qwen_think_end"], thought="private $body", body=public)
                self.assertEqual(continued["prompt"], current + turn("assistant", joined) + record + suffix)
                self.assertEqual(continued["grammar"], rendered["grammar"])
                self.assertIn(catalog["qwen_think_end"] + "\n\n" + public, continued["prompt"])
            with mock.patch.dict(ctx.cfg["llm"]["ollama_reasoning_effort"], {config["model"]: False}):
                no_think = request([system, task, prior_call, receipt, same], tools=tools)
                self.assertNotIn("private", no_think["prompt"])
            stable = system["content"]
            for extra in ("\nCurrent state", "\nChanged state"):
                mapped = dict(system, content=stable + extra)
                with bind_messages(mock.Mock(message_catalog=lambda _: catalog)):
                    fitted = request([mapped, task, action, receipt, same], tools=tools,
                                     native_prefix_chars=len(stable))
                leading = turn("system", stable + "\n\n" + menu + extra)
                self.assertEqual(fitted["prompt"], leading + turn("user", task["content"]) + prior + record + suffix)
                self.assertEqual(fitted["grammar"], rendered["grammar"])
                with bind_messages(mock.Mock(message_catalog=lambda _: catalog)):
                    split = request([mapped, task, action, receipt, same], tools=tools,
                                    native_prefix_chars=len(stable), native_tail_state=True)
                entry = turn("system", stable + "\n\n" + menu) + turn("user", task["content"])
                self.assertEqual(split["prompt"], entry + prior + record + turn("system", extra) + suffix)
                self.assertEqual(split["grammar"], fitted["grammar"])
            self.assertEqual(json.dumps(tools), snapshot)
            if not changed:
                grammar = rendered["grammar"]
            self.assertEqual(rendered["grammar"], grammar)
            one = dict(type="function", function=dict(name="single", parameters=dict(
                type="object", properties={"mode": props["mode"], "text": props["text"]}, required=["mode"])))
            with bind_messages(mock.Mock(message_catalog=lambda _: catalog)):
                mixed = request([system, task], tools=[one, *tools])
            field = section("qwen_argument", field='mode:"open"|"run"', detail=props["mode"]["description"])
            self.assertIn(f'single(\n {field}\n text?:{nonblank}\n)', mixed["prompt"],
                          "Show each parameter description beside its field in a single form")
            self.assertIn(definitions, mixed["prompt"],
                          "A second tool must explain its own arguments even when another tool shares them")
            self.assertEqual(mixed["prompt"].count(props["mode"]["description"]), 2)
            with bind_messages(mock.Mock(message_catalog=lambda _: catalog)):
                loaded = request([system, task, action, receipt], tools=[one, *tools], native_tail_tools=["example"])
            appendix = section("qwen_tail_tools", definitions=definitions)
            self.assertEqual(loaded["grammar"], mixed["grammar"])
            self.assertTrue(loaded["prompt"].endswith(prior + evidence + turn("system", appendix) + suffix))
            self.assertEqual(loaded["prompt"].count(props["mode"]["description"]), 2)
            self.assertEqual(loaded["prompt"].count("example\n(mode:"), 1)
            self.assertLess(loaded["prompt"].index("single("), loaded["prompt"].index(task["content"]))
            other_mode = dict(props["mode"], description="A different use for mode.")
            other = dict(type="function", function=dict(name="other", parameters=dict(
                type="object", properties={"mode": other_mode}, required=["mode"])))
            with bind_messages(mock.Mock(message_catalog=lambda _: catalog)):
                different = request([system, task], tools=[one, other])
            for mode in (props["mode"], other_mode):
                self.assertEqual(different["prompt"].count(mode["description"]), 1)
        incomplete = dict(catalog)
        del incomplete["qwen_argument"]
        with bind_messages(mock.Mock(message_catalog=lambda _: incomplete)):
            with self.assertRaisesRegex(KeyError, "qwen_argument"):
                request([system, task], tools=[one])
        for boundary in (False, -1, 0, len(stable), len(stable) + 1):
            invalid = dict(llm_profile="pc", messages=[system, task], tools=tools, native_prefix_chars=boundary)
            self.assertFalse(llm._encode_call(ctx, invalid, True)["ok"])
            self.assertFalse(asyncio.run(llm._input_size(ctx, invalid))["ok"])
        for tail in ("example", [], [None], ["unknown"], ["example", "example"], ["example", "single"]):
            invalid = dict(llm_profile="pc", messages=[system, task], tools=[one, *tools], native_tail_tools=tail)
            self.assertFalse(llm._encode_call(ctx, invalid, True)["ok"])
            self.assertFalse(asyncio.run(llm._input_size(ctx, invalid))["ok"])
        props["slot"]["enum"] = [7]
        moved = request([system, task], tools=tools)
        self.assertIn('example\n(mode:"open",slot:7)', moved["prompt"])
        self.assertNotIn("slot:1|3", moved["prompt"])
        self.assertNotEqual(moved["grammar"], grammar)
        with bind_messages(mock.Mock(message_catalog=lambda _: dict(catalog, qwen_signature_only="example.mode"))):
            compact = request([system, task], tools=tools)
        self.assertNotIn(props["mode"]["description"], compact["prompt"])
        self.assertIn('example\n(mode:"open",slot:7)', compact["prompt"])
        self.assertEqual(compact["grammar"], moved["grammar"])
        off = section("qwen_thinking_off", opening=catalog["qwen_think_start"], closing=catalog["qwen_think_end"])
        schema = self.selection_fixture("local")[1]["response_format"]
        selector = request([system, task], local_only=True, local_think=False, response_format=schema)
        self.assertEqual(selector["prompt"], prefix + suffix + off)
        self.assertEqual(selector["json_schema"], schema["json_schema"]["schema"])
        self.assertNotIn("grammar", selector)
        self.assertFalse(selector["preserved_tokens"])
        ctx.routes["net"].assert_not_called()

    def test_native_variants_share_only_identical_optional_fields_in_place(self):
        from string import Template
        from scripts import native_chat
        from hive_policy import bind_messages
        import yaml

        catalog = yaml.safe_load((Path(__file__).resolve().parents[2] /
                                  "agent_common/llm/data/messages.yaml").read_bytes())
        ctx = managed_context("local")
        props = dict(mode=dict(type="string"), start=dict(type="integer", minimum=0),
                     flag=dict(type=["integer", "boolean"]), code=dict(type="string", minLength=2, maxLength=4),
                     ids=dict(type="array", minItems=1, maxItems=3, items=dict(type="integer", enum=[1, 7])),
                     key=dict(type="string", pattern="^[a-z]+$"))
        forms = [dict(properties=dict(mode=dict(const="a"), start={}, flag=dict(enum=[True]),
                                      code={}, ids={}, key={}), required=["key"]),
                 dict(properties=dict(mode=dict(const="b"), key={}, start={}, flag=dict(enum=[1]), code={}, ids={}))]
        boolean = dict(properties=dict(forms[1]["properties"], flag=dict(enum=[True])))
        params = dict(type="object", properties=props, anyOf=[*forms, forms[0], boolean],
                      required=["mode"], additionalProperties=False)
        tools = [dict(type="function", function=dict(name="read", parameters=params))]
        payload = dict(llm_profile="pc", messages=[dict(role="user", content="Read")], tools=tools)
        snapshot = json.dumps(payload)
        def section(name, **fields):
            return Template(catalog["qwen_" + name]).substitute(fields)

        for changed in (False, True):
            if changed:
                catalog.update(qwen_integer="INT", qwen_string="STR", qwen_minimum="MIN$value",
                               qwen_min_length="LOW$value", qwen_max_length="HIGH$value",
                               qwen_pattern="MATCH$value", qwen_shared_mark="GROUP$index",
                               qwen_shared_fields="INSERT $mark HERE $fields")
            with bind_messages(mock.Mock(message_catalog=lambda _: catalog)):
                wire = llm._encode_call(ctx, payload, True)["payload"]
                body = native_chat.completion(wire)
            self.assertEqual(json.dumps(payload), snapshot)
            self.assertEqual(wire["tools"], tools)
            if not changed:
                original = wire
            self.assertEqual(wire, original)
            first, second = [section("shared_mark", index=n) for n in (1, 2)]
            key = section("string") + section("pattern", value=json.dumps(props["key"]["pattern"]))
            start = "start?:" + section("integer") + section("minimum", value=0)
            code = "code?:" + section("string") + section("min_length", value=2) + section("max_length", value=4)
            ids = "ids?:" + section("array", item="1|7") + section("min_length", value=1) + section("max_length", value=3)
            expected = (f'read\n(mode:"a",key:{key},{first},flag?:true,{second})\n'
                        f'(mode:"b",key?:{key},{first},flag?:1,{second})\n'
                        f'(mode:"b",key?:{key},{first},flag?:true,{second})')
            self.assertEqual(body["prompt"].count('mode:"a"'), 1, "Display duplicate forms once")
            for mark, fields in ((first, start), (second, code + "," + ids)):
                expected += "\n" + section("shared_fields", mark=mark, fields=fields)
                self.assertEqual(body["prompt"].count(fields), 1, "Shared optional fields must appear exactly once")
            self.assertIn(expected, body["prompt"])

    def test_resident_native_decoder_preserves_real_channels_and_requires_sampler_evidence(self):
        from scripts import native_chat
        from hive_policy import module_text
        ctx = managed_context("local")
        cfg = ctx.cfg["llm"]["profiles"]["pc"]
        markers = cfg["tool_delimiters"]
        begin, end = markers["start"], markers["end"]
        think = module_text("agent_common/llm", "qwen_think_start")
        closed = module_text("agent_common/llm", "qwen_think_end")
        args = dict(type="object", properties=dict(
            argv=dict(type="array", minItems=1, items=dict(type="string"))),
            required=["argv"], additionalProperties=False)
        tools = [dict(type="function", function=dict(name="exec", parameters=args))]
        text = 'exec(argv=[])'
        payload = dict(llm_profile="pc", messages=[dict(role="user", content=text)], tools=tools)
        rows = [dict(argv=["echo", "a, )b " + end + begin]), dict(argv=["whoami"])]
        first, second = ["\n" + json.dumps(dict(name="exec", arguments=row)) + "\n" for row in rows]
        token = 1987
        segments = [think, "private", closed, "preface", begin, first, end, "\n", begin, second, end]
        expected = dict(segments=segments, token=token, settings={}, stop="eos")

        def transport(request):
            wire = json.loads(request["body"])
            body = native_chat.completion(wire)
            sample = module_text("agent_common/llm", "qwen_call", start=begin, end=end,
                                 body=module_text("agent_common/llm", "qwen_example"))
            item = module_text("agent_common/llm", "qwen_array", item=module_text("agent_common/llm", "qwen_string"))
            item = module_text("agent_common/llm", "qwen_nonempty", kind=item)
            definitions = module_text("agent_common/llm", "qwen_tools", example=sample,
                                      definitions=f"exec(argv:{item})")
            self.assertEqual(wire["tools"], tools)
            self.assertIn(definitions, body["prompt"])
            self.assertIn(text, body["prompt"])
            self.assertNotIn(body["grammar"], body["prompt"])
            self.assertTrue(body["grammar_lazy"])
            self.assertFalse({"format", "json_schema"}.intersection(body))
            chunks = [dict(content=chunk, tokens=[expected["token"] if chunk == begin else 12], stop=False)
                      for chunk in expected["segments"]]
            observed = dict(grammar=wire["native"]["grammar"], grammar_lazy=True,
                            grammar_triggers=[dict(type=0, value=begin, token=token)],
                            preserved_tokens=list(range(token, token + len(body["preserved_tokens"]))))
            observed.update(expected["settings"])
            chunks.append(dict(content="", stop=True, tokens_evaluated=24, tokens_predicted=len(chunks),
                               generation_settings=observed, stop_type=expected["stop"],
                               timings=dict(predicted_ms=34, prompt_ms=9, prompt_n=18)))
            items = list(native_chat.stream(body, chunks))
            self.assertEqual([row["decoder_event"] for row in items], chunks)
            return dict(ok=True, status=200, items=items, raw="\n".join(map(json.dumps, items)))

        ctx.routes["net"] = transport
        llm.setup(ctx)
        handler = next(call.args[1] for call in ctx.api.register.call_args_list if call.args[0] == "llm.chat")
        def submit():
            return asyncio.run(handler(ctx, payload))

        result = submit()
        self.assertEqual(result["content"], "preface")
        self.assertEqual(result["reasoning_blocks"], [dict(type="thinking", thinking="private")])
        with mock.patch.dict(expected, segments=[think, "\npri", "vate\n", closed, "\n\n", begin, first, end]):
            batch = submit()
            self.assertEqual(batch["content"], "\n\n")
            self.assertEqual(batch["reasoning_blocks"], [dict(type="thinking", thinking="\nprivate\n")])
            assistant = dict(role="assistant", content=batch["content"], tool_calls=batch["tool_calls"],
                             reasoning_blocks=batch["reasoning_blocks"])
            followup = [*payload["messages"], assistant, dict(role="tool", content="returned", tool_name="exec")]
            with mock.patch.dict(payload, messages=followup):
                resumed = submit()
                wire = json.loads(resumed["wire"]["request"])
                self.assertEqual(wire["messages"][1], assistant)
                rendered = json.loads(resumed["wire"]["response"].splitlines()[0])["decoder_request"]["prompt"]
                self.assertIn(think + "\nprivate\n" + closed + "\n\n" + begin, rendered)
                self.assertEqual(rendered.count("private"), 1)
                with mock.patch.dict(ctx.cfg["llm"]["ollama_reasoning_effort"], {cfg["model"]: False}):
                    self.assertNotIn("reasoning_blocks", llm._encode_call(ctx, payload, True)["payload"]["messages"][1])
        with mock.patch.dict(expected, segments=[think, "private", closed, "preface"]):
            self.assertNotIn("reasoning_blocks", submit())
        self.assertEqual([fn["function"]["arguments"] for fn in result["tool_calls"]], rows)
        self.assertEqual(result["usage"]["cache_hit_tokens"], 6)
        for cached, used, visible in ((0, 24, 0), (7, None, 7), (3, 18, None)):
            metrics = native_chat._timings(dict(tokens_evaluated=24, tokens_cached=97,
                                         timings=dict(cache_n=cached, prompt_n=used)))
            self.assertEqual(metrics.get("prompt_eval_cached_count"), visible)
        with mock.patch.dict(expected, segments=[think, begin, first, end]):
            rejected = submit()
            self.assertNotIn("reasoning_blocks", rejected)
            self.assertIn(module_text("agent_common/llm", "native_thought"), rejected["error"])
            self.assertFalse(rejected.get("tool_calls"))
            with mock.patch.dict(expected, stop="limit"):
                self.assertEqual(submit()["finish"], "length")
        stored = [json.loads(line) for line in result["wire"]["response"].splitlines()]
        self.assertEqual(stored[1]["message"]["thinking"], "private")
        for stale in (None, dict(stored[0]["decoder_request"], prompt="Different resident template")):
            altered = json.loads(json.dumps(stored))
            altered[0]["decoder_request"] = stale
            raw = "\n".join(map(json.dumps, altered))
            with mock.patch.dict(ctx.routes, net=lambda _: dict(ok=True, items=altered, raw=raw)):
                failed = submit()
            self.assertFalse(failed["ok"], "A matching sampler cannot authorize a mismatched rendered prompt")
            self.assertFalse(failed.get("tool_calls"))
            self.assertEqual(failed["code"], "native_prompt_mismatch")
            self.assertEqual(failed["error"], module_text("agent_common/llm", "native_prompt_mismatch"))
            self.assertEqual(failed["wire"]["response"], raw)
            self.assertEqual(failed["usage"], result["usage"])
        emitted = next(item for item in stored if "tool_start_token" in item)
        self.assertEqual(emitted["tool_start_token"], token)
        for override in (None, token + 1):
            altered = json.loads(json.dumps(stored))
            trigger = next(item for item in altered if "tool_start_token" in item)
            if override is None:
                del trigger["tool_start_token"]
            else:
                trigger["tool_start_token"] = override
            with mock.patch.dict(ctx.routes, net=lambda _: dict(ok=True, items=altered)):
                self.assertEqual(submit()["code"], "unverified_sampler")
        detail = 'error parsing tool call: unexpected "value"'
        events = list(native_chat.stream(stored[0]["decoder_request"], [dict(error=detail)]))
        self.assertEqual(events[0]["error"], detail)
        with mock.patch.dict(ctx.routes, net=lambda _: dict(ok=True, items=events)):
            rejected = submit()
            self.assertEqual(rejected["code"], "ollama_tool_parse")
            self.assertIn(detail, rejected["error"])
            self.assertTrue(rejected["parser_digest"])
        self.assertEqual(stored[0]["decoder_request"]["grammar"],
                         json.loads(result["wire"]["request"])["native"]["grammar"])
        for changed in (dict(settings=dict(grammar_lazy=False)), dict(settings=dict(grammar="")),
                        dict(settings=dict(grammar_triggers=[])), dict(token=token + 1),
                        dict(settings=dict(grammar_triggers=[dict(type=1, token=token, value=begin)])),
                        dict(settings=dict(preserved_tokens=[token])),
                        dict(segments=segments[:-1]), dict(segments=segments + ["extra"]),
                        dict(segments=[begin, first, end, begin, "{}", end]),
                        dict(segments=[begin, '{"name":"exec","arguments":{},"arguments":{}}', end]),
                        dict(segments=[think, begin, first, end])):
            with self.subTest(change=changed), mock.patch.dict(expected, changed):
                rejected = submit()
                self.assertFalse(rejected["ok"])
                self.assertFalse(rejected.get("tool_calls"))
        with mock.patch.dict(expected, stop="limit"):
            truncated = submit()
            self.assertEqual(truncated["finish"], "length")
            self.assertFalse(truncated.get("tool_calls"))
        for literal in ([text], [begin[:1], begin[1:], first, end[:1], end[1:]], [think, text, closed, text],
                        [think, begin, first, end, closed, text]):
            with mock.patch.dict(expected, segments=literal):
                reply = submit()
                self.assertEqual(reply["content"], text if literal[0] == think else "".join(literal))
                self.assertIsNone(reply["tool_calls"])
        bad = json.loads(result["wire"]["request"])
        unverified = dict(ok=True, items=[dict(done=True, done_reason="stop", message=dict(
            content="", tool_calls=result["tool_calls"]))])
        with mock.patch.dict(ctx.routes, net=lambda _: unverified):
            rejected = submit()
            self.assertEqual(rejected["code"], "unverified_sampler")
            self.assertFalse(rejected.get("tool_calls"))
        bad["native"]["grammar_lazy"] = False
        with self.assertRaises(ValueError):
            native_chat.completion(bad)
        args["properties"]["argv"]["uniqueItems"] = True
        with mock.patch.dict(ctx.routes, net=lambda _: self.fail("unsupported schema reached transport")):
            self.assertEqual(submit()["code"], "llm_bad_payload")
            del args["properties"]["argv"]["uniqueItems"]
            for pattern in ("[", "^[z-a]$", "^a{3,1}$"):
                for choices in ({}, {"enum": ["ok"]}):
                    args["properties"]["argv"]["items"] = dict(type="string", pattern=pattern, minLength=1, **choices)
                    self.assertEqual(submit()["code"], "llm_bad_payload")
                    with self.assertRaises(ValueError):
                        native_chat.completion(dict(bad, tools=tools))

    def selection_fixture(self, route):
        ctx = managed_context(route)
        ctx.routes["config.get"] = lambda _request: self.fail("A selector must never read a remote credential.")
        choices = dict(type="array", items=dict(type="integer", enum=[1, 2]), uniqueItems=True, maxItems=2)
        schema = dict(type="object", properties=dict(selected=choices),
                      required=["selected"], additionalProperties=False)
        payload = dict(local_only=True, llm_profile="pc",
                       messages=[dict(role="user", content="Selection input")],
                       response_format=dict(type="json_schema", json_schema=dict(name="tools_selection",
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
                selected = json.dumps(dict(selected=[2]))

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
                    base = (f"http://127.0.0.1:{ctx.cfg['llm']['native_port']}" if route == "local"
                            else profile["base_url"].removesuffix("/v1"))
                    self.assertEqual(data["url"], base + "/api/chat")
                    self.assertNotIn("Authorization", data["headers"])
                    body = json.loads(data["body"])
                    self.assertEqual(body["messages"], request["messages"])
                    self.assertEqual(body["model"], profile["model"])
                    self.assertEqual(body["format"], request["response_format"]["json_schema"]["schema"])
                    self.assertNotIn("grammar", body["native"])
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
                         dict(local_think="false"), dict(local_only=False, local_think=False),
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
        tools = [dict(type="function", function=dict(name="test", parameters=dict(
            type="object", properties={}, additionalProperties=False)))]
        request = dict(llm_profile="pc", messages=[dict(role="user", content="Probe")], tools=tools)
        wire = llm._encode_call(ctx, request, True)["payload"]
        warmup = pc_model.resident_settings()["warmup"]
        for field in ("model", "options"):
            self.assertEqual(warmup[field], wire[field])
        effective = ctx.cfg["llm"]["profiles"]["pc"]
        self.assertEqual(wire["options"]["num_ctx"], effective["context_length"])
        self.assertNotIn("keep_alive", wire)
        self.assertIs(wire["think"], profile["llm"]["profiles"]["pc"]["think"])
        self.assertEqual(wire["tools"], tools)
        self.assertEqual(pc_model.Inference.models, {
            "/api/chat": wire["model"], "/api/embed": profile["todos"]["embedding_model"]})
        self.assertTrue(pc_model.SETTINGS["native"])
        self.assertEqual(pc_model.SETTINGS["tool_delimiters"], effective["tool_delimiters"])

    def test_resident_starts_matching_native_decoder_from_manifest(self):
        import tempfile
        import yaml
        import hive_policy
        from copy import deepcopy
        from unittest.mock import patch
        from scripts import pc_model

        settings = deepcopy(pc_model.SETTINGS)
        resident = settings["resident"]
        options = settings["warmup"]["options"]
        contract = yaml.safe_load((hive_policy.demand_directory() / "platform-contract.yaml").read_bytes())
        declared = contract["settings"]["pc"]["resident"]
        context = contract["settings"]["model_windows"]["native"][settings["warmup"]["model"]]
        self.assertEqual(options["num_ctx"], context["context_length"])
        original = context["yarn_original_context"]
        self.assertEqual(resident["parallel"], declared["parallel"])
        self.assertEqual(resident["fit_target_mib"], declared["fit_target_mib"],
                         "Pass the configured WDDM headroom to chat fitting alongside the rank server.")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "ticket-fork.yaml").write_bytes((hive_policy.demand_directory() / "ticket-fork.yaml").read_bytes())
            path = root / "platform-contract.yaml"
            policies = {}
            for size in (original // 2, original - 1, original, original * 2, original + 1):
                context["context_length"] = size
                path.write_text(yaml.safe_dump(contract), encoding="utf8")
                if size == original + 1:
                    with self.assertRaisesRegex(ValueError, "multiple"):
                        hive_policy.load_policy(root, overrides={})
                    continue
                resolved = hive_policy.load_policy(root, overrides={})
                actual = hive_policy.model_window(settings["warmup"], resolved, managed=True)
                self.assertEqual(actual, context)
                policies[size] = resolved
            context["context_length"] = options["num_ctx"]
            exe = root / "ollama.exe"
            exe.touch()
            server = root / resident["decoder_binary"]
            server.parent.mkdir(parents=True)
            server.touch()
            backend = server.parent / resident["accelerator"] / "ggml-cuda.dll"
            backend.parent.mkdir()
            backend.touch()
            name, tag = settings["warmup"]["model"].split(":")
            manifest = root / "manifests/registry.ollama.ai/library" / name / tag
            manifest.parent.mkdir(parents=True)
            layer = dict(mediaType="application/vnd.ollama.image.model", digest="sha256:" + "a"*64, size=4)
            manifest.write_text(json.dumps(dict(layers=[dict(mediaType="license"), layer])))
            blob = root / "blobs" / layer["digest"].replace(":", "-")
            blob.parent.mkdir()
            with self.assertRaisesRegex(ValueError, "incomplete model"):
                pc_model.decoder_command(exe, root, settings)
            blob.write_bytes(b"GGUF")
            for size, policy in policies.items():
                trial = deepcopy(settings)
                trial["warmup"]["options"]["num_ctx"] = size
                with patch.object(pc_model, "policy", policy):
                    args = pc_model.decoder_command(exe, root, trial)["arguments"]
                if size > original:
                    self.assertIn(f"--rope-scaling yarn --rope-scale {size // original} --yarn-orig-ctx {original}", args)
                else:
                    self.assertNotIn("--rope-scaling", args)
            for slots, window, batch, micro, target, kv, port in (
                    (resident["parallel"], options["num_ctx"], options["num_batch"],
                     resident["ubatch_size"], resident["fit_target_mib"], resident["kv_cache"],
                     settings["ports"]["decoder"]), (2, options["num_ctx"], 237, 96, 311, "f16", 23009),
                    (3, 8192, 237, 96, 311, "f16", 23009),
                    (1, 4096, 64, 256, 480, "q8_0", 23010)):
                resident.update(parallel=slots, ubatch_size=micro, fit_target_mib=target, kv_cache=kv)
                if port in (23009, 23010):
                    resident["slot_prompt_similarity"] = 0.03
                options.update(num_ctx=window, num_batch=batch)
                settings["ports"]["decoder"] = port
                command = pc_model.decoder_command(exe, root, settings)
                self.assertEqual(command["binary"], str(server))
                self.assertEqual(command["backend"], str(backend))
                args = command["arguments"]
                self.assertIn(str(blob), args)
                self.assertNotIn("--gpu-layers", args)
                self.assertNotIn("--no-host", args)
                self.assertNotIn("--op-offload", args)
                if window > context["yarn_original_context"]:
                    scale = context["context_length"] // context["yarn_original_context"]
                    self.assertIn(f'--rope-scaling yarn --rope-scale {scale} --yarn-orig-ctx {context["yarn_original_context"]}', args)
                else:
                    self.assertNotIn("--rope-scaling", args)
                for flag in ("--cont-batching", "--no-kv-unified", "--slots"):
                    self.assertEqual(flag in args.split(), slots > 1,
                                     "Only override the backend's default slot options for parallel contexts.")
                for flag, value in (("ctx-size", window*slots), ("batch-size", batch),
                                    ("ubatch-size", min(batch, micro)), ("fit-target", target),
                                    ("fit", "on"), ("fit-ctx", window*slots),
                                    ("slot-prompt-similarity", resident["slot_prompt_similarity"]),
                                    ("parallel", slots), ("cache-type-k", kv), ("cache-type-v", kv),
                                    ("host", "127.0.0.1"), ("port", port)):
                    self.assertIn(f"--{flag} {value} ", args, "The resident and the admitted profile must agree.")
            manifest.write_text(json.dumps(dict(layers=[layer, layer])))
            with self.assertRaisesRegex(ValueError, "one model blob"):
                pc_model.decoder_command(exe, root, settings)
            manifest.write_text(json.dumps(dict(layers=[layer])))
            current = root / "manifests-v2/ollama.com/library" / name / tag
            current.parent.mkdir(parents=True)
            self.assertIn(str(blob), pc_model.decoder_command(exe, root, settings)["arguments"])
            current.write_text("{")
            with self.assertRaises(json.JSONDecodeError):
                pc_model.decoder_command(exe, root, settings)
            latest = dict(layer, digest="sha256:" + "b"*64)
            current.write_text(json.dumps(dict(layers=[latest], runner="llamacpp", format="gguf")))
            with self.assertRaisesRegex(ValueError, "incomplete model"):
                pc_model.decoder_command(exe, root, settings)
            fresh = root / "blobs" / latest["digest"].replace(":", "-")
            fresh.write_bytes(b"GGUF")
            for v1_available in (True, False):
                if not v1_available:
                    manifest.unlink()
                args = pc_model.decoder_command(exe, root, settings)["arguments"]
                self.assertIn(str(fresh), args)
                self.assertNotIn(str(blob), args)

    def test_resident_reranker_uses_verified_snapshot_and_local_endpoint(self):
        import hashlib
        import io
        import os
        import struct
        import subprocess
        import tempfile
        from copy import deepcopy
        import hive_policy
        import yaml
        from scripts import pc_model

        settings = deepcopy(pc_model.SETTINGS)
        rank = settings["reranker"]
        pin = settings["reranker_model"]
        contract = yaml.safe_load((hive_policy.demand_directory() / "platform-contract.yaml").read_bytes())
        self.assertEqual(rank, contract["settings"]["reranker"])
        self.assertEqual(rank["kv_cache"], "q8_0",
                         "Changing the shipped rank cache requires checking actual scores and selections. "
                         "Follow requirements/README.md#check-ranker-compatibility before updating this baseline.")
        self.assertEqual(pin, contract["reranker_model"])
        template = pin["template"]
        self.assertEqual(template.count("{query}"), 1)
        self.assertEqual(template.count("{document}"), 1)
        self.assertNotIn("<Instruct>", template)
        self.assertNotIn("<Query>", template)
        self.assertNotEqual(pin["sha256"], pin["derived_sha256"])
        self.assertEqual(rank["backend"], "reranker")
        changed = hive_policy.load_policy(hive_policy.demand_directory(), {
            "policy.reranker.backend": "chat", "policy.reranker.threshold": 0})
        self.assertEqual((changed.reranker.backend, changed.reranker.threshold), ("chat", 0))
        for key, value in (("threshold", -1), ("threshold", 1.5), ("backend", "auto"), ("timeout_seconds", 0)):
            with self.assertRaises(ValueError):
                hive_policy.load_policy(hive_policy.demand_directory(), {"policy.reranker." + key: value})
        with tempfile.TemporaryDirectory() as folder, mock.patch.dict(os.environ, HF_HUB_CACHE=folder, HF_HUB_OFFLINE=""), \
                mock.patch.object(pc_model, "urlopen") as download:
            root = Path(folder)
            exe = root / "ollama.exe"
            exe.touch()
            server = root / settings["resident"]["decoder_binary"]
            server.parent.mkdir(parents=True)
            server.touch()

            def gguf(text):
                # One metadata string and a single f32 tensor. Change the string
                # length across an alignment boundary to exercise padding.
                key = b"tokenizer.chat_template.rerank"
                value = text.encode()
                header = (struct.pack("<4sIQQ", b"GGUF", 3, 1, 1)
                          + struct.pack("<Q", len(key)) + key + struct.pack("<IQ", 8, len(value)) + value
                          + struct.pack("<Q1sIQIQ", 1, b"w", 1, 1, 0, 0))
                blocks, extra = divmod(len(header), pin["alignment"])
                start = (blocks + bool(extra)) * pin["alignment"]
                return len(header), header.ljust(start, b"\0") + struct.pack("<f", 1.25)

            pin["header_bytes"], source = gguf("vendor default")
            _, expected_gguf = gguf(template)
            pin["sha256"] = hashlib.sha256(source).hexdigest()
            pin["derived_sha256"] = hashlib.sha256(expected_gguf).hexdigest()
            derived = root / "hive-rerank" / (pin["derived_sha256"] + ".gguf")
            hub = root / ("models--" + pin["repository"].replace("/", "--"))
            path = hub / "snapshots" / pin["revision"] / pin["filename"]
            path.parent.mkdir(parents=True)
            path.write_bytes(source)
            missing = server.parent / settings["resident"]["accelerator"] / "ggml-cuda.dll"
            self.assertEqual(rank["gpu_layers"], "all", "The shipped PC profile must offload the full rank model.")
            with self.assertRaisesRegex(ValueError, "ggml-cuda"):
                pc_model.reranker_command(exe, settings)
            with self.assertRaisesRegex(ValueError, "Unsupported GPU rank cache"):
                pc_model.reranker_command(exe, dict(settings, reranker=dict(rank, kv_cache="q4_0")))
            cpu_settings = dict(settings, reranker=dict(rank, gpu_layers=0, kv_cache="q4_0"))
            with mock.patch.dict(pin, derived_sha256="a" * 64), self.assertRaisesRegex(ValueError, "SHA-256"):
                pc_model.reranker_command(exe, cpu_settings)
            self.assertEqual(list(derived.parent.iterdir()), [], "An unverified derivative must never be published.")
            cpu = pc_model.reranker_command(exe, cpu_settings)
            self.assertIn("--device none -ngl 0", cpu["arguments"])
            self.assertNotIn("backend", cpu)
            self.assertEqual(derived.read_bytes(), expected_gguf)
            self.assertEqual(path.read_bytes(), source)
            with mock.patch.object(pc_model.shutil, "copyfileobj", side_effect=AssertionError("unexpected rebuild")):
                self.assertEqual(pc_model.reranker_command(exe, cpu_settings), cpu)
            with mock.patch.dict(pin, template=template + "changed"), self.assertRaisesRegex(ValueError, "header"):
                pc_model.reranker_command(exe, cpu_settings)
            derived.write_bytes(expected_gguf[:-1] + b"!")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                pc_model.reranker_command(exe, cpu_settings)
            derived.unlink()
            missing.parent.mkdir()
            missing.touch()
            self.assertEqual(pc_model.reranker_command(exe, dict(settings, reranker=changed.reranker.values())),
                             pc_model.reranker_command(exe, settings),
                             "A chat selector must keep the rank server available for project Knowledge.")
            for slots, offload, flash, cache in (
                    (rank["parallel"], rank["gpu_layers"], rank["flash_attention"], rank["kv_cache"]),
                    (rank["parallel"] + 1, 4, False, "f16")):
                settings["resident"]["kv_cache"] = "q4_0"
                rank.update(parallel=slots, gpu_layers=offload, flash_attention=flash, kv_cache=cache)
                spec = pc_model.reranker_command(exe, settings)
                self.assertEqual(spec["binary"], str(server))
                self.assertEqual(spec["backend"], str(missing))
                self.assertEqual(spec["accelerator"], str(missing.parent))
                self.assertEqual((spec["model_path"], spec["model_alias"]), (str(derived), pin["derived_sha256"]))
                self.assertIn(subprocess.list2cmdline(["--model", str(derived), "--alias", pin["derived_sha256"]]),
                              spec["arguments"])
                self.assertNotIn(str(path), spec["arguments"])
                expected = {"--host": "127.0.0.1", "--port": settings["ports"]["reranker"],
                            "--ctx-size": slots * rank["context_tokens"], "--batch-size": rank["batch_tokens"],
                            "--ubatch-size": rank["ubatch_tokens"], "--threads": rank["threads"],
                            "--device": "CUDA0", "--fit": "off", "--flash-attn": "on" if flash else "off",
                            "--cache-type-k": cache, "--cache-type-v": cache,
                            "--pooling": "rank", "--parallel": slots, "-ngl": offload}
                for key, value in expected.items():
                    self.assertIn(f"{key} {value} ", spec["arguments"] + " ")
                for flag in ("--offline", "--no-webui", "--reranking", "--embedding"):
                    self.assertIn(flag, spec["arguments"].split())
            path.write_bytes(b"corrupt")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                pc_model.reranker_command(exe, settings)
            path.unlink()
            with mock.patch.dict(os.environ, HF_HUB_OFFLINE="1"), self.assertRaises(FileNotFoundError):
                pc_model.reranker_command(exe, settings)
            download.assert_not_called()
            download.side_effect = [io.BytesIO(b"partial"), io.BytesIO(source)]
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                pc_model.reranker_command(exe, settings)
            self.assertFalse(list((hub / "blobs").iterdir()))
            blob = hub / "blobs" / pin["sha256"]
            for _ in range(2):
                self.assertEqual(pc_model.reranker_weights(settings), blob)
            self.assertEqual(download.call_count, 2)
            download.assert_called_with(f"https://huggingface.co/{pin['repository']}/resolve/{pin['revision']}/{pin['filename']}",
                                        timeout=rank["download_timeout_seconds"])
            self.assertEqual(blob.read_bytes(), source)

    def test_resident_has_one_launch_and_refuses_a_concurrent_owner(self):
        import os
        import subprocess
        import tempfile
        import uuid
        root = Path(__file__).resolve().parents[4]
        source = (root / "scripts/resident.ps1").read_text()
        self.assertEqual(source.count("Start-HiveResidentChild $Ollama"), 1)
        self.assertLess(source.index("WaitOne("), source.index("Get-CimInstance"))
        self.assertLess(source.index("Get-CimInstance"), source.index("Start-Process"))
        self.assertIn("$listeners = @($ports.ollama, $ports.reranker)", source)
        self.assertIn("Start-HiveResidentChild $Server.binary $Server.arguments $Port 'health'", source)
        rank = source.index("Start-HiveModelServer $profileData.rank_server $ports.reranker")
        decoder = source.index("Start-HiveModelServer $profileData.decoder $ports.decoder")
        self.assertLess(rank, source.index("Start-HiveResidentChild $Ollama"))
        self.assertLess(rank, decoder, "Fit the decoder after the ranker has reserved its memory.")
        warm = source.index("Start-HiveEmbedding $profileData.embedding")
        listen = source.index("Start-HiveResidentChild $Ollama")
        self.assertLess(decoder, listen, "Prevent embedding loads while the chat decoder fits its window.")
        self.assertLess(listen, warm)
        self.assertLess(warm, source.index("$ports.native 'health'"),
                        "Probe the embedding GPU assignment before declaring the native adapter ready.")
        self.assertIn("$env:OLLAMA_NUM_PARALLEL = [string]$resident.embedding_parallel", source)
        self.assertLess(decoder, source.index("Confirm-HiveDecoder", decoder))
        self.assertIn("} else {\n        $body = $profileData.warmup", source)
        self.assertIn("WaitAny(", source)
        cleanup = source[source.rindex("foreach ($handle in $handles)"):]
        self.assertLess(cleanup.index("$child.Kill()"), cleanup.index("$guard.ReleaseMutex()"))
        self.assertIn("} finally {\n        $guard.Dispose()", cleanup)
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
                helper = source[source.index("function Start-HiveModelServer"):source.index("$env:OLLAMA_MODELS")]
                script.write_text(helper + r"""
$ErrorActionPreference = 'Stop'
$pathBefore = $env:PATH
$env:GGML_BACKEND_PATH = 'old'
function Start-HiveResidentChild($Executable, $Arguments, $Port, $Probe) {
    if ($env:GGML_BACKEND_PATH -ne 'gpu' -or -not $env:PATH.StartsWith('accelerator;C:\server;')) { exit 2 }
    if ($Probe -ne 'health' -or $Port -ne 1234) { exit 3 }
    throw 'expected probe failure'
}
try {
    Start-HiveModelServer @{binary='C:\server\llama.exe'; backend='gpu'; accelerator='accelerator'} 1234
    exit 4
} catch {
    if ($_.Exception.Message -ne 'expected probe failure') { throw }
}
if ($env:PATH -ne $pathBefore -or $env:GGML_BACKEND_PATH -ne 'old') { exit 5 }
function Start-HiveResidentChild($Executable, $Arguments, $Port, $Probe) {}
function Invoke-RestMethod($Uri, $TimeoutSec) {
    if ($Uri -ne 'http://127.0.0.1:1234/props') { throw 'unexpected probe' }
    return $reported
}
$rank = @{binary='C:\server\llama.exe'; model_path='verified.gguf'; model_alias='verified'}
$reported = $rank.Clone()
Start-HiveModelServer $rank 1234
foreach ($key in @('model_path', 'model_alias')) {
    $reported = $rank.Clone()
    $reported[$key] = 'stale'
    try {
        Start-HiveModelServer $rank 1234
        exit 6
    } catch {
        if ($_.Exception.Message -notlike '*did not load*') { throw }
    }
}
$resident = @{probe_timeout=1;parallel=2}
$profileData = @{timeout=7;warmup=@{options=@{num_ctx=4096}}}
$ports = @{decoder=4321}
$env:OLLAMA_HOST = '127.0.0.1:1234'
$embedding = @{model='local:embed';options=@{num_ctx=2048;num_gpu=3};input=@('probe');truncate=$false}
$loaded = @{name='local:embed';digest='abc';size_vram=100;context_length=2048}
$slots = @(@{n_ctx=4096},@{n_ctx=4096})
function Invoke-RestMethod($Uri, $TimeoutSec, $Method, $ContentType, $Body) {
    switch ($Uri) {
        'http://127.0.0.1:1234/api/tags' { return @{models=@(@{name='local:embed';digest='abc'})} }
        'http://127.0.0.1:1234/api/embed' {
            $request = $Body | ConvertFrom-Json
            if ($Method -ne 'Post' -or $request.options.num_gpu -ne 3 -or $request.truncate -ne $false) { exit 7 }
            return @{embeddings=@(, @(1,0))}
        }
        'http://127.0.0.1:1234/api/ps' { return @{models=@($loaded)} }
        'http://127.0.0.1:4321/slots' { return $slots }
        default { throw 'unexpected probe' }
    }
}
$inventory = Start-HiveEmbedding $embedding
Confirm-HiveDecoder
foreach ($key in @('size_vram','context_length','digest','name')) {
    $saved = $loaded[$key]
    $loaded[$key] = 0
    try { Confirm-HiveEmbedding $embedding $inventory; exit 8 }
    catch { if ($_.Exception.Message -notmatch 'Ollama') { throw } }
    $loaded[$key] = $saved
}
$embedding.options.num_gpu = 0
$loaded.size_vram = 0
Confirm-HiveEmbedding $embedding $inventory
$slots[0].n_ctx = 2048
try { Confirm-HiveDecoder; exit 9 }
catch { if ($_.Exception.Message -notlike '*native decoder slots*') { throw } }
$slots = @($slots[1])
try { Confirm-HiveDecoder; exit 10 }
catch { if ($_.Exception.Message -notlike '*native decoder slots*') { throw } }
""")
                result = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy",
                                         "Bypass", "-File", str(script)], capture_output=True,
                                        creationflags=subprocess.CREATE_NO_WINDOW)
                self.assertEqual(result.returncode, 0, result.stderr)
                # Use inert doubles to check that each remaining resource is released after a failure.
                script.write_text("""
$ErrorActionPreference = 'Stop'
class Fixture {
    [bool] $HasExited
    [bool] $Bad
    [bool] $Stopped
    [bool] $Reaped
    [bool] $Closed
    [bool] $Released
    [void] Kill() { if ($this.Bad) { throw 'stop' }; $this.Stopped = $true }
    [void] WaitForExit() { if ($this.Stopped) { $this.Reaped = $true } }
    [void] Dispose() { if ($this.Bad) { throw 'close' }; $this.Closed = $true }
    [void] ReleaseMutex() { $this.Released = $true }
}
$bad = [Fixture]::new()
$bad.Bad = $true
$handles = @($bad)
$next = [Fixture]::new()
$children = @($bad, $next)
$locked = $true
$guard = [Fixture]::new()
try {} finally {
""" + cleanup + """
if (-not ($next.Stopped -and $next.Reaped -and $next.Closed -and $guard.Released -and $guard.Closed)) { exit 1 }
""")
                result = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy",
                                         "Bypass", "-File", str(script)], capture_output=True,
                                        creationflags=subprocess.CREATE_NO_WINDOW)
                self.assertEqual(result.returncode, 0, result.stderr)
        finally:
            kernel.ReleaseMutex(handle)
            kernel.CloseHandle(handle)

    def test_pc_route_resolves_nonstandard_ports_and_rejects_duplicate_values(self):
        from ai_new.modules.agent_common.config.private import _loader
        import yaml

        profile = yaml.safe_load((Path(__file__).resolve().parents[2] /
                                  "agent_common/config/data/pc-model.yaml").read_bytes())
        profile["ports"].update(ollama=23010, forwarded=23012)
        for extra in (dict(chat=23011), dict(embedding=23011), dict(relay=23010), dict(reranker=23010),
                      dict(native=23010), dict(decoder=23010), dict(native=23011, decoder=23011)):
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
        from email.message import Message
        from io import BytesIO
        maximum = pc_model.RELAY["request_bytes"]
        for sizes in ([], ["0"], [str(maximum + 1)], ["1", "1"]):
            headers = Message()
            for size in sizes:
                headers["Content-Length"] = size
            with self.assertRaises(ValueError):
                pc_model.request_bytes(headers)
        headers = Message()
        headers["Content-Length"] = str(maximum)
        self.assertEqual(pc_model.request_bytes(headers), maximum)
        headers["Transfer-Encoding"] = "chunked"
        with self.assertRaises(ValueError):
            pc_model.request_bytes(headers)
        handler = mock.Mock(command="GET", path="/api/ps", wfile=BytesIO())
        with mock.patch.object(pc_model, "HTTPConnection") as connection:
            reply = connection.return_value.getresponse.return_value
            reply.read1.side_effect = [b"part", b""]
            reply.length = 10
            pc_model.Inference.forward(handler, None)
            self.assertEqual(connection.call_args.args, ("127.0.0.1", pc_model.PORTS["native"]))
            self.assertIs(handler.close_connection, True)
            self.assertEqual(handler.wfile.getvalue(), b"4\r\npart\r\n")
            handler.path = "/api/tags"
            reply.read1.side_effect = [b"{}", b""]
            reply.length = 0
            handler.wfile = BytesIO()
            pc_model.Inference.forward(handler, None)
            self.assertEqual(connection.call_args.args, ("127.0.0.1", pc_model.PORTS["ollama"]))
            self.assertTrue(handler.wfile.getvalue().endswith(b"0\r\n\r\n"))
            handler.command = "POST"
            for native, path, service in ((True, "/api/chat", "native"), (True, "/api/embed", "ollama"),
                                          (False, "/api/chat", "ollama")):
                handler.path = path
                reply.read1.side_effect = [b"{}", b""]
                with mock.patch.dict(pc_model.SETTINGS, native=native):
                    pc_model.Inference.forward(handler, b"{}")
                self.assertEqual(connection.call_args.args, ("127.0.0.1", pc_model.PORTS[service]))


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
        tool = dict(type="function", function=dict(name="reader", parameters=schema))
        payload = dict(messages=[dict(role="user", content="Read.")], tools=[tool])
        for profile in ("remote", "default", "remote"):
            request = llm._encode_call(ctx, dict(payload, llm_profile=profile, output_tokens=5000), True)
            body = request["payload"]
            if profile == "remote":
                self.assertEqual(body["tools"][0]["input_schema"], schema)
                self.assertEqual(body["tools"][0]["name"], "reader")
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
        first = fragment(0, '{"goal":"a')
        last = fragment(0, 'c"}')
        last["choices"][0]["finish_reason"] = "tool_calls"
        valid = _client.decode_sse([first, fragment(0, "b"), last, dict(choices=[], usage=dict(total_tokens=1))])
        self.assertEqual(valid["tool_calls"][0]["function"]["arguments"], '{"goal":"abc"}')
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
                 for name in ("todo", "reader")]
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
        messages[2]["reasoning_blocks"] = [dict(type="thinking", thinking="private")]
        for base in ("http://localhost:11435/v1", "https://example.invalid/v1"):
            self.assertNotIn("private", json.dumps(send(base)))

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
        ctx.routes["net"] = lambda request: dict(ok=True, items=items, raw=json.dumps(items))
        rejected = (("partial", "<end>"), ("<begin>",), ("before", "<begin>", "unfinished"),
                    ("<begin>", "sample", "<end>", "<begin>", "unfinished"),
                    ("<begin>", "<begin>", "<end>"), ("<begin>", "<end>", "<end>"))
        for segments in rejected:
            for prefix in ([], [dict(function=dict(name="sample", arguments={}))]):
                items = stream(*segments)
                items[0]["message"]["tool_calls"] = prefix
                result = asyncio.run(llm._route_chat(ctx, payload))
                self.assertFalse(result["ok"], segments)
                self.assertFalse(result.get("tool_calls"))
                self.assertEqual(result["content"], "".join(segments))
                self.assertEqual(json.loads(result["wire"]["response"]), items)
                self.assertEqual(result["usage"]["completion_tokens"], 9)
                self.assertEqual(result["code"], "ollama_tool_parse")
            items[-1]["done_reason"] = "length"
            self.assertEqual(_client._ollama(items, boundary)["finish"], "length")
        for segments in (("quote <end>",), ("quote <begin>",), ("<begin>", "example", "<end>"),
                         ("<begin>", "<end>", "<begin>", "another example", "<end>"),
                         ("<end>", " more"), ('{"todo":{}}',)):
            items = stream(*segments)
            result = asyncio.run(llm._route_chat(ctx, payload))
            self.assertTrue(result["ok"], result)
            self.assertEqual(result["content"], "".join(segments))
        del ctx.cfg["llm"]["tool_delimiters"]
        for segments in rejected:
            items = stream(*segments)
            result = asyncio.run(llm._route_chat(ctx, payload))
            self.assertTrue(result["ok"], segments)
            self.assertEqual(result["content"], "".join(segments))

    def test_native_parser_rejection_never_dispatches_an_incomplete_batch(self):
        ctx = self.ctx()
        ctx.cfg["llm"].update(base_url="http://127.0.0.1:11435/v1", model="gpt-oss:20b",
                              ollama_reasoning_effort={"gpt-oss:20b": "low"})
        tool = dict(type="function", function=dict(name="exec", parameters=dict(type="object")))
        payload = dict(messages=[dict(role="user", content="Check")], tools=[tool])
        start = dict(message=dict(content="", thinking="private", tool_calls=[dict(function=dict(
            name="exec", arguments=dict(argv=["partial"])))]), done=False)
        parse = dict(error="error parsing tool call: raw='{}', err=invalid character")
        digests = []
        other = dict(error="error parsing tool call: raw='[]', err=invalid character")
        same = dict(start, message=dict(start["message"], thinking="different"))
        for items in ([parse], [start, parse], [same, parse], [start, other], [start, dict(error="connection closed")]):
            ctx.routes["net"] = lambda request: dict(ok=True, items=items)
            result = asyncio.run(llm._route_chat(ctx, payload))
            self.assertFalse(result["ok"])
            if items[-1] in (parse, other):
                self.assertEqual(result["code"], "ollama_tool_parse")
                digests.append(result["parser_digest"])
            else:
                self.assertEqual(result["code"], "ollama_stream_error")
                self.assertNotIn("parser_digest", result)
            self.assertNotIn("private", result["error"])
            self.assertFalse(result.get("tool_calls"))
            self.assertEqual(result["wire"]["inference"], dict(think="low"))
        self.assertEqual(digests[1], digests[2])
        self.assertEqual(len(set(digests)), 3)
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
        fmt = dict(type="json_schema", json_schema=dict(name="summary", strict=True,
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
        opts = dict(request, response_format=None, tools=[dict(type="function", function=dict(
            name="sample", parameters=dict(type="object")))])
        self.assertEqual(llm._encode_call(ctx, opts, True)["payload"]["tools"], opts["tools"])

    def test_native_variants_reach_ollama_and_messages_without_an_output_grammar(self):
        from hive_policy import bind_messages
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
            subset = _schema.disclose(checklist, selected, bindings=[dict(index=1), dict(index=2)])
            tools = _schema.native_signatures([command, subset])
            messages = [dict(role="system", content="Inspect the request."), dict(role="user", content="Inspect.")]
            def send(profile):
                request = dict(llm_profile=profile, tools=tools, messages=messages)
                return llm._encode_call(ctx, request, True)["payload"]
            pc, api = send("pc"), send("remote")
            self.assertTrue(pc["think"])
            self.assertFalse({"format", "response_format"}.intersection(pc))
            self.assertFalse({"format", "response_format"}.intersection(api))
            self.assertEqual(pc["messages"][0]["content"], api["system"])
            self.assertEqual(pc["messages"][1:], api["messages"])
            self.assertEqual(pc["tools"][0], tools[0])
            self.assertEqual(pc["tools"][1]["function"]["parameters"], tools[1]["function"]["parameters"])
            guide = pc["tools"][1]["function"]["description"]
            self.assertEqual(guide, api["tools"][1]["description"])
            self.assertIn('checklist(action="open", index)', guide)
            self.assertNotIn('checklist(action="run", index, assignment)', guide)
            self.assertIn('checklist(action="run", index, goal, context, constraints, expected_output)', guide)
            self.assertEqual('checklist(action="save"' in guide, bool(selected))
            self.assertNotIn('checklist(action="open", index)', tools[1]["function"]["description"])
            catalog = load(MODULES / "agent_common/llm/data/messages.yaml")
            catalog["provider_forms"] = "NEW $calls"
            with bind_messages(mock.Mock(message_catalog=lambda _: catalog)):
                changed = send("remote")["tools"][1]
            self.assertIn('NEW checklist(', changed["description"])
            self.assertEqual(changed["input_schema"], api["tools"][1]["input_schema"])
            self.assertEqual([row["input_schema"] for row in api["tools"]],
                             [tool["function"]["parameters"] for tool in tools])
            fields = api["tools"][1]["input_schema"]["properties"]
            self.assertEqual(fields["index"]["enum"], [1, 2])
            self.assertNotIn("assignment", fields)
            self.assertCountEqual(fields["action"]["enum"], ["open", "run", *selected])
            self.assertEqual("step_ids" in fields, bool(selected))

    def test_optional_notes_reach_each_native_provider_without_an_extra_call(self):
        from ai_new.modules.agent.todos.private import _context, _contract, _format, _schema
        from ai_new.modules.agent_test.private._prompt_fixture import bind_case, decoder_evidence, prompt as source
        bind_case(self)
        matches = [dict(id="first", index=2, revision="one", method="reranked", source="user", overview='An "exact" value.'),
                   dict(id="other", index=5, revision="two", method="reranked", source="user", overview="Another situation.")]
        probe = _schema.native_signatures([dict(name="probe", params=[dict(name="query", required=True, desc="Query text")])])
        action = dict(name="probe", arguments=dict(query="Inspect."))
        batch = [action]
        for route, profile in (("local", "pc"), ("relay", "pc"), ("relay", "gateway"), ("relay", "messages")):
            with self.subTest(route=route, profile=profile):
                ctx = managed_context(route)
                cfg = ctx.cfg["llm"]
                cfg["deepseek_thinking"] = "enabled"
                cfg["profiles"].update(
                    gateway=dict(base_url="https://gateway.invalid/v1", model="chat", api_key="unused", wire_schema=True),
                    messages=dict(base_url=_client.DEEPSEEK, model="remote", api_key="unused"))
                prompt = _contract.section("system")["rules"]["native"]
                task = "Inspect.\n\n" + _context.compact_notes(matches)
                messages = [dict(role="system", content=prompt), dict(role="user", content=task)]
                tools = probe
                if profile == "pc":
                    events = [dict(message=dict(content="", tool_calls=[dict(function=op)]), done=False)
                              for op in batch]
                    events.append(dict(message=dict(content=""), done=True, done_reason="stop"))
                elif profile == "messages":
                    events = [dict(type="message_start", message=dict(usage=dict(input_tokens=200)))]
                    for i, op in enumerate(batch):
                        events.extend([
                            dict(type="content_block_start", index=i,
                                 content_block=dict(type="tool_use", id=f"c{i}", name=op["name"], input={})),
                            dict(type="content_block_delta", index=i,
                                 delta=dict(type="input_json_delta", partial_json=json.dumps(op["arguments"]))),
                            dict(type="content_block_stop", index=i)])
                    events += [dict(type="message_delta", delta=dict(stop_reason="tool_use"), usage=dict(output_tokens=32)),
                               dict(type="message_stop")]
                else:
                    calls = [dict(index=i, id=f"c{i}", function=dict(name=op["name"], arguments=json.dumps(op["arguments"])))
                             for i, op in enumerate(batch)]
                    events = [dict(choices=[dict(delta=dict(tool_calls=calls), finish_reason="tool_calls")])]
                def external(request):
                    decoder_evidence(json.loads(request["body"]), events)
                    return dict(ok=True, items=events)
                ctx.routes["net"] = mock.Mock(side_effect=external)
                request = dict(llm_profile=profile, tools=tools, messages=messages)
                mixed = dict(request, response_format=dict(type="json_schema"))
                for operation in (llm._input_size, llm._route_chat):
                    invalid = asyncio.run(operation(ctx, mixed))
                    self.assertEqual(invalid["code"], "llm_bad_payload")
                ctx.routes["net"].assert_not_called()
                result = asyncio.run(llm._route_chat(ctx, request))
                ctx.routes["net"].assert_called_once()
                body = json.loads(ctx.routes["net"].call_args.args[0]["body"])
                self.assertEqual(json.loads(result["wire"]["request"]), body)
                self.assertFalse({"format", "tool_choice", "response_format"}.intersection(body))
                if profile == "pc":
                    self.assertIs(body["think"], True)
                if profile == "messages":
                    self.assertEqual(body["system"], prompt)
                    self.assertEqual(body["thinking"], {"type": "enabled"})
                    self.assertEqual([t["name"] for t in body["tools"]], ["probe"])
                    parameters = body["tools"][0]["input_schema"]
                else:
                    self.assertEqual(body["messages"], messages)
                    self.assertEqual(body["tools"], tools)
                    parameters = body["tools"][0]["function"]["parameters"]
                self.assertNotIn("x-hive-", str(body))
                self.assertEqual(parameters, tools[0]["function"]["parameters"])
                for boundary in ("start", "end"):
                    self.assertNotIn(cfg["profiles"]["pc"]["tool_delimiters"][boundary], prompt)
                self.assertEqual(body["messages"][-1]["content"], task)
                for match in matches:
                    self.assertIn(source("recall.method_link", index=match["index"]), task)
                    self.assertEqual(task.count(match["overview"]), 1)
                    self.assertNotIn(match["overview"], prompt)
                    self.assertNotIn(match["overview"], str(body["tools"]))
                self.assertEqual(_format.decision(result, request, {}), ([action], None))

    def test_native_calls_preserve_stream_order_and_reasoning_evidence(self):
        ctx = self.ctx()
        calls = [dict(name="lookup", arguments=dict(query="First")),
                 dict(name="read", arguments=dict(id="first")), dict(name="read", arguments=dict(id="second"))]
        tools = [dict(type="function", function=dict(name=name, parameters=dict(type="object")))
                 for name in ("lookup", "read")]
        payload = dict(messages=[dict(role="user", content="Stream")], tools=tools)
        for local in (True, False):
            if local:
                ctx.cfg["llm"].update(base_url="http://localhost:11435/v1", ollama_reasoning_effort={"m": True})
                events = [dict(done=False, message=dict(content="", thinking="private fixture")),
                          dict(done=False, message=dict(content="", tool_calls=[dict(function=calls[0])])),
                          dict(done=True, done_reason="stop", message=dict(
                              content="", tool_calls=[dict(function=op) for op in calls[1:]]))]
            else:
                ctx.cfg["llm"]["base_url"] = "https://gateway.invalid/v1"
                events = [dict(choices=[dict(delta=dict(reasoning_content="private fixture"))])]
                for i, op in enumerate(calls):
                    call = dict(index=i, function=dict(name=op["name"], arguments="{"))
                    events.append(dict(choices=[dict(delta=dict(tool_calls=[call]))]))
                for i in reversed(range(len(calls))):
                    call = dict(index=i, function=dict(arguments=json.dumps(calls[i]["arguments"])[1:]))
                    events.append(dict(choices=[dict(delta=dict(tool_calls=[call]))]))
                events.append(dict(choices=[dict(delta={}, finish_reason="tool_calls")]))
            raw = "\n".join(json.dumps(item) for item in events)
            ctx.routes["net"] = mock.Mock(return_value=dict(ok=True, items=events, raw=raw))
            result = asyncio.run(llm._route_chat(ctx, payload))
            self.assertEqual(result["wire"]["response"], raw)
            self.assertEqual(result["content"], "")
            self.assertNotIn("private fixture", str(result["tool_calls"]))
            returned = [call["function"] for call in result["tool_calls"]]
            if not local:
                returned = [dict(op, arguments=json.loads(op["arguments"])) for op in returned]
            self.assertEqual(returned, calls)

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

    def test_ollama_native_parameters_preserve_operation_specific_arguments(self):
        import fastjsonschema
        from ai_new.modules.agent.todos.private import _schema

        def op(name, key):
            return dict(name=name, params=[dict(name=key, required=True, type="string")])

        ctx = self.ctx()
        ctx.cfg["llm"].update(base_url="http://localhost:11435/v1")
        tools = _schema.native_signatures([op("publish", "path"), op("means", "query")])
        payload = dict(messages=[dict(role="user", content="Check.")], tools=tools)
        wire = llm._encode_call(ctx, payload, True)["payload"]
        self.assertNotIn("format", wire)
        self.assertNotIn("response_format", wire)
        for row, (name, field, other) in zip(wire["tools"], [("publish", "path", "query"), ("means", "query", "path")], strict=True):
            self.assertEqual(row["function"]["name"], name)
            args = row["function"]["parameters"]
            self.assertEqual(args["required"], [field])
            self.assertEqual(list(args["properties"]), [field])
            self.assertFalse(args["additionalProperties"])
            validate = fastjsonschema.compile(args)
            self.assertEqual(validate({field: "ok"}), {field: "ok"})
            for invalid in ({}, {other: "wrong"}, {field: "ok", other: "extra"}):
                with self.assertRaises(fastjsonschema.JsonSchemaException):
                    validate(invalid)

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

    def test_deepseek_strict_omission_is_distinct_from_null_and_literal_values(self):
        import yaml
        from ai_new.modules.agent_common.config.private import _loader
        from hive_policy import DEEPSEEK_MESSAGES

        ctx = self.ctx()
        base = dict(base_url=DEEPSEEK_MESSAGES, model="deepseek-flash", api_key="fixture")
        ctx.cfg = _loader.resolve({}, dict(llm=base), {})
        legacy = _loader.resolve({}, dict(llm=dict(base, deepseek_protocol="messages")), {})
        self.assertEqual(legacy["llm"]["base_url"], DEEPSEEK_MESSAGES)
        source = Path(__file__).resolve().parents[2] / "agent_common/llm/data/messages.yaml"
        messages = yaml.safe_load(source.read_bytes())
        scalar = dict(type=["string", "number", "boolean", "null"])
        fields = dict(values=dict(type="array", items=scalar), missing=scalar, empty=dict(type="string"),
                      large=dict(type="string", maxLength=20000), enabled=dict(type="boolean"),
                      names=dict(type="array", items=dict(type="string")), text=dict(type="string"))
        params = dict(type="object", properties=fields, required=["values"], additionalProperties=False)
        tool = dict(type="function", function=dict(name="sample", parameters=params))
        payload = dict(messages=[dict(role="user", content="Read")], tools=[tool])
        args = dict(values=["~null", "~omit", 0, False, ""], values_null_positions=[1, 3],
                    missing=[], missing_is_null=False, empty=[""], large=["omit"], enabled=[False],
                    names=[], names_present=True, text=["false"])
        call = dict(id="a", index=0, type="function", function=dict(name="sample", arguments=json.dumps(args)))
        events = [dict(choices=[dict(delta=dict(reasoning_content="one"))]),
                  dict(choices=[dict(delta=dict(reasoning_content="two", tool_calls=[call]), finish_reason="tool_calls")],
                       usage=dict(prompt_tokens=120, completion_tokens=12, total_tokens=132))]
        net = ctx.routes["net"] = mock.Mock(return_value=dict(ok=True, status=200, items=events))
        measured = asyncio.run(llm._input_size(ctx, payload))
        net.assert_not_called()
        result = asyncio.run(llm._route_chat(ctx, payload))
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["wire"]["budget"]["input_tokens"], measured["input_tokens"])
        self.assertEqual(result["reasoning_blocks"][0]["thinking"], "onetwo")
        self.assertEqual(result["reasoning_blocks"][1]["input"], args)
        self.assertEqual(json.loads(result["tool_calls"][0]["function"]["arguments"]),
                         dict(values=[None, "~null", None, "~omit", 0, False, ""], empty="", large="omit",
                              enabled=False, names=[], text="false"))
        wire = json.loads(net.call_args.args[0]["body"])
        large = wire["tools"][0]["function"]["parameters"]["properties"]["large"]
        self.assertNotIn("pattern", large["items"])
        self.assertIn(messages["strict_optional"].replace("$description", "").strip(), large["description"])
        self.assertIn(str(fields["large"]["maxLength"]), large["description"])
        for mode in ("disabled", "enabled"):
            with mock.patch.dict(ctx.cfg["llm"], deepseek_thinking=mode):
                if mode == "enabled":
                    for event in events:
                        event["choices"][0]["delta"].pop("reasoning_content")
                response = asyncio.run(llm._route_chat(ctx, payload))
                self.assertEqual(response["reasoning_blocks"], result["reasoning_blocks"][1:])
                prior = dict(role="assistant", content="", tool_calls=response["tool_calls"],
                             reasoning_blocks=response["reasoning_blocks"])
                continuation = dict(payload, messages=[*payload["messages"], prior,
                                                        dict(role="tool", tool_call_id="a", content="OK")])
                encoded = llm._encode_call(ctx, continuation, True)["payload"]["messages"][1]
                self.assertNotIn("reasoning_content", encoded)
                self.assertEqual(json.loads(encoded["tool_calls"][0]["function"]["arguments"]), args)
        for change in (dict(text="false"), dict(text="omit"), dict(text=["one", "two"]),
                       dict(names=["x"], names_present=False), dict(values_null_positions=[2, 1])):
            call["function"]["arguments"] = json.dumps(dict(args, **change))
            rejected = asyncio.run(llm._route_chat(ctx, payload))
            self.assertIn("argument_error", rejected, change)
            self.assertEqual(json.loads(rejected["tool_calls"][0]["function"]["arguments"]), dict(args, **change))
        net.reset_mock()
        fields["large"]["maxLength"] += 1
        net.return_value = dict(ok=False, status=400, code="invalid_schema")
        result = asyncio.run(llm._route_chat(ctx, payload))
        self.assertFalse(result["ok"])
        self.assertEqual(net.call_count, 1)
        self.assertIn(str(fields["large"]["maxLength"]), net.call_args.args[0]["body"])
        self.assertEqual(net.call_args.args[0]["url"], "https://api.deepseek.com/beta/chat/completions")
        fields["illegal"] = dict(type="object", properties={})
        self.assertFalse(asyncio.run(llm._route_chat(ctx, payload))["ok"])
        self.assertEqual(net.call_count, 1)

    def test_deepseek_sizing_is_offline_and_only_generation_uses_network(self):
        ctx = self.ctx()
        decoder = mock.patch.object(llm, "_route_decode_sse", side_effect=lambda _, p: ctx.routes["llm.decode_sse"](p))
        decoder.start()
        self.addCleanup(decoder.stop)
        ctx.cfg["llm"].update(base_url=_client.DEEPSEEK, context_length=8192, model="deepseek-v4-pro")
        schema = dict(type="object", properties={})
        tools = [dict(type="function", function=dict(name=n, parameters=schema)) for n in ("reader", "todo")]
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
        self.assertEqual([t["name"] for t in body["tools"]], ["reader", "todo"])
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
        import yaml
        import hive_policy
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
        contract = yaml.safe_load((hive_policy.demand_directory() / "platform-contract.yaml").read_bytes())
        models = contract["settings"]["model_windows"]["deepseek"]
        self.assertTrue({"deepseek-flash", "deepseek-v4-flash", "deepseek-v4-pro"}.issubset(models))
        llm.setup(ctx)
        handlers = {call.args[0]: call.args[1] for call in ctx.api.register.call_args_list}
        for name, window in models.items():
            self.assertEqual((window["context_length"], window["max_output_tokens"]), (1048576, 393216))
            ctx.cfg["llm"].update(model=name, context_length=window["context_length"] * 2)
            ask = dict(messages=payload["messages"], tools=[tool])
            size = asyncio.run(handlers["llm.input_size"](ctx, ask))
            self.assertEqual((size["capacity"], size["max_output_tokens"]),
                             (window["context_length"], window["max_output_tokens"]))
            for allowance in (window["context_length"], 123):
                result = asyncio.run(handlers["llm.chat"](ctx, dict(ask, output_tokens=allowance)))
                self.assertTrue(result["ok"])
                self.assertEqual(requests[-1]["max_tokens"], min(allowance, window["max_output_tokens"]))
                self.assertEqual(result["wire"]["budget"]["capacity"], window["context_length"])
            with mock.patch.object(llm, "_estimate_input", return_value=window["context_length"]-17):
                asyncio.run(handlers["llm.chat"](ctx, ask))
            self.assertEqual(requests[-1]["max_tokens"], 17)

    def test_deepseek_thinking_round_trips_only_on_enabled_tool_continuations(self):
        ctx = self.ctx()
        ctx.cfg["llm"].update(base_url=_client.DEEPSEEK, context_length=8192,
                              model="deepseek-v4-pro", deepseek_thinking="enabled", input_estimator="o200k_base")
        requests = []
        events = []

        def stream(request):
            requests.append(json.loads(request["body"]))
            return dict(ok=True, items=events, raw=json.dumps(events))

        ctx.routes["net"] = stream
        llm.setup(ctx)
        handlers = {call.args[0]: call.args[1] for call in ctx.api.register.call_args_list}
        tools = [dict(type="function", function=dict(name="read", parameters=dict(type="object")))]
        task = dict(role="user", content="Read.")
        payload = dict(messages=[task], tools=tools)
        thought = dict(type="thinking", thinking="private\n", signature="signed")
        text = dict(type="text", text="Public.")
        calls = [dict(type="tool_use", name="read", id=key, input={"key": key}) for key in ("a", "b")]
        for blocks in ([thought, *calls], [dict(thought, signature=None), *calls], [thought, text, *calls],
                       [text, thought, calls[0], dict(type="thinking", thinking="more"), text, calls[1]]):
            events[:] = [dict(type="message_start", message=dict(usage=dict(input_tokens=128)))]
            for index, block in enumerate(blocks):
                start = dict(block)
                if block["type"] == "thinking":
                    start["thinking"] = block["thinking"][:1]
                    deltas = [dict(type="thinking_delta", thinking=block["thinking"][1:])]
                    if start.get("signature"):
                        start["signature"] = None
                        deltas.extend(dict(type="signature_delta", signature=part) for part in ("sig", "ned"))
                elif block["type"] == "text":
                    start["text"] = block["text"][:2]
                    deltas = [dict(type="text_delta", text=block["text"][2:])]
                else:
                    start["input"] = {}
                    deltas = [dict(type="input_json_delta", partial_json=json.dumps(block["input"]))]
                events.append(dict(type="content_block_start", index=index, content_block=start))
                events.extend(dict(type="content_block_delta", index=index, delta=delta) for delta in deltas)
                events.append(dict(type="content_block_stop", index=index))
            events.extend([dict(type="message_delta", delta=dict(stop_reason="tool_use"), usage=dict(output_tokens=8)),
                           dict(type="message_stop")])
            result = asyncio.run(handlers["llm.chat"](ctx, payload))
            self.assertEqual(result["content"], "".join(b.get("text", "") for b in blocks))
            self.assertNotIn("private", json.dumps(result["tool_calls"]))
            self.assertIn(next(b for b in blocks if b["type"] == "thinking"), result["reasoning_blocks"])
            assistant = dict(role="assistant", content=result["content"], tool_calls=result["tool_calls"],
                             reasoning_blocks=result["reasoning_blocks"])
            receipts = [dict(role="tool", tool_call_id=b["id"], content="got " + b["id"]) for b in calls]
            followup = dict(payload, messages=[task, assistant, *receipts])
            measured = asyncio.run(handlers["llm.input_size"](ctx, followup))
            again = asyncio.run(handlers["llm.chat"](ctx, followup))
            self.assertTrue(again["ok"])
            self.assertEqual(requests[-1]["messages"], [task, dict(role="assistant", content=blocks),
                dict(role="user", content=[dict(type="tool_result", tool_use_id=r["tool_call_id"], content=r["content"])
                                           for r in receipts])])
            self.assertEqual(requests[-1]["max_tokens"], measured["capacity"] - measured["input_tokens"])
            with mock.patch.dict(ctx.cfg["llm"], deepseek_thinking="disabled"):
                off = asyncio.run(handlers["llm.chat"](ctx, followup))
                self.assertNotIn("reasoning_blocks", off)
                self.assertEqual(requests[-1]["thinking"], dict(type="disabled"))
                self.assertNotIn("private", json.dumps(requests[-1]))
                self.assertEqual(requests[-1]["messages"][1]["content"][-2:], calls)
                self.assertGreater(requests[-1]["max_tokens"], measured["capacity"] - measured["input_tokens"])
        events.pop()
        incomplete = asyncio.run(handlers["llm.chat"](ctx, payload))
        self.assertFalse(incomplete["ok"])
        self.assertFalse(incomplete.get("tool_calls") or incomplete.get("reasoning_blocks"))
        invalid = dict(assistant, reasoning_blocks=[dict(type="redacted_thinking", data="opaque")])
        rejected = llm._encode_call(ctx, dict(payload, messages=[task, invalid, *receipts]), True)
        self.assertFalse(rejected["ok"])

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
        self.assertEqual(len(registrations), 2)
        routes = {call.args[0]: call.args[1] for call in registrations}
        self.assertEqual(routes, {"llm.chat": llm._route_chat, "llm.input_size": llm._input_size})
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
        wire = llm._wire(ctx, {"url": "https://example:placeholder@host:443/v1?key=private#details", "headers": {"Authorization": "x"},
                               "payload": {"model": "m"}},
                         {"error": "e"}, {"text": "b"}, True)
        self.assertEqual(wire["headers"]["Authorization"], "***")
        self.assertEqual(wire["url"], "https://host:443/v1")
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
        self.assertFalse(hs2["auth.verify"](ctx, {"token": "ok"})["allow"])
        self.assertTrue(hs2["auth.verify"](ctx, {"token": "t"})["allow"])
        ctx.routes["store.read"] = lambda p: {"exists": True, "value": {"token": "t"}}
        hs3 = self.handlers(ctx)
        self.assertFalse(hs3["auth.verify"](ctx, {"token": "t"})["allow"])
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
