"""Generate offline inspection tasks from Hive's declared routes and question bank.

Run python tools/inspection/patrol.py from the repository root. Dispatch one
tasks/*.md from queue.md to a fresh agent. Read its replies/<target>.json and
check the cited evidence. Use --record TARGET only after that review. A gap
remains queued. Rerun without flags to discover additions and retire old tasks.
Keep reviews/ and lifecycle.jsonl across runs. See README.md for --assign,
--check, --close, --reissue, --retire and --reactivate.
Use --scan elements for a full DOM inventory. See PATROL.md for other scopes.
"""
import argparse
import json
import re
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools/demand"))
import code_scope
import demand_questions
import pairing

BANK = "docs/demand-question-bank.yaml"
DESIGN = "docs/design-questions.yaml"
MODULES = Path("ai_new/modules")
DEMANDS = MODULES / "agent_common/demand_engine/data/demands"
ARCH = {"Q.trig.entry", "Q.act.hidden", "Q.dep.external", "Q.dep.boundary", "Q.life.retire"}
API = {"Q.conc.lock", "Q.idem.key", "Q.put.atomic"}


def read(path):
    return path.read_text(encoding="utf-8-sig")


def prompt_bank(root):
    questions = pairing.load_bank(root)
    if not (root / DESIGN).exists():
        return questions
    catalog = yaml.safe_load(read(root / DESIGN))["catalog"]
    translated = []
    for source in questions:
        item = catalog.get(source["id"])
        if item is None:
            if source.get("status", "active") == "active":
                raise ValueError(f"Add the English prompt for {source['id']} to {DESIGN}")
            translated.append(source)
            continue
        translated.append(dict(source, ask=item["ask"], why=item["background"],
                               source_revision=pairing.sha(source)))
    return translated


def write(path, text):
    if path.exists() and read(path) == text:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def lifecycle(out):
    retired, closed = {}, {}
    path = out / "lifecycle.jsonl"
    for line in read(path).splitlines() if path.exists() else []:
        row = json.loads(line)
        name = row["target"]
        if row["action"] == "close":
            closed[name] = row["snapshot"]
        elif row["action"] == "retire":
            retired[name] = row["reason"]
        elif row["action"] == "reactivate":
            retired.pop(name, None)
        else:
            raise ValueError(f"Unknown lifecycle event: {row}")
    return retired, closed


def append_event(out, action, target, **fields):
    out.mkdir(parents=True, exist_ok=True)
    with (out / "lifecycle.jsonl").open("a", encoding="utf-8", newline="\n") as log:
        log.write(json.dumps(dict(action=action, target=target, **fields), ensure_ascii=False) + "\n")


def definitions(out):
    found = {}
    for path in sorted((out / "definitions").glob("*.yaml")):
        rows = yaml.safe_load(read(path))
        if not isinstance(rows, list) or not rows:
            raise ValueError(f"{path}: expected a nonempty list")
        for row in rows:
            name = row.get("id") if isinstance(row, dict) else None
            if not isinstance(name, str) or not re.fullmatch(r"work\.[a-z0-9][a-z0-9_.-]*", name) or name in found:
                raise ValueError(f"{path}: invalid or duplicate id {name}")
            found[name] = row
    return found


def work_questions(row, bank):
    return [q for q in bank if q["id"] in row["questions"] and q.get("status", "active") == "active"]


def assignment(root, row, bank):
    name = row["id"]
    if (set(row) != {"id", "purpose", "scope", "acceptance", "inputs", "questions"}
            or any(not isinstance(row[k], str) or not row[k].strip() for k in ("purpose", "scope", "acceptance"))
            or any(not isinstance(row[k], list) or not row[k] or
                   not all(isinstance(x, str) and x.strip() for x in row[k]) or
                   len(set(row[k])) != len(row[k]) for k in ("inputs", "questions"))):
        raise ValueError(f"{name}: invalid definition")
    questions = work_questions(row, bank)
    if sorted(q["id"] for q in questions) != sorted(row["questions"]):
        raise ValueError(f"{name}: unknown, inactive or duplicate questions")
    files = []
    for rel in row["inputs"]:
        if (":" in rel or "\\" in rel or ".." in Path(rel).parts or Path(rel).as_posix() != rel
                or Path(rel).anchor or not rel.isprintable()):
            raise ValueError(f"{name}: expected a relative repository path: {rel!r}")
        source = (root / rel).resolve()
        if not source.is_relative_to(root) or not source.is_file():
            raise ValueError(f"{name}: expected a repository file: {rel}")
        data = source.read_bytes()
        text = data.decode("utf-8-sig")
        files.append((rel, pairing.sha(text), len(text.splitlines()), len(data)))
    return render_assignment(row, questions, files)


