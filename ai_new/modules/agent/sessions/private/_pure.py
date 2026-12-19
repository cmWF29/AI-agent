"""Create sessions, compose system messages, expose fields and trim context without disk or clock access."""
from __future__ import annotations


def _seed(system, intro, constraint=None, injected="", task=""):
    """会话开局消息：system 人设在前；流程约束独立成结构化消息；原始需求作为首条 user 在后。

    PM 一句话没说时，会话里也必须看得见"用户到底要什么"，否则工单是个空壳。
    """
    msgs = [{"role": "system", "content": system}]
    if constraint:
        msgs.append({"role": "system", "kind": "flow-context",
                     "constraint": constraint,
                     "content": constraint.get("content") or ""})
    if injected:
        msgs.append({"role": "user", "kind": "knowledge-context",
                     "content": "Reference material from knowledge-compose:\n" + injected})
    if task:
        msgs.append({"role": "user", "kind": "task-context",
                     "content": "Assigned task from the session creator:\n" + task})
    if intro:
        # role 仍是 user（模型需要把原始需求当输入），kind 只供前端：这是系统发给岗位的开局上下文，
        # 不能画成 PM 自己说的话。
        msgs.append({"role": "user", "kind": "note", "content": intro})
    return msgs


def refresh_constraint_message(p):
    """用最新流程约束块替换独立的 flow-context 消息；人设 system 与其余消息保留不动。

    约束块的结构化字段（constraint）与渲染文本（content）一并刷新；纯数据成形。
    """
    msgs = list(p.get("messages") or [])
    constraint = p.get("constraint") or {}
    if not constraint:
        return {"messages": msgs}
    content = constraint.get("content") or ""
    for i, m in enumerate(msgs):
        if m.get("kind") == "flow-context":
            msgs[i] = dict(m, constraint=constraint, content=content)
            break
    return {"messages": msgs}


def refresh_stage_message(p):
    """用最新阶段段替换首条 system 里的旧阶段段；其余人设/红线原文保留。

    阶段段标题取新阶段段首行（与 stage_block 输出一致）；纯函数不持有文案默认值。
    """
    msgs = list(p.get("messages") or [])
    stage = p.get("stage") or ""
    head = stage.split("\n", 1)[0].strip() if stage else ""
    for i, m in enumerate(msgs):
        if m.get("role") != "system":
            continue
        text = m.get("content") or ""
        if head and head in text:
            before = text.split(head, 1)[0].rstrip()
            text = (before + "\n\n" + stage).strip() if stage else before
        elif stage:
            text = (text.rstrip() + "\n\n" + stage).strip()
        msgs[i] = dict(m, content=text)
        break
    return {"messages": msgs}


def inject_assigned_message(p):
    """把工单已分派角色清单并入首条 system；已有同标题段先剥离再重写，避免重复注入。

    清单与标题由编排层传入，纯函数不持有岗位名与文案默认值。
    """
    msgs = list(p.get("messages") or [])
    heading = p.get("heading") or ""
    names = []
    for r in p.get("roles") or []:
        rn = r.get("role") if isinstance(r, dict) else r
        if rn and rn not in names:
            names.append(rn)
    if not heading or not names:
        return {"messages": msgs}
    block = heading + "\n" + "\n".join("- %s" % n for n in names)
    for i, m in enumerate(msgs):
        if m.get("role") != "system":
            continue
        cur = m.get("content") or ""
        if heading in cur:
            before = cur.split(heading, 1)[0].rstrip()
            cur = (before + "\n\n" + block).strip()
        else:
            cur = (cur.rstrip() + "\n\n" + block).strip()
        msgs[i] = dict(m, content=cur)
        break
    return {"messages": msgs}


