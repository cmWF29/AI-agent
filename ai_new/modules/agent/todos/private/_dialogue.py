"""The ticket conversation consists of admitted user inputs and actual deliveries."""

from hive_policy import policy
from bisect import bisect_right

from . import _contract as contract
from . import _graph as graph


def turns(rec):
    root = rec["meta"].get("request_number", 1)
    rows = [dict(turn=1, practice=1, user=rec["meta"].get("request", ""), replies=[])]
    for message in rec.get("messages", []):
        if message.get("kind") == "human":
            start = message.get("root_round")
            if not start or start > root or message.get("superseded"):
                continue
            rows.append(dict(turn=len(rows)+1, practice=start, user=message["content"], replies=[]))
    starts = [row["practice"] for row in rows]
    for message in rec.get("messages", []):
        if message.get("kind") == "delivery":
            position = bisect_right(starts, message["practice"]) - 1
            if position >= 0:
                rows[position]["replies"].append(message)
    return rows


def material(rec, row):
    replies = []
    for item in row["replies"]:
        if "delivery_ref" in item:
            key = item["delivery_ref"]
            cached = getattr(rec, "deliveries", {}).get(key)
            item = cached or rec.log.read("delivery", key).get(str(key))
        if not item or "content" not in item:
            raise graph.Gap(contract.text("conversation", "missing"))
        reply = dict(practice=item["practice"], role="assistant", text=item["content"])
        if item.get("files"):
            reply["files"] = item["files"]
        if "operations" in item:
            reply["operations"] = [{key: op[key] for key in ("id", "name", "ok", "outcome_unknown") if key in op}
                                   for op in item["operations"]]
        replies.append(reply)
    return dict(row, replies=replies)


def recall(rec, args):
    if set(args) - {"query", "start", "limit", "turns"}:
        raise graph.Gap(contract.text("conversation", "unknown"))
    start, limit = args.get("start", 1), args.get("limit", policy.recall.dialogue_page)
    query = args.get("query", "")
    if not isinstance(query, str) or any(type(x) is not int or x < 1 for x in (start, limit)):
        raise graph.Gap(contract.text("conversation", "arguments"))
    rows = turns(rec)
    if "turns" in args:
        selected = args["turns"]
        if (len(args) != 1 or not isinstance(selected, list) or not selected
                or any(type(n) is not int or not 1 <= n <= len(rows) for n in selected)):
            raise graph.Gap(contract.text("conversation", "turns", count=len(rows)))
        page = dict(total_user_turns=len(rows), current_turn=len(rows), turns=selected,
                    matches=[material(rec, rows[n-1]) for n in sorted(set(selected))],
                    scope=contract.text("conversation", "scope"))
        return mark_repeats(page, rows)
    matches = []
    needle = query.casefold()
    more = None
    for row in rows[start-1:]:
        full = material(rec, row)
        if needle and not any(needle in t.casefold() for t in [full["user"], *(r["text"] for r in full["replies"])]):
            continue
        if len(matches) >= limit:
            more = row["turn"]
            break
        matches.append(full)
    page = dict(total_user_turns=len(rows), current_turn=len(rows), query=query, matches=matches,
                start=start, limit=limit, next_start=more, scope=contract.text("conversation", "scope"),
                filter=contract.text("conversation", "filter"))
    mark_repeats(page, rows)
    if needle and not matches and start <= len(rows):
        page.update(observation=contract.text("conversation", "literal_miss"),
                    unfiltered=dict(name="memory", arguments=dict(action="conversation", start=start, limit=limit)))
    return page


def mark_repeats(page, rows):
    for row in page["matches"]:
        if row["turn"] < len(rows) and row.get("user") == rows[-1]["user"]:
            row["same_as_current"] = True
    return page


def indexed(memories):
    """Only earlier user messages visible in the issuing Memory qualify."""
    return list(dict.fromkeys(hit["user_turn"] for hit in memories if hit.get("user_turn")
                              and hit["view"] == "input" and hit["origin"] == "user_input"))


