"""Opt-in browser acceptance against an explicitly selected Hive console."""
import asyncio
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import tempfile
from urllib.parse import quote, unquote, urlsplit
from uuid import UUID, uuid4

from ai_new.modules.agent_common import plat
from hive_policy import policy


def now():
    return datetime.now(timezone.utc).isoformat()


def digest(text):
    return sha256(text.encode("utf-8")).hexdigest()


def ticket_id(value):
    if not isinstance(value, str) or not re.fullmatch(r"T-[0-9]+-[0-9]+", value):
        raise ValueError("Expected a complete Hive ticket ID.")
    return value


def receipt(run, row):
    """Bind the console acknowledgement to this exact submission in the private results file."""
    return digest(json.dumps([run["batch_id"], run["base_url"], run["project"], run["profile"], row["sha256"],
                              row["request_id"], row["submitted_at"], row["ticket_id"], row["acknowledged_at"]]))


def prepare(args):
    """Check the entire batch and its destination before any browser operation."""
    url = urlsplit(args.base_url)
    if (url.scheme not in ("http", "https") or not url.hostname or url.username is not None
            or url.path not in ("", "/") or url.query or url.fragment or url.port == 0):
        raise ValueError("Supply the console origin without credentials, path, query or fragment.")
    if not all(value.strip() for value in (args.project, args.profile)):
        raise ValueError("Select a project and profile.")
    cases = json.loads(args.benchmark.read_text(encoding="utf-8-sig"))
    if not isinstance(cases, list) or not cases:
        raise ValueError("Expected a nonempty JSON array of cases.")
    run = dict(base_url=args.base_url.rstrip("/"), project=args.project, profile=args.profile)
    previous = None
    if args.results.exists():
        previous = json.loads(args.results.read_text(encoding="utf-8"))
        if (not isinstance(previous, dict) or any(previous.get(k) != v for k, v in run.items())
                or not isinstance(previous.get("cases"), list) or len(previous["cases"]) != len(cases)):
            raise ValueError("The saved run has a different destination or case count.")
        batch_id = previous.get("batch_id")
        if not isinstance(batch_id, str) or str(UUID(batch_id)) != batch_id:
            raise ValueError("The saved run needs its original batch ID.")
        run["batch_id"] = batch_id
    else:
        run["batch_id"] = str(uuid4())
    run["cases"] = []
    ids, requests = set(), set()
    for index, case in enumerate(cases):
        if (not isinstance(case, dict) or case.keys() != {"prompt", "sha256", "answers"}
                or not isinstance(case.get("prompt"), str) or not case["prompt"].strip()
                or "\r" in case["prompt"] or digest(case["prompt"]) != case.get("sha256")
                or not isinstance(case.get("answers"), list) or not case["answers"]):
            raise ValueError(f"Case {index + 1} accepts only an unchanged LF prompt, its UTF-8 sha256 and an answers array.")
        identity = dict(sha256=case["sha256"], answers=case["answers"])
        row = previous["cases"][index] if previous else dict(identity, status="pending")
        if (not isinstance(row, dict) or any(row.get(k) != v for k, v in identity.items())
                or row.get("status") not in ("pending", "submitting", "submitted", "returned", "stopped")
                or row["status"] == "returned" and not isinstance(row.get("reply"), str)):
            raise ValueError(f"Case {index + 1} differs from the saved run.")
        fields = ("request_id", "submitted_at", "ticket_id", "acknowledged_at", "receipt")
        if row["status"] == "submitting":
            raise ValueError(f"Case {index + 1} has an unconfirmed submission. It will not be resubmitted.")
        if row["status"] == "pending":
            if any(field in row for field in fields):
                raise ValueError(f"Case {index + 1} has a submission record and cannot be submitted again.")
        else:
            if (not all(isinstance(row.get(k), str) and row[k].strip() for k in fields)
                    or row["receipt"] != receipt(run, row)):
                raise ValueError(f"Case {index + 1} has no matching acknowledgement in this run.")
            tid = ticket_id(row["ticket_id"])
            if tid in ids or row["request_id"] in requests:
                raise ValueError("The same ticket or submission cannot supply two cases.")
            ids.add(tid)
            requests.add(row["request_id"])
        run["cases"].append(row)
    return cases, run


