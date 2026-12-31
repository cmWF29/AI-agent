"""Opt-in browser acceptance against an explicitly selected Hive console."""
import asyncio
from base64 import b64decode, b64encode
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import posixpath
import re
import tempfile
from urllib.parse import quote, unquote, urlsplit
from uuid import UUID, uuid4
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile
import zlib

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


def turns(case):
    return [case, *case.get("followups", [])]


def receipt(run, row):
    """Bind the console acknowledgement to this submission and any preceding request."""
    fields = [run["batch_id"], run["base_url"], run["project"], run["profile"], row["sha256"],
              row["request_id"], row["submitted_at"], row["ticket_id"], row["acknowledged_at"]]
    if "budget_cny" in run:
        fields.append(dict(budget_cny=run["budget_cny"]))
    if "previous" in row:
        fields.append(row["previous"])
    return digest(json.dumps(fields))


def literals(items):
    return isinstance(items, list) and items and all(isinstance(s, str) and s.strip() for s in items)


def file_bytes(file):
    return file["text"].encode() if "text" in file else b64decode(file["base64"], validate=True)


def contains_fragments(file, fragments):
    if not fragments:
        return True
    try:
        text = file_bytes(file).decode("utf-8")
    except UnicodeDecodeError:
        return False
    return all(fragment in text for fragment in fragments)


def pptx_slides(raw):
    """Count linked slides in the downloaded Open XML package without extracting it."""
    types = "{http://schemas.openxmlformats.org/package/2006/content-types}"
    rels = "{http://schemas.openxmlformats.org/package/2006/relationships}"
    mime = "application/vnd.openxmlformats-officedocument.presentationml."
    with ZipFile(BytesIO(raw)) as package:
        if len(package.namelist()) != len(set(package.namelist())):
            raise ValueError("Duplicate package part")

        def xml(path, tag):
            root = ElementTree.fromstring(package.read(path))
            if root.tag != tag:
                raise ValueError("Unexpected document element")
            return root

        manifest = xml("[Content_Types].xml", types + "Types")
        parts = {r.get("PartName"): r.get("ContentType") for r in manifest.findall(types + "Override")}
        presentation = ElementTree.fromstring(package.read("ppt/presentation.xml"))
        p = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
        office = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
        if presentation.tag == "{http://purl.oclc.org/ooxml/presentationml/main}presentation":
            p = "{http://purl.oclc.org/ooxml/presentationml/main}"
            office = "http://purl.oclc.org/ooxml/officeDocument/relationships"
        roots = xml("_rels/.rels", rels + "Relationships")
        if (presentation.tag != p + "presentation" or parts.get("/ppt/presentation.xml") != mime + "presentation.main+xml"
                or not any(r.get("Type") == office + "/officeDocument" and r.get("TargetMode") != "External"
                           and r.get("Target", "").lstrip("/") == "ppt/presentation.xml" for r in roots)):
            raise ValueError("Missing presentation")
        ids = presentation.findall(p + "sldIdLst/" + p + "sldId")
        if not ids:
            return 0
        if len({int(slide.attrib["id"]) for slide in ids}) != len(ids):
            raise ValueError("Duplicate slide ID")
        links = xml("ppt/_rels/presentation.xml.rels", rels + "Relationships")
        targets = {r.attrib["Id"]: r.attrib["Target"] for r in links
                   if r.get("Type") == office + "/slide" and r.get("TargetMode") != "External"}
        seen = set()
        for slide in ids:
            target = targets[slide.attrib["{" + office + "}id"]]
            path = posixpath.normpath(posixpath.join("/ppt", target))
            if path in seen or parts.get(path) != mime + "slide+xml":
                raise ValueError("Invalid slide reference")
            seen.add(path)
            if xml(path.lstrip("/"), p + "sld").find(p + "cSld/" + p + "spTree") is None:
                raise ValueError("Missing slide contents")
        return len(ids)


def check_pptx(file, criteria):
    result = dict(revision=file["revision"], delivery=file["delivery"])
    try:
        count = pptx_slides(file_bytes(file))
    except (BadZipFile, ElementTree.ParseError, ValueError, LookupError, RuntimeError, OSError, EOFError, zlib.error):
        return dict(result, matched=False, error="invalid_pptx")
    matched = count > 0 and count == criteria.get("slides", count) and count >= criteria.get("min_slides", count)
    return dict(result, slides=count, matched=matched)


