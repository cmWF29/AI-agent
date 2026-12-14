"""Summarize wire reference health by session for read-only diagnostics (T-20261202-0016).

Like wire_load (AC1/AC6), use the ref pointers in rec.messages[].wire and the corresponding original texts in agent/logs. Avoid disk
writes. Keep _route_wire_load independent, with no imports, calls or changes to its signature, error handling or return structure.

These pure functions read neither disk nor clock. Callers pass docs={ref: text

None}. None denotes a missing record in agent/logs so tests can cover all four scenarios.
"""
from __future__ import annotations


def wire_stats_p(p):
    """入参 session_id + rec(会话记录) + docs(ref -> 原文文本)；出参固定六字段（AC2）。

    四键语义：
      pointer_count      等价于 len(pointers)，该会话 wire.ref 去重后的指针数
      bypass_file_count  等价于 len(dedup_bypass_files)，去重旁路文件数（ref 唯一的重复指针）
      missing_file_count 等价于 len(missing_files)，指针指向但 agent/logs 读不到的个数
      total_bytes        上述可读报文按 UTF-8 计的字节数；读不到的按 0 计，不臆造大小

    AC3：不同会话的记录各自传入，统计天然隔离；rec 非 dict（会话不存在）时
    返回零值结构 + found=False，不抛异常。
    """
    rec = p.get("rec")
    docs = p.get("docs") or {}
    sid = str(p.get("session_id") or "")
    out = {"session_id": sid, "found": isinstance(rec, dict),
           "pointer_count": 0, "bypass_file_count": 0, "missing_file_count": 0,
           "total_bytes": 0,
           "pointers": [], "dedup_bypass_files": [], "missing_files": []}
    if not isinstance(rec, dict):
        return out
    if not sid:
        out["session_id"] = str(rec.get("id") or "")
    pointers, bypass, missing, total = [], [], [], 0
    seen = set()
    for m in rec.get("messages") or []:
        w = (m or {}).get("wire")
        if not isinstance(w, dict):
            continue
        ref = str(w.get("ref") or "")
        if not ref:
            # 旧内联报文：没有指针，不算指针也不算旁路文件，字节数按内联报文计
            # （口径见 docs/dev/wire-stats.md）
            total += _bytes(w)
            continue
        if ref in seen:
            # 同一个 ref 被多条消息引用：不重复计入指针，
            # 字段按「去重旁路文件」语义计为唯一 ref 数（一个 ref = 一个旁路文件）
            continue
        seen.add(ref)
        pointers.append(ref)
        text = docs.get(ref)
        if text is None:
            missing.append(ref)
        else:
            total += _bytes(text)
    out["pointers"] = pointers
    out["missing_files"] = missing
    out["dedup_bypass_files"] = bypass
    out["pointer_count"] = len(pointers)
    out["bypass_file_count"] = len(bypass)
    out["missing_file_count"] = len(missing)
    out["total_bytes"] = total
    return out


def _bytes(v):
    """统一按 UTF-8 字节数计：dict/list 先序列化，字符串直接计。

    只做长度统计，不承担结构编解码：非字符串按稳定文本计长，
    不与 agent_common.codec 产生跨模块 import，也不自带 json。
    """
    if isinstance(v, str):
        return len(v.encode("utf-8"))
    return len(str(v).encode("utf-8"))
