"""Test static web asset resolution, path escape rejection, bundle concatenation and registration wrappers."""

from hive_policy import policy
import tempfile
import re
import unittest
from pathlib import Path
from types import SimpleNamespace

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from _winlink import make_dir_link, remove_dir_link  # noqa: E402


from ai_new.modules.agent.web.private import _panel  # noqa: E402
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
        self.registered = []

    def register(self, name, fn, desc=None, module=None):
        self.registered.append(name)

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


class AssetTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.outside = tempfile.mkdtemp()
        Path(self.outside, "secret.txt").write_text("TOPSECRET")
        Path(self.tmp, "console").mkdir()
        # The data root contains a directory link pointing outside it. Reject the resolved realpath.
        make_dir_link(Path(self.tmp, "console", "escape"), self.outside)

    def tearDown(self):
        remove_dir_link(Path(self.tmp, "console", "escape"))
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)
        shutil.rmtree(self.outside, ignore_errors=True)


class SetupTest(unittest.TestCase):
    def test_setup_wraps_handlers_with_paths(self):
        tmp = tempfile.mkdtemp()
        ctx, api = make_ctx(tmp, {}, {"web.paths": {"console": "console/{rel}"}})
        captured = {}

        class RecApi(FakeApi):
            def register(self, name, fn, desc=None, module=None):
                captured[name] = fn

        ctx.api = RecApi({}, {"web.paths": {"console": "console/{rel}"}})
        self.assertTrue(_panel.setup(ctx))
        self.assertTrue(hasattr(ctx, "web"))
        self.assertEqual(set(captured), {"web.gate"})

    def test_package_setup_delegates(self):
        import ai_new.modules.agent.web as web_pkg
        tmp = tempfile.mkdtemp()
        ctx, api = make_ctx(tmp, {})
        self.assertTrue(web_pkg.setup(ctx))
        self.assertTrue(hasattr(ctx, "web"))


