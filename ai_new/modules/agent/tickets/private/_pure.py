"""Shape tickets, transition state and fill message templates without disk or clock access."""
from __future__ import annotations

import math

from hive_policy import module_text, policy


def _glob_one(text, pattern):
    """`*` `?` 通配，纯字符比较，不借标准库。"""
    if not pattern:
        return text == ""
    head, rest = pattern[0], pattern[1:]
    if head == "*":
        if not rest:
            return True
        for i in range(len(text) + 1):
            if _glob_one(text[i:], rest):
                return True
        return False
    if head == "?":
        return bool(text) and _glob_one(text[1:], rest)
    return bool(text) and text[0] == head and _glob_one(text[1:], rest)


def _glob(path, pattern):
    parts = [p for p in pattern.split("/") if p not in ("", ".")]
    segs = [s for s in path.split("/") if s not in ("", ".")]
    return _glob_path(segs, parts)


def _glob_path(segs, parts):
    if not parts:
        return not segs
    head, rest = parts[0], parts[1:]
    if head == "**":
        for i in range(len(segs) + 1):
            if _glob_path(segs[i:], rest):
                return True
        return False
    return bool(segs) and _glob_one(segs[0], head) and _glob_path(segs[1:], rest)


def newid(p):
    return {"id": "T-%s-%04d" % (p["today"][:10].replace("-", ""), int(p["n"]))}


def next_n(p):
    """当日已有序号最大值 + 1。工单号全局唯一，不能按项目各自计数。"""
    day = str(p.get("day") or "")
    best = 0
    for raw in p.get("ids") or []:
        parts = str(raw or "").split("-")
        if len(parts) < 3 or parts[1] != day:
            continue
        try:
            k = int(parts[2])
        except ValueError:
            continue
        if k > best:
            best = k
    return {"n": best + 1}


def build(p):
    now = p.get("now") or ""
    title = p.get("title") or p.get("default_title") or ""
    return {
        "id": p.get("id"), "title": title,
        "goal": p.get("goal") or "", "project": p.get("project") or "",
        "status": "queued", "pm": p.get("pm") or "",
        "created": now, "updated": now,
        "closed": "", "summary": "", "verdict": "",
        "history": [{"at": now, "event": "created", "text": title,
                     "to": p.get("id") or "", "to_kind": "ticket"}],
        "meta": canonical_options(p.get("meta") or {}),
    }


def guard_open(p):
    """工单是活体才允许写：已结单只读。

    归档项目里的工单必然都已结单，所以这一条同时挡住了"归档后还能发消息"。
    """
    rec = p.get("rec") or {}
    tpl = p.get("tpl") or {}
    if rec.get("status") == "closed":
        return {"ok": False, "code": "ticket_closed", "status": 409,
                "error": tpl.get("ticket_closed") or ""}
    return {"ok": True}


def guard_create(p):
    """Reject archived projects before creating a ticket."""
    tpl = p.get("tpl") or {}
    if p.get("project_archived") is True:
        return {"ok": False, "code": "project_archived", "status": 409,
                "error": tpl.get("project_archived") or ""}
    return {"ok": True}


def _bad(code, status, message=""):
    return {"ok": False, "code": code, "status": status, "error": message}


def _tpl_text(p, key, **fmt):
    """错误文案从 messages.yaml 取；纯层不内置中文，避免业务文案漏进私有层。"""
    tpl = p.get("tpl")
    text = tpl.get(key) if isinstance(tpl, dict) else ""
    if not isinstance(text, str) or not text:
        return ""
    try:
        return text.format(**fmt)
    except (KeyError, IndexError, ValueError):
        return text


def _opt_text(p, key, max_len, tpl=None):
    """可选文本字段：缺省/None 合法；存在就必须是字符串且不超长。"""
    src = p if tpl is None else {"tpl": tpl}
    value = p.get(key)
    if value is None:
        return "", None
    if not isinstance(value, str):
        return None, _bad("bad_input", 400, _tpl_text(src, "bad_type", field=key))
    if max_len is not None and len(value) > max_len:
        return None, _bad("bad_input", 400,
                          _tpl_text(src, "bad_too_long", field=key, max=max_len))
    return value, None


def ordered(value):
    if isinstance(value, dict):
        return {key: ordered(value[key]) for key in sorted(value)}
    if isinstance(value, list):
        return [ordered(item) for item in value]
    return value


def request_input(rec, task):
    goal = rec.get("goal") or rec.get("title")
    return dict(goal=goal, task=task) if task else goal


