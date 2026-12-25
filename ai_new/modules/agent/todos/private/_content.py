"""Separate retrieval text from archived provider and Todo protocol bytes."""

from hive_policy import policy
import re

from . import _contract as contract


def join(values):
    return "\n".join(x for x in values if x and x.strip())


def values(value):
    if isinstance(value, dict):
        return join(values(x) for x in value.values())
    if isinstance(value, list):
        return join(values(x) for x in value)
    if value is None:
        return ""
    return value if isinstance(value, str) else contract.codec().dumps(value, ensure_ascii=False)


def operation(item):
    if item.get("continued_from"):
        return "next_page"
    return join((item.get("name"), values(item.get("arguments"))))


def todo(item):
    return join([values(item.get("input")), *(operation(op) for op in item.get("tools", []))])


def decision(data):
    if not isinstance(data, dict):
        return ""
    if "decision" in data:
        return decision(data["decision"])
    if "done" in data:
        return values(data["done"].get("input")) if isinstance(data["done"], dict) else values(data["done"])
    if "todos" in data:
        rows = [*data["todos"], *(data.get("following") or [])]
        return join(todo(t) for t in rows)
    if isinstance(data.get("here"), list):
        return join(operation(op) for op in data["here"])
    if "input" in data:
        return todo(data)
    return values(data)


_TOKEN = re.compile(r'"(?:[^"\\]|\\.)*"|-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?|true|false')


def value_spans(raw):
    for match in _TOKEN.finditer(raw):
        start, end = match.span()
        if re.compile(r"\s*:").match(raw, end):
            continue
        try:
            value = contract.codec().loads(match[0])
        except ValueError:
            continue
        yield start, end, values(value)


def evidence(turn, side, key, text, split):
    for base, raw, clean in memory_parts(turn, side, key, text):
        if not clean.strip():
            continue
        if raw == clean or (raw and clean.endswith("\n" + raw)):
            prefix = clean[:len(clean) - len(raw)]
            for start, fragment in split(raw):
                yield base + start, fragment, prefix + fragment
        elif len(raw) > policy.recall.passage_chars and raw == contract.codec().dumps(clean, ensure_ascii=False)[1:-1]:
            for start, fragment in split(raw):
                yield base + start, fragment, fragment
        elif len(raw) <= policy.recall.passage_chars:
            yield base, raw, clean
        else:
            spans = [(a, b, v) for a, b, v in value_spans(raw) if v and v in clean]
            cursor = 0
            for start, fragment in split(raw):
                end = start + len(fragment)
                while cursor < len(spans) and spans[cursor][1] <= start:
                    cursor += 1
                items = []
                for i in range(cursor, len(spans)):
                    a, b, value = spans[i]
                    if a >= end:
                        break
                    items.append(value if start <= a and b <= end else raw[max(start, a):min(end, b)])
                if items:
                    yield base + start, fragment, join(items)


def result(name, body):
    if name == "means" and not body.lstrip().startswith("{"):
        return ""
    try:
        data = contract.codec().loads(body)
    except (ValueError, RecursionError):
        return body
    if isinstance(data, dict):
        if name == "means":
            return join((values(data.get("error")), values(data.get("discoverable")),
                         values(data.get("available")), values(data.get("matches"))))
    return values(data)


def sections(text, parts):
    start = 0
    for part in parts:
        end = start + part["length"]
        kind = part["kind"]
        hidden_receipt = kind == "evidence" and (not part.get("name") or part.get("archived"))
        if not hidden_receipt and kind not in ("pointer", "return_guide", "prior_call", "diagnostic", "previous_user", "memory_quote"):
            raw = text[start:end]
            left = part.get("prefix", 0)
            right = len(raw) - part.get("suffix", 0)
            if "prefix" not in part:
                if kind == "input":
                    for label in ("User input", "Current user input", "Parent assignment"):
                        header, tail = f"[{label}]\n", f"\n[End of {label}]"
                        if raw.startswith(header):
                            left = len(header)
                            if raw.endswith(tail):
                                right -= len(tail)
                            break
                elif kind in ("received", "done", "result", "assignment") and raw.startswith("\n\n["):
                    pos = raw.find("]\n")
                    if pos >= 0:
                        left = pos + 2
            yield part, start + left, raw[left:right]
        start = end


def replayed_input(turn, part):
    if part.get("speaker"):
        return True
    previous = turn.get("previous_in_frame")
    kind = part["kind"]
    if kind in ("input", "received"):
        return bool(previous) or turn.get("input_kind") in ("resume", "retry")
    if previous and part.get("number") and part["number"] < previous:
        return True
    if kind not in ("result", "evidence") or part.get("ok") is False:
        return False
    if part["name"] in ("memory", "session_recall", "archive"):
        return True
    return part["name"] == "context" and part.get("arguments", {}).get("action") in ("match", "read")


