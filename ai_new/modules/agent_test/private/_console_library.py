"""Exercise the owner library against the staged console with an isolated ticket."""


def browser_library(page, case, record=None):
    import json
    import re
    from playwright.sync_api import expect

    page.locator("#open-library").click()
    root = page.locator("#catalog")
    expect(root.locator(".lib-list button").first).to_be_visible()
    from unittest.mock import patch
    markdown = "# Review\nRead the draft. Check the conclusion. <script>fail()</script>"
    root.locator("input[type=file]").set_input_files(dict(
        name="SKILL.md", mimeType="text/markdown", buffer=markdown.encode()))
    expect(root.locator('[name="markdown"]')).to_have_value(markdown)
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
    expect(root.locator(".lib-status")).to_contain_text("Saved.")
    root.locator('[type="search"]').fill(row["path"][-1])
    root.locator(".lib-list button").filter(has_text=row["overview"]).first.click()
    expect(root.locator('[name="license"]')).to_have_value(row["provenance"]["license"])
    expect(root.locator('fieldset [name="receive"]').first).to_have_value('[""]')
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
    root.locator("[data-close]").click()
    expect(root).to_have_count(0)
