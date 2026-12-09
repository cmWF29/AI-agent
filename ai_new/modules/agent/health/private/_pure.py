"""健康纯函数：探针成形、聚合组装。输入都是别人给的快照。"""
from __future__ import annotations


def live(p):
    return {"ok": True, "name": "ai_new",
            "uptime": int((p.get("now") or 0) - (p.get("started") or 0))}


def ready(p):
    """就绪判定：把逐项探针结果汇成一个 ok。

    探针本身要碰真实依赖（配置/需求引擎/存储/时钟），所以由路由层做；
    这里只负责"全部通过才算就绪"这条口径，避免每个调用方各写一套 and。
    """
    checks = list(p.get("checks") or [])
    failed = [c for c in checks if not c.get("ok")]
    return {"ok": not failed,
            "checks": checks,
            "failed": [c.get("name") for c in failed]}


def assemble(p):
    items = (p.get("tickets") or {}).get("items") or []
    counts = {}
    for item in items:
        key = item.get("status")
        counts[key] = counts.get(key, 0) + 1
    host = p.get("host") or {}
    disk = {"total_mb": int((host.get("total_gb") or 0) * 1024),
            "free_mb": int((host.get("free_gb") or 0) * 1024)} if host else {}
    library = p.get("library") or {}
    library_inner = library.get("result") or {}
    return {
        "ok": True,
        "uptime": int((p.get("now") or 0) - (p.get("started") or 0)),
        "modules": p.get("modules") or [],
        "sessions": p.get("sessions") or {},
        "tickets": {"total": len(items), "by_status": counts},
        "knowledge": p.get("knowledge") or {},
        "artifacts": p.get("artifacts") or {},
        "library": {"counts": library_inner.get("counts")},
        "disk": disk,
    }