def render_assignment(row, questions, files):
    name = row["id"]
    snapshot = pairing.sha([row, questions, files])
    prefix = "tools/inspection/assignments/" + name
    lines = [f"# Inspect {name}", f"<!-- patrol assignment {snapshot} -->", "",
             "## Assignment", row["purpose"], "", "## Scope", row["scope"], "",
             f"## Read locally before editing ({len(files)} files, {sum(f[2] for f in files)} lines, "
             f"{sum(f[3] for f in files)} bytes)"]
    lines += [f"- {rel} [{digest}] ({count} lines, {size} bytes)" for rel, digest, count, size in files]
    lines += ["", "## Process", "Read this assignment first, then only the listed inputs and necessary dependencies or tests. "
              "Do not read other task answers or broad histories. Protect concurrent edits. "
              f"Run py -3.13 -B tools/inspection/patrol.py --check {name} before editing. Stop on stale inputs.",
              f"Write {prefix}.preflight.json before coding with snapshot {snapshot}, files actually read, "
              "each additional lookup and reason, brief answers by question ID and proposed tests.",
              f"After verification write {prefix}.result.json with the same snapshot, status (success or gap), "
              "further reads and reasons, missing initial context, edits, commands, results, evidence paths and limitations. "
              "Use UTF-8 JSON. Leave closure to the reviewer.", "", "## Acceptance", row["acceptance"],
              "", f"## Questions from {BANK} and {DESIGN}", ""]
    for q in questions:
        lines += [f"### {q['id']}", q["ask"], "Why: " + q.get("why", ""), ""]
    return snapshot, "\n".join(lines)


def stale_reason(original, row, bank, issued):
    # Rebuild the exact issued instructions using the old file metadata, allowing source edits.
    manifest = original.partition("\n## Read locally before editing (")[2].partition("\n\n## Process")[0]
    inputs = [(rel, digest, int(count), int(size)) for rel, digest, count, size in re.findall(
        r"^- (.+) \[([0-9a-f]{16})\] \((\d+) lines, (\d+) bytes\)$", manifest, re.M)]
    expected, body = render_assignment(row, work_questions(row, bank), inputs)
    if expected != issued:
        return "Stale definition, questions or input manifest"
    if original != body:
        return "Stale or modified assignment instructions"


def archive_receipts(folder, name, paths):
    # Even a reissue with the same snapshot must start with fresh receipts.
    previous = [p for p in paths if p.exists()]
    if previous:
        archive = Path(tempfile.mkdtemp(prefix=name + ".", dir=folder))
        for p in previous:
            p.rename(archive / p.name)
        print(f"Previous receipts preserved in {archive}")


