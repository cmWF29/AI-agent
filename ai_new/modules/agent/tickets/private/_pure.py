"""Shape tickets, transition state, attach roles and child tickets and fill message templates without disk or clock access."""
from __future__ import annotations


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
        "kind": p.get("kind") or "normal", "parent": p.get("parent") or "",
        "children": [], "status": "queued", "pm": p.get("pm") or "", "roles": [],
        "auto_retrospective": bool(p.get("auto_retrospective")),
        "created": now, "updated": now,
        "closed": "", "summary": "", "verdict": "",
        "history": [{"at": now, "event": "created", "text": title,
                     "to": p.get("id") or "", "to_kind": "ticket"}],
        "meta": p.get("meta") or {},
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
    """建单前置：归档项目不收新单；PM 被禁用就不能建单（工单默认要拉起 PM）。"""
    tpl = p.get("tpl") or {}
    if p.get("project_archived") is True:
        return {"ok": False, "code": "project_archived", "status": 409,
                "error": tpl.get("project_archived") or ""}
    if p.get("pm_disabled") is True:
        return {"ok": False, "code": "pm_disabled", "status": 409,
                "error": tpl.get("pm_disabled") or ""}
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
    if len(value) > max_len:
        return None, _bad("bad_input", 400,
                          _tpl_text(src, "bad_too_long", field=key, max=max_len))
    return value, None


def validate_create(p):
    """建单入参类型/长度守卫：HTTP/YAML 里列表、对象、超长正文不能进工单档案。

    必填项目由 ``validate_project`` 判；这里只把可选字段的坏形状提前收口，
    不让它们落到 ``build`` 里变成列表/字典，最后把页面渲染打崩。
    """
    check = {"ok": True}
    project = p.get("project")
    if project is not None and not isinstance(project, str):
        return _bad("bad_project", 400, _tpl_text(p, "bad_project_type"))
    for key, cap in (("title", 200), ("goal", 4000), ("kind", 32),
                     ("parent", 64), ("task", 8000), ("default_title", 200)):
        _, err = _opt_text(p, key, cap)
        if err:
            return err
    # 空 kind 是表单的合法缺省（由 build 回落默认类型），这里只拦非字符串。
    meta = p.get("meta")
    if meta is not None and not isinstance(meta, dict):
        return _bad("bad_input", 400, _tpl_text(p, "bad_meta"))
    steps = p.get("pm_max_steps")
    if steps is not None and (isinstance(steps, bool) or not isinstance(steps, int)):
        return _bad("bad_input", 400, _tpl_text(p, "bad_steps"))
    retro = p.get("auto_retrospective")
    if retro is not None and not isinstance(retro, bool):
        return _bad("bad_input", 400, _tpl_text(p, "bad_bool", field="auto_retrospective"))
    return check


def validate_split(p):
    """拆单入参：children 必须是对象列表；上限必须是整数，字符串比较会 TypeError。"""
    children = p.get("children")
    if not isinstance(children, list):
        return _bad("bad_input", 400, _tpl_text(p, "bad_children_list"))
    for i, child in enumerate(children):
        if not isinstance(child, dict):
            return _bad("bad_input", 400, _tpl_text(p, "bad_child", index=i))
        for key, cap in (("title", 200), ("goal", 4000)):
            _, err = _opt_text(child, key, cap, tpl=p.get("tpl"))
            if err:
                return err
    limit = p.get("max_children")
    if limit is not None:
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 0:
            return _bad("bad_input", 400, _tpl_text(p, "bad_max_children"))
    force = p.get("force")
    if force is not None and not isinstance(force, bool):
        return _bad("bad_input", 400, _tpl_text(p, "bad_bool", field="force"))
    return {"ok": True}


