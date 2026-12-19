"""Observe Todo execution through the same demand boundary used by the secretary."""
import asyncio
import json
import time

import yaml

from _public_contract import PublicApiCase


class TicketCase(PublicApiCase):
    def demand(self, did, **data):
        return self.call("demand_engine.run", dict(id=did, input=data))

    def submit(self, project, **fields):
        self.assertTrue(self.demand("projects-create", name=project)["ok"])
        intake = self.demand("secretary-intake", project=project, text=self.task, msg_id=project, fields=fields)
        self.assertTrue(intake["ok"])
        deadline = time.monotonic() + getattr(self, "timeout", 15)
        row = {}
        while time.monotonic() < deadline:
            self.demand("secretary-flush", project=project)
            tid = self.demand("secretary-index", project=project)["result"]["rows"][0].get("merged_ticket")
            if tid:
                ticket = self.demand("ticket-get", id=tid)["result"]
                self.assertEqual(ticket["roles"], [])
                row = self.demand("session-get", id=ticket["pm"])["result"]
                if row["meta"].get("role_state") in ("blocked", "completed"):
                    return row
            time.sleep(.05)
        self.fail(str(row.get("summary")) + " did not finish")


class TicketTodoTest(TicketCase):
    def setUp(self):
        self.ctx.cfg.setdefault("api", {})["internal_call_mode"] = "enforce"
        self.events = []
        self.second_done = asyncio.Event()
        self.first_started = asyncio.Event()
        self.requests = []
        self.calls = []
        self.task = "Inspect two files"
        self.work = [
            dict(id="first", task="Read the first file", mode="inspect"),
            dict(id="second", task="Read the second file", mode="inspect")]
        self.ctx.api.substitute("llm.chat", self.model)
        self.ctx.api.substitute("tools.execute", self.tool)

    async def model(self, ctx, payload):
        self.requests.append(payload)
        item = json.loads(payload["messages"][-1]["content"])
        if not payload.get("tools") and "requested_finding_not_evidence" in item and "evidence" in item:
            return dict(ok=True, content="Extracted fact")
        if not payload.get("tools") and "failure" in item:
            return dict(ok=True, content="Correct the rejected plan")
        if not payload.get("tools") and "past_incident" in item and "question" in item:
            return dict(ok=True, content="Check " + item["question"])
        if not payload.get("tools"):
            return dict(ok=True, content="Answered " + item.get("planning_question", item["task"]))
        name = payload["tools"][0]["function"]["name"]
        if name == "answer_question":
            self.assertCountEqual(item["decision_values"],
                                  payload["tools"][0]["function"]["parameters"]["properties"]["decision"]["enum"])
            args = dict(decision="no" if item["question"].get("kind") == "bool" else "answered",
                        finding="Inspected the bound input.", basis="example_entry")
            if item["question"]["id"] == "I.0":
                args["basis"] = "example_entry " * 70
            if item["question"]["id"] == "I.2":
                args["decision"] = "not_applicable"
            return dict(ok=True, tool_calls=[dict(function=dict(name=name, arguments=args))])
        if name == "choose_observation":
            self.assertIn("repo_read", item["available"])
            self.assertNotIn("shell", item["available"])
            args = dict(operation="finish" if item["prior_calls"] else "repo_read", purpose="Locate sample")
            return dict(ok=True, tool_calls=[dict(function=dict(name=name, arguments=args))])
        if name == "repo_read" and "purpose" in item:
            args = dict(argv=["cat", "sample.py"])
            return dict(ok=True, tool_calls=[dict(function=dict(name=name, arguments=args))])
        if name in ("read_section", "combine_answers"):
            args = dict(findings="example_entry remains affected.", unresolved="Runtime result unknown.")
            return dict(ok=True, tool_calls=[dict(function=dict(name=name, arguments=args))])
        if name == "choose_executor":
            delegate = item["operation"] in getattr(self, "delegate", ())
            args = dict(executor="worker" if delegate else "self", focus="Return one fact" if delegate else "Already scoped")
            return dict(ok=True, tool_calls=[dict(function=dict(name=name, arguments=args))])
        if name == "choose_procedure":
            args = dict(skill=item["id"], goal=item["request"])
            return dict(ok=True, tool_calls=[dict(function=dict(name=name, arguments=args))])
        if name.startswith("record_"):
            args = {k: "Evidence for " + k for k in payload["tools"][0]["function"]["parameters"]["required"]}
            if name == "record_synthesis":
                args["url"] = self.url
            return dict(ok=True, tool_calls=[dict(function=dict(name=name, arguments=args))])
        args = {"decide_work": {"work": self.work}, "choose_tool": {"name": "repo_read"},
                "repo_read": {"argv": ["cat", item["task"]]}}[name]
        return dict(ok=True, tool_calls=[dict(function=dict(name=name, arguments=args))])

    async def tool(self, ctx, payload):
        path = payload["args"]["argv"][-1]
        self.calls.append(payload)
        self.events.append(("start", path))
        if not self.work[1].get("after"):
            if "first" in path:
                self.first_started.set()
                await asyncio.wait_for(self.second_done.wait(), timeout=5)
            else:
                await asyncio.wait_for(self.first_started.wait(), timeout=5)
                self.second_done.set()
        self.events.append(("end", path))
        return dict(ok=True, code=0, out="evidence " + path)

    def test_single_owner_and_parallel_evidence(self):
        row = self.submit("parallel-evidence")
        self.assertEqual(row["meta"]["role_state"], "completed", row["summary"])
        self.assertEqual([e[0] for e in self.events], ["start", "start", "end", "end"])
        self.assertIn("second", self.events[2][1])
        self.assertEqual({p["session"]["id"] for p in self.calls}, {row["id"]})
        self.assertEqual([n["id"] for n in row["todos"]], [s["id"] for s in row["machine"]["states"]])
        self.assertEqual(row["machine"]["active"], [])
        questions = [t for t in row["todos"] if t["kind"] == "question"]
        self.assertEqual(len(questions), 6)
        for t in questions:
            self.assertTrue(t["question"]["ask"] and t["question"]["raised_while"])
            self.assertEqual(t["result"], "Answered " + t["question"]["ask"])
        for message in self.requests:
            self.assertNotIn("todo/P.closure", message["messages"][0]["content"])
            self.assertEqual([m["role"] for m in message["messages"]], ["user"])
            self.assertLessEqual(len(message.get("tools") or []), 1)
        review = self.requests[-1]["messages"][0]["content"]
        self.assertNotIn("evidence Read", review)
        for n in row["todos"]:
            if n["kind"] == "result":
                self.assertIn(n["result"], review)
        self.assertFalse(self.demand("todo-write", session=row["id"], action="clear")["ok"])
        self.assertFalse(self.demand("session-spawn", ticket=row["ticket"], project=row["project"],
                                     role="tester", name="extra", kind="role")["ok"])
        count = len(self.requests)
        self.assertTrue(self.demand("session-run", id=row["id"])["ok"])
        self.assertEqual(len(self.requests), count)

    def enable_learning(self, project, deliver):
        config = dict(project=project, bootstrap=dict(host=["isolated-host"]))
        (self.root / "agent/todos/bindings.yaml").write_text(json.dumps(config), encoding="utf8")
        self.task = "Prepare an ordered report as a file."
        self.learning_inputs = []
        self.plans = 0

        async def host(ctx, payload):
            job = json.loads(payload["stdin"])
            self.calls.append(job)
            result = dict(paths=["index.md"])
            if job["action"] == "build":
                result = dict(path="result.txt", bytes=4, sha256="f" * 64)
            return dict(ok=True, code=0, out=json.dumps(dict(ok=True, input_sha256=job["input_sha256"], result=result)))

        async def model(ctx, payload):
            item = json.loads(payload["messages"][-1]["content"])
            self.learning_inputs.append(item)
            if not payload.get("tools"):
                return dict(ok=True, content="Observe a result before claiming success.")
            name = payload["tools"][0]["function"]["name"]
            if name in ("choose_executor", "answer_question", "combine_answers"):
                return await self.model(ctx, payload)
            if name == "record_plan":
                self.plans += 1
            work = ["answer"] if self.plans <= getattr(self, "delay", 1) or not deliver else ["draft"]
            args = {
                "clarify": dict(answer="Preserve the original output format."),
                "record_delivery": dict(extension="txt", unit="record", method="How to produce text?", minimum=7),
                "record_orient": dict(path="NONE"),
                "record_understand": dict(goal=self.task, criteria="a file", gap="method", file=True),
                "record_plan": dict(actions=[dict(action=k, task=k + (str(self.plans) if deliver else "")) for k in work]),
                "record_outline": dict(titles=list("ABCDEFG")),
                "record_remember": dict(question="What proves delivery?", lesson="Check receipts."),
                "record_draft": dict(bodies=["data"] * item.get("required_count", 1)),
                "record_library": dict(package="NONE", name="writer", filename="result.txt"),
                "record_build": dict(initialize="[]", each="target.push(item.body);", output="target.join()"),
                "record_review": dict(satisfied=True, evidence="confident but unverified"),
            }[name]
            return dict(ok=True, tool_calls=[dict(function=dict(name=name, arguments=args))])

        self.ctx.api.substitute("exec.run", host)
        self.ctx.api.substitute("llm.chat", model)

    def test_learning_retrieves_install_and_presentation_before_planning(self):
        self.enable_learning("learning-series", True)
        self.task = "Learn to make a PPT and install a skill."
        path = self.root / "agent/todos/bindings.yaml"
        cfg = yaml.safe_load(path.read_bytes())
        cfg["inquiry"] = dict(domains=[], requested=[], records=[
            dict(id="I.audience", ask="Who needs the deck?", domains=["ppt"], raised_while="Delivery review"),
            dict(id="I.link", ask="Which native linker?", domains=["cmake"], raised_while="Link failure")])
        path.write_text(json.dumps(cfg), encoding="utf8")
        row = self.submit("learning-series")
        self.assertEqual(row["meta"]["role_state"], "completed", row["summary"])
        series = row["meta"]["interview"]
        self.assertTrue({"I.audience", "P.install-proof", "P.tool-learning", "P.subject-identity"} <= set(series["ids"]))
        self.assertNotIn("I.link", series["ids"])
        understanding = next(p for p in self.learning_inputs if "clarification" in p)
        self.assertIn("Runtime result unknown.", str(understanding["clarification"]))
        self.assertTrue(any(n.get("action") == "remember" for n in row["todos"]))

    def test_learning_replans_with_receipts_and_no_skill_request(self):
        self.enable_learning("new-method", True)
        row = self.submit("new-method")
        self.assertEqual(row["meta"]["role_state"], "completed", row["summary"])
        self.assertEqual(self.plans, 2)
        self.assertEqual([j["action"] for j in self.calls], ["survey", "library", "build"])
        self.assertEqual(self.calls[-1]["data"][0]["body"], "data")
        self.assertEqual([d["title"] for d in self.calls[-1]["data"]], list("ABCDEFG"))
        self.assertEqual([p["assigned_titles"] for p in self.learning_inputs if "assigned_titles" in p],
                         [list("ABCDE"), list("FG")])
        self.assertEqual(row["todos"][0]["action"], "recall")
        self.assertTrue(any(set(p) == {"question", "instruction"} for p in self.learning_inputs))
        self.assertTrue(any(p.get("output", {}) and p["output"].get("bytes") == 4 for p in self.learning_inputs))
        self.assertEqual(row["todos"][-1]["action"], "remember")

    def test_learning_replay_recovers_before_blocking(self):
        self.enable_learning("no-output", False)
        row = self.submit("no-output")
        self.assertEqual(row["meta"]["role_state"], "blocked")
        self.assertIn("Missing actual file", row["summary"])
        self.assertEqual(self.plans, 3)
        self.assertTrue(any(n.get("action") == "recover" for n in row["todos"]))

    def test_learning_cannot_bypass_ticket_restrictions(self):
        self.enable_learning("restricted-learning", True)
        self.ctx.api.substitute("llm.chat", self.model)
        self.work = [dict(id="direct", task="Reason only", mode="answer")]
        row = self.submit("restricted-learning", tool_access="none")
        self.assertFalse(self.calls)
        self.assertFalse(any(n.get("action") == "survey" for n in row["todos"]))

    def test_learning_rechecks_path_when_plan_changes(self):
        project = "repeat-read"
        self.enable_learning(project, False)
        self.task = "Describe this project."
        self.read_count = 0

        async def host(ctx, payload):
            job = json.loads(payload["stdin"])
            result = dict(paths=["index.md"])
            if job["action"] == "read":
                self.read_count += 1
                result = dict(path="index.md", text="A local project", start=1, sha256="e" * 64)
            return dict(ok=True, code=0, out=json.dumps(dict(ok=True, input_sha256=job["input_sha256"], result=result)))

        async def model(ctx, payload):
            if not payload.get("tools"):
                return dict(ok=True, content="A local project.")
            name = payload["tools"][0]["function"]["name"]
            if name == "choose_executor":
                return await self.model(ctx, payload)
            if name == "record_plan":
                self.plans += 1
            actions = [dict(action="read", task="index.md")]
            if self.plans > 1:
                actions.append(dict(action="answer", task="Report the finding"))
            args = {"clarify": dict(answer="Check the project identity."),
                    "record_remember": dict(question="Do we have the evidence?", lesson="Reuse the read."),
                    "record_delivery": dict(extension="TEXT_REPLY", unit="reply", minimum=1, method="How to report?"),
                    "record_orient": dict(path="NONE"),
                    "record_understand": dict(goal=self.task, criteria="identity", gap="source", file=False),
                    "record_plan": dict(actions=actions),
                    "record_review": dict(satisfied=True, evidence="Observed index.md")}[name]
            return dict(ok=True, tool_calls=[dict(function=dict(name=name, arguments=args))])

        self.ctx.api.substitute("exec.run", host)
        self.ctx.api.substitute("llm.chat", model)
        row = self.submit(project)
        self.assertEqual(row["meta"]["role_state"], "completed", row["summary"])
        self.assertEqual(self.read_count, 2)
        self.assertEqual(self.plans, 2)

    def test_learning_continues_while_work_changes(self):
        self.delay = 5
        self.enable_learning("long-learning", True)
        row = self.submit("long-learning")
        self.assertEqual(self.plans, 6)
        self.assertEqual(row["meta"]["role_state"], "completed", row["summary"])
        self.assertFalse(any(n.get("action") == "recover" for n in row["todos"]))

    def test_cycle_is_rejected_before_any_side_effect(self):
        self.work[0]["after"] = ["second"]
        self.work[1]["after"] = ["first"]
        row = self.submit("cyclic-wait")
        self.assertIn("Circular wait", row["summary"])
        self.assertFalse(self.calls)
        self.assertTrue(any("P.replay" in m["messages"][0]["content"] for m in self.requests))

    def test_forward_dependency_can_run(self):
        self.work[0]["after"] = ["second"]
        self.work[1]["after"] = []
        self.work = [dict(item, mode="answer") for item in self.work]
        row = self.submit("forward-dependency")
        self.assertEqual(row["meta"]["role_state"], "completed", row["summary"])
        done = [m["todo"] for m in row["messages"] if m.get("todo", "").endswith("/result")]
        self.assertEqual(done, ["todo/work/second/result", "todo/work/first/result"])

    def test_one_slot_releases_parent_and_trusts_read(self):
        path = self.root / "agent/todos/execution.yaml"
        previous = path.read_bytes()
        policy = yaml.safe_load(previous)
        path.write_text(json.dumps(dict(policy, workers=1)), encoding="utf8")
        self.addCleanup(path.write_bytes, previous)
        self.work[1]["after"] = ["first"]
        self.delegate = {"inspect"}
        row = self.submit("one-slot")
        self.assertEqual(row["meta"]["role_state"], "completed", row["summary"])
        workers = [n for n in row["todos"] if n["kind"] == "worker"]
        self.assertEqual(len(workers), 2)
        self.assertEqual(len(self.calls), 2)
        self.assertTrue(all(n["handoff_loop"] and n["recalled"]["question"]["id"] == "P.replay"
                            for n in workers))
        for n in row["todos"]:
            self.assertEqual(n["dispatch"]["question"]["id"], "P.delegate")
            if n["kind"] == "inspect":
                self.assertEqual(n["result"]["observation"], "Extracted fact")
                self.assertNotIn("evidence Read", str(n["result"]))
        self.assertNotIn("evidence Read", row["summary"])

    def test_retrieve_questions_without_special_intake(self):
        self.task = "Explain mobile button alignment and clipping."
        self.work = [dict(id="label", task="Explain padding and alignment", mode="answer")]
        row = self.submit("ordinary-intake", tool_access="none")
        self.assertEqual(row["meta"]["role_state"], "completed", row["summary"])
        selected = row["meta"]["topics"]["questions"]
        self.assertTrue({"P.fit", "P.alignment", "P.visibility"}.issubset(selected))
        self.assertFalse(any("role" in n for n in row["todos"]))
        self.assertTrue(all(n.get("result") for n in row["todos"] if n["kind"] == "question"))
        self.assertFalse(self.calls)

    def test_retrieved_workflow_requires_real_evidence(self):
        self.task = "Verify the build"
        self.work = [dict(id="build", task=self.task, mode="workflow")]

        async def transition(ctx, payload):
            self.calls.append(payload)
            return dict(stage_approved=True, stage="done", stage_actions=[], summary="No tools ran",
                        wire_path=f"wire/{payload['session']['id']}/1.jsonl", wire_text='{"id":"workflow"}\n')

        self.ctx.api.substitute("react.run", transition)
        row = self.submit("verify-evidence")
        self.assertEqual(len(self.calls), 1, row["summary"])
        self.assertEqual(self.calls[0]["stage_contract"]["initial"], "verify")
        self.assertEqual(row["meta"]["role_state"], "blocked", row["summary"])
        wire = self.root / "agent/logs/wire" / row["id"] / "1.jsonl"
        self.assertEqual(json.loads(wire.read_text(encoding="utf8")), {"id": "workflow"})

    def test_approved_procedure_uses_only_bound_tools(self):
        project = "approved-procedure"
        cfg = self.root / "agent/todos/bindings.yaml"
        installed = self.root / "agent/library/skills.yaml"
        for path in (cfg, installed):
            if path.exists():
                self.addCleanup(path.write_bytes, path.read_bytes())
            else:
                self.addCleanup(path.unlink, missing_ok=True)
        cfg.write_text(json.dumps(dict(project=project, procedures=["extract"])), encoding="utf8")
        procedure = dict(states=[dict(id="extract", desc="Read", next=["done"]),
                                 dict(id="done", terminal=True)], checks=[], must_dos=[], forbidden=[])
        record = dict(status="enabled", triggers=["extract facts"], procedure=procedure, tools=["repo_read"])
        installed.write_text(json.dumps(dict(extract=record)), encoding="utf8")
        self.task = "Extract facts"
        self.work = [dict(id="facts", task=self.task, mode="workflow", after=["P.closure"])]

        async def transition(ctx, payload):
            self.calls.append(payload)
            return dict(stage_approved=True, stage="done", stage_actions=["repo_read"], summary="Fact")

        self.ctx.api.substitute("react.run", transition)
        row = self.submit(project)
        self.assertEqual(row["meta"]["role_state"], "completed", row["summary"])
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.calls[0]["stage_contract"]["initial"], "extract")
        self.assertEqual([t["name"] for t in self.calls[0]["tools"]], ["repo_read"])

    def test_many_assignments_share_a_bounded_pool(self):
        self.work = [dict(id="part" + str(i), task="Explain item " + str(i), mode="answer")
                     for i in range(20)]
        self.delegate = {"result"}
        active = 0
        peak = 0

        async def observe(ctx, payload):
            nonlocal active, peak
            active += 1
            peak = max(peak, active)
            try:
                await asyncio.sleep(.01)
                return await self.model(ctx, payload)
            finally:
                active -= 1

        self.ctx.api.substitute("llm.chat", observe)
        row = self.submit("many-branches", tool_access="none")
        self.assertEqual(row["meta"]["role_state"], "completed", row["summary"])
        self.assertEqual(len([n for n in row["todos"] if n["kind"] == "worker"]), 20)
        self.assertGreater(peak, 1)
        self.assertLessEqual(peak, 4)

    def test_unknown_dependency_blocks_before_work(self):
        self.work[0]["after"] = ["reviewer"]
        row = self.submit("invalid-dependency")
        self.assertEqual(row["meta"]["blocked"]["stage"], "todo/decide")
        self.assertFalse(self.calls)

    def test_task_waits_for_declared_dependency(self):
        self.work[1].update(after=["first"])
        row = self.submit("repeat-discipline")
        self.assertEqual(row["meta"]["role_state"], "completed", row["summary"])
        self.assertEqual([e[0] for e in self.events], ["start", "end", "start", "end"])
        self.assertEqual(len({n["id"] for n in row["todos"]}), len(row["todos"]))
        self.assertEqual(len(self.calls), 2)

    def test_explicit_no_tool_access_rejects_model_proposals(self):
        row = self.submit("no-tool-access", tool_access="none")
        self.assertEqual(row["meta"]["blocked"]["stage"], "todo/decide")
        self.assertEqual(row["todos"][-1]["attempts"], 3)
        self.assertIn("only answer", row["summary"])
        self.assertEqual(self.calls, [])

    def test_missing_nested_receipt_stops_review(self):
        self.work = [self.work[0]]

        async def missing(ctx, payload):
            return dict(ok=True, result=dict(exists=False))

        self.ctx.api.substitute("tools.execute", missing)
        row = self.submit("missing-receipt")
        blocked = next(n for n in row["todos"] if n["status"] == "blocked")
        self.assertEqual(blocked["kind"], "inspect")
        self.assertIn("Check the path", blocked["failed_reads"][0]["error"])
        self.assertEqual(row["todos"][-1]["status"], "pending")

    def test_answer_only_has_no_action_or_execution(self):
        self.work = [dict(id="direct", task="Explain the risk", mode="answer")]
        row = self.submit("answer-only", tool_access="none")
        self.assertEqual(row["meta"]["role_state"], "completed", row["summary"])
        self.assertNotIn("role", row["todos"][2]["result"][0])
        self.assertEqual(len(row["todos"][2]["result"]), 1)
        self.assertEqual([n["kind"] for n in row["todos"]],
                         ["question", "question", "decide", "result", "review"])
        self.assertFalse(self.calls)

    def bind(self, project):
        self.url = "https://example.org/source"
        self.effects = []
        self.task = "Investigate the root cause of a runtime failure in the working directory."
        self.skills = ["root-cause", "web-search", "presentations"]
        config = dict(project=project, enabled=self.skills, tools=["compose", "web_search"],
                      commands={"web_search": ["trusted-search"]})
        (self.root / "agent/todos/bindings.yaml").write_text(json.dumps(config), encoding="utf8")
        self.ctx.api.substitute("exec.run", self.search)

    async def search(self, ctx, payload):
        self.effects.append(payload)
        data = json.loads(payload["stdin"])
        receipt = dict(input_sha256=data["input_sha256"], ok=True,
                       items=[dict(title="Source", url="https://example.org/source")])
        return dict(ok=True, out=json.dumps(receipt), code=0)

    def test_retrieval_adds_reviewed_question_before_action(self):
        self.bind("skill-cause")
        row = self.submit("skill-cause", skills=dict(allow=self.skills), tool_access="none")
        self.assertEqual(row["meta"]["role_state"], "completed", row["summary"])
        hit = row["meta"]["retrieval"]
        self.assertEqual(hit["skill"]["id"], "root-cause")
        self.assertIn("P.context-path", [item["id"] for item in hit["related"]])
        confirmation = next(r for r in self.requests if r.get("tools")
                            and r["tools"][0]["function"]["name"] == "choose_procedure")
        self.assertIn("expected workspace", confirmation["messages"][0]["content"])
        self.assertIn("expected workspace", self.requests[-1]["messages"][0]["content"])
        self.assertFalse(self.effects)
        self.assertFalse(row["todos"][-1]["result"]["verified"])
        self.assertEqual(row["todos"][-1]["result"]["reported_input"], self.task)

    def test_complete_series_survives_small_retrieval_window(self):
        self.bind("interview")
        path = self.root / "agent/todos/bindings.yaml"
        cfg = json.loads(path.read_bytes())
        cfg["sources"] = dict(chapters=[dict(evidence=dict(code="def example_entry(): pass"))])
        cfg["inquiry"] = dict(domains=["testing"], requested=["P.failure"], records=[
            dict(id=f"I.{i}", ask=f"Does observation {i} apply?", raised_while="Evidence test",
                 domains=["testing"], kind="bool", **({"when": [f"I.{i - 1}", True]} if i in (1, 3) else {}))
            for i in range(201)])
        path.write_text(json.dumps(cfg), encoding="utf8")
        self.timeout = 240
        row = self.submit("interview", skills=dict(allow=self.skills), tool_access="none")
        self.assertEqual(row["meta"]["role_state"], "completed", row["summary"])
        nodes = [n for n in row["todos"] if n.get("question")]
        ids = [n["question"]["id"] for n in nodes]
        self.assertEqual(ids, row["meta"]["retrieval"]["series"]["ids"])
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(set(f"I.{i}" for i in range(201)) <= set(ids))
        self.assertEqual(nodes[ids.index("I.1")]["result"]["decision"], "not_applicable")
        self.assertEqual(nodes[ids.index("I.0")]["result"]["basis"], ("example_entry " * 70).strip())
        self.assertEqual(nodes[ids.index("I.3")]["result"]["decision"], "no")
        calls = [(r["tools"][0]["function"]["name"], json.loads(r["messages"][0]["content"]))
                 for r in self.requests if r.get("tools")]
        answered = [p for name, p in calls if name == "answer_question"]
        self.assertEqual([p["question"]["id"] for p in answered], [key for key in ids if key != "I.1"])
        self.assertTrue(all("example_entry" in p["evidence"]["code"] for p in answered))
        self.assertTrue(all(len(p["replies"]) <= 8 for name, p in calls if name == "combine_answers"))
        self.assertIn("Runtime result unknown.", calls[-1][1]["interview"]["unresolved"])
        self.assertFalse(self.effects)

    def test_self_inquiry_keeps_the_request_and_revises_its_own_list(self):
        directory = self.root / "agent/todos"
        seed = dict(id="P.001", ask="Check the goal.", raised_while="Self-inquiry")
        for name, value in (("questions", dict(questions=[seed])),
                            ("execution", dict(workers=1, self_inquiry=True, questions=["P.001"],
                                               inquiry_format="Return an updated list."))):
            path = directory / (name + ".yaml")
            self.addCleanup(path.write_bytes, path.read_bytes())
            path.write_text(json.dumps(value), encoding="utf8")
        states = []
        replies = [["a", "b"], ["a.1", "b"], ["b"], []]

        async def model(ctx, payload):
            system, = payload["messages"]
            self.assertEqual(system["role"], "system")
            state = json.loads(system["content"].split("\n", 1)[1])
            self.assertEqual(set(state), {"goal", "current", "agenda"})
            self.assertEqual(state["goal"], self.task)
            self.assertEqual(state["agenda"], replies[len(states)-1] if states else [seed["ask"]])
            args = dict(result=state["current"], todos=replies[len(states)])
            states.append(state)
            return dict(ok=True, tool_calls=[dict(function=dict(name="self_inquiry", arguments=args))])

        self.ctx.api.substitute("llm.chat", model)
        row = self.submit("self-inquiry")
        self.assertEqual(row["meta"]["role_state"], "completed", row["summary"])
        self.assertEqual([s["current"] for s in states], [seed["ask"], "a", "a.1", "b"])
        self.assertEqual([n["result"]["todos"] for n in row["todos"]], replies)
        self.assertFalse(self.calls)

    def test_interview_collects_registered_tool_receipts(self):
        self.bind("practice")
        self.work[1]["after"] = ["first"]
        self.timeout = 60
        path = self.root / "agent/todos/bindings.yaml"
        cfg = json.loads(path.read_bytes())
        cfg["sources"] = dict(chapters=[dict(evidence=dict(file="sample.py"))])
        cfg["inquiry"] = dict(domains=[], requested=["P.failure"], records=[], sections=["first", "last"])
        path.write_text(json.dumps(cfg), encoding="utf8")
        bank_path = self.root / "agent/todos/questions.yaml"
        bank = yaml.safe_load(bank_path.read_bytes())
        for key, file in (("here", "sample.py"), ("elsewhere", "other.py")):
            bank["questions"].append(dict(id=key, target_file=file, origin_ticket="prior", applies_to=["root-cause"],
                                          ask="Investigate the runtime failure?", raised_while="Check the working directory"))
        bank_path.write_text(json.dumps(bank), encoding="utf8")
        row = self.submit("practice", skills=dict(allow=self.skills), tool_access="read")
        self.assertEqual(row["meta"]["role_state"], "completed", row["summary"])
        ids = row["meta"]["retrieval"]["series"]["ids"]
        self.assertIn("here", ids)
        self.assertNotIn("elsewhere", ids)
        self.assertEqual([t["ordinal"] for t in row["todos"] if t["kind"] == "section"], [0, 1])
        self.assertEqual(len(self.calls), 1)
        probes = [t["result"] for t in row["todos"] if t["kind"] == "practice"]
        self.assertEqual([p["status"] for p in probes], ["returned", "finished"])
        evidence = json.loads(self.requests[-1]["messages"][0]["content"])["tool_evidence"]
        self.assertEqual(evidence["recent"][0]["digest"], probes[0]["result_sha256"])
        self.assertEqual(evidence["recent"][0]["code"], 0)
        self.assertIn("evidence sample.py", evidence["recent"][0]["output"])

    def test_exact_title_uses_provider_metadata(self):
        self.bind("skill-title")
        self.task = "Search the web for this paper"
        row = self.submit("skill-title", skills=dict(allow=self.skills, public_query="SOURCE!"))
        result = row["todos"][-1]["result"]
        self.assertTrue(result["exact_title_match"])
        self.assertEqual(result["title"], "Source")
        self.assertEqual(result["url"], self.url)

    def test_skill_no_match_blocks_without_fallback(self):
        self.bind("skill-mismatch")
        row = self.submit("skill-mismatch", skills=dict(allow=["web-search"]))
        self.assertIn("No matching procedure", row["summary"])
        self.assertFalse(self.effects)

    def test_retrieval_cannot_override_no_tools(self):
        self.bind("skill-access")
        self.task = "Search the web"
        row = self.submit("skill-access", skills=dict(allow=self.skills, public_query="public"), tool_access="none")
        self.assertEqual(row["meta"]["role_state"], "blocked")
        self.assertFalse(self.effects)

    def test_skill_citations_are_bound_to_retrieved_results(self):
        self.bind("skill-link")
        self.url = "https://example.org/invented"
        self.task = "Search the web for public references"
        row = self.submit("skill-link", skills=dict(allow=self.skills, public_query="public"))
        self.assertIn("Cite a URL", row["summary"])
        self.assertEqual(len(self.effects), 1)
        self.assertEqual(self.effects[0]["argv"], ["trusted-search"])
        self.assertEqual(json.loads(self.effects[0]["stdin"])["query"], "public")

    def test_missing_sources_block_before_export(self):
        self.bind("skill-coverage")
        self.task = "Create a PowerPoint presentation"
        row = self.submit("skill-coverage", skills=dict(allow=self.skills, minimum=20))
        self.assertIn("source pack", row["summary"])
        self.assertFalse(self.effects)