def assign(root, out, check=None, close=None, only=None, reissue=None):
    retired, closed = lifecycle(out)
    bank = prompt_bank(root)
    folder = out / "assignments"
    target = reissue if reissue is not None else check or only
    pending = {}
    for name, row in definitions(out).items():
        if "work" in retired or name in retired or (target is not None and name != target):
            continue
        snapshot, body = assignment(root, row, bank)
        path = folder / (name + ".md")
        paths = [folder / (name + suffix) for suffix in (".preflight.json", ".result.json")]
        original = read(path) if path.exists() else None
        issued = issued_snapshot(path, original) if original is not None else None
        if original is not None and not issued:
            raise ValueError(f"Refusing to overwrite {path}")
        if reissue:
            if closed.get(name) == snapshot:
                raise ValueError(f"{name} already closed at {snapshot}")
            archive_receipts(folder, name, paths)
            write(path, body)
            print(f"Reissued {name}: {snapshot}")
            return
        if check:
            if not issued:
                raise ValueError(f"No issued assignment for {name}")
            reason = stale_reason(original, row, bank, issued) if original != body else None
            if reason:
                raise ValueError(f"{reason} for {name}. Current snapshot {snapshot}. Use --reissue {name}.")
            if close is None:
                if original != body:
                    raise ValueError(f"Stale assignment {name}. Current snapshot {snapshot}")
                print(f"{name}: current {snapshot}")
                return
            receipts = [json.loads(read(p)) for p in paths]
            if (close != snapshot or any(not isinstance(r, dict) or r.get("snapshot") != issued for r in receipts)
                    or receipts[1].get("status") != "success"):
                raise ValueError(f"Stale snapshot or incomplete review for {name}")
            append_event(out, "close", name, snapshot=snapshot, issued=issued, receipts=receipts)
            path.unlink()
            return
        if issued and paths[0].exists():
            preflight = json.loads(read(paths[0]))
            if isinstance(preflight, dict) and preflight.get("snapshot") == issued:
                pending[path] = None
                if original != body:
                    reason = stale_reason(original, row, bank, issued)
                    action = f"--reissue {name}" if reason else f"--check {name} before reviewed closure"
                    print(f"{name}: {reason or 'Stale inputs'}. Preserved {issued}. Current snapshot {snapshot}. "
                          f"Use {action}.")
                continue
        if closed.get(name) != snapshot:
            pending[path] = body
    if check or reissue is not None:
        raise ValueError(f"Unknown or retired assignment {target}")
    for path, body in pending.items():
        if body is not None:
            write(path, body)
    for path in folder.glob("work.*.md"):
        if (not only or path.stem == only) and path not in pending and issued_snapshot(path):
            path.unlink()
    print(f"{len(pending)} pending assignments in {folder}")


def issued_snapshot(path, original=None):
    match = re.match(rf"# Inspect {re.escape(path.stem)}\n<!-- patrol assignment ([0-9a-f]{{16}}) -->\n",
                     read(path) if original is None else original)
    return match and match[1]


def family(name):
    return "arch" if name.startswith("arch.") else "api"


def transition(root, out, target, retire, reason):
    if not reason or not reason.strip():
        raise ValueError("Provide a nonempty --reason")
    retired, _ = lifecycle(out)
    work = target == "work" or target.startswith("work.")
    if retire:
        if target in retired:
            raise ValueError(f"{target} already retired: {retired[target]}")
        if target not in ("api", "arch", "work"):
            exists = target in definitions(out) if work else any(inventory(root, target))
            if not exists and re.fullmatch(r"work\.(?:patrol\.(?:business|buttons|ownership|language|dynamic)|quality\.(?:test|gate))\.[0-9a-f]{16}", target):
                exists = any(json.loads(line).get("work") == target
                             for path in (out / "runs").glob("*/*/findings.jsonl")
                             for line in read(path).splitlines())
            if not exists:
                raise ValueError(f"Unknown target {target}")
    elif target not in retired:
        raise ValueError(f"{target} is not retired")
    append_event(out, "retire" if retire else "reactivate", target, reason=reason.strip())
    if work:
        assign(root, out, only=None if target == "work" else target)
    else:
        run(root, out)


def demand_index(root, bank, gate, only):
    index = defaultdict(list)
    for path in sorted((root / DEMANDS).glob("*.yaml")):
        rec = gate.load_record(path)
        routes = gate.routes(rec.get("do"))
        if not routes or (only and only not in routes and not only.startswith("arch.")):
            continue
        if rec.get("missing_inherit"):
            raise ValueError(f"{path}: restore missing parents {rec['missing_inherit']}")
        result = {} if only and only.startswith("arch.") else gate.evaluate_demand(rec, bank)
        result["parents"] = [item["id"] for item in rec.get("inherited", [])]
        digest = pairing.sha(rec)
        for route in routes:
            index[route].append((path.stem, digest, result))
    return index


def inventory(root, only):
    seen = set()
    for init in sorted((root / MODULES).glob("*/*/__init__.py")):
        folder = init.parent
        contract = folder / "data/api.yaml"
        routes = yaml.safe_load(read(contract))["routes"] if contract.exists() else {}
        for name in ["arch." + folder.name, *sorted(routes)]:
            if not re.fullmatch(r"[\w.-]+", name) or name.casefold() in seen:
                raise ValueError(f"Invalid or duplicate target {name} in {folder}")
            seen.add(name.casefold())
            if not only or only == name:
                yield name, folder, routes