def validate_text(p):
    """消息/备注正文：必须是字符串；空串由调用方按业务语义拒绝。"""
    text = p.get("text")
    if not isinstance(text, str):
        return _bad("bad_input", 400, _tpl_text(p, "bad_text_type"))
    if len(text) > 20000:
        # 超长是独立业务错误码（messages.yaml 已有 bad_text_long 文案），
        # 与“类型不对”的 bad_input 区分；阈值 20000 由需求侧声明。
        return _bad("bad_text_long", 400, _tpl_text(p, "bad_text_long"))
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


def _slim_msg(m):
    """留档消息：去掉 system 人设大段，只保留往来对话与工具调用痕迹。"""
    if not isinstance(m, dict):
        return {"role": "system", "content": str(m)}
    out = {"role": m.get("role") or "", "content": m.get("content") or ""}
    if m.get("ts"):
        out["ts"] = m.get("ts")
    if m.get("tool_calls"):
        out["tool_calls"] = m.get("tool_calls")
    return out


def _slim_thread(messages):
    out = []
    for m in messages or []:
        if isinstance(m, dict) and m.get("role") == "system":
            continue
        out.append(_slim_msg(m))
    return out


def archive_transcript(p):
    """结单留档：把 PM/角色会话往来对话固化进工单记录，随后会话文件可被回收。

    纯计算不读盘；会话快照由路由读盘后传入。system 人设不进留档。
    """
    rec = dict(p.get("rec") or {})
    pm = p.get("pm") or {}
    pm_snap = {"session": pm.get("session") or "", "name": pm.get("name") or "",
               "messages": _slim_thread(pm.get("messages"))}
    role_snaps = []
    for r in p.get("roles") or []:
        r = r or {}
        role_snaps.append({"session": r.get("session") or "", "role": r.get("role") or "",
                           "display": r.get("display") or r.get("role") or "",
                           "messages": _slim_thread(r.get("messages"))})
    rec["transcript"] = {"pm": pm_snap, "roles": role_snaps}
    return rec


def _state_brief(rec):
    """会话状态机快照：只带可视化要的字段（阶段链与活跃集合），不带工具清单等重字段。"""
    rec = rec or {}
    pre = rec.get("machine")
    if isinstance(pre, dict) and pre.get("states"):
        return {"flow": pre.get("flow") or {}, "stage": pre.get("stage") or "",
                "initial": pre.get("initial") or "", "active": pre.get("active") or [],
                "states": pre.get("states") or []}
    meta = rec.get("meta") or {}
    raw = rec.get("stages") or meta.get("stages") or []
    states = []
    for st in raw:
        if not isinstance(st, dict):
            continue
        states.append({"id": st.get("id") or "",
                       "cn": st.get("cn") or st.get("id") or "",
                       "desc": st.get("desc") or "",
                       "next": st.get("next") or [],
                       "terminal": bool(st.get("terminal"))})
    return {"flow": rec.get("flow") or meta.get("flow") or {},
            "stage": rec.get("stage") or meta.get("stage") or "",
            "initial": rec.get("initial") or (meta.get("machine") or {}).get("initial") or "",
            "active": rec.get("active") or meta.get("active") or [],
            "states": states}


def _todo_brief(rec):
    """会话待办摘要：模型自排计划的条数与进行项，视图一行看得到，不摊整表。"""
    items = (rec or {}).get("todos") or []
    done = len([x for x in items if (x or {}).get("status") == "done"])
    doing = [x for x in items if (x or {}).get("status") == "doing"]
    return {"total": len(items), "done": done,
            "current": ((doing[0] or {}).get("text") or "") if doing else ""}


def _wire_brief(w, seq):
    """网络报文只留"这一轮真发过什么"的壳：请求体与响应原文是几 KB 的重字段，
    塞进群聊流会把首屏撑到兆级；原文按需用 message-wire 回读，视图只带定位与摘要。"""
    if not isinstance(w, dict) or not w.get("url"):
        return None
    def _len(v):
        if v is None:
            return 0
        return len(v) if isinstance(v, str) else len(str(v))
    return {"url": w.get("url") or "", "method": w.get("method") or "POST",
            "model": w.get("model") or "", "status": w.get("status"),
            "stream": bool(w.get("stream")),
            "req_len": _len(w.get("request")), "res_len": _len(w.get("response")),
            "seq": seq}