def assignment_text(part, raw):
    if part.get("authored"):
        return join(raw[s["start"]:s["start"]+s["length"]] for s in part["authored"])
    if part["kind"] != "assignment" and not (part["kind"] == "input" and part.get("number")):
        return raw
    if not raw.startswith("[goal]\n"):
        return raw
    remainder = raw[len("[goal]\n"):]
    fields = []
    for key in ("context", "constraints", "expected_output"):
        before, marker, remainder = remainder.partition(f"\n[{key}]\n")
        if not marker:
            return raw
        fields.append(before)
    return join([*fields, remainder])


def tool_input(text, parts, calls, *, resolve=None):
    """Read only assignments, authored replies and submitted calls. Never parse a receipt body."""
    chunks = []
    offset = 0
    for part in parts:
        start, offset = offset, offset + part["length"]
        kind = part["kind"]
        if kind == "result":
            chunks.append(operation(calls[part["slot"]]))
        elif kind == "evidence" and part.get("name"):
            item = part
            if part.get("argument_ref") and resolve:
                item = dict(part, arguments=contract.codec().loads(resolve(part["argument_ref"])))
            chunks.append(operation(item))
        elif kind in ("input", "assignment", "done", "received"):
            left = start + part.get("prefix", 0)
            end = offset - part.get("suffix", 0)
            if kind in ("done", "received") and part.get("authored_chars") is not None:
                end = min(end, left + part["authored_chars"])
            chunks.append(assignment_text(part, text[left:end]))
    return join(chunks)


def assignment_page(raw):
    try:
        page = contract.codec().loads(raw)
    except (ValueError, RecursionError):
        return
    if not isinstance(page, dict) or page.get("source") != "current_assignment":
        return
    body = page.get("text")
    if not isinstance(body, str) or not body:
        return
    for token in _TOKEN.finditer(raw):
        if token[0] == '"text"' and (value := re.compile(r'\s*:\s*').match(raw, token.end())):
            span = _TOKEN.match(raw, value.end())
            if span and contract.codec().loads(span[0]) == body:
                yield span.start() + 1, span[0][1:-1], body
            return


def memory_parts(turn, side, key, text):
    if side == "input":
        mapping = turn.get("input_map", {})
        mapped = mapping.get("message_parts", {}).get(key)
        if mapped is not None or key.endswith(".user"):
            parts = mapped if mapped is not None else mapping.get("parts") or [dict(kind="input", length=len(text))]
            for part, start, raw in sections(text, parts):
                if part["kind"] == "result" and part.get("name") == "archive" and part.get("ok"):
                    for offset, fragment, clean in assignment_page(raw):
                        yield start + offset, fragment, clean
                    continue
                if not raw or replayed_input(turn, part):
                    continue
                if part["kind"] in ("result", "evidence"):
                    name = part["name"]
                    if name == "means" and not raw.lstrip().startswith("{"):
                        continue
                    yield start, raw, join((operation(part), values(part.get("offered")), result(name, raw)))
                else:
                    if part["kind"] in ("done", "received") and part.get("authored_chars") is not None:
                        raw = raw[:part["authored_chars"]]
                    if part.get("authored"):
                        for span in part["authored"]:
                            offset = span["start"]
                            segment = raw[offset:offset+span["length"]]
                            if segment:
                                yield start + offset, segment, segment
                    elif raw:
                        yield start, raw, assignment_text(part, raw)
        elif key.endswith(".tool"):
            section = turn.get("input_map", {}).get("tool_parts", {}).get(key)
            if section:
                yield from memory_parts(dict(turn, input_map={"parts": [section]}), "input", "messages.1.user", text)
            else:
                yield 0, text, result("", text)
        return
    if turn.get("operation") == "text":
        yield 0, text, text
        return
    if key.endswith(".name"):
        if text not in ("todo", "done"):
            yield 0, text, text
        return
    try:
        data = contract.codec().loads(text)
    except (ValueError, RecursionError):
        clean = join(v for _, _, v in value_spans(text)) if text.lstrip().startswith(("{", "[")) else text
        yield 0, text, clean or text
        return
    try:
        if ".arguments." in key and not key.endswith((".todo", ".done")):
            clean = values(data)
        elif isinstance(data, dict):
            clean = decision(data)
        else:
            clean = values(data)
    except (ValueError, AttributeError, TypeError, RecursionError):
        clean = values(data)
    yield 0, text, clean