def save(path, run):
    """Publish a complete snapshot even if another case is still waiting."""
    stream = tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False, encoding="utf-8")
    temp = Path(stream.name)
    try:
        with stream:
            json.dump(run, stream, ensure_ascii=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


async def open_console(page, origin, route):
    await page.goto(origin + "/#" + route)
    if urlsplit(page.url)[:2] != urlsplit(origin)[:2]:
        raise ValueError("The console redirected to another origin.")
    if await page.locator("#login").count():
        username, password = os.getenv("HIVE_BENCHMARK_USER"), os.getenv("HIVE_BENCHMARK_PASSWORD")
        if not username or not password:
            raise ValueError("Set HIVE_BENCHMARK_USER and HIVE_BENCHMARK_PASSWORD for this console.")
        await page.locator('#login [name="username"]').fill(username)
        await page.locator('#login [name="password"]').fill(password)
        await page.locator('#login [type="submit"]').click()
        await page.locator("#login #banner:visible, #project").first.wait_for(state="attached")
        if await page.locator("#login").count():
            raise ValueError("The console rejected sign-in. Check the benchmark credentials.")
    await page.locator("body:not(.booting) #project").wait_for(state="attached")


async def submit(page, run, row, prompt, persist):
    """Observe the UI request before forwarding it. Never edit or retry its payload."""
    if await page.locator("#project").input_value() != run["project"]:
        raise ValueError("The selected project is unavailable.")
    await page.locator("#model").select_option(run["profile"])
    settings = json.loads(await page.locator("html").get_attribute("data-settings"))
    await page.locator("#message").fill(prompt)
    if await page.locator("#message").input_value() != prompt:
        raise ValueError("The composer changed the submitted text.")

    async def verify(route):
        body = route.request.post_data_json
        if body.get("id") != "ticket-create":
            return await route.continue_()
        data = body.get("input", {})
        meta = data.get("meta", {})
        if (row["status"] != "pending" or data.get("goal") != prompt or data.get("project") != run["project"]
                or data.keys() - {"goal", "project", "title", "meta", "request_id"}
                or meta != dict(llm_profile=run["profile"], note_responses=settings["note_responses"])
                or not isinstance(data.get("request_id"), str) or not data["request_id"].strip()):
            return await route.abort()
        row.update(status="submitting", submitted_at=now(), request_id=data["request_id"])
        persist()
        await route.continue_()

    await page.route("**/rpc/demand_engine/run", verify)
    try:
        await page.locator("#submit").click()
        await page.wait_for_url(re.compile(r"#T-[0-9]+-[0-9]+$"))
        if row["status"] != "submitting":
            raise ValueError("The browser did not confirm the validated submission.")
        row.update(ticket_id=ticket_id(unquote(urlsplit(page.url).fragment)), status="submitted", acknowledged_at=now())
        row["receipt"] = receipt(run, row)
        persist()
        print(row["ticket_id"], "submitted", flush=True)
    finally:
        await page.unroute("**/rpc/demand_engine/run", verify)


async def collect(page, run, row):
    """Wait on Conversation only. Child deliveries do not complete the root."""
    await page.locator('#status[data-phase]:not([data-phase=""])').wait_for(state="attached")
    if (unquote(urlsplit(page.url).fragment) != row["ticket_id"]
            or await page.locator("#project").input_value() != run["project"]):
        raise ValueError("The displayed ticket or project differs from this batch.")
    stopped = ('#status:is([data-phase="Ready"],[data-phase="Closed"],'
               '[data-phase="Paused"],[data-phase="Needs attention"]), #banner:visible, #login')
    await page.locator(stopped).first.wait_for(state="attached", timeout=0)
    if await page.locator("#banner:visible, #login").count():
        raise ValueError("Console interrupted while waiting. Resume this run to check the ticket.")
    messages = await page.locator("#messages .bubble").all_text_contents()
    if len(messages) != 1 or digest(messages[0]) != row["sha256"]:
        raise ValueError("Conversation does not show exactly the original request.")
    phase = await page.locator("#status").get_attribute("data-phase")
    row.update(phase=phase, observed_at=now())
    if phase != "Ready":
        row["status"] = "stopped"
        return
    reply = page.locator("#messages .reply:not(:has(> small)) .saveReply")
    if await reply.count() != 1:
        raise ValueError("Expected exactly one root reply in Conversation.")
    async with page.expect_download() as download:
        await reply.click()
    path = await (await download.value).path()
    row.update(reply=path.read_bytes().decode("utf-8"), status="returned")


async def execute(args, cases, run):
    from playwright.async_api import Error, async_playwright

    def persist():
        save(args.results, run)

    persist()
    async with async_playwright() as client:
        browser = await client.chromium.launch(headless=True)
        try:
            start = "new/" + quote(run["project"], safe="")

            async def run_case(index, case, row):
                if row["status"] == "returned":
                    return
                context = await browser.new_context(ignore_https_errors=args.allow_self_signed)
                context.set_default_timeout(policy.acceptance.benchmark_ui_ms)
                stage = "open console"
                try:
                    page = await context.new_page()
                    row.pop("error", None)
                    await open_console(page, run["base_url"], row.get("ticket_id", start))
                    if "ticket_id" not in row:
                        stage = "submit case"
                        await submit(page, run, row, case["prompt"], persist)
                    stage = "collect reply"
                    await collect(page, run, row)
                except (ValueError, Error) as exc:
                    reason = str(exc) if isinstance(exc, ValueError) else type(exc).__name__
                    if row["status"] == "submitting":
                        reason += " Submission unconfirmed. Do not resubmit."
                    row["error"] = f"{stage} failed. {reason}"
                finally:
                    persist()
                    print("Case", index, row.get("ticket_id", "unconfirmed"), row["status"], row.get("error", ""), flush=True)
                    await context.close()

            await asyncio.gather(*(run_case(i, case, row)
                                   for i, (case, row) in enumerate(zip(cases, run["cases"], strict=True), 1)))
        finally:
            await browser.close()
    return int(any(row["status"] != "returned" for row in run["cases"]))


def main(args):
    try:
        with plat.lock_file(str(args.results) + ".lock", timeout=0):
            cases, run = prepare(args)
            if all(row["status"] == "returned" for row in run["cases"]):
                print("This batch already returned. See", args.results)
                return 0
            return asyncio.run(execute(args, cases, run))
    except plat.LockError as exc:
        print("Cannot lock benchmark results.", exc.code)
    except (OSError, ValueError, ImportError) as exc:
        print("Benchmark interrupted.", exc)
    except KeyboardInterrupt:
        print("Interrupted. Reuse this result file to resume acknowledged tickets.")
    except Exception as exc:
        print("Benchmark interrupted.", type(exc).__name__, "Check the console, credentials and browser installation.")
    return 1