def _stamp(msgs, sid, actor, base, display=None):
    """给合并进群聊的消息打发言者与时间：缺 at 的历史消息贴着相邻真实时间补齐。

    会话开局的原始需求 role 仍是 user（喂模型），但它不是 PM 说的话：
    首个 user 且此前没有 assistant 的，补 kind=note，展示侧归“系统 → 岗位”。
    历史会话里 assistant/tool 有真实 at、人类消息却没有；这类缺口不能统一按
    会话创建时刻铺，否则后发的人类消息会跑到最前面。缺 at 的消息排到最近一条
    有 at 的消息之前（尾部则排到最后一条之后），保证顺序和时间都贴近真实。
    """
    out = []
    # 时刻一律是 ISO 文本，纯函数不做时间运算（时间只归 clock）：
    # 缺 at 的历史消息贴最近一条已知时刻，前后都没有就贴工单/会话创建时刻。
    # 顺序不靠时间戳承担——合并后的数组次序就是发言次序。
    ats = [str((m or {}).get("at") or "") for m in msgs]
    known = [i for i, t in enumerate(ats) if t]
    seen_assistant = False
    for i, m in enumerate(msgs):
        mm = dict(m, session=sid, actor=actor)
        if mm.get("role") == "user" and mm.get("kind") is None and not seen_assistant:
            mm["kind"] = "note"
        if mm.get("kind") == "note":
            mm["actor"] = "system"
            if not mm.get("to") and display:
                mm["to"] = display
        if mm.get("role") == "assistant":
            seen_assistant = True
        if not mm.get("at"):
            nxt = next((j for j in known if j > i), None)
            prev = next((j for j in reversed(known) if j < i), None)
            if nxt is not None:
                mm["at"] = ats[nxt]
            elif prev is not None:
                mm["at"] = ats[prev]
            else:
                mm["at"] = str(base or "")
        brief = _wire_brief(mm.get("wire"), i)
        if brief is None:
            mm.pop("wire", None)
        else:
            mm["wire"] = brief
        out.append(mm)
    return out


