"""Prepare session todo creation, reads, updates and deletion without disk or clock access."""
from __future__ import annotations

import re


def check_library_text(field, value):
    if isinstance(value, list):
        for index, part in enumerate(value):
            check_library_text(f"{field}[{index}]", part)
    elif re.search(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U0002FA1F\U00030000-\U000323AF]", value):
        raise ValueError(f"Found Han characters in {field}. Rewrite that field in English and resubmit "
                         "the complete entry. Keep IDs and links unchanged. Nothing was saved.")


STATUSES = ("pending", "doing", "done")
_ALIAS = {"todo": "pending", "open": "pending", "pending": "pending",
          "doing": "doing", "in_progress": "doing", "progress": "doing",
          "done": "done", "completed": "done", "closed": "done"}


def _status(raw):
    key = str(raw).strip().lower()
    if key not in _ALIAS:
        raise ValueError("Unknown status. Use pending, doing or done.")
    return _ALIAS[key]


def _resolve_status(src):
    flag = src.get("done")
    if "done" in src and type(flag) is not bool:
        raise ValueError("done must be a boolean.")
    if "status" in src:
        status = _status(src["status"])
        if flag is not None and flag != (status == "done"):
            raise ValueError("status and done disagree. Supply one consistent state.")
        return status
    return "done" if flag else "pending"


def _item(raw, seq):
    """Normalize text, ID, status and completion for one Todo."""
    src = raw if isinstance(raw, dict) else {"text": raw}
    text = str(src.get("text") or src.get("title") or "").strip()
    if not text:
        return None
    status = _resolve_status(src)
    return {"id": str(src.get("id") or "t%d" % seq).strip(),
            "text": text,
            "status": status,
            "done": status == "done",
            "note": str(src.get("note") or "").strip()}


def _norm(items, limit=None):
    if not isinstance(items, list):
        raise ValueError("Supply an array of items. Use [] to clear the list explicitly.")
    if limit and len(items) > limit:
        raise ValueError(f"The list limit is {limit}. No items were changed.")
    out, seen = [], set()
    for idx, raw in enumerate(items, start=1):
        rec = _item(raw, idx)
        if not rec:
            raise ValueError(f"Item {idx} needs text.")
        if not rec["id"] or rec["id"] in seen:
            raise ValueError(f"Item {idx} needs a unique nonempty ID.")
        seen.add(rec["id"])
        out.append(rec)
    return out


def _next_id(items):
    """Allocate the next numeric t<N> ID beyond existing entries."""
    num = 0
    for rec in items or []:
        rid = str((rec or {}).get("id") or "")
        if rid.startswith("t") and rid[1:].isdigit():
            num = max(num, int(rid[1:]))
    return "t%d" % (num + 1)


def counts(items):
    """Count items by status for views and prompts."""
    out = {"total": 0, "pending": 0, "doing": 0, "done": 0}
    for rec in items or []:
        out["total"] += 1
        st = (rec or {}).get("status") or "pending"
        if st in out:
            out[st] += 1
    return out


def _target_index(items, args):
    """Resolve id before zero-based index. Return -1 for a miss and None for no selector."""
    rid = str(args.get("id") or "").strip()
    if rid:
        for i, x in enumerate(items):
            if x["id"] == rid:
                return i, ""
        return -1, "not_found"
    if args.get("index") not in (None, ""):
        try:
            idx = int(args.get("index"))
        except (TypeError, ValueError):
            return -1, "bad_index"
        if 0 <= idx < len(items):
            return idx, ""
        return -1, "out_of_range"
    return None, ""


def _skip(args, reason):
    return {"index": args.get("index"), "id": args.get("id"), "reason": reason}


