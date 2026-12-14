"""Index original and compressed sizes, algorithms, timestamps and checksums.

Archive stores index.json in its own data directory. Each key is the
original absolute path. Compression skips existing entries for idempotency.

The index supports accounting and monitoring and can be rebuilt from compressed streams in their respective data directories.
"""
from __future__ import annotations

from . import _policy

INDEX_FILE = "index.json"
VERSION = 1


def _empty():
    return {"version": VERSION, "records": {}}


def load(md):
    """读索引；文件缺失 / 损坏时按空台账收口，不把坏盘静默当成空库之外的状态。"""
    if not md.exists(INDEX_FILE):
        return _empty()
    raw = md.read_text(INDEX_FILE)
    out = md.ctx.codec.json_decode(raw or "{}")
    if not out.get("ok"):
        raise ValueError("压缩索引损坏: %s" % out.get("error"))
    body = out["value"] or {}
    records = body.get("records")
    if not isinstance(records, dict):
        return _empty()
    return {"version": body.get("version") or VERSION, "records": records}


def save(md, index):
    md.json_write(INDEX_FILE, {"version": index.get("version") or VERSION,
                                "records": index.get("records") or {}})


def upsert(md, record):
    """登记一条压缩记录；返回写入后的整份索引。"""
    index = load(md)
    index["records"][record["original"]] = record
    save(md, index)
    return index


def get(index, original):
    return (index.get("records") or {}).get(original)


def all_records(index):
    return list((index.get("records") or {}).values())


def remove(md, original):
    index = load(md)
    if index["records"].pop(original, None) is not None:
        save(md, index)
    return index


def query(index, category=None, older_than=None, limit=None, now_ts=None):
    """只读查询：按类别 / 年龄过滤，按压缩时间倒序，截断 limit。

    older_than 单位为天；返回条目带 ``status``：``archived`` 已压缩、``raw`` 未压缩。
    """
    records = all_records(index)
    days = float(older_than) if older_than is not None else None
    rows = []
    for rec in records:
        if category and rec.get("category") != category:
            continue
        if days is not None and now_ts is not None:
            created_ts = float(rec.get("created_ts") or 0)
            if created_ts and now_ts - created_ts < days * _policy.SECONDS_PER_DAY:
                continue
        rows.append(rec)
    rows.sort(key=lambda r: r.get("created") or "", reverse=True)
    if limit is not None:
        rows = rows[:int(limit)]
    return rows


def stats(index):
    """聚合观测：条数、原始 / 压缩字节、节省空间、按类别拆分。"""
    records = all_records(index)
    by_category: dict = {}
    orig_total = comp_total = 0
    for rec in records:
        cat = rec.get("category") or "unknown"
        bucket = by_category.setdefault(cat, {"count": 0, "orig_bytes": 0, "comp_bytes": 0})
        bucket["count"] += 1
        bucket["orig_bytes"] += int(rec.get("orig_size") or 0)
        bucket["comp_bytes"] += int(rec.get("comp_size") or 0)
        orig_total += int(rec.get("orig_size") or 0)
        comp_total += int(rec.get("comp_size") or 0)
    saved = orig_total - comp_total
    ratio = (comp_total / orig_total) if orig_total else 0.0
    return {
        "count": len(records),
        "orig_bytes": orig_total,
        "comp_bytes": comp_total,
        "saved_bytes": saved,
        "compression_ratio": round(ratio, 4),
        "by_category": by_category,
    }


def _ratio(comp: int, orig: int) -> float:
    return round(comp / orig, 4) if orig else 0.0


def archived_summary(index):
    """已压缩条目台账汇总：只统计 ``archived``，raw 候选不计入压缩量。

    返回总体与分类别的条数 / 字节 / 节省空间 / 压缩率（压缩后 ÷ 原始）。
    """
    by_category: dict = {}
    orig_total = comp_total = 0
    archived = [r for r in all_records(index) if r.get("status") == "archived"]
    for rec in archived:
        cat = rec.get("category") or "unknown"
        orig = int(rec.get("orig_size") or 0)
        comp = int(rec.get("comp_size") or 0)
        bucket = by_category.setdefault(cat, {"count": 0, "orig_bytes": 0,
                                             "comp_bytes": 0, "saved_bytes": 0,
                                             "compression_ratio": 0.0})
        bucket["count"] += 1
        bucket["orig_bytes"] += orig
        bucket["comp_bytes"] += comp
        bucket["saved_bytes"] += orig - comp
        bucket["compression_ratio"] = _ratio(bucket["comp_bytes"], bucket["orig_bytes"])
        orig_total += orig
        comp_total += comp
    saved = orig_total - comp_total
    return {
        "count": len(archived),
        "orig_bytes": orig_total,
        "comp_bytes": comp_total,
        "saved_bytes": saved,
        "compression_ratio": _ratio(comp_total, orig_total),
        "saved_ratio": _ratio(saved, orig_total),
        "by_category": by_category,
    }
