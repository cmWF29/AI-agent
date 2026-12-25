"""Model-written practice summaries, cached per ticket journal.

The embedding model only turns these summaries into vectors. Summaries come from
the ticket's own chat model through ``llm.chat``; when no summary profile is
configured, or the model fails, callers fall back to the deterministic digest.
"""

from hive_policy import policy

from . import _content as content
from . import _contract as contract

VERSION = 1
MODULE = "agent/logs"
_NONE_WORDS = {"none", "n/a", "na", "null", "-", "无", "（无）", "(none)", "(无)"}


def profile(ctx):
    cfg = ctx.cfg.get("todos") or {}
    name = cfg.get("summary_profile")
    return name.strip() if isinstance(name, str) and name.strip() else None


def store_path(uid):
    return f"summaries/{uid}.yaml"


def _window():
    from . import _context
    return _context


def fingerprint(ctx, material_text):
    system = contract.text("summary", "system", chars=policy.recall.summary_chars)
    body = f"v{VERSION}\n{system}\n{material_text}"
    return _window().call(ctx, "codec.digest", text=body, algorithm="sha256")["hex"]


def compact(value):
    return content.compact(value)


def _read(ctx, uid):
    row = _window().call(ctx, "store.read", module=MODULE, path=store_path(uid))
    value = row.get("value") if isinstance(row, dict) else None
    return value if isinstance(value, dict) else None


def row(ctx, uid, number):
    value = _read(ctx, uid)
    if not isinstance(value, dict) or value.get("version") != VERSION:
        return None
    rows = value.get("rows")
    if not isinstance(rows, dict):
        return None
    item = rows.get(str(number))
    return item if isinstance(item, dict) else None


SCHEMA = dict(type="object", properties=dict(durable=dict(type="boolean"), task=dict(type="string"),
                                             outcome=dict(type="string")),
              required=["durable", "task", "outcome"], additionalProperties=False)


def _clean(value, limit):
    if value is None:
        return None
    value = compact(value).strip('"“”').strip()
    if value.lower() in _NONE_WORDS:
        return ""
    return content.clip(value, limit)


def parse(ctx, text, limit):
    """Return (durable, task, outcome). A missing field stays None so that side keeps its fallback."""
    raw = str(text).strip()
    if raw.startswith("```"):
        raw = raw.strip("`").strip()
        if raw.lower().startswith("json"):
            raw = raw[4:].strip()
    if raw.startswith("<think>"):
        end = raw.find("</think>")
        if end >= 0:
            raw = raw[end + len("</think>"):].strip()
    if raw.startswith("{"):
        decoded = _window().call(ctx, "codec.json_decode", text=raw)
        value = decoded.get("value") if isinstance(decoded, dict) else None
        if isinstance(value, dict) and any(key in value for key in ("durable", "task", "outcome")):
            durable = value.get("durable") if isinstance(value.get("durable"), bool) else None
            task = value.get("task")
            outcome = value.get("outcome")
            task = _clean(task, limit) if isinstance(task, str) else None
            outcome = _clean(outcome, limit) if isinstance(outcome, str) else None
            if durable is False:
                return False, "", ""
            return bool(durable) if durable is not None else bool(task or outcome), task, outcome
    task = outcome = None
    plain = []
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        name, sep, rest = line.partition(":")
        label = name.strip().strip("*#>- ").strip().upper() if sep else ""
        if label == "TASK":
            task = compact(rest)
        elif label in ("OUTCOME", "RESULT"):
            outcome = compact(rest)
        elif task is None and outcome is None:
            plain.append(line)
        elif outcome is not None:
            outcome = compact(outcome + " " + line)
        elif task is not None:
            outcome = compact((outcome or "") + " " + line)
    if task is None and outcome is None:
        outcome = compact(" ".join(plain) or raw)
    task, outcome = _clean(task, limit), _clean(outcome, limit)
    return bool(task or outcome), task, outcome


async def request(ctx, profile_name, turn, material_text):
    system = contract.text("summary", "system", chars=policy.recall.summary_chars)
    user = contract.text("summary", "user", number=str(turn.get("practice_id", "")),
                         status=str(turn.get("status", "")), material=material_text)
    payload = dict(llm_profile=profile_name,
                   response_format=dict(type="json_schema", json_schema=dict(schema=SCHEMA)),
                   messages=[dict(role="system", content=system), dict(role="user", content=user)])
    try:
        result = await ctx.api.acall("llm.chat", payload, caller=None)
    except Exception:
        return None
    if not isinstance(result, dict) or result.get("ok") is False:
        return None
    text = result.get("content")
    if not isinstance(text, str) or not text.strip():
        return None
    return text


def _save(ctx, uid, value):
    window = _window()
    path = store_path(uid)
    old = window.call(ctx, "store.read", module=MODULE, path=path).get("value")
    for _ in range(policy.recall.summary_attempts):
        result = ctx.api.call("store.cas", dict(module=MODULE, path=path, expected=old, value=value), caller=None)
        if result.get("ok"):
            return True
        if not result.get("conflict"):
            return False
        old = result.get("current")
        other = old if isinstance(old, dict) else {}
        if other.get("version") == VERSION and isinstance(other.get("rows"), dict):
            merged = dict(other["rows"])
            merged.update(value["rows"])
            value = dict(value, rows=merged)
    return False


async def ensure(ctx, rec, trace=None):
    """Summarize completed practices changed since the cached journal revision."""
    name = profile(ctx)
    log = getattr(rec.get("practices"), "log", None)
    if not name or log is None:
        return
    value = _read(ctx, log.uid)
    if (not isinstance(value, dict) or value.get("version") != VERSION
            or not isinstance(value.get("revision"), int) or value["revision"] > log.revision):
        value = dict(version=VERSION, revision=0, rows={})
    stats = dict(generated=0, cached=0, failed=0)
    old_revision = value["revision"]
    if old_revision != log.revision:
        window = _window()
        changes = log.changes("practice", old_revision)
        rows = dict(value.get("rows") or {})
        limit = policy.recall.summary_chars
        for number, turn in changes.items():
            if not turn.get("input_ref") or turn.get("status") != "done":
                continue
            parts = window.experience(ctx, rec["id"], turn)
            records = content.digests(turn, parts, policy.recall.digest_chars)
            material_text = content.material(turn, parts, records, policy.recall.summary_material,
                                             policy.recall.summary_receipt_chars)
            key = fingerprint(ctx, material_text)
            current = rows.get(str(number))
            if isinstance(current, dict) and current.get("hash") == key:
                stats["cached"] += 1
                continue
            text = await request(ctx, name, turn, material_text)
            if text is None:
                stats["failed"] += 1
                rows[str(number)] = dict(hash=key, task=None, outcome=None, error="unavailable")
                continue
            durable, task, outcome = parse(ctx, text, limit)
            rows[str(number)] = dict(hash=key, durable=durable, task=task, outcome=outcome)
            stats["generated"] += 1
        _save(ctx, log.uid, dict(version=VERSION, revision=log.revision, rows=rows))
    if trace is not None:
        trace["summaries"] = stats