def build(p):
    prefix = p.get("prefix") or ""
    prompt = p.get("prompt") or ""
    injected = p.get("injected") or ""
    task = p.get("task") or ""
    intro = p.get("intro") or ""
    system = (prefix + "\n" + prompt).strip()
    sid = "%s-%s" % (p.get("kind") or "role", p.get("seq") or 1)
    return {
        "id": sid, "kind": p.get("kind") or "role", "name": p.get("name") or sid,
        "ticket": p.get("ticket") or "", "role": p.get("role") or "",
        "project": p.get("project") or "",
        "scenario": p.get("kind") or "role",
        "status": "idle", "created": p.get("now") or "", "updated": p.get("now") or "",
        "max_steps": p.get("max_steps"),
        "meta": p.get("meta") or {},
        "summary": "",
        "messages": _seed(system, intro, p.get("constraint"), injected, task),
    }


def _machine_brief(rec):
    """流程状态机快照：阶段链与活跃集合，形状与 tickets 的 machine 一致，不带重字段。"""
    rec = rec or {}
    meta = rec.get("meta") or {}
    out = []
    for st in (rec.get("stages") or meta.get("stages") or []):
        if not isinstance(st, dict):
            continue
        out.append({"id": st.get("id") or "", "cn": st.get("cn") or st.get("id") or "",
                    "desc": st.get("desc") or "", "next": st.get("next") or [],
                    "terminal": bool(st.get("terminal"))})
    return {"flow": rec.get("flow") or meta.get("flow") or {},
            "stage": rec.get("stage") or meta.get("stage") or "",
            "initial": rec.get("initial") or (meta.get("machine") or {}).get("initial") or "",
            "active": rec.get("active") or meta.get("active") or [],
            "states": out}


def view(p):
    rec = p.get("rec") or {}
    return {"id": rec.get("id"), "kind": rec.get("kind"), "name": rec.get("name"),
            "ticket": rec.get("ticket"), "role": rec.get("role"),
            "project": rec.get("project"),
            "status": rec.get("status"),
            "created": rec.get("created"), "updated": rec.get("updated"),
            "summary": rec.get("summary") or "",
            "meta": rec.get("meta") or {},
            "machine": rec.get("machine") if isinstance(rec.get("machine"), dict)
            else _machine_brief(rec),
            "todos": rec.get("todos") or [],
            "stack": [{k: frame[k] for k in ("kind", "caller", "task", "todo_id") if k in frame}
                      for frame in rec.get("stack", [])],
            "practices": [{k: t[k] for k in ("practice_id", "input_kind", "status", "tool", "receipt", "delivery",
                                             "caller", "task", "dispatch", "return_to", "error", "usage",
                                             "request", "operation")
                           if k in t} for t in rec.get("practices", [])],
            "current_practice": (rec.get("in_flight") or {}).get("practice_id"),
            "messages": rec.get("messages") or []}


def present(p):
    """读档后定型：缺记录返 not_found，否则返视图。分支在模块内部。"""
    rec = p.get("rec")
    if rec is None:
        return missing({"id": p.get("id"), "tpl": p.get("tpl")})
    return view({"rec": rec})


def screen(p):
    items = []
    status = p.get("status")
    for rec in p.get("rows") or []:
        if not rec:
            continue
        if status and rec.get("status") != status:
            continue
        items.append(view({"rec": rec}))
    return {"items": items}


def gone(p):
    rec = dict(p.get("rec") or {})
    rec["status"] = "gone"
    rec["updated"] = p.get("now") or ""
    return rec


def machine_applyp(p):
    """把并入后的状态机契约写回会话快照；活跃态不在新契约内则回收，空则回退初始。纯数据成形。

    契约定形前先做合法性判定：状态集为空、初始态不在状态集、任一条边的两端不在状态集，
    都是非法状态机变更，直接拒绝并把原因交回调用方，不能先覆盖再让活跃态悄悄回收。
    """
    rec = dict(p.get("rec") or {})
    contract = p.get("contract") or {}
    bad = machine_defectp({"contract": contract})
    if bad["ok"] is False:
        return {"ok": False, "code": bad["code"], "error": bad["error"]}
    meta = dict(rec.get("meta") or {})
    meta["machine"] = contract
    by = contract.get("by_id") or {}
    active = [a for a in (meta.get("active") or []) if a in by]
    if not active:
        initial = contract.get("initial") or ""
        active = [initial] if initial else []
    meta["active"] = active
    rec["meta"] = meta
    # 空记录也要成形出基线字段：状态机是会话快照的一部分，缺 id/status/updated 会让下游
    # 视图把整行当脏数据丢掉；时间点只认调用方给的 now，不给就留空不伪造。
    rec.setdefault("id", contract.get("id") or "")
    rec.setdefault("status", active[0] if active else "idle")
    if not rec.get("status"):
        rec["status"] = active[0] if active else "idle"
    now = p.get("now")
    if now is not None:
        rec.setdefault("created", now)
        rec["updated"] = now
    else:
        rec.setdefault("created", None)
        rec.setdefault("updated", None)
    return rec