def read_index(rec, memories, args):
    ids = indexed(memories)
    if not ids:
        raise graph.Gap(contract.text("conversation", "index_missing"))
    speaker = args.get("indexed")
    if len(args) != 1 or speaker not in contract.section("indexed")["enum"]:
        raise graph.Gap(contract.text("conversation", "index_invalid"))
    rows = turns(rec)
    if any(n < 1 or n >= len(rows) or rows[n-1]["practice"] != hit["number"]
           for hit in memories if (n := hit.get("user_turn"))):
        raise graph.Gap(contract.text("conversation", "index_missing"))
    matches = []
    for n in sorted(ids):
        row = rows[n-1]
        item = dict(row, replies=[]) if speaker == "user" else material(rec, row)
        if speaker == "assistant":
            item.pop("user")
        matches.append(item)
    scope = (contract.text("conversation", "both_scope") if speaker == "both" else
             contract.text("conversation", "index_scope", speaker=speaker))
    return mark_repeats(dict(turns=ids, current_turn=len(rows), matches=matches, indexed=speaker, scope=scope), rows)


def _page(part, value):
    if (part.get("name") != "memory" or part.get("operation") != "memory.conversation"
            or part["kind"] not in ("result", "evidence")
            or not part.get("ok") or part.get("archived")):
        return None
    try:
        page = contract.codec().loads(value[part["prefix"]:])
    except (ValueError, KeyError, RecursionError):
        return None
    if (isinstance(page, dict) and (page.get("matches") or page.get("user_leads"))
            and "current_turn" in page and ("turns" in page or
            {"query", "start", "limit", "next_start"} <= page.keys())):
        return page


def present(text, parts):
    """Project only visible receipts. Keep the saved input and the raw tool results intact."""
    if not any(part.get("operation") == "memory.conversation" for part in parts):
        return text, parts
    chunks, mapped, records = [], [], {}
    current = 0

    def encode(value):
        return contract.codec().dumps(value, ensure_ascii=False)

    def add(value, part=None):
        chunks.append(value)
        mapped.append(dict(part or {"kind": "return_guide"}, length=len(value)))

    pos = 0
    for part in parts:
        value = text[pos:pos + part["length"]]
        pos += part["length"]
        page = _page(part, value)
        if not page:
            add(value, part)
            continue
        rows = page["matches"]
        current = max(current, page["current_turn"])
        if "turns" in page:
            selection = contract.text("conversation", "selected", turns=encode(page["turns"]))
            if "indexed" in page:
                selection += "\n" + page["scope"]
        else:
            selection = contract.text("conversation", "selection", query=encode(page["query"]),
                                      start=page["start"], limit=page["limit"],
                                      turns=encode([r["turn"] for r in rows]), next=encode(page["next_start"]))
        summary = value[:part["prefix"]] + selection
        if page.get("user_leads"):
            summary += "\n" + contract.text("conversation", "related")
            for r in page["user_leads"]:
                name = "partial_record" if r["partial"] else "user_record"
                if r.get("same_as_current"):
                    name = "repeat_record"
                records.setdefault((r["turn"], False, r["practice"]), (name, r["user"], part, {}))
        if page.get("unfiltered"):
            summary += "\n" + contract.text("conversation", "browse", call=encode(page["unfiltered"]))
        if page.get("related_error"):
            summary += "\n" + contract.text("conversation", "unavailable", error=page["related_error"])
        add(summary, dict(part, prefix=len(summary)))
        for row in rows:
            turn = row["turn"]
            name = "current_record" if turn == page["current_turn"] else "user_record"
            if row.get("same_as_current"):
                name = "repeat_record"
            key = (turn, False, row["practice"])
            if "user" in row and (key not in records or records[key][0] == "partial_record" or row.get("same_as_current")):
                records[key] = (name, row["user"], part, {})
            for reply in row["replies"]:
                details = {k: reply[k] for k in ("files", "operations") if reply.get(k)}
                key = (turn, True, reply["practice"])
                records.setdefault(key, ("assistant_record", reply["text"], part, details))
    if records:
        add("\n\n" + contract.text("conversation", "records", current=current))
    # Keep each user message beside its actual replies across overlapping pages.
    for (turn, is_reply, practice), (name, words, part, details) in sorted(records.items()):
        label = "\n" + contract.text("conversation", name, turn=turn, practice=practice) + " "
        add(label + words, dict(part, prefix=len(label), speaker="assistant" if is_reply else "user",
                                source_practice=practice, source_turn=turn))
        if details:
            add("\n" + contract.text("conversation", "attachments", details=encode(details)))
    return "".join(chunks), mapped
