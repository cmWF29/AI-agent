"""频道纯函数：拆行、拼消息、取窗口、算游标。不碰盘、不取时间。"""
from __future__ import annotations


def split(p):
    return {"lines": [line for line in (p.get("text") or "").splitlines() if line.strip()]}


def make(p):
    rows = p.get("rows") or []
    channel = p.get("channel") or "default"
    # 序号由调用方原子发号后传入；兜底按盘上最大号 +1。
    # 绝不能用 len(rows)+1：并发两次读到同一长度会重号，删行或分页后也会重号。
    seq = int(p.get("seq") or 0)
    if seq <= 0:
        seq = max([int(r.get("seq") or 0) for r in rows if isinstance(r, dict)] or [0]) + 1
    return {"id": "%s-%06d" % (channel, seq), "seq": seq, "channel": channel,
            "role": p.get("role") or "user", "content": p.get("content") or "",
            "ts": int(p.get("ts") or 0), "meta": p.get("meta") or {}}


def _int_field(raw):
    """宽松转 int：非数字返回 None 由调用方转结构化 400，不再让 ValueError 变 500。"""
    if raw is None or isinstance(raw, bool):
        return None
    try:
        return int(str(raw).strip())
    except (TypeError, ValueError):
        return None


def tail(p):
    rows = [r for r in (p.get("rows") or []) if isinstance(r, dict)]
    raw = p.get("limit")
    default_limit = int(p.get("default_limit"))
    max_limit = int(p.get("max_limit"))
    n_raw = default_limit if raw is None else _int_field(raw)
    if n_raw is None:
        return {"ok": False, "code": "bad_limit", "status": 400}
    n = max(1, min(n_raw, max_limit))
    return {"channel": p.get("channel") or "default",
            "cursor": rows[-1]["seq"] if rows else 0,
            "messages": [{"role": r.get("role"), "content": r.get("content")} for r in rows[-n:]]}


def since(p):
    after = _int_field(p.get("cursor") or 0)
    if after is None:
        return {"ok": False, "code": "bad_cursor", "status": 400}
    rows = [r for r in (p.get("rows") or []) if isinstance(r, dict) and int(r.get("seq") or 0) > after]
    return {"items": rows, "cursor": rows[-1]["seq"] if rows else after}


def channels(p):
    out = []
    for row in p.get("rows") or []:
        name = str(row.get("path") or "").rsplit("/", 1)[-1]
        if name.endswith(".jsonl"):
            name = name[:-6]
        lines = [x for x in (row.get("text") or "").splitlines() if x.strip()]
        out.append({"channel": name, "count": len(lines), "last_ts": None})
    return {"channels": out}