def browser_acceptance():
    """Check the assembled console in Chromium with synthetic replies and a lost acknowledgement."""
    import json
    import threading
    from playwright.sync_api import expect, sync_playwright
    from test_ticket_path import TicketPathTest
    from test_console_settings import browser_settings
    from _console_library import browser_library

    case = TicketPathTest("test_interleaved_native_calls_return_in_issue_order")
    try:
        case.setUp()
        case.ctx.cfg["llm"]["schema_first"] = False
        case.ctx.cfg["llm"].setdefault("profiles", {})["pc"] = dict(
            model="fixture", context_length=16384, schema_first=False)
        case.test_interleaved_native_calls_return_in_issue_order()
        case.ctx.cfg["llm"].setdefault("profiles", {})["alternate"] = dict(
            model="fixture-alternate", base_url="http://localhost:11434/v1", context_length=16384)
        ticket = case.invoke("ticket-list", project="demo")["items"][0]
        case.invoke("artifacts-write", layer="ticket", project="demo", ticket=ticket["id"],
                    path="Notes.txt", content="Start\n" + "x"*16003 + "Needle one\nNeedle two")
        host = case.ctx.http
        case.assertEqual(host.server_address[0], "127.0.0.1")
        threading.Thread(target=host.serve_forever, daemon=True).start()
        case.addCleanup(host.shutdown)
        with sync_playwright() as client:
            browser = client.chromium.launch(headless=True)
            wide = browser.new_page(viewport=dict(width=1920, height=1080))
            wide.set_default_timeout(policy.acceptance.browser_ms)
            wide.goto(f"http://127.0.0.1:{host.server_address[1]}/#project/demo")
            expect(wide.locator("#scopeFilter")).to_be_visible()
            box = wide.locator("#collection").bounding_box()
            case.assertGreater(box["width"], 1500)
            case.assertGreater(box["height"], 700)
            case.assertEqual(wide.evaluate("()=>document.querySelector('#collection').parentElement.tagName"), "MAIN")
            case.assertTrue(wide.locator("#collection").evaluate("el=>el.scrollWidth<=el.clientWidth"))
            wide.close()
            for width, height in ((375, 730), (1152, 754)):
                page = browser.new_page(viewport=dict(width=width, height=height))
                page.set_default_timeout(policy.acceptance.browser_ms)
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.goto(f"http://127.0.0.1:{host.server_address[1]}/#project/demo")
                expect(page.locator("#scopeFilter")).to_be_visible()
                expect(page.locator("#storedStatus")).to_have_count(0)
                expect(page.locator("#account")).to_contain_text("Legacy token")
                page.evaluate("""()=>showAccount({enabled:true,username:"owner",legacy:true,
                              default_password:true,warning:"Local fixture warning"})""")
                expect(page.locator("#authWarning")).to_contain_text("Default or empty password")
                expect(page.locator("#account")).to_contain_text("Account owner")
                page.evaluate("""async()=>showAccount(await api("auth-status"))""")
                page.locator("#scopeFilter").select_option(label="Closed")
                expect(page.locator("#results")).to_contain_text("No matches")
                page.locator("#scopeFilter").select_option(label="All activity")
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
                expect(page.locator("#messages details.activity summary").first).to_have_text("View activity")
                expect(page.locator("#messages details.activity > small").first).to_be_hidden()
                expect(page.locator(".reply .actionLog summary")).to_contain_text("recorded")
                expect(page.locator(".reply .actionLog ol")).to_be_hidden()
                page.locator(".reply .actionLog summary").click()
                expect(page.locator(".reply .actionLog ol")).to_be_visible()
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
                expect(page.locator(".ticket[aria-current=page]")).to_be_visible()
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
                expect(page.locator("#fileRange")).to_contain_text("1–1 of 1 file")
                case.assertTrue(page.locator("#files").evaluate("el=>el.scrollWidth<=el.clientWidth"))
                page.locator("#clearFileList").click()
                page.locator('#files .file').first.click()
                expect(page.locator("#contents")).to_contain_text("Start")
                page.locator("#fileNext").click()
                expect(page.locator("#contents")).to_contain_text("Needle two")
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
                replay = page.evaluate("""() => ({
                    grammar: wireChannel({format:{anyOf:[{type:'object'}]}}),
                    plain: wireChannel({messages:[]}),
                    notes: noteRerank({state:'selected',elapsed_ms:0,selected:[2],requested_capability:'Read tables',
                        candidates:['private_id'],reserved:['private_id'],thinking:'hidden',
                        request:{messages:[{role:'user',content:'Task <input> and candidates'}]}}),
                    empty: noteRerank({state:'selected',selected:[],requested_capability:'Edit tables'}),
                    fallback: noteRerank({state:'fallback',reason:'invalid_selection',response:'hidden'}),
                    reserved: noteRerank({state:'reserved',selected:[],reserved:['private_id']}),
                    absent: noteRerank(),
                    recall: memoryRows({memory_lookup:{shown:[{index:1,number:17,view:'input'}]}},'quoted text','Memory'),
                    reply: modelText('{"reply":"hello"}'),
                    tool: modelText('{"calls":[{"name":"example","arguments":{}}]}')
                })""")
                check = unittest.TestCase()
                check.assertEqual(replay["grammar"], "JSON Schema sent")
                check.assertEqual(replay["plain"], "No wire schema recorded")
                check.assertIn("Selected 2 · 0 ms", replay["notes"])
                check.assertIn("Task &lt;input&gt; and candidates", replay["notes"])
                check.assertIn("[2]", replay["notes"])
                check.assertIn("Read tables", replay["notes"])
                check.assertIn("Edit tables", replay["empty"])
                check.assertIn("Empty selection", replay["empty"])
                check.assertIn("Vector fallback", replay["fallback"])
                check.assertIn("invalid_selection", replay["fallback"])
                check.assertIn("Reserved slots only", replay["reserved"])
                check.assertEqual("", replay["absent"])
                for key in ("notes", "reserved", "fallback"):
                    check.assertNotIn("private_id", replay[key])
                    check.assertNotIn("hidden", replay[key])
                check.assertIn("Memory 1", replay["recall"])
                check.assertIn('data-round="17"', replay["recall"])
                check.assertIn("quoted text", replay["recall"])
                check.assertIn("Original model output", replay["reply"])
                check.assertIn("Requested example", replay["tool"])
                evidence = page.evaluate("""()=>{
                    const choices=[{index:2,id:"internal-id",revision:"internal-key"}];
                    const detail={origins:{state:{checklist_choices:choices}},note_matches:[
                        {...choices[0],path:["Review","Library name"]}],decision_mode:"json_schema",
                        messages:[{content:JSON.stringify({calls:[{name:"checklist",arguments:{action:"open",index:2}}]})}]};
                    const wire={format:{anyOf:[{required:["reply"]},{required:["calls"]}]}};
                    return [noteContract(detail,wire),noteContract({...detail,note_response_indices:[2]},{}),
                        checklistEvidence(detail),checklistEvidence({...detail,observations:{
                            "1/0":{name:"checklist",operation:"checklist.open",ok:false}}})];
                }""")
                check.assertIn("Optional Notes", evidence[0])
                check.assertIn("Note 2 · Review / Library name", evidence[0])
                check.assertNotIn("internal-", "".join(evidence))
                check.assertIn("Hive requires Note responses", evidence[1])
                check.assertIn("No provider grammar", evidence[1])
                check.assertIn("Requested checklist.open", evidence[2])
                check.assertIn("No Checklist receipt recorded", evidence[2])
                check.assertIn("checklist.open failed", evidence[3])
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
                expect(page.locator("#trace .inspectorStats")).not_to_have_attribute("open", "")
                page.locator("#trace [data-compare]").first.click()
                expect(page.locator("#samplePrompts")).to_be_disabled()
                page.locator("#promptField").select_option(label="todo · Description")
                original = page.locator("#originalPrompt").input_value()
                page.locator("#editedPrompt").fill("Changed description")
                page.locator("#pairCount").fill("2")
                first = dict(here=[dict(name="session_recall", arguments=dict(turns=[1]))])
                second = dict(here=[dict(name="session_recall", arguments=dict(turns=[2]))])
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
                page.locator("#forkStudy").select_option("rebuild" if width == 1152 else "text")
                if width == 1152:
                    expect(page.locator("#forkSource")).to_contain_text("including the first decision")
                expect(page.locator("#forkAuto")).to_be_checked(checked=policy.fork.until_return)
                expect(page.locator("#forkCount")).to_have_value(str(policy.fork.sample_decisions))
                expect(page.locator("#forkLifetime")).to_have_text(str(policy.fork.idle_minutes))
                page.locator("#forkAuto").uncheck()
                page.locator("#forkCount").fill("1")
                page.locator("#forkPrompt").fill("Additional rule")
                page.locator("#forkNote").fill("Additional note")
                page.locator("#forkNew").click()
                expect(page.locator("#forkMore")).to_be_visible()
                expect(page.locator("#forkResults section")).to_have_count(3)
                if width == 1152:
                    expect(page.locator("#forkResults")).to_contain_text("Rebuilt input")
                page.locator("#forkResults section > details").first.locator("summary").first.click()
                case.assertTrue(page.locator("#compare").evaluate("d=>d.scrollWidth<=d.clientWidth"))
                page.locator("#forkMore").click()
                expect(page.locator("#forkStatus")).to_contain_text("Branches stopped")
                expect(page.locator("#forkResults section > details")).to_have_count(6)
                expect(page.locator("#forkExport")).to_be_visible()
                case.assertFalse(case.ctx.forks.waiting)
                def seed(project, revision, directory):
                    (directory / "example.bin").write_bytes(b"\x00private\xff")
                    return {}
                case.ctx.forks.fixture = seed
                discover = dict(here=[dict(name="means", arguments=dict(collection="tools", query="publish"))])
                publish = dict(here=[dict(name="publish", arguments=dict(path="example.bin"))])
                case.steps = iter([discover] * 3 + [publish] * 3 + ["First", "Second", "Third"])
                page.locator("#forkAuto").check()
                expect(page.locator("#forkCount")).to_be_disabled()
                page.locator("#forkNew").click()
                expect(page.locator("#forkStatus")).to_contain_text("Branches stopped", timeout=policy.acceptance.fork_wait_ms)
                downloads = page.locator("#forkResults button").filter(has_text="example.bin")
                expect(downloads).to_have_count(3)
                with page.expect_download() as saved:
                    downloads.first.click()
                case.assertEqual(saved.value.path().read_bytes(), b"\x00private\xff")
                case.assertEqual(saved.value.suggested_filename, "example.bin")
                case.assertFalse(case.ctx.forks.waiting)
                case.assertEqual([f["path"] for f in case.invoke("ticket-files", id=ticket["id"])["items"]], ["Notes.txt"])
                case.ctx.forks.fixture = None
                page.locator("#forkStudy").select_option("rebuild")
                toggle = page.locator("#forkResponses")
                expect(toggle).to_be_visible()
                expect(toggle).not_to_be_checked()
                toggle.check()
                expect(page.locator("#forkEdits")).to_be_hidden()
                expect(page.locator("#forkNew")).to_have_text("Run two branches")
                page.locator("#forkStudy").select_option("text")
                expect(toggle).to_be_hidden()
                expect(toggle).not_to_be_checked()
                page.locator("#forkStudy").select_option("rebuild")
                toggle.check()

                def paired_steps():
                    yield "Unedited control"
                    indices = re.findall(r"\[Candidate Note (\d+)\]", case.systems[-1])
                    case.assertTrue(indices)
                    answer = dict(applies_to_current_practice="undecided", use_checklist="no",
                                  how="Unrelated <sample>")
                    yield json.dumps(dict(note_responses={k: answer for k in indices},
                                          reply="Private response"))

                case.steps = paired_steps()
                page.locator("#forkAuto").uncheck()
                page.locator("#forkCount").fill("1")
                page.locator("#forkNew").click()
                expect(page.locator("#forkStatus")).to_contain_text("Branches stopped", timeout=policy.acceptance.fork_wait_ms)
                pair = page.locator("#forkResults.paired > section")
                expect(pair).to_have_count(2)
                expect(pair.first).to_contain_text("Unedited control")
                expect(pair.last).to_contain_text("Unrelated <sample>")
                expect(pair.last).to_contain_text("Applies here undecided")
                expect(pair.last).to_contain_text("Would use Checklist no")
                expect(pair.first).not_to_contain_text("Would use Checklist")
                expect(pair.last).to_contain_text("Private response")
                expect(pair.last.locator("sample")).to_have_count(0)
                expect(pair.last).to_contain_text("0 receipts")
                case.assertTrue(page.locator("#compare").evaluate("d=>d.scrollWidth<=d.clientWidth"))
                with page.expect_download() as paired:
                    page.locator("#forkExport").click()
                trace = json.loads(paired.value.path().read_text("utf8"))
                case.assertEqual([branch["edit"] for branch in trace["branches"]],
                                 [dict(rebuild=True, target_profile="pc", note_responses=mode) for mode in (False, True)])
                shown = [[(n["index"], n["overview"]) for n in branch["rows"][0]["notes"] if n["shown"]]
                         for branch in trace["branches"]]
                case.assertTrue(shown[0])
                case.assertEqual(shown[0], shown[1])
                case.assertEqual(trace["branches"][1]["rows"][0]["note_response_indices"], [i for i, _ in shown[1]])
                case.assertNotIn("note_questions", trace["branches"][0]["rows"][0])
                expect(pair.first.locator(".noteQuestion")).to_have_count(0)
                experiment = trace["branches"][1]["rows"][0]
                questions = [experiment["note_questions"][str(i)] for i in experiment["note_response_indices"]]
                case.assertEqual(pair.last.locator(".noteQuestion").all_text_contents(), questions)
                case.assertEqual(set(experiment["note_responses"]), set(experiment["note_questions"]))
                for decision in experiment["note_responses"].values():
                    case.assertEqual(decision, dict(applies_to_current_practice="undecided", use_checklist="no",
                                                   how="Unrelated <sample>"))
                for question in questions:
                    case.assertIn(question, experiment["request"]["messages"][0]["content"])
                rendered = page.evaluate("""() => {
                    const action = {name:"example", arguments:{mode:"read"}};
                    const row = {number:1, request:{}, calls:[], receipts:[], note_responses_enabled:true,
                        notes:[{shown:false,overview:"Hidden candidate"},{shown:true,index:2,overview:"Visible candidate"}],
                        note_response_indices:[2], text:JSON.stringify({calls:[action]})};
                    const rejected = forkTrace({...row, diagnostic:"Missing response"},true);
                    const executed = forkTrace({...row,note_responses:{2:"Applicable"},
                        receipts:[{invocation:"1/0",name:"example",arguments:action.arguments,
                                   header:"Read failed",text:"Unavailable",ok:false}]},true);
                    const source = forkTrace({...row,note_questions:{2:"Exact <literal> question?"}},true);
                    const nullable = forkTrace({...row,note_responses:{2:{
                        applies_to_current_practice:"no", use_checklist:"yes", how:null}}},true);
                    return [rejected,executed,source,nullable];
                }""")
                case.assertNotIn("Hidden candidate", rendered[0])
                case.assertIn("No validated response recorded", rendered[0])
                case.assertIn("Missing response", rendered[0])
                case.assertIn("0 receipts", rendered[0])
                case.assertIn("Note 2", rendered[1])
                case.assertNotIn("noteQuestion", rendered[1])
                case.assertIn("Exact &lt;literal&gt; question?", rendered[2])
                case.assertNotIn("<literal>", rendered[2])
                case.assertNotIn("Visible candidate", rendered[2])
                case.assertIn("No validated response recorded", rendered[2])
                case.assertIn("Unspecified (null)", rendered[3])
                case.assertNotIn("No validated response recorded", rendered[3])
                case.assertIn("Applicable", rendered[1])
                case.assertIn("1 receipt", rendered[1])
                case.assertIn("Read failed", rendered[1])
                case.assertFalse(case.ctx.forks.waiting)
                page.keyboard.press("Escape")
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
            browser.close()
    finally:
        case.doCleanups()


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
    expect(page.locator("#noteResponses")).to_be_checked(checked=policy.tickets.note_responses)
    expect(page.locator("#noteResponses")).to_be_hidden()
    expect(page.locator("#requiredTool")).to_be_hidden()
    manual = "😀" * (policy.tickets.title_chars + 1)
    page.locator('#change [name="title"]').fill(manual)
    page.locator('#change [type="submit"]').click()
    expect(page.locator("#editorError")).to_contain_text(str(policy.tickets.title_chars))
    expect(page.locator('#change [name="title"]')).to_have_value(manual)
    page.locator('#change [name="title"]').fill("Options test")
    page.locator("#advancedTicket summary").click()
    page.locator('#change [name="task"]').fill("Independent task")
    page.locator('#change [name="tool_access"]').select_option("read")
    expect(page.locator('#requiredTool option[value="exec"]')).to_have_count(0)
    page.locator('#change [name="before_done"]').fill("not_a_real_operation")
    page.locator('#change [type="submit"]').click()
    page.locator("#submit").click()
    expect(page.locator("#banner")).to_be_visible()
    expect(page.locator("#banner")).to_contain_text("not_a_real_operation")
    expect(page.locator("#message")).to_have_value("Goal")
    page.locator("#ticketOptions").click()
    page.locator('#change [name="before_done"]').fill("")
    page.locator("#requiredTool").select_option("session_recall")
    page.locator('#change [type="submit"]').click()
    page.locator("#submit").click()
    expect(page.locator("#title")).to_have_text("Options test")
    expect(page.locator("#messages")).to_contain_text("Independent task")
    page.locator("#info").click()
    expect(page.locator("#editorTitle")).to_have_text("Ticket details")
    expect(page.locator('#editor [data-action="pauseTicket"]')).to_be_visible()
    expect(page.locator("#editor")).to_contain_text("Read tools and context")
    expect(page.locator("#editor")).to_contain_text("session_recall")
    page.keyboard.press("Escape")
    page.locator("#pause").click()
    page.locator('#change [name="reason"]').fill("Review input")
    page.locator('#change [type="submit"]').click()
    expect(page.locator("#pause")).to_have_text("Resume")
    page.locator("#info").click()
    expect(page.locator("#editorTitle")).to_have_text("Ticket details")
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
    page.locator('#change [name="before_done"]').fill("publish\nsession_recall")
    page.locator('#change [type="submit"]').click()
    expect(page.locator("#draftOptions")).to_contain_text("Draft title")
    page.reload()
    expect(page.locator("#title")).to_have_text("New ticket")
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
    expect(page.locator('#change [name="before_done"]')).to_have_value("publish\nsession_recall")
    page.locator("#resetOptions").click()
    page.locator('#change [type="submit"]').click()
    expect(page.locator("#draftOptions")).to_be_hidden()
    fallback = page.evaluate("()=>modelChoice(null)")
    page.locator("#model").select_option(fallback)
    page.locator("#message").fill("")
    page.locator("#new").click()
    page.locator("#message").fill("Public responses")
    page.locator("#ticketOptions").click()
    expect(page.locator('#change [name="tool_access"]')).to_have_value("")
    expect(page.locator('#change [name="before_done"]')).to_have_value("")
    page.locator("#advancedTicket summary").click()
    page.locator("#noteResponses").check()
    page.locator('#change [type="submit"]').click()
    page.locator("#submit").click()
    expect(page.locator("#title")).to_have_text("Public responses")
    ticket = case.invoke("ticket-get", id=page.url.split("#")[-1])
    case.assertTrue(ticket["options"]["note_responses"])
    def replies():
        for text in ("Delivered", "Compared", "Forked"):
            indices = re.findall(r"\[Candidate Note (\d+)\]", case.systems[-1])
            case.assertTrue(indices)
            value = dict(applies_to_current_practice="no", use_checklist="no", how=None)
            yield json.dumps(dict(reply=text, note_responses={i: value for i in indices}))

    case.steps = replies()
    with ThreadPoolExecutor() as worker:
        run = worker.submit(case.ctx.runtime._run_demand, "ticket-run", {"id": ticket["pm"]}).result()
    case.assertTrue(run["ok"])
    page.locator("#sync").click()
    expect(page.locator(".reply .prose")).to_contain_text("Delivered")
    page.locator('[data-view="activity"]').click()
    page.locator("#activityList [data-round]").first.click()
    expect(page.locator("details").filter(has=page.locator(".noteContract")).last).to_contain_text("Hive requires Note responses")
    expect(page.locator(".checklistEvidence")).to_contain_text("Validated response")
    expect(page.locator(".checklistEvidence")).to_contain_text("No Checklist receipt recorded")
    page.locator("#trace [data-compare]").first.click()
    expect(page.locator("#compareSource")).to_contain_text("JSON Schema")
    page.locator("#compareProfile").select_option("alternate")
    expect(page.locator("#profileNotice")).to_contain_text("Provider charges")
    page.locator("#sampleOnce").click()
    expect(page.locator("#compareResults")).to_contain_text("Compared")
    expect(page.locator("#compareResults")).to_contain_text("Validated response")
    page.locator("#forkMode").click()
    page.locator("#forkNew").click()
    expect(page.locator("#forkResults")).to_contain_text("Forked")
    expect(page.locator("#forkResults")).to_contain_text("alternate")
    page.locator("#compareProfile").select_option("pc")
    page.locator("#forkStudy").select_option("rebuild")
    page.locator("#forkResponses").check()
    page.locator("#forkAuto").uncheck()
    page.locator("#forkCount").fill("1")

    def paired():
        yield dict(here=[dict(name="checklist", arguments=dict(action="open", index=1))])
        yield next(replies())
        yield "Restored control"

    case.steps = paired()
    page.locator("#forkNew").click()
    expect(page.locator("#forkMore")).to_be_visible()
    with page.expect_download() as saved:
        page.locator("#forkExport").click()
    trace = json.loads(saved.value.path().read_text("utf8"))
    case.assertFalse(trace["branches"][0]["edit"]["note_responses"])
    case.assertFalse(trace["branches"][0]["rows"][0]["note_responses_enabled"])
    case.assertTrue(trace["branches"][1]["rows"][0]["note_responses_enabled"])
    page.keyboard.press("Escape")
    page.locator("#trace [data-compare]").first.click()
    page.locator("#forkMode").click()
    page.locator("#forkPanel > details > summary").click()
    page.locator("#forkImport").set_input_files(saved.value.path())
    expect(page.locator("#forkSaved option")).to_have_count(1)
    count = len(case.requests)
    with page.expect_request(lambda r: r.method == "POST" and "restore_open" in (r.post_data or "")) as restoration:
        page.locator("#forkRestore").click()
    case.assertIs(json.loads(restoration.value.post_data)["input"]["note_responses"], False)
    expect(page.locator("#forkStatus")).to_contain_text("Checklist read verified")
    case.assertEqual(count, len(case.requests))
    page.locator("#forkMore").click()
    expect(page.locator("#forkResults")).to_contain_text("Restored control")
    with page.expect_download() as exported:
        page.locator("#forkExport").click()
    branch = json.loads(exported.value.path().read_text("utf8"))["branches"][0]
    case.assertFalse(branch["edit"]["note_responses"])
    case.assertTrue(branch["rows"][0]["restored"])
    case.assertTrue(all(row["note_responses_enabled"] is False for row in branch["rows"]))
    case.assertEqual(branch["rows"][-1]["state"], "returned")
    case.assertTrue(case.invoke("ticket-get", id=ticket["id"])["options"]["note_responses"])
    page.keyboard.press("Escape")


if __name__ == "__main__":
    unittest.main()
