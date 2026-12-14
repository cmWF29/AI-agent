"""Observe Todo execution through the same demand boundary used by the secretary."""
import asyncio
import json
import time

from _public_contract import PublicApiCase


class TicketTodoTest(PublicApiCase):
    def setUp(self):
        self.ctx.cfg.setdefault("api", {})["internal_call_mode"] = "enforce"
        self.events = []
        self.second_done = asyncio.Event()
        self.first_started = asyncio.Event()
        self.requests = []
        self.calls = []
        self.task = "Inspect two files"
        self.work = [
            dict(role="developer", task="Read the first file", mode="inspect"),
            dict(role="reviewer", task="Read the second file", mode="inspect")]
        self.ctx.api.substitute("llm.chat", self.model)
        self.ctx.api.substitute("tools.execute", self.tool)

    def demand(self, did, **data):
        return self.call("demand_engine.run", dict(id=did, input=data))

    async def model(self, ctx, payload):
        self.requests.append(payload)
        item = json.loads(payload["messages"][-1]["content"])
        if not payload.get("tools") and "past_incident" in item:
            return dict(ok=True, content="Check " + item["question"])
        if not payload.get("tools"):
            return dict(ok=True, content="Answered " + item["todo"])
        name = payload["tools"][0]["function"]["name"]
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

    def submit(self, project, **fields):
        self.assertTrue(self.demand("projects-create", name=project)["ok"])
        intake = self.demand("secretary-intake", project=project, text=self.task, msg_id=project, fields=fields)
        self.assertTrue(intake["ok"])
        deadline = time.monotonic() + 15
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
            self.assertEqual(t["result"], "Answered " + t["id"])
        for message in self.requests:
            self.assertEqual([m["role"] for m in message["messages"]], ["user"])
            self.assertLessEqual(len(message.get("tools") or []), 1)
        review = self.requests[-1]["messages"][0]["content"]
        for p in self.calls:
            self.assertIn("evidence " + p["args"]["argv"][-1], review)
        self.assertFalse(self.demand("todo-write", session=row["id"], action="clear")["ok"])
        self.assertFalse(self.demand("session-spawn", ticket=row["ticket"], project=row["project"],
                                     role="tester", name="extra", kind="role")["ok"])
        count = len(self.requests)
        self.assertTrue(self.demand("session-run", id=row["id"])["ok"])
        self.assertEqual(len(self.requests), count)

    def test_unknown_dependency_blocks_before_work(self):
        self.work[0]["after"] = ["reviewer"]
        row = self.submit("invalid-dependency")
        self.assertEqual(row["meta"]["blocked"]["stage"], "pm/decide")
        self.assertFalse(self.calls)

    def test_repeated_discipline_waits_for_its_first_result(self):
        self.work[1].update(role="developer", after=["developer"])
        row = self.submit("repeat-discipline")
        self.assertEqual(row["meta"]["role_state"], "completed", row["summary"])
        self.assertEqual([e[0] for e in self.events], ["start", "end", "start", "end"])
        self.assertEqual(len({n["id"] for n in row["todos"]}), len(row["todos"]))
        self.assertEqual(len(self.calls), 2)

    def test_explicit_no_tool_access_rejects_model_proposals(self):
        row = self.submit("no-tool-access", tool_access="none")
        self.assertEqual(row["meta"]["blocked"]["stage"], "pm/decide")
        self.assertEqual(row["todos"][-1]["attempts"], 2)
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
        self.work = [dict(role="pm", task="Explain the risk", mode="answer")] * 2
        row = self.submit("answer-only", tool_access="none")
        self.assertEqual(row["meta"]["role_state"], "completed", row["summary"])
        self.assertEqual(len(row["todos"][2]["proposed"]), 2)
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
