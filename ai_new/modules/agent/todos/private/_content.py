"""Separate retrieval text from archived provider and Todo protocol bytes."""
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
    return join((item.get("name"), values(item.get("arguments"))))


def todo(item):
    return join([item.get("input"), *(operation(op) for op in item.get("tools", []))])


def decision(data):
    if not isinstance(data, dict):
        return ""
    if "decision" in data:
        return decision(data["decision"])
    if "done" in data:
        return values(data["done"].get("input")) if isinstance(data["done"], dict) else values(data["done"])
    if "todos" in data:
        return join(todo(t) for t in [*data["todos"], *(data.get("following") or [])])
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
        elif len(raw) <= 1800:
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
        if name == "memory" and isinstance(data.get("matches"), list):
            return join([*(values(hit.get("text")) for hit in data["matches"] if isinstance(hit, dict)),
                         *(row["user"] for row in data.get("user_leads", []))])
        if name == "context" and isinstance(data.get("match"), dict):
            return values(data["match"].get("text"))
        if name == "archive" and "text" in data:
            return values(data["text"])
    return values(data)


def sections(text, parts):
    start = 0
    for part in parts:
        end = start + part["length"]
        kind = part["kind"]
        hidden_receipt = kind == "evidence" and (not part.get("name") or part.get("archived"))
        if not hidden_receipt and kind not in ("pointer", "return_guide", "diagnostic", "previous_user"):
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


def receipt_text(name, raw):
    if name == "session_recall":
        try:
            data = contract.codec().loads(raw)
        except (ValueError, RecursionError):
            return raw
        if isinstance(data, dict) and isinstance(data.get("matches"), list):
            return join(join([row.get("user"), *(reply["text"] for reply in row.get("replies", []))])
                        for row in [*data["matches"], *data.get("user_leads", [])])
    return result(name, raw)


def tool_input(text, parts, calls, *, resolve=None):
    """Tools and Notes use the same unwrapped material from the current frame."""
    chunks = []
    for part, _, raw in sections(text, parts):
        if part["kind"] == "result":
            item = calls[part["slot"]]
            chunks.extend((operation(item), values(part.get("offered")), receipt_text(item["name"], raw)))
        elif part["kind"] == "evidence":
            item = part
            if part.get("argument_ref") and resolve:
                item = dict(part, arguments=contract.codec().loads(resolve(part["argument_ref"])))
            chunks.extend((operation(item), values(part.get("offered")), receipt_text(part["name"], raw)))
        else:
            chunks.append(raw)
    return join(chunks)


def memory_parts(turn, side, key, text):
    if side == "input":
        if key.endswith(".user"):
            parts = turn.get("input_map", {}).get("parts") or [dict(kind="input", length=len(text))]
            for part, start, raw in sections(text, parts):
                if not raw:
                    continue
                if part.get("speaker"):
                    yield start, raw, raw
                elif part["kind"] in ("result", "evidence"):
                    name = part["name"]
                    if name == "means" and not raw.lstrip().startswith("{"):
                        continue
                    yield start, raw, join((operation(part), values(part.get("offered")), receipt_text(name, raw)))
                else:
                    yield start, raw, raw
        elif key.endswith(".tool"):
            yield 0, text, result("", text)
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
