"""Exercise console registration, asset assembly and optional browser acceptance."""

from hive_policy import policy
import tempfile
import re
import unittest
from pathlib import Path
from types import SimpleNamespace

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from ai_new.modules.agent import web


class ApiError(Exception):
    def __init__(self, message, code="E", status=500):
        super().__init__(message)
        self.code = code
        self.status = status


class FakeApi:
    def __init__(self, files, cfg=None):
        self.files = files
        self.cfg = {"web.paths": {"console": "console/{rel}"}, "web.bundle": []}
        self.cfg.update(cfg or {})
        self.registered = {}

    def register(self, name, fn, desc=None, module=None):
        self.registered[name] = fn

    def call(self, name, payload=None, caller=None):
        p = payload or {}
        if name == "config.get":
            return {"value": self.cfg.get(p.get("key"))}
        if name == "store.read_text":
            return self.files.get(p.get("path"),
                                  {"exists": False, "value": p.get("fallback", "")})
        raise AssertionError(name)


def make_ctx(root, files, cfg=None):
    api = FakeApi(files, cfg)
    return SimpleNamespace(api=api, ApiError=ApiError,
                           storage=SimpleNamespace(own=lambda f: SimpleNamespace(root=Path(root)))), api


class SetupTest(unittest.TestCase):
    def test_gate_accepts_only_the_page_payload(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        ctx, api = make_ctx(tmp, {})
        self.assertTrue(web.setup(ctx))
        self.assertTrue(hasattr(ctx, "web"))
        self.assertEqual(set(api.registered), {"web.gate"})
        gate = api.registered["web.gate"]
        for page in ("manage.html", "data.json"):
            self.assertEqual(gate({"path": page}), {"public": False, "to": "login.html"})
        self.assertEqual(gate({"path": "login.html"}), {"public": True, "to": "login.html"})
        self.assertEqual(gate({"path": "app.js"}), {"public": True, "to": ""})

    def test_registered_panel_assembles_the_declared_bundle_in_order(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        files = {"console/" + name: dict(exists=True, value=text)
                 for name, text in (("a.js", "alpha()"), ("b.js", "beta()"))}
        ctx, _ = make_ctx(tmp, files, {"web.bundle": [dict(out="app.js", parts=["b.js", "a.js"])]})
        web.setup(ctx)
        self.assertEqual(ctx.web.asset(ctx, "app.js"),
                         dict(content="beta()\n;\nalpha()", content_type="application/javascript; charset=utf-8",
                              no_cache=True))
        with self.assertRaises(ApiError) as caught:
            ctx.web.asset(ctx, "missing.js")
        self.assertEqual((caught.exception.code, caught.exception.status), ("no_asset", 404))


def use_chat_comparison(case):
    """Serve the same selector policy used by the registered comparison fixture."""
    from unittest.mock import patch
    from hive_policy import load_policy
    from ai_new.modules.agent.web.private import _panel
    cfg = case.ctx.cfg["todos"]["recall_selector"]
    case.assertEqual(cfg["backend"], "chat")
    settings = load_policy(case.directory / "agent_common/demand_engine/demands",
                           {"policy.reranker.backend": cfg["backend"]})
    case.enterContext(patch.object(_panel, "policy", settings))


def browser_transport(case):
    """Exercise the registered chat route and answer only the encoded Ollama requests."""
    import json
    from ai_new.modules.agent_common.config.private import _loader
    from _prompt_fixture import MODULES, decoder_evidence, load, native_reply, selector_numbers

    case.use_provider = True
    case.setUp()
    profile = load(MODULES / "agent_common/config/data/pc-model.yaml")
    config = _loader.resolve({}, {"pc_route": "local"}, profile)
    case.ctx.cfg.update(pc_route=config["pc_route"], llm=config["llm"])
    case.ctx.cfg["todos"]["recall_selector"] = dict(config["todos"]["recall_selector"], backend="chat")
    use_chat_comparison(case)
    case.ctx.cfg["llm"]["profiles"]["alternate"] = dict(config["llm"]["profiles"]["pc"], model="fixture-alternate")
    case.browser_select = lambda numbers, limit: numbers[:limit]
    case.browser_answer = None

    async def stream(ctx, payload):
        try:
            case.assertTrue(payload["url"].endswith("/api/chat"))
            body = json.loads(payload["body"])
            messages = body["messages"]
            fields = body.get("format", {}).get("properties", {})
            if "selected" in fields:
                selection = fields["selected"]
                selected = case.browser_select(selector_numbers(fields), selection["maxItems"])
                if selection["items"]["type"] == "object":
                    source = selection["items"]["properties"]["source"]["enum"][0]
                    selected = [dict(number=n, source=source) for n in selected]
                message = dict(content=json.dumps(dict(selected=selected)))
            else:
                case.assertNotIn("format", body)
                case.offered.append(case.recorded_tools(body))
                case.turn_messages.append(messages)
                case.requests.append("".join(m.get("content") or "" for m in messages[1:]))
                case.systems.append(messages[0]["content"])
                plan = await case.browser_answer(body) if case.browser_answer else next(case.steps)
                reply = native_reply(plan)
                message = dict(content=reply["content"])
                if "tool_calls" in reply:
                    message["tool_calls"] = [dict(function=call["function"]) for call in reply["tool_calls"]]
            event = dict(done=True, done_reason="stop", message=message,
                         prompt_eval_count=100 if fields else 40, eval_count=0 if fields else 5,
                         prompt_eval_cached_count=0 if fields else 20)
            events = [event]
            if not fields and body.get("native"):
                events.insert(0, dict(done=False, message=dict(content="")))
            decoder_evidence(body, events)
            return dict(ok=True, status=200, items=events, raw="\n".join(map(json.dumps, events)))
        except Exception as exc:
            case.script_errors.append(exc)
            raise

    case.ctx.api.substitute("net.request_stream", stream)


def browser_note_sources(page, case):
    """A system notice and a Note may coexist on entry or after a receipt."""
    rejected = page.evaluate("""() => {
        const body = {messages:[
            {role:"system",content:"Rules"},
            {role:"user",content:"Task"},
            {role:"assistant",content:"",tool_calls:[{id:"a",function:{name:"todo",arguments:{}}}]},
            {role:"tool",content:"Batch rejected",tool_call_id:"a",tool_name:"todo"}
        ]};
        const rejected = {number:2,rejected:true};
        const detail = {input:body, origins:{messages:[{}, {}, rejected, rejected]}};
        const root = document.createElement("div");
        root.innerHTML = inputView(detail,body);
        return Array.from(root.querySelectorAll(".piece summary b"), node => node.textContent);
    }""")
    case.assertTrue(any("Rejected proposal" in title for title in rejected), rejected)
    case.assertTrue(any("todo · not executed" in title for title in rejected), rejected)
    case.assertFalse(any("Model called" in title or "todo result" in title for title in rejected), rejected)
    rows = page.evaluate("""() => ["entry", "receipt", "correction"].map(state => {
        const notice = "Archive / variant 🗂", note = "Optional candidate 🗒", task = "Task";
        const messages = [{role:"system",content:notice},{role:"user",content:task}];
        const parts = [{kind:"input",length:task.length}];
        const suffix = {kind:"checklist_notes",length:Array.from(note).length};
        const origins = {parts, messages:[], system_order:["notes"], system_ends:[Array.from(notice).length],
                         state:{checklist_choices:[{index:1}]}};
        if(state==="receipt"){
            messages.push({role:"assistant",tool_calls:[{id:"a",function:{name:"memory",arguments:{action:"read",number:1}}}]},
                          {role:"tool",tool_call_id:"a",content:"Receipt"},{role:"user",content:note});
            origins.messages[messages.length-1] = {parts:[suffix]};
        }else{
            if(state==="correction"){
                const paths='["🗂.txt"]';
                messages[1].content += paths;
                parts.push({kind:"ticket_paths", length:Array.from(paths).length});
            }
            messages[1].content += note;
            parts.push(suffix);
        }
        const root = document.createElement("div"), body = {messages};
        const detail={origins,input:body}, fields=promptFields(detail,body);
        root.innerHTML = inputView(detail,body);
        const pieces=Array.from(root.querySelectorAll(".piece"), el =>
            [el.querySelector("summary b").textContent,el.querySelector(".value").textContent]);
        fields.at(-1).text="Edited";
        const fork=forkTrace({number:1,calls:[],receipts:[],request:body,notes:[{shown:true},{shown:false}]});
        return {pieces, titles:fields.map(f=>f.title), baseline:promptEdits(fields,"baseline"),
                edits:promptEdits(fields,"text"),fork};
    })""")
    for state, row in zip(("entry", "receipt", "correction"), rows, strict=True):
        pieces = row["pieces"]
        case.assertEqual([row for row in pieces if row[1] == "Archive / variant 🗂"],
                         [["System notices", "Archive / variant 🗂"]],
                         "A system notice must appear once and never count as a Checklist Note")
        case.assertEqual([row for row in pieces if "Skills ·" in row[0]],
                         [["Skills · optional references", "Optional candidate 🗒"]])
        prefix = "" if state == "receipt" else "Task"
        titles = [pieces[0][0], "Task and receipts"]
        if state == "correction":
            paths = '["🗂.txt"]'
            case.assertEqual(pieces[-2], ["Chat Files · paths at request start", paths])
            prefix += paths
            titles.append(pieces[-2][0])
        else:
            case.assertEqual(pieces[-2][1], "Receipt" if state == "receipt" else "Task")
        case.assertEqual(pieces[-1][1], "Optional candidate 🗒")
        case.assertEqual(row["titles"], [*titles, pieces[-1][0]])
        case.assertEqual(row["baseline"], [])
        case.assertEqual(row["edits"], [dict(message=4 if state == "receipt" else 1,
                                             original=prefix + pieces[-1][1], text=prefix + "Edited")])
        case.assertIn("1 of 2 shown", row["fork"])


def browser_reranker_diagnostics(page, case):
    matched, mismatch, legacy, vector = page.evaluate("""expected => {
        const trace={backend:"reranker",model:"source.gguf",instruction:"Compare <capabilities>",
                     documents:[{number:1},{number:1,start:0,end:37}],
                     scores:[{number:1,score:0.1,query_ranges:[[0,8]]},
                             {number:2,score:0.95,query_ranges:[[2,8]]}],
                     expected_model_sha256:expected};
        function view(fields,batch,lookup){
            const div=document.createElement("div");
            div.innerHTML=rankEvidence({...fields,batches:[batch]},lookup);
            return {headings:Array.from(div.querySelectorAll("summary"),el=>el.textContent),
                    closed:Array.from(div.querySelectorAll("details:not([open]) .value"),el=>el.textContent)};
        }
        return [
            view(trace,{state:"selected",response:JSON.stringify({model:expected})},{query:"🖼;<save>"}),
            view({...trace,reason:"reranker_model_mismatch"},{state:"unavailable",response:'{"model":"old"}'}),
            view({backend:"reranker",model:"legacy.gguf"},{state:"selected",response:"{}"}),
            view({backend:"vector", scores:[{number:1,score:.7},{number:2,score:.3}]}, {},
                 {shortlist:["example",{name:"<second>"}]})
        ];
    }""", policy.reranker_model.derived_sha256)
    case.assertIn("Full-query cosine similarity", " ".join(vector["headings"]))
    for field in ("example", "0.7", "<second>", "0.3"):
        case.assertIn(field, "\n".join(vector["closed"]))
    for result in (matched, mismatch):
        headings = " ".join(result["headings"])
        case.assertIn("Base model · source.gguf", headings)
        case.assertNotIn(policy.reranker_model.derived_sha256, headings)
        case.assertIn(policy.reranker_model.derived_sha256, result["closed"])
        case.assertIn("Compare <capabilities>", result["closed"])
        case.assertIn("Document 2 → candidate 1 · source [0, 37) · 0.95", "\n".join(result["closed"]))
    case.assertIn("Model alias verified", " ".join(matched["headings"]))
    case.assertIn("0.1 · Full query [0, 8)", "\n".join(matched["closed"]))
    case.assertIn("0.95 · Fragment [2, 8) · “<save>”", "\n".join(matched["closed"]))
    case.assertIn("0.95 · Query range [2, 8)", "\n".join(mismatch["closed"]))
    case.assertIn("Restart the PC resident", " ".join(mismatch["closed"]))
    for result in (mismatch, legacy):
        case.assertNotIn("Model alias verified", " ".join(result["headings"]))
    case.assertIn("legacy.gguf", " ".join(legacy["headings"]))


def browser_acceptance():
    """Check the assembled console in Chromium with synthetic replies and a lost acknowledgement."""
    import json
    import threading
    from playwright.sync_api import expect, sync_playwright
    from test_ticket_path import TicketPathTest
    from test_console_settings import browser_settings
    from _console_library import browser_commands, browser_library

    case = TicketPathTest("test_interleaved_native_calls_return_in_issue_order")
    try:
        browser_transport(case)
        case.test_interleaved_native_calls_return_in_issue_order()
        ticket = case.invoke("ticket-list", project="demo")["items"][0]
        case.invoke("artifacts-write", layer="ticket", project="demo", ticket=ticket["id"],
                    path="Notes.txt", content="Start\n" + "x"*16003 + "Needle one\nNeedle two")
        delivery = delivery_fixture(case)
        long_todos = long_todo_fixture(case)
        scheduled = case.invoke("ticket-create", project="demo", goal="Follow-up fixture")
        case.steps = iter(["Ready for another message"])
        case.assertTrue(case.ctx.runtime._run_demand("ticket-run", {"id": scheduled["pm"]})["ok"])
        host = case.ctx.http
        case.assertEqual(host.server_address[0], "127.0.0.1")
        threading.Thread(target=host.serve_forever, daemon=True).start()
        case.addCleanup(host.shutdown)
        with sync_playwright() as client:
            browser = client.chromium.launch(headless=True)
            browser_long_todos(browser, case, *long_todos)
            wide = browser.new_page(viewport=dict(width=1920, height=1080))
            wide.set_default_timeout(policy.acceptance.browser_ms)
            wide.goto(f"http://127.0.0.1:{host.server_address[1]}/#project/demo")
            expect(wide.locator("#scopeFilter")).to_be_visible()
            box = wide.locator("#collection").bounding_box()
            case.assertGreater(box["width"], 1500)
            case.assertGreater(box["height"], 700)
            case.assertEqual(wide.evaluate("()=>document.querySelector('#collection').parentElement.tagName"), "MAIN")
            case.assertTrue(wide.locator("#collection").evaluate("el=>el.scrollWidth<=el.clientWidth"))
            browser_retry(wide, case)
            wide.close()
            browser_delivery(browser, case, *delivery)
            for width, height in ((375, 730), (1152, 754)):
                browser_commands(browser, case, dict(width=width, height=height))
                page = browser.new_page(viewport=dict(width=width, height=height))
                page.set_default_timeout(policy.acceptance.browser_ms)
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.goto(f"http://127.0.0.1:{host.server_address[1]}/#project/demo")
                expect(page.locator("#scopeFilter")).to_be_visible()
                browser_note_sources(page, case)
                browser_reranker_diagnostics(page, case)
                expect(page.locator("#storedStatus")).to_have_count(0)
                expect(page.locator("#account")).to_contain_text("Login disabled")
                page.evaluate("""()=>showAccount({enabled:true,username:"owner",
                              default_password:true,warning:"Local fixture warning"})""")
                expect(page.locator("#authWarning")).to_contain_text("Default or empty password")
                expect(page.locator("#account")).to_contain_text("Account owner")
                page.evaluate("""async()=>showAccount(await api("auth-status"))""")
                page.locator("#scopeFilter").select_option(label="Closed")
                expect(page.locator("#results")).to_contain_text("No matches")
                page.locator("#scopeFilter").select_option(label="Chats")
                expect(page.locator("#results")).to_contain_text("Mixed")
                case.assertTrue(page.locator(".filters").evaluate("el=>el.scrollWidth<=el.clientWidth"))
                case.assertEqual(page.evaluate("""() => {
                    const rows = [{prompt_tokens:80,cache_hit_tokens:60},
                                  {prompt_tokens:20,cache_hit_tokens:0},
                                  {prompt_tokens:300,cache_hit_tokens:null}].map(usage=>({usage}));
                    const total = usageStats(rows);
                    return [total.input,total.covered,total.pct,total.measured,
                            usageStats([rows[1]]).pct,usageStats([rows[2]]).pct];
                }"""), [400, 100, "60.0%", 2, "0.0%", "—"])
                page.get_by_text("Mixed", exact=True).last.click()
                expect(page.locator(".reply")).not_to_contain_text("0 files published")
                expect(page.locator(".reply .attachmentCount")).to_have_text("0 attachments")
                expect(page.locator(".reply .saveReply")).to_have_text("Download reply .md")
                expect(page.locator(".reply .fileActions")).to_have_count(0)
                with page.expect_download() as reply:
                    page.locator(".reply .saveReply").click()
                case.assertEqual(reply.value.path().read_text("utf-8"), "final reply")
                case.assertTrue(reply.value.suggested_filename.endswith(".md"))
                expect(page.locator("#messages details.activity")).to_have_count(1)
                expect(page.locator("#messages details.activity > small").first).to_be_hidden()
                expect(page.locator(".reply .actionLog > summary"),
                       "The reply must expose the recorded tool outcomes without a click. Inspect the replay "
                       "evidence and rerun py -3.13 -B test_start.py --only web-panel --browser.").to_contain_text(
                           re.compile("tool error|successful call"))
                expect(page.locator(".reply .actionLog ol")).to_be_hidden()
                page.locator(".reply .actionLog > summary").click()
                expect(page.locator(".reply .actionLog ol")).to_be_visible()
                expect(page.locator(".receiptList")).to_contain_text("for this request")
                page.locator(".reply .actionLog > summary").click()
                expect(page.locator("#meter")).to_be_hidden()
                expect(page.locator("#pause")).to_be_hidden()
                page.locator("#info").click()
                expect(page.locator('[data-action="pauseTicket"]')).to_be_visible()
                page.keyboard.press("Escape")
                expect(page.locator(".reply [data-copy]")).to_be_visible()
                expect(page.locator("#ticketNo")).to_have_text("#" + ticket["id"].removeprefix("T-"))
                page.locator("#message").fill("Unsent text")
                page.keyboard.press("Control+k")
                expect(page.locator("#filter")).to_be_focused()
                page.locator("#filter").press("ArrowDown")
                expect(page.locator(".ticket").first).to_be_focused()
                expect(page.locator(".ticket[aria-current=page]")).to_be_visible()
                active = page.locator(".ticket[aria-current=page]")
                case.assertTrue(active.locator("small[data-phase]").evaluate(
                    "el=>parseFloat(getComputedStyle(el).fontSize)>0"), "The current phase needs visible text.")
                expect(active.locator(".short")).to_contain_text(ticket["id"].removeprefix("T-"))
                reveal = page.locator(".ticketRow").filter(has=active).locator(".revealTitle")
                reveal.press("Enter")
                expect(reveal).to_have_attribute("aria-expanded", "true")
                with page.expect_response(lambda response: response.request.method == "POST" and
                        json.loads(response.request.post_data or "{}").get("id") == "ticket-list"):
                    page.locator("#refresh").click()
                expect(reveal).to_have_attribute("aria-expanded", "true")
                reveal.click()
                expect(reveal).to_have_attribute("aria-expanded", "false")
                page.locator("#sessionInfo summary").click()
                expect(page.locator("#account")).to_be_visible()
                page.locator("#sessionInfo summary").click()
                browser_settings(page, case)
                browser_library(page, case)
                page.locator("#cluster").click()
                expect(page.locator("#clusterDialog")).to_be_visible()
                expect(page.locator("#clusterList")).to_contain_text("Heartbeat expiry")
                page.locator('#clusterList [name="reason"]').first.fill("Testing drain")
                page.locator('[data-node-action="drain"]').first.click()
                expect(page.locator("#clusterList")).to_contain_text("Testing drain")
                page.locator('[data-node-action="online"]').first.click()
                expect(page.locator('[data-node-action="drain"]').first).to_be_visible()
                page.keyboard.press("Escape")
                if width == 375:
                    page.keyboard.press("Escape")
                    expect(page.locator("#side")).to_be_hidden()
                page.locator("#messages details.activity summary").first.click()
                expect(page.locator("#messages .step").first).to_be_visible()
                page.locator("#messages details.activity summary").first.click()
                case.assertTrue(page.evaluate("""() => ['.topbar','#send','#views','#bottom'].every(s=>{
                    const element=document.querySelector(s);
                    return element.scrollWidth<=element.clientWidth;
                })"""))
                page.locator('[data-view="files"]').click()
                expect(page.locator('#fileListFilter')).to_be_hidden()
                expect(page.locator('#fileListPages')).to_be_hidden()
                expect(page.locator('#fileRows .file small')).to_contain_text("bytes")
                page.locator("#fileFilters summary").click()
                expect(page.locator('#fileListFilter [name="limit"]')).to_have_value(str(policy.console.file_page_items))
                page.locator('#fileListFilter [name="pattern"]').fill("**/*.md")
                page.locator("#fileListFilter button").first.click()
                expect(page.locator("#fileRows")).to_contain_text("No matching files")
                page.locator('#fileListFilter [name="pattern"]').fill("**/*.txt")
                page.locator('#fileListFilter [name="limit"]').fill("1")
                page.locator('#fileListFilter [name="offset"]').fill("1")
                page.locator("#fileListFilter button").first.click()
                expect(page.locator("#fileRows")).to_contain_text("Offset exceeds")
                page.locator("#fileListPrev").click()
                expect(page.locator("#fileRange")).to_have_text("1 file")
                case.assertTrue(page.locator("#files").evaluate("el=>el.scrollWidth<=el.clientWidth"))
                page.locator('#files .file').first.click()
                expect(page.locator("#contents")).to_contain_text("Start")
                preview_link = page.url
                page.reload()
                expect(page.locator("#contents")).to_contain_text("Start")
                expect(page.locator('[name="pattern"]')).to_have_value("**/*.txt")
                expect(page.locator('#fileListFilter [name="limit"]')).to_have_value("1")
                page.go_back()
                expect(page.locator("#preview")).to_be_hidden()
                expect(page.locator("#files")).to_be_visible()
                page.go_back()
                expect(page.locator("#message")).to_have_value("Unsent text")
                page.go_forward()
                expect(page.locator("#files")).to_be_visible()
                other = browser.new_page(viewport=page.viewport_size)
                other.goto(preview_link)
                expect(other.locator("#contents")).to_contain_text("Start")
                expect(other.locator('#fileListFilter [name="pattern"]')).to_have_value("**/*.txt")
                with other.expect_download() as original:
                    other.locator("#download").click()
                case.assertEqual(original.value.suggested_filename, "Notes.txt")
                case.assertEqual(original.value.path().read_bytes(), b"Start\n"+b"x"*16003+b"Needle one\nNeedle two")
                other.close()
                page.locator("#clearFileList").click()
                page.locator('#files .file').first.click()
                expect(page.locator("#contents")).to_contain_text("Start")
                page.locator("#fileNext").click()
                expect(page.locator("#contents")).to_contain_text("Needle two")
                page.locator("#fileFind summary").click()
                page.locator("#fileQuery").fill("Needle")
                page.locator("#fileQuery").press("Enter")
                expect(page.locator("#contents mark")).to_have_text("Needle")
                page.locator("#fileMatch").click()
                expect(page.locator("#contents")).to_have_text("Needle two")
                page.locator("#fileBack").click()
                expect(page.locator("#contents")).to_contain_text("Needle one")
                case.assertTrue(page.locator("#preview").evaluate("el=>el.scrollWidth<=el.clientWidth"))
                page.keyboard.press("Escape")
                page.locator('[data-view="chat"]').click()
                expect(page.locator("#message")).to_have_value("Unsent text")
                page.locator('[data-view="activity"]').click()
                browser_activity(page, case, errors, ticket["id"])
                page.locator("#graphMode").click()
                page.wait_for_function("""() => {
                    const graph = document.querySelector(".connectors");
                    return graph?.querySelectorAll("path").length === 6 &&
                        graph.getBoundingClientRect().height > 250;
                }""")
                case.assertTrue(page.locator("body").evaluate("el=>el.scrollWidth<=el.clientWidth"))
                page.locator("#checkpoint").click()
                page.locator("#probeModel").click()
                expect(page.locator("#nodeReport dl")).to_contain_text("installed")
                page.keyboard.press("Escape")
                page.locator(".edge").first.click()
                page.locator('#trace [data-anchor="input"]').first.wait_for()
                expect(page.locator("#trace")).to_contain_text("Vector cache")
                for label in ("Tools selection", "Skills selection", "Memory selection", "Selection input"):
                    expect(page.locator("#trace")).to_contain_text(label)
                selection = page.evaluate("""() => {
                    const el=document.createElement("div");
                    el.innerHTML=recallSelections({
                        retrieval_ms:{memory:{embedding_ms:60081,embedding_queue_ms:81,embedding_transport_ms:60000}},
                        memory_lookup:{state:"shown",vector_error:"timed out",fulltext:{passages:1},
                            candidates:[{number:1,position:1,lexical_rank:1,origin:"user_input"}],
                            rerank:{state:"selected",elapsed_ms:426,selected:[1]}}
                    });
                    return [el.querySelector("summary").textContent,el.textContent];
                }""")
                for detail in ("Vector lookup failed", "Full text available", "Embedding 60081 ms", "Selector 426 ms"):
                    case.assertIn(detail, selection[0])
                for detail in ("Queue wait · 81 ms", "Transport · 60000 ms", "timed out", "Full text rank 1"):
                    case.assertIn(detail, selection[1])
                replay = page.evaluate("""() => ({
                    origins: methodLinks({offered:["memory"],tool_lookup:{rerank:{backend:"vector"}},
                        origins:{tools:{memory:[{kind:"search_reader",number:8,invocation:"8/0",search:5}]},
                                 references:{sample:[{kind:"selected",search:7,candidate:2}]}}}),
                    chat: methodLinks({offered:["memory"],tool_lookup:{rerank:{backend:"chat"}},
                        origins:{tools:{memory:[{kind:"direct"}]},
                                 references:{sample:[{kind:"selected",search:9,candidate:1}]}}}),
                    missing: [null,"Old string",{source:"old"},[],[null],[{}],[{kind:"checklist_index",index:"bad"}]].map(value=>{
                        const detail={offered:["alpha"],origins:{tools:{alpha:value}}};
                        return [methodLinks(detail),toolRow(detail,{name:"alpha",description:"Saved request"},0)];
                    }),
                    grammar: wireChannel({format:{anyOf:[{type:'object'}]}}),
                    plain: wireChannel({messages:[]}),
                    fragments: recallSelections({tool_lookup:{state:"no_match",query:"combined text",
                        shortlist:["alpha","beta"],shortlist_triggers:[2,1],
                        triggers:[{origin:"receipt",invocation:"9/0",query:"read <table>\\nrow"},
                                  {origin:"activity",query:"compare columns"}]}}),
                    combined: recallSelections({memory_lookup:{query_mode:"combined",
                        candidates:[{position:1,number:9,origin:"user_input",lexical_rank:1},
                            {position:2,number:8,origin:"todo_assignment",vector_rank:1,cosine:0},
                            {position:3,number:6,origin:"model_output",vector_rank:2,lexical_rank:4,cosine:0.9}],query:"child <reply>",
                        triggers:[{origin:"activity",invocation:"2/0",query:"child <reply>"}],
                        rerank:{backend:"reranker",state:"selected",selected:[],batches:[
                            {request:{query:"child <reply>",documents:["choice"]},response:""}]}}}),
                    historical: recallSelections({memory_lookup:{state:"no_history",query:"whole\\nquery"}}),
                    notes: recallSelections({note_lookup:{shortlist:[{name:"Name",id:"private_id",source:"user",cosine:.5}],
                        failure:{query:"failed read"},repeat:{query:"same output"},
                        rerank:{state:'selected',elapsed_ms:0,selected:[2],
                        cited_sources:{S1:{origin:'Assignment',text:'Compare <tables>',candidates:[2]}},
                        unresolved_sources:[1],
                        thinking:'hidden',request:{messages:[{role:'user',content:'Task <input> and candidates'}]}}}}),
                    compared: recallSelections({note_lookup:{rerank:{state:'selected',selected:[4],batches:[
                        {selected:[2],cited_sources:{S1:{origin:'Activity',text:'provisional',candidates:[2]}}},
                        {selected:[4],comparison:true,cited_sources:{S2:{origin:'Receipt',text:'winner',candidates:[4]}}}
                    ]}}}),
                    empty: recallSelections({tool_lookup:{rerank:{state:'selected',selected:[]}}}),
                    failed: recallSelections({memory_lookup:{rerank:{state:'unavailable',reason:'invalid_selection',response:'hidden'}}}),
                    cached: recallSelections({tool_lookup:{rerank:{state:'selected',selected:[1],reused:true}}}),
                    absent: recallSelections({}),
                    recall: memoryRows({memory_lookup:{shown:[{index:1,number:17,view:'input'}]}},'quoted text','Memory'),
                    reply: modelText('{"reply":"hello"}'),
                    tool: modelText('{"calls":[{"name":"example","arguments":{}}]}')
                })""")
                check = unittest.TestCase()
                for item in ("Reference · sample", "Vector match", "Candidate 2", "Search 7", "Receipt 8/0", "Search 5", 'data-round="8"'):
                    check.assertIn(item, replay["origins"])
                for item in ("Reference · sample", "Chat selector match", "Direct tool"):
                    check.assertIn(item, replay["chat"])
                for reasons, raw in replay["missing"]:
                    check.assertIn("Source not recorded", reasons)
                    check.assertIn("Source not recorded", raw)
                    check.assertIn("Saved request", raw)
                    check.assertNotIn("Old string", reasons + raw)
                check.assertEqual(replay["grammar"], "JSON Schema sent")
                check.assertEqual(replay["plain"], "No wire schema recorded")
                fragments = replay["fragments"]
                check.assertIn("Vector queries", fragments)
                check.assertNotIn("combined text", fragments)
                positions = [fragments.index(s) for s in ("Trigger 1", "receipt · 9/0", "read &lt;table&gt;\nrow",
                                                            "Trigger 2", "activity", "compare columns")]
                check.assertEqual(positions, sorted(positions))
                check.assertIn("1 · alpha · Trigger 2\n2 · beta · Trigger 1", fragments)
                for item in ("Failure query", "failed read", "Repeat query", "same output"):
                    check.assertIn(item, replay["notes"])
                combined = replay["combined"]
                for value in ("Vector query", "Text for matching", "child &lt;reply&gt;", "Query sources",
                              "1 source", "Source 1", "activity · 2/0",
                              "Reranker query", "Reranker output", "Empty selection"):
                    check.assertIn(value, combined)
                check.assertNotIn("child <reply>", combined)
                check.assertNotIn("Source 2", combined)
                check.assertNotIn("Vector queries", combined)
                check.assertIn("Memory candidates", combined)
                check.assertNotIn("undefined", combined)
                check.assertIn("1 · Round 9 · user_input · Full text rank 1\n", combined)
                check.assertIn("2 · Round 8 · todo_assignment · Vector rank 1 · Cosine 0\n", combined)
                check.assertIn("3 · Round 6 · model_output · Vector rank 2 · Cosine 0.9 · Full text rank 4", combined)
                check.assertIn("Vector query", replay["historical"])
                check.assertIn("whole\nquery", replay["historical"])
                check.assertNotIn("Trigger 1", replay["historical"])
                check.assertIn("Selected 2 · Selector 0 ms", replay["notes"])
                check.assertIn("Task &lt;input&gt; and candidates", replay["notes"])
                check.assertIn("Vector candidates", replay["notes"])
                check.assertIn("Visible in this request", replay["notes"])
                check.assertIn("Cited source S1 · Assignment", replay["notes"])
                check.assertIn("Candidate 2", replay["notes"])
                check.assertIn("Compare &lt;tables&gt;", replay["notes"])
                check.assertIn("Unresolved source references", replay["notes"])
                check.assertIn("Preliminary batch 1", replay["compared"])
                check.assertNotIn("Cited source S1", replay["compared"])
                check.assertIn("Final choice · Cited source S2", replay["compared"])
                check.assertIn("Candidate 4", replay["compared"])
                check.assertNotIn("Cited source", replay["empty"])
                check.assertIn("Empty selection", replay["empty"])
                check.assertIn("Selection unavailable", replay["failed"])
                check.assertIn("invalid_selection", replay["failed"])
                check.assertIn("No new generation", replay["cached"])
                check.assertEqual("", replay["absent"])
                for key in ("notes", "cached", "failed"):
                    check.assertNotIn("private_id", replay[key])
                    check.assertNotIn("hidden", replay[key])
                check.assertIn("Memory 1", replay["recall"])
                check.assertIn('data-round="17"', replay["recall"])
                check.assertIn("quoted text", replay["recall"])
                check.assertIn("Original model output", replay["reply"])
                check.assertIn("Requested example", replay["tool"])
                # Existing archives can contain operation hints from the former selector.
                actions = page.evaluate("""() => {
                    const row={number:1,request:{},calls:[],receipts:[],tool_sources:{example:[
                        {kind:"selected",candidate:1},{kind:"selected",candidate:1,action:"open"},
                        {kind:"lookup_action",action:"save"}]},
                        tool_lookup:{rerank:{state:"selected",selected:[1],operations:["example.open","example.save"],
                            batches:[{selected:[1],operations:["example.provisional"]},{comparison:true,selected:[1],
                                unresolved_operations:[{position:3,reason:"unknown_operation"}]}]}}};
                    return [recallSelections(row),forkTrace(row),forkTrace(row,true)];
                }""")
                for view in actions:
                    check.assertEqual(view.count("example.open · Offered by this selection"), 1)
                    check.assertIn("example.save · Suggested · No offer from this selection", view)
                    check.assertIn("Final choice · Unresolved action 3 · unknown_operation", view)
                    check.assertNotIn("example.provisional", view)
                limited, inventory, heading, fitted, branch, failures, missing, invalid = page.evaluate("""() => {
                    const tools={context:[{kind:"failed_call",action:"read"}]},references={fetch_url:[{kind:"directory"}]};
                    const matches=["context","fetch_url"];
                    const row={number:1,request:{},calls:[],receipts:[],offered:["context"],
                        tool_sources:tools,tool_references:references,
                        origins:{tools,references,parts:[],system_ends:[1],system_order:["tools"]},
                        retrieval:{automatic:true,selected:matches,offered:[],referenced:[]},
                        tool_lookup:{matches,rerank:{state:"selected",selected:[1,2],operations:["context.match"]}}};
                    const recorded=[recallSelections(row),methodLinks(row),systemSections(row,"x",0)[0].title];
                    const branch=forkTrace(row,true);
                    tools.context.push({kind:"selected",candidate:1});
                    references.fetch_url.push({kind:"selected",candidate:2});
                    row.retrieval.offered.push("context");
                    row.retrieval.referenced.push("fetch_url");
                    const fitted=recallSelections(row);
                    const batches=[{state:"selected",selected:[1],request:{},operations:["context.match"],
                        unresolved_operations:[{position:2,reason:"unselected_tool"}]},
                        {state:"unavailable",comparison:true,reason:"context_length_exceeded"}];
                    const failed={...row,tool_sources:{},tool_references:{},
                        tool_lookup:{matches:[],rerank:{state:"unavailable",batches,reason:batches[1].reason}}};
                    const views=()=>[recallSelections(failed),forkTrace(failed),forkTrace(failed,true)];
                    const failures=views();
                    batches[0].template="unused-key";
                    Object.assign(batches[1],{reason:"missing_template",template:"recall.selector"});
                    failed.tool_lookup.rerank.reason=batches[1].reason;
                    const missing=views();
                    failed.tool_lookup.rerank={state:"unavailable",reason:"invalid_template",template:"selector_collections.tools"};
                    return [...recorded,fitted,branch,failures,missing,views()];
                }""")
                check.assertIn(">None</div>", limited)
                check.assertIn("context.match · Suggested · No offer from this selection", limited)
                check.assertIn("Failed call · Action read", inventory)
                check.assertNotIn("Automatic match", inventory)
                check.assertEqual(heading, "Tool discovery")
                check.assertIn("context\nReference · fetch_url", fitted)
                check.assertIn("1 tool offered", branch)
                check.assertIn("context.match · Suggested · No offer from this selection", branch)
                for view in failures:
                    check.assertIn("Preliminary batch 1 · Unresolved action 2 · unselected_tool", view)
                    check.assertIn("Final choice", view)
                    check.assertEqual(view.count("context_length_exceeded"), 1)
                    check.assertNotIn(" · Template ", view)
                    check.assertNotIn("context.match", view)
                    check.assertNotIn("Offered by this selection", view)
                for view in missing:
                    check.assertEqual(view.count("missing_template · Template recall.selector"), 1)
                    check.assertNotIn("unused-key", view)
                for view in invalid:
                    check.assertEqual(view.count("invalid_template · Template selector_collections.tools"), 1)
                note_views = page.evaluate("""() => {
                    const opened={id:"private-a",revision:"a",index:1,source:"opened",path:["Inspected"]};
                    const other={id:"private-b",revision:"b",index:3,source:"user",path:["Selected"],candidate_number:2};
                    return [{state:"selected",selected:[2,4]},{state:"selected",selected:[]},{state:"unavailable"}]
                    .map(rerank=>{
                        const matches=rerank.selected?.length?[other,{...other,id:"hidden",index:5,candidate_number:4}]:[];
                        const choices=matches.length?[opened,other]:[opened];
                        const row={note_lookup:{rerank,opened:[opened],matches},note_matches:[opened,...matches],
                            origins:{state:{checklist_choices:choices}},
                            notes:choices.map(n=>({...n,shown:true,overview:n.path[0]})),
                            memory_lookup:{rerank:{state:"selected",selected:[4,2,3]},
                                shown:[{position:2,index:1,number:5},{position:4,index:2,number:7}]}};
                        return [recallSelections(row),selectorTrace(row)];
                    });
                }""")
                for index, (selection, menu) in enumerate(note_views):
                    check.assertNotIn("Inspected", selection)
                    check.assertIn("Skill 1 (opened) · Inspected", menu)
                    check.assertNotIn("private-", selection + menu)
                    check.assertIn("Candidate 2 → Memory 1 · Round 5\nCandidate 4 → Memory 2 · Round 7", selection)
                    check.assertNotIn("Candidate 3 → Memory", selection)
                    check.assertNotIn("Skill 5", selection)
                    if index:
                        check.assertIn(">None</div>", selection)
                    else:
                        check.assertIn("Candidate 2 → Skill 3 · Selected", selection)
                        check.assertIn("Skill 3 (candidate 2) · Selected", menu)
                evidence = page.evaluate("""()=>{
                    const choices=[{index:2,id:"internal-id",revision:"internal-key"}];
                    const detail={origins:{state:{checklist_choices:choices}},note_matches:[
                        {...choices[0],path:["Review","Library name"]}],
                        offered:["memory"],messages:[{tool_calls:[
                            {function:{name:"checklist",arguments:{action:"open",index:2}}}]}]};
                    return [methodLinks(detail),checklistEvidence(detail),checklistEvidence({...detail,
                        observations:{"1/0":{name:"checklist",operation:"checklist.open",ok:false}}}),
                        methodLinks({...detail,offered:["memory","todo"],origins:{...detail.origins,
                            references:{exec:[{kind:"directory"}],context:[{kind:"directory"}]}}})];
                }""")
                check.assertIn("2 available tools · 2 references", evidence[3])
                check.assertIn("memory", evidence[0])
                check.assertIn("Reference · exec", evidence[3])
                check.assertIn("Reference · context", evidence[3])
                check.assertNotIn("Reference · memory", evidence[3])
                check.assertNotIn("internal-", "".join(evidence))
                check.assertIn("Requested checklist.open", evidence[1])
                check.assertIn("No Skill receipt recorded", evidence[1])
                check.assertIn("checklist.open failed", evidence[2])
                blocks = page.evaluate("""() => {
                    const body = {
                        messages: [
                            {role:"user",content:"Original task"},
                            {role:"assistant",content:[{type:"tool_use",id:"a",name:"exec",input:{}}]},
                            {role:"user",content:[{type:"tool_result",tool_use_id:"a",content:"Tool receipt"}]}
                        ], system:"System guidelines"
                    };
                    const input = inputView({offered:["exec","todo"]},body);
                    const events = [
                        {type:"content_block_start", index:0, content_block:{type:"tool_use",name:"exec",input:{}}},
                        {type:"content_block_delta", index:0, delta:{partial_json:'{"argv":'}},
                        {type:"content_block_delta", index:0, delta:{partial_json:'["sample"]}'}}
                    ];
                    return [input, outputView({}, {response:events.map(x=>"event: "+x.type+"\\ndata: "+JSON.stringify(x)).join("\\n")})];
                }""")
                check.assertLess(blocks[0].index("System guidelines"), blocks[0].index("Original task"))
                check.assertEqual(blocks[0].count("User input"), 1)
                check.assertIn("exec result", blocks[0])
                check.assertIn("Tool receipt", blocks[0])
                check.assertIn("exec, todo", blocks[0])
                check.assertIn("Requested exec", blocks[1])
                check.assertIn("sample", blocks[1])
                native = page.evaluate("""() => {
                    const tools=[{type:"function",function:{name:"exec"}}];
                    const request=JSON.stringify({tools,options:{num_ctx:8192}});
                    const items=[{message:{thinking:"reasoning fixture",content:""}},
                        {message:{content:"",tool_calls:[{function:{name:"means",arguments:{query:"Help"}}}]}},
                        {message:{content:"",tool_calls:[{function:{name:"exec",arguments:{}}}]}}];
                    const raw=items.map(x=>JSON.stringify(x)).join("\\n");
                    const example=JSON.stringify({calls:[{name:"example",arguments:{}}]});
                    return [outputView({},{request,response:raw}),outputView({},{
                        request,response:JSON.stringify({content:[{type:"text",text:example}]})})];
                }""")
                check.assertLess(native[0].index("reasoning fixture"), native[0].index("Tool call · means"))
                check.assertLess(native[0].index("Tool call · means"), native[0].index("Tool call · exec"))
                check.assertIn("Call 2 · arguments", native[0])
                check.assertNotIn("Requested example", native[1])
                check.assertIn("Assistant", native[1])
                expect(page.locator("#trace .inspectorStats")).not_to_have_attribute("open", "")
                page.locator("#trace [data-compare]").first.click()
                expect(page.locator("#samplePrompts")).to_be_disabled()
                page.locator("#promptField").select_option(label="todo · Description")
                original = page.locator("#originalPrompt").input_value()
                page.locator("#editedPrompt").fill("Changed description")
                page.locator("#pairCount").fill("2")
                first = dict(here=[dict(name="memory", arguments=dict(action="conversation", turns=[1]))])
                second = dict(here=[dict(name="memory", arguments=dict(action="conversation", turns=[2]))])
                case.steps = iter([first, second, "Same", "Same"])
                page.locator("#samplePrompts").click()
                expect(page.locator("#compareStatus")).to_contain_text("4 samples")
                expect(page.locator("#compareResults")).to_contain_text("Same calls, different arguments")
                expect(page.locator("#compareResults")).to_contain_text("Identical replies")
                case.assertEqual([row["todo"]["description"] for row in case.offered[-4:]],
                                 [original, "Changed description", "Changed description", original])
                case.assertTrue(page.locator("#compare").evaluate("d=>d.scrollWidth<=d.clientWidth"))
                page.locator("#originalPrompt").fill("Changed description")
                expect(page.locator("#samplePrompts")).to_be_disabled()
                page.locator("#originalPrompt").fill("Another baseline")
                page.locator("#pairCount").fill("1")
                case.steps = iter([first, second])
                page.locator("#samplePrompts").click()
                expect(page.locator("#compareStatus")).to_contain_text("2 samples")
                case.assertEqual([row["todo"]["description"] for row in case.offered[-2:]],
                                 ["Another baseline", "Changed description"])
                page.locator("#resetPrompt").click()
                expect(page.locator("#originalPrompt")).to_have_value(original)
                expect(page.locator("#editedPrompt")).to_have_value(original)
                case.steps = iter([first, first, first, "Control reply", "Prompt reply", "Note reply"])
                page.locator("#forkMode").click()
                profile = page.locator("#compareProfile")
                expect(page.locator("#forkAuto")).to_be_checked(checked=policy.fork.until_return)
                expect(page.locator("#forkCount")).to_have_value(str(policy.fork.sample_decisions))
                profile.select_option("alternate")
                expect(page.locator("#forkAuto")).to_be_checked(checked=policy.fork.until_return)
                expect(page.locator("#forkCount")).to_have_value(str(policy.fork.sample_decisions))
                profile.select_option("pc")
                page.locator("#forkStudy").select_option("rebuild" if width == 1152 else "control")
                if width == 1152:
                    expect(page.locator("#forkSource")).to_contain_text("including the first decision")
                expect(page.locator("#forkAuto")).to_be_checked(checked=policy.fork.until_return)
                expect(page.locator("#forkCount")).to_have_value(str(policy.fork.sample_decisions))
                expect(page.locator("#forkLifetime")).to_have_text(str(policy.fork.idle_minutes))
                page.locator("#forkAuto").uncheck()
                page.locator("#forkCount").fill("1")
                page.locator("#forkEdits > summary").click()
                expect(page.locator("#forkNew")).to_have_text("Run one branch")
                page.locator("#forkPrompt").fill("Additional rule")
                expect(page.locator("#forkNew")).to_have_text("Run two branches")
                page.locator("#forkNote").fill("Additional note")
                expect(page.locator("#forkNew")).to_have_text("Run three branches")
                page.locator("#forkNew").click()
                expect(page.locator("#forkMore")).to_be_visible()
                expect(page.locator("#forkResults section")).to_have_count(3)
                if width == 1152:
                    expect(page.locator("#forkResults")).to_contain_text("Rebuilt input")
                page.locator("#forkResults section > details").first.locator("summary").first.click()
                case.assertTrue(page.locator("#compare").evaluate("d=>d.scrollWidth<=d.clientWidth"))
                paused = set(case.ctx.forks.waiting)
                interrupted = []

                def fail_before_send(route):
                    body = route.request.post_data_json
                    if body["id"] != "ticket-fork" or "cursor" not in body["input"]:
                        return route.continue_()
                    interrupted.append(body["input"]["cursor"])
                    route.abort()

                page.route("**/rpc/demand_engine/run", fail_before_send)
                page.locator("#forkMore").click()
                expect(page.locator("#forkStatus")).to_contain_text("Continuation unconfirmed")
                page.unroute("**/rpc/demand_engine/run", fail_before_send)
                case.assertCountEqual(interrupted, paused)
                case.assertEqual(set(case.ctx.forks.waiting), paused)
                expect(page.locator("#forkResults section > details")).to_have_count(3)
                page.locator("#forkMore").click()
                expect(page.locator("#forkStatus")).to_contain_text("Branches stopped")
                expect(page.locator("#forkResults section > details")).to_have_count(6)
                expect(page.locator("#forkExport")).to_be_visible()
                case.assertFalse(case.ctx.forks.waiting)
                discover = dict(here=[dict(name="means", arguments=dict(collection="tools", query="publish"))])
                case.steps = iter([first] * 3 + [discover] * 3)
                page.locator("#forkNew").click()
                expect(page.locator("#forkMore")).to_be_visible()
                paused = set(case.ctx.forks.waiting)

                def lose_response(route):
                    body = route.request.post_data_json
                    if body["id"] != "ticket-fork" or "cursor" not in body["input"]:
                        return route.continue_()
                    case.assertTrue(route.fetch().ok)
                    route.abort()

                page.route("**/rpc/demand_engine/run", lose_response)
                page.locator("#forkMore").click()
                expect(page.locator("#forkStatus")).to_contain_text("Continuation unconfirmed")
                page.unroute("**/rpc/demand_engine/run", lose_response)
                successors = set(case.ctx.forks.waiting)
                case.assertEqual(len(successors), 3)
                case.assertTrue(paused.isdisjoint(successors))
                page.locator("#forkMore").click()
                expect(page.locator("#forkStatus")).to_contain_text("cannot resume")
                expect(page.locator("#forkMore")).to_be_hidden()
                case.assertEqual(set(case.ctx.forks.waiting), successors)
                content = "Private\nπ"
                publish = dict(here=[dict(name="publish", arguments=dict(path="example.bin", text=content))])
                case.steps = iter([discover] * 3 + [publish] * 3 + ["First", "Second", "Third"])
                page.locator("#forkAuto").check()
                expect(page.locator("#forkCount")).to_be_disabled()
                page.locator("#forkNew").click()
                expect(page.locator("#forkStatus")).to_contain_text("Branches stopped", timeout=policy.acceptance.fork_wait_ms)
                case.assertFalse(case.ctx.forks.waiting, "Restart must discard all three unreachable continuations")
                downloads = page.locator("#forkResults button").filter(has_text="example.bin")
                expect(downloads).to_have_count(3)
                expect(page.locator("#forkResults section > div > .fileChecksum")).to_have_count(3)
                expect(page.locator("#forkResults section > h2").first).to_contain_text("1 private download")
                case.assertEqual(page.evaluate("""()=>branchFiles([
                    {receipts:[{name:"publish",ok:true}]},
                    {receipts:[{name:"publish",ok:true,outcome_unknown:true}]},
                    {delivery:{files:["earlier.txt"]}},
                    {files:[{path:"ready.txt"}]}])"""), 1,
                    "Count only the supplied branch downloads, never successful-looking receipts or earlier paths.")
                with page.expect_download() as saved:
                    downloads.first.click()
                case.assertEqual(saved.value.path().read_bytes(), content.encode("utf8"))
                case.assertEqual(saved.value.suggested_filename, "example.bin")
                case.assertFalse(case.ctx.forks.waiting)
                case.assertEqual([f["path"] for f in case.invoke("ticket-files", id=ticket["id"])["items"]], ["Notes.txt"])
                rendered = page.evaluate("""()=>{
                    const action = {name:"example",arguments:{value:"<input>"}};
                    const row = {number:1, request:{}, calls:[], receipts:[],
                        notes:[{shown:false,overview:"Hidden candidate"},{shown:true,index:2,overview:"Visible candidate"}],
                        text:JSON.stringify({calls:[action]})};
                    return [forkTrace({...row,diagnostic:"Incomplete call"},true),
                        forkTrace({...row,calls:[{function:action}],
                            receipts:[{invocation:"1/0",name:"example",submission_index:0,arguments:action.arguments,
                                header:"Read failed",text:"Unavailable",ok:false}]},true)];
                }""")
                case.assertNotIn("Hidden candidate", rendered[0])
                case.assertIn("Visible candidate", rendered[0])
                case.assertIn("Incomplete call", rendered[0])
                case.assertNotIn("<b>Decision</b> example", rendered[0])
                case.assertIn("0 receipts", rendered[0])
                case.assertIn("Skill 2", rendered[1])
                case.assertIn("&lt;input&gt;", rendered[1])
                case.assertNotIn("<input>", rendered[1])
                case.assertIn("1 receipt", rendered[1])
                case.assertIn("Read failed", rendered[1])
                case.assertIn("1/0 · example · Call 1", rendered[1])
                case.assertFalse(case.ctx.forks.waiting)
                page.keyboard.press("Escape")
                browser_selector_comparison(page, case, first, "alternate" if width == 1152 else "pc")
                if width == 1152:
                    attempts = []

                    def lose_first_response(route):
                        request = json.loads(route.request.post_data or "{}")
                        if request.get("id") != "ticket-message":
                            return route.continue_()
                        response = route.fetch()
                        attempts.append((request["input"]["request_id"], response.status))
                        if len(attempts) == 1:
                            return route.abort()
                        route.fulfill(response=response)

                    page.route("**/rpc/demand_engine/run", lose_first_response)
                    page.locator('[data-view="chat"]').click()
                    text = "Check the resend path"
                    page.locator("#message").fill(text)
                    page.locator("#submit").click()
                    page.locator("#banner").wait_for()
                    page.reload()
                    expect(page.locator("#message")).to_have_value(text)
                    page.locator("#message").fill("")
                    page.locator("#message").fill(text)
                    page.locator("#submit").click()
                    expect(page.locator("#message")).to_have_value("")
                    page.reload()
                    page.get_by_text(text, exact=True).first.wait_for()
                    case.assertEqual(len(attempts), 2)
                    case.assertEqual(attempts[0], attempts[1])
                    case.assertEqual(attempts[0][1], 200)
                    case.assertEqual(page.locator("#messages").inner_text().count(text), 1)
                    page.unroute("**/rpc/demand_engine/run", lose_first_response)
                    browser_ticket_options(page, case)
                case.assertFalse(errors, errors)
                page.close()
            browser_navigation(browser, case, delivery[0])
            browser_schedule(browser, case, scheduled["id"])
            browser_chat_history(browser, case)
            browser_checkpoints(browser)
            browser.close()
        browser_benchmark(case)
        browser_receipt_boundary()
    finally:
        case.doCleanups()


def browser_chat_history(browser, case):
    """Archive a conversation, retrieve it and continue before deleting it."""
    from unittest.mock import patch
    from playwright.sync_api import expect

    root = f"http://127.0.0.1:{case.ctx.http.server_address[1]}/#"
    runtime = case.ctx.runtime
    errors = []
    page = browser.new_page(viewport=dict(width=1280, height=800))
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_default_timeout(policy.acceptance.browser_ms)
    reason = ("Archive must hide only the selected chat and permit a follow-up after restoring it. "
              "Inspect ticket-edit, the sidebar filters and workspace.js. "
              "Rerun py -3.13 -B test_start.py --only web-panel --browser.")
    case.steps = iter(["Original response", "Follow-up response"])

    def submit(text):
        page.locator("#model").select_option("pc")
        page.locator("#message").fill(text)
        page.locator("#submit").click()

    def edit(action):
        page.locator("#info").click()
        control = page.locator(f'#editor [data-action="{action}"]')
        expect(control).to_be_visible()
        expect(page.locator('#editor [name="verdict"]')).to_have_count(0)
        control.click()
        expect(page.locator("#editor"), reason).to_be_hidden()

    def overview():
        page.goto(root + "project/demo")
        page.reload()
        expect(page.locator("#scopeFilter")).to_be_visible()

    with patch.object(runtime, "dispatch", type(runtime).dispatch.__get__(runtime)):
        overview()
        page.locator("#new").click()
        expect(page.locator("#title")).to_have_text("New chat")
        submit("Original message for archived history")
        expect(page.locator(".reply .prose")).to_have_text("Original response")
        chat = page.url.split("#")[-1]
        row = page.locator(f'#tickets [data-id="{chat}"]')
        expect(row).to_be_visible()
        edit("archiveChat")
        expect(row, reason).to_have_count(0)
        overview()
        entry = page.locator(f'#results [data-open="{chat}"]')
        expect(entry, reason).to_have_count(0)
        page.locator("#scopeFilter").select_option(label="Archived")
        expect(entry, reason).to_be_visible()
        page.locator("#archivedChats").click()
        expect(row, reason).to_be_visible()
        row.click()
        expect(page.locator(".reply .prose"), reason).to_have_text("Original response")
        page.set_viewport_size(dict(width=375, height=730))
        edit("restoreChat")
        overview()
        expect(entry, reason).to_be_visible()
        entry.click()
        expect(page, reason).to_have_url(root + chat)
        submit("Continue this restored chat")
        expect(page.locator(".reply .prose"), reason).to_have_text(["Original response", "Follow-up response"])
        page.reload()
        expect(page.locator("#messages > .bubble"), reason).to_have_text(
            ["Original message for archived history", "Continue this restored chat"])
        expect(page, reason).to_have_url(root + chat)
        page.locator("#info").click()
        page.locator('#editor [data-action="removeTicket"]').click()
        expect(page.locator("#editorTitle")).to_have_text("Delete chat?")
        expect(page.locator("#editor")).to_contain_text(chat)
        page.locator('#change [type="submit"]').click()
        expect(page.locator("#editor")).to_be_hidden()
        expect(page.locator("#scopeFilter")).to_be_visible()
        page.reload()
        expect(page.locator("#scopeFilter")).to_be_visible()
        expect(entry).to_have_count(0)
        page.locator("#scopeFilter").select_option(label="Archived")
        expect(entry).to_have_count(0)
        case.assertNotIn(chat, [item["id"] for item in case.invoke("ticket-list", project="demo")["items"]])
    page.close()
    case.assertFalse(errors, errors)


def browser_benchmark(case):
    """Interrupt a concurrent offline batch after acknowledgement and resume it through the public command."""
    import hashlib
    import json
    import os
    import secrets
    import threading
    from unittest.mock import patch
    import test_start
    from ai_new.modules.agent_test.private import _benchmark
    from hive_policy import ticket_owner
    from string import Template
    from _prompt_fixture import assignment, load

    questions = ["What is the first item?\nA\nB\nRef QP-125", "What is the last item?\nβ\nα\nRef XK-491"]
    cases = [dict(prompt=text, sha256=hashlib.sha256(text.encode()).hexdigest(), answers=["Expected only"])
             for text in questions]
    follow = "Please send the revised summary."
    last = "Please resend the revised file."
    child = "Complete the first summary."
    labels = load(case.directory / "agent/todos/prompts.yaml")["user"]
    delegated = Template(labels["brief"]).substitute(assignment(child))
    tasks = {}
    for source, values in (("root", [*questions, follow, last]), ("child", [delegated])):
        origin = labels[source]
        for value in values:
            tasks[Template(labels["input"]).substitute(origin=origin, text=value)] = value
    contents = {questions[0]: "First QP-125", follow: "Updated QP-125"}

    def expected(text):
        return dict(files=[dict(path="summary.txt", contains=[text], sha256=hashlib.sha256(text.encode()).hexdigest())])

    cases[0].update(marker="QP-125", expect=expected(contents[questions[0]]), followups=[
        dict(prompt=follow, sha256=hashlib.sha256(follow.encode()).hexdigest(), expect=expected(contents[follow])),
        dict(prompt=last, sha256=hashlib.sha256(last.encode()).hexdigest(), expect=expected(contents[follow]))])
    cases[1].update(marker="XK-491")
    barrier = threading.Barrier(len(cases), timeout=policy.defaults.runtime.future_timeout)
    runtime = case.ctx.runtime
    run_demand = runtime._run_demand
    owners = set()
    admission = threading.Lock()

    def concurrent_start(demand, data):
        # Rendezvous the ticket workers before inference admission. A simulated
        # HTTP response cannot wait for another request to own the same slot.
        if demand == "ticket-run":
            with admission:
                first = len(owners) < len(cases) and data["id"] not in owners
                if first:
                    owners.add(data["id"])
            if first:
                barrier.wait()
        return run_demand(demand, data)

    seen = []

    async def answer(payload):
        case.assertIn("skill", case.recorded_tools(payload))
        body = next(m["content"] for m in payload["messages"] if m["role"] == "user")
        case.assertNotIn("Expected only", json.dumps(payload))
        matches = [value for task, value in tasks.items() if body.startswith(task)]
        case.assertEqual(len(matches), 1, "Expected one complete active task before references and receipts")
        original, = matches
        seen.append(original)
        if original == questions[0] and seen.count(original) == 1:
            return dict(todos=[assignment(child)])
        if original in (delegated, follow):
            if seen.count(original) == 1:
                return dict(here=[dict(name="means", arguments=dict(collection="tools", query="publish"))])
            if seen.count(original) == 2:
                text = contents[follow if original == follow else questions[0]]
                return dict(here=[dict(name="publish", arguments=dict(path="summary.txt", text=text)),
                                  dict(name="publish", arguments=dict(path="invalid.png", text="Undecodable image")),
                                  dict(name="means", arguments=dict(collection="tools", query="done"))])
            if original == delegated:
                return dict(done=dict(input="Child attachment", deliver=True))
        return "**Answer**\n" + original

    case.browser_answer = answer
    try:
        with tempfile.TemporaryDirectory() as directory, patch.object(
                runtime, "dispatch", type(runtime).dispatch.__get__(runtime)), patch.object(
                runtime, "_run_demand", concurrent_start):
            source = Path(directory, "cases.json")
            saved = Path(directory, "results.json")
            source.write_text(json.dumps(cases), encoding="utf8")
            args = ["--benchmark", str(source), "--base-url", f"http://127.0.0.1:{case.ctx.http.server_address[1]}",
                    "--project", "demo", "--profile", "pc", "--budget-cny", "1", "--results", str(saved)]
            with patch.object(_benchmark, "collect", side_effect=ValueError("Browser interrupted")):
                case.assertEqual(test_start.main(args), 1)
            run = json.loads(saved.read_text(encoding="utf8"))
            case.assertEqual(run["budget_cny"], 1)
            ids = [row["ticket_id"] for row in run["cases"]]
            case.assertEqual(len(set(ids)), len(questions))
            for row in run["cases"]:
                case.assertEqual(row["status"], "submitted")
                case.assertEqual(row["receipt"], _benchmark.receipt(run, row))
            username, password, salt = (secrets.token_hex() for _ in range(3))
            password_hash = hashlib.sha256(f"{salt}:{password}".encode()).hexdigest()
            with patch.dict(case.ctx.cfg["server"]["auth"], enabled=True, username=username, salt=salt,
                            password_hash=password_hash), patch.dict(
                    os.environ, HIVE_BENCHMARK_USER=username, HIVE_BENCHMARK_PASSWORD=password):
                original = _benchmark.attachment

                async def interrupted(page, actions, ticket):
                    if await actions.locator(".file").get_attribute("data-path") == "invalid.png":
                        raise ValueError("Interrupted between downloads")
                    return await original(page, actions, ticket)

                with patch.object(_benchmark, "attachment", interrupted):
                    case.assertEqual(test_start.main(args), 1)
                pending, complete = json.loads(saved.read_bytes())["cases"]
                case.assertEqual((pending["status"], complete["status"]), ("submitted", "returned"))
                case.assertNotIn("capture_sha256", pending)
                case.assertIn("Interrupted between downloads", pending["error"])
                case.assertEqual(test_start.main(args), 3)
            case.assertNotIn(password, saved.read_text(encoding="utf8"))
            observed = json.loads(saved.read_text(encoding="utf8"))["cases"]
            for ticket, input_case, row in zip(ids, cases, observed, strict=True):
                case.assertNotIn("note_responses", case.invoke("ticket-get", id=ticket)["options"])
                case.assertEqual(row["ticket_id"], ticket)
                case.assertEqual(row["status"], "returned")
                case.assertEqual(row["reply"], "**Answer**\n" + input_case["prompt"])
                case.assertEqual(row["answers"], input_case["answers"])
            first, second, third = _benchmark.turns(observed[0])
            case.assertEqual(first["partials"], ["Child attachment"])
            case.assertEqual([(f["delivery"], f["path"]) for f in first["files"]],
                             [(1, "summary.txt"), (1, "invalid.png"), (2, "summary.txt"), (2, "invalid.png")])
            case.assertEqual(first["files"][0]["revision"], first["files"][2]["revision"])
            case.assertNotEqual(first["files"][0]["revision"], second["files"][0]["revision"])
            for result, text in zip([first, second], contents.values(), strict=True):
                case.assertEqual(result["ticket_id"], ids[0])
                case.assertEqual(result["observations"]["status"], "matched")
                case.assertEqual(result["files"][0]["text"], text)
                case.assertIn("Characters", result["files"][0]["preview"])
                case.assertIn("Preview unavailable", result["files"][1]["preview"])
                case.assertEqual(result["files"][1]["text"], "Undecodable image")
            case.assertEqual(third["files"], [])
            case.assertEqual(third["observations"]["status"], "mismatch")
            case.assertEqual(test_start.main(args), 3)
            case.assertCountEqual(seen, [*questions, questions[0], last, *[delegated, follow] * 3])
            case.assertFalse(barrier.broken, "Ticket workers did not overlap before native slot admission")
            case.assertEqual(owners, {ticket_owner(ticket) for ticket in ids})
    finally:
        case.browser_answer = None


def browser_checkpoints(browser):
    """Keep the registered chat route for the source ticket and every branch."""
    import threading
    from test_ticket_path import NativeProviderTicketTest

    case = NativeProviderTicketTest("test_default_ticket_uses_only_native_tool_parameters_on_entry_and_continuation")
    try:
        case.setUp()
        use_chat_comparison(case)
        case.invoke("projects-create", name="demo")
        host = case.ctx.http
        case.assertEqual(host.server_address[0], "127.0.0.1")
        threading.Thread(target=host.serve_forever, daemon=True).start()
        case.addCleanup(host.shutdown)
        for width in (375, 1152):
            page = browser.new_page(viewport=dict(width=width, height=812))
            page.set_default_timeout(policy.acceptance.browser_ms)
            try:
                browser_checkpoint(page, case)
            finally:
                page.close()
    finally:
        case.doCleanups()


def browser_checkpoint(page, case):
    """Submit a ticket, fork the recorded decision, then compare an explicit change."""
    from unittest.mock import patch
    from hive_policy import workspace_excerpt_path
    import hashlib
    import json
    from playwright.sync_api import expect

    runtime = case.ctx.runtime
    errors, requests = [], []

    def record(request):
        if request.method == "POST" and request.url.endswith("/rpc/demand_engine/run"):
            body = request.post_data_json
            if body["id"] in ("ticket-create", "ticket-fork", "ticket-compare", "ticket-message"):
                requests.append((body["id"], body["input"]))

    def trace():
        with page.expect_download() as saved:
            page.locator("#forkExport").click()
        result = json.loads(saved.value.path().read_text("utf8"))
        case.assertEqual(result["origin"], origin)
        case.assertTrue(all(branch["rows"][-1]["state"] == "returned" for branch in result["branches"]))
        return result["branches"]

    lookup = dict(name="means", arguments=dict(collection="manual", query="memory"))

    private_files = []

    def replies():
        yield from [[lookup], "Original reply", [lookup]]
        # Observe the private file before the branch returns and releases its workspace.
        workspace = case.ctx.api.call("projects.workspace", dict(id="demo", ticket=origin["id"], cwd="hive://results"))
        path = Path(workspace["cwd"]) / relative
        private_files.append((path, path.read_bytes()))
        yield from ["Private reply", "Rebuilt reply", "Current criterion", "Private criterion",
                    "Current tool", "Private tool", "Control answer", "Variant answer"]
    thought = "PRIVATE-CHECKPOINT-THOUGHT"
    traffic, pc = case.provider_traffic("local", replies(), select_notes=True, thinking=lambda _: thought)
    case.ctx.cfg["llm"]["profiles"]["alternate"] = dict(pc, model="fixture-alternate")

    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("request", record)
    page.goto(f"http://127.0.0.1:{case.ctx.http.server_address[1]}/#project/demo")
    expect(page.locator("#scopeFilter")).to_be_visible()
    if not page.locator("#new").is_visible():
        page.locator("#open").click()
    page.locator("#new").click()
    expect(page.locator("#model")).to_have_value("pc")
    expect(page.locator('#model option[value="default"]')).to_have_count(0)
    goal = "Describe the available memory reader."
    page.locator("#message").fill(goal)
    # Enable the ordinary scheduler for this ticket in the isolated offline fixture.
    with patch.object(runtime, "dispatch", type(runtime).dispatch.__get__(runtime)):
        page.locator("#submit").click()
        expect(page.locator(".reply .prose")).to_have_text("Original reply", timeout=policy.acceptance.fork_wait_ms)
    (action, submitted), = requests
    case.assertEqual(submitted["meta"]["llm_profile"], "pc")
    case.assertNotIn("note_responses", submitted["meta"])
    case.assertEqual((action, submitted["goal"], submitted["title"]), ("ticket-create", goal, goal))
    origin = dict(id=page.url.split("#")[-1], number=1, exchange=0)
    original = case.invoke("ticket-replay", id=origin["id"], number=1, pair=True)["detail"]
    recorded = json.loads(original["wire"][0]["request"])
    following = case.invoke("ticket-replay", id=origin["id"], number=2, pair=True)["detail"]
    continued = json.loads(following["wire"][0]["request"])
    case.assertEqual(traffic, [recorded, continued])
    receipt, = original["observations"].values()
    data = receipt["output"].encode("utf8")
    relative = workspace_excerpt_path(hashlib.sha256(data).hexdigest())
    public_workspace = case.ctx.api.call("projects.workspace", dict(id="demo", ticket=origin["id"], cwd="hive://results"))
    public_path = Path(public_workspace["cwd"]) / relative
    case.assertEqual(public_path.read_bytes(), data)
    case.assertIn(relative, continued["messages"][-1]["content"])
    indices = [choice["index"] for choice in original["origins"]["state"]["checklist_choices"]]
    case.assertTrue(indices)
    case.assert_optional_notes(recorded, indices)
    case.assertEqual([op["function"]["name"] for op in original["messages"][-1]["tool_calls"]],
                     ["means"])
    case.assertFalse({"format", "response_format"}.intersection(recorded))
    case.assertNotIn("note_responses", case.recorded_tools(recorded))
    page.locator('[data-view="activity"]').click()
    # An older recording may lack decoder evidence. Simulate that read only,
    # leaving the real provider response and the checkpoint untouched.
    wire, = original["wire"]
    lines = wire["response"].splitlines()
    first = json.loads(lines[0])
    prompt = first.pop("decoder_request")["prompt"]
    legacy = dict(wire, response="\n".join([json.dumps(first), *lines[1:]]))

    def historical_read(route):
        request = route.request.post_data_json
        if request["id"] == "ticket-replay" and request["input"] == dict(id=origin["id"], number=1, pair=True):
            return route.fulfill(json=dict(detail=dict(original, wire=[legacy])))
        route.continue_()

    page.route("**/rpc/demand_engine/run", historical_read)
    try:
        page.locator('#activityList [data-round="1"]').first.click()
        expect(page.locator("#trace")).to_contain_text("Decoder prompt not recorded")
        expect(page.locator("#trace .decoderPrompt")).to_have_count(0)
        page.locator("#close").click()
    finally:
        page.unroute("**/rpc/demand_engine/run", historical_read)
    page.locator('#activityList [data-round="1"]').first.click()
    expect(page.locator("#trace .forkNotice")).to_contain_text("Provider charges may apply")
    expect(page.locator("#trace .decoderPrompt")).to_have_count(1)
    case.assertEqual(page.locator("#trace .decoderPrompt .value").text_content(), prompt)
    expect(page.locator("#trace .forkNotice")).to_contain_text("separate workspace")
    case.assertTrue(page.locator("#trace").evaluate("el=>el.scrollWidth<=el.clientWidth"))
    requests.clear()
    page.locator("#trace [data-fork]").click()
    expect(page.locator("#forkStudy")).to_have_value("control")
    expect(page.locator("#compareProfile")).to_have_value("pc")
    expect(page.locator("#forkAuto")).to_be_checked(checked=policy.fork.until_return)
    if not policy.fork.until_return and policy.fork.sample_decisions == 1:
        page.locator("#forkMore").click()
    panels = page.locator("#forkResults > section")
    expect(panels.locator("h2")).to_contain_text("Root returned", timeout=policy.acceptance.fork_wait_ms)
    expect(panels.locator(".value").get_by_text("Private reply", exact=True).first).to_be_visible()
    case.assertEqual([name for name, _ in requests], ["ticket-fork", "ticket-fork"])
    case.assertEqual(requests[0][1], origin)
    case.assertEqual(requests[1][1], dict(origin, cursor=requests[1][1]["cursor"]))
    branch, = trace()
    initial, final = branch["rows"]
    case.assertEqual(initial["request"], recorded)
    case.assertEqual(traffic[2], initial["request"])
    public = json.loads(json.dumps(traffic[3]))
    assistant, = (m for m in public["messages"] if m["role"] == "assistant")
    case.assertIn(thought, str(assistant.pop("reasoning_blocks")))
    case.assertEqual(public, final["request"])
    case.assertNotIn(thought, json.dumps(branch))
    case.assertNotIn("reasoning_blocks", json.dumps(branch))
    case.assertEqual([op["function"]["name"] for op in initial["calls"]], ["means"])
    case.assertEqual(len(initial["receipts"]), 1)
    case.assertEqual(initial["receipts"][0]["submission_index"], 0)
    case.assertEqual(initial["receipts"][0]["arguments"], lookup["arguments"])
    case.assertTrue(initial["receipts"][0]["ok"])
    case.assertEqual(initial["receipts"][0]["text"], receipt["output"])
    submitted_call, returned = final["request"]["messages"][-2:]
    case.assertEqual((returned["role"], returned["tool_call_id"]), ("tool", submitted_call["tool_calls"][0]["id"]))
    case.assertEqual(returned["content"].count(relative), 1)
    private_path, private_bytes = private_files[0]
    case.assertNotEqual(private_path, public_path)
    case.assertEqual(private_bytes, data)
    case.assertEqual(final["delivery"]["content"], "Private reply")
    case.assertTrue(page.locator("#compare").evaluate("el=>el.scrollWidth<=el.clientWidth"))

    study = page.locator("#forkStudy")
    study.select_option("rebuild")
    page.locator("#compareProfile").select_option("alternate")
    expect(study).to_have_value("rebuild")
    page.locator("#compareProfile").select_option("pc")
    page.locator("#forkEdits > summary").click()
    page.locator("#forkNote").fill("  \n")
    expect(page.locator("#forkNew")).to_have_text("Run one branch")
    requests.clear()
    page.locator("#forkNew").click()
    rebuilt, = trace()
    case.assertEqual(requests, [("ticket-fork", dict(origin, rebuild=True))])
    case.assertTrue(rebuilt["rows"][0]["rebuilt"])
    case.assertEqual(rebuilt["rows"][0]["revision"], initial["revision"])

    criterion = page.locator("#forkNoteCriterion")
    collection = page.locator("#forkCriterionCollection")
    expect(criterion).to_be_visible()
    expect(collection).to_have_value("notes")
    example = "Compare the situation and the requested work."
    criterion.fill(example)
    expect(page.locator("#forkNew")).to_have_text("Run two branches")
    requests.clear()
    page.locator("#forkNew").click()
    current, private = trace()
    case.assertEqual(requests, [("ticket-fork", dict(origin, rebuild=True)),
                                ("ticket-fork", dict(origin, rebuild=True, note_criterion=example))])
    expect(page.locator("#forkResults .selectorTrace")).to_have_count(2)
    current_row, private_row = current["rows"][0], private["rows"][0]
    criteria = [row["note_lookup"]["rerank"]["request"]["messages"][0]["content"]
                for row in (current_row, private_row)]
    case.assertNotIn(example, criteria[0])
    case.assertTrue(criteria[1].startswith(example))
    case.assertNotIn(example, str(private_row["request"]))
    case.assertTrue(page.locator("#compare").evaluate("el=>el.scrollWidth<=el.clientWidth"))

    collection.select_option("tools")
    replacement = "Check a tool's capability for this request."
    criterion.fill(replacement)
    requests.clear()
    page.locator("#forkNew").click()
    before, after = trace()
    case.assertEqual(requests, [("ticket-fork", dict(origin, rebuild=True)),
                                ("ticket-fork", dict(origin, rebuild=True, tool_criterion=replacement))])
    expect(page.locator("#forkResults .selectorTrace")).to_have_count(2)
    tool_control, tool_variant = before["rows"][0], after["rows"][0]
    tool_queries = [row["tool_lookup"]["rerank"]["request"]["messages"][0]["content"]
                    for row in (tool_control, tool_variant)]
    case.assertNotIn(replacement, tool_queries[0])
    case.assertTrue(tool_queries[1].startswith(replacement))
    case.assertEqual(tool_control["note_lookup"]["rerank"]["request"], tool_variant["note_lookup"]["rerank"]["request"])
    case.assertEqual(tool_control["request"], tool_variant["request"])
    case.assertTrue(page.locator("#compare").evaluate("el=>el.scrollWidth<=el.clientWidth"))

    study.select_option("control")
    page.locator("#forkEdits > summary").click()
    expect(criterion).to_be_hidden()
    change = "Write a concise answer."
    page.locator("#forkPrompt").fill(change)
    expect(page.locator("#forkNew")).to_have_text("Run two branches")
    requests.clear()
    page.locator("#forkNew").click()
    control, variant = trace()
    case.assertEqual(requests, [("ticket-fork", origin), ("ticket-fork", dict(origin, prompt=change))])
    case.assertEqual(control["rows"][0]["request"], recorded)
    changed = variant["rows"][0]
    case.assertEqual(changed["revision"], initial["revision"])
    case.assertEqual(changed["request"]["messages"][1:], recorded["messages"][1:])
    case.assertEqual(changed["request"]["messages"][0]["content"].count(change), 1)
    case.assertEqual(changed["delivery"]["content"], "Variant answer")
    displayed = [*traffic[:3], public, *traffic[4:]]
    case.assertEqual(displayed, [recorded, continued, initial["request"], final["request"],
                               rebuilt["rows"][0]["request"], current_row["request"], private_row["request"],
                               tool_control["request"], tool_variant["request"],
                               control["rows"][0]["request"], changed["request"]])
    for body in traffic:
        case.assertEqual(body["model"], pc["model"])
        case.assertIs(body["think"], case.ctx.cfg["llm"]["ollama_reasoning_effort"][pc["model"]])
        case.assert_flat_tools(body["tools"])
    case.assertFalse(case.ctx.forks.waiting)
    page.keyboard.press("Escape")
    page.locator("#close").click()
    page.locator('[data-view="chat"]').click()
    page.reload()
    expect(page.locator(".reply .prose")).to_have_text("Original reply")
    case.assertEqual(case.invoke("ticket-replay", id=origin["id"], number=1, pair=True)["detail"], original)
    case.assertFalse(errors, errors)


def browser_receipt_boundary():
    """A claim, a published attachment, an unconfirmed call and a workspace are independent facts."""
    import threading
    from playwright.sync_api import expect, sync_playwright
    from test_ticket_path import TicketPathTest

    case = TicketPathTest("test_interleaved_native_calls_return_in_issue_order")
    try:
        browser_transport(case)
        case.invoke("projects-create", name="demo")
        prefix = "Create these files in the project workspace with the marker "
        for title in (prefix+"MICA-26Y2", "İstanbul-Hive"):
            adjacent = case.invoke("ticket-create", project="demo", goal=title, title=title)
            case.steps = iter(["Ready"])
            run = case.ctx.runtime._run_demand("ticket-run", {"id": adjacent["pm"]})
            case.assertTrue(run["ok"], run.get("error") or run.get("result"))
        case.invoke("ticket-close", id=adjacent["id"], verdict="accepted")
        marker = "MICA-26Y3"
        t = case.invoke("ticket-create", project="demo", goal=prefix+marker, title=prefix+marker)
        batch = [dict(name="exec", arguments=dict(argv=[key])) for key in ("MISSING_ONE", "MISSING_TWO")]
        invalid = dict(name="exec", arguments=dict(argv="INVALID-ARGUMENT"))
        reply = "Created the file.\n\n" + "\n".join(f"- Workspace output {index}" for index in range(12))
        case.steps = iter([dict(here=batch), dict(here=[invalid]), reply])

        async def runner(ctx, payload):
            return dict(ok=False, code="command_not_found", error="Cannot launch "+payload["argv"][0])

        case.ctx.api.substitute("exec.run", runner)
        run = case.ctx.runtime._run_demand("ticket-run", {"id": t["pm"]})
        case.assertTrue(run["ok"], run.get("error") or run.get("result"))
        memory = case.invoke("ticket-create", project="demo", goal="Source for a later request")
        case.browser_select = lambda numbers, limit: numbers[-1:]
        case.steps = iter(["Earlier answer", "New answer"])
        for followup in (False, True):
            if followup:
                case.invoke("ticket-message", id=memory["id"], text="A follow-up request")
            run = case.ctx.runtime._run_demand("ticket-run", {"id": memory["pm"]})
            case.assertTrue(run["ok"], run.get("error") or run.get("result"))
        host = case.ctx.http
        threading.Thread(target=host.serve_forever, daemon=True).start()
        case.addCleanup(host.shutdown)
        with sync_playwright() as client:
            browser = client.chromium.launch(headless=True)
            for width in (320, 375, 1440):
                page = browser.new_page(viewport=dict(width=width, height=812))
                page.set_default_timeout(policy.acceptance.browser_ms)
                page.goto(f"http://127.0.0.1:{host.server_address[1]}/#project/demo")
                page.locator("#scopeFilter").select_option(label="Ready")
                excerpts = page.locator("#results .excerpt")
                expect(excerpts, "Compare only visible neighbours in showRows after filtering. "
                       "Rerun py -3.13 -B test_start.py --only web-panel --browser.").to_have_count(2)
                expect(excerpts.first).to_contain_text(marker)
                expect(excerpts.last).to_contain_text("MICA-26Y2")
                page.locator("#scopeFilter").select_option(label="Chats")
                page.locator("#lookup").fill("hive")
                expect(page.locator("#results mark"), "Case folding must not shift offsets into the original title. "
                       "Check highlightedExcerpt and rerun the web-panel browser gate.").to_have_text("Hive")
                case.assertTrue(page.evaluate("""()=>{
                    const padding="a".repeat(hiveSettings.search_context_chars-1);
                    const text="a🧩"+padding+"HiVe"+padding+"👩‍💻z";
                    const excerpt=document.createElement("div");
                    excerpt.innerHTML=ticketLabel({title:text},"hive",[],0);
                    return excerpt.querySelector(".excerpt").textContent==="…🧩"+padding+"HiVe"+padding+"👩‍💻…";
                }"""), "Search context must preserve whole emoji at both ends of an excerpt.")
                page.locator("#lookup").fill(marker.lower())
                expect(page.locator("#results mark")).to_have_text(marker)
                page.locator("#results [data-open]").click()
                expect(page.locator("#status")).to_have_text("Ready to chat")
                expect(page.locator(".reply .prose")).to_contain_text("Created the file.")
                expect(page.locator(".reply .fileActions")).to_have_count(0)
                case.assertTrue(page.locator(".topbar header").evaluate("""el=>{
                    const box=el.getBoundingClientRect(), heading=el.querySelector('.heading').getBoundingClientRect();
                    return heading.top>=box.top&&heading.bottom<=box.bottom;
                }"""), "Keep ticket title and copy target inside the header on touch screens.")
                summary = page.locator(".reply .actionLog > summary")
                expect(summary, "Keep failed calls and rejected submissions visible before expanding a reply. "
                       "Check ticket-replay evidence and evidenceSummary in practice.js. "
                       "Rerun py -3.13 -B test_start.py --only web-panel --browser.").to_have_text(
                           "2 tool errors · 1 rejected submission")
                expect(summary).to_be_visible()
                summary.click()
                expect(page.locator(".workspaceSnapshot")).to_have_count(1)
                expect(page.locator(".receiptList li[data-state=failed]")).to_have_count(2)
                browser_latest_position(page, case)
                page.locator(".receiptList li[data-state=failed] button").last.click()
                expect(page.locator("#trace")).to_contain_text("Cannot launch MISSING_TWO")
                page.locator("#close").click()
                page.locator(".receiptList li[data-state=rejected] button").click()
                expect(page.locator("#trace")).to_contain_text("Rejection reason")
                page.locator("#next").click()
                expect(page.locator("#trace")).to_contain_text("Rejection reason")
                expect(page.locator("#trace")).to_contain_text("Rejected submission")
                # Correction preserves the assigned Todo without running another selector.
                expect(page.locator("#trace [data-selections]")).to_have_count(0)
                page.locator("#close").click()
                page.locator(".receiptList li[data-state=failed] button").first.click()
                expect(page.locator("#trace")).to_contain_text("Cannot launch MISSING_ONE")
                page.locator("#trace [data-selections]").click()
                expect(page.locator(".selectionTrace")).to_have_attribute("open", "")
                expect(page.locator(".selectionTrace > summary")).to_be_in_viewport()
                page.locator("#close").click()
                if page.locator("#open").is_visible():
                    page.locator("#open").click()
                page.locator("#filter").fill(marker)
                expect(page.locator("#tickets mark")).to_have_text(marker)
                page.locator("#filter").fill("hive")
                expect(page.locator("#tickets mark")).to_have_text("Hive")
                page.locator("#open-library").click()
                page.locator('#catalog [data-tab="memory"]').click()
                page.locator('#catalog [name="bound"]').select_option(value=memory["id"])
                expect(page.locator("#catalog .lib-list")).to_contain_text("Earlier answer")
                loaded = page.locator("#catalog .lib-appearances button")
                for entry in page.locator("#catalog .lib-list button").all():
                    entry.click()
                    if loaded.count():
                        break
                expect(loaded).to_have_text("Round 2")
                expect(page.locator("#catalog .lib-index").first).to_be_hidden()
                loaded.click()
                expect(page.locator("#ticketNo")).to_have_text("#"+memory["id"].removeprefix("T-"))
                expect(page.locator("#trace")).to_contain_text("1 recalled")
                expect(page.locator("#trace")).to_contain_text("A follow-up request")
                expect(page.locator("#veil")).to_be_hidden()
                page.locator("#close").click()
                if page.locator("#open").is_visible():
                    page.locator("#open").click()
                page.locator("#open-library").click()
                page.locator('#catalog [data-tab="memory"]').click()
                page.locator("#catalog [data-practice]").first.click()
                expect(page.locator("#detail")).to_be_visible()
                expect(page.locator("#veil"), "Same-ticket Memory jumps must close the mobile drawer. "
                       "Inspect closeMobileDrawer and rerun py -3.13 -B test_start.py --only web-panel --browser."
                       ).to_be_hidden()
                page.locator("#close").click()
                expect(page.locator("#detail")).to_be_hidden()
                browser_reply_disclosures(page, case)
                page.close()
            browser.close()
    finally:
        case.doCleanups()


def browser_latest_position(page, case):
    """Keep the jump clear of text and controls even with an expanded receipt at the bottom edge."""
    from playwright.sync_api import expect

    geometry = """()=>["#views","#scroll","#bottom","#send","#sync","#openSchedule"].map(selector=>{
        const rect=document.querySelector(selector).getBoundingClientRect();
        return [rect.x,rect.y,rect.width,rect.height];
    })"""
    jump = page.locator("#latest")
    if page.viewport_size["width"] == 375:
        browser_toolbar_counts(page, case)
    page.locator(".receiptList li[data-state=rejected]").evaluate("""el=>{
        const scroll=document.querySelector("#scroll");
        scroll.scrollTop+=el.getBoundingClientRect().bottom-scroll.getBoundingClientRect().bottom;
    }""")
    expect(jump).to_be_visible()
    facts = page.evaluate("""()=>{
        const latest=document.querySelector("#latest").getBoundingClientRect();
        const viewport=document.querySelector("#scroll").getBoundingClientRect();
        const receipt=document.querySelector(".receiptList li[data-state=rejected] button");
        const target=receipt.getBoundingClientRect();
        const hit=rect=>document.elementFromPoint(rect.x+rect.width/2,rect.y+rect.height/2);
        return {overlap:Math.max(0,Math.min(viewport.bottom,latest.bottom)-Math.max(viewport.top,latest.top)),
                fits:Array.from(document.querySelectorAll("#views,#views button")).every(el=>el.scrollWidth<=el.clientWidth),
                jump:document.querySelector("#latest").contains(hit(latest)),
                receipt:receipt.contains(hit(target))};
    }""")
    case.assertEqual(facts, {"overlap": 0, "fits": True, "jump": True, "receipt": True},
                     "Keep Latest outside the scroll viewport with both buttons clickable. Check the ticket "
                     "toolbar in manage.html and practice.css. Rerun py -3.13 -B test_start.py --only web-panel --browser.")
    before = page.evaluate(geometry)
    jump.click()
    expect(jump).to_be_hidden()
    case.assertEqual(page.evaluate(geometry), before, "Hiding Latest must not shift the toolbar, messages or composer.")
    case.assertLessEqual(page.locator("#scroll").evaluate("el=>Math.abs(el.scrollHeight-el.clientHeight-el.scrollTop)"), 1)


def browser_toolbar_counts(page, case):
    """Exercise full count labels on both sides of drawer and narrow layout transitions."""
    saved = page.viewport_size
    for width in (320, 375, 381, 390, 461, 521, 651, 821, 1440):
        page.set_viewport_size(dict(width=width, height=saved["height"]))
        failures = page.evaluate("""()=>{
            const rounds=document.getElementById("roundCount"), files=document.getElementById("fileCount");
            const latest=document.getElementById("latest"),original=[rounds.textContent,files.textContent,latest.hidden];
            const sync=document.getElementById("sync"), syncLabel=document.getElementById("syncLabel");
            const schedule=document.getElementById("scheduleLabel");
            const saved=[sync.className,syncLabel.textContent,schedule.textContent];
            const nodes=Array.from(document.querySelectorAll("#views,#views>div,#views button,#roundCount,#fileCount"));
            const layout=()=>nodes.map(el=>{
                const r=el.getBoundingClientRect();
                return [r.x,r.y,r.width,r.height];
            });
            const failures=[];
            for(const [count,label,stale] of [["10","0"],["123","456"],["3","Matched 0"],["123","Matched 10"],
                                            ["1,234","Matched 1,234",true]]){
                if(stale){
                    sync.classList.add("stale");
                    syncLabel.textContent="Retry";
                    schedule.textContent="Check schedule";
                }
                rounds.textContent=count;
                files.textContent=label;
                latest.hidden=false;
                const before=layout();
                const tab=document.querySelector("#views [data-view=files]").getBoundingClientRect();
                if(tab.right>latest.getBoundingClientRect().left)failures.push([count,label,"File tab overlaps Latest"]);
                for(const el of nodes){
                    if(el.scrollWidth>el.clientWidth||el.scrollHeight>el.clientHeight||!el.clientWidth){
                        failures.push([count,label,el.id||el.dataset.view,el.scrollWidth,el.clientWidth]);
                    }
                }
                latest.hidden=true;
                const after=layout();
                nodes.forEach((el,i)=>{
                    if(el!==latest&&String(before[i])!==String(after[i]))failures.push([count,label,el.id||el.dataset.view,"moved"]);
                });
            }
            [rounds.textContent,files.textContent,latest.hidden]=original;
            [sync.className,syncLabel.textContent,schedule.textContent]=saved;
            return failures;
        }""")
        case.assertEqual(failures, [], f"At {width}px keep counts and labels visible with or without Latest. "
                         "Inspect the toolbar's available width in practice.css. "
                         "Rerun py -3.13 -B test_start.py --only web-panel --browser.")
    page.set_viewport_size(saved)


def browser_reply_disclosures(page, case):
    """Repaint two replies with the same files and one long partial response."""
    observed = page.evaluate("""()=>{
        const original=state.timeline, tr=structuredClone(original);
        const replies=tr.messages.filter(m=>m.kind==="delivery");
        tr.turns.find(t=>t.number===replies[1].practice).caller=1;
        replies[1].content="Text ".repeat(hiveSettings.reply_fold_chars);
        for(const m of replies){
            m.evidence.workspace={scope:"private",state:"complete",files:["a","b"].map(path=>({path,size:1,sha256:path}))};
        }
        paint(tr);
        const open=selector=>document.querySelector(selector).open=true;
        open(".reply .actionLog");
        open(".reply .workspaceSnapshot");
        open(".reply .fileChecksum");
        tr.queued=1;
        tr.messages.push({kind:"human",content:"Follow up"});
        paint(tr);
        const flags=selector=>Array.from(document.querySelectorAll("#messages "+selector),el=>el.open);
        const result=[flags(".actionLog"),flags(".workspaceSnapshot"),flags(".fileChecksum"),flags(".long")];
        paint(original);
        return result;
    }""")
    case.assertEqual(observed, [[True, False], [True, False], [True, False, False, False], [False]],
                     "An open checksum must not expand other files, snapshots or long replies after a redraw. "
                     "Check disclosureKey and rerun py -3.13 -B test_start.py --only web-panel --browser.")


def browser_schedule(browser, case, ticket):
    """Exercise the ticket schedule through two independent console sessions."""
    from datetime import datetime
    from playwright.sync_api import expect

    root = f"http://127.0.0.1:{case.ctx.http.server_address[1]}/#"
    wide = browser.new_page(viewport=dict(width=1280, height=800), timezone_id="America/New_York")
    phone = browser.new_page(viewport=dict(width=390, height=844), has_touch=True, timezone_id="Asia/Shanghai")
    errors = []
    for page in (wide, phone):
        page.set_default_timeout(policy.acceptance.browser_ms)
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(root + ticket)
        expect(page.locator(".reply")).to_contain_text("Ready for another message")
        expect(page.locator("#openSchedule")).to_be_visible()
        page.locator("#model").select_option("alternate")
        page.locator("#message").fill("Unsent conversation draft")
        page.locator("#openSchedule").press("Enter")
        expect(page.locator("#scheduleState")).to_have_text("Off")
        expect(page.locator("#scheduleModel")).to_have_value("")
        expect(page.locator("#scheduleAfter")).to_have_value("")
        expect(page.locator("#scheduleMode")).to_have_value("once")
        case.assertTrue(page.locator("#scheduler").evaluate("el=>el.scrollWidth<=el.clientWidth"))
        page.locator("#scheduleText").fill("   ")
        page.locator("#scheduleSave").click()
        expect(page.locator("#scheduleText")).to_be_focused()
        page.locator("#scheduleText").fill("  Exact message\n\nSecond line  ")
        page.locator("#scheduleSave").click()
        expect(page.locator("#scheduleModel")).to_be_focused()
        page.locator("#scheduleModel").select_option("pc")
        page.locator("#scheduleAfter").fill("0")
        page.locator("#scheduleSave").click()
        expect(page.locator("#scheduleAfter")).to_be_focused()
        page.locator("#scheduleAfter").fill("120")
        page.locator("#scheduleMode").select_option("repeat")
        page.locator("#scheduleInterval").fill("1.5")
        page.locator("#scheduleSave").click()
        expect(page.locator("#scheduleInterval")).to_be_focused()
        page.locator("#scheduleInterval").fill("45")
        page.locator("#scheduleMode").select_option("once")
        expect(page.locator("#scheduleEvery")).to_be_hidden()
        page.locator("#scheduleMode").select_option("repeat")
        expect(page.locator("#scheduleInterval")).to_have_value("45")
        page.keyboard.press("Escape")
        expect(page.locator("#openSchedule")).to_be_focused()
        expect(page.locator("#model")).to_have_value("alternate")
        expect(page.locator("#message")).to_have_value("Unsent conversation draft")
        page.reload()
        page.locator("#openSchedule").click()
        expect(page.locator("#scheduleText")).to_have_value("  Exact message\n\nSecond line  ")
        expect(page.locator("#scheduleModel")).to_have_value("pc")
        expect(page.locator("#scheduleInterval")).to_have_value("45")

    def schedule():
        return case.invoke("ticket-schedule", id=ticket, action="get")

    # A changed profile still has the same name. Require the user to see and select the new model.
    models = case.ctx.cfg["llm"]["profiles"]
    previous = models["pc"]["model"]
    try:
        models["pc"]["model"] = "replacement-model"
        wide.locator("#scheduleSave").click()
        expect(wide.locator("#scheduleError")).to_contain_text("profile changed")
        expect(wide.locator("#scheduleModel")).to_have_value("")
        case.assertFalse(schedule()["enabled"])
    finally:
        models["pc"]["model"] = previous
    wide.locator("#scheduleReload").click()
    expect(wide.locator('#scheduleModel option[value="pc"]')).to_contain_text(previous)
    wide.locator("#scheduleModel").select_option("pc")
    wide.locator("#scheduleSave").click()
    expect(wide.locator("#scheduleState")).to_have_text("On · Every 45 seconds")
    initial = schedule()
    case.assertEqual((initial["text"], initial["llm_profile"], initial["interval_seconds"]),
                     ("  Exact message\n\nSecond line  ", "pc", 45))
    expect(wide.locator("#scheduleTimes time")).to_have_attribute("datetime", initial["due_at"])
    expect(wide.locator("#scheduleTimes time")).to_contain_text("America/New_York")
    expect(wide.locator("#scheduleLabel")).to_have_text("Scheduled")

    # A stale writer must see the intervening revision and explicitly retain or discard its edits.
    changed = "  Independent draft\n\nKept exactly  "
    phone.locator("#scheduleText").fill(changed)
    phone.locator("#scheduleMode").select_option("once")
    phone.locator("#scheduleSave").click()
    expect(phone.locator("#scheduleError")).to_contain_text("schedule changed")
    expect(phone.locator("#scheduleSave")).to_be_disabled()
    case.assertEqual(schedule(), initial)
    phone.locator("#scheduleReview").click()
    expect(phone.locator("#scheduleTimes time")).to_contain_text("Asia/Shanghai")
    expect(phone.locator("#scheduleConflict")).to_be_visible()
    expect(phone.locator("#scheduleSaved")).to_contain_text("Exact message")
    expect(phone.locator("#scheduleText")).to_have_value(changed)
    expect(phone.locator("#scheduleSave")).to_be_disabled()
    phone.locator("#scheduleKeep").click()
    case.assertEqual(schedule(), initial)
    phone.locator("#scheduleSave").click()
    expect(phone.locator("#scheduleState")).to_have_text("On · Once")
    updated = schedule()
    case.assertEqual(updated["text"], changed)
    case.assertNotIn("interval_seconds", updated)
    wide.locator("#scheduleCancel").click()
    expect(wide.locator("#scheduleError")).to_contain_text("schedule changed")
    case.assertEqual(schedule(), updated)
    wide.locator("#scheduleReview").click()
    expect(wide.locator("#scheduleSaved")).to_contain_text("Independent draft")
    wide.locator("#scheduleCancel").click()
    expect(wide.locator("#scheduleState")).to_have_text("Off")
    case.assertFalse(schedule()["enabled"])
    expect(wide.locator("#scheduleModel")).to_have_value("")

    # Check a fresh save and edit, then run the real polling path on a temporary clock.
    wide.locator("#scheduleText").fill("Original")
    wide.locator("#scheduleModel").select_option("alternate")
    wide.locator("#scheduleAfter").fill("60")
    wide.locator("#scheduleSave").click()
    wide.locator("#scheduleEdit").click()
    expect(wide.locator("#scheduleText")).to_have_value("Original")
    expect(wide.locator("#scheduleModel")).to_have_value("")
    wide.locator("#scheduleText").fill(changed)
    wide.locator("#scheduleModel").select_option("pc")
    wide.locator("#scheduleAfter").fill("120")
    wide.locator("#scheduleSave").click()
    expect(wide.locator("#scheduleSaved")).to_contain_text("Independent draft")
    ctx = case.ctx
    original = ctx.api.route("clock.now")["fn"]
    future = datetime.fromisoformat(schedule()["due_at"]).timestamp() + 1
    ctx.api.substitute("clock.now", lambda c, p: dict(ts=future, iso=c.clock.iso(future)))
    try:
        try:
            models["pc"]["model"] = ""
            case.assertEqual(case.invoke("ticket-due")["accepted"], [])
            phone.locator("#scheduleReload").click()
            expect(phone.locator("#scheduleDeliveryError")).to_have_text(schedule()["error"])
            expect(phone.locator("#scheduleSaved")).to_contain_text("unavailable")
        finally:
            models["pc"]["model"] = previous
        case.assertEqual(case.invoke("ticket-due")["accepted"], [ticket])
        case.assertEqual(case.invoke("ticket-due")["accepted"], [])
    finally:
        ctx.api.substitute("clock.now", original)
    sent = schedule()
    case.assertFalse(sent["enabled"])
    case.assertNotIn("due_at", sent)
    for page in (wide, phone):
        if page is phone:
            page.locator("#scheduleReload").click()
        expect(page.locator("#scheduleState")).to_have_text(
            "Off · One-time message sent", timeout=policy.console.model_refresh_ms + policy.acceptance.browser_ms)
        expect(page.locator("#scheduleTimes time")).to_have_attribute("datetime", sent["last_at"])
        expect(page.locator("#scheduleTimes")).to_contain_text("Last sent to chat")
        expect(page.locator("#scheduleDeliveryError")).to_be_hidden()
        expect(page.locator("#scheduleCancel")).to_be_hidden()
        page.keyboard.press("Escape")
        page.locator("#sync").click()
        expect(page.locator("#messages")).to_contain_text("Independent draft")
        case.assertEqual(page.locator("#messages").text_content().count(changed), 1)
        expect(page.locator("#message")).to_have_value("Unsent conversation draft")
        expect(page.locator("#model")).to_have_value("alternate")
        page.close()
    case.assertFalse(errors, errors)


def delivery_fixture(case):
    """Publish distinct same-name files and record a real allowance pause in temporary storage."""
    ticket = case.invoke("ticket-create", project="demo", goal="Published versions")
    discover = dict(here=[dict(name="means", arguments=dict(collection="tools", query="publish"))])
    for index, text in enumerate(("Older bytes", "Second")):
        if index:
            case.invoke("ticket-message", id=ticket["id"], text="Replace the file")
        publish = dict(name="publish", arguments=dict(path="Notes.txt", text=text))
        reply = ("First draft in `Notes.txt`." if not index else
                 "## Verification\n\n- Open `Notes.txt` to check the update.\n\n"
                 "```shell\npython -B test_start.py --only web-panel --browser\n```\n\n"
                 "| File | Change |\n| --- | --- |\n| Notes.txt | Revised |")
        case.steps = iter([discover, dict(here=[publish]), reply])
        case.assertTrue(case.ctx.runtime._run_demand("ticket-run", {"id": ticket["pm"]})["ok"])
    paused = case.invoke("ticket-create", project="demo", goal="Check allowance",
                         meta=dict(limits=dict(rounds=1)))
    case.steps = iter([discover])
    case.ctx.runtime._run_demand("ticket-run", {"id": paused["pm"]})
    return ticket["id"], paused["id"]


def browser_delivery(browser, case, ticket, paused):
    """Open both original publications, the current ticket file and a paused ticket."""
    from playwright.sync_api import expect

    root = f"http://127.0.0.1:{case.ctx.http.server_address[1]}/#"
    replies = case.invoke("ticket-replay", id=ticket)["messages"]
    revision = replies[0]["attachments"][0]["revision"]
    page = browser.new_page(viewport=dict(width=390, height=844), has_touch=True)
    page.set_default_timeout(policy.acceptance.browser_ms)
    page.goto(root + ticket)
    expect(page.locator(".reply .attachmentCount")).to_have_text(["1 attachment", "1 attachment"])
    inline = page.locator(".reply li code").last
    expect(inline).to_have_text("Notes.txt")
    case.assertEqual(inline.evaluate("el=>getComputedStyle(el).display"), "inline",
                     "Markdown inline code must stay in the sentence. Scope diagnostic code styles "
                     "in practice.css and rerun py -3.13 -B test_start.py --only web-panel --browser")
    expect(page.locator(".reply pre code")).to_contain_text("python -B test_start.py")
    expect(page.locator(".reply table td").first).to_have_text("Notes.txt")
    # Record the clipboard boundary locally, without depending on OS permissions or replacing user data.
    page.evaluate("""()=>Object.defineProperty(navigator,'clipboard',{configurable:true,
        value:{writeText:async text=>{window.copiedCode=text}}})""")
    page.locator(".reply [data-code]").press("Enter")
    expect(page.locator(".reply [data-code]")).to_have_text("Copied")
    case.assertEqual(page.evaluate("window.copiedCode"), "python -B test_start.py --only web-panel --browser\n")
    page.evaluate("""()=>{navigator.clipboard.writeText=async()=>{throw Error('Denied')}}""")
    page.locator(".reply [data-code]").press("Enter")
    expect(page.locator(".reply [data-code]")).to_have_text("Selected")
    case.assertEqual(page.evaluate("getSelection().getRangeAt(0).toString()"), page.evaluate("window.copiedCode"))
    for width in (320, 1440, 390):
        page.set_viewport_size(dict(width=width, height=844))
        case.assertTrue(page.evaluate("""()=>['.topbar','#scroll','#conversation','#bottom','#send','.replyTools','.attachments']
            .every(selector=>[...document.querySelectorAll(selector)].every(el=>el.scrollWidth<=el.clientWidth))"""),
            f"Conversation must fit at {width}px. Keep wide code blocks independently scrollable.")
        case.assertEqual(inline.evaluate("el=>getComputedStyle(el).display"), "inline")
    expect(page.locator(".reply .actionLog > summary")).to_have_text(["2 successful calls", "2 successful calls"])
    page.locator(".reply .actionLog > summary").last.click()
    expect(page.locator(".receiptList p").last).to_contain_text("Rounds #4–6 for this request")
    page.locator(".reply .actionLog > summary").last.click()
    filtered = page.evaluate("""()=> {
        const panel=document.createElement('div');
        const reply={practice:4,evidence:{succeeded:1,failed:2,rejected:1,unconfirmed:1,events:[
            {practice:1,name:"first",state:"succeeded"},{practice:1,name:"second",state:"failed"},
            {practice:2,state:"rejected"},{practice:3,name:"fourth",state:"failed"},
            {practice:4,name:"fifth",state:"unconfirmed"}]}};
        panel.innerHTML='<strong>'+evidenceSummary(reply)+'</strong>'+replyActions(reply,"This request");
        document.body.append(panel);
        panel.querySelector('input').click();
        const result=[panel.querySelector("strong").textContent,panel.querySelector("li:last-child span:last-child").textContent,
            ...Array.from(panel.querySelectorAll("li"))
            .filter(el=>el.getClientRects().length).map(el=>[el.value,el.querySelector('span').textContent])];
        panel.remove();
        return result;
    }""")
    case.assertEqual(filtered, ["2 tool errors · 1 rejected submission · 1 unconfirmed result · 1 successful call",
                                "Unconfirmed", [2, "second"], [3, "Submission"], [4, "fourth"]])
    expect(page.locator(".reply .file").first).to_contain_text("11 bytes")
    expect(page.locator(".reply .file").first).to_contain_text("Published directly")
    page.locator(".reply .file").first.click()
    expect(page.locator("#contents")).to_have_text("Older bytes")
    expect(page.locator("#filePaging")).to_be_hidden()
    case.assertNotIn(revision, page.url)
    page.reload()
    expect(page.locator("#contents")).to_have_text("Older bytes")
    page.locator("#fileFind summary").click()
    page.locator("#fileQuery").fill("bytes")
    page.locator("#fileQuery").press("Enter")
    expect(page.locator("#contents mark")).to_have_text("bytes")
    with page.expect_download() as saved:
        page.locator("#download").click()
    case.assertEqual(saved.value.path().read_bytes(), b"Older bytes")
    page.go_back()
    expect(page.locator("#preview")).to_be_hidden()
    for button, content in zip(page.locator(".reply .saveFile").all(), [b"Older bytes", b"Second"], strict=True):
        with page.expect_download() as saved:
            button.click()
        case.assertEqual(saved.value.path().read_bytes(), content)
    page.locator('[data-view="files"]').click()
    page.locator("#fileRows .file").click()
    expect(page.locator("#contents")).to_have_text("Second")
    versioned = page.evaluate("""()=> {
        const files=["old.txt","new.txt"], saved={path:"new.txt",revision:"v2",size:0};
        return [replyAttachments({files,attachments:[]}),replyAttachments({files,attachments:[saved]})];
    }""")
    case.assertEqual(versioned, [[], [dict(path="new.txt", revision="v2", size=0)]])
    page.goto(root + ticket + "/3?view=activity")
    expect(page.locator("#round")).to_have_value("3")
    page.locator("#trace .inventory>summary").first.click()
    reader = page.locator("#trace .methodLinks li").filter(has_text="Reader for a published file").first
    for width in (390, 1440):
        page.set_viewport_size(dict(width=width, height=844))
        expect(reader).to_be_visible()
        expect(reader).to_contain_text("ticket_read_doc")
        expect(reader).to_contain_text("publish")
        expect(reader).to_contain_text("Receipt ")
        expect(reader.locator("[data-round='2']").first).to_be_visible()
        case.assertTrue(reader.evaluate("el=>el.scrollWidth<=el.clientWidth"))
    reader.locator("[data-round='2']").first.click()
    expect(page.locator("#round")).to_have_value("2")
    page.set_viewport_size(dict(width=390, height=844))
    page.goto(root + paused)
    expect(page.locator("#pauseNotice #pause")).to_have_text("Resume")
    expect(page.locator("#pauseReason")).to_contain_text("Model rounds limit reached")
    expect(page.locator("#renewal")).to_contain_text("Model rounds 1")
    expect(page.locator("#pauseTotals")).to_be_hidden()
    page.locator("#usageDetails summary").click()
    expect(page.locator("#pauseTotals")).to_contain_text("1 total")
    page.locator("#usageDetails summary").click()
    for view in ("activity", "files", "chat"):
        page.locator(f'[data-view="{view}"]').click()
        expect(page.locator("#pauseNotice #pause")).to_be_visible()
        expect(page.locator("#pauseReason")).to_be_visible()
        expect(page.locator("#renewal")).to_be_visible()
        expect(page.locator("#renewal")).to_contain_text("Model rounds 1")
    reason = page.evaluate("""()=>pausedText({exceeded:"cny",limits:{cny:0.0001},consumed:{cny:0.00018}})""")
    case.assertIn("0.00018 of 0.0001", reason.replace(",", "."))
    page.close()


def browser_navigation(browser, case, ticket):
    """Hold a real inventory response until a new selection supersedes hash navigation."""
    import json
    from playwright.sync_api import expect

    # A closed fixture has no background replay poll competing with the first list request.
    case.invoke("ticket-close", id=ticket, verdict="accepted")
    page = browser.new_page(viewport=dict(width=390, height=844))
    page.set_default_timeout(policy.acceptance.browser_ms)
    root = f"http://127.0.0.1:{case.ctx.http.server_address[1]}/#"
    page.goto(root + "project/demo")
    expect(page.locator("#scopeFilter")).to_be_visible()
    expect(page.locator("body.booting")).to_have_count(0)
    held = []

    def delay_inventory(route):
        request = json.loads(route.request.post_data or "{}")
        if request.get("id") == "ticket-files" and not held:
            held.append((route, route.fetch()))
            return
        route.continue_()

    page.route("**/rpc/demand_engine/run", delay_inventory)
    page.goto(root + ticket)
    expect(page.locator(".reply .attachmentCount")).to_have_count(2)
    expect(page.locator("#send")).to_be_hidden()
    page.set_viewport_size(dict(width=390, height=430))
    page.locator(".reply .actionLog > summary").last.click()
    page.locator("#scroll").evaluate("el=>{el.scrollTop=0}")
    expect(page.locator("#latest")).to_be_visible()
    page.locator('[data-view="activity"]').click()
    expect(page.locator("#latest")).to_be_hidden()
    page.set_viewport_size(dict(width=390, height=844))
    page.locator("#findRound").fill("1")
    page.locator("#findRound").press("Enter")
    expect(page.locator('#trace [data-anchor="input"]').first).to_be_visible()
    expect(page.locator("#fileCount")).to_be_empty()
    route, response = held[0]
    route.fulfill(response=response)
    expect(page.locator("#fileCount")).to_have_text("1")
    case.assertTrue(page.locator("#detail").is_visible(),
                    "A late ticket-files response closed the selected round. Check hash restoration "
                    "in workspace.js. Rerun py -3.13 -B test_start.py --only web-panel --browser")
    expect(page.locator("#findRound")).to_have_value("1")
    expect(page).to_have_url(root + ticket + "/1?view=activity&q=1")
    page.go_back()
    expect(page.locator("#detail")).to_be_hidden()
    expect(page.locator("#findRound")).to_have_value("1")
    page.go_forward()
    expect(page.locator("#round")).to_have_value("1")
    held.clear()
    preview = root + ticket + "?view=files&pattern=**%2F*.txt&file=Notes.txt"
    page.goto(preview)
    expect(page.locator("#detail")).to_be_hidden()
    expect(page.locator("#latest")).to_be_hidden()
    page.locator("#findRound").fill("2")
    page.locator("#findRound").press("Enter")
    expect(page.locator('#trace [data-anchor="input"]').first).to_be_visible()
    route, response = held[0]
    route.fulfill(response=response)
    expect(page.locator("#fileCount")).to_have_text("Matched 1")
    expect(page.locator("#preview")).to_be_hidden()
    expect(page.locator("#round")).to_have_value("2")
    expect(page).to_have_url(root + ticket + "/2?view=activity&q=2")
    page.goto(preview)
    expect(page.locator("#contents")).to_have_text("Second")
    page.go_back()
    expect(page.locator("#round")).to_have_value("2")
    page.go_forward()
    expect(page.locator("#contents")).to_have_text("Second")
    page.close()


def long_todo_fixture(case):
    from _prompt_fixture import assignment

    request = "Read <request> & keep line breaks\n" * 90 + "End request"
    child = "Compare <child> & " + "x" * 3000 + "\nEnd child"
    ticket = case.invoke("ticket-create", project="demo", title="Long instructions", goal=request)
    case.steps = iter([dict(here=[dict(name="todo", arguments=assignment(child))]),
                       "Child reply", "Root reply"])
    case.assertTrue(case.ctx.runtime._run_demand("ticket-run", {"id": ticket["pm"]})["ok"])
    return ticket["id"], request, child


def browser_long_todos(browser, case, ticket, request, child):
    """Measure real hit targets before Playwright can scroll them into view."""
    from playwright.sync_api import expect

    url = f"http://127.0.0.1:{case.ctx.http.server_address[1]}/#{ticket}"
    for width, height in ((375, 812), (1440, 908)):
        page = browser.new_page(viewport=dict(width=width, height=height))
        page.set_default_timeout(policy.acceptance.browser_ms)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(url)
        expect(page.locator(".reply .prose")).to_have_text("Root reply")
        page.locator('[data-view="activity"]').click()
        tree = page.locator("#activityList")
        expect(tree.locator(".todoRound")).to_have_count(3)
        for number in (1, 2):
            button = tree.locator(f'.todoRound[data-round="{number}"]')
            hit = button.evaluate("""el=>{
                const list=el.closest("#activityList"), bounds=list.getBoundingClientRect();
                const r=el.getBoundingClientRect(), x=r.left+r.width/2, y=r.top+r.height/2;
                return {top:r.top, bottom:r.bottom, start:bounds.top, end:bounds.bottom,
                    scroll:list.scrollTop, overflow:list.scrollWidth-list.clientWidth,
                    visible:el.contains(document.elementFromPoint(x,y))};
            }""")
            case.assertTrue(hit["visible"] and hit["start"] <= hit["top"] < hit["bottom"] <= hit["end"]
                            and hit["scroll"] == hit["overflow"] == 0,
                            f"Round #{number} must be clickable without scrolling at {width}px. Got {hit}. "
                            "Keep long inputs out of the navigation row in todoNode and practice.css. "
                            "Rerun py -3.13 -B test_start.py --only web-panel --browser")
        tree.locator('.todoRound[data-round="1"]').click()
        expect(page.locator("#round")).to_have_value("1")
        page.keyboard.press("Escape")
        expect(page.locator("#detail")).to_be_hidden()
        inputs = tree.locator(".todoGoal")
        expect(inputs).to_have_count(2)
        for index, original in enumerate((request, child)):
            item = inputs.nth(index)
            text = item.locator(".prose")
            expect(text).to_be_hidden()
            case.assertTrue(item.locator("summary").evaluate("""el=>{
                const range=document.createRange();
                range.selectNodeContents(el.firstChild);
                return range.getClientRects().length===1 && el.scrollWidth<=el.clientWidth;
            }"""), f"Keep the disclosure label and preview on one line at {width}px")
            item.locator("summary").click()
            expect(text).to_be_visible()
            case.assertEqual(text.text_content(), original)
            case.assertTrue(text.evaluate("""el=>{
                el.scrollTop=el.scrollHeight;
                return el.scrollTop>0 && el.scrollWidth<=el.clientWidth;
            }"""))
        page.locator("#findRound").fill("#2")
        expect(tree.locator(".todoRole").first).to_have_text("Context")
        for item in inputs.all():
            case.assertGreater(item.locator(".prose").evaluate("el=>el.scrollTop"), 0)
            item.locator("summary").press("Enter")
            expect(item.locator(".prose")).to_be_hidden()
        tree.locator('.todoRound[data-round="2"]').click()
        expect(page.locator("#round")).to_have_value("2")
        case.assertFalse(errors, errors)
        page.close()


def browser_activity(page, case, errors, ticket):
    """Exercise the same filters, hierarchy and keyboard path on all layouts."""
    import json
    from playwright.sync_api import expect

    usage = page.locator("#summary")
    expect(usage.locator("table")).to_be_hidden()
    usage.locator("summary").click()
    expect(usage.locator("table")).to_be_visible()
    expect(usage.locator("tbody tr")).to_have_count(4)
    main = usage.locator('[data-source="main"]')
    expect(main.locator("td")).to_have_text(["4", "160", "20", "50.0% 80 / 160 · 4/4 calls"], use_inner_text=True)
    expect(usage.locator('[data-source="tools"]')).to_contain_text("0.0%")
    case.assertTrue(usage.evaluate("el=>el.scrollWidth<=el.clientWidth"))
    case.assertEqual(page.evaluate("""()=>{
        const panel=document.createElement("div");
        panel.innerHTML=usageBreakdown([{}, {main_status:"failed",recall_events:[
            {source:"notes",state:"reused"},
            {source:"memory",state:"answered",usage:{prompt_tokens:20,completion_tokens:0,cache_hit_tokens:10}},
            {source:"memory",state:"failed",usage:{prompt_tokens:80,cache_hit_tokens:0}},
            {source:"memory",state:"answered",usage:{prompt_tokens:40,cache_hit_tokens:50}}]}]);
        return [...panel.querySelectorAll("tbody tr")].map(row=>[...row.querySelectorAll("td")].map(
            c=>[...c.childNodes].map(n=>n.textContent).join(" ")))
            .concat([...panel.querySelectorAll(":scope>small")].slice(1).map(c=>c.textContent));
    }"""), [["1 1 failed", "—", "—", "—"], ["—", "—", "—", "—"], ["— 1 reused", "—", "—", "—"],
             ["3 1 failed", "140", "0 1/3", "10.0% 10 / 100 · 2/3 calls"],
             "Selector records missing in 1 round.", "Main request status unconfirmed in 1 round."])
    usage.locator("summary").click()

    hits = page.locator("#activityList .step, #activityList .todoRound")
    for mode in ("treeMode", "timeMode", "graphMode"):
        page.locator("#" + mode).click()
        page.locator("#kind").select_option("errors")
        expect(hits).to_have_count(1)
        expect(hits).to_have_attribute("data-round", "1")
        page.locator("#findRound").fill("#2")
        expect(hits).to_have_count(0)
        expect(page.locator("#range")).to_have_text("0 matches")
        page.locator("#kind").select_option("all")
        page.locator("#findRound").fill("999999")
        expect(hits).to_have_count(0)
        page.locator("#findRound").fill("#2")
        expect(hits).to_have_count(1)
        expect(hits).to_have_attribute("data-round", "2")
        if mode == "treeMode":
            expect(page.locator(".todoRole").first).to_have_text("Context")
        page.locator("#findRound").fill("")
        expect(hits).to_have_count(4)
    page.locator("#treeMode").click()
    original = page.viewport_size
    page.set_viewport_size(dict(width=original["width"], height=360))
    tree = page.locator("#activityList")
    case.assertGreater(tree.evaluate("el=>el.scrollHeight-el.clientHeight"), policy.console.timeline_margin_px)
    for target in ("el.scrollHeight", "0"):
        tree.evaluate("el=>{el.scrollTop=" + target + ";return new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(true))))}")
    case.assertFalse(errors, "Tree scrolling must not consult timeline pagination. " + repr(errors))
    page.set_viewport_size(original)
    page.locator("#kind").focus()
    page.keyboard.press("Tab")
    expect(hits.first).to_be_focused()
    page.keyboard.press("Enter")
    expect(page.locator('#trace [data-anchor="input"]').first).to_be_visible()
    if original["width"] <= policy.console.medium_px:
        expect(page.locator("#close")).to_be_focused()
        stops = page.locator("#detail button,#detail input,#detail summary,#detail [tabindex]").count()
        for key in ["Tab", "Shift+Tab"]:
            for step in range(stops):
                page.keyboard.press(key)
                case.assertTrue(page.evaluate("""()=> {
                    const el=document.activeElement,rect=el.getBoundingClientRect();
                    return !!el.closest('#detail') && el.contains(document.elementFromPoint(
                        rect.left+rect.width/2,rect.top+rect.height/2));
                }"""), f"Inspector focus moved behind the overlay on {key} at {step}.")
                if page.locator("#close").evaluate("el=>document.activeElement===el"):
                    break
            else:
                case.fail(f"{key} did not cycle through the inspector")
    page.keyboard.press("Escape")
    expect(page.locator("#detail")).to_be_hidden()
    expect(hits.first).to_be_focused()
    page.locator("#findRound").fill("#2")
    page.locator("#findRound").press("Enter")
    expect(page.locator('#trace [data-anchor="input"]').first).to_be_visible()
    expect(page.locator("#round")).to_have_value("2")
    wire, = case.invoke("ticket-replay", id=ticket, number=2, pair=True)["detail"]["wire"]
    prompt = json.loads(wire["response"].splitlines()[0])["decoder_request"]["prompt"]
    decoder = page.locator("#trace .decoderPrompt")
    decoder.locator("summary").click()
    expect(decoder.locator(".value")).to_be_visible()
    case.assertEqual(decoder.locator(".value").text_content(), prompt,
                     "Read decoder_request.prompt verbatim in inputView. Rerun python -B test_start.py --only web-panel --browser.")
    schemas = page.locator("#trace details").filter(has_text="Machine-readable tool schemas").first
    case.assertEqual(json.loads(schemas.locator(".schema .value").first.text_content()), json.loads(wire["request"])["tools"][0])
    case.assertTrue(page.locator("#trace").evaluate("el=>el.scrollWidth<=el.clientWidth"))
    page.keyboard.press("Escape")
    expect(page.locator("#detail")).to_be_hidden()
    page.locator("#findRound").fill("")
    page.locator("#timeMode").click()
    page.locator("#kind").select_option("deliveries")
    page.locator("#findRound").fill("#4")
    page.reload()
    expect(page.locator("#timeMode")).to_have_attribute("aria-pressed", "true")
    expect(page.locator("#kind")).to_have_value("deliveries")
    expect(page.locator("#findRound")).to_have_value("#4")
    expect(hits).to_have_count(1)
    page.locator("#kind").select_option("all")
    page.locator("#findRound").fill("")


def browser_selector_comparison(page, case, first, profile):
    """Compare an assigned child, its tool return and its caller's resumed decision."""
    import json
    from _prompt_fixture import prompt, selector_choices
    from playwright.sync_api import expect

    page.locator("#round").fill("3")
    page.locator("#round").press("Enter")
    page.locator("#trace [data-compare]").first.click()
    page.locator("#forkMode").click()
    study = page.locator("#forkStudy")
    study.select_option("rebuild")
    page.locator("#forkEdits > summary").click()
    page.locator("#forkPrompt").fill("Stale prompt")
    page.locator("#forkNote").fill("Stale Note")
    page.locator("#forkNoteCriterion").fill("Stale criterion")
    expect(page.locator("#forkNew")).to_have_text("Run four branches")
    study.select_option("selector")
    page.locator("#compareProfile").select_option(profile)
    expect(page.locator("#forkSelector")).to_contain_text("Main model settings stay unchanged")
    expect(page.locator("#forkSelector")).to_contain_text("Both branches use the PC chat selector")
    expect(page.locator("#forkSelector")).to_contain_text("Candidates can change")
    expect(page.locator("#forkText")).to_be_hidden()
    expect(page.locator("#forkNew")).to_have_text("Run two branches")
    page.locator("#forkAuto").uncheck()
    page.locator("#forkCount").fill("1")
    submissions = []

    def record(request):
        if request.method == "POST" and request.url.endswith("/rpc/demand_engine/run"):
            body = request.post_data_json
            if body["id"] == "ticket-fork":
                submissions.append(body["input"])

    original = dict(case.ctx.cfg["todos"]["recall_selector"])
    page.on("request", record)
    case.steps = iter([first, first, "Child control", "Child experiment", "Control reply", "Experiment reply"])
    try:
        page.locator("#forkNew").click()
        expect(page.locator("#forkMore")).to_be_visible(timeout=policy.acceptance.fork_wait_ms)
        study.select_option("control")
        page.locator("#compareProfile").select_option("pc" if profile != "pc" else "alternate")
        expect(page.locator("#forkSelector")).to_be_hidden()
        page.locator("#forkCount").fill("2")
        page.locator("#forkMore").click()
        expect(page.locator("#forkStatus")).to_contain_text("Branches stopped", timeout=policy.acceptance.fork_wait_ms)
    finally:
        page.remove_listener("request", record)
    with page.expect_download() as saved:
        page.locator("#forkExport").click()
    trace = json.loads(saved.value.path().read_text("utf8"))
    origin = dict(id=trace["origin"]["id"], number=3, exchange=0)
    target = {} if profile == "pc" else dict(target_profile=profile)
    edits = [dict(rebuild=True, selector_think=think, **target) for think in (False, True)]
    case.assertEqual(submissions[:2], [dict(origin, **edit) for edit in edits],
                     "Check checkpoint branch construction. Rerun py -3.13 -B test_start.py --only web-panel --browser.")
    case.assertEqual([branch["edit"] for branch in trace["branches"]], edits)
    case.assertEqual(len(submissions), 6)
    cursors = [post["cursor"] for post in submissions[2:]]
    case.assertEqual(len(set(cursors)), 4)
    case.assertEqual(submissions[2:], [dict(origin, cursor=c, **target) for c in cursors])
    pair = page.locator("#forkResults.paired > section")
    expect(pair).to_have_count(2)
    for index, branch in enumerate(trace["branches"]):
        panel = pair.nth(index)
        thinking = "thinking on" if index else "thinking off"
        expect(panel.locator("h2")).to_contain_text("PC chat selector " + thinking)
        expect(panel).to_contain_text("1 receipt")
        case.assertEqual([row["depth"] for row in branch["rows"]], [1, 1, 0])
        child, resumed, parent = branch["rows"]
        entry = child["memory_lookup"]["shown"]
        case.assertTrue(entry)
        case.assertEqual(resumed["retained_memory"]["source"], child["number"])
        case.assertEqual(resumed["retained_memory"]["shown"], entry)
        case.assertEqual(parent["retained_memory"]["shown"], [])
        case.assertEqual(child["request"]["messages"][1], resumed["request"]["messages"][1])
        case.assertIn(prompt("recall.memory_title"), resumed["request"]["messages"][1]["content"])
        case.assertNotIn(prompt("recall.memory_title"), parent["request"]["messages"][1]["content"])
        case.assertIn("Child experiment" if index else "Child control", str(parent["request"]["messages"]))
        for step, row in enumerate(branch["rows"]):
            case.assertIs(row["selector_think"], bool(index))
            decision = panel.locator(":scope > details").nth(step)
            visible = decision.locator(".selectorTrace + details")
            expect(visible).to_contain_text(f'{len(row["tool_sources"])} tools offered')
            references = row["tool_references"]
            case.assertFalse(set(references).intersection(row["tool_sources"]))
            if references:
                expect(visible).to_contain_text("1 reference" if len(references) == 1 else f"{len(references)} references")
            else:
                expect(visible.locator(":scope > summary")).not_to_contain_text("reference")
            shown = sum(n["shown"] for n in row["notes"])
            if shown:
                expect(visible).to_contain_text("1 Skill shown" if shown == 1 else f"{shown} Skills shown")
            else:
                expect(visible.locator(":scope > summary")).not_to_contain_text("Skills shown")
            expect(visible).to_contain_text(f'Memory shown {len(entry) if step < 2 else 0}')
            if step == 1:
                expect(visible).to_contain_text(f'Retained from round {child["number"]}')
            expect(visible).to_contain_text("Check receipts for execution")
            expect(visible).not_to_contain_text("undefined")
            expect(visible).not_to_have_attribute("open", "")
            visible.locator(":scope > summary").click()
            expect(visible.locator("details[open]")).to_have_count(0)

            def expand(item):
                item.locator("summary").click()
                expect(item.locator(".value")).to_be_visible()
                text = item.locator(".value").text_content()
                item.locator("summary").click()
                return text

            case.assertEqual(json.loads(expand(visible.locator(".forkInput"))), row["request"])
            records = decision.locator(".selectorTrace")
            expect(records).to_be_visible()
            case.assertTrue(records.evaluate("d=>d.scrollWidth<=d.clientWidth"))
            for source, key in (("tools", "tool_lookup"), ("notes", "note_lookup"), ("memory", "memory_lookup")):
                result = records.locator(f'[data-source="{source}"]')
                count = result.evaluate("d=>d.previousElementSibling.querySelector('small').textContent")
                events = [event for event in row["recall_events"] if event["source"] == source]
                if step:
                    case.assertNotIn(key, row)
                    case.assertEqual(events, [])
                    case.assertEqual(count, "Count unavailable")
                    expect(result.locator("b")).to_have_text("No selection record")
                    expect(result.locator("small")).to_have_text("No request sent")
                    expect(visible.locator(".selectorInput, .selectorAnswer")).to_have_count(0)
                    continue
                audit = row[key]
                case.assertEqual([event["state"] for event in events], ["answered"])
                lookup = audit["rerank"]
                case.assertEqual(count, "1 candidate" if lookup["shortlisted"] == 1 else f'{lookup["shortlisted"]} candidates')
                positions = ", ".join(map(str, lookup["selected"]))
                expect(result.locator("b")).to_have_text("Positions " + positions)
                expect(result).to_contain_text(f'1 request · {thinking} · {lookup["elapsed_ms"]} ms')
                expect(result).to_contain_text("100 in / 0 out")
                title = "Skills" if source == "notes" else source.title()
                request = json.loads(expand(visible.locator(".selectorInput").filter(has_text=title+" selector input")))
                case.assertEqual(request, lookup["request"])
                case.assertIs(request["local_think"], bool(index))
                case.assertIn("selected", request["response_format"]["json_schema"]["schema"]["properties"])
                answer = expand(visible.locator(".selectorAnswer").filter(has_text=title+" public answer"))
                case.assertEqual(answer, lookup["response"])
                case.assertEqual(json.loads(answer)["selected"], selector_choices(source, lookup["selected"]))
                case.assertNotIn("S1 · Assignment", str(row["request"]))
                if source == "notes":
                    case.assertEqual(lookup["cited_sources"]["S1"]["candidates"], lookup["selected"])
                    expect(visible).to_contain_text("Cited source S1")
            visible.locator(":scope > summary").click()
    evidence, empty = page.evaluate("""() => {
        const request={local_think:true,reasoning_content:"private-marker",messages:[
            {role:"assistant",thinking:"private-marker",reasoning_blocks:[{type:"thinking",thinking:"private-marker"}],
             content:[{type:"thinking",text:"private-marker"},{type:"text",text:"public-marker"}]}]};
        const row={number:1,request,calls:[],receipts:[],tool_sources:{example:[]},
            tool_lookup:{rerank:{state:"selected",selected:[],shortlisted:3,request,reused:true}},
            note_lookup:{rerank:{state:"unavailable",shortlisted:2,request,response:"private-marker"}},
            memory_lookup:{shown:[],candidates:[{id:"private-marker",position:1},{position:2},{}],
                rerank:{state:"selected",selected:[2,1],elapsed_ms:0,batches:[{request},{request},{request,reused:true}]}},
            recall_events:[{source:"tools",state:"reused"},{source:"notes",state:"failed",usage:{total_tokens:7}},
                {source:"memory",state:"answered",usage:{prompt_tokens:15}},{source:"memory",state:"answered"},
                {source:"memory",state:"reused"}]};
        return [forkTrace(row,true,true),selectorTrace({...row,recall_events:[],memory_lookup:{state:"no_history"},
            note_lookup:{rerank:{state:"no_candidates",shortlisted:0}},tool_lookup:{state:"disabled"}})];
    }""")
    for label in ("public-marker", "Selected none", "No request sent · 1 reused", "Selection unavailable", "1 failed",
                  "7 total", "2 candidates", "Positions 2, 1", "2 requests · thinking on · 1 reused · 0 ms",
                  "15 (1/2) in / — out", "1 tool offered", "0 receipts", "No validated answer",
                  "Memory · Batch 3 selector input", "Reused"):
        case.assertIn(label, evidence)
    for label in ("private-marker", "999"):
        case.assertNotIn(label, evidence)
    case.assertEqual(empty.count("No request sent"), 3)
    for label in ("Selection disabled", "0 candidates", "No candidates", "No history"):
        case.assertIn(label, empty)
    case.assertFalse(case.ctx.forks.waiting)
    case.assertEqual(case.ctx.cfg["todos"]["recall_selector"], original)
    case.assertTrue(page.locator("#compare").evaluate("d=>d.scrollWidth<=d.clientWidth"))
    page.keyboard.press("Escape")


def browser_retry(page, case):
    """Lose committed replies, edit the draft and retry two distinct pending inputs."""
    import json
    from playwright.sync_api import expect

    page.locator("#new").click()
    goal = "Retry after a lost response"
    message, model = page.locator("#message"), page.locator("#model")
    message.fill(goal)
    default = model.input_value()
    alternate_title = "Different options for the same goal"
    attempts = []

    def options(title):
        page.locator("#ticketOptions").click()
        page.locator('#change [name="title"]').fill(title)
        page.locator('#change [type="submit"]').click()

    def lose_response(route):
        data = json.loads(route.request.post_data or "{}")
        if data.get("id") != "ticket-create":
            return route.continue_()
        response = route.fetch()
        attempts.append((data["input"]["request_id"], response.status))
        if len(attempts) <= 3:
            return route.abort()
        route.fulfill(response=response)

    page.route("**/rpc/demand_engine/run", lose_response)
    for edit in ("undo", "switch", "restore"):
        page.locator("#submit").click()
        expect(page.locator("#banner")).to_be_visible()
        page.reload()
        expect(message).to_have_value(goal)
        if edit == "undo":
            message.fill(goal + "?")
            message.press("Backspace")
        elif edit == "switch":
            model.select_option("alternate")
            options(alternate_title)
        else:
            model.select_option(default)
            options("")
            message.fill("")
            page.reload()
            expect(message).to_have_value("")
            message.fill(goal)
    page.locator("#submit").click()
    expect(page.locator("#title")).to_have_text(goal)
    first, other = attempts[0][0], attempts[2][0]
    case.assertNotEqual(first, other)
    case.assertEqual(attempts, [(first, 200), (first, 200), (other, 200), (first, 200)],
                     "Reverting the draft must restore its unconfirmed ID. Trace ticket-create "
                     "request_id. Rerun py -3.13 -B test_start.py --only web-panel --browser")
    page.locator("#new").click()
    message.fill(goal)
    model.select_option("alternate")
    options(alternate_title)
    page.locator("#submit").click()
    expect(page.locator("#title")).to_have_text(alternate_title)
    case.assertEqual(attempts[-1], (other, 200))
    titles = [t["title"] for t in case.invoke("ticket-list", project="demo")["items"]]
    case.assertEqual((titles.count(goal), titles.count(alternate_title)), (1, 1))
    page.locator("#new").click()
    model.select_option(default)
    message.fill(goal)
    page.locator("#submit").click()
    expect(page.locator("#title")).to_have_text(goal)
    case.assertNotEqual(attempts[0][0], attempts[-1][0])
    page.unroute("**/rpc/demand_engine/run", lose_response)


def browser_ticket_options(page, case):
    """Drive ticket options through the real console, with the fixture as the model."""
    from concurrent.futures import ThreadPoolExecutor
    import json
    from playwright.sync_api import expect

    page.locator("#new").click()
    page.locator("#message").fill("Goal")
    for cap, preview in ((64, 150), (150, 64)):
        actual = page.evaluate("""settings=>[automaticTitle("字".repeat(65),settings),
            automaticTitle("😀".repeat(65),settings)]""", dict(title_chars=cap, title_preview_chars=preview))
        case.assertEqual(actual, ["字" * 64, "😀" * 64])
    models = case.ctx.cfg["llm"]["profiles"]
    page.locator("#model").select_option("alternate")
    expect(page.locator("#hint")).to_contain_text("Charges may apply")
    page.locator("#overview").click()
    expect(page.locator("#results")).to_contain_text("Mixed")
    page.locator("#new").click()
    expect(page.locator("#message")).to_have_value("Goal")
    expect(page.locator("#model")).to_have_value("alternate")
    models["alternate"]["model"] = "new-offline-model"
    page.locator("#refresh").click()
    expect(page.locator("#model")).to_have_value("")
    expect(page.locator("#submit")).to_be_disabled()
    page.locator("#model").select_option("pc")
    page.locator("#ticketOptions").click()
    expect(page.locator("#noteResponses")).to_have_count(0)
    expect(page.locator("#requiredTool")).to_be_hidden()
    manual = "😀" * (policy.tickets.title_chars + 1)
    page.locator('#change [name="title"]').fill(manual)
    page.locator('#change [type="submit"]').click()
    expect(page.locator("#editorError")).to_contain_text(str(policy.tickets.title_chars))
    expect(page.locator('#change [name="title"]')).to_have_value(manual)
    page.locator('#change [name="title"]').fill("Options test")
    page.locator("#advancedTicket summary").click()
    page.locator('#change [name="task"]').fill("Independent task")
    catalog = case.invoke("library-control", section="tools", project="demo")
    requirements = catalog["requirements"]
    access = page.locator('#change [name="tool_access"]')
    modes = catalog["access_modes"]
    expect(access.locator("option")).to_have_text([mode["label"] for mode in modes])
    for mode in [*modes, modes[0]]:
        level = mode["catalog"]
        access.select_option(mode["value"] or "")
        expect(page.locator('#requiredTool option:not([value=""])'),
               "The menu must render exactly the operations admitted by this project and access level. "
               "Inspect library-control requirements and the ticket options dialog. "
               "Rerun py -3.13 -B test_start.py --only web-panel --browser.").to_have_text(requirements[level])
    page.locator("#requiredTool").select_option("means.manual")
    page.locator('#change [name="tool_access"]').select_option("read")
    expect(page.locator('#change [name="before_done"]')).to_have_value("means.manual")
    expect(page.locator('#requiredTool option[value="exec"]')).to_have_count(0)
    page.locator('#change [name="before_done"]').fill("not_a_real_operation")
    page.locator('#change [type="submit"]').click()
    page.locator("#submit").click()
    expect(page.locator("#banner")).to_be_visible()
    expect(page.locator("#banner")).to_contain_text("not_a_real_operation")
    expect(page.locator("#message")).to_have_value("Goal")
    page.locator("#ticketOptions").click()
    page.locator('#change [name="before_done"]').fill("")
    page.locator("#requiredTool").select_option("memory.conversation")
    page.locator('#change [type="submit"]').click()
    page.locator("#submit").click()
    expect(page.locator("#title")).to_have_text("Options test")
    expect(page.locator("#messages")).to_contain_text("Independent task")
    page.locator("#info").click()
    expect(page.locator("#editorTitle")).to_have_text("Chat details")
    expect(page.locator('#editor [data-action="pauseTicket"]')).to_be_visible()
    expect(page.locator("#editor")).to_contain_text("Read tools and context")
    expect(page.locator("#editor")).to_contain_text("memory.conversation")
    page.keyboard.press("Escape")
    page.locator("#pause").click()
    page.locator('#change [name="reason"]').fill("Review input")
    page.locator('#change [type="submit"]').click()
    expect(page.locator("#pause")).to_have_text("Resume")
    page.locator("#info").click()
    expect(page.locator("#editorTitle")).to_have_text("Chat details")
    expect(page.locator("#editor")).to_contain_text("Review input")
    page.keyboard.press("Escape")
    page.locator("#new").click()
    page.locator("#message").fill("Draft before reload")
    page.locator("#model").select_option("alternate")
    page.locator("#ticketOptions").click()
    page.locator('#change [name="title"]').fill("Draft title")
    page.locator("#change details summary").first.click()
    page.locator('#change [name="rounds"]').fill("7")
    page.locator('#change [name="seconds"]').fill("42")
    page.locator("#advancedTicket summary").click()
    page.locator('#change [name="task"]').fill("Draft task")
    page.locator('#change [name="tool_access"]').select_option("read")
    page.locator('#change [name="before_done"]').fill("publish\nmemory.conversation")
    page.locator('#change [type="submit"]').click()
    expect(page.locator("#draftOptions")).to_contain_text("Draft title")
    page.reload()
    expect(page.locator("#title")).to_have_text("New chat")
    expect(page.locator("#message")).to_have_value("Draft before reload")
    expect(page.locator("#model")).to_have_value("alternate")
    expect(page.locator("#draftOptions")).to_contain_text("Draft title")
    expect(page.locator("#draftOptions")).to_contain_text("Resource limits on")
    page.locator("#ticketOptions").click()
    expect(page.locator('#change [name="title"]')).to_have_value("Draft title")
    expect(page.locator('#change [name="rounds"]')).to_have_value("7")
    expect(page.locator('#change [name="seconds"]')).to_have_value("42")
    expect(page.locator('#change [name="task"]')).to_have_value("Draft task")
    expect(page.locator('#change [name="tool_access"]')).to_have_value("read")
    expect(page.locator('#change [name="before_done"]')).to_have_value("publish\nmemory.conversation")
    page.locator("#resetOptions").click()
    page.locator('#change [type="submit"]').click()
    expect(page.locator("#draftOptions")).to_be_hidden()
    fallback = page.evaluate("()=>modelChoice(null)")
    page.locator("#model").select_option(fallback)
    page.locator("#message").fill("")
    page.locator("#new").click()
    page.locator("#message").fill("Optional context")
    page.locator("#ticketOptions").click()
    expect(page.locator('#change [name="tool_access"]')).to_have_value("")
    expect(page.locator('#change [name="before_done"]')).to_have_value("")
    page.locator("#advancedTicket summary").click()
    expect(page.locator("#noteResponses")).to_have_count(0)
    page.locator('#change [type="submit"]').click()
    page.locator("#submit").click()
    expect(page.locator("#title")).to_have_text("Optional context")
    ticket = case.invoke("ticket-get", id=page.url.split("#")[-1])
    case.assertNotIn("note_responses", ticket["options"])
    case.steps = iter(["Delivered", "Compared", "Forked"])
    with ThreadPoolExecutor() as worker:
        run = worker.submit(case.ctx.runtime._run_demand, "ticket-run", {"id": ticket["pm"]}).result()
    case.assertTrue(run["ok"])
    page.locator("#sync").click()
    expect(page.locator(".reply .prose")).to_contain_text("Delivered")
    page.locator('[data-view="activity"]').click()
    page.locator("#activityList [data-round]").first.click()
    expect(page.locator(".checklistEvidence")).to_contain_text("No Skill request identified")
    expect(page.locator(".checklistEvidence")).to_contain_text("No Skill receipt recorded")
    page.locator("#trace [data-compare]").first.click()
    expect(page.locator("#compareSource")).to_contain_text("Native tools sent · argument schemas")
    page.locator("#compareProfile").select_option("alternate")
    expect(page.locator("#profileNotice")).to_contain_text("Provider charges")
    page.locator("#sampleOnce").click()
    expect(page.locator("#compareResults")).to_contain_text("Compared")
    page.locator("#forkMode").click()
    page.locator("#forkNew").click()
    expect(page.locator("#forkResults")).to_contain_text("Forked")
    expect(page.locator("#forkResults")).to_contain_text("alternate")
    page.locator("#compareProfile").select_option("pc")
    page.locator("#forkStudy").select_option("rebuild")
    page.locator("#forkAuto").uncheck()
    page.locator("#forkCount").fill("1")
    case.steps = iter([dict(here=[dict(name="skill", arguments=dict(action="read", index=1))]),
                       "Continued control"])
    page.locator("#forkNew").click()
    expect(page.locator("#forkMore")).to_be_visible()
    with page.expect_download() as saved:
        page.locator("#forkExport").click()
    branch, = json.loads(saved.value.path().read_text("utf8"))["branches"]
    first, = branch["rows"]
    case.assertTrue(first["rebuilt"])
    case.assertEqual([call["function"]["name"] for call in first["calls"]], ["skill"])
    case.assertEqual(first["receipts"][0]["arguments"]["action"], "read")
    case.assertTrue(first["receipts"][0]["ok"])
    page.locator("#forkMore").click()
    expect(page.locator("#forkResults")).to_contain_text("Continued control")
    with page.expect_download() as exported:
        page.locator("#forkExport").click()
    resumed, = json.loads(exported.value.path().read_text("utf8"))["branches"]
    case.assertEqual(resumed["rows"][:1], branch["rows"])
    case.assertEqual(resumed["rows"][-1]["state"], "returned")
    page.keyboard.press("Escape")


if __name__ == "__main__":
    unittest.main()
