"""The ticket conversation consists of admitted user inputs and actual deliveries."""
from bisect import bisect_right

from . import _graph as graph


def turns(rec):
    root = rec["meta"].get("request_number", 1)
    rows = [dict(turn=1, practice=1, user=rec["meta"].get("request", ""), replies=[])]
    for message in rec.get("messages", []):
        if message.get("kind") in ("human", "assignment"):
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
            raise graph.Gap("A delivered message could not be read from the journal.")
        reply = dict(practice=item["practice"], text=item["content"])
        if item.get("files"):
            reply["files"] = item["files"]
        if "operations" in item:
            reply["operations"] = item["operations"]
        replies.append(reply)
    return dict(row, replies=replies)


def recall(rec, args):
    if set(args) - {"query", "start", "limit"}:
        raise graph.Gap("Use session_recall({}) for conversation history, or supply start, limit and query.")
    start, limit = args.get("start", 1), args.get("limit", 8)
    query = args.get("query", "")
    if not isinstance(query, str) or any(type(x) is not int or x < 1 for x in (start, limit)):
        raise graph.Gap("Use a literal query and positive turn numbers for start and limit.")
    rows = turns(rec)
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
    return dict(total_user_turns=len(rows), current_turn=len(rows), query=query, matches=matches,
                next_start=more, scope="This ticket, including the current request. Only delivered replies appear.")