def threadp(p):
    """工单群聊线程视图：工单档案 + PM/角色会话合并消息流 + 成员与角色实例清单。

    PM 与角色会话不分 tab，并入同一消息流；每条消息带 session/actor 标注发言者。
    会话被回收后，往来对话从工单留档 transcript 回填，结单后仍可回看。
    """
    ticket = p.get("ticket") or {}
    thread = p.get("thread") or {}
    role_threads = p.get("role_threads") or []
    transcript = ticket.get("transcript") or {}

    pm_sid = thread.get("id") or ticket.get("pm") or ""
    pm_messages = thread.get("messages") or []
    if not pm_messages:
        pm_messages = (transcript.get("pm") or {}).get("messages") or []
    status = thread.get("status") or ""
    if ticket.get("status") == "closed" and not status:
        status = "gone"

    # 消息时间轴：新消息自带 at；历史落盘没有时间戳的，用会话创建时刻 + 序位补齐，
    # 保证同一会话内单调递增，视图才能把工单历程事件按时间插进消息流而不是全堆在最前面。
    base = (thread.get("created") or thread.get("updated")
            or ticket.get("created") or ticket.get("updated"))
    merged = _stamp(pm_messages, pm_sid, "pm", base, "PM")

    # 长会话读取预算：默认只回最近 200 条，保留首条目标 + 最近上下文；其余由前端/接口
    # 按 omitted 计数提示分页，避免 700+ 条工单线程一次序列化把 1GB 机器拖到超时。
    limit = int(p.get("limit") or 200)
    total = len(merged)
    omitted = 0
    if limit > 0 and total > limit:
        keep_head = min(3, limit)
        merged = merged[:keep_head] + merged[-(limit - keep_head):]
        omitted = total - limit

    reg_by_sid = {(r or {}).get("session"): r for r in ticket.get("roles") or []}
    live_by_sid = {(r or {}).get("id"): r for r in role_threads}
    archived_by_sid = {(r or {}).get("session"): r for r in (transcript.get("roles") or [])}

    members = [{"session": pm_sid, "role": "pm", "display": "PM",
                "status": status, "kind": "pm", "task": ticket.get("goal") or "",
                "machine": _state_brief(thread),
                "todos": _todo_brief(thread)}]
    roles_out = []
    seen = {pm_sid}

    def add_role(sid, reg, live, archived):
        if not sid or sid == pm_sid or sid in seen:
            return
        seen.add(sid)
        actor = (live or {}).get("role") or (reg or {}).get("role") or sid
        display = (reg or {}).get("display") or (live or {}).get("name") or actor
        if live:
            rstatus = live.get("status") or "idle"
        else:
            rstatus = "gone"
        if ticket.get("status") == "closed":
            rstatus = "gone"
        members.append({"session": sid, "role": actor, "display": display,
                        "status": rstatus, "kind": (live or {}).get("kind") or "role",
                        "task": (reg or {}).get("task") or "",
                        "machine": _state_brief(live or archived),
                        "todos": _todo_brief(live or archived)})
        roles_out.append({"session": sid, "role": actor, "display": display,
                          "status": rstatus, "task": (reg or {}).get("task") or ""})
        msgs = (live or {}).get("messages") or (archived or {}).get("messages") or []
        merged.extend(_stamp(msgs, sid, actor,
                             (live or archived or {}).get("created")
                             or base, display))

    for sid, live in live_by_sid.items():
        add_role(sid, reg_by_sid.get(sid), live, archived_by_sid.get(sid))
    for sid, reg in reg_by_sid.items():
        add_role(sid, reg, live_by_sid.get(sid), archived_by_sid.get(sid))

    # 只读门禁一处算：结单或所在项目归档，都落到同一个 locked，前端四个控件共用。
    closed = ticket.get("status") == "closed"
    archived = p.get("project_archived") is True
    locked = closed or archived
    reason = ""
    if archived:
        reason = (p.get("tpl_lock") or {}).get("archived") or ""
    elif closed:
        reason = (p.get("tpl_lock") or {}).get("closed") or ""

    # 流程契约整份很大、前端又只读 members.machine；主线程里不要再带一份全量 machine。
    iso = p.get("iso") or (lambda v: v)
    meta = dict(thread.get("meta") or {})
    meta.pop("machine", None)
    return {
        "locked": locked,
        "lock_reason": reason,
        "frozen": bool(ticket.get("frozen")),
        "ticket": view({"rec": ticket, "iso": iso}),
        "thread": {"id": pm_sid, "name": thread.get("name") or "", "status": status,
                   "role": "pm",
                   "updated": iso(thread.get("updated") or ""), "meta": meta,
                   "machine": _state_brief(thread),
                   "todos": thread.get("todos") or [],
                   "messages": [dict(m, at=iso(m.get("at"))) for m in merged],
                   "total": total, "omitted": omitted},
        "roles": roles_out,
        "members": members,
    }


def thread(p):
    """线程定型：工单档案缺失返 not_found，否则交 threadp 拼视图。分支在模块内部。"""
    ticket = p.get("ticket")
    if ticket is None:
        tpl = p.get("tpl") or ""
        tid = p.get("id") or ""
        return err({"code": "not_found", "status": 404,
                    "message": tpl.format(id=tid) if tpl else ""})
    return threadp(p)


