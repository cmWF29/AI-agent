"""Define the structured working memory contract for semantic compression on each turn.

Normalize, merge and render the compressor's state without disk access, model calls or clock reads.
The compressor owns semantic fidelity. The system does no entity-level semantic adjudication.
"""
from __future__ import annotations

ENTRY_KINDS = ("facts", "decisions", "artifacts", "open", "conflicts")
FALLBACK_MARK = "Compression encountered an error. This snapshot may omit recent material."

def empty(p=None):
    """空工作记忆；时间由调用方给，纯函数不取时钟。"""
    p = p or {}
    return {"version": 1, "facts": [], "decisions": [], "artifacts": [],
            "open": [], "conflicts": [], "fallback": False,
            "updated_at": p.get("now") or ""}


def _text(value):
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()
    return str(value).strip()


def _source(value):
    """来源定型：字符串原样；dict 只留可复核字段，避免把隐藏载荷带进提示词。"""
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, dict):
        out = {}
        for k in ("kind", "path", "call", "seq", "ticket", "exit_code", "bytes"):
            if value.get(k) not in (None, ""):
                out[k] = value.get(k)
        return out
    return ""


def _items(value, keys):
    out = []
    for item in value if isinstance(value, list) else []:
        if isinstance(item, str):
            text = item.strip()
            if text:
                out.append({"text": text})
            continue
        if not isinstance(item, dict):
            continue
        rec = {}
        for k in keys:
            if item.get(k) not in (None, ""):
                rec[k] = item.get(k)
        if rec.get("text") or rec.get("path") or rec.get("key"):
            out.append(rec)
    return out


def normalize(p):
    """把模型输出钉死到契约：只收已知列表，空值丢弃，来源保留可复核字段。"""
    raw = p.get("state") if isinstance(p.get("state"), dict) else (p or {})
    state = empty({"now": p.get("now")})
    state["facts"] = _items(raw.get("facts"), ("id", "text", "status", "source", "evidence"))
    state["decisions"] = _items(raw.get("decisions"), ("text", "source", "status"))
    state["artifacts"] = _items(raw.get("artifacts"), ("path", "bytes", "source"))
    state["open"] = [x["text"] for x in _items(raw.get("open"), ("text",))
                     if x.get("text")]
    state["conflicts"] = _items(raw.get("conflicts"), ("key", "text", "old", "new", "source"))
    state["fallback"] = bool(raw.get("fallback"))
    for rec in state["facts"] + state["decisions"] + state["artifacts"] + state["conflicts"]:
        if isinstance(rec.get("source"), dict):
            rec["source"] = _source(rec["source"])
    return state


def render(p):
    """渲染成角色可读的“工作记忆”；不叫摘要，不暴露压缩者。"""
    state = normalize({"state": p.get("memory") or {}})
    if not any(state.get(k) for k in ENTRY_KINDS):
        return {"text": ""}
    lines = []
    # 兜底态必须自称兜底：调用方要能一眼看出这批事实来自 fallback，不是常规压缩结果。
    if state.get("fallback"):
        lines.append(FALLBACK_MARK)
    lines.append("## Working memory (reported information, sources where available)")
    for title, key in (("Claims", "facts"), ("Decisions", "decisions"),
                       ("Artifacts", "artifacts"), ("Open questions", "open"),
                       ("Conflicts", "conflicts")):
        items = state.get(key) or []
        if not items:
            continue
        lines.append("### " + title)
        for i, item in enumerate(items, 1):
            if isinstance(item, str):
                lines.append("- " + item)
                continue
            label = item.get("id") or ("%s%d" % (key[0].upper(), i))
            if key == "conflicts":
                text = str(item.get("text") or "")
                if "old" in item or "new" in item:
                    text += f" {item.get('old', '')} → {item.get('new', '')}"
                text = " ".join(filter(None, (str(item.get("key") or ""), text.strip())))
            else:
                text = str(item.get("text") or item.get("path") or item.get("key") or "")
            if item.get("status"):
                text += " (status %s)" % item["status"]
            if item.get("bytes") not in (None, ""):
                text += " (%s B)" % item.get("bytes")
            src = item.get("source") or ""
            if isinstance(src, dict):
                src = " · ".join("%s=%s" % (k, v) for k, v in src.items())
            evidence = item.get("evidence") or ""
            if isinstance(evidence, dict):
                evidence = " · ".join("%s=%s" % (k, v) for k, v in evidence.items())
            tail = ""
            if evidence:
                tail += " (evidence %s)" % evidence
            if src:
                tail += " (source %s)" % src
            lines.append("- [%s] %s%s" % (label, text, tail))
    return {"text": "\n".join(lines).strip()}


def chunk(p):
    """按字符预算切轮次，仅切消息边界，不丢消息；用于压缩者分块而非截断事实。"""
    limit = max(int(p.get("limit") or 1), 1)
    items = list(p.get("messages") or [])
    out, cur, size = [], [], 0
    for msg in items:
        text = _text((msg or {}).get("content") if isinstance(msg, dict) else msg)
        n = len(text)
        if cur and size + n > limit:
            out.append(cur)
            cur, size = [], 0
        cur.append(msg)
        size += n
    if cur:
        out.append(cur)
    return {"chunks": out}
