"""Use one trace per external request or event and one span per call.

Open and close spans and reconstruct the call tree by trace. A background thread appends
batches without blocking business operations. Configuration controls tracing and sampling.
"""
from __future__ import annotations

import contextvars
import itertools
import json
import queue
import threading
import time


_CUR = contextvars.ContextVar("trace_cur", default=None)
_SEQ = itertools.count(1)
_PEND = {}
_LOCK = threading.Lock()
_Q = queue.Queue(maxsize=50000)
_S = {"tag": "", "st": None, "enabled": True, "sample": 1.0, "dropped": 0, "thread": None}


def _now():
    return time.time()


def _new_id():
    return "%x-%s-%x" % (int(_now() * 1000), _S["tag"], next(_SEQ))


def _day(ts):
    return time.strftime("%Y%m%d", time.localtime(ts))


def _hour(ts):
    return time.strftime("%H", time.localtime(ts))


def _rel_for(ts):
    return "trace/%s/%s.jsonl" % (_day(ts), _hour(ts))


def _flush_loop():
    while True:
        batch = []
        try:
            line = _Q.get(timeout=0.5)
            batch.append(line)
            while len(batch) < 500:
                batch.append(_Q.get_nowait())
        except queue.Empty:
            pass
        if not batch:
            continue
        try:
            st = _S["st"]
            if st is None:
                continue
            rel = _rel_for(_now())
            st.dir("trace/" + _day(_now()))
            st.append_text(rel, "\n".join(batch) + "\n")
        except Exception:
            pass


def _ensure_thread():
    if _S["thread"] is not None:
        return
    th = threading.Thread(target=_flush_loop, name="trace-writer", daemon=True)
    th.start()
    _S["thread"] = th


def _fetch(hook):
    _ensure_thread()
    try:
        _Q.put_nowait(hook)
        return True
    except queue.Full:
        _S["dropped"] += 1
        return False


def _trace_ctx():
    return _CUR.get() or {}


def _route_attach(ctx, payload):
    """把外部带进来的 trace 身份装进当前上下文（HTTP 入口/跨通道注入用）。"""
    payload = payload or {}
    tid = str(payload.get("trace") or "")
    if tid:
        cur = _trace_ctx()
        _CUR.set({"trace": tid, "span": cur.get("span") or "",
                  "parent": cur.get("parent") or ""})
    return {"trace": tid}


def _route_open(ctx, payload):
    payload = payload or {}
    if not _S["enabled"]:
        return {"trace": "", "span": "", "parent": "", "off": True}
    cur = _trace_ctx()
    tid = str(payload.get("trace") or cur.get("trace") or _new_id())
    # 显式 parent（哪怕是空串）优先：调用方说了"我是根"，就不能再挂到残留上下文上
    parent = (str(payload.get("parent") or "")
              if "parent" in payload else str(cur.get("span") or ""))
    span = "%s-%d" % (_S["tag"], next(_SEQ))
    rec = {"trace": tid, "span": span, "parent": parent,
           "name": str(payload.get("name") or "")[:120],
           "caller": str(payload.get("caller") or cur.get("caller") or "")[:80],
           "start": _now(), "attrs": payload.get("attrs") or {}}
    with _LOCK:
        _PEND[span] = rec
    _CUR.set({"trace": tid, "span": span, "parent": parent,
              "caller": rec["caller"]})
    return {"trace": tid, "span": span, "parent": parent}


