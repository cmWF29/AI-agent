"""Split and merge active and archived session segments, compact inline payloads and search cold storage.

Keep recent context small enough to load every turn while preserving a complete
audit history for troubleshooting. Configuration specifies the split criteria and
defines the path template once. Pure functions access neither disk nor clock.
"""
from __future__ import annotations


def archive_path(p):
    """冷存档落盘路径：模板由调用方给出，本函数只填 id/seq。

    模板坏掉返回空串，让调用方显式失败——存档路径算错会把文件写到别的会话下。
    """
    tpl = str(p.get("tpl") or "")
    if not tpl:
        return ""
    try:
        return tpl.format(id=str(p.get("id") or ""), seq="%04d" % int(p.get("seq") or 0))
    except (KeyError, IndexError, ValueError):
        return ""


def _weight(m):
    """一条消息的体量：正文 + 工具调用参数。报文指针已不含正文，不再单独计。"""
    if not isinstance(m, dict):
        return len(str(m))
    return len(str(m.get("content") or "")) + len(str(m.get("tool_calls") or ""))


def archive_split(p):
    """按条数上限与字节上限切分：最近消息留活跃段，更早的整段移入冷存档。

    两个上限都必须是显式正整数：缺失/非正数等于"永不归档"，会话会一路涨到读不动，
    所以这里返回 config_invalid 让调用点报配置错误，而不是静默跳过。
    """
    rec = dict(p.get("rec") or {})
    try:
        keep = int(p.get("keep"))
        cap = int(p.get("max_bytes"))
    except (TypeError, ValueError):
        # 私有层不写业务文案：只回机器可判的 reason，措辞由调用方按模板给
        return {"ok": False, "code": "config_invalid", "reason": "not_int",
                "detail": "%r/%r" % (p.get("keep"), p.get("max_bytes"))}
    if keep <= 0 or cap <= 0:
        return {"ok": False, "code": "config_invalid", "reason": "not_positive",
                "detail": "%r/%r" % (keep, cap)}
    msgs = list(rec.get("messages") or [])
    if not msgs:
        return {"ok": True, "rec": rec, "cold": [], "moved": 0}
    weights = [_weight(m) for m in msgs]
    suffix = [0] * (len(msgs) + 1)
    for i in range(len(msgs) - 1, -1, -1):
        suffix[i] = suffix[i + 1] + weights[i]
    cut = max(0, len(msgs) - keep)
    # 尾部仍超过字节上限就继续往前挪；至少要留最后一条，活跃段不能空
    while cut < len(msgs) - 1 and suffix[cut] > cap:
        cut += 1
    if cut <= 0:
        return {"ok": True, "rec": rec, "cold": [], "moved": 0}
    cold_msgs, active = msgs[:cut], msgs[cut:]
    meta = dict(rec.get("meta") or {})
    arc = dict(meta.get("archive") or {})
    segs = [s for s in (arc.get("segments") or []) if isinstance(s, dict)]
    seq = max([int(s.get("seq") or 0) for s in segs] + [0]) + 1
    path = archive_path({"tpl": p.get("arc_tpl"), "id": rec.get("id"), "seq": seq})
    if not path:
        return {"ok": False, "code": "config_invalid", "reason": "no_template"}
    seg = {"id": str(rec.get("id") or ""), "seq": seq, "kind": "archive",
           "count": len(cold_msgs),
           "from": str((cold_msgs[0] or {}).get("at") or ""),
           "to": str((cold_msgs[-1] or {}).get("at") or ""),
           "at": str(p.get("now") or ""),
           "messages": cold_msgs}
    segs.append({"seq": seq, "path": path, "count": len(cold_msgs),
                 "from": seg["from"], "to": seg["to"]})
    arc["segments"] = segs
    arc["moved"] = int(arc.get("moved") or 0) + len(cold_msgs)
    meta["archive"] = arc
    rec["meta"] = meta
    rec["messages"] = active
    return {"ok": True, "rec": rec, "cold": [{"path": path, "value": seg}],
            "moved": len(cold_msgs)}


def wire_strip(p):
    """内联报文瘦身：把消息里的 request/response 正文换成指针摘要。

    旧版本把每轮完整上游报文写进会话 YAML，单个 40 万字符的响应 × 上百轮就是
    26MB；这些正文在 wire/<sid>/*.jsonl 另有副本，记录里只该留定位与长度。
    """
    rec = dict(p.get("rec") or {})
    msgs = rec.get("messages")
    if not isinstance(msgs, list):
        return {"rec": rec, "stripped": 0}
    out, stripped = [], 0
    for m in msgs:
        w = (m or {}).get("wire") if isinstance(m, dict) else None
        if isinstance(w, dict) and ("request" in w or "response" in w):
            m = dict(m)
            m["wire"] = {"id": str(w.get("id") or ""), "ref": str(w.get("ref") or ""),
                         "url": str(w.get("url") or ""),
                         "method": str(w.get("method") or "POST"),
                         "model": str(w.get("model") or ""),
                         "status": w.get("status"), "stream": bool(w.get("stream")),
                         "req_len": len(str(w.get("request") or "")),
                         "res_len": len(str(w.get("response") or "")),
                         "archived": True}
            stripped += 1
        out.append(m)
    if stripped:
        rec["messages"] = out
    return {"rec": rec, "stripped": stripped}


def identity(message):
    """Keep the provenance of an excerpt even if its invocation lies outside the excerpt."""
    fields = {key: message[key] for key in ("practice", "name", "tool_call_id", "call_ids") if key in message}
    ids = [c["id"] for c in message.get("tool_calls") or [] if isinstance(c, dict) and c.get("id")]
    if ids:
        fields["call_ids"] = ids
    return fields


def archive_hits(p):
    """冷段关键词检索：返回与 session_recall 同形的命中片段。

    index 是段内序号，调用方拼上段的起始偏移即可与完整序列对齐；只回片段不回全文，
    避免一次检索把整段 26MB 历史拉进上下文。
    """
    query = str(p.get("query") or "").lower()
    if not query:
        return {"hits": [], "matched": 0, "scanned": 0}
    try:
        limit = max(1, int(p.get("limit") or 8))
        budget = max(200, int(p.get("budget") or 4200))
    except (TypeError, ValueError):
        return {"hits": [], "matched": 0, "scanned": 0}
    msgs = list(p.get("messages") or [])
    hits, matched, used = [], 0, 0
    for i, m in enumerate(msgs):
        if not isinstance(m, dict):
            continue
        text = str(m.get("content") or "")
        if m.get("tool_calls"):
            text += "\n" + str(m.get("tool_calls"))
        pos = text.lower().find(query)
        if pos < 0:
            continue
        matched += 1
        if len(hits) >= limit:
            continue
        start = max(0, pos - 120)
        excerpt = ("..." if start else "") + text[start:start + 360]
        if start + 360 < len(text):
            excerpt += "..."
        if used + len(excerpt) > budget:
            break
        used += len(excerpt)
        hits.append({"index": i, "role": m.get("role") or "", **identity(m),
                     "kind": m.get("kind") or "", "at": m.get("at") or "",
                     "content": excerpt})
    return {"hits": hits, "matched": matched, "scanned": len(msgs)}