class InquiryToolTest(TicketCase):
    task = "Consider my goal"

    def setUp(self):
        self.ctx.cfg.setdefault("api", {})["internal_call_mode"] = "enforce"
        directory = self.root / "agent/todos"
        seed = dict(id="P.001", ask="Root", raised_while="Self-inquiry")
        for name, value in (("questions", dict(questions=[seed])),
                            ("execution", dict(workers=2, self_inquiry=True, inquiry_tree=True, questions=["P.001"]))):
            path = directory / (name + ".yaml")
            self.addCleanup(path.write_bytes, path.read_bytes())
            path.write_text(json.dumps(value), encoding="utf8")
        self.requests = []
        self.replies = {}
        self.ctx.api.substitute("net.request_stream", self.model)

    async def model(self, ctx, request):
        payload = json.loads(request["body"])
        self.assertNotIn("format", payload)
        self.assertNotIn("response_format", payload)
        self.assertNotIn("think", payload)
        system = payload["messages"][0]
        self.assertEqual(system["role"], "system")
        self.assertNotIn("background only", system["content"])
        state = json.loads(system["content"].splitlines()[1])
        if state["current"] == "Root":
            expected = dict(goal=self.task, current="Root")
            if "resume" in state:
                expected["resume"] = self.expected_resume
            self.assertEqual(state, expected)
        self.assertNotIn("tool_choice", payload)
        self.requests.append(payload)
        if payload["messages"][-1]["role"] == "user":
            delta = self.replies["followup"]
        elif len(payload["messages"]) == 1:
            delta = self.replies[state["current"]]
        else:
            self.assertEqual(payload["messages"][-1]["role"], "tool")
            delta = dict(content="Received the tool observation.")
        finish = "tool_calls" if delta.get("tool_calls") else "stop"
        if not delta:
            finish = "length"
        event = dict(choices=[dict(index=0, delta=delta, finish_reason=finish)])
        return dict(ok=True, status=200, headers={}, items=[event], raw="data: " + json.dumps(event))

    def archived_turn(self, node):
        pointers = [m["wire"] for m in node["calls"][-1]["messages"] if m.get("wire")]
        self.assertTrue(pointers)
        ref, = {p["ref"] for p in pointers}
        path = self.root / "agent/logs" / ref
        self.assertTrue(path.is_file(), ref)
        entries = [json.loads(line) for line in path.read_text(encoding="utf8").splitlines()]
        self.assertEqual([e["id"] for e in entries], [p["id"] for p in pointers])
        self.assertEqual([json.loads(e["wire"]["request"]) for e in entries], self.requests)
        return [json.loads(e["wire"]["response"].removeprefix("data: "))["choices"][0] for e in entries]

    def test_empty_reply_preserves_the_wire_before_blocking(self):
        self.replies["Root"] = {}
        row = self.submit("inquiry-wire-empty")
        self.assertEqual(row["meta"]["role_state"], "blocked")
        node, = row["todos"]
        response, = self.archived_turn(node)
        self.assertEqual(response, dict(index=0, delta={}, finish_reason="length"))

    def test_partial_length_reply_is_not_a_completed_delivery(self):
        async def model(ctx, request):
            event = dict(choices=[dict(index=0, delta=dict(content="Half an answer"), finish_reason="length")])
            return dict(ok=True, status=200, headers={}, items=[event], raw="data: " + json.dumps(event))

        self.ctx.api.substitute("net.request_stream", model)
        row = self.submit("partial-length")
        self.assertEqual(row["meta"]["role_state"], "blocked")
        node, = row["todos"]
        self.assertIn("incomplete_reply", node["error"])
        self.assertEqual(node["calls"][0]["messages"][-1]["content"], "Half an answer")

    def test_large_input_delegation_and_join(self):
        self.task = "A" * 1000000 + "β\nTail"
        requests = []

        async def model(ctx, request):
            messages = json.loads(request["body"])["messages"]
            requests.append(messages)
            state = json.loads(messages[0]["content"].splitlines()[1])

            def invoke(name, **args):
                return dict(tool_calls=[dict(index=0, id="op-" + str(len(requests)), type="function",
                    function=dict(name=name, arguments=json.dumps(args)))])

            if state["current"] == "Root" and "resume" not in state:
                if len(messages) == 1:
                    delta = invoke("todo", action="add", text="Inspect", source="goal", offset=1000000, limit=2)
                else:
                    delta = invoke("context", action="join")
            elif state["current"] == "Inspect":
                if len(messages) == 1:
                    delta = invoke("context", action="read", source="input")
                else:
                    delta = dict(content=json.loads(messages[-1]["content"])["text"])
            elif len(messages) == 1:
                delta = invoke("context", action="read", source=state["resume"]["results"][0]["source"])
            else:
                delta = dict(content='{"summary":"literal text"}')
            event = dict(choices=[dict(index=0, delta=delta, finish_reason="tool_calls" if delta.get("tool_calls") else "stop")])
            return dict(ok=True, status=200, headers={}, items=[event], raw="data: " + json.dumps(event))

        self.ctx.api.substitute("net.request_stream", model)
        row = self.submit("context-join")
        self.assertEqual(row["meta"]["role_state"], "completed", row["summary"])
        parent, child = row["todos"]
        self.assertEqual(parent["attempts"], 2)
        self.assertEqual(parent["result"]["result"], '{"summary":"literal text"}')
        self.assertEqual(child["result"]["result"], "β\n")
        self.assertEqual(json.loads(requests[-1][-1]["content"])["text"], "β\n")
        self.assertNotIn("A" * 100, str(requests))
        self.assertNotIn("Tail", str(requests))
        self.assertNotIn("goal", child["sources"])

    def test_large_observation_survives_an_explicit_handoff(self):
        self.task = "H" * 9000
        requests = []

        async def model(ctx, request):
            messages = json.loads(request["body"])["messages"]
            requests.append(messages)
            state = json.loads(messages[0]["content"].splitlines()[1])
            if len(requests) == 1:
                args = dict(action="read", source="goal", limit=9000)
            elif len(requests) == 2:
                ref = json.loads(messages[-1]["content"])
                args = dict(action="handoff", note=ref["source"])
            elif len(requests) == 3:
                args = dict(action="read", source=state["resume"]["note"], limit=30)
            else:
                args = None
            if args:
                fn = dict(name="context", arguments=json.dumps(args))
                delta = dict(tool_calls=[dict(index=0, id=str(len(requests)), type="function", function=fn)])
            else:
                delta = dict(content=json.loads(messages[-1]["content"])["text"])
            event = dict(choices=[dict(index=0, delta=delta, finish_reason="tool_calls" if args else "stop")])
            return dict(ok=True, status=200, headers={}, items=[event], raw="data: " + json.dumps(event))

        self.ctx.api.substitute("net.request_stream", model)
        row = self.submit("context-handoff")
        self.assertEqual(row["meta"]["role_state"], "completed", row["summary"])
        node, = row["todos"]
        self.assertEqual(node["attempts"], 2)
        self.assertEqual(len(requests[2]), 1)
        self.assertNotIn("H" * 100, str(requests))
        self.assertEqual(len(node["result"]["result"]), 30)
        self.assertIn(json.loads(requests[1][-1]["content"])["source"], node["sources"])

    def test_handoff_names_the_latest_followup_without_replaying_history(self):
        self.replies["Root"] = dict(content="Initial answer")
        initial = self.submit("context-followup")
        fn = dict(name="context", arguments=json.dumps(dict(action="handoff")))
        self.replies["followup"] = dict(tool_calls=[dict(index=0, id="transfer", type="function", function=fn)])
        self.replies["Root"] = dict(content="Resumed")
        self.expected_resume = dict(note="", results=[],
                                    latest_request=dict(source="user/1", bytes=18, chars=18, lines=1))
        updated = self.followup(initial, "My amended request")
        system, = self.requests[-1]["messages"]
        self.assertNotIn("Initial answer", system["content"])
        resume = json.loads(system["content"].splitlines()[1])["resume"]
        entry = updated["todos"][0]["sources"][resume["latest_request"]["source"]]
        path = self.root / "agent/logs/context" / (entry["digest"] + ".json")
        self.assertEqual(json.loads(path.read_bytes())["text"], "My amended request")

    def test_window_pressure_keeps_tool_pairs_recoverable(self):
        requests = []
        llm = self.ctx.cfg["llm"]
        before = dict(llm)
        self.addCleanup(llm.update, before)
        self.addCleanup(llm.clear)
        llm["context_length"] = 8192

        async def model(ctx, request):
            messages = json.loads(request["body"])["messages"]
            requests.append(messages)
            turn = len(requests)
            if turn <= 2:
                fn = dict(name="context", arguments=json.dumps(dict(action="status")))
                delta = dict(tool_calls=[dict(index=0, id="c" + str(turn), type="function", function=fn)])
            else:
                delta = dict(content="Done")
            usage = dict(prompt_tokens=7800 if turn == 2 else 250, completion_tokens=200)
            event = dict(usage=usage, choices=[dict(index=0, delta=delta,
                         finish_reason="tool_calls" if turn <= 2 else "stop")])
            return dict(ok=True, status=200, headers={}, items=[event], raw="data: " + json.dumps(event))

        self.ctx.api.substitute("net.request_stream", model)
        row = self.submit("context-pressure")
        self.assertEqual(row["meta"]["role_state"], "completed", row["summary"])
        node, = row["todos"]
        self.assertEqual([m["tool_call_id"] for m in requests[-1] if m["role"] == "tool"], ["c2"])
        self.assertEqual(json.loads(requests[-1][-1]["content"])["remaining_at_last_completion"], 192)
        ref = json.loads(requests[-1][-3]["content"])["source"]
        path = self.root / "agent/logs/context" / (node["sources"][ref]["digest"] + ".json")
        call, reply = json.loads(json.loads(path.read_bytes())["text"])
        self.assertEqual(call["tool_calls"][0]["id"], "c1")
        self.assertEqual(reply["tool_call_id"], "c1")

    def call_add(self, text, **extra):
        args = dict(action="add", text=text, **extra)
        return dict(type="function", id="call-" + text, function=dict(name="todo", arguments=json.dumps(args)))

    def followup(self, row, text):
        writes = len(row["messages"])
        sent = self.demand("ticket-message", id=row["ticket"], text=text)
        self.assertTrue(sent["result"]["ok"], sent)
        deadline = time.monotonic() + 12
        while time.monotonic() < deadline:
            rec = self.demand("session-get", id=row["id"])["result"]
            if len(rec["messages"]) >= writes + 2 and rec["meta"]["role_state"] in ("completed", "blocked"):
                self.assertEqual(rec["meta"]["role_state"], "completed", rec["summary"])
                return rec
            time.sleep(.05)
        self.fail("Missing follow-up answer")

    def test_resume_in_place_preserves_repeated_replies_and_answers(self):
        self.replies["Root"] = dict(content="My first proposal")
        row = self.submit("same-node")
        self.replies["followup"] = dict(content="My second proposal")
        row = self.followup(row, "Decide")
        self.replies["followup"] = dict(content="Done")
        row = self.followup(row, "Decide")
        node, = row["todos"]
        self.assertEqual(node["attempts"], 3)
        self.assertEqual([c["dialogue_length"] for c in node["calls"]], [0, 2, 4])
        refs = [c["messages"][0]["wire"]["ref"] for c in node["calls"]]
        self.assertEqual(len(set(refs)), 3)
        paths = [self.root / "agent/logs" / ref for ref in refs]
        for path in paths:
            self.assertTrue(path.is_file(), path)
        self.assertEqual(row["meta"]["request"], self.task)
        self.assertNotIn("previous_plans", row["meta"])
        self.assertEqual(self.requests[-1]["messages"][1:], [
            dict(role="assistant", content="My first proposal"), dict(role="user", content="Decide"),
            dict(role="assistant", content="My second proposal"), dict(role="user", content="Decide")])

    def test_parent_selects_context_for_equal_child_tasks(self):
        self.replies["Root"] = dict(tool_calls=[dict(self.call_add("a", include_goal=True), index=0),
                                                dict(self.call_add("b"), index=1)])
        self.replies["a"] = dict(tool_calls=[self.call_add("same", context="Source A", include_goal=True)])
        self.replies["b"] = dict(tool_calls=[self.call_add("same", context="Source B")])
        self.replies["same"] = dict(content="Answer")
        row = self.submit("handoff")
        self.assertEqual(row["meta"]["role_state"], "completed", row["summary"])
        views = [json.loads(p["messages"][0]["content"].splitlines()[1]) for p in self.requests
                 if len(p["messages"]) == 1]
        self.assertCountEqual(views, [dict(goal=self.task, current="Root"),
                                      dict(current="a", goal=self.task), dict(current="b"),
                                      dict(current="same", context="Source A", goal=self.task),
                                      dict(current="same", context="Source B")])
        last = row["messages"][-1]["todo"]
        prior = row["messages"][-1]["content"].split("\n", 1)[1]
        self.replies["followup"] = dict(content="Done")
        row = self.followup(row, "Continue here")
        self.assertEqual(row["messages"][-1]["todo"], last)
        self.assertEqual(self.requests[-1]["messages"][1:],
                         [dict(role="assistant", content=prior), dict(role="user", content="Continue here")])
        self.assertEqual(len(row["todos"]), 5)

    def test_inquiry_tree_visits_siblings_and_keeps_back_references(self):
        children = {"Root": ["a", "b"], "a": ["a.1", "a.2"], "b": ["a.1"], "a.1": ["a"], "a.2": []}
        for task, items in children.items():
            calls = [dict(self.call_add(t), index=i) for i, t in enumerate(items)]
            self.replies[task] = dict(content="" if items else "Done", tool_calls=calls)
        row = self.submit("inquiry-tree")
        self.assertEqual(row["meta"]["role_state"], "completed", row["summary"])
        self.assertEqual(sum(len(q["messages"]) == 1 for q in self.requests), len(children))
        index = {n["id"]: n["text"] for n in row["todos"]}
        self.assertCountEqual(index.values(), children)
        for n in row["todos"]:
            self.assertEqual([index[k] for k in n["branches"]], children[n["text"]])
            self.assertEqual([r["target"] for r in n["result"]["receipts"]], n["branches"])
            self.assertCountEqual(n["calls"][0]["offered"],
                                  [t["name"] for t in self.demand("position-tools", project=row["project"])["result"]["items"]])
        stale = self.demand("todo-write", session=row["id"], action="add", tool="todo", text="late",
                            source_node="inquiry/0", source_attempt=1)
        self.assertFalse(stale["ok"])

    def test_prose_does_not_create_work(self):
        body = json.dumps(dict(result="Plan", todos=["not a tool call"]))
        self.replies["Root"] = dict(content=body)
        row = self.submit("inquiry-text")
        self.assertEqual(row["meta"]["role_state"], "completed", row["summary"])
        node, = row["todos"]
        self.assertEqual(node["result"], dict(result=body, receipts=[]))
        self.assertEqual(node["calls"][0]["tool"], "")
        names = {t["function"]["name"] for t in self.requests[0]["tools"]}
        self.assertTrue({"todo", "shell", "repo_read", "artifact_write"} <= names)

    def test_no_access_blocks_an_unoffered_call(self):
        self.replies["Root"] = dict(tool_calls=[self.call_add("unavailable")])
        row = self.submit("inquiry-disabled", tool_access="none")
        self.assertNotIn("todo", [t["function"]["name"] for t in self.requests[0].get("tools", [])])
        self.assertEqual(row["meta"]["role_state"], "blocked")
        self.assertEqual(len(row["todos"]), 1)

    def test_inquiry_runs_a_project_tool_and_reads_its_observation(self):
        entry = dict(index=0, type="function", id="call-read",
                     function=dict(name="repo_read", arguments=json.dumps(dict(argv=["pwd"]))))
        self.replies["Root"] = dict(tool_calls=[entry])
        row = self.submit("inquiry-read")
        self.assertEqual(row["meta"]["role_state"], "completed", row["summary"])
        first, second = self.requests
        self.assertIn("repo_read", [t["function"]["name"] for t in first["tools"]])
        observation = second["messages"][-1]
        self.assertEqual(observation["tool_call_id"], "call-read")
        output = json.loads(observation["content"])
        self.assertTrue(output.get("ok"), output)
        self.assertTrue(output["out"].strip())
        node, = row["todos"]
        self.assertEqual(node["result"]["result"], "Received the tool observation.")
        first_reply, last_reply = self.archived_turn(node)
        self.assertEqual(first_reply["delta"]["tool_calls"], [entry])
        self.assertEqual(last_reply["delta"]["content"], node["result"]["result"])

    def label_setup(self, *replies):
        cfg = self.ctx.cfg["todos"]
        self.addCleanup(cfg.update, dict(cfg))
        cfg.update(label_inquiry=True)

        def clean():
            for path in (self.root / "agent/todos").glob("label-*"):
                if path.is_file():
                    path.unlink()
        self.addCleanup(clean)
        self.queue = list(replies)
        self.routing = []

        async def reply(ctx, request):
            payload = json.loads(request["body"])
            name = payload["tools"][0]["function"]["name"]
            if name in ("build_tree", "select_labels"):
                data = json.loads(payload["messages"][-1]["content"])
                self.routing.append(data)
                if name == "build_tree":
                    args = dict(entries=[dict(path=["A", "X"], question=data["questions"][0]),
                                         dict(path=["B", "Y"], question="Other?")])
                else:
                    text = data["event"]["text"]
                    select = dict(Insight=["A", "B"], Familiar=["C"], Invalid=["Z"])
                    chosen = select.get(text, ["A"] if data["event"]["role"] == "tool" else [])
                    args = dict(labels=data["labels"] if data["path"] else chosen)
                    if not args["labels"]:
                        self.assertIn("no_match", [tool["function"]["name"] for tool in payload["tools"]])
                        name, args = "no_match", {}
                delta = dict(tool_calls=[dict(index=0, type="function", id="route",
                             function=dict(name=name, arguments=json.dumps(args)))])
            else:
                self.requests.append(payload)
                delta = self.queue.pop(0)
            reason = "tool_calls" if delta.get("tool_calls") else "stop"
            return dict(ok=True, status=200, headers={}, items=[
                dict(choices=[dict(index=0, delta=delta, finish_reason=reason)])])

        self.ctx.api.substitute("net.request_stream", reply)

    def rag(self, action, **fields):
        return self.call("tools.execute", dict(name="rag", args=dict(action=action, **fields),
                                               session=dict(ticket="other-ticket")))

    def intent(self, name, intent):
        return dict(tool_calls=[dict(index=0, type="function", id="want-" + name,
                    function=dict(name=name, arguments=json.dumps(dict(intent=intent))))])

    def test_label_final_reopens_once_and_transfers_a_question(self):
        save = dict(action="save", question="What changed?", path=["C", "Z"],
                    tree=[dict(id="child", question="Which input changed?")])
        entry = dict(index=0, type="function", id="call-learn",
                     function=dict(name="rag", arguments=json.dumps(save)))
        self.label_setup(dict(content="Insight"), dict(content="First answer"), dict(content="Second answer"),
                         self.intent("rag", "Save this tree: " + json.dumps(save)), dict(tool_calls=[entry]),
                         dict(content="Insight"), dict(content="Familiar"), dict(content="Input observed"),
                         dict(content="Change observed"), dict(content="Done"))
        first = self.submit("label-learn")
        self.assertEqual(first["meta"]["role_state"], "completed", first["summary"])
        root, a, b, worker = first["todos"]
        self.assertEqual(root["recalls"][0]["roots"], [a["id"], b["id"]])
        self.assertEqual([a["text"], b["text"]], ["Should I write this to RAG?", "Other?"])
        self.assertEqual(worker["operation"]["tool"], "rag")
        self.assertTrue(json.loads(worker["result"]["result"])["ok"])
        self.assertEqual(len(root["recalls"]), 1)
        self.task = "Next goal"
        second = self.submit("label-transfer")
        self.assertEqual(second["meta"]["role_state"], "completed", second["summary"])
        root, question, child = second["todos"]
        self.assertEqual(question["text"], save["question"])
        self.assertEqual(child["text"], save["tree"][0]["question"])
        self.assertEqual(child["parent"], question["id"])
        self.assertEqual(question["outcomes"][0]["source"], "result/" + child["id"])
        self.assertIn("Change observed", self.requests[-1]["messages"][0]["content"])
        self.assertEqual(root["result"]["result"], "Done")
        self.assertEqual([r["ticket"] for r in self.rag("history", path=["C"])["observations"]], [second["ticket"]])

    def test_label_tool_receipt_precedes_next_action(self):
        entry = dict(index=0, type="function", id="call-read",
                     function=dict(name="repo_read", arguments=json.dumps(dict(argv=["pwd"]))))
        self.label_setup(self.intent("repo_read", "Show the working directory"), dict(tool_calls=[entry]),
                         dict(content="Reviewed the receipt"), dict(content="Done"))
        row = self.submit("label-tool")
        self.assertEqual(row["meta"]["role_state"], "completed", row["summary"])
        root, worker, question = row["todos"]
        self.assertEqual(worker["parent"], root["id"])
        self.assertEqual(worker["result"]["tool_call"], "call-read")
        self.assertTrue(json.loads(worker["result"]["result"])["out"].strip())
        self.assertEqual(question["recall"]["trigger"]["call_id"], "call-read")
        self.assertEqual(question["parent"], root["id"])
        self.assertEqual(len(self.requests), 4)
        formatter = self.requests[1]
        self.assertEqual([t["function"]["name"] for t in formatter["tools"]], ["repo_read"])
        self.assertEqual(formatter["messages"][-1]["content"], "Show the working directory")
        self.assertNotIn(self.task, json.dumps(formatter["messages"]))
        self.assertIn("Reviewed the receipt", self.requests[-1]["messages"][0]["content"])
        pointer, = [r for r in self.rag("history")["observations"] if r["role"] == "tool"]
        tool, = self.rag("history", event_id=pointer["event_id"])["observations"]
        self.assertFalse(self.rag("history", event_id="missing")["ok"])
        self.assertEqual(tool["tool"], "repo_read")
        self.assertEqual(tool["goal"], self.task)
        self.assertEqual(tool["hits"][0]["path"], ["A", "X"])

    def test_short_input_grafts_a_whole_tree_and_resumes_each_parent(self):
        self.task = "Familiar"
        self.label_setup(*[dict(content="answer-" + str(i)) for i in range(11)])
        nodes = [dict(id=str(i), question="Q" + str(i)) for i in range(6)]
        nodes += [dict(id="deep", parent="next", question="Deep?"),
                  dict(id="next", parent="3", question="Next?")]
        saved = self.rag("save", question="Expand?", path=["C"], tree=nodes)
        self.assertTrue(saved["ok"], saved)
        self.assertTrue(self.rag("save", question="Revised?", question_id=saved["ids"][0], path=["C"])["ok"])
        row = self.submit("short-input")
        self.assertEqual(row["meta"]["role_state"], "completed", row["summary"])
        self.assertEqual(len(row["todos"]), 10)
        root, group, *rest = row["todos"]
        self.assertEqual(root["branches"], [group["id"]])
        self.assertEqual(group["text"], "Revised?")
        self.assertEqual(len(group["branches"]), 6)
        self.assertEqual(len(group["outcomes"]), 6)
        self.assertEqual(rest[-1]["parent"], rest[-2]["id"])
        self.assertEqual(rest[-2]["parent"], rest[3]["id"])
        self.assertTrue(all(t["status"] == "done" and t["result"]["result"] for t in row["todos"]))
        self.assertEqual(row["messages"][-1]["todo"], root["id"])
        self.assertEqual(len(self.requests), 10)
        for bad in ([dict(id="a", parent="a", question="Loop?")], [dict(id="b", parent="missing", question="Lost?")]):
            self.assertFalse(self.rag("save", path=["C"], question="Bad?", tree=bad)["ok"])
        self.assertEqual(len(self.rag("open", path=["C"])["questions"]), 1)

    def test_worker_cannot_redirect_a_tool_request(self):
        self.label_setup(self.intent("repo_read", "Read the directory"), dict(tool_calls=[self.call_add("wrong")]),
                         dict(content="No read happened"))
        row = self.submit("bound-worker")
        self.assertEqual(row["meta"]["role_state"], "completed", row["summary"])
        root, worker = row["todos"]
        self.assertFalse(json.loads(worker["result"]["result"])["ok"])
        self.assertEqual(root["branches"], [worker["id"]])
        self.assertNotIn("tool_call", worker["result"])

    def test_label_invalid_choice_differs_from_an_empty_choice(self):
        self.label_setup(dict(content="Invalid"))
        row = self.submit("label-invalid")
        self.assertEqual(row["meta"]["role_state"], "completed", row["summary"])
        entry = row["todos"][0]["calls"][0]["messages"][-1]
        self.assertIn("outside", entry["label_error"])
        self.assertEqual(self.routing[-1]["rejected"], ["Z"])
        self.assertEqual(self.routing[-1]["labels"], ["A", "B"])
        self.assertEqual(entry["content"], "Invalid")
        self.assertEqual(len(self.requests), 1)
        key = self.rag("history")["observations"][0]["event_id"]
        first, = self.rag("history", event_id=key)["observations"]
        self.assertEqual(first["decisions"][-1]["selected"], [])
        self.assertFalse(first["error"])

    def test_recursive_label_paths_and_subtree_moves(self):
        self.label_setup()
        path = ["A", "B", "A"] + [str(i) for i in range(12)]
        parent, = self.rag("save", path=path[:1], question="Parent?")["ids"]
        child, = self.rag("save", path=path[:3], question="Child?")["ids"]
        leaf, = self.rag("save", path=path, question="Leaf?")["ids"]
        self.assertEqual(self.rag("open", path=["A"])["labels"], ["B"])
        self.assertEqual(self.rag("open", path=["A"])["questions"], {parent: "Parent?"})
        result = self.call("todos.observe", dict(event=dict(role="tool", text="Inspect", ticket="deep")))
        self.assertEqual(result["error"], "")
        self.assertEqual([h["id"] for h in result["hits"]], [parent, child, leaf])
        self.assertEqual([s["path"] for s in result["decisions"]], [path[:i] for i in range(len(path))])
        self.assertEqual(len(self.rag("history", path=path)["observations"]), 1)
        self.assertTrue(self.rag("move", path=path[:3], destination=["C"])["ok"])
        self.assertEqual(self.rag("open", path=["C"])["questions"], {child: "Child?"})
        dest = ["A", "D", "E", "F"]
        self.assertTrue(self.rag("move", path=["C"], destination=dest)["ok"])
        self.assertEqual(self.rag("open", path=dest + path[3:])["questions"], {leaf: "Leaf?"})
        self.assertFalse(self.rag("save", path=["A", "B", " "], question="Empty?")["ok"])

    def test_label_revision_merge_removal_and_ticket_binding(self):
        self.label_setup()
        self.assertFalse(self.rag("save", path=[], question="Empty?")["ok"])
        entry = self.rag("save", question="What changed?", path=["A", "X"])
        key, = entry["ids"]
        self.assertNotEqual(key, "other-ticket")
        self.assertTrue(self.rag("save", question_id=key, question="Still true?", path=["B", "Y"])["ok"])
        self.rag("save", question="Still true?", path=["A", "Z"])
        self.assertTrue(self.rag("move", path=["B"], destination=["A"])["ok"])
        self.assertEqual(set(self.rag("open", path=["A"])["labels"]), {"Y", "Z"})
        self.assertTrue(self.rag("remove", question_id=key)["ok"])
        self.assertNotIn(key, self.rag("list")["questions"])
        self.assertEqual(self.rag("open", path=["A"])["labels"], ["Z"])

    def test_synthetic_inquiry_is_not_a_todo_call(self):
        args = json.dumps(dict(result="Plan", todos=["not an add"]))
        entry = dict(index=0, type="function", function=dict(name="self_inquiry", arguments=args))
        self.replies["Root"] = dict(tool_calls=[entry])
        row = self.submit("inquiry-synthetic")
        self.assertEqual(row["meta"]["role_state"], "blocked")
        node, = row["todos"]
        self.assertEqual(node["calls"][0]["tool"], "self_inquiry")
        self.assertNotIn("branches", node)

    def test_bad_batch_cannot_redirect_or_partially_commit(self):
        self.replies["Root"] = dict(tool_calls=[dict(self.call_add("first"), index=0),
                                               dict(self.call_add("other", session="elsewhere"), index=1)])
        row = self.submit("inquiry-injection")
        self.assertEqual(row["meta"]["role_state"], "blocked")
        self.assertEqual(len(row["todos"]), 1)
        self.assertIn("action=add", row["summary"])

    def test_learned_path_reaches_a_fresh_ticket(self):
        path = self.root / "agent/todos/tool-labels.yaml"
        self.addCleanup(path.unlink, missing_ok=True)
        self.task = "Learn about reading a repository"
        args = dict(action="save", name="repo_read", labels=["foxglove", "garden log"],
                    path=["Which workspace?", "Is the target a source file?"])
        entry = dict(index=0, type="function", id="write-labels",
                     function=dict(name="tool_labels", arguments=json.dumps(args)))
        self.replies["Root"] = dict(tool_calls=[entry])
        learned = self.submit("label-study")
        self.assertEqual(learned["meta"]["role_state"], "completed", learned["summary"])
        self.assertEqual(yaml.safe_load(path.read_bytes())["tools"]["repo_read"]["ticket"], learned["ticket"])
        self.task = "Look up the foxglove"
        self.replies["Root"] = dict(content="Recalled")
        new = self.submit("label-recall")
        hit, = new["todos"][0]["tool_recall"][0]["hits"]
        self.assertEqual(hit["path"], args["path"])
        self.assertEqual(hit["triggers"], ["foxglove"])
        first = self.requests[-1]["tools"][0]["function"]
        self.assertEqual(first["name"], "repo_read")
        self.assertIn("garden log", first["description"])
        self.assertIn("Is the target a source file?", first["description"])
        self.assertNotIn("Learn about reading a repository", str(self.requests[-1]["messages"]))


