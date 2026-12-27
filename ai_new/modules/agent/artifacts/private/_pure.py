"""Compute scope prefixes, guard artifact paths and format reads without disk access."""
from __future__ import annotations

import re

from hive_policy import module_text, scope_directory


def _bad(code, message):
    return {"ok": False, "code": code, "error": message}


def base(p):
    layer = p.get("layer") or "ticket"
    paths = p.get("paths") or {}
    tpl = p.get("tpl") or {}
    if layer == "public":
        return {"ok": True, "base": paths.get("public") or ""}
    if layer == "project":
        pid = p.get("project") or ""
        if not pid:
            return _bad("missing_scope", tpl.get("missing_scope_project") or "")
        return {"ok": True, "base": scope_directory(paths, pid)}
    if layer == "ticket":
        tid = p.get("ticket") or ""
        if not tid:
            return _bad("missing_scope", tpl.get("missing_scope_ticket") or "")
        return {"ok": True, "base": scope_directory(paths, p.get("project"), tid)}
    t = tpl.get("bad_layer") or ""
    return _bad("bad_layer", t.format(layer=layer) if t else "")


def rel(p):
    base_dir = p.get("base") or ""
    path = p.get("path") or ""
    tpl = p.get("tpl") or {}
    parts = path.split("/")
    if ".." in parts:
        return {"ok": False, "code": "path_escape", "error": tpl.get("path_escape") or "", "status": 403}
    if ("\x00" in path or "\\" in path or (path[:1].isalpha() and path[1:2] == ":")
            or any(part in ("", ".") for part in parts)
            or p.get("revision") is not None and hidden(path)):
        return dict(_bad("bad_path", tpl.get("bad_path") or ""), status=400)
    return {"ok": True, "path": ("%s/%s" % (base_dir, path)) if base_dir else path}


def written(p):
    return {"path": p.get("path"), "size": int(p.get("size") or 0), "layer": p.get("layer")}


def viewed(p):
    end = p["offset"] + len(p["text"])
    more = end < p["total"] and p.get("matched") is not False
    return dict(p, truncated=more, has_more=more, next_offset=end if more else 0)


def hidden(rel):
    """运行时内部件（任意 `.` 开头的路径段）不进清单：锁、临时件、缓存都不是交付件。"""
    parts = [seg for seg in str(rel or "").replace("\\", "/").split("/") if seg not in ("", ".")]
    return any(seg.startswith(".") for seg in parts)


def screen(p):
    items = []
    for row in p.get("rows") or []:
        rel = row["path"]
        if not hidden(rel):
            size = row["size"] if "size" in row else len(row["text"].encode("utf-8"))
            items.append({"path": rel, "size": size})
    return {"layer": p.get("layer") or "ticket", "items": items}


def classify(p):
    """校验文档类型与来源枚举；缺省 doc_kind=artifact、source=llm。

    合法集合由配置 taxonomy 给出，纯函数不内置业务枚举。
    """
    tpl = p.get("tpl") or {}
    doc_kinds = p.get("doc_kinds") or []
    sources = p.get("sources") or []
    doc_kind = p.get("doc_kind") or "artifact"
    source = p.get("source") or "llm"
    if doc_kinds and doc_kind not in doc_kinds:
        return _bad("bad_doc_kind", tpl.get("bad_doc_kind", "").format(kind=doc_kind))
    if sources and source not in sources:
        return _bad("bad_source", tpl.get("bad_source", "").format(source=source))
    return {"ok": True, "doc_kind": doc_kind, "source": source}


def entry(p):
    """清单条目成形：文档恒 category=document。"""
    return {
        "path": p.get("path") or "",
        "category": "document",
        "doc_kind": p.get("doc_kind") or None,
        "source": p.get("source") or "llm",
        "layer": p.get("layer") or "ticket",
        "project": p.get("project") or "",
        "ticket": p.get("ticket") or "",
        "name": p.get("name") or "",
        "created": p.get("now") or "",
        "updated": p.get("now") or "",
    }


def index_change(p):
    """Apply one publication or purge to the snapshot held by store.update."""
    args = dict(p, entries=(p.get("rec") or {}).get("entries") or [])
    return index_upsert(args) if p.get("entry") else index_purge(args)


def _location(path):
    """Compare whole directory components, including Windows spelling aliases."""
    return tuple(part.rstrip(" .").casefold() for part in path.replace("\\", "/").split("/") if part not in ("", "."))


def ticket_directory(paths, path):
    """A project file cannot occupy a configured ticket directory or block its creation."""
    template = scope_directory(paths, "{project}", "{ticket}")
    for pattern, part in zip(_location(template), _location(path)):
        match = re.escape(pattern).replace(r"\{project\}", ".+").replace(r"\{ticket\}", ".+")
        if not re.fullmatch(match, part):
            return False
    return True


def _conflict(path):
    return dict(ok=False, code="artifact_owner_conflict", status=409,
                error=module_text("agent/artifacts", "owner_conflict", path=path))


def index_upsert(p):
    """旧清单 entries + 新条目 → 按 path 去重合并；已有条目保留 created，刷新 updated/name。"""
    incoming = p.get("entry") or {}
    rel = incoming.get("path") or ""
    location = _location(rel)
    out, seen = [], False
    for row in p.get("entries") or []:
        if not isinstance(row, dict):
            continue
        if (_location(row.get("path") or "") == location
                and any(row.get(k) != incoming.get(k) for k in ("layer", "project", "ticket"))):
            return _conflict(rel)
        if row.get("path") == rel:
            if not seen:
                out.append({**row, **incoming, "created": row.get("created") or incoming.get("created")})
            seen = True
        else:
            out.append(row)
    if rel and not seen:
        out.append(dict(incoming))
    return {"entries": out}


def index_purge(p):
    """Match recorded owners on the locked snapshot. File paths confer no ownership."""
    project = p["project"].lower()
    tickets = {tid.lower() for tid in p["tickets"] if tid}

    def owned(row):
        if not isinstance(row, dict) or row.get("layer") == "public":
            return False
        pid = row.get("project")
        if not project or not isinstance(pid, str) or pid.lower() != project:
            return False
        if p["project_purge"]:
            return True
        tid = row.get("ticket")
        return row.get("layer") != "project" and isinstance(tid, str) and tid.lower() in tickets

    kept = [row for row in p["entries"] if not owned(row)]
    removing = {_location(directory) for directory in p["removing"]}
    for row in kept:
        path = row.get("path") if isinstance(row, dict) else None
        if isinstance(path, str):
            parts = _location(path)
            if any(parts[:i] in removing for i in range(1, len(parts) + 1)):
                return _conflict(path)
    return {"entries": kept}