def canonical_options(options):
    if options.get("note_responses") is None:
        options = dict(options, note_responses=policy.tickets.note_responses)
    if "before_done" in options:
        return dict(options, before_done=list(dict.fromkeys(s.strip() for s in options["before_done"])))
    return dict(options)


def validate_create(p):
    """建单入参类型/长度守卫：HTTP/YAML 里列表、对象、超长正文不能进工单档案。

    必填项目由 ``validate_project`` 判；这里只把可选字段的坏形状提前收口，
    不让它们落到 ``build`` 里变成列表/字典，最后把页面渲染打崩。
    """
    check = {"ok": True}
    project = p.get("project")
    if project is not None and not isinstance(project, str):
        return _bad("bad_project", 400, _tpl_text(p, "bad_project_type"))
    for key, cap in (("title", policy.tickets.title_chars), ("goal", None), ("task", None), ("default_title", policy.tickets.title_chars)):
        _, err = _opt_text(p, key, cap)
        if err:
            return err
    meta = p.get("meta")
    if meta is not None and not isinstance(meta, dict):
        return _bad("bad_input", 400, _tpl_text(p, "bad_meta"))
    limits = (meta or {}).get("limits", {})
    if not isinstance(limits, dict) or any(
            key not in ("tokens", "rounds", "tools", "seconds", "cny")
            or type(value) not in ((float, int) if key in ("seconds", "cny") else (int,))
            or value <= 0 or (isinstance(value, float) and not math.isfinite(value))
            for key, value in limits.items()):
        return _bad("bad_input", 400, module_text("agent/tickets", "invalid_limits"))
    required = (meta or {}).get("before_done", [])
    if not isinstance(required, list) or any(not isinstance(s, str) or not s.strip() for s in required):
        return _bad("bad_input", 400, module_text("agent/tickets", "invalid_before_done"))
    return check


def validate_text(p):
    """消息/备注正文：必须是字符串；空串由调用方按业务语义拒绝。"""
    text = p.get("text")
    if not isinstance(text, str):
        return _bad("bad_input", 400, _tpl_text(p, "bad_text_type"))
    limit = p.get("limit")
    if limit is not None and len(text) > limit:
        return _bad("bad_text_long", 400, _tpl_text(p, "bad_text_long", limit=limit))
    return {"ok": True, "text": text}


def validate_project(p):
    """工单必须绑定项目：纯空值守卫，项目是否存在由需求层读盘判断。

    项目 id 来自 HTTP/YAML，非字符串不能 ``strip()`` 打 500；类型错按 bad_project 拒绝。
    """
    project = p.get("project")
    if not isinstance(project, str):
        return {"ok": False, "code": "bad_project", "status": 400,
                "error": p.get("tpl") or ""}
    project = project.strip()
    if not project:
        return {"ok": False, "code": "missing_project", "status": 400,
                "error": p.get("tpl") or ""}
    return {"ok": True, "project": project}


def _shape_history(rows, iso):
    """history[].at 对外统一 ISO；非 dict 行原样保留，不改动落盘记录本身。"""
    out = []
    for h in rows or []:
        if isinstance(h, dict) and "at" in h:
            item = dict(h)
            item["at"] = iso(h.get("at"))
            out.append(item)
        else:
            out.append(h)
    return out


def view(p):
    rec = p.get("rec") or {}
    base = {k: rec.get(k) for k in ("id", "title", "goal", "project",
                                    "status", "pm", "created", "updated", "closed", "frozen",
                                    "summary", "verdict", "workspace_note", "edit_version")}
    # 对外视图统一 ISO：落盘可存 epoch 秒或 ISO 文本两种历史形态，只在出参层转换。
    iso = p.get("iso") or (lambda v: v)
    for field in ("created", "updated", "closed"):
        base[field] = iso(base.get(field))
    base["history"] = _shape_history(rec.get("history"), iso)
    return base


def present(p):
    """读档后定型：缺档案返 not_found，否则返视图。分支在模块内部。"""
    rec = p.get("rec")
    if rec is None:
        tpl = p.get("tpl") or ""
        tid = p.get("id") or ""
        return err({"code": "not_found", "status": 404,
                    "message": tpl.format(id=tid) if tpl else ""})
    metadata = rec.get("meta") or {}
    if type(metadata.get("note_responses")) is not bool:
        return _bad("invalid_ticket", 409, module_text("agent/tickets", "invalid_options"))
    options = {k: metadata[k] for k in ("llm_profile", "tool_access", "before_done", "note_responses", "limits")
               if k in metadata}
    return dict(view({"rec": rec}), options=options)


