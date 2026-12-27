"""Exercise the owner library against the staged console with an isolated ticket."""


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

    target = ("methods", "install")
    launch.click()
    expect(root.locator(".lib-list button").first).to_be_visible()
    root.locator(".lib-list button").first.click()
    expect(root.locator(".lib-plan")).to_be_visible()
    if page.viewport_size["width"] <= policy.console.mobile_px:
        expect(root.locator(".lib-browse")).to_be_hidden()
        root.locator('[data-op="back"]').click()
        expect(root.locator(".lib-browse")).to_be_visible()
    from unittest.mock import patch
    markdown = "# Review\nRead the draft. Check the conclusion. <script>fail()</script>"
    root.locator("input[type=file]").set_input_files(dict(
        name="SKILL.md", mimeType="text/markdown", buffer=markdown.encode()))
    expect(root.locator('[name="markdown"]')).to_have_value(markdown)
    expect(root.locator(".lib-browse")).to_be_hidden()
    async def measure(ctx, payload):
        return dict(ok=True, exact=False, capacity=8192, input_tokens=100)

    async def propose(ctx, payload):
        case.assertTrue(payload["local_only"])
        case.assertTrue(payload["messages"][0]["content"].endswith(markdown))
        reply = dict(path=["Writing"], overview="A draft.", steps=["Read the draft.", "Check the conclusion."],
                     prerequisites=["Access to the draft."], tools=["exec"])
        return dict(ok=True, content=json.dumps(reply), finish="stop", wire=dict(request="{}", response="{}"))

    routes = case.ctx.api._routes
    with patch.dict(routes["llm.chat"], fn=propose, is_async=True), patch.dict(
            routes["llm.input_size"], fn=measure, is_async=True):
        root.locator('[data-op="adapt"]').click()
        expect(root.locator(".lib-status")).to_contain_text("Draft only")
    expect(root.locator('pre')).to_have_text(markdown)
    expect(root.locator('[name="source"]')).to_have_value("SKILL.md")
    expect(root.locator('[name="instruction"]')).to_have_value("Check the conclusion.")
    expect(root.locator(".lib-editor")).to_contain_text("Access to the draft.")
    expect(root.locator('script')).to_have_count(0)
    page.once("dialog", lambda d: d.accept())
    root.locator('[data-reload]').click()
    expect(root.locator(".lib-list button").first).to_be_visible()
    row = dict(path=["Fixture", "Draft review"], overview="A draft.", step="Read the draft.",
               tree=[dict(id="review", parent="", receive=[""], step="Check the conclusion.")],
               tools=["exec"], provenance=dict(source="fixture", license="Example license"))
    record = record or dict(row=row)
    row = record["row"]
    root.locator("input[type=file]").set_input_files(dict(
        name="method.json", mimeType="application/json", buffer=json.dumps(record).encode()))
    expect(root.locator('[name="root"]')).to_have_value(row["step"])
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
    root.locator('[type="search"]').fill(row["path"][-1])
    root.locator(".lib-list button").filter(has_text=row["overview"]).first.click()
    expect(root.locator(".lib-plan li")).to_have_count(2)
    expect(root.locator(".lib-plan li").last).to_contain_text("Uses step 1")
    expect(root.locator('[name="root"]')).to_have_count(0)
    root.locator('[data-op="edit"]').click()
    expect(root.locator('[name="license"]')).to_have_value(row["provenance"]["license"])
    expect(root.locator('fieldset [name="receive"]').first).to_be_checked()
    expect(root.locator('fieldset [name="receive"]').first).to_have_attribute("type", "checkbox")
    root.locator('[data-op="add"]').click()
    root.locator('[name="instruction"]').last.fill("Read the review.")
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
