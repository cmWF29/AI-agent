"""Compare the public recall contract with actual ranked requests and their fitted native forms."""
import json
import sys
from copy import deepcopy
from string import Template
import unittest

from _prompt_fixture import DEMANDS, MODULES, builtin, load, memory_result, prompt, ranker_query, ranker_response
import test_ticket_path as tickets


def formats():
    return load(DEMANDS / "todo-prompt.yaml")["what"]["recall_format"]


def documents(lookup):
    return [doc for batch in lookup["rerank"]["batches"] for doc in batch["request"]["documents"]]


class RecallFormatTest(unittest.TestCase):
    def check_slots(self, path, fields, text):
        template = Template(text)
        self.assertTrue(template.is_valid(), f"Invalid template in {path}")
        actual = [match["named"] or match["braced"] for match in template.pattern.finditer(text)
                  if match["escaped"] is None]
        self.assertEqual(actual, fields, f"Missing, duplicated or reordered slots in {path}")

    def test_bundled_notes_and_required_slots(self):
        catalog = load(MODULES / "agent/todos/data/checklists.yaml")["checklists"]
        self.assertTrue(catalog)
        for key, method in catalog.items():
            with self.subTest(method=key):
                self.assertTrue(method["overview"].strip(), "Missing situation")
                self.assertEqual(len(method["overview"].splitlines()), 1)
                questions = tickets.TicketFixture.method_focus(method)
                self.assertEqual(len(questions), 1 + len(method.get("tree", [])), "Unreachable step or missing focus")
                self.assertEqual(len(set(questions)), len(questions), "Repeated focus within one method")
                for question in questions:
                    self.assertTrue(question.endswith("?") and question[:-1].strip() and len(question.splitlines()) == 1,
                                    f"Expected one plain question for this bundled step, got {question!r}")

        contract = formats()
        self.assertEqual(set(contract), {"notes", "tools", "memory", "knowledge"})
        criteria = prompt("reranker_instructions")
        self.assertEqual(set(criteria), {"memory", "knowledge"})
        self.assertEqual(len({text.strip() for text in criteria.values() if text.strip()}), len(criteria))
        self.check_slots("recall.reranker_query", ["instruction", "query"], prompt("recall.reranker_query"))
        for kind, spec in contract.items():
            self.assertTrue(spec["templates"], kind)
            for path, fields in spec["templates"].items():
                self.check_slots(path, fields, prompt(path))
                with self.assertRaisesRegex(AssertionError, "duplicated"):
                    self.check_slots(path, fields, prompt(path) + " ${" + fields[-1] + "}")