def _iso(p, value):
    """时间点成形由路由注入（模块不直接依赖 clock）：没注入就原样返回。"""
    fn = (p or {}).get("iso")
    return fn(value) if fn else value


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
    base = {k: rec.get(k) for k in ("id", "title", "goal", "project", "kind", "parent",
                                    "status", "pm", "created", "updated", "closed",
                                    "summary", "verdict", "auto_retrospective")}
    # 对外视图统一 ISO：落盘可存 epoch 秒或 ISO 文本两种历史形态，只在出参层转换。
    iso = p.get("iso") or (lambda v: v)
    for field in ("created", "updated", "closed"):
        base[field] = iso(base.get(field))
    iso = p.get("iso") or (lambda v: v)
    base.update({"children": rec.get("children") or [], "roles": rec.get("roles") or [],
                 "history": _shape_history(rec.get("history"), iso)})
    return base


def present(p):
    """读档后定型：缺档案返 not_found，否则返视图。分支在模块内部。"""
    rec = p.get("rec")
    if rec is None:
        tpl = p.get("tpl") or ""
        tid = p.get("id") or ""
        return err({"code": "not_found", "status": 404,
                    "message": tpl.format(id=tid) if tpl else ""})
    return view({"rec": rec})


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


def roles(p):
    return {"items": (p.get("rec") or {}).get("roles") or []}


def touch(p):
    """会话活动后刷新工单 updated：不改状态、不记 history，只更新最后活动时间。"""
    rec = dict(p.get("rec") or {})
    rec["updated"] = p.get("now") or ""
    return rec


def finish_apply(p):
    """session-finished 锁内提交：在 store.update 注入的最新盘档上链式应用标记。

    旧实现锁外读 ticket 快照，经 review_mark→usage_mark→touch 改完旧快照后用
    store.write 整档写回，merge_lists 只并 children/history，未点名的 roles/pm/
    status/meta 被旧值覆盖；并发 ticket-role-spawn 的 bindrole 注册 roles 因此被抹掉
    （L3 成员条只剩 PM 一路、L6 roles-chain 返工 pick 不到角色会话）。

    store.update 在 .cas.lock 内读最新盘档并注入 ``rec``，本函数在其上顺序跑三个
    纯标记，roles/pm/status/meta 等未点名字段随最新盘档原样保留；三个标记都只返回
    工单 dict，不读盘、不取锁，满足锁内纯函数约束。
    """
    rec = p.get("rec") if isinstance(p.get("rec"), dict) else {}
    marked = review_mark(dict(p, rec=rec))
    used = usage_mark(dict(p, rec=marked))
    return touch(dict(p, rec=used))


def note(p):
    rec = dict(p.get("rec") or {})
    text = (p.get("text") or "").strip()
    if not text:
        return rec  # 空备注不落盘：少一条记录，好过多一条脏记录
    rec.setdefault("history", []).append({"at": p.get("now") or "", "event": "note",
                                          "text": text})
    rec["updated"] = p.get("now") or ""
    return rec


def bindrole(p):
    """挂角色线：同一会话只留一条记录，重复派活只更新任务书，不并出第二条同岗线。

    之前按调用次数 append，PM 复用同一会话返工时会再写一条 role 记录，
    角色列表因此出现两条同 session 的岗位、状态机与前端计数都被重复计算。
    会话级身份才是唯一键；不同会话的同岗并行仍保留各自的记录。

    `reuse` 只由会话层幂等判定给出，记录行的 `reused` 与回执字段一起
    作为「复用/新建」的可审计标记（AC6），调用方不用再猜。
    """
    rec = dict(p.get("rec") or {})
    sid = p.get("session")
    reuse = bool(p.get("reuse"))
    # 逐行复制：命中行是原地改字段的，浅拷贝 list 会改到调用方传进来的 rec 上，
    # 同一份 rec 被判定多次时后一次会覆盖前一次的回执（脏数据就是这样长出来的）。
    roles = [dict(r or {}) for r in (rec.get("roles") or [])]
    hit = None
    for row in roles:
        if str(row.get("session") or "") == str(sid or ""):
            hit = row
            break
    if hit is not None:
        hit["role"] = p.get("role") or hit.get("role")
        hit["display"] = p.get("display") or hit.get("display") or p.get("role")
        hit["task"] = p.get("task") or hit.get("task") or ""
        hit["reused"] = True
    else:
        roles.append({"session": sid, "role": p.get("role"),
                      "display": p.get("display") or p.get("role"),
                      "task": p.get("task") or "", "status": "spawned",
                      "reused": reuse})
    rec["roles"] = roles
    rec["history"] = list(rec.get("history") or [])
    event = "role_reuse" if hit is not None else "role_spawn"
    rec.setdefault("history", []).append({"at": p.get("now") or "", "event": event,
                                          "text": "%s: %s" % (p.get("role"), p.get("task") or ""),
                                          "to": p.get("display") or p.get("role") or "",
                                          "to_kind": "role"})
    rec["updated"] = p.get("now") or ""
    return rec