def observe(root, name, folder, routes, demands, bank, gate):
    files = {p.relative_to(root).as_posix(): pairing.sha(read(p))
             for p in sorted(folder.rglob("*.py")) if "data" not in p.relative_to(folder).parts}
    rel = folder.relative_to(root).as_posix()
    lines = [f"- Module: {rel}/__init__.py"]
    ids = set(ARCH)
    for did, _, result in demands:
        details = (f" ({len(result['answered'])} structurally answered, {len(result['na'])} N/A, "
                   f"{len(result['need'])} applicable)" if name in routes else "")
        lines.append(f"- {DEMANDS.as_posix()}/{did}.yaml{details}")
    for parent in sorted({p for _, _, result in demands for p in result["parents"]}):
        lines.append(f"- Inherited decision: {DEMANDS.as_posix()}/{parent}.yaml")
    inputs = [(d, h) for d, h, _ in demands]
    if name not in routes:
        lines += ["- Declared routes: " + (", ".join(sorted(routes)) or "(none)")]
        return pairing.sha([files, routes, inputs]), ids, lines

    lines.append(f"- Contract: {rel}/data/api.yaml -> {name}")
    rec = {"do": [{"call": name}]}
    scopes = code_scope.scopes(rec, root)
    lines += [f"- Candidate: {s['file']}:{s['start']}-{s['end']} {s['func']}" for s in scopes]
    if not scopes:
        for number, line in enumerate(read(folder / "__init__.py").splitlines(), 1):
            if f'"{name}"' in line or f"'{name}'" in line:
                lines.append(f"- Route literal: {rel}/__init__.py:{number}")
                break
        lines.append("- No static handler match. Trace registration from setup and report unresolved links.")
    ids = API.union(pairing.need_ids(rec, bank, gate))
    for _, _, result in demands:
        ids.update(result["need"])
    if not demands:
        lines.append("- No direct demand call/send found. Check for missing intent before inferring a requirement.")
    return pairing.sha([files, routes[name], inputs]), ids, lines


def render(name, lines, questions, done, previous, snapshot, arch, reason):
    rows = [f"# Inspect {name}", "", f"Reason: {reason}", *lines, "",
            "Review this target only. Verify registration and trace relevant helpers. "
            "Use the demand as intent and code as evidence. Flag conflicts and missing decisions. "
            "Prior demand answers may describe another route. Never copy them as API verdicts.",
            "Do not launch Hive, change product code, modify the bank or run external services. "
            "Propose a concrete repair for gaps. Do not invent policy.", ""]
    if arch:
        rows += [f"Create or update {arch} in English. Preserve valid decisions. Cover purpose, public entries, "
                 "collaborators, side effects, failures and what must be reconsidered after changes. "
                 "Distinguish observations from unknowns.", ""]
    rows += [f"## Pending {len(questions) - len(done)} / {len(questions)}",
             "Already reviewed: " + (", ".join(sorted(done)) or "(none)"), f"Banks: {BANK} and {DESIGN}", ""]
    for q in questions:
        key = q["id"]
        if key not in done:
            rows += [f"### {key}", q["ask"], "Why: " + q.get("why", "")]
            if key in previous:
                rows.append("Prior review: " + pairing.canon(previous[key]["answer"]))
            rows.append("")
    rows += ["## Return", f"Write only the reply tools/inspection/replies/{name}.json"
             + (f" and {arch}." if arch else "."), "Use UTF-8 JSON. Replace the example with one entry per pending ID. "
             "Each entry is [status, concrete answer or gap and next action, source path:line, ...]. "
             "Include additional path:line strings when evidence crosses files. Check inherited decisions. "
             "Use answered, na (explain why) or gap (remains pending). Cite real repository lines. "
             "Do not run --record. Summarize findings for the reviewer.", "",
             '\x60\x60\x60json', json.dumps({"snapshot": snapshot, "answers": {
                 "Q.example": ["answered", "Specific observation", "relative/path.py:12"]}}, indent=2),
             '\x60\x60\x60', ""]
    return "\n".join(rows)