def _apply_op(items, op):
    """Apply one operation. Batch callers record invalid targets as skipped and continue."""
    op = op if isinstance(op, dict) else {}
    action = str(op.get("action") or op.get("op") or "list").strip().lower()
    if action in ("list", "show", "read", "get"):
        return items, {"action": action, "changed": False}
    if action in ("clear", "reset", "delete_all"):
        return [], {"action": "clear", "changed": bool(items)}
    if action in ("replace", "write", "set"):
        new = _norm(op.get("items", op.get("todos")))
        return new, {"action": "replace", "changed": new != items}
    if action in ("add", "append", "create"):
        text = str(op.get("text") or op.get("title") or "").strip()
        if not text:
            return items, {"action": "add", "changed": False,
                           "skipped": [_skip(op, "text_required")]}
        status = _resolve_status(op)
        rec = {"id": str(op.get("id") or _next_id(items)).strip(),
               "text": text, "status": status, "done": status == "done",
               "note": str(op.get("note") or "").strip()}
        if not rec["id"] or any(x["id"] == rec["id"] for x in items):
            raise ValueError("Duplicate or empty ID. Use update for an existing item.")
        return items + [rec], {"action": "add", "changed": True}
    if action in ("update", "edit", "set_status", "patch"):
        idx, reason = _target_index(items, op)
        if idx is None:
            return items, {"action": "update", "changed": False,
                           "skipped": [_skip(op, "missing_target")]}
        if idx < 0:
            return items, {"action": "update", "changed": False,
                           "skipped": [_skip(op, reason)]}
        new = list(items)
        rec = dict(new[idx])
        text = str(op.get("text") or op.get("title") or "").strip()
        if text:
            rec["text"] = text
        if "status" in op or "done" in op:
            rec["status"] = _resolve_status(op)
        rec["done"] = rec["status"] == "done"
        if op.get("note") is not None:
            rec["note"] = str(op.get("note") or "").strip()
        new[idx] = rec
        return new, {"action": "update", "changed": rec != items[idx]}
    if action in ("remove", "delete", "drop"):
        idx, reason = _target_index(items, op)
        if idx is None:
            return items, {"action": "remove", "changed": False,
                           "skipped": [_skip(op, "missing_target")]}
        if idx < 0:
            return items, {"action": "remove", "changed": False,
                           "skipped": [_skip(op, reason)]}
        return items[:idx] + items[idx + 1:], {"action": "remove", "changed": True}
    return items, {"action": action, "changed": False,
                   "skipped": [_skip(op, "unknown_action")]}


def apply_ops(p):
    """Apply a single action or an ordered batch without disk or clock access."""
    try:
        out = _apply(p)
        limit = p.get("limit")
        if out.get("changed") and limit and len(out["todos"]) > limit and len(out["todos"]) >= len(p.get("todos") or []):
            raise ValueError(f"The list limit is {limit}. No items were changed.")
        return out
    except ValueError as exc:
        return dict(ok=False, changed=False, code="bad_op", status=400, error=str(exc))