def bindpm(p):
    rec = dict(p.get("rec") or {})
    rec["pm"] = p.get("session") or ""
    # PM 开工即离开排队态：状态表达工单生命周期，排队中只盖住建单后尚未派发的窗口
    if rec.get("status") == "queued":
        rec["status"] = "running"
    rec.setdefault("history", []).append({"at": p.get("now") or "", "event": "pm_start",
                                          "text": p.get("pm_text") or "",
                                          "to": p.get("session") or "PM", "to_kind": "pm"})
    rec["updated"] = p.get("now") or ""
    return rec


def bindchild(p):
    rec = dict(p.get("rec") or {})
    rec.setdefault("children", []).append(p.get("child"))
    tpl = p.get("tpl") or ""
    child = p.get("child") or ""
    rec.setdefault("history", []).append({"at": p.get("now") or "", "event": "child_split",
                                          "text": tpl.format(child=child) if tpl else "",
                                          "to": child, "to_kind": "ticket"})
    rec["updated"] = p.get("now") or ""
    return rec


def collect_session_ids(p):
    """结单回收名单：工单登记的 PM/角色会话 ∪ 会话目录里挂在本工单上的全部记录。

    登记名单可能漏挂异常退出的角色会话，再按会话记录的 ticket 字段兜底匹配，
    确保本工单会话不残留。纯计算不读盘；会话记录由闭环读盘后传入。
    """
    rec = p.get("rec") or {}
    tid = str(rec.get("id") or "")
    ids = []

    def add(sid):
        sid = str(sid or "").strip()
        if sid and sid not in ids:
            ids.append(sid)

    add(rec.get("pm"))
    for r in rec.get("roles") or []:
        add((r or {}).get("session"))
    for row in p.get("rows") or []:
        row = row or {}
        if str(row.get("ticket") or "") == tid:
            add(row.get("id"))
    return {"sids": ids}


def closefin(p):
    rec = dict(p.get("rec") or {})
    verdict = p["verdict"]
    rec["status"] = "closed"
    rec["summary"] = p.get("summary") or ""
    rec["verdict"] = verdict
    rec["closed"] = p.get("now") or ""
    rec["updated"] = p.get("now") or ""
    verdict_label = (p.get("accepted_text") or "") if verdict == "accepted" else (p.get("rejected_text") or "")
    summary = p.get("summary") or ""
    text = "%s%s" % (verdict_label, ("：" + summary) if summary else "")
    rec.setdefault("history", []).append({"at": p.get("now") or "", "event": "closed",
                                          "text": text})
    return rec


FREEZE_REASON = "manual_freeze"
# 人工冻结锁：react/_pure.FREEZE_REASON、sessions/_run_pure.FREEZE_REASON 同名同义
# （模块间禁 import，各持一份字面量，改一处必须同步其余）。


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
        rec.setdefault("history", []).append({"at": now, "event": "freeze", "text": text})
    rec["updated"] = now
    sessions, locked = [], []
    for item in p.get("sessions") or []:
        s = dict(item or {})
        meta = dict(s.get("meta") or {})
        if str(meta.get("role_state") or "") == "completed":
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
            s["meta"] = meta
            release.append(s.get("id"))
        sessions.append(s)
    if was_frozen or release:
        rec.setdefault("history", []).append({"at": now, "event": "unfreeze", "text": text})
        rec["updated"] = now
    return {"rec": rec, "sessions": sessions, "release": release}