def capture_digest(row):
    """Bind every downloaded revision and visible reply to one acknowledged request."""
    partials, files = row.get("partials"), row.get("files")
    if (row.get("phase") != "Ready" or not literals([row.get("receipt"), row.get("observed_at")])
            or not isinstance(row.get("reply"), str) or not isinstance(files, list)
            or not isinstance(partials, list) or not all(isinstance(text, str) for text in partials)):
        raise ValueError("Incomplete Conversation capture.")
    seen = set()
    metadata = []
    for file in files:
        if (not isinstance(file, dict) or not literals([file.get(k) for k in ("path", "name", "revision", "sha256")])
                or not re.fullmatch("[0-9a-f]{64}", file["revision"]) or not isinstance(file.get("preview"), str)
                or type(file.get("delivery")) is not int or not 1 <= file["delivery"] <= len(partials) + 1
                or (file["delivery"], file["path"]) in seen or type(file.get("size")) is not int
                or ("text" in file) == ("base64" in file) or not isinstance(file.get("text", file.get("base64")), str)):
            raise ValueError("Invalid file or delivery in Conversation capture.")
        seen.add((file["delivery"], file["path"]))
        raw = file_bytes(file)
        if sha256(raw).hexdigest() != file["sha256"] or len(raw) != file["size"]:
            raise ValueError("Saved attachment bytes do not match the recorded download.")
        metadata.append({k: v for k, v in file.items() if k not in ("text", "base64")})
    return digest(json.dumps([row["receipt"], row["observed_at"], row["reply"], partials, metadata], sort_keys=True))


def verify_capture(row):
    if row.get("capture_sha256") != capture_digest(row):
        raise ValueError("Conversation capture differs from the saved return for this request.")


def validate(case):
    if not isinstance(case, dict) or not isinstance(case.get("followups", []), list):
        raise ValueError("Expected a case with optional followups.")
    for index, turn in enumerate(turns(case)):
        fields = {"prompt", "sha256", "answers", "expect"}
        if not index:
            fields.update(("marker", "followups"))
        if (not isinstance(turn, dict) or turn.keys() - fields or not literals([turn.get("prompt")])
                or "\r" in turn["prompt"] or digest(turn["prompt"]) != turn.get("sha256")
                or "answers" in turn and (not isinstance(turn["answers"], list) or not turn["answers"])):
            raise ValueError(f"Invalid request {index + 1}. Check fields, LF prompt, UTF-8 sha256 and optional answers.")
        expect = turn.get("expect", {})
        if (not isinstance(expect, dict) or expect.keys() - {"reply_contains", "files"}
                or "reply_contains" in expect and not literals(expect["reply_contains"])
                or "files" in expect and (not isinstance(expect["files"], list) or not expect["files"])):
            raise ValueError("Expected nonempty lists of literal reply fragments or attachment checks.")
        for item in expect.get("files", []):
            if (not isinstance(item, dict) or item.keys() - {"path", "contains", "sha256", "pptx"}
                    or not literals([item.get("path")]) or "\\" in item["path"] or ":" in item["path"]
                    or any(p in ("", ".", "..") for p in item["path"].split("/"))
                    or "contains" in item and not literals(item["contains"])
                    or "sha256" in item and (not isinstance(item["sha256"], str)
                                             or not re.fullmatch("[a-f0-9]{64}", item["sha256"]))):
                raise ValueError("Expected a relative attachment path and optional literal fragments or byte digest.")
            pptx = item.get("pptx", {})
            if (not isinstance(pptx, dict) or pptx.keys() - {"slides", "min_slides"} or len(pptx) > 1
                    or any(type(value) is not int or value <= 0 for value in pptx.values())):
                raise ValueError("Expected pptx with an optional positive integer slides or min_slides.")
    if "marker" in case and (not literals([case["marker"]]) or case["marker"] not in case["prompt"]):
        raise ValueError("Supply a marker from the original prompt.")