def screen(p):
    items = []
    for rec in p.get("rows") or []:
        if not rec:
            continue
        # 旧测试/Runtime 可能留下只有 history/updated、没有身份字段的残档；
        # 这种记录进不了视图，也不能当成一张空白工单卡渲染。
        if not rec.get("id"):
            continue
        if p.get("status") and rec.get("status") != p.get("status"):
            continue
        if p.get("project") and rec.get("project") != p.get("project"):
            continue
        items.append(view({"rec": rec, "iso": p.get("iso")}))
    return {"items": items}


def record_event(p):
    """Check identity and finality on the current storage record."""
    rec = p["rec"]
    if (rec.get("id"), rec.get("project"), rec.get("pm")) != (p["id"], p["project"], p.get("owner")):
        return _bad("ticket_changed", 409, module_text("agent/tickets", "ticket_changed"))
    if rec.get("status") == "closed":
        if p.get("verdict"):
            if rec.get("verdict") == p["verdict"]:
                return rec
            return _bad("ticket_closed", 409, module_text("agent/tickets", "closed_verdict"))
        return _bad("ticket_closed", 409, p["closed_text"])
    return closefin(p) if p.get("verdict") else note(p)


def note(p):
    rec = dict(p.get("rec") or {})
    text = (p.get("text") or "").strip()
    if not text:
        return rec  # 空备注不落盘：少一条记录，好过多一条脏记录
    rec["history"] = list(rec.get("history") or [])
    rec["history"].append({"at": p.get("now") or "", "event": "note",
                                          "text": text})
    rec["updated"] = p.get("now") or ""
    return rec


def closefin(p):
    rec = dict(p.get("rec") or {})
    verdict = p["verdict"]
    rec["status"] = "closed"
    rec.pop("frozen", None)
    rec["summary"] = p.get("summary") or ""
    rec["verdict"] = verdict
    rec["closed"] = p.get("now") or ""
    rec["updated"] = p.get("now") or ""
    verdict_label = (p.get("accepted_text") or "") if verdict == "accepted" else (p.get("rejected_text") or "")
    summary = p.get("summary") or ""
    text = "%s%s" % (verdict_label, (" - " + summary) if summary else "")
    rec["history"] = [*(rec.get("history") or []), dict(at=p.get("now") or "", event="closed", text=text)]
    return rec


FREEZE_REASON = "manual_freeze"
# 人工冻结锁：react/_pure.FREEZE_REASON、sessions/_run_pure.FREEZE_REASON 同名同义
# （模块间禁 import，各持一份字面量，改一处必须同步其余）。


def apply_freeze(p):
    """Apply the requested transition to the record just read by store.update."""
    rec = p["rec"]
    session = p.get("session")
    if not rec or rec.get("id") != (session or p["ticket"]):
        return {"ok": False, "code": "freeze_identity_changed"}
    fn = freezep if p["frozen"] else unfreezep
    text = p.get("text", "")
    args = dict(now=p.get("now"), reason=p.get("reason", ""), text=text,
                tpl=dict(frozen=text, unfrozen=text))
    if session:
        if rec.get("ticket") and rec["ticket"] != p["ticket"]:
            return {"ok": False, "code": "freeze_owner_changed"}
        return fn(dict(args, sessions=[rec]))["sessions"][0]
    if rec.get("status") == "closed":
        return {"ok": False, "code": "ticket_closed"}
    return fn(dict(args, rec=rec, released=p.get("released")))["rec"]


def freezep(p):
    """冻结：工单打 frozen 位 + 未完成会话打 manual_freeze 锁，全部停自动驱动。

    冻结是「人叫停」：停自动驱动、停续跑、停定时器；只有解冻或人工插话能解锁。
    已完成（role_state=completed）的会话不打锁——活干完了，冻结不改变终态。
    纯计算不读盘：返回改好的工单与会话记录，落盘、停线由编排层交 apply。
    """
    rec = dict(p.get("rec") or {})
    now = p.get("now") or ""
    reason = (p.get("reason") or "").strip()
    text = reason or (p.get("tpl") or {}).get("frozen") or ""
    already = rec.get("frozen") is not None
    rec["frozen"] = {"at": now, "reason": reason}
    if not already:
        rec["history"] = [*rec.get("history", []), {"at": now, "event": "freeze", "text": text}]
    rec["updated"] = now
    sessions, locked = [], []
    for item in p.get("sessions") or []:
        s = dict(item or {})
        meta = dict(s.get("meta") or {})
        if str(meta.get("role_state") or "") == "completed" and s.get("status") != "queued":
            sessions.append(s)
            continue
        meta["blocked"] = {"reason": FREEZE_REASON, "error": text}
        s["meta"] = meta
        sessions.append(s)
        locked.append(s.get("id"))
    return {"rec": rec, "sessions": sessions, "locked": locked}


