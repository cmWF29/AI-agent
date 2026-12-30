"""Search only published sources. No generated system text, replay copies or private channels."""
import re

from hive_policy import policy
from . import _content as content
from . import _context as window
from . import _contract as contract
from . import _graph as graph
from . import _journal


def filters(ctx, args):
    """All retrieval paths use the same inclusive/exclusive time interval."""
    selected = args.get("source", "all")
    origins = contract.input_policy()["memory_sources"]
    if selected != "all":
        if selected not in origins:
            raise graph.Gap(contract.text("lookup", "source"))
        args["origin"] = origins[selected]
    for key in ("since", "until"):
        if key in args:
            try:
                args[key] = ctx.clock.parse_iso(args[key])
            except (ValueError, TypeError, OverflowError, OSError):
                raise graph.Gap(contract.text("lookup", "time"))
    if "since" in args and "until" in args and args["since"] >= args["until"]:
        raise graph.Gap(contract.text("lookup", "time"))
    for key in ("before", "offset", "limit"):
        if key in args and (type(args[key]) is not int or args[key] < int(key != "offset")):
            raise graph.Gap(contract.text("lookup", "page"))


def matches(origin, stamp, args):
    return (("origin" not in args or args["origin"] == origin)
            and ("since" not in args or stamp is not None and stamp >= args["since"])
            and ("until" not in args or stamp is not None and stamp < args["until"]))


def public_tool_fields(ctx, turn, part=None):
    """Open complete public receipt fields only for an explicit literal search/read."""
    fields = {}
    for key, receipt in content.own_receipts(turn):
        prefix = key + "/public/"
        if part and not part.startswith(prefix):
            continue
        ref = receipt.get("ref")
        raw = window.resolve(ctx, ref) if ref and ref.get("digest") else None
        arguments = window.receipt_arguments(ctx, receipt, authored=True)
        for name, value in content.public_receipt_fields(receipt, arguments, raw).items():
            if isinstance(value, dict):
                for field, text in value.items():
                    fields[prefix + name + "." + field] = content.field_text(text)
            else:
                fields[prefix + name] = content.field_text(value)
    return fields


def _fields(ctx, rec, turn, layer):
    if not turn.get("input_ref") or turn.get("status") == "doing":
        return
    if layer == "tools":
        if turn.get("status") == "done":
            for part, text in public_tool_fields(ctx, turn).items():
                if text.strip():
                    yield dict(view="output", origin="tool_receipt", part=part,
                               source_time=window.observation_time(turn, "output"), body=text)
        return
    for item in window.memory_sources(ctx, rec["id"], turn, "input", sources=rec.get("sources")):
        yield dict(view="input", origin=item["origin"], part=item["part"],
                   source_time=window.observation_time(turn, "input"), body=item["body"])
    if reply := content.public_reply(turn):
        yield dict(view="output", origin="model_output", part="model_output",
                   source_time=window.observation_time(turn, "output"), body=reply)


def _terms(query, width):
    """Use the same text as vector search. FTS never sees an authored operator."""
    tokens = re.findall(contract.input_policy()["memory_words"], query)
    keys = {}
    for token in tokens:
        if len(token) < width:
            continue
        if token.isascii():
            keys[token] = None
        else:
            for i in range(len(token) - width + 1):
                keys[token[i:i + width]] = None
    terms = list(keys)
    limit = policy.recall.memory_terms
    if len(terms) > limit:
        terms = [terms[n * len(terms) // limit] for n in range(limit)]
    return terms


def lookup(ctx, rec, args, source_ranges, *, automatic):
    turns = rec["practices"]
    log = getattr(turns, "log", None)
    detached = _journal.is_private() or not log or not log.revision
    identity = content.memory_identity()
    if not detached:
        state = log.lookup_text(identity)
        detached = max(state["cursor"].values()) > log.revision
    if detached:
        log = ctx.storage.journal("agent/logs")
        state = log.lookup_text(identity)
    cursor = state["cursor"]
    changes, seen = {}, {}
    for layer, previous in cursor.items():
        if layer == "tools" and (automatic or args.get("origin", "tool_receipt") != "tool_receipt"):
            continue
        if detached or previous < log.revision:
            if previous not in seen:
                seen[previous] = ({str(row["practice_id"]): row for row in turns}
                                  if detached else log.changes("practice", previous))
            changes[layer] = {owner: list(_fields(ctx, rec, row, layer))
                              for owner, row in seen[previous].items()}
            if layer == "prose":
                for records in changes[layer].values():
                    for source in records:
                        source["spans"] = sorted(offset for offset, _ in source_ranges(source["body"]))
    options = {key: args[key] for key in ("before", "exclude_assignment", "origin", "since", "until", "offset")
               if key in args}
    options["limit"] = policy.recall.candidates if automatic else args.get("limit", policy.recall.archive)
    options["preview"] = policy.recall.inline_chars
    options["width"] = policy.recall.digest_chars
    options["term_limit"] = policy.recall.memory_terms
    query = args["query"]
    terms = _terms(query, state["width"]) if automatic else None
    result = log.lookup_text(identity, cursor=cursor, changes=changes, query=query, options=options, terms=terms)
    if automatic:
        result["terms"] = terms
    return result


def hybrid(ctx, rec, args, trace, source_ranges):
    """Alternate vector and lexical nominations. Relevance remains with the selector."""
    result = lookup(ctx, rec, args, source_ranges, automatic=True)
    lexical = []
    for row in result["matches"]:
        start, text = row["offset"], row["text"]
        name = f"practice/{row['number']}/{row['view']}/{row['part']}/{start}"
        lexical.append(dict(row, candidate=name, limit=len(text), observed_at=contract.iso(row["source_time"]),
                            excerpt=len(text) < row["chars"], lexical_rank=len(lexical)+1))
    dense = trace["ranking"]
    hits = {row["candidate"]: row for row in dense}
    for row in lexical:
        if row["candidate"] in hits:
            hits[row["candidate"]]["lexical_rank"] = row["lexical_rank"]
    trace["fulltext"] = dict(terms=result["terms"], passages=len(lexical))
    lead = {row["candidate"] for row in dense[:policy.recall.candidates]}
    additions = [row for row in lexical if row["candidate"] not in lead]
    if additions:
        merged = {}
        for pos in range(max(len(additions), len(dense))):
            for ranking in (dense, additions):
                if pos < len(ranking):
                    row = ranking[pos]
                    merged.setdefault(row["candidate"], hits.get(row["candidate"], row))
        trace["ranking"] = [dict(row, rank=n) for n, row in enumerate(merged.values(), 1)]