def machine_defectp(p):
    """状态机契约合法性：状态集非空、初始态存在、每条边的两端都在状态集里。"""
    contract = p.get("contract") or {}
    states = contract.get("states")
    # 状态集既可能给成 id→定义 的映射，也可能是 [{id, next}] 列表；两种都要认。
    if isinstance(states, dict):
        names = set(states)
    elif isinstance(states, list):
        names = {s.get("id") if isinstance(s, dict) else s for s in states}
    else:
        names = set()
    if not names:
        return {"ok": False, "code": "bad_machine", "error": "empty_states"}
    initial = contract.get("initial") or ""
    if initial and initial not in names:
        return {"ok": False, "code": "bad_machine", "error": "unknown_initial"}
    for edge in contract.get("edges") or []:
        if isinstance(edge, dict):
            ends = (edge.get("from"), edge.get("to"))
        elif isinstance(edge, (list, tuple)) and len(edge) == 2:
            ends = (edge[0], edge[1])
        else:
            return {"ok": False, "code": "bad_machine", "error": "unknown_edge_end"}
        if ends[0] not in names or ends[1] not in names:
            return {"ok": False, "code": "bad_machine", "error": "unknown_edge_end"}
    for stage in states if isinstance(states, list) else states.values():
        if not isinstance(stage, dict):
            continue
        for nxt in stage.get("next") or []:
            if nxt not in names:
                return {"ok": False, "code": "bad_machine", "error": "unknown_edge_end"}
    return {"ok": True}


def missing(p):
    tpl = p.get("tpl") or ""
    sid = p.get("id") or ""
    return {"ok": False, "code": "not_found", "status": 404,
            "error": tpl.format(id=sid) if tpl else ""}


def members(p):
    """群聊成员：真人 + 本会话岗位；称呼来自词表与本岗位 cn。"""
    tpl = p.get("tpl") or {}
    role = p.get("role") or ""
    return {"items": [
        {"role": "user", "display": tpl.get("member_user") or "", "status": "active"},
        {"role": role, "display": p.get("display") or role, "status": "active"},
    ]}


def record_path(p):
    """会话记录落盘相对路径：模板由需求层配置表给出，纯函数只填参。"""
    paths = p.get("paths") or {}
    t = paths.get("session") or ""
    sid = p.get("id") or ""
    return {"path": t.format(id=sid) if t else sid}


def wire_at(p):
    """按会话与消息序位取那一条的真实网络报文原文（请求体/响应原文）。

    群聊视图只带 wire 摘要，原文在这条需求上按需回读：seq 是会话 messages 的原始索引，
    与群聊里 brief 携带的 seq 同源，所以前端点开就能精确落到同一条。
    """
    rec = p.get("rec") or {}
    msgs = rec.get("messages") or []
    try:
        seq = int(p.get("seq"))
    except (TypeError, ValueError):
        seq = -1
    if seq < 0 or seq >= len(msgs):
        return {"ok": False, "code": "not_found", "status": 404,
                "error": p.get("tpl") or ""}
    m = msgs[seq] or {}
    w = m.get("wire")
    if not isinstance(w, dict) or not w.get("url"):
        return {"ok": False, "code": "no_wire", "status": 404,
                "error": p.get("tpl") or ""}
    return {"ok": True, "session": rec.get("id") or "", "seq": seq,
            "role": m.get("role") or "", "at": m.get("at") or "",
            "wire": w}


def role_name(p):
    """角色会话名：岗位标识 - 工单 id，纯拼装。"""
    return {"name": "%s-%s" % (p.get("role") or "", p.get("id") or "")}