def _route_close(ctx, payload):
    payload = payload or {}
    if not _S["enabled"]:
        return {"written": False, "off": True}
    span = str(payload.get("span") or "")
    with _LOCK:
        rec = _PEND.pop(span, None)
    if not rec:
        return {"written": False, "missing": True}
    rec["status"] = str(payload.get("status") or "ok")[:24]
    rec["code"] = str(payload.get("code") or "")[:60]
    rec["dur_ms"] = round((_now() - float(rec.get("start") or 0)) * 1000.0, 2)
    extra = payload.get("attrs") or {}
    if isinstance(extra, dict) and extra:
        rec.setdefault("attrs", {})
        for k, v in list(extra.items())[:12]:
            rec["attrs"][str(k)[:40]] = (v if isinstance(v, (int, float, bool)) else str(v)[:200])
    _CUR.set({"trace": rec["trace"], "span": rec["parent"], "parent": ""})
    if _sampled(rec):
        lines = json.dumps(rec, ensure_ascii=False, sort_keys=True)
        _fetch(lines)
    return {"written": True, "dur_ms": rec["dur_ms"]}


def _sampled(rec):
    try:
        if _S["sample"] >= 1:
            return True
        return (int(str(rec.get("span") or "0").rsplit("-", 1)[-1]) % 1000) < int(_S["sample"] * 1000)
    except Exception:
        return True


def _read_day(date):
    rows = []
    st = _S["st"]
    if st is None:
        return rows
    rel = "trace/" + str(date)
    if not st.is_dir(rel):
        return rows
    for name in st.list_dir(rel):
        if not name.endswith(".jsonl"):
            continue
        try:
            text = st.read_text(rel + "/" + name) or ""
        except Exception:
            continue
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except Exception:
                continue
    return rows


def _route_get(ctx, payload):
    """按 trace 读回整棵树：先拿 span 清单，再由前端/调用方按 parent 组装。"""
    payload = payload or {}
    tid = str(payload.get("trace") or "")
    date = str(payload.get("date") or _day(_now()))
    rows = [r for r in _read_day(date) if r.get("trace") == tid]
    if not rows and not payload.get("date"):
        rows = [r for r in _read_day(_day(_now() - 86400)) if r.get("trace") == tid]
    rows.sort(key=lambda r: float(r.get("start") or 0))
    # 总时长按墙钟跨度算（最早开始到最晚结束）：一条 trace 可能有多个根，
    # 把根时长相加会把并行/多阶段当成串行，横轴也对不上。
    t0 = t1 = 0.0
    if rows:
        t0 = min(float(r.get("start") or 0) for r in rows)
        t1 = max(float(r.get("start") or 0) + float(r.get("dur_ms") or 0) / 1000.0
                 for r in rows)
    # spans[].start 是相对链路起点的毫秒偏移（D17 数值轴豁免），不是日历时间：
    # 统一用同一个 t0 折算，前端拿它画横轴；绝对发生时刻由 trace-list 的 start 承担。
    spans = []
    for r in rows:
        span = dict(r)
        span["start"] = round((float(r.get("start") or 0) - t0) * 1000.0, 3)
        spans.append(span)
    return {"trace": tid, "spans": spans, "count": len(rows),
            "total_ms": round(max(0.0, (t1 - t0) * 1000.0), 2)}


def _route_list(ctx, payload):
    payload = payload or {}
    date = str(payload.get("date") or _day(_now()))
    rows = _read_day(date)
    by = {}
    for r in rows:
        t = r.get("trace") or ""
        if not t:
            continue
        item = by.setdefault(t, {"trace": t, "spans": 0, "start": 1e18, "end": 0.0,
                                 "err": 0})
        item["spans"] += 1
        st = float(r.get("start") or 0)
        item["start"] = min(item["start"], st)
        item["end"] = max(item["end"], st + float(r.get("dur_ms") or 0) / 1000.0)
        if str(r.get("status") or "") not in ("ok", ""):
            item["err"] += 1
    for it in by.values():
        it["dur_ms"] = round(max(0.0, (it.pop("end") - it["start"]) * 1000.0), 2)
    # 页面口径是「慢请求排前面」：先按总耗时降序，耗时相同再按开始时间新的在前。
    items = sorted(by.values(), key=lambda x: (x["dur_ms"], x["start"]), reverse=True)
    limit = max(1, min(500, int(payload.get("limit") or 50)))
    # 排序仍用 epoch start（对外出参层再转 ISO）
    out_items = []
    for it in items[:limit]:
        row = dict(it)
        row["start"] = ctx.clock.iso_value(it.get("start"))
        out_items.append(row)
    return {"date": date, "total": len(items), "items": out_items}