def check_saved(run, row, identity, previous, ids, requests):
    if (not isinstance(row, dict) or any(row.get(k) != identity.get(k) for k in ("sha256", "answers", "marker", "expect"))
            or row.get("status") not in ("pending", "submitting", "submitted", "returned", "stopped")
            or row["status"] != "returned" and row.keys() & {"reply", "partials", "files", "capture_sha256"}):
        raise ValueError("Request differs from the saved run.")
    fields = ("request_id", "submitted_at", "ticket_id", "acknowledged_at", "receipt")
    if row["status"] == "submitting":
        raise ValueError("An unconfirmed submission will not be resubmitted.")
    if row["status"] == "pending":
        if any(field in row for field in fields) or "previous" in row:
            raise ValueError("A submission record cannot be submitted again.")
        return
    if (not all(isinstance(row.get(k), str) and row[k].strip() for k in fields)
            or row["receipt"] != receipt(run, row)):
        raise ValueError("Request has no matching acknowledgement in this run.")
    tid = ticket_id(row["ticket_id"])
    if previous:
        if (previous["status"] != "returned" or previous["ticket_id"] != tid
                or previous["receipt"] != row.get("previous")):
            raise ValueError("The follow-up has no matching preceding return.")
    elif tid in ids or "previous" in row:
        raise ValueError("The same ticket cannot supply two cases.")
    if row["request_id"] in requests:
        raise ValueError("A submission cannot supply two requests.")
    if row["status"] == "returned":
        verify_capture(row)
    ids.add(tid)
    requests.add(row["request_id"])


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
    if getattr(args, "budget_cny", None) is not None:
        run["budget_cny"] = args.budget_cny
    previous = None
    if args.results.exists():
        previous = json.loads(args.results.read_text(encoding="utf-8"))
        if (not isinstance(previous, dict) or previous.get("budget_cny") != run.get("budget_cny")
                or any(previous.get(k) != v for k, v in run.items())
                or not isinstance(previous.get("cases"), list) or len(previous["cases"]) != len(cases)):
            raise ValueError("The saved run has a different destination, budget or case count.")
        batch_id = previous.get("batch_id")
        if not isinstance(batch_id, str) or str(UUID(batch_id)) != batch_id:
            raise ValueError("The saved run needs its original batch ID.")
        run["batch_id"] = batch_id
    else:
        run["batch_id"] = str(uuid4())
    run["cases"] = []
    ids, requests = set(), set()
    for case in cases:
        validate(case)
    for index, case in enumerate(cases):
        if "marker" in case and any(case["marker"] in t["prompt"] for n, other in enumerate(cases)
                                    if n != index for t in turns(other)):
            raise ValueError("A private marker also occurs in a different case's prompt.")
        expected = [{k: v for k, v in turn.items() if k not in ("prompt", "followups")} for turn in turns(case)]
        if previous:
            row = previous["cases"][index]
            if not isinstance(row, dict) or not isinstance(row.get("followups", []), list):
                raise ValueError("Malformed saved case.")
            prior = None
            for saved, identity in zip(turns(row), expected, strict=True):
                check_saved(run, saved, identity, prior, ids, requests)
                prior = saved
        else:
            row, *rest = [dict(identity, status="pending") for identity in expected]
            if rest:
                row["followups"] = rest
        run["cases"].append(row)
    return cases, run


def save(path, run):
    """Publish a complete snapshot even if another case is still waiting."""
    stream = tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False, encoding="utf-8")
    temp = Path(stream.name)
    try:
        with stream:
            if isinstance(run, str):
                stream.write(run)
            else:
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


async def conversation(page, run, ticket, prefix):
    await page.locator('#status[data-phase]:not([data-phase=""])').wait_for(state="attached")
    if (unquote(urlsplit(page.url).fragment) != ticket
            or await page.locator("#project").input_value() != run["project"]):
        raise ValueError("The displayed ticket or project differs from this batch.")
    messages = await page.locator("#messages > .bubble").all_text_contents()
    if [digest(text) for text in messages] != [r["sha256"] for r in prefix]:
        raise ValueError("Conversation differs from the ordered requests.")