def review_mark(p):
    """收尾评审落历程：repush 回催缺口 / pass 达标 / exhausted 卡点；waiting 不落事件。

    纯计算，不读盘；事件节点随工单写盘一起落。verdict 三态由 library.review 判定，
    各态说明文案由调用方传入，选哪条由本函数按 verdict 决定。
    """
    rec = dict(p.get("rec") or {})
    # 角色状态由系统每轮上报，PM 只看这一份，不再靠读报告猜进度。
    sid = str(p.get("session") or "")
    state = str(p.get("role_state") or "")
    stage = str(p.get("stage") or "")
    role = str(p.get("role") or "")
    for row in rec.get("roles") or []:
        if sid and str((row or {}).get("session") or "") == sid:
            row["status"] = state or "working"
            row["role_state"] = state or "working"
            row["stage"] = stage
            if role:
                row["role"] = role
            break
    verdict = p.get("verdict") or ""
    event_map = {"repush": ("repush", p.get("repush_text") or ""),
                 "pass": ("review_pass", p.get("pass_text") or ""),
                 "exhausted": ("exhausted", p.get("exhausted_text") or "")}
    hit = event_map.get(verdict)
    if not hit:
        return rec
    event, text = hit
    # 回催是发给具体岗位会话的，不是发给工单、更不是广播给全体；
    # 只有调用方显式带了接收岗位才改，旧调用/旧数据仍按工单归属，避免影响历史语义。
    to, to_kind = rec.get("id") or "", "ticket"
    if verdict == "repush" and p.get("to"):
        to, to_kind = str(p.get("to") or ""), str(p.get("to_kind") or "role")
    rec.setdefault("history", []).append({"at": p.get("now") or "", "event": event, "text": text,
                                          "to": to, "to_kind": to_kind})
    rec["updated"] = p.get("now") or ""
    return rec


def branch(p):
    """子单是否都结了：给需求当守卫。"""
    open_children = [c for c in p.get("children") or [] if c and c.get("status") != "closed"]
    return {"open": open_children, "all_closed": not open_children}


def pick(p):
    """按角色名/显示名/会话 id 找目标会话。"""
    for r in (p.get("rec") or {}).get("roles") or []:
        if p.get("target") in (r.get("role"), r.get("display"), r.get("session")):
            return {"session": r.get("session"), "role": r.get("role")}
    return {"session": "", "role": ""}


def task_receipt(p):
    """派活回执：只回结论形状，不背整档会话/工单（T-20261207-0002 遗留）。

    回执是给派活方做下一步决策的：谁接了活、复用还是新建、任务落没落、
    岗位现在什么状态、卡没卡。整档会话消息与工单历史留在各自读取口，
    回执保持小形状——超限会被输出分级落盘成派活方读不到的路径。
    """
    rec = p.get("rec") or {}
    meta = rec.get("meta") or {}
    blocked = meta.get("blocked") or {}
    return {"ticket": rec.get("ticket") or "", "project": rec.get("project") or "",
            "role": p.get("role") or rec.get("role") or "", "session": rec.get("id") or "",
            "reused": bool(p.get("reused")), "delivered": bool(p.get("delivered")),
            "status": rec.get("status") or "",
            "role_state": meta.get("role_state") or "",
            "stage": meta.get("stage") or "",
            "blocked_reason": str(blocked.get("reason") or "")}


def resolve_target(p):
    """归一消息目标：pm 走工单主会话，其余交 pick 找角色会话。分支在模块内部。"""
    rec = p.get("rec") or {}
    if p.get("target") == "pm":
        return {"session": rec.get("pm") or "", "role": "pm"}
    return pick(p)