class ToolLabelTest(PublicApiCase):
    def setUp(self):
        self.addCleanup((self.root / "agent/todos/tool-labels.yaml").unlink, missing_ok=True)
        self.catalog = self.call("tools.pick", {})["items"]

    def index(self, action, **args):
        return self.call("tools.execute", dict(name="tool_labels", args=dict(action=action, **args),
                                               session=dict(ticket="case")))

    def test_shared_questions_revision_and_expiry(self):
        prefix = ["Where is the object?"]
        for tool in ("repo_read", "artifact_read"):
            result = self.index("save", name=tool, labels=["violet"], path=prefix + [tool + "?"])
            self.assertTrue(result["ok"], result)
        self.assertEqual(self.index("open")["children"], {prefix[0]: 2, "violet": 2})
        self.assertCountEqual(self.index("open", path=["violet"])["tools"], ["repo_read", "artifact_read"])
        self.assertEqual(self.index("open", path=prefix)["children"], {"repo_read?": 1, "artifact_read?": 1})
        self.assertEqual(self.index("open", path=prefix + ["repo_read?"])["tools"], ["repo_read"])
        self.assertEqual(len(self.index("find", query="violet")["hits"]), 2)
        self.assertTrue(self.index("save", name="repo_read", path=["New?"], labels=["saffron"])["ok"])
        self.assertEqual([h["id"] for h in self.index("find", query="violet")["hits"]], ["artifact_read"])
        self.assertTrue(self.index("remove", name="artifact_read")["ok"])
        self.assertEqual(self.index("pending")["learned"], 1)
        record = next(t for t in self.catalog if t["name"] == "repo_read")
        for available in ([], [dict(record, desc="Changed")], [dict(record, params=[])]):
            result = self.call("todos.recall_tools", dict(tools=available,
                               messages=[dict(role="user", content="saffron")]))
            self.assertEqual(result, dict(items=available, hits=[]))

    def test_unknown_tools_and_invalid_paths_cannot_pollute_recall(self):
        for name, labels, path in (("missing", ["x"], ["A?"]), ("todo", [], []),
                                   ("todo", ["x"], [""]), ("todo", ["x"], "invalid")):
            self.assertFalse(self.index("save", name=name, labels=labels, path=path)["ok"])
        self.assertEqual(self.index("pending")["learned"], 0)
        self.assertEqual(self.index("find", query="missing")["hits"], [])
        self.assertTrue(self.index("save", name="todo", labels=[], path=["B?"])["ok"])
        self.assertEqual(self.index("open", path=["B?"])["tools"], ["todo"])