class RecallWireTest(tickets.TicketFixture):
    use_provider = True
    provider_traffic = tickets.NativeProviderTicketTest.provider_traffic

    def check_query(self, row, expected):
        for kind, collection in (("tool", "tools"), ("note", "notes"), ("memory", "memory"), ("knowledge", "knowledge")):
            if kind == "knowledge" and "knowledge_lookup" not in row:
                continue
            lookup = row[kind + "_lookup"]
            self.assertEqual(lookup["query"], expected, f"{kind} vector query changed the active source")
            if kind in ("tool", "note"):
                self.assertEqual(lookup["rerank"]["backend"], "vector")
                self.assertNotIn("batches", lookup["rerank"])
                continue
            self.assertTrue(lookup["rerank"]["batches"], kind)
            for batch in lookup["rerank"]["batches"]:
                self.assertEqual(batch["request"]["query"], ranker_query(collection, expected),
                                 f"{kind} selector query must contain only its own criterion and the current text")
                self.assertIn(batch["request"], self.ranking, f"{kind} request was not sent")
            self.assertEqual(lookup["rerank"]["instruction"], prompt("reranker_instructions." + collection))

    def check_notes(self, row, wire, opened, retained=()):
        lookup = row["note_lookup"]
        matches = lookup.get("matches", [])
        if not opened:
            self.assertEqual([r["candidate_number"] for r in matches], lookup["rerank"]["selected"], "Note rank order")
            self.assertEqual([lookup["shortlist"][r["candidate_number"] - 1]["id"] for r in matches],
                             [r["id"] for r in matches], "Note candidate identity")
            for item in lookup["shortlist"]:
                m = self.methods[item["id"]]
                self.assertIn("\n".join([*m["path"], m["overview"]]), self.embedding_inputs)
        self.assertEqual([r["id"] for r in lookup.get("opened", [])], ["P.what"] if opened else [],
                         "An opened Note keeps its own binding outside the new ranking")
        ordered = [*lookup.get("opened", []), *matches, *retained]
        expected = ["P.what", "P.how"]
        self.assertEqual([r["id"] for r in ordered], expected, "Opened and ranked Note order")
        bindings = [{k: r[k] for k in self.spec["notes"]["binding"]} for r in ordered]
        self.assertEqual(bindings, row["origins"]["state"]["checklist_choices"], "Note execution bindings")
        self.assert_optional_notes(wire, [1, 2], opened_ids=["P.what"] if opened else [])
        lines = [prompt("recall.notes")]
        for index, match in enumerate(ordered, 1):
            method = self.methods[match["id"]]
            heading = prompt("recall.opened" if opened and index == 1 else "recall.ranked")
            points = self.method_focus(method)
            self.assertEqual(match["focus"], points, "Note step order")
            lines.append(prompt("recall.note", link=prompt("recall.method_link", index=index), headings=heading,
                                title=" / ".join(method["path"]), overview=method["overview"]))
            lines.extend(prompt("recall.focus", items=point) for point in points)
        actual = wire["messages"][1]["content"]
        self.assertEqual(actual[actual.index(lines[0]):], "\n".join(lines), "Note situation, title or focus order")

    def check_tools(self, row, wire, vector_inputs=None):
        menu = self.recorded_tools(wire)
        self.assert_recall_menu(row, menu, indices=[1, 2])
        for name, form in menu.items():
            for key in self.spec["tools"]["function"]:
                self.assertTrue(form.get(key), f"{name} missing native {key}")
            self.assertTrue(form["description"].strip(), f"{name} empty purpose")
            self.assertEqual(form["parameters"]["type"], "object", name)
        source = builtin("fetch_url")
        lookup = row["tool_lookup"]
        self.assertNotIn("memory", lookup["shortlist"])
        self.assertIn("memory", menu)
        for name in ("fetch_url", "checklist", "publish"):
            self.assertIn(name, lookup["shortlist"])
            expected = name + "\n" + builtin(name)["desc"]
            self.assertTrue(any(doc.startswith(expected) for doc in self.embedding_inputs),
                            f"Vector input lost the declared purpose of {name}")
        url = source["params"][0]
        inputs = self.embedding_inputs if vector_inputs is None else vector_inputs
        self.assertEqual([doc for doc in inputs if doc.startswith("fetch_url\n")],
                         ["\n".join(["fetch_url", source["desc"], url["name"], url["desc"]])],
                         "Tool candidate fetch_url must preserve its own description and argument")
        self.assertNotIn("fetch_url", menu, "Automatic references cannot grant native forms")
        self.assertIn("fetch_url", row["tool_references"])
        directory = load(self.directory / "agent/todos/prompts.yaml")["directory"]
        marker = prompt("directory.item", name="fetch_url", purpose=directory["briefs"]["fetch_url"])
        self.assertNotIn(marker, wire["messages"][0]["content"])
        self.assertEqual(wire["messages"][1]["content"].count(marker), 1, "Missing the ranked brief")
        self.assertEqual(len(lookup["matches"]), tickets._recall.policy.recall.automatic_tools)

    def check_memory(self, row, wire, records):
        lookup = row["memory_lookup"]
        shown = lookup["shown"]
        # The fixture scores the model reply first and the original request last.
        expected = [r["position"] for kind in ("model_output", "tool_receipt", "user_input")
                    for r in shown if r["origin"] == kind]
        self.assertEqual(lookup["rerank"]["selected"], expected, "Memory selector rank changed to display order")
        fields = self.spec["memory"]["binding"]
        self.assertEqual([{k: r[k] for k in fields} for r in shown],
                         [dict(index=i, number=n, origin=kind) for i, (n, kind, _) in enumerate(records, 1)],
                         "Memory chronological bindings")
        labels = dict(user_input=prompt("recall.memory_user", turn=1), model_output=prompt("recall.memory_decision"),
                      tool_receipt=prompt("recall.memory_receipt"))
        self.assertEqual(len(set(labels.values())), len(labels), "Memory source kinds must remain distinct")
        lines = [prompt("recall.memory_title"),
                 prompt("recall.memory_count", count=len(records), limit=tickets._recall.policy.recall.automatic_memory),
                 prompt("recall.memory_actions", actions=", ".join(prompt("recall.memory_guidance").values()))]
        candidates = documents(lookup)
        for index, (number, kind, text) in enumerate(records, 1):
            origin = prompt("recall.memory_origins.user_input") if kind == "user_input" else labels[kind]
            header = prompt("recall.selector_memory_record", practice=number, origin=origin,
                            scope=prompt("recall.memory_root"))
            self.assertEqual(candidates[shown[index - 1]["position"] - 1], header + "\n" + text,
                             f"Memory candidate for practice {number} needs a plain attributed passage")
            lines.append(prompt("recall.memory_row", index=index, number=number, origin=labels[kind], scope=""))
            lines.extend(prompt("recall.memory_line", line=line) for line in text.splitlines())
            lines.append(prompt("recall.memory_close"))
        lines.append(prompt("recall.memory_end"))
        body = wire["messages"][1]["content"]
        section = body.partition("\n\n" + lines[0])[2].partition(lines[-1])[0]
        self.assertEqual(section, "\n" + "\n".join(lines[1:-1]) + "\n", "Memory source, practice or attributed quote")
        if row.get("knowledge_lookup", {}).get("shown"):
            self.assertLess(body.index(lines[-1]), body.index(prompt("knowledge.begin")))

    def check_knowledge(self, row, wire):
        lookup = row["knowledge_lookup"]
        ranked = [lookup["candidates"][i - 1] for i in lookup["rerank"]["selected"]]
        self.assertEqual(ranked, lookup["shown"], "Knowledge rank order")
        self.assertEqual(ranked, [self.refs[name] for name in reversed(self.files)], "Knowledge source references")
        sources = {self.refs[name]: prompt("knowledge.document", name=name, body=text)
                   for name, text in self.files.items()}
        self.assertEqual(documents(lookup), [sources[ref] for ref in lookup["candidates"]],
                         "Knowledge candidate source or text")
        quotes = []
        for name, text in reversed(self.files.items()):
            quotes.append(prompt("knowledge.quote", ref=self.refs[name], name=name, first=1,
                                 last=len(text.splitlines()), start=0, end=len(text), body=text))
        body = wire["messages"][1]["content"]
        excerpt = body.partition(prompt("knowledge.begin"))[2].partition(prompt("knowledge.end").rstrip("\n"))[0]
        self.assertEqual(excerpt, "".join(quotes), "Knowledge source, location, ordering or verbatim text")

    def test_run_uses_the_ordered_questions_and_four_explicit_fields(self):
        key = "engineering.backend.batch_reads"
        self.scripted_notes(key, "P.what")
        method = load(self.directory / "agent/todos/checklists.yaml")["checklists"][key]
        questions = self.method_focus(method)
        optional = [step["step"] for step in (method, *method["tree"])]
        self.invoke("projects-create", name="demo")
        task = dict(goal="Compare the observed counts.", context="Use the recorded sample.",
                    constraints="Leave files unchanged.", expected_output="Return the counts.")
        original = "Why is the customer list getting slower?"
        answers = [f"FINDING-{i}" for i in range(len(questions))]
        for selector in (dict(index=1), dict(checklist_id=key)):
            with self.subTest(selector=selector):
                args = dict(action="run", **selector)
                legacy = dict(name="checklist", arguments=dict(args, assignment="current"))
                submit = dict(name="checklist", arguments=dict(args, **task))
                calls = [[legacy], [submit], *answers, "Reviewed"]
                if "checklist_id" in selector:
                    calls.insert(0, [tickets.lookup_method(key)])
                start = len(calls) - len(answers) - 1
                main, _ = self.provider_traffic(
                    "local", iter([*calls, "Rebuilt"]),
                    select_notes=lambda n: [" / ".join(method["path"])] if "index" in selector and n < start else [])
                ticket = self.invoke("ticket-create", project="demo", goal=original)
                self.run_ticket(ticket["pm"])
                self.assertEqual(len(main), len(calls))
                turns = [self.invoke("ticket-replay", id=ticket["id"], number=n, pair=True)["detail"]
                         for n in range(1, len(main) + 1)]
                self.assertEqual(main, [json.loads(row["wire"][0]["request"]) for row in turns])
                rejected = turns[start - 2]
                self.assertEqual(rejected["status"], "rejected")
                self.assertFalse(rejected.get("observations"))
                self.assertFalse(rejected.get("dispatch"))
                correction = main[start - 1]["messages"][-1]["content"]
                if "checklist_id" in selector:
                    lookup, = turns[0]["observations"].values()
                    self.assertTrue(lookup["ok"])
                    self.assertIn(key, lookup["output"])
                    choices = self.recorded_tools(main[start - 1])["checklist"]["parameters"]["properties"]
                    self.assertEqual(choices["checklist_id"]["enum"], [key])
                self.assertIn(prompt("repair.run_assignment"), correction)
                self.assert_method_note(method, main[start - 1]["messages"][1]["content"], visible="index" in selector)
                self.assert_no_automatic_recall(turns[-1])
                for i, question in enumerate(questions, start):
                    text = main[i]["messages"][1]["content"]
                    part, = [p for p in turns[i]["origins"]["parts"] if p["kind"] == "input"]
                    source = text[part["prefix"]:]
                    values = [(s["field"], source[s["start"]:s["start"] + s["length"]]) for s in part["authored"]]
                    self.assertEqual(values, [*task.items(), ("step", question)], "Step differs from its Note")
                    self.assertEqual(text.count(question), 1)
                    for hidden in (original, *optional):
                        self.assertNotIn(hidden, text, "Caller input or optional guidance leaked into a step")
                    for choice in ("note_lookup", "tool_lookup", "memory_lookup"):
                        self.assertEqual(turns[i][choice].get("query"), "\n\n".join([*task.values(), question]),
                                         (i, choice, turns[i][choice]))
                sent, receipt = main[-1]["messages"][-2:]
                call, = sent["tool_calls"]
                self.assertEqual((call["function"], call["id"]), (submit, receipt["tool_call_id"]))
                positions = [receipt["content"].index(a) for a in answers]
                self.assertEqual(positions, sorted(positions))
                self.assertEqual(turns[-1]["delivery"]["output"], "Reviewed")
                rebuilt = self.invoke("ticket-fork", id=ticket["id"], number=start, exchange=0, rebuild=True)
                self.assertEqual(main[-1], rebuilt["request"])
                self.assert_no_automatic_recall(turns[start - 1])
                self.assert_no_automatic_recall(rebuilt)
                original_messages, branch_messages = main[start - 1]["messages"], main[-1]["messages"]
                self.assertEqual(branch_messages[1:], original_messages[1:])
                offline = prompt("system.state.offline_commands")
                self.assertEqual(branch_messages[0]["content"].count(offline), 1)
                self.assertEqual(branch_messages[0]["content"].replace(offline + "\n", ""),
                                 original_messages[0]["content"].replace(offline + "\n", ""))
                self.assertEqual(self.recorded_tools(main[-1])["checklist"],
                                 self.recorded_tools(main[start - 1])["checklist"])

    def test_ranked_sources_reach_the_bound_provider_request(self):
        self.spec = formats()
        self.scripted_notes("P.what", "P.how")
        self.methods = load(self.directory / "agent/todos/checklists.yaml")["checklists"]
        self.invoke("projects-create", name="demo")
        self.files = {"alpha.md": "Alpha\nOriginal A", "beta.md": "Beta\nOriginal B"}
        library = dict(project="demo", section="knowledge")
        for name, text in self.files.items():
            revision = self.invoke("library-control", **library)["revision"]
            change = dict(action="save", name=name, text=text, revision=revision, confirm=True)
            self.invoke("library-control", **library, change=change)
        sources = self.invoke("library-control", **library)["result"]["sources"]
        self.refs = {r["name"]: r["ref"] for r in sources}
        self.ranking = []
        original, reply, goal = "Source A", "Claim B", "Compare the methods."

        def score(doc):
            if doc.startswith("beta.md\n") or reply in doc:
                return .99
            if doc.startswith("alpha.md\n"):
                return .91
            if original in doc:
                # Keep the quote eligible, but leave both distinct receipt projections in the later sample.
                return .60
            if prompt("recall.memory_receipt") in doc:
                return .95
            return .01

        def rank(payload):
            request = json.loads(payload["body"])
            self.ranking.append(request)
            results = [dict(index=i, relevance_score=score(doc)) for i, doc in enumerate(request["documents"])]
            return ranker_response(results)

        calls = [dict(name="checklist", arguments=dict(action="open", index=1)),
                 dict(name="exec", arguments=dict(argv=[sys.executable, "-c", "pass"]))]
        main, _ = self.provider_traffic("local", iter(["Claim A", reply, calls, "Answered", "Last"]),
                                        rerank_transport=rank)
        def embedding(text):
            axis = {"fetch_url": 0, "checklist": .1, "what": 0, "how": .1}.get(text.splitlines()[0], .5)
            return [1., axis if text not in (original, goal, "Source B") else 0.]
        self.embedding_vector = embedding
        ticket = self.invoke("ticket-create", project="demo", goal=original)
        self.run_ticket(ticket["pm"])
        for text in ("Source B", goal, "Review the previous results."):
            self.invoke("ticket-message", id=ticket["id"], text=text)
            rec = self.run_ticket(ticket["pm"])
        rows = [self.invoke("ticket-replay", id=ticket["id"], number=n, pair=True)["detail"] for n in (3, 4, 5)]
        first, second, history = rows
        self.assertEqual(main[2:], [json.loads(r["wire"][0]["request"]) for r in rows])
        receipts = list(first["observations"].values())
        self.assertEqual([(r["operation"], r["ok"]) for r in receipts], [("checklist.open", True), ("exec", True)])
        self.assertEqual(json.loads(receipts[-1]["output"])["out"], "", "Expected successful empty stdout")
        self.assert_no_automatic_recall(second, opened=True)
        self.assertEqual(first["origins"]["state"]["checklist_choices"], second["origins"]["state"]["checklist_choices"])
        self.assertEqual(first["tool_lookup"]["matches"][:2], ["fetch_url", "checklist"])
        self.assertIn(goal, self.embedding_inputs)
        records = [(1, "user_input", original), (2, "model_output", reply)]
        self.assertIn(goal, main[3]["messages"][1]["content"])
        self.check_query(first, goal)
        self.check_notes(first, main[2], opened=False)
        self.check_notes(second, main[3], opened=True, retained=first["note_lookup"]["matches"][1:])
        self.check_memory(first, main[2], records)
        self.check_knowledge(first, main[2])
        self.check_tools(first, main[2])
        evidence = [r for r in history["memory_lookup"]["shown"] if r["origin"] == "tool_receipt"]
        self.assertEqual([r["observations"] for r in evidence], [[r["invocation"]] for r in receipts])
        for position, (r, hit) in enumerate(zip(receipts, evidence, strict=True), 1):
            if r["operation"] == "exec":
                self.assertEqual(json.loads(r["output"])["code"], 0)
                expected = memory_result(r["operation"], position, "process_returned")
                self.assertIn(expected, hit["tool_record"])
                self.assertIn(prompt("memory_labels.process_exit", code=0), hit["tool_record"])
                self.assertNotIn(memory_result(r["operation"], position, "success"), hit["tool_record"])
            else:
                self.assertIn(memory_result(r["operation"], position, "success"), hit["tool_record"])
            self.assertNotIn(r["invocation"], hit["tool_record"], "Internal invocation leaked into Memory")
        self.check_memory(history, main[-1], [records[1], *((3, "tool_receipt", r["tool_record"]) for r in evidence)])

        # Corrupt copies of the captured requests and diagnostics independently.
        bad = deepcopy(first)
        bad["note_lookup"]["query"] += receipts[-1]["output"]
        with self.assertRaisesRegex(AssertionError, "note vector query"):
            self.check_query(bad, goal)
        bad = deepcopy(main[2])
        next(t["function"] for t in bad["tools"] if t["function"]["name"] == "exec").pop("description")
        with self.assertRaisesRegex(AssertionError, "missing native description"):
            self.check_tools(first, bad)
        for leak in (False, True):
            inputs = list(self.embedding_inputs)
            for i, doc in enumerate(inputs):
                if doc.startswith("fetch_url\n"):
                    inputs[i] = doc + "\n" + self.methods["P.what"]["overview"] if leak else doc.replace(
                        builtin("fetch_url")["desc"] + "\n", "", 1)
            with self.assertRaisesRegex(AssertionError, "Tool candidate fetch_url"):
                self.check_tools(first, main[2], inputs)
        for before, after, error, check in (
            (self.methods["P.what"]["overview"], "", "Note situation", lambda w: self.check_notes(first, w, False)),
            (original, reply, "Memory source", lambda w: self.check_memory(first, w, records)),
            (self.refs["beta.md"], self.refs["alpha.md"], "Knowledge source", lambda w: self.check_knowledge(first, w)),
        ):
            bad = deepcopy(main[2])
            body = bad["messages"][1]
            body["content"] = body["content"].replace(before, after)
            with self.assertRaisesRegex(AssertionError, error):
                check(bad)
        bad = deepcopy(first)
        bad["note_lookup"]["matches"].reverse()
        with self.assertRaisesRegex(AssertionError, "Note rank order"):
            self.check_notes(bad, main[2], False)