async def submit(page, run, row, prompt, persist, prefix):
    """Observe the UI request before forwarding it. Never edit or retry its payload."""
    previous = prefix[-1] if prefix else None
    if previous:
        await conversation(page, run, previous["ticket_id"], prefix)
        if await page.locator("#status").get_attribute("data-phase") != "Ready":
            raise ValueError("The preceding request is no longer ready for a follow-up.")
    if await page.locator("#project").input_value() != run["project"]:
        raise ValueError("The selected project is unavailable.")
    await page.locator("#model").select_option(run["profile"])
    meta = dict(llm_profile=run["profile"])
    if not previous and "budget_cny" in run:
        meta["limits"] = dict(cny=run["budget_cny"])
        await page.locator("#ticketOptions").click()
        await page.locator("#change details summary").first.click()
        await page.locator('#change [name="cny"]').fill(str(run["budget_cny"]))
        await page.locator('#change [type="submit"]').click()
        await page.locator("#editor").wait_for(state="hidden")
    await page.locator("#message").fill(prompt)
    if await page.locator("#message").input_value() != prompt:
        raise ValueError("The composer changed the submitted text.")

    async def verify(route):
        body = route.request.post_data_json
        if body.get("id") not in ("ticket-create", "ticket-message"):
            return await route.continue_()
        data = body.get("input", {})
        key = data.get("request_id")
        if previous:
            valid = body["id"] == "ticket-message" and data == dict(
                id=previous["ticket_id"], text=prompt, llm_profile=run["profile"], interrupt=False, request_id=key)
        else:
            valid = (body["id"] == "ticket-create" and data.get("goal") == prompt
                     and data.get("project") == run["project"] and data.get("meta") == meta
                     and ("limits" not in meta or type(data["meta"]["limits"]["cny"]) in (int, float))
                     and not data.keys() - {"goal", "project", "title", "meta", "request_id"})
        if (row["status"] != "pending" or not valid or not literals([key])
                or any(t.get("request_id") == key for case in run["cases"] for t in turns(case))):
            return await route.abort()
        row.update(status="submitting", submitted_at=now(), request_id=key)
        if previous:
            row["previous"] = previous["receipt"]
        persist()
        await route.continue_()

    await page.route("**/rpc/demand_engine/run", verify)
    try:
        await page.locator("#submit").click()
        if previous:
            await page.locator("#messages > .bubble").nth(len(prefix)).wait_for(state="attached")
            await conversation(page, run, previous["ticket_id"], [*prefix, row])
        else:
            await page.wait_for_url(re.compile(r"#T-[0-9]+-[0-9]+$"))
        if row["status"] != "submitting":
            raise ValueError("The browser did not confirm the validated submission.")
        row.update(ticket_id=ticket_id(unquote(urlsplit(page.url).fragment)), status="submitted", acknowledged_at=now())
        row["receipt"] = receipt(run, row)
        persist()
        print(row["ticket_id"], "request", len(prefix) + 1, "submitted", flush=True)
    finally:
        await page.unroute("**/rpc/demand_engine/run", verify)


async def download(page, button):
    async with page.expect_download() as event:
        await button.click()
    file = await event.value
    return file.suggested_filename, (await file.path()).read_bytes()


async def attachment(page, actions, ticket):
    """Observe the exact revision requested by the console. Never use its path on the local machine."""
    preview = actions.locator(".file")
    path = await preview.get_attribute("data-path")
    url = page.url

    def operation(request, *ids):
        return (request.url.endswith("/rpc/demand_engine/run") and request.method == "POST"
                and request.post_data_json.get("id") in ids)

    # The console writes a loading state on click and the outcome after reading or decoding.
    position = page.locator("#filePosition")
    outcome = await position.evaluate_handle("""element => {
        const state = {};
        const observer = new MutationObserver(() => {
            if (state.started) {
                state.outcome = element.textContent;
                observer.disconnect();
            }
            state.started = true;
        });
        observer.observe(element, {childList: true});
        return state;
    }""")
    async with page.expect_request(lambda r: operation(r, "ticket-file", "ticket-download")) as opened:
        await preview.click()
    await page.wait_for_function("state => 'outcome' in state", arg=outcome)
    preview_status = await outcome.evaluate("state => state.outcome")
    await outcome.dispose()
    viewed = (await opened.value).post_data_json["input"]
    if await page.locator("#filename").text_content() != path:
        raise ValueError("Attachment preview opened a different file.")
    await page.go_back()
    await page.wait_for_url(url)
    await page.locator("#preview").wait_for(state="hidden")

    async with page.expect_request(lambda r: operation(r, "ticket-download")) as event:
        name, raw = await download(page, actions.locator(".saveFile"))
    source = (await event.value).post_data_json["input"]
    if (source.get("id") != ticket or source.get("path") != path or not source.get("revision")
            or any(viewed.get(k) != source[k] for k in ("id", "path", "revision"))):
        raise ValueError("The download is missing its original ticket, path or revision.")
    result = dict(path=path, name=name, preview=preview_status, revision=source["revision"],
                  size=len(raw), sha256=sha256(raw).hexdigest())
    try:
        result["text"] = raw.decode("utf-8")
    except UnicodeDecodeError:
        result["base64"] = b64encode(raw).decode("ascii")
    return result


