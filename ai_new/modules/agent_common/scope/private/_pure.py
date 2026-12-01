"""语义范围归一：项目/工单的“层路径”收敛成纯标识，纯函数，不读盘。

为什么集中在这里：
模型和 UI 都可能把 `projects/<pid>/tickets/<tid>` 整段当标识传进来。各模块各写
一套 strip 规则，就会把同一个输入归一成不同形状，最后落到 `projects/projects-*`
这类暗路径。范围语义只在这里定义一次，模块只问结果。
"""
from __future__ import annotations


def _text(raw):
    return str(raw or "").strip().replace("\\", "/").strip("/")


def clean(p):
    """项目/工单标识归一：只剥层前缀，不改大小写（大小写由 store.id 统一）。"""
    kind = str((p or {}).get("kind") or "project")
    text = _text((p or {}).get("raw"))
    if kind == "project":
        if text.startswith("projects/"):
            text = text[len("projects/"):]
        text = text.split("/tickets/", 1)[0]
    elif kind == "ticket":
        if text.startswith("tickets/"):
            text = text[len("tickets/"):]
        if "/tickets/" in text:
            text = text.rsplit("/tickets/", 1)[1]
    else:
        return {"ok": False, "code": "bad_scope_kind", "kind": kind}
    return {"ok": True, "kind": kind, "value": text}


def rel(p):
    """路径去重：path 已带层根时剥掉，避免 base + path 拼成两层前缀。"""
    base = _text((p or {}).get("base"))
    path = _text((p or {}).get("path"))
    if not base:
        return {"ok": True, "value": path}
    if path.lower() == base.lower():
        return {"ok": True, "value": ""}
    if path.lower().startswith(base.lower() + "/"):
        path = path[len(base):].lstrip("/")
    return {"ok": True, "value": path}
