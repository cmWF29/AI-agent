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
    import yaml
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
                     "One click must select Prompts while Skills is pending. Check read and write "
                     "guards in library.js. Rerun py -3.13 -B test_start.py --only web-panel --browser.")
    fragment = root.locator('[name="fragment"]')
    source = case.directory / "agent/todos/prompts.yaml"
    initial = yaml.safe_load(source.read_text(encoding="utf8"))["system"]["base"]["always"]
    expect(fragment).to_have_value(initial)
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
    expect(fragment).to_have_value(initial)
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
    expect(root.locator('[data-op="resource0"]')).to_be_visible()
    if page.viewport_size["width"] <= policy.console.mobile_px:
        expect(root.locator(".lib-browse")).to_be_hidden()
        root.locator('[data-op="back"]').click()
        expect(root.locator(".lib-browse")).to_be_visible()
    markdown = "---\r\nname: draft-review\r\ndescription: Review a draft.\r\n---\r\nRead <script>fail()</script>.\r\n"
    with page.expect_file_chooser() as chooser:
        root.locator('[data-op="import"]').click()
    chooser.value.set_files(dict(name="SKILL.md", mimeType="text/markdown", buffer=markdown.encode()))
    field = root.locator('[name="markdown"]')
    expect(field).to_have_value(markdown.replace("\r\n", "\n"))
    target = ("methods", "install")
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

    def review(expected):
        root.locator('[type="search"]').fill("draft-review")
        root.locator(".lib-list button").filter(has_text="Review a draft.").first.click()
        root.locator('[data-op="resource0"]').click()
        expect(root.locator("[data-source]")).to_contain_text(expected)
        expect(root.locator("[data-source] script")).to_have_count(0)
        with page.expect_download() as download:
            root.locator('[data-op="download"]').click()
        case.assertEqual(download.value.path().read_bytes(), expected.encode())

    review(markdown)
    root.locator('[data-op="edit"]').click()
    field.fill("Invalid draft")
    page.once("dialog", lambda dialog: dialog.accept())
    root.locator('[data-op="save"]').click()
    expect(root.locator(".lib-status")).to_contain_text("front matter")
    revised = markdown.replace("\r\n", "\n") + "Revised."
    field.fill(revised)
    page.once("dialog", lambda dialog: dialog.accept())
    root.locator('[data-op="save"]').click()
    expect(root.locator(".lib-status")).to_contain_text("Saved.")
    review(revised)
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
    expect(root.locator('[name="fragment"]')).to_have_value(initial)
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
    root.locator('[name="markdown"]').fill("Discard on Forward")
    page.once("dialog", lambda dialog: dialog.dismiss())
    page.go_forward()
    expect(page).to_have_url(project_url)
    expect(root.locator('[name="markdown"]')).to_have_value("Discard on Forward")
    page.once("dialog", lambda dialog: dialog.accept())
    page.go_forward()
    expect(root).to_have_count(0)
    expect(page).to_have_url(ticket_url)
    expect(page.locator(".reply")).to_be_visible()
    if not launch.is_visible():
        page.locator("#open").click()
