"""报文统计（只读诊断）：按会话汇总报文指针健康度。T-20261202-0016。

与 wire_load 的边界（AC1/AC6）：数据源同源——rec.messages[].wire 的 ref 指针，
加上按 ref 回读 agent/logs 的原文；但不 import、不调用、不改 _route_wire_load 的
签名/容错分支/返回结构，也不写任何盘。

纯函数：不读盘、不取时间。读到的原文由调用方以 docs={ref: text|None} 传入，
None 表示该 ref 在 agent/logs 读不到（缺件），便于单测覆盖四类场景。
"""
from __future__ import annotations

from ai_new.modules.agent_common.codec.private import _codec as _codec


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

    序列化问 codec 而不在本模块 import json：结构契约要求业务模块不自带编解码。
    codec.json_encode 是纯函数，输出与 json.dumps(..., ensure_ascii=False, sort_keys=True)
    等长，故 total_bytes 口径不变。
    """
    if isinstance(v, str):
        return len(v.encode("utf-8"))
    enc = _codec.json_encode(v)
    s = str(enc.get("text") or "") if enc.get("ok") else str(v)
    return len(s.encode("utf-8"))
