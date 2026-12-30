"""Exercise the owner library against the staged console with an isolated ticket."""


def browser_commands(browser, case, viewport):
    import hashlib
    import secrets
    from unittest.mock import patch
    from playwright.sync_api import expect
    from hive_policy import policy

    username, password, salt = (secrets.token_hex() for _ in range(3))
    password_hash = hashlib.sha256(f"{salt}:{password}".encode()).hexdigest()
    with patch.dict(case.ctx.cfg["server"]["auth"], enabled=True, username=username, salt=salt,
                    password_hash=password_hash):
        page = browser.new_page(viewport=viewport)
        page.set_default_timeout(policy.acceptance.browser_ms)
        page.goto(f"http://127.0.0.1:{case.ctx.http.server_address[1]}/login.html#project/demo")
        page.locator('#login [name="username"]').fill(username)
        page.locator('#login [name="password"]').fill(password)
        page.locator('#login [type="submit"]').click()
        expect(page.locator("#scopeFilter")).to_be_visible()
        if not page.locator("#open-library").is_visible():
            page.locator("#open").click()
        page.locator("#open-library").click()
        root = page.locator("#catalog")
        root.locator('[data-tab="tools"]').click()
        root.locator('[data-op="new-command"]').click()
        root.locator('[name="command"]').fill("fixture_args")
        root.locator('[name="description"]').fill("Test argument settings")
        required = root.locator('[name="requires_args"]')
        outputs = root.locator('[name="files"]')
        expect(required).not_to_be_checked()
        outputs.check()
        required.check()
        for active in (True, False):
            prefix = root.locator('[name="argv"]')
            expect(prefix).to_have_value("")
            prefix.fill('["fixture_private_prefix"]')
            page.once("dialog", lambda dialog: dialog.accept())
            root.locator('[data-op="register"]').click()
            expect(root.locator(".lib-status")).to_contain_text("Saved.")
            root.locator('[type="search"]').fill("fixture_args")
            root.locator(".lib-list button").filter(has_text="fixture_args").click()
            details = root.locator(".lib-editor")
            expect(details).to_contain_text("Additional arguments (argv) are required" if active else "may omit argv")
            expect(details).not_to_contain_text("fixture_private_prefix")
            if active:
                root.locator('[data-op="replace"]').click()
                expect(required).to_be_checked()
                expect(outputs).to_be_checked()
                required.uncheck()
        page.once("dialog", lambda dialog: dialog.accept())
        root.locator('[data-op="unregister"]').click()
        expect(root.locator(".lib-status")).to_contain_text("Saved.")
        expect(root.locator(".lib-list")).not_to_contain_text("fixture_args")
        page.close()