async def collect(page, run, row, prefix):
    """Wait for a root, then collect only deliveries following this request's bubble."""
    await conversation(page, run, row["ticket_id"], prefix)
    stopped = ('#status:is([data-phase="Ready"],[data-phase="Closed"],'
               '[data-phase="Paused"],[data-phase="Needs attention"]), #banner:visible, #login')
    await page.locator(stopped).first.wait_for(state="attached", timeout=0)
    if await page.locator("#banner:visible, #login").count():
        raise ValueError("Console interrupted while waiting. Resume this run to check the ticket.")
    await conversation(page, run, row["ticket_id"], prefix)
    phase = await page.locator("#status").get_attribute("data-phase")
    row.update(phase=phase, observed_at=now())
    row.pop("pause_reason", None)
    if phase != "Ready":
        row["status"] = "stopped"
        if phase == "Paused":
            row["pause_reason"] = await page.locator("#pauseReason").inner_text()
        return
    replies = page.locator("#messages > .bubble").last.locator("xpath=following-sibling::article[@data-message]")
    count = await replies.count()
    if not count:
        raise ValueError("Expected one root reply for this request in Conversation.")
    partials, files = [], []
    for index in range(count):
        reply = replies.nth(index)
        partial = bool(await reply.locator(":scope > small").count())
        if partial == (index == count - 1):
            raise ValueError("The final delivery must be the root reply.")
        _, raw = await download(page, reply.locator(".saveReply"))
        if partial:
            partials.append(raw.decode("utf-8"))
        for actions in await reply.locator(".attachments .fileActions").all():
            files.append(dict(await attachment(page, actions, row["ticket_id"]), delivery=index + 1))
    await conversation(page, run, row["ticket_id"], prefix)
    captured = dict(reply=raw.decode("utf-8"), partials=partials, files=files)
    row.update(captured, capture_sha256=capture_digest({**row, **captured}), status="returned")


async def execute(args, cases, run):
    from playwright.async_api import Error, async_playwright

    def persist():
        save(args.results, run)

    persist()
    async with async_playwright() as client:
        browser = await client.chromium.launch(headless=True)
        try:
            start = "new/" + quote(run["project"], safe="")

            async def run_case(index, case, record):
                rows = turns(record)
                if rows[-1]["status"] == "returned":
                    return
                context = await browser.new_context(ignore_https_errors=args.allow_self_signed)
                context.set_default_timeout(policy.acceptance.benchmark_ui_ms)
                stage = "open console"
                row = next(t for t in rows if t["status"] != "returned")
                try:
                    page = await context.new_page()
                    await open_console(page, run["base_url"], record.get("ticket_id", start))
                    for n, (turn, row) in enumerate(zip(turns(case), rows, strict=True)):
                        if row["status"] == "returned":
                            continue
                        row.pop("error", None)
                        if row["status"] == "pending":
                            stage = "submit request"
                            await submit(page, run, row, turn["prompt"], persist, rows[:n])
                        stage = "collect reply"
                        await collect(page, run, row, rows[:n + 1])
                        persist()
                        if row["status"] != "returned":
                            break
                except (ValueError, Error, OSError) as exc:
                    reason = str(exc) if isinstance(exc, ValueError) else type(exc).__name__
                    if row["status"] == "submitting":
                        reason += " Submission unconfirmed. Do not resubmit."
                    row["error"] = f"{stage} failed. {reason}"
                finally:
                    persist()
                    print("Case", index, record.get("ticket_id", "unconfirmed"), row["status"], row.get("error", ""), flush=True)
                    await context.close()

            await asyncio.gather(*(run_case(i, case, row)
                                   for i, (case, row) in enumerate(zip(cases, run["cases"], strict=True), 1)))
        finally:
            await browser.close()