def _route_slow(ctx, payload):
    payload = payload or {}
    date = str(payload.get("date") or _day(_now()))
    rows = _read_day(date)
    agg = {}
    updated_at = 0.0
    for r in rows:
        name = r.get("name") or ""
        if not name:
            continue
        start = float(r.get("start") or 0)
        updated_at = max(updated_at, start)
        a = agg.setdefault(name, {"name": name, "n": 0, "sum": 0.0, "max": 0.0,
                                  "err": 0, "vals": [], "samples": []})
        dur = float(r.get("dur_ms") or 0)
        a["n"] += 1
        a["sum"] += dur
        a["max"] = max(a["max"], dur)
        if str(r.get("status") or "") not in ("ok", ""):
            a["err"] += 1
        a["vals"].append(dur)
        a["samples"].append({"trace": r.get("trace") or "",
                             "start": r.get("start") or 0, "dur_ms": dur})
    items = []
    for a in agg.values():
        vals = sorted(a["vals"])
        n = len(vals)
        # 代表链路：该阶段最近的几条，供堆叠列表点开进 trace 详情
        samples = sorted(a["samples"], key=lambda s: s["start"], reverse=True)[:5]
        items.append({"name": a["name"], "n": n,
                      "avg_ms": round(a["sum"] / n, 2), "max_ms": round(a["max"], 2),
                      "p50_ms": round(vals[int(n * 0.5) - 1] if n >= 2 else vals[0], 2),
                      "p95_ms": round(vals[min(n - 1, int(n * 0.95))], 2),
                      "err": a["err"], "samples": samples})
    items.sort(key=lambda x: x["p95_ms"], reverse=True)
    # 堆叠列表不截断：默认给足 200 条，行数受源数据量约束；前端全部可展开
    limit = max(1, min(500, int(payload.get("limit") or 200)))
    out_items = []
    for it in items[:limit]:
        row = dict(it)
        row["samples"] = [dict(s) for s in it["samples"]]
        out_items.append(row)
    return {"date": date, "items": out_items, "spans": len(rows),
            "updated_at": ctx.clock.iso_value(updated_at) if updated_at else None}


def _route_recent(ctx, payload):
    """最近的 span 流（按开始时间倒序）：name 前缀过滤，供运行记录这类"系统做了什么"的呈现。"""
    payload = payload or {}
    date = str(payload.get("date") or _day(_now()))
    prefix = str(payload.get("prefix") or "")
    rows = _read_day(date)
    if prefix:
        rows = [r for r in rows if str(r.get("name") or "").startswith(prefix)]
    rows.sort(key=lambda r: float(r.get("start") or 0), reverse=True)
    limit = max(1, min(500, int(payload.get("limit") or 50)))
    return {"date": date, "total": len(rows), "items": rows[:limit]}


def setup(ctx):
    _S["tag"] = str(id(_S) % 99991)
    _S["st"] = ctx.storage.own(__file__)
    cfg = {}
    try:
        cfg = ctx.cfg.get("trace") or {}
    except Exception:
        cfg = {}
    _S["enabled"] = bool(cfg.get("enabled", True))
    try:
        _S["sample"] = float(cfg.get("sample") or 1.0)
    except Exception:
        _S["sample"] = 1.0
    _ensure_thread()
    ctx.api.register("trace.attach", _route_attach, module="trace")
    ctx.api.register("trace.open", _route_open, module="trace")
    ctx.api.register("trace.close", _route_close, module="trace")
    ctx.api.register("trace.get", _route_get, module="trace")
    ctx.api.register("trace.list", _route_list, module="trace")
    ctx.api.register("trace.recent", _route_recent, module="trace")
    ctx.api.register("trace.slow", _route_slow, module="trace")
    return True