def browser_library(page, case, record=None):
    import json
    import re
    from playwright.sync_api import expect
    from hive_policy import policy

    # Hold a real request until the next action has taken effect in the dialog.
    held = []
    def delay(route):
        body = json.loads(route.request.post_data or "{}")
        payload = body.get("input", {})
        if body.get("id") == "library-control" and (payload["section"], payload.get("change", {}).get("action")) == target:
            held.append(route)
            return
        route.continue_()

    def release(failed=False):
        route, = held
        held.clear()
        with page.expect_request_finished(lambda request: request == route.request):
            if failed:
                route.fulfill(status=503, body="error: Superseded request failed")
            else:
                route.fulfill(response=route.fetch())

    rpc = "**/rpc/demand_engine/run"
    page.route(rpc, delay)
    target = ("methods", None)
    launch = page.locator("#open-library")
    ticket_url = page.url
    launch.click()
    root = page.locator("#catalog")
    root.locator('[data-tab="prompts"]').click()
    case.assertEqual(root.locator('[aria-pressed="true"]').get_attribute("data-tab"), "prompts",
                     "One click must select Prompts while Skills & Notes is pending. Check read and write "
                     "guards in library.js. Rerun py -3.13 -B test_start.py --only web-panel --browser.")
    fragment = root.locator('[name="fragment"]')
    expect(fragment).to_have_value(re.compile(r"\[Hive system contract\]"))
    fragment.fill("Unsaved draft")
    release()
    page.once("dialog", lambda dialog: dialog.dismiss())
    page.go_back()
    expect(page, "Cancelled Back must keep the Library draft and ticket URL. Check popstate in workspace.js "
           "and rerun py -3.13 -B test_start.py --only web-panel --browser.").to_have_url(ticket_url)
    expect(fragment).to_have_value("Unsaved draft")
    page.once("dialog", lambda dialog: dialog.dismiss())
    with page.expect_event("dialog") as warning:
        page.evaluate("() => location.reload()")
    case.assertEqual(warning.value.type, "beforeunload")
    expect(fragment).to_have_value("Unsaved draft")
    page.once("dialog", lambda dialog: dialog.dismiss())
    root.locator('[data-tab="tools"]').click()
    expect(fragment).to_have_value("Unsaved draft")
    expect(root.locator(".lib-status")).to_be_empty()
    page.once("dialog", lambda dialog: dialog.accept())
    root.locator('[data-tab="methods"]').click()
    root.locator('[data-tab="prompts"]').click()
    expect(fragment).to_have_value(re.compile(r"\[Hive system contract\]"))
    release(failed=True)
    expect(root.locator(".lib-status")).to_be_empty()
    root.locator('[data-tab="methods"]').click()
    root.locator("[data-close]").click()
    expect(root).to_have_count(0)
    release()

    target = None
    launch.click()
    expect(root.locator(".lib-list button").first).to_be_visible()
    root.locator('[data-tab="knowledge"]').click()
    body = "Printed source\n<example>&"
    root.locator('input[type="file"]').set_input_files(dict(
        name="example.md", mimeType="text/markdown", buffer=body.encode()))
    page.once("dialog", lambda d: d.accept())
    with page.expect_request(lambda req: req.headers.get("x-hive-transfer") == "knowledge") as upload:
        root.locator('[data-op="upload"]').click()
    payload = json.loads(upload.value.post_data)
    case.assertEqual((payload["id"], payload["input"]["section"], payload["input"]["change"]["action"]),
                     ("library-control", "knowledge", "save"))
    expect(root.locator(".lib-status")).to_contain_text("Saved.")
    root.locator('[data-op="open-0"]').click()
    expect(root.locator(".lib-result")).to_contain_text(body)
    expect(root.locator(".lib-result example")).to_have_count(0)
    page.once("dialog", lambda d: d.accept())
    root.locator('[data-op="remove-0"]').click()
    expect(root.locator(".lib-status")).to_contain_text("Saved.")
    expect(root.locator(".lib-editor")).to_contain_text("No documents")
    root.locator('[data-tab="methods"]').click()
    root.locator(".lib-list button").first.click()
    expect(root.locator(".lib-plan")).to_be_visible()
    if page.viewport_size["width"] <= policy.console.mobile_px:
        expect(root.locator(".lib-browse")).to_be_hidden()
        root.locator('[data-op="back"]').click()
        expect(root.locator(".lib-browse")).to_be_visible()
    from unittest.mock import patch
    markdown = "# Review\r\nRead the draft. Check the conclusion. <script>fail()</script>\r\n"
    root.locator("input[type=file]").set_input_files(dict(
        name="SKILL.md", mimeType="text/markdown", buffer=markdown.encode()))
    expect(root.locator('[name="markdown"]')).to_have_value(markdown.replace("\r\n", "\n"))
    expect(root.locator(".lib-browse")).to_be_hidden()
    async def propose(ctx, payload):
        wire = json.loads(payload["body"])
        case.assertEqual(set(wire["format"]["properties"]), {"path", "overview", "focus", "steps", "prerequisites"})
        case.assertTrue(wire["messages"][0]["content"].endswith(markdown))
        reply = dict(path=["Fixture", "Preview review"], overview="A draft.", focus=["Draft", "Conclusion"],
                     steps=["Read the draft.", "Check the conclusion."],
                     prerequisites=["Access to the draft."])
        event = dict(done=True, done_reason="stop", message=dict(content=json.dumps(reply)))
        return dict(ok=True, status=200, items=[event], raw=json.dumps(event))

    with patch.dict(case.ctx.api._routes["net.request_stream"], fn=propose, is_async=True):
        root.locator('[data-op="adapt"]').click()
        expect(root.locator(".lib-status")).to_contain_text("Draft only")
    expect(root.locator('pre')).to_have_text(markdown)
    expect(root.locator('[name="source"]')).to_have_value("SKILL.md")
    expect(root.locator('[name="instruction"]')).to_have_value("Check the conclusion.")
    expect(root.locator(".lib-editor")).to_contain_text("Access to the draft.")
    expect(root.locator('script')).to_have_count(0)
    focus = root.locator('[name="focus"]')
    expect(focus.first).to_have_value("Draft")
    expect(focus.last).to_have_value("Conclusion")
    focus.last.fill("Closing claim")
    page.once("dialog", lambda d: d.accept())
    root.locator('[data-op="save"]').click()
    expect(root.locator(".lib-status")).to_contain_text("Saved.")
    root.locator('[type="search"]').fill("Preview review")
    root.locator(".lib-list button").first.click()
    expect(root.locator(".lib-plan li strong")).to_have_text(["Draft", "Closing claim"])
    root.locator('[data-op="view-source"]').click()
    expect(root.locator(".lib-source pre")).to_have_text(markdown)
    expect(root.locator(".lib-source script")).to_have_count(0)
    with page.expect_download() as original:
        root.locator('[data-op="download-source"]').click()
    case.assertEqual(original.value.path().read_bytes(), markdown.encode(),
                     "Check Markdown decoding and source storage. The original must retain CRLF and trailing lines.")
    with patch.dict(case.ctx.api._routes["net.request_stream"], fn=propose, is_async=True):
        root.locator('[data-op="readapt"]').click()
        root.locator('[data-op="adapt"]').click()
        expect(root.locator(".lib-status")).to_contain_text("Draft only")
    expect(root.locator('[data-op="save"]')).to_have_text("Save Checklist")
    page.once("dialog", lambda d: d.accept())
    root.locator('[data-op="back"]').click()
    expect(root.locator(".lib-plan li strong")).to_have_text(["Draft", "Closing claim"])
    root.locator('[data-op="edit"]').click()
    expect(focus.last).to_have_value("Closing claim")
    with page.expect_download() as exported:
        root.locator('[data-op="export"]').click()
    saved = json.loads(exported.value.path().read_bytes())["row"]
    case.assertEqual(saved["markdown"], markdown)
    case.assertNotIn("source_sha256", saved)
    page.once("dialog", lambda d: d.accept())
    root.locator('[data-op="remove"]').click()
    expect(root.locator(".lib-status")).to_contain_text("Saved.")
    expect(root.locator(".lib-list button").first).to_be_visible()

    def batch(entries, op):
        root.locator('.lib-browse input[type=file]').set_input_files(dict(
            name="reviewed.json", mimeType="application/json", buffer=json.dumps(entries).encode()))
        expect(root.locator(".lib-editor script")).to_have_count(0)
        submit = root.locator(f'[data-op="{op}"]')
        expect(submit).to_be_visible()
        page.once("dialog", lambda dialog: dialog.dismiss())
        submit.click()
        expect(submit).to_be_visible()
        page.once("dialog", lambda dialog: dialog.accept())
        submit.click()
        expect(root.locator(".lib-status")).to_contain_text("Saved.")
        expect(root.locator(".lib-status")).to_contain_text("updated")

    attached = dict(saved, path=["Fixture", "Source attachment"], provenance={"source": "fixture/example.md"})
    attached.pop("markdown")
    extra = dict(provenance=dict(source="fixture/secondary.md", license="Second license"),
                 markdown="# Second original\r\n<script>fail()</script>\r\n")
    saved["additional_sources"] = [extra]
    batch([saved, attached], "install_batch")
    replacement = "\ufeff# New revision\r\n<x>plain text</x>\n"
    batch([dict(markdown=replacement, provenance=attached["provenance"])], "attach_sources")
    for item in (saved, attached):
        root.locator('[type="search"]').fill(item["path"][-1])
        root.locator(".lib-list button").first.click()
        originals = [item, *item.get("additional_sources", [])]
        sources = root.locator(".lib-source")
        expect(sources).to_have_count(len(originals))
        for index, original in reversed(list(enumerate(originals))):
            source = sources.nth(index)
            source.locator('[data-op="view-source"]').click()
            expected = original.get("markdown", replacement)
            expect(source.locator("pre")).to_have_text(expected)
            expect(source.locator("script")).to_have_count(0)
            if index:
                source.get_by_text("Source and license", exact=True).click()
                expect(source).to_contain_text(original["provenance"]["license"])
            with page.expect_download() as downloaded:
                source.locator('[data-op="download-source"]').click()
            case.assertEqual(downloaded.value.path().read_bytes(), expected.encode(),
                             "Check Library source selection and UTF-8 export for each original.")
        root.locator('[data-op="edit"]').click()
        if item is saved:
            root.locator('[name="replacement"]').set_input_files(dict(
                name="new.md", mimeType="text/markdown", buffer=replacement.encode()))
            page.once("dialog", lambda dialog: dialog.accept())
            root.locator('[data-op="save"]').click()
            expect(root.locator(".lib-status")).to_contain_text("Saved.")
            root.locator('[type="search"]').fill(saved["path"][-1])
            root.locator(".lib-list button").first.click()
            root.locator('[data-op="edit"]').click()
            with page.expect_download() as updated:
                root.locator('[data-op="export"]').click()
            exported_row = json.loads(updated.value.path().read_bytes())["row"]
            case.assertEqual(exported_row["markdown"], replacement)
            case.assertEqual(exported_row["additional_sources"], [extra],
                             "Replacing the primary must keep the other original and its provenance in exports.")
        page.once("dialog", lambda dialog: dialog.accept())
        root.locator('[data-op="remove"]').click()
        expect(root.locator(".lib-status")).to_contain_text("Saved.")
        expect(root.locator(".lib-list")).not_to_contain_text(item["path"][-1])
    root.locator(".lib-browse input[type=file]").set_input_files(dict(
        name="exported.json", mimeType="application/json", buffer=json.dumps(exported_row).encode()))
    expect(root.locator('[name="share-source"]')).not_to_be_checked()
    expect(root.locator(".lib-editor")).to_contain_text(extra["provenance"]["source"])
    expect(root.locator(".lib-editor script")).to_have_count(0)
    page.once("dialog", lambda dialog: dialog.accept())
    root.locator('[data-op="save"]').click()
    expect(root.locator(".lib-status")).to_contain_text("Saved.")
    root.locator('[type="search"]').fill(saved["path"][-1])
    root.locator(".lib-list button").first.click()
    expect(root.locator(".lib-source")).to_have_count(2)
    root.locator('[data-op="edit"]').click()
    page.once("dialog", lambda dialog: dialog.accept())
    root.locator('[data-op="remove"]').click()
    expect(root.locator(".lib-status")).to_contain_text("Saved.")
    target = ("methods", "install")
    row = dict(path=["Fixture", "Draft review"], overview="A draft.", step="Read the draft.",
               focus='Review <gaps> and "examples"',
               tree=[dict(id="review", parent="", receive=[""], focus="Conclusion", step="Check the conclusion.")],
               provenance=dict(source="fixture", license="Example license"))
    record = record or dict(row=row)
    row = record["row"]
    for malformed in (dict(focus=["list"]), dict(tree=[dict(row["tree"][0], focus="two\nlines")])):
        root.locator("input[type=file]").set_input_files(dict(
            name="bad.json", mimeType="application/json", buffer=json.dumps(dict(row, **malformed)).encode()))
        expect(root.locator(".lib-status")).to_contain_text("Choose a structured Checklist")
        expect(focus).to_have_count(0)
    root.locator("input[type=file]").set_input_files(dict(
        name="method.json", mimeType="application/json", buffer=json.dumps(record).encode()))
    expect(root.locator('[name="root"]')).to_have_value(row["step"])
    expect(focus.first).to_have_value(row.get("focus", ""))
    expect(focus.last).to_have_value(row["tree"][0].get("focus", ""))
    expect(root.locator("fieldset")).to_have_count(len(row["tree"]))
    page.once("dialog", lambda dialog: dialog.accept())
    root.locator('[data-op="save"]').click()
    expect(root.locator("[data-tab]:enabled, [data-reload]:enabled, [data-close]:enabled")).to_have_count(0)
    page.keyboard.press("Escape")
    page.go_back()
    expect(page).to_have_url(ticket_url)
    expect(root).to_be_visible()
    release()
    page.unroute(rpc, delay)
    expect(root.locator(".lib-status")).to_contain_text("Saved.")
    def review():
        root.locator('[type="search"]').fill(row["path"][-1])
        root.locator(".lib-list button").filter(has_text=row["overview"]).first.click()

    def save_note(first, second):
        focus.first.fill(first)
        focus.last.fill(second)
        page.once("dialog", lambda dialog: dialog.accept())
        root.locator('[data-op="save"]').click()
        expect(root.locator(".lib-status")).to_contain_text("Saved.")
        review()

    review()
    headings = root.locator(".lib-plan li strong")
    expect(headings).to_have_text([r["focus"] for r in (row, *row["tree"]) if r.get("focus")])
    root.locator('[data-op="edit"]').click()
    revised = "Requested changes " + "detail" * 500
    note = "Check dates too."
    save_note(note, revised)
    expect(root.locator(".lib-editor")).to_contain_text(note)
    expect(root.locator(".lib-editor")).to_contain_text(revised)
    root.locator('[data-op="edit"]').click()
    expect(focus.first).to_have_value(note)
    expect(focus.last).to_have_value(revised)
    focus.first.fill("Discarded root")
    focus.last.fill("Discarded child")
    with page.expect_download() as download:
        root.locator('[data-op="export"]').click()
    expected = dict(row, focus=note, tree=[dict(row["tree"][0], focus=revised)])
    case.assertEqual(json.loads(download.value.path().read_bytes())["row"], expected)
    page.once("dialog", lambda dialog: dialog.dismiss())
    root.locator('[data-op="back"]').click()
    expect(focus.first).to_have_value("Discarded root")
    expect(focus.last).to_have_value("Discarded child")
    page.once("dialog", lambda dialog: dialog.accept())
    root.locator('[data-op="back"]').click()
    expect(root.locator(".lib-editor")).to_contain_text(note)
    expect(root.locator(".lib-editor")).to_contain_text(revised)
    root.locator('[data-op="edit"]').click()
    focus.last.fill("")
    page.once("dialog", lambda dialog: dialog.accept())
    root.locator('[data-op="save"]').click()
    expect(root.locator(".lib-status")).to_contain_text("Step 2")
    expect(focus.first).to_have_value(note)
    save_note(note, "Final claim")
    expect(headings).to_have_text([note, "Final claim"])
    expect(root.locator(".lib-plan li")).to_have_count(2)
    expect(root.locator(".lib-plan li").last).to_contain_text("Uses step 1")
    expect(root.locator('[name="root"]')).to_have_count(0)
    expect(root.locator(".tool-links")).to_have_text("No tools share this path.")

    def edit_labels():
        root.locator('[data-tab="tools"]').click()
        root.locator(".lib-list button span").filter(has_text=re.compile("^exec$")).click()
        root.get_by_text("Manage recall labels", exact=True).click()
        return root.locator('[name="labels"]')

    def save_labels(text):
        root.locator('[name="labels"]').fill(text)
        page.once("dialog", lambda dialog: dialog.accept())
        root.locator('[data-op="labels"]').click()
        expect(root.locator(".lib-status")).to_contain_text("Saved.")
        root.locator('[data-tab="methods"]').click()
        root.locator('[type="search"]').fill(row["path"][-1])
        root.locator(".lib-list button").filter(has_text=row["overview"]).first.click()

    previous = edit_labels().input_value()
    shared = " / ".join(row["path"])
    literal = r"Fixture / A \/ \/ B"
    edited = "\n".join([previous, shared, literal])
    save_labels(edited)
    expect(root.locator(".tool-links")).to_have_text("exec")
    root.locator('[data-op="edit"]').click()
    expect(root.locator(".tool-links input")).to_have_count(0)
    path = root.locator('[name="path"]')
    path.fill(shared + " / Additional")
    expect(root.locator(".tool-links")).to_have_text("No tools share this path.")
    path.fill(literal)
    expect(root.locator(".tool-links")).to_have_text("exec")
    page.once("dialog", lambda dialog: dialog.accept())
    expect(edit_labels()).to_have_value(edited)
    save_labels(previous)
    expect(root.locator(".tool-links")).to_have_text("No tools share this path.")
    root.locator('[data-op="edit"]').click()
    expect(root.locator('[name="license"]')).to_have_value(row["provenance"]["license"])
    expect(root.locator('fieldset [name="receive"]').first).to_be_checked()
    expect(root.locator('fieldset [name="receive"]').first).to_have_attribute("type", "checkbox")
    root.locator('[data-op="add"]').click()
    root.locator('[name="instruction"]').last.fill("Read the review.")
    focus.last.fill("Follow-up")
    root.locator('[data-op="earlier"]').click()
    expect(focus.nth(1)).to_have_value("Follow-up")
    expect(root.locator('[name="instruction"]').first).to_have_value("Read the review.")
    root.locator('[data-op="later"]').click()
    expect(focus.last).to_have_value("Follow-up")
    root.locator('[name="parent"]').last.select_option(label="Step 2")
    root.locator('[name="receive"]').last.check()
    root.locator('[data-op="drop"]').first.click()
    expect(root.locator(".lib-status")).to_contain_text("Move its children first")
    root.locator('[name="parent"]').last.select_option(label="Step 1")
    root.locator('[data-op="drop"]').first.click()
    expect(root.locator(".lib-status")).to_contain_text("earlier result")
    expect(root.locator('fieldset')).to_have_count(2)
    root.locator('[data-op="drop"]').last.click()
    case.assertTrue(root.evaluate("""el=>[el,...el.querySelectorAll('.lib-list,.lib-editor')].every(
        item=>item.scrollWidth<=item.clientWidth)"""))
    page.once("dialog", lambda dialog: dialog.accept())
    root.locator('[data-op="remove"]').click()
    expect(root.locator(".lib-status")).to_contain_text("Saved.")
    root.locator('[data-tab="tools"]').click()
    expect(root.locator(".lib-list")).to_contain_text("exec")
    root.locator('[data-tab="indexes"]').click()
    expect(root.locator('[name="query"]')).to_be_visible()
    root.locator('[data-tab="memory"]').click()
    expect(root.locator(".lib-list")).to_contain_text("Practice")
    root.locator('[data-tab="prompts"]').click()
    expect(root.locator('[name="fragment"]')).to_have_value(re.compile(r"\[Hive system contract\]"))
    fragment.fill("Discard on Back")
    page.once("dialog", lambda dialog: dialog.accept())
    page.go_back()
    expect(root).to_have_count(0)
    expect(page.locator("#scopeFilter")).to_be_visible()
    project_url = page.url
    if not launch.is_visible():
        page.locator("#open").click()
    launch.click()
    root.locator('[data-op="create"]').click()
    expect(focus).to_have_value("")
    focus.fill("New method draft")
    root.locator('[name="root"]').fill("Discard on Forward")
    page.once("dialog", lambda dialog: dialog.dismiss())
    page.go_forward()
    expect(page).to_have_url(project_url)
    expect(root.locator('[name="root"]')).to_have_value("Discard on Forward")
    page.once("dialog", lambda dialog: dialog.accept())
    page.go_forward()
    expect(root).to_have_count(0)
    expect(page).to_have_url(ticket_url)
    expect(page.locator(".reply")).to_be_visible()
    if not launch.is_visible():
        page.locator("#open").click()
