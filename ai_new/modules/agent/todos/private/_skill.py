"""Native Skills. Recall identifies documents, reading never starts another Todo."""

from hive_policy import policy
from . import _contract as contract
from . import _checklists, _recall


def _fail(key):
    raise ValueError(contract.text("skills", key))


def metadata(ctx, rows):
    return {key: dict(name=" / ".join(row["path"]), description=row["overview"]) for key, row in rows.items()}


def parse(ctx, markdown):
    if not isinstance(markdown, str):
        _fail("invalid")
    lines = markdown.lstrip("\ufeff").splitlines()
    if not lines or lines[0].rstrip() != "---":
        _fail("invalid")
    end = next((i for i, line in enumerate(lines) if i and line.rstrip() == "---"), None)
    if not end or not any(line.strip() for line in lines[end + 1:]):
        _fail("invalid")
    doc = ctx.codec.yaml_decode("\n".join(lines[1:end])).get("value")
    if not isinstance(doc, dict) or not all(isinstance(doc.get(k), str) and doc[k].strip()
                                            for k in ("name", "description")):
        _fail("invalid")
    name = doc["name"].strip()
    if name.splitlines() != [name]:
        _fail("invalid")
    return dict(name=name, description=" ".join(doc["description"].split()))


def original(ctx, old, digest):
    text = ctx.codec.unpack_text(old["originals"][digest])
    if ctx.codec.digest(text)["hex"] != digest:
        _fail("damaged")
    return text


def content(ctx, old, row, path="SKILL.md"):
    if path != "SKILL.md":
        digest = row.get("resources", {}).get(path)
        if not digest:
            _fail("resource")
        return original(ctx, old, digest)
    if row.get("native"):
        return original(ctx, old, row["source_sha256"])
    info = metadata(ctx, {"row": row})["row"]
    body = []
    for part, _ in _checklists.steps(row):
        step = part["step"]
        body.append(contract.text("skills", "section", title=part["focus"], step=step)
                    if part.get("focus") else step)
    return contract.text("skills", "method", body="\n\n".join(body),
                         **{k: _checklists.encode(ctx, v) for k, v in info.items()})


def document(ctx, key, path="SKILL.md"):
    old, rows = _checklists.snapshot(ctx)
    if key not in rows:
        _fail("missing")
    return content(ctx, old, rows[key], path)


def install(ctx, rows, item, key, additions, ticket=None):
    info = parse(ctx, item.get("markdown"))
    name = info["name"]
    previous = rows.get(key, {})
    if any(row["path"] == [name] and other != key for other, row in rows.items()):
        _fail("duplicate")
    if key is None:
        key = name
        if key in rows:
            _fail("duplicate")
    def pack(text):
        digest = ctx.codec.digest(text)["hex"]
        additions[digest] = ctx.codec.pack_text(text)
        return digest

    assets = previous.get("resources", {}).copy()
    if "resources" in item:
        assets = {}
        for resource in item["resources"]:
            path = resource["path"]
            if (not path.startswith(("references/", "scripts/", "assets/"))
                    or any(p in ("", ".", "..") for p in path.split("/"))
                    or any(c in path for c in "\\:\x00") or path in assets):
                _fail("resource")
            assets[path] = pack(resource["text"])
    row = {k: previous[k] for k in ("ticket", "author", "updated_by") if k in previous}
    if ticket:
        row["updated_by" if previous else "ticket"] = ticket
    row.update(native=True, path=[name], overview=info["description"], resources=assets,
               source_sha256=pack(item["markdown"]))
    # Source attribution belongs to the original bytes. Promoting a stored source
    # makes it primary and removes that digest from the secondary references.
    sources = {src["source_sha256"]: src["provenance"] for src in previous.get("additional_sources", [])}
    prior = previous.get("source_sha256")
    if prior and (not previous.get("native") or "provenance" in previous):
        sources = {prior: previous.get("provenance") or {}, **sources}
    promoted = sources.pop(row["source_sha256"], None)
    provenance = item.get("provenance") or promoted
    if provenance is not None:
        row["provenance"] = provenance
    if sources:
        row["additional_sources"] = [dict(source_sha256=digest, provenance=meta)
                                     for digest, meta in sources.items()]
    rows[key] = row
    return key


async def operate(ctx, args, session=None):
    try:
        old, rows = _checklists.snapshot(ctx)
        action = args.get("action")
        if action == "list":
            offset = args.get("offset", ctx.tools.parameter("skill", "offset")["minimum"])
            menu = {}
            remaining = policy.recall.page_chars
            for key in sorted(rows, key=lambda k: (rows[k]["path"], k))[offset:]:
                item = metadata(ctx, {key: rows[key]})[key]
                item["revision"] = _checklists.revision(ctx, rows[key])
                size = len(_checklists.encode(ctx, {key: item}))
                if menu and size > remaining:
                    break
                menu[key] = item
                remaining -= size
            end = offset + len(menu)
            return dict(ok=True, skills=menu, **(dict(next_offset=end) if end < len(rows) else {}))
        key = args.get("skill_id")
        if key is not None or action in ("read", "remove"):
            if key not in rows:
                _fail("missing")
            revision = _checklists.revision(ctx, rows[key])
            if args.get("revision", revision if action == "read" else None) != revision:
                _fail("stale")
        elif "revision" in args:
            _fail("stale")
        if action == "read":
            row = rows[key]
            path = args.get("path", "SKILL.md")
            return dict(ok=True, skill_id=key, revision=revision, path=path,
                        **metadata(ctx, {key: row})[key], content=content(ctx, old, row, path),
                        resources=sorted(row.get("resources", {})))
        additions = {}
        if action == "save":
            key = install(ctx, rows, args, key, additions, (session or {}).get("ticket"))
            revision = _checklists.revision(ctx, rows[key])
        elif action == "remove":
            del rows[key]
        else:
            _fail("action")
        _checklists.commit(ctx, old, rows, additions=additions)
        status = await _recall.reconcile_checklists(ctx)
        return dict(ok=True, skill_id=key, revision=revision, saved=True, **status)
    except ValueError as exc:
        return dict(ok=False, code="skill", error=str(exc), saved=False)