def compare(row, foreign, marker=None):
    """Compare declared evidence from a verified download and the visible conversation."""
    if row["status"] != "returned":
        return dict(status="incomplete")
    verify_capture(row)
    expect = row.get("expect", {})
    missing = [s for s in expect.get("reply_contains", []) if s not in row["reply"]]
    files = row["files"]
    checks = []
    for item in expect.get("files", []):
        path = item["path"]
        matches = [f for f in files if f["path"] == path and f["name"] == path.split("/")[-1]]
        check = dict(path=path, filename_matched=bool(matches))
        if "pptx" in item:
            check["pptx"] = [check_pptx(file, item["pptx"]) for file in matches]
            matches = [file for file, result in zip(matches, check["pptx"], strict=True) if result["matched"]]
        check["matched"] = any(contains_fragments(f, item.get("contains"))
                               and ("sha256" not in item or f["sha256"] == item["sha256"]) for f in matches)
        checks.append(check)
    sources = {"root": row["reply"].encode()}
    for i, text in enumerate(row["partials"], 1):
        sources[f"partial {i}"] = text.encode()
    for i, f in enumerate(files, 1):
        sources[f"file {i} path"] = f["path"].encode()
        sources[f"file {i} bytes"] = file_bytes(f)
    own = [key for key, raw in sources.items() if marker and marker.encode() in raw]
    hits = [dict(marker=m, source=key) for m in foreign for key, raw in sources.items() if m.encode() in raw]
    mismatch = missing or hits or any(not f["matched"] for f in checks)
    status = "mismatch" if mismatch else "matched" if expect else "unchecked"
    return dict(status=status, missing_reply=missing, files=checks, marker=marker, marker_locations=own,
                foreign_markers_checked=foreign, foreign_markers=hits)


def report(args, cases, run):
    markers = {c["marker"] for c in cases if "marker" in c}
    lines = ["# Hive delivery review", "", "Human review required for task correctness.",
             "Only visible replies and downloaded bytes were checked. Internal isolation and execution overlap are unverified."]
    statuses = []
    for i, (case, record) in enumerate(zip(cases, run["cases"], strict=True), 1):
        lines.extend(["", f"## Case {i} · {record.get('ticket_id', 'unconfirmed')}"])
        for n, (turn, row) in enumerate(zip(turns(case), turns(record), strict=True), 1):
            marker = case.get("marker")
            result = row["observations"] = compare(row, sorted(markers - {marker}), marker)
            statuses.append(result["status"])
            lines.extend(["", f"### Request {n} · {row['status']} · {result['status']}", ""])
            fields = dict(prompt=turn["prompt"], **{k: row[k] for k in (
                "phase", "pause_reason", "error", "submitted_at", "observed_at", "partials", "reply", "answers", "expect") if k in row})
            fields["observations"] = result
            for name, value in fields.items():
                text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
                lines.extend([f"    {name}", *("        " + s for s in text.splitlines()), ""])
            for file in row.get("files", []):
                lines.extend(["    " + json.dumps({k: v for k, v in file.items() if k != "base64"}, ensure_ascii=False), ""])
    code = 1 if "incomplete" in statuses else 3 if "mismatch" in statuses else 0
    run["summary"] = dict(requests=len(statuses), incomplete=statuses.count("incomplete"),
                          mismatches=statuses.count("mismatch"), human_review="required", exit_code=code)
    save(args.results, run)
    path = Path(str(args.results) + ".md")
    save(path, "\n".join(lines))
    print("Delivery observations", run["summary"], "Review", path)
    return code


def main(args):
    try:
        with plat.lock_file(str(args.results) + ".lock", timeout=0):
            path = Path(str(args.results) + ".md")
            if path.resolve() == args.benchmark.resolve() or (path.exists() and not args.results.exists()):
                raise ValueError("Choose a private unused results and report path.")
            cases, run = prepare(args)
            if any(turns(row)[-1]["status"] != "returned" for row in run["cases"]):
                asyncio.run(execute(args, cases, run))
            return report(args, cases, run)
    except plat.LockError as exc:
        print("Cannot lock benchmark results.", exc.code)
    except (OSError, ValueError, ImportError) as exc:
        print("Benchmark interrupted.", exc)
    except KeyboardInterrupt:
        print("Interrupted. Reuse this result file to resume acknowledged tickets.")
    except Exception as exc:
        print("Benchmark interrupted.", type(exc).__name__, "Check the console, credentials and browser installation.")
    return 1