def _apply(p):
    items = _norm(p.get("todos") or [])
    args = p.get("args") or {}
    tpl = p.get("tpl") or {}
    ops = args.get("ops")
    if isinstance(ops, list) and ops:
        work = items
        applied, skipped, actions = 0, [], []
        for op in ops:
            work, meta = _apply_op(work, op)
            actions.append(meta.get("action"))
            if meta.get("changed"):
                applied += 1
            skipped.extend(meta.get("skipped") or [])
        return {"ok": True, "action": "ops", "changed": work != items,
                "todos": work, "counts": counts(work),
                "applied": applied, "skipped": skipped, "actions": actions}
    action = str(args.get("action") or "list").strip().lower()
    if action in ("list", "show", "read", "get"):
        return {"ok": True, "action": "list", "changed": False,
                "todos": items, "counts": counts(items)}
    if action in ("clear", "reset", "delete_all"):
        return {"ok": True, "action": "clear", "changed": bool(items),
                "todos": [], "counts": counts([])}
    if action in ("replace", "write", "set"):
        new = _norm(args.get("items", args.get("todos")))
        return {"ok": True, "action": "replace", "changed": new != items,
                "todos": new, "counts": counts(new)}
    if action in ("add", "append", "create"):
        text = str(args.get("text") or args.get("title") or "").strip()
        if not text:
            return {"ok": False, "action": "add", "code": "bad_op", "status": 400,
                    "error": tpl.get("text_required") or ""}
        status = _resolve_status(args)
        rec = {"id": str(args.get("id") or _next_id(items)).strip(),
               "text": text, "status": status, "done": status == "done",
               "note": str(args.get("note") or "").strip()}
        if not rec["id"]:
            raise ValueError("Empty Todo ID. Supply a nonempty ID or omit it.")
        existing = next((x for x in items if x["id"] == rec["id"]), None)
        if existing is not None:
            if existing != rec:
                raise ValueError("Todo ID already has different data. Read it with list. Use update to edit or a distinct ID to add.")
            return dict(ok=True, action="add", changed=False, id=existing["id"], reused=True,
                        todos=items, counts=counts(items))
        new = _norm(items + [rec])
        return dict(ok=True, action="add", changed=True, id=rec["id"], reused=False,
                    todos=new, counts=counts(new))
    if action in ("update", "edit", "set_status", "patch"):
        idx, reason = _target_index(items, args)
        if idx is None:
            return {"ok": False, "action": "update", "code": "bad_op", "status": 400,
                    "error": tpl.get("target_required") or ""}
        if idx < 0:
            if reason == "out_of_range":
                # Skip an out-of-range index without raising a 404.
                return {"ok": True, "action": "update", "changed": False,
                        "todos": items, "counts": counts(items),
                        "skipped": [_skip(args, "out_of_range")]}
            return {"ok": False, "action": "update", "code": "not_found", "status": 404,
                    "error": tpl.get("id_missing") or ""}
        before = [(x["id"], x["text"], x["status"], x["note"]) for x in items]
        new = []
        for i, rec in enumerate(items):
            if i != idx:
                new.append(rec)
                continue
            text = str(args.get("text") or args.get("title") or "").strip()
            if text:
                rec["text"] = text
            if "status" in args or "done" in args:
                rec["status"] = _resolve_status(args)
            rec["done"] = rec["status"] == "done"
            if args.get("note") is not None:
                rec["note"] = str(args.get("note") or "").strip()
            new.append(rec)
        after = [(x["id"], x["text"], x["status"], x["note"]) for x in new]
        return {"ok": True, "action": "update", "changed": before != after,
                "todos": new, "counts": counts(new)}
    if action in ("remove", "delete", "drop"):
        idx, reason = _target_index(items, args)
        if idx is None:
            return {"ok": False, "action": "remove", "code": "bad_op", "status": 400,
                    "error": tpl.get("target_required") or ""}
        if idx < 0:
            if reason == "out_of_range":
                return {"ok": True, "action": "remove", "changed": False,
                        "todos": items, "counts": counts(items),
                        "skipped": [_skip(args, "out_of_range")]}
            return {"ok": False, "action": "remove", "code": "not_found", "status": 404,
                    "error": tpl.get("id_missing") or ""}
        rest = items[:idx] + items[idx + 1:]
        return {"ok": True, "action": "remove", "changed": True,
                "todos": rest, "counts": counts(rest)}
    return {"ok": False, "action": action, "code": "bad_op", "status": 400,
            "error": tpl.get("action_unknown") or ""}


def brief(p):
    """Summarize counts and the active item for the session header."""
    items = p.get("todos") or []
    c = counts(items)
    cur = [x for x in items if x.get("status") == "doing"]
    return {"total": c["total"], "done": c["done"], "doing": c["doing"],
            "pending": c["pending"],
            "current": (cur[0].get("text") if cur else ""),
            "items": [{"id": x.get("id"), "text": x.get("text"),
                       "status": x.get("status")} for x in items]}


def context(p):
    """Build the system message and the text, open and done fields for callers."""
    raw_todos = p.get("todos")
    items = _norm(raw_todos if isinstance(raw_todos, list) else [])
    c = counts(items)
    tpl = p.get("tpl") or {}
    if not items:
        return {"message": None, "text": "", "open": 0, "done": 0, "counts": c}
    head = tpl.get("heading") or ""
    rows = [tpl.get("row") or ""]
    lines = [head] if head else []
    for rec in items:
        lines.append(rows[0].format(id=rec["id"], status=rec["status"], text=rec["text"]) if rows[0] else
                     "%s [%s] %s" % (rec["id"], rec["status"], rec["text"]))
    if tpl.get("hint"):
        lines.append(tpl["hint"])
    text = "\n".join(lines)
    return {"message": {"role": "system", "content": text, "kind": "todo-context"},
            "text": text, "open": c["pending"] + c["doing"], "done": c["done"], "counts": c}