def _rel_to_ticket(path, ticket):
    """交付件清单基准归到工单目录：artifacts 落的是 projects/<p>/tickets/<t>/<rel>，
    流程 checks 写的是工单内相对 glob（docs/pm/plan.md），不剥前缀永远匹配不上。
    纯字符串比较（工单号大小写不一致也算同一单）。"""
    marker = "/tickets/%s/" % str(ticket or "")
    low = path.lower()
    idx = low.find(marker.lower())
    if idx >= 0 and ticket:
        return path[idx + len(marker):]
    return path


def files_filter(p):
    if not p.get("ticket"):
        # 无工单号（对话型会话）不能把清单基准退化成全库：空单号当作"无交付件"。
        return {"ticket": p.get("ticket") or "", "items": []}
    items = p.get("items") or []
    pattern = p.get("pattern") or "**/*"
    items = [dict(it, path=_rel_to_ticket(it.get("path") or "", p.get("ticket")))
             for it in items]
    if pattern != "**/*":
        items = [it for it in items if _glob(it.get("path") or "", pattern)]
    return {"ticket": p.get("ticket"), "items": items}


def paths(p):
    """交付件条目清单 → 路径清单 + 字节账本，交流程校验；大小取清单的客观值。"""
    items = p.get("items") or []
    paths, sizes = [], {}
    for it in items:
        path = it.get("path") if isinstance(it, dict) else ""
        if not path:
            continue
        paths.append(path)
        sizes[path] = int((it.get("size") if isinstance(it, dict) else 0) or 0)
    return {"paths": paths, "sizes": sizes}


def err(p):
    return {"ok": False, "code": p.get("code") or "error",
            "status": p.get("status") or 400, "error": p.get("message") or ""}


def msg(p):
    """消息模板：模板文本与变量都由需求取来，这里只做填充。"""
    tpl = p.get("tpl") or p.get("fallback") or ""
    try:
        return {"text": tpl.format(**(p.get("vars") or {}))}
    except KeyError:
        return {"text": tpl}


def stale(p):
    """超过阈值没动、且还开着 —— 判定是纯比较，时间由 clock 给。"""
    rec = p.get("rec") or {}
    if rec.get("status") == "closed":
        return {"stale": False}
    idle = int(p.get("idle_seconds") or 0)
    limit = int(p.get("limit_seconds"))
    return {"stale": idle >= limit}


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


def usage_mark(p):
    """工单用量账本：按岗位会话归账，聚合总量、缓存命中率与成本估算。

    成本价目由调用方显式给（config llm.pricing，元/百万 tokens）；
    价目缺失只记 token 不折钱，纯函数不内置默认价。
    """
    rec = dict(p.get("rec") or {})
    usage = p.get("usage")
    sid = str(p.get("session") or "")
    if not sid or not isinstance(usage, dict) or not usage:
        return rec
    entry = {"role": str(p.get("role") or "")}
    for key in USAGE_KEYS:
        try:
            entry[key] = int(usage.get(key) or 0)
        except (TypeError, ValueError):
            entry[key] = 0
    book = dict(rec.get("usage") or {})
    roles = dict(book.get("roles") or {})
    roles[sid] = entry
    totals = {}
    for key in USAGE_KEYS:
        totals[key] = sum(int((row or {}).get(key) or 0) for row in roles.values())
    hit = totals["cache_hit_tokens"]
    miss = totals["cache_miss_tokens"]
    book["roles"] = roles
    book.update(totals)
    book["cache_hit_rate"] = round(hit / float(hit + miss), 4) if (hit + miss) > 0 else 0.0
    pricing = p.get("pricing") or {}
    if isinstance(pricing, dict) and pricing:
        cost = (hit * float(pricing.get("input_cache_hit") or 0)
                + miss * float(pricing.get("input_cache_miss") or 0)
                + totals["completion_tokens"] * float(pricing.get("output") or 0)) / 1000000.0
        book["cost_cny"] = round(cost, 6)
    rec["usage"] = book
    return rec
