"""Compute scope prefixes, guard artifact paths and format reads without disk access."""
from __future__ import annotations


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
        t = paths.get("project") or ""
        return {"ok": True, "base": t.format(project=pid) if t else ""}
    if layer == "ticket":
        tid = p.get("ticket") or ""
        if not tid:
            return _bad("missing_scope", tpl.get("missing_scope_ticket") or "")
        t = paths.get("ticket") or ""
        return {"ok": True, "base": t.format(project=p.get("project") or "_", ticket=tid) if t else ""}
    t = tpl.get("bad_layer") or ""
    return _bad("bad_layer", t.format(layer=layer) if t else "")


def rel(p):
    base_dir = p.get("base") or ""
    path = str(p.get("path") or "").replace("\\", "/").lstrip("/")
    tpl = p.get("tpl") or {}
    if not path or "\x00" in path:
        return _bad("bad_path", tpl.get("bad_path") or "")
    if ".." in path.split("/"):
        return {"ok": False, "code": "path_escape", "error": tpl.get("path_escape") or "", "status": 403}
    return {"ok": True, "path": ("%s/%s" % (base_dir, path)) if base_dir else path}


def written(p):
    return {"path": p.get("path"), "size": int(p.get("size") or 0), "layer": p.get("layer")}


def viewed(p):
    """读取视图：可按字符分页，长文让调用方 offset/limit 分页核验。"""
    text = p.get("text") or ""
    total = len(text)
    offset = max(0, int(p.get("offset") or 0))
    raw_limit = p.get("limit")
    end = total if raw_limit in (None, "") else min(total, offset + max(0, int(raw_limit)))
    body = text[offset:end]
    more = end < total
    # 读盘回执只在“找不到”时带 exists=false；命中时省略，这里补成 true，
    # 否则模型看到 exists=null + size=0 会误判成写盘失败。
    exists = p.get("exists")
    if exists is None:
        exists = True
    path = p.get("path")
    if not exists and p.get("requested_path"):
        path = p["requested_path"]
    return {**({} if exists else {"scope": "Hive artifact store only",
            "hint": "This did not check the project workspace. Use repo_read with the original relative path for workspace files."}),
            "path": path, "size": int(p.get("size") or 0),
            "truncated": bool(p.get("truncated")) or more,
            "exists": bool(exists),
            "encoding": p.get("encoding") or "utf8",
            "text": body, "offset": offset, "total": total,
            "has_more": more, "next_offset": end if more else 0}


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


def index_upsert(p):
    """旧清单 entries + 新条目 → 按 path 去重合并；已有条目保留 created，刷新 updated/name。"""
    incoming = p.get("entry") or {}
    rel = incoming.get("path") or ""
    out, seen = [], False
    for row in p.get("entries") or []:
        if not isinstance(row, dict):
            continue
        if row.get("path") == rel:
            merged = dict(row)
            merged["updated"] = incoming.get("updated") or merged.get("updated")
            merged["name"] = incoming.get("name") or merged.get("name")
            out.append(merged)
            seen = True
        else:
            out.append(row)
    if rel and not seen:
        out.append(dict(incoming))
    return {"entries": out}


def index_purge(p):
    """剔除归属前缀或归属字段下的条目；删项目/工单目录后清清单用。"""
    prefix = p.get("prefix") or ""
    prefixes = [prefix] + list(p.get("prefixes") or [])
    projects = {str(x).lower() for x in (p.get("projects") or []) if x}
    tickets = {str(x).lower() for x in (p.get("tickets") or []) if x}
    keep = []
    for row in p.get("entries") or []:
        if not isinstance(row, dict):
            continue
        rel = row.get("path") or ""
        if any(pre and (rel == pre or rel.startswith(pre.rstrip("/") + "/")) for pre in prefixes):
            continue
        if str(row.get("project") or "").lower() in projects:
            continue
        if str(row.get("ticket") or "").lower() in tickets:
            continue
        keep.append(row)
    return {"entries": keep}