def unfreezep(p):
    """解冻：清 frozen 位 + 清 manual_freeze 锁并放行，解冻即自动续跑。

    只清 manual_freeze 的锁：机制锁（同签名循环/绑定错位/环境损坏）是运行期
    防烧闸，不随解冻放开。纯计算不读盘，放行名单交编排层派发续跑。
    """
    rec = dict(p.get("rec") or {})
    now = p.get("now") or ""
    text = (p.get("text") or "").strip() or (p.get("tpl") or {}).get("unfrozen") or ""
    was_frozen = rec.pop("frozen", None) is not None
    sessions, release = [], []
    for item in p.get("sessions") or []:
        s = dict(item or {})
        meta = dict(s.get("meta") or {})
        if str((meta.get("blocked") or {}).get("reason") or "") == FREEZE_REASON:
            meta.pop("blocked", None)
            if meta.pop("exceeded", None):
                meta["consumed"] = {}
                meta.pop("role_state", None)
                s["status"] = "queued"
            if meta.get("serial") and (meta.get("recovery") or s.get("in_flight")):
                meta["resume_request"] = meta.get("practice_seq")
            s["meta"] = meta
            release.append(s.get("id"))
        sessions.append(s)
    if was_frozen or release or p.get("released"):
        rec["history"] = [*rec.get("history", []), {"at": now, "event": "unfreeze", "text": text}]
        rec["updated"] = now
    return {"rec": rec, "sessions": sessions, "release": release}


def files_filter(p):
    ticket = p.get("ticket") or ""
    items = (p.get("items") or []) if ticket else []
    pattern = p.get("pattern") or "**/*"
    if pattern.startswith(("/", "\\")) or (pattern[:1].isalpha() and pattern[1:2] == ":"):
        return dict(_bad("invalid_pattern", 400, module_text("agent/tickets", "invalid_pattern")),
                    scope="ticket", pattern=pattern)
    if ((p.get("offset") or 0) < 0 or (p.get("limit") is not None and p["limit"] <= 0)):
        return dict(_bad("invalid_page", 400, module_text("agent/tickets", "invalid_page")), scope="ticket")
    items = list(items)
    if pattern != "**/*":
        items = [it for it in items if _glob(it["path"], pattern)]
    items.sort(key=lambda item: item["path"])
    start = max(0, p.get("offset") or 0)
    end = start + (p.get("limit") or len(items))
    return dict(scope="ticket", ticket=ticket, items=items[start:end], offset=start, total=len(items),
                has_more=end < len(items), next_offset=end if end < len(items) else None)


def err(p):
    return {"ok": False, "code": p.get("code") or "error",
            "status": p.get("status") or 400, "error": p.get("message") or ""}


def record_path(p):
    """工单记录落盘相对路径：模板由需求层配置表给出，纯函数只填参。

    模板带 `{project}` 时工单落在所属项目目录里；调用方没给项目就退到不带项目
    前缀的位置——那里迁移后一定是空的，所以读不到别人的单，也不会串档。
    """
    paths = p.get("paths") or {}
    t = paths.get("record") or ""
    tid = p.get("id") or ""
    if not t:
        return {"path": tid}
    pj = str(p.get("project") or "").strip()
    if "{project}" in t and not pj:
        return {"path": t.replace("projects/{project}/", "").format(id=tid)}
    return {"path": t.format(project=pj, id=tid)}


USAGE_KEYS = ("prompt_tokens", "completion_tokens", "total_tokens",
              "cache_hit_tokens", "cache_miss_tokens", "calls")


def edit_record(p):
    rec = p["rec"]
    if (rec.get("id") != p["id"] or rec.get("project") != p["project"] or rec.get("pm") != p.get("owner")
            or rec.get("status") == "closed" or rec.get("edit_version", 0) != p["version"]):
        return dict(ok=False, error=module_text("agent/tickets", "edit_unavailable"))
    title = p["title"].strip()
    note = p["note"].strip()
    if not title or len(title) > policy.tickets.title_chars or len(note) > policy.tickets.note_chars:
        return dict(ok=False, error=module_text("agent/tickets", "edit_size", title=policy.tickets.title_chars, note=policy.tickets.note_chars))
    return dict(rec, title=title, workspace_note=note, edit_version=p["version"] + 1, updated=p["now"])
