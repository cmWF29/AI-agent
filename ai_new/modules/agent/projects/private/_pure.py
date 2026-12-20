"""Transform project records without disk access, clock reads or requests."""
from __future__ import annotations


def build(rec):
    """造一条项目档案：id/name/created 由调用方给（id 来自 store，created 来自 clock）。

    岗位/流程/技能/工具定义只存公共库一份；项目档案只持有启停覆盖层，缺省四类空清单=全启用。
    """
    return {
        "id": rec.get("id") or "default",
        "name": rec.get("name") or rec.get("id") or "default",
        "created": rec.get("created") or "",
        "archived": False,
        "idle": {},
        "root": rec.get("root") or "",
        "overrides": {kind: [] for kind in _OVERRIDE_KINDS},
    }


def view(p):
    rec = p.get("rec") or p
    return {"id": rec.get("id"), "name": rec.get("name"),
            "archived": rec.get("archived", False),
            "created": rec.get("created"),
            "root": rec.get("root") or ""}


def screen(p):
    """列表：rows 是档案记录列表，这里只挑要露出的字段；非档案文件（如 messages.yaml 文案模板）
    没有档案 id，一并滤除，不渲染成空壳卡片。"""
    rows = p.get("rows") or []
    items = [view({"rec": rec}) for rec in rows if rec and rec.get("id")]
    return {"items": items}


def guard_writable(p):
    """归档后只读：改名、启停、删除、建单、发消息一律拒绝。

    "归档"必须有明确后果，否则按钮上写归档、实际什么都没变。
    """
    rec = p.get("rec") or {}
    if rec.get("archived") is True:
        return {"ok": False, "code": "project_archived", "status": 409,
                "error": (p.get("tpl") or {}).get("project_archived") or ""}
    return {"ok": True}


def renamed(payload):
    """改名后的档案：换 id/name，created/archived 原样保留。"""
    rec = dict(payload.get("rec") or {})
    rec["id"] = payload.get("id") or rec.get("id")
    rec["name"] = payload.get("name") or rec.get("name") or rec.get("id")
    rec["updated"] = payload.get("now") or rec.get("updated") or ""
    return rec


def rooted(p):
    """写入项目根路径：只替换 root 与 updated，其余档案字段原样保留。

    绝对路径与越界校验在能力层做（它要调 store 的路径守卫），纯函数只负责成形。
    """
    rec = dict(p.get("rec") or {})
    rec["root"] = p.get("root") or ""
    rec["updated"] = p.get("now") or rec.get("updated") or ""
    return rec


def missing(payload):
    pid = payload.get("id") or ""
    tpl = payload.get("tpl") or ""
    return {"ok": False, "code": "not_found", "status": 404,
            "error": tpl.format(id=pid) if tpl else ""}


def conflict(payload):
    pid = payload.get("id") or ""
    tpl = payload.get("tpl") or ""
    return {"ok": False, "code": "exists", "status": 409,
            "error": tpl.format(id=pid) if tpl else ""}


def deleted(payload):
    return {"deleted": True, "id": payload.get("id") or ""}


def record_path(p):
    """项目档案落盘相对路径：模板由需求层配置表给出，纯函数只填参。"""
    paths = p.get("paths") or {}
    t = paths.get("record") or ""
    pid = p.get("id") or ""
    return {"path": t.format(id=pid) if t else pid}


# ---- 项目级启停覆盖层：定义正文只存公共库一份，项目只记禁用清单 ----

_OVERRIDE_KINDS = ("tools",)


def _clean_list(items):
    """清单逐项转字符串、去空白、去空项、保序去重；形状规整归项目模块。"""
    out = []
    for raw in items or []:
        item = str(raw or "").strip()
        if item and item not in out:
            out.append(item)
    return out


def override_parts(p):
    """项目档案 → 四类禁用 id/name 清单；档案或缺字段缺省空清单（全启用）。"""
    rec = p.get("rec") or {}
    ov = rec.get("overrides") or {}
    return {kind: _clean_list(ov.get(kind)) for kind in _OVERRIDE_KINDS}