def evidence(root, citation):
    path, _, line = citation.rpartition(":")
    source = (root / path).resolve()
    if source.is_relative_to(root) and source.is_file() and line.isdecimal():
        lines = read(source).splitlines()
        if 1 <= int(line) <= len(lines) and lines[int(line) - 1].strip():
            return pairing.sha(lines)
    return None


def record(root, reply, snapshot, pending, versions, previous):
    if reply["snapshot"] != snapshot or set(reply["answers"]) != pending:
        raise ValueError("Stale snapshot or incomplete answer set. Regenerate the task and inspect the changes.")
    updated = previous.copy()
    for key, row in reply["answers"].items():
        if not isinstance(row, list) or len(row) < 3 or not all(isinstance(x, str) and x.strip() for x in row):
            raise ValueError(f"{key}: provide status, answer and evidence")
        anchor = [evidence(root, c) for c in row[2:]]
        if row[0] not in ("answered", "na", "gap") or not all(anchor):
            raise ValueError(f"{key}: invalid status or evidence {row[2:]}")
        updated[key] = {"version": versions[key], "answer": row, "anchor": anchor}
    return updated


def run(root, out, only=None, accept=False):
    gate = demand_questions.load_gate(root)
    bank = prompt_bank(root)
    if not bank or len({q["id"] for q in bank}) != len(bank):
        raise ValueError("Missing or duplicate bank questions")
    targets = list(inventory(root, only))
    if not targets:
        raise ValueError(f"No targets found for {only or root}. Check the module inventory.")
    retired, _ = lifecycle(out)
    targets = [item for item in targets if item[0] not in retired and family(item[0]) not in retired]
    if only and not targets:
        raise ValueError(f"{only} retired: {retired.get(only) or retired[family(only)]}")
    links = demand_index(root, bank, gate, only)
    (out / "replies").mkdir(parents=True, exist_ok=True)
    active = set()
    for name, folder, routes in targets:
        demands = {d[0]: d for r in ([name] if name in routes else sorted(routes)) for d in links[r]}
        facts, ids, lines = observe(root, name, folder, routes, list(demands.values()), bank, gate)
        questions = [q for q in bank if q["id"] in ids and q.get("status", "active") == "active"]
        if not questions:
            raise ValueError(f"{name}: no applicable questions. Check the question bank.")
        arch = folder / "arch.md" if name not in routes else None
        report = out / "reviews" / (name + ".json")
        state = json.loads(read(report)) if report.exists() else {}
        previous = state.get("items", {})
        versions = {q["id"]: pairing.sha([facts, pairing.question_version(q)]) for q in questions}
        matches = not arch or (arch.exists() and state.get("arch") == pairing.sha(read(arch)))
        done = {k for k, v in versions.items() if matches and k in previous
                and previous[k]["version"] == v and previous[k]["answer"][0] != "gap"
                and previous[k]["anchor"] == [evidence(root, c) for c in previous[k]["answer"][2:]]}
        pending = set(versions) - done
        snapshot = pairing.sha([name, versions, sorted(done)] + ([state] if state else []))
        task = out / "tasks" / (name + ".md")
        if accept:
            if not pending:
                raise ValueError("No pending questions")
            reply = json.loads(read(out / "replies" / (name + ".json")))
            items = record(root, reply, snapshot, pending, versions, previous)
            if arch and (not arch.exists() or not read(arch).strip()):
                raise ValueError(f"Missing architecture document: {arch}")
            state = {"items": items, "arch": pairing.sha(read(arch)) if arch else None}
            write(report, json.dumps(state, ensure_ascii=False, indent=2) + "\n")
            print(f"Recorded {name}.")
            return run(root, out, only)
        if pending:
            reason = "First inspection" if not previous else "New or changed inputs, or unresolved gaps"
            if arch and not matches:
                reason = "Missing arch.md" if not arch.exists() else "Unreviewed arch.md"
            body = render(name, lines, questions, done, previous, snapshot,
                          arch.relative_to(root).as_posix() if arch else None, reason)
            write(task, body)
            active.add(task)
        elif task.exists() and read(task).startswith(f"# Inspect {name}\n"):
            task.unlink()
        if only:
            print(f"{name}: {len(pending)}/{len(questions)} pending")
    queue = []
    for task in sorted((out / "tasks").glob("*.md")):
        body = read(task)
        if not body.startswith(f"# Inspect {task.stem}\n"):
            continue
        if task.stem in retired or family(task.stem) in retired or (not only and task not in active):
            task.unlink()
            continue
        count = re.search(r"^## Pending (\d+ / \d+)", body, re.M)[1]
        queue.append(f"- [{task.stem}](tasks/{task.name}) ({count} pending)")
    write(out / "queue.md", "# Pending inspections\n\n" + "\n".join(queue) + "\n")
    if not only:
        print(f"{len(queue)} tasks in {out / 'queue.md'}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = parser.add_mutually_exclusive_group()
    scans = ("all", "demands", "buttons", "business", "quality", "elements", "ownership", "language", "dynamic")
    mode.add_argument("--scan", choices=scans, help="Collect evidence and generate independent inspection jobs.")
    mode.add_argument("--verify-scan", choices=scans, help="Re-scan and reconcile every inspection reply.")
    parser.add_argument("--batch-size", type=int, help="Maximum targets per independent inspection assignment.")
    parser.add_argument("--reviews", type=Path, help="Business verdicts, requires --authority.")
    parser.add_argument("--authority", type=Path, help="Independent business review public key.")
    mode.add_argument("--only", metavar="TARGET", help="Generate one task, e.g. health.live or arch.health.")
    mode.add_argument("--owner", metavar="PATH_OR_ID", help="Show a requirement by file, test, gate or product ID.")
    mode.add_argument("--record", metavar="TARGET", help="Record a reviewed reply and refresh its task.")
    mode.add_argument("--assign", action="store_true", help="Generate pending work.* assignments from definitions/*.yaml.")
    mode.add_argument("--reissue", metavar="WORK", help="Archive prior receipts and regenerate one active assignment.")
    mode.add_argument("--check", metavar="WORK", help="Verify issued assignment and show current snapshot.")
    mode.add_argument("--close", metavar="WORK", help="Close successfully reviewed work at --snapshot HASH.")
    mode.add_argument("--retire", metavar="TARGET", help="Suppress a task or family (api, arch, work).")
    mode.add_argument("--reactivate", metavar="TARGET", help="Remove one explicit retirement.")
    parser.add_argument("--snapshot", help="Reviewed post-edit snapshot for --close.")
    parser.add_argument("--reason", help="Required explanation for retirement or reactivation.")
    args = parser.parse_args()
    try:
        if args.batch_size is not None and (args.batch_size < 1 or not (args.scan or args.verify_scan)
                                            or (args.scan or args.verify_scan) == "elements"):
            parser.error("Use --batch-size N with a supported scan or verification and N >= 1.")
        if bool(args.close) != bool(args.snapshot):
            parser.error("--close and --snapshot must be used together")
        if args.reviews or args.authority:
            if not (args.reviews and args.authority and (args.scan or args.verify_scan) in ("business", "demands", "all")):
                parser.error("--reviews and --authority require a business scan and each other")
        if args.scan or args.verify_scan:
            if args.reason:
                parser.error("--reason requires --retire or --reactivate")
            if (args.scan or args.verify_scan) == "elements":
                import elements
                sys.exit(elements.main(["--verify"] if args.verify_scan else []))
            import rounds
            sys.exit(rounds.run(args.scan or args.verify_scan, bool(args.verify_scan), args.reviews,
                                args.authority, args.batch_size))
        elif args.owner:
            import ownership
            sys.exit(ownership.show(ROOT, args.owner))
        elif args.retire or args.reactivate:
            transition(ROOT, HERE, args.retire or args.reactivate, bool(args.retire), args.reason)
        elif args.reason is not None:
            parser.error("--reason requires --retire or --reactivate")
        elif args.assign or args.check or args.close or args.reissue is not None:
            assign(ROOT, HERE, args.check or args.close, args.snapshot, reissue=args.reissue)
        else:
            run(ROOT, HERE, args.only or args.record, bool(args.record))
    except (ValueError, OSError, KeyError, yaml.YAMLError) as error:
        sys.exit(str(error))