class SerialPracticeTest(TicketCase):
    task = "Unique initial input"
    timeout = 40

    def setUp(self):
        self.requests = []
        self.outputs = []
        self.ctx.api.substitute("net.request_stream", self.respond)

    async def respond(self, ctx, request):
        self.requests.append(json.loads(request["body"]))
        delta = self.outputs.pop(0) if self.outputs else {}
        finish = "tool_calls" if "tool_calls" in delta else "stop" if delta else "length"
        finish = delta.pop("_finish", finish)
        event = dict(choices=[dict(index=0, delta=delta, finish_reason=finish)])
        return dict(ok=True, status=200, headers={}, items=[event], raw="data: " + json.dumps(event))

    def invoke(self, name, **args):
        fn = dict(name=name, arguments=json.dumps(args))
        return dict(tool_calls=[dict(index=0, id=f"test-{name}", type="function", function=fn)])

    def test_continue_preserves_the_frame_and_done_delivers_once(self):
        self.outputs = [self.invoke("continue", output="Carry this forward"), self.invoke("tools", action="done", input="OK")]
        row = self.submit("serial-continue")
        self.assertEqual(row["summary"], "OK")
        self.assertEqual(row["todos"], [])
        self.assertEqual([x["practice_id"] for x in row["practices"]], [1, 2])
        self.assertEqual(row["practices"][-1]["delivery"]["via"], "call")
        first, second = self.requests
        self.assertEqual(first["messages"][-1]["content"], self.task)
        self.assertIn(self.task, json.dumps(second["messages"]))
        self.assertIn("Carry this forward", json.dumps(second["messages"]))
        self.assertEqual(second["messages"][-1]["tool_call_id"], "test-continue")
        self.assertTrue({"memory", "act", "continue", "tools"} <= {t["function"]["name"] for t in second["tools"]})

    def test_todo_write_remains_data_and_plain_text_stays_unsent(self):
        self.outputs = [self.invoke("tools", action="search", input="todo"),
                        self.invoke("todo", action="add", text="Still pending"), dict(content="Unsent report"),
                        self.invoke("tools", action="done", input="Saved")]
        row = self.submit("serial-task")
        self.assertEqual(row["summary"], "Saved")
        rejected, delivered = row["practices"][-2:]
        self.assertEqual(rejected["status"], "rejected")
        self.assertNotIn("delivery", rejected)
        self.assertEqual(delivered["delivery"], dict(operation="tools.done", via="call", invocation="test-tools"))
        self.assertEqual([m["content"] for m in row["messages"] if m["role"] == "assistant"], ["Saved"])
        self.assertEqual(len(self.requests), 4)
        self.assertIn("Unsent report", self.requests[-1]["messages"][0]["content"])
        self.assertIn("No operation selected", self.requests[-1]["messages"][0]["content"])
        self.assertEqual(len(row["todos"]), 1)
        self.assertEqual(row["todos"][0]["status"], "pending")
        self.assertNotIn("calls", row["todos"][0])
        receipt = self.requests[2]["messages"][-1]
        self.assertEqual(receipt["tool_call_id"], "test-todo")
        self.assertTrue(json.loads(receipt["content"])["changed"])

    def test_only_text_never_delivers_or_replaces_input(self):
        self.outputs = [dict(content="First"), dict(content="Second"), {}]
        row = self.submit("serial-text")
        self.assertEqual(row["meta"]["role_state"], "blocked")
        self.assertFalse(row.get("summary"))
        self.assertFalse(any(m["role"] == "assistant" for m in row["messages"]))
        self.assertFalse(any(p.get("delivery") for p in row["practices"]))
        path = self.root / "agent/logs/sessions" / (row["id"] + ".yaml")
        stored = yaml.safe_load(path.read_bytes())
        for index, text in enumerate(("First", "Second")):
            self.assertEqual(stored["practices"][index]["messages"][-1]["content"], text)
            self.assertIn(text, self.requests[index + 1]["messages"][0]["content"])
            retry = self.requests[index + 1]["messages"]
            self.assertEqual([m["role"] for m in retry], ["system"])
            self.assertIn(self.task, retry[0]["content"])

    def test_invalid_control_reports_arguments_and_allows_recovery(self):
        self.outputs = [self.invoke("act", output="Obsolete"), self.invoke("tools", action="done", input=" "),
                        self.invoke("continue", output="New input"), self.invoke("tools", action="done", input="Sent")]
        row = self.submit("serial-invalid-control")
        self.assertEqual(row["summary"], "Sent")
        self.assertEqual([p["status"] for p in row["practices"]], ["rejected", "rejected", "done", "done"])
        self.assertIn("Submitted:", self.requests[2]["messages"][0]["content"])
        self.assertEqual([p["practice_id"] for p in row["practices"] if p.get("delivery")], [4])

    def test_incomplete_and_mixed_calls_cannot_deliver_or_mutate(self):
        calls = self.invoke("tools", action="done", input="Wrong")
        calls["tool_calls"].append(dict(self.invoke("continue", output="Wrong")["tool_calls"][0], index=1))
        self.outputs = [calls, {}]
        row = self.submit("serial-incomplete")
        self.assertEqual(row["meta"]["role_state"], "blocked")
        self.assertFalse(any(p.get("delivery") for p in row["practices"]))
        self.assertFalse(row["todos"])
        self.assertEqual(len(self.requests), 2)
        self.assertIn(self.task, json.dumps(self.requests[-1]["messages"]))

    def test_missing_stream_end_cannot_execute_a_complete_looking_write(self):
        self.task = "todo"
        self.outputs = [dict(self.invoke("todo", action="add", text="Unconfirmed"), _finish=None)]
        row = self.submit("serial-no-end")
        self.assertEqual(row["meta"]["role_state"], "blocked")
        self.assertIn("incomplete_reply", row["meta"]["recovery"])
        self.assertFalse(row["todos"])
        self.assertFalse(row.get("summary"))

    def test_partial_sibling_cannot_disappear_and_leave_a_delivery(self):
        calls = self.invoke("tools", action="done", input="Not sent")
        calls["tool_calls"].append(dict(index=1, id="fragment", function=dict(arguments="{")))
        self.outputs = [calls]
        row = self.submit("serial-fragment")
        self.assertEqual(row["meta"]["role_state"], "blocked")
        self.assertFalse(row.get("summary"))
        self.assertNotIn("delivery", row["practices"][0])
        self.assertNotIn("wire", row["meta"]["recovery"])
        logs = self.root / "agent/logs"
        stored = yaml.safe_load((logs / "sessions" / (row["id"] + ".yaml")).read_bytes())
        wire = logs / stored["practices"][0]["wire_path"]
        self.assertIn("fragment", wire.read_text(encoding="utf8"))

    def test_multi_path_tool_is_retrievable_through_a_short_label(self):
        labels = self.root / "agent/todos/tool-labels.yaml"
        if labels.exists():
            self.addCleanup(labels.write_bytes, labels.read_bytes())
        else:
            self.addCleanup(labels.unlink, missing_ok=True)
        args = dict(action="save", name="repo_read", paths=[["Review", "Files"], ["ZX", "Inspect"]])
        result = self.call("tools.execute", dict(name="tool_labels", args=args, session=dict(ticket="case")))
        self.assertTrue(result["ok"], result)
        self.task = "ZX"
        self.outputs = [self.invoke("tools", action="done", input="Found")]
        self.submit("serial-paths")
        self.assertIn("repo_read", [t["function"]["name"] for t in self.requests[0]["tools"]])
        hits = self.call("tools.execute", dict(name="tool_labels", args=dict(action="find", query="ZX"),
                                              session=dict(ticket="case")))["hits"]
        self.assertEqual([h["id"] for h in hits], ["repo_read"])
        self.assertEqual(hits[0]["paths"], args["paths"])

    def test_checklist_wrong_action_fields_never_apply_or_save(self):
        for action, fields in (("open", dict(path=["Thinking"], subject="sample", checklist_id="invalid")),
                               ("save", dict(path=["Thinking"], subject="sample", step="Unsaved"))):
            result = self.call("tools.execute", dict(name="checklist", args=dict(action=action, **fields),
                                                   session=dict(ticket="case")))
            self.assertFalse(result["ok"])
            self.assertIn("does not accept", result["error"])
            self.assertNotIn("steps", result)
            self.assertNotIn("ids", result)

    def test_checklist_text_precedes_explicit_todo(self):
        path = self.root / "agent/todos/label-tree.yaml"
        if path.exists():
            self.addCleanup(path.write_bytes, path.read_bytes())
        else:
            self.addCleanup(path.unlink, missing_ok=True)
        path.write_text(json.dumps(dict(checklists={"review": dict(
            step="Review the item", path=["Review"], overview="Reviews an item.",
            tree=[dict(id="detail", step="Inspect the evidence", parent="")])})), encoding="utf8")
        self.task = "Review"
        self.outputs = [self.invoke("checklist", action="open", path=["Review"]),
                        self.invoke("todo", action="add", text="Compare the two reports"),
                        self.invoke("tools", action="done", input="Planned")]
        row = self.submit("serial-review")
        self.assertEqual(row["summary"], "Planned")
        self.assertEqual([t["text"] for t in row["todos"]], ["Compare the two reports"])
        self.assertEqual(len(row["practices"]), 3)
        self.assertIn("todo", [t["function"]["name"] for t in self.requests[1]["tools"]])
        receipt = self.requests[1]["messages"][-1]["content"]
        self.assertIn("Review the item", receipt)
        self.assertIn("Inspect the evidence", receipt)
        self.assertFalse(receipt.startswith("{"))
        self.assertNotIn("dispatch", row["practices"][0])

    def test_domain_template_opens_as_text(self):
        from _fixtures import MODULES

        data = self.root / "agent/todos"
        for name in ("label-tree.yaml", "checklist-templates.yaml"):
            target = data / name
            if target.exists():
                self.addCleanup(target.write_bytes, target.read_bytes())
                target.unlink()
            else:
                self.addCleanup(target.unlink, missing_ok=True)
        source = MODULES / "agent/todos/data/checklist-templates.yaml"
        (data / source.name).write_bytes(source.read_bytes())
        self.task = "Thinking / Reasoning"
        self.outputs = [self.invoke("checklist", action="open", path=["Thinking", "Reasoning"]),
                        self.invoke("tools", action="done", input="Received")]
        row = self.submit("serial-domain")
        self.assertEqual(row["summary"], "Received")
        text = self.requests[1]["messages"][-1]["content"]
        self.assertIn("What claim am I examining?", text)
        self.assertIn("  - Could a different reading", text)
        self.assertEqual(len(row["practices"]), 2)
        self.assertFalse(row["todos"])

    def test_checklist_save_distinguishes_root_field_and_child_count(self):
        path = self.root / "agent/todos/label-tree.yaml"
        if path.exists():
            self.addCleanup(path.write_bytes, path.read_bytes())
        else:
            self.addCleanup(path.unlink, missing_ok=True)
        path.write_text('{"checklists": {}}', encoding="utf8")
        self.task = "Save a review method"
        fields = dict(action="save", path=["Review"], overview="Reviews an item.",
                      tree=[dict(id="root", step="Child")])
        self.outputs = [self.invoke("tools", action="search", input="checklist"),
                        self.invoke("checklist", **fields), self.invoke("checklist", step="Review the item", **fields),
                        self.invoke("tools", action="done", input="Saved")]
        self.submit("serial-save")
        failure, saved = [json.loads(req["messages"][-1]["content"]) for req in self.requests[2:]]
        self.assertIn('top-level "step"', failure["error"])
        self.assertEqual(saved["child_steps"], 1)
        self.assertEqual(saved["path"], ["Review"])
        self.assertEqual(list(yaml.safe_load(path.read_bytes())["checklists"]), saved["ids"])

    def test_read_by_number_retrieves_a_prior_exchange_only(self):
        self.outputs = [self.invoke("continue", output="Continue"), self.invoke("tools", action="search", input="practice"),
                        self.invoke("practice", number=1), self.invoke("tools", action="done", input="Found")]
        row = self.submit("serial-recall")
        self.assertEqual(row["summary"], "Found")
        self.assertEqual([p["practice_id"] for p in row["practices"]], [1, 2, 3, 4])
        self.assertIn(self.task, self.requests[-1]["messages"][-1]["content"])
        self.assertEqual(self.requests[-1]["messages"][-1]["tool_call_id"], "test-practice")
