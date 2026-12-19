"""Append messages, update session status, finalize runs and count sessions by status."""
from __future__ import annotations

from . import _archive

# 推进/交付类工具：本轮调用过任一，才算有实质产出或编排动作；仅读类工具不算。
ADVANCE_TOOLS = {
    "artifact_write", "knowledge_write",
    "ticket_split", "ticket_close",
}
# 后台自动会话类型：由工单/编排派生、自主推进，不等用户插话；waiting 闸门只拦对话型会话。
AUTO_KINDS = {"pm", "role"}

# 在途（未空闲）状态：已排队/运行中/停滞待自愈。同岗已有在途会话时不重复 spawn。
ACTIVE_STATUSES = {"queued", "running", "stalled"}

# 机制性锁定原因：同签名循环 / 项目绑定错位 / 环境损坏。这类锁下自动重跑只会复读，
# 命中即停自动驱动、转人工；人工插话（kind=human）解禁一次重试。
# react/private/_pure.py 的 HOLD_REASONS 同名同义（模块间禁 import，各持一份字面量，
# 改一处必须同步另一处）。
HOLD_REASONS = ("bind_mismatch", "loop_detected", "env_broken")
# 人工冻结：工单被显式冻结时打的锁，同为再驱动门禁原因，但语义是「人叫停的」：
# 机制锁等人工插话解禁，冻结等解冻；两者都不自动续跑。react/_pure.FREEZE_REASON 同名同义。
FREEZE_REASON = "manual_freeze"


def appendmsg(p):
    rec = bind_sync(p)["rec"] if p.get("project") else dict(p.get("rec") or {})
    msgs = list(rec.get("messages") or [])
    msg = {"role": p.get("role") or "user", "content": p.get("text") or ""}
    # 每条消息必须带自己的发生时刻。缺了 at，群聊只能拿会话创建时刻按序位补，
    # 后发的人类消息会被排到会话最前面，页面停在底部时就像“消息被吞了”。
    if p.get("now"):
        msg["at"] = p["now"]
    # 闭环注入的回催/复盘提示不是真实用户发言：打 note 标记，前端归系统条展示；
    # role 仍留 user，作为下一轮给模型的指令输入。标记只供展示，不进 LLM 载荷。
    if p.get("kind"):
        msg["kind"] = p["kind"]
    if p.get("kind") == "human" and p.get("todo") is not None:
        target = p["todo"]
        if rec.get("meta", {}).get("serial"):
            raise ValueError("A Todo is a list item. Omit todo to address the ticket.")
        tasks = (n for row in rec.get("todos", []) for n in row.get("requests", [row]))
        if (not isinstance(target, str) or not target
                or not (rec.get("meta", {}).get("todo_tree") or rec.get("meta", {}).get("self_inquiry", {}).get("tree"))
                or not any(n.get("id") == target and not n.get("retired") for n in tasks)):
            raise ValueError("Address an existing, non-retired Todo in this session. No feedback delivered.")
        msg["todo"] = target
    # 问题卡的答复随真人消息一起落盘：qid 指回哪一张卡，answers 是结构化选择。
    # 前端据此把卡片锁成“已答复”；PM 侧仍只读正文 text，不靠这份展示元数据工作。
    if p.get("kind") == "human" and p.get("interrupt") is True:
        msg["interrupt"] = True
        if rec.get("pending_tool") and rec["meta"].get("recovery") and p.get("acknowledge") == rec["pending_tool"]:
            msg["acknowledge"] = p["acknowledge"]
    if p.get("qid"):
        msg["qid"] = str(p["qid"])[:80]
    if isinstance(p.get("answers"), (list, tuple)) and p.get("answers"):
        msg["answers"] = [x for x in p["answers"] if isinstance(x, dict)][:8]
    msgs.append(msg)
    rec["messages"] = msgs
    rec["updated"] = p.get("now") or ""
    # 人工插话即接管：机制锁（同签名循环/绑定错位/环境损坏）与人工冻结
    # （manual_freeze）都解禁一次重试，连续失败计数清零重来；失败总账（证据）
    # 保留，人工看得见上一轮撞过什么墙。
    if p.get("kind") == "human":
        meta = dict(rec.get("meta") or {})
        reason = str((meta.get("blocked") or {}).get("reason") or "")
        if reason in HOLD_REASONS or reason == FREEZE_REASON:
            meta.pop("blocked", None)
            meta.pop("role_state", None)
            meta.pop("err_streak", None)
            rec["meta"] = meta
    stage = str(p.get("stage") or "").strip()
    if stage and not (rec.get("meta") or {}).get("todo_owner"):
        meta = dict(rec.get("meta") or {})
        meta["stage"] = stage
        meta["active"] = [stage]
        rec["meta"] = meta
    if rec.get("status") in ("idle", "gone", None):
        rec["status"] = "queued"
    return rec


def _tail_text(rec):
    """末条模型正文：进度指纹的原料。

    只认 assistant 的真实正文（kind 为空）：滚动摘要每轮重写、系统备注
    都不算成文，否则空转轮永远"有进展"，熔断器形同虚设。"""
    for m in reversed(rec.get("messages") or []):
        if (m or {}).get("role") == "assistant" and not (m or {}).get("kind") \
                and str(m.get("content") or "").strip():
            return str(m["content"])
    return ""


def _tail_sig(text, digest):
    """末条正文指纹成形：长度 + 摘要片段。

    摘要也是能力：digest 由能力层经 codec.digest 算好传入，纯函数不自带
    hashlib（capability-routes 契约）。"""
    return ("t:%d:%s" % (len(text), str(digest or "")[:8])) if text else "t:0"


def _auto_signature(meta, stage, tail_sig):
    """自动推进的进度签名：阶段、清单勾选与真实动作证据都算进展。

    摘要变长不算进展：摘要每轮都会重写，把它计入签名会让空转轮永远
    被判定为"有进展"，熔断器形同虚设。但光看阶段/清单会把多轮真实落码误判成
    无进展（阶段不动、清单未勾），所以把写盘回执/命令/动作计数也计入：
    有真实动作就是阶段动作驱动在推进。末条正文指纹（tail_sig）同理：
    正在成文（写核查/交付报告）的轮次是真进展，复读同一段话的不是。
    """
    checked = ",".join(str(x) for x in ((meta.get("checklist") or {}).get("checked") or []))
    acts = "%d/%d/%d" % (len(meta.get("stage_actions") or []),
                         len(meta.get("stage_artifacts") or []),
                         len(meta.get("stage_commands") or []))
    return "\n".join([str(stage or ""), checked, acts, str(tail_sig or "")])[:400]


def _auto_step(meta, stage, tail_sig):
    """累计本阶段自动轮次与连续无进展次数；换阶段即清零。"""
    prev = dict(meta.get("auto") or {})
    same_stage = str(prev.get("stage") or "") == str(stage or "")
    sig = _auto_signature(meta, stage, tail_sig)
    runs = int(prev.get("runs") or 0) + 1 if same_stage else 1
    same = int(prev.get("same") or 0) + 1 if (same_stage and prev.get("sig") == sig) else 1
    return {"stage": str(stage or ""), "sig": sig, "runs": runs, "same": same}


def _stalled_text(p, auto):
    tpl = p.get("stalled_text") or ""
    if not tpl:
        return ""
    try:
        return tpl.format(runs=auto.get("runs"), same=auto.get("same"))
    except (KeyError, IndexError):
        return tpl


def _retrospect_enabled(p):
    """复盘开关：工单级标记优先；工单未显式设置时回退全局默认。兜底判定在纯函数内。"""
    ticket = p.get("retrospect_enabled")
    if ticket is not None:
        return bool(ticket)
    return bool(p.get("retrospect_default"))


def _sig(m):
    return _msg_id(m) or ("sig",) + _msg_sig(m)


def _merge_tail(base, msgs):
    """快照尾部有、本轮消息里丢了的条目按原位补回；公共前缀之前的压缩结果不动。"""
    base = list(base or [])
    msgs = list(msgs or [])
    prefix = 0
    while prefix < len(base) and prefix < len(msgs) \
            and _sig(base[prefix]) == _sig(msgs[prefix]):
        prefix += 1
    seen = {_sig(m) for m in msgs}
    # 只补对话条目：system 每轮重刷，补回来会变成两份人设
    tail = [m for m in base[prefix:]
            if _sig(m) not in seen and (m or {}).get("role") != "system"]
    return msgs[:prefix] + tail + msgs[prefix:] if tail else msgs


def _with_later(msgs, latest):
    """盘上比快照多出来的尾部消息：本会话跑着的时候人插进来的发言，必须接着带上。"""
    msgs = list(msgs or [])
    fresh = list((latest or {}).get("messages") or [])
    extra = fresh[len(msgs):] if len(fresh) > len(msgs) else []
    return msgs + extra if extra else msgs


def bind_check(p):
    """会话项目绑定核验：项目归属以工单为单一真相源，会话只是副本。

    副本与工单不一致（会话复用不更新绑定，T-20261207-0002 的 bug）即错位：
    以工单为准纠正副本、留证据、落 bind_mismatch 锁交 PM/人工；工单没有项目
    字段时不动副本（无权威可依）。两处真相只留一处——工单那一处。"""
    sp = str(p.get("session_project") or "")
    tp = str(p.get("ticket_project") or "")
    if not tp:
        return {"ok": True, "code": "unchecked", "project": sp, "changed": False}
    if sp and sp != tp:
        return {"ok": False, "code": "bind_mismatch", "project": tp,
                "session_project": sp, "ticket_project": tp, "changed": True}
    return {"ok": True, "code": "ok" if sp else "adopted",
            "project": tp, "changed": sp != tp}


def mark(p):
    rec = dict(p.get("rec") or {})
    # 取快照到标 running 之间，人可能又发了一条：写 running 前先接上，不能覆盖掉。
    rec["messages"] = _with_later(rec.get("messages"), p.get("latest"))
    meta = dict(rec.get("meta") or {})
    # 绑定根修：项目归属只信工单。副本错位→按工单纠正+留证据+落锁交 PM；
    # 已纠正过的错位再来即自愈解锁（bind 锁一轮即解，loop/env 锁须人工）。
    bind = bind_check({"session_project": rec.get("project"),
                       "ticket_project": p.get("ticket_project")})
    if bind.get("code") == "bind_mismatch":
        meta["bind_fix"] = {"from": bind.get("session_project"),
                            "to": bind.get("ticket_project"),
                            "at": str(p.get("now") or "")}
        meta["role_state"] = "blocked"
        meta["blocked"] = {"reason": "bind_mismatch",
                           "stage": str(meta.get("stage") or ""), "missing": []}
        rec["project"] = bind.get("project") or rec.get("project") or ""
    elif meta.get("bind_fix") and \
            str((meta.get("blocked") or {}).get("reason") or "") == "bind_mismatch":
        # 绑定已按工单纠正：单一真相源生效即自愈，解绑定位锁。
        meta.pop("blocked", None)
        meta.pop("role_state", None)
    elif bind.get("changed"):
        rec["project"] = bind.get("project") or rec.get("project") or ""
    rec["meta"] = meta
    rec["status"] = p["status"]
    rec["updated"] = p.get("now") or ""
    return rec


def bind_sync(p):
    """挂接/复用时同步项目绑定（T-20261207-0002）：项目归属只信工单，副本随写入归一。

    显式入参给权威项目（调用方从工单侧取），副本一致就不动；不一致即纠正副本、
    留 bind_fix 证据。写入点先归一，错项目就不会带进沙箱；mark 的错位锁只兜
    从未被同步过的历史脏数据。权威项目为空时不动副本（无权威可依）。
    """
    rec = dict(p.get("rec") or {})
    tp = str(p.get("project") or "")
    sp = str(rec.get("project") or "")
    if not tp or tp == sp:
        return {"rec": rec, "changed": False, "from": sp, "to": sp}
    meta = dict(rec.get("meta") or {})
    meta["bind_fix"] = {"from": sp, "to": tp, "at": str(p.get("now") or "")}
    rec["project"] = tp
    rec["meta"] = meta
    return {"rec": rec, "changed": True, "from": sp, "to": tp}


def _msg_id(m):
    """消息身份优先用显式 id；缺 id 的旧条目退回内容签名，保证老存档也能合并。"""
    return str((m or {}).get("id") or "") or None


def _merge_latest(msgs, latest):
    """收尾写盘前的读-改-写合并：以本轮快照为主序，把盘上最新存档里
    本轮没包含的消息按原有相对顺序补回，按消息 id 去重。

    为什么不只接尾部：一轮在跑时人可能通过复用会话追加新任务，落盘位置在
    本轮快照之后（尾部）也可能夹在中间（前缀已被本轮重建丢弃）。只看长度截尾
    会把中间插入的消息判成“已包含”，收尾即覆盖丢失。
    顺序规则：保持盘上已有的相对顺序；本轮新产出（盘上没有的）跟在其前面最近
    一条已存在消息之后，因此重复收尾结果不变（幂等）。
    """
    run = list(msgs or [])
    disk = list((latest or {}).get("messages") or [])
    # 系统块每轮从当前岗位/流程重算，盘上的旧 system 是历史快照：
    # 把它们补回视图会让模型同时看到多份人设和已淘汰阶段，直接丢弃，只补对话消息。
    disk = [m for m in disk if (m or {}).get("role") != "system"]
    if not disk:
        return run

    seen = set()
    for m in run:
        seen.add(_sig(m))
    # 盘上有、本轮没有的：真·插话/追加任务，必须补回
    missing = [m for m in disk if _sig(m) not in seen]
    if not missing:
        return run
    missing_keys = {_sig(m) for m in missing}
    # 盘上顺序锚点：每条 missing 之前最后一条“本轮也有”的消息
    anchors = {}
    prev = None
    for m in disk:
        k = _sig(m)
        if k in missing_keys:
            if k not in anchors:
                anchors[k] = prev
        else:
            prev = k
    out, placed = [], set()

    def flush_before(anchor):
        for m in missing:
            k = _sig(m)
            if k not in placed and anchors.get(k) == anchor:
                out.append(m)
                placed.add(k)

    flush_before(None)
    for m in run:
        out.append(m)
        flush_before(_sig(m))
    return out


def commit(p):
    """会话活档的锁内最终提交（store.update 的纯函数）。

    背景：session-run 收尾与 session-send 追加是两个并发写者，旧实现各自
    「读整档→算完→store.write 整档覆盖」，运行中真人插话会被旧快照收尾抹掉
    （L6 roles-chain 实测 PM 并发标记零落盘）。store.update 在 .cas.lock 内
    读最新盘档并注入 ``rec``，本函数以本轮 worker 结果 ``value`` 为权威底档，
    只把锁内盘上比本轮多出的对话消息按 id 合并回来：

    - ``value`` 的 status/result/summary/meta/usage/归档裁剪后的 messages 一律以本轮为准；
    - 盘上多出的消息若是归档已移走的冷段（``cold`` 段内消息身份），不得复活；
    - system 块每轮重算，盘上旧 system 不补回（复用 ``_merge_latest`` 的过滤）。
    """
    disk = p.get("rec") if isinstance(p.get("rec"), dict) else {}
    value = p.get("value")
    if not isinstance(value, dict):
        return {"ok": False, "code": "missing_value"}
    worker = dict(value)
    disk_msgs = list(disk.get("messages") or [])
    cold_keys = set()
    for seg in (p.get("cold") or []):
        if isinstance(seg, dict):
            for m in (seg.get("messages") or []):
                cold_keys.add(_sig(m))
    if cold_keys:
        disk_msgs = [m for m in disk_msgs if _sig(m) not in cold_keys]
    worker["messages"] = _merge_latest(list(worker.get("messages") or []),
                                       {"messages": disk_msgs})
    return worker


def _msg_sig(m):
    """消息身份：检查点会在运行中把本轮消息写回 latest，收尾时不能把同一批再拼一遍。"""
    calls = tuple(str(c.get("id") or "") for c in ((m or {}).get("tool_calls") or []) if isinstance(c, dict))
    return (str((m or {}).get("role") or ""), str((m or {}).get("content") or ""),
            str((m or {}).get("name") or ""),
            str((m or {}).get("tool_call_id") or ""), calls, str((m or {}).get("at") or ""),
            str((m or {}).get("kind") or ""))


def _trim_wires(msgs, keep):
    """归档瘦身：只留最近 N 条带完整上游报文的回合，旧回合保留正文与工具回执。

    会话文件因此不再随轮次线性膨胀；原报文是审计辅助，不是模型上下文。
    """
    if keep <= 0:
        return msgs
    out = list(msgs)
    seen = 0
    for i in range(len(out) - 1, -1, -1):
        m = out[i]
        if not (m or {}).get("wire"):
            continue
        seen += 1
        if seen > keep:
            m2 = dict(m)
            m2.pop("wire", None)
            m2["wire_archived"] = True
            out[i] = m2
    return out


def wire_bundle(p):
    """旁路报文文件路径与正文：本轮没有报文时也给出可写空文件，避免空路径掀翻收尾。"""
    sid = str(p.get("sid") or "_")
    path = str(p.get("path") or "") or ("wire/%s/_empty.jsonl" % sid)
    return {"path": path, "text": str(p.get("text") or "")}


def wire_layout(p):
    """会话旁路报文的目录布局：glob 的 root 与删除路径前缀。

    路径拼接只在纯函数里做一次；需求层不做字符串装配，能力层也不认业务目录。
    """
    sid = str(p.get("sid"))
    return {"root": "wire/%s" % sid, "prefix": "wire/%s/" % sid}


def wire_prune_p(p):
    """旁路报文文件的保留裁决：按文件名（时间戳定长前缀，字典序即时间序）只留最近 keep 份。

    这里只回答"哪些该删"，不碰文件系统；keep 必须由调用方显式给出（不在函数里设默认），
    因为保留几轮是部署口径，不是代码里的隐含约定。
    """
    paths = [str(x) for x in (p.get("paths") or []) if str(x)]
    keep = int(p.get("keep"))
    max_bytes = int(p.get("max_bytes"))
    # 输出路径前缀由调用方显式给：裁决只认文件名，拼目录是编排层的布局知识。
    prefix = str(p.get("prefix"))
    sizes = p.get("sizes") or {}
    ordered = sorted(paths)
    cut = max(0, len(ordered) - max(0, keep))
    drop, kept = ordered[:cut], ordered[cut:]
    # 份数够少也可能体积超限（单轮报文可达数 MB）：再从新到旧累计，超上限的更早文件一并删。
    if max_bytes > 0 and kept:
        # 最新一份无条件保留：它可能正是本轮刚写的报文，删了等于本轮没有取证。
        newest = kept[-1]
        total, kept2 = int(sizes.get(newest) or 0), [newest]
        for rel in reversed(kept[:-1]):
            size = int(sizes.get(rel) or 0)
            if total + size > max_bytes:
                drop.append(rel)
            else:
                total += size
                kept2.append(rel)
        kept = list(reversed(kept2))
    return {"drop": [prefix + x for x in sorted(drop)],
            "kept": [prefix + x for x in kept]}


def _role_state(stage, meta, check, failed):
    """系统裁决角色状态：completed / blocked / failed / working。

    模型可以停在任意阶段，但状态不能由模型自称。终态且门禁通过才算 completed；
    终态门禁拒绝或连续两轮停在终态不再前进，直接 blocked，交 PM/人工裁决。
    """
    terminals = (meta.get("machine") or {}).get("terminals") or []
    code = str((check or {}).get("code") or "")
    ok = bool((check or {}).get("ok"))
    terminal = str(stage or "") in set(str(x) for x in terminals)
    # 机制锁优先：loop_detected/bind_mismatch/env_broken 是环境/绑定证据，
    # 重跑只会复读；锁不解除就一直是 blocked，自动轨停手、交 PM/人工。
    held = str((meta.get("blocked") or {}).get("reason") or "")
    if held in HOLD_REASONS:
        return "blocked", held
    if failed:
        # 机械签名裁决的失败不是 run_failed：同签名循环/绑定错位按证据落 blocked，
        # 其余失败照旧 failed。异常场景不再有“非终态无限停滞”的真空区。
        code = str((meta.get("last_error") or {}).get("code") or "")
        if code in HOLD_REASONS:
            return "blocked", code
        return "failed", "run_failed"
    if terminal and ok and code == "ok":
        return "completed", ""
    if code in ("checklist_unmet", "forbidden_hit", "condition_unmet", "verdict_unmet"):
        return "blocked", code
    if terminal:
        turns = int(meta.get("terminal_turns") or 0) + 1
        meta["terminal_turns"] = turns
        if turns >= 2:
            return "blocked", "terminal_stall"
    else:
        meta.pop("terminal_turns", None)
    return "working", ""


def finish(p):
    rec = dict(p.get("rec") or {})
    limit = int(p.get("result_chars"))
    out = p.get("out") or {}
    base = list(rec.get("messages") or [])
    msgs = list(out.get("messages") or base)
    # 本轮若从更早的入参重建消息，快照尾部（运行中插进来的话）会被落下，先补回去
    msgs = _merge_tail(base, msgs)
    # 运行期间用户又发了消息（复用会话追加任务/插话）：它们在 latest 里，不在本轮快照里，
    # 收尾必须按 id 合并回盘上消息，否则旧快照整体覆写就把新任务丢了。
    # 轮内检查点也会把本轮 assistant/tool 消息写进 latest，按 id 去重后不会重复落库。
    msgs = _merge_latest(msgs, p.get("latest"))
    # 收尾顺带把历史版本内联的报文正文换成指针：读一次、写一次就完成瘦身，
    # 存量记录不需要额外迁移步骤也能在下一轮掉到只留指针。
    msgs = _archive.wire_strip({"rec": {"messages": msgs}})["rec"]["messages"]
    rec["messages"] = _trim_wires(msgs, int(p.get("wire_keep") or 0))
    rec["status"] = "idle"
    rec["steps"] = out.get("steps") or 0
    # 滚动摘要：本轮 react 产出新摘要就回填；未产出（打断/失败/首轮）保留旧摘要。
    if out.get("summary") is not None:
        rec["summary"] = out.get("summary") or ""
    if out.get("memory") is not None:
        rec["memory"] = out.get("memory")
    # 工具声明的会话补丁（如 todo）只改在轮内快照上；收尾必须回写，否则清单永远不落盘。
    if out.get("todos") is not None:
        rec["todos"] = out.get("todos")
    rec["updated"] = p.get("now") or ""
    meta = dict(rec.get("meta") or {})
    # 动作账本随 react 结果回传：只存在轮内快照会随收尾丢失，下一轮门禁就查不到证据。
    if out.get("stage_actions") is not None:
        meta["stage_actions"] = list(out.get("stage_actions") or [])
    if out.get("stage_artifacts") is not None:
        meta["stage_artifacts"] = list(out.get("stage_artifacts") or [])
    if out.get("stage_commands") is not None:
        meta["stage_commands"] = list(out.get("stage_commands") or [])
    # 用量账本跨轮累计由 react 计好随结果回传：这里只落盘，token 成本才有账可查。
    if out.get("usage") is not None:
        meta["usage"] = dict(out.get("usage") or {})
    # 失败账本必须随轮落盘，失败轮也不例外：它是跨轮“同签名已失败 N 次”的证据源，
    # 丢了它压缩就丢失败记忆，下一轮只会原样重试同一条路。
    if out.get("err_ledger") is not None:
        meta["err_ledger"] = dict(out.get("err_ledger") or {})
    if out.get("err_streak") is not None:
        meta["err_streak"] = dict(out.get("err_streak") or {})
    if p.get("tools") is not None:
        meta["tools"] = p.get("tools")
    failed = out.get("failed")
    # 后端未答复的原因落进会话面，供视图透出；成功一轮后清除上一次的错误痕迹
    if failed:
        meta["last_error"] = {"code": failed.get("code") or "", "error": failed.get("error") or ""}
    else:
        meta.pop("last_error", None)
    stage = out.get("stage")
    prev_stage = str(meta.get("stage") or "")
    stage_check = p.get("stage_check") or {}
    # 动作点的迁移已经按证据裁决过：react 只有在 library.stage_transition 放行时
    # 才会回带新阶段。这里若再用「源态清单 + 清空后的动作证据」复检，就会把一次
    # 合法迁移判成 checklist_unmet，阶段卡死在原态、下一轮工具也不换。终态也一样：
    # 进入终态的清单与交付件由动作点那次 stage_transition 校验，禁止二次误判。
    if (stage and prev_stage and p.get("stage_approved")
            and stage != prev_stage
            and not stage_check.get("ok")
            and stage_check.get("code") == "checklist_unmet"):
        stage_check = {"ok": True, "stage": stage, "active": [stage]}
    # 阶段只能落在岗位自身契约内：即使校验结果缺失或模型乱报，也不能把 implement
    # 这种不属于 reviewer 的阶段写进会话，否则下一轮工具/职责全错位。
    by_id = ((meta.get("machine") or {}).get("by_id") or {})
    valid = stage_check.get("stage") or stage
    if by_id and valid not in by_id:
        valid = str(meta.get("stage") or "") or str((meta.get("machine") or {}).get("initial") or "")
        if valid not in by_id:
            valid = next(iter(by_id), "")
    stage = valid or stage
    if stage_check:
        active = stage_check.get("active")
        if active is None:
            active = [stage] if stage else []
        if stage_check.get("ok"):
            meta.pop("stage_alert", None)
            meta.pop("gate_alert", None)
        else:
            meta["stage_alert"] = {"code": stage_check.get("code") or "",
                                   "nxt": out.get("stage") or "",
                                   "missing": stage_check.get("missing") or []}
            # 清单缺项/踩红线/交付件条件未达标单独落一份，群聊与岗位页都能读到"哪一条没过"；
            # missing_detail 带上"缺哪条、补什么"，PM/群聊不能只看到裸 gid。
            if stage_check.get("code") in ("checklist_unmet", "forbidden_hit", "condition_unmet"):
                alert = {"code": stage_check.get("code") or "",
                         "missing": stage_check.get("missing") or [],
                         "violations": stage_check.get("violations") or []}
                if stage_check.get("missing_detail"):
                    alert["missing_detail"] = list(stage_check.get("missing_detail") or [])
                meta["gate_alert"] = alert
            else:
                meta.pop("gate_alert", None)
        if stage_check.get("ok"):
            meta["checklist"] = {"checked": list(out.get("checklist") or []),
                                 "violations": list(out.get("violations") or [])}
        else:
            # 迁移被拒时模型常只报目标态清单，源态已交证据不能被清空：
            # 保留上一轮盘点，否则每被拒一次都要重做一遍已完成项。
            prior = meta.get("checklist") or {}
            meta["checklist"] = {
                "checked": list(prior.get("checked") or []),
                "violations": list(out.get("violations") or prior.get("violations") or [])}
        if active:
            meta["active"] = active
    if p.get("ticket_status") == "closed":
        # 工单已经结单，主会话不能还停在“需求受理”。模型收口常常不写 stage，
        # 但结单事实是权威的：直接落到本流程终态，避免 UI 永远显示旧阶段。
        terminals = (meta.get("machine") or {}).get("terminals") or []
        if terminals:
            stage = terminals[-1]
            meta["active"] = [stage]
            meta.pop("stage_alert", None)
            meta.pop("gate_alert", None)
    if stage:
        # 动作证据只对当前阶段有效：换阶段即清零，required_tools 不能跨阶段复用。
        if stage != prev_stage:
            meta["stage_actions"] = []
        meta["stage"] = stage
    # 验收结论只落白名单三态；正文里的“accepted”不进这里，也不参与上面迁移。
    if str(out.get("verdict") or "") in ("accepted", "rejected", "blocked"):
        meta["verdict"] = str(out.get("verdict"))
    state, reason = _role_state(stage, meta, stage_check, bool(failed))
    meta["role_state"] = state
    if state == "blocked":
        blocked = {"reason": reason, "stage": stage,
                   "missing": list((stage_check or {}).get("missing") or [])}
        if (stage_check or {}).get("missing_detail"):
            blocked["missing_detail"] = list(stage_check.get("missing_detail") or [])
        meta["blocked"] = blocked
    else:
        meta.pop("blocked", None)
    rec["meta"] = meta
    last = out.get("last") or {}
    if out.get("cancelled"):
        rec["result"] = {"summary": p.get("cancelled_text") or "", "at": p.get("now") or "", "cancelled": True}
    elif failed:
        rec["result"] = {"summary": (failed.get("error") or p.get("no_reply_text") or "")[:limit],
                         "at": p.get("now") or "", "failed": True}
    else:
        rec["result"] = {"summary": (last.get("content") or "")[:limit], "at": p.get("now") or ""}
    return rec


def resume_plan(p):
    """启动/周期回收：没干完的会话一律自动续跑，不设人工确认门槛。

    拾取以岗位工作态为真相：role_state 非终态（working/blocked/failed）即没干完；
    role_state 缺失的会话只在 status=running/queued（崩在中途/建了没跑）时拾取。
    收尾残局留下的 done/idle 但 role_state=working 的会话同样拉起——重启不恢复的
    根因就在这类行上；role_state=completed 的不拉起。正在跑的（active）跳过，
    不重复派发，启动回收与周期巡检共用本函数，防双跑。
    resume  开关开且未超并发上限：标记中断痕迹、续跑计数 +1，复位 idle 交编排层重新驱动；
    stale   机制锁（同签名循环/绑定错位/环境损坏）与人工冻结（manual_freeze）不自动
    拉起：机制锁等人工插话解禁，冻结等解冻或人工插话，只复位 idle，不占 resume 名额。
    纯比较与字段定型，时间与文案由编排层给；落盘与派发都交编排层。
    """
    now = p.get("now") or ""
    resume_text = p.get("resume_text") or ""
    stale_text = p.get("stale_text") or ""
    enabled = bool(p.get("enabled", True))
    max_n = int(p.get("max") or 0)
    active = set(p.get("active") or [])
    resume, stale, count = [], [], 0
    for item in p.get("rows") or []:
        rec = dict((item or {}).get("rec") or {})
        meta = dict(rec.get("meta") or {})
        path = (item or {}).get("path")
        sid = rec.get("id")
        role_state = str(meta.get("role_state") or "")
        status = str(rec.get("status") or "")
        # 没干完的真相在岗位工作态：终态 completed 不拉起；role_state 缺失的
        # 全局常驻会话只在崩在 running/queued 时拾取。
        queued_input = meta.get("serial") and status == "queued"
        if meta.get("serial") and meta.get("recovery") and role_state == "blocked" and not queued_input:
            continue
        pending = queued_input or role_state in ("working", "blocked", "failed") or (
            not role_state and status in ("running", "queued"))
        if not pending:
            continue
        # 在跑的不重复派发：周期巡检与启动回收都走这里。
        if sid and sid in active:
            continue
        # 再驱动门禁：机制锁（同签名循环/绑定错位/环境损坏）与人工冻结
        # （manual_freeze）会话启动也不续跑，归 stale 等人工插话/解冻解锁，
        # 不占 resume 名额。react/run_hold 同口径（那边拦派发，这边拦启动认领）。
        reason = str((meta.get("blocked") or {}).get("reason") or "")
        if reason in HOLD_REASONS or reason == FREEZE_REASON:
            meta["last_error"] = {"code": "redrive_held" if reason in HOLD_REASONS
                                  else FREEZE_REASON, "error": stale_text}
            rec["meta"] = meta
            rec["status"] = "idle"
            rec["updated"] = now
            stale.append({"path": path, "rec": rec, "id": sid})
            continue
        if enabled and (max_n <= 0 or count < max_n):
            meta["last_error"] = {"code": "interrupted_on_boot", "error": resume_text}
            meta["resumed"] = int(meta.get("resumed") or 0) + 1
            rec["meta"] = meta
            rec["status"] = "idle"
            rec["updated"] = now
            resume.append({"path": path, "rec": rec, "id": sid})
            count += 1
        else:
            meta["last_error"] = {"code": "interrupted_on_boot", "error": stale_text}
            rec["meta"] = meta
            rec["status"] = "idle"
            rec["updated"] = now
            stale.append({"path": path, "rec": rec, "id": sid})
    return {"resume": resume, "stale": stale}


def stuck_plan(p):
    """运行期自愈扫描：把卡在 running 但已无在途任务、或停滞超阈值的会话复位 idle。

    - missing_task：运行表已无对应未完成任务（任务收尾/异常丢失，记录没复位）；
    - stalled：仍在运行表，但距上次更新已超停滞阈值，按卡死保守复位。
    复位只落盘为 idle，不自动重跑；续跑交启动 resume 或人工触发。纯比较定型，
    时间换算与落盘交编排/能力层。
    """
    enabled = bool(p.get("enabled", True))
    active = set(p.get("active") or [])
    idle_limit = int(p.get("idle_seconds") or 0)
    stale_text = p.get("stale_text") or ""
    now = p.get("now") or ""
    stuck, keep = [], []
    for item in p.get("rows") or []:
        rec = dict((item or {}).get("rec") or {})
        sid = rec.get("id")
        if rec.get("status") != "running":
            continue
        in_active = sid in active
        idle = int((item or {}).get("idle_seconds") or 0)
        missing_task = not in_active
        stalled = in_active and idle_limit > 0 and idle >= idle_limit
        if enabled and (missing_task or stalled):
            meta = dict(rec.get("meta") or {})
            code = "stuck_missing_task" if missing_task else "stuck_stalled"
            meta["last_error"] = {"code": code, "error": stale_text}
            rec["meta"] = meta
            rec["status"] = "idle"
            rec["updated"] = now
            stuck.append({"path": (item or {}).get("path"), "rec": rec, "id": sid})
        else:
            keep.append(sid)
    return {"stuck": stuck, "keep": keep}


def reply(p):
    rec = p.get("rec") or {}
    msgs = rec.get("messages") or []
    last = next((m for m in reversed(msgs) if m.get("role") == "assistant"), None)
    return {"id": rec.get("id") or p.get("id"), "status": rec.get("status"),
            "content": (last or {}).get("content") or "", "steps": rec.get("steps", 0)}


def statsp(p):
    statuses = {}
    for it in p.get("items") or []:
        key = it.get("status") or "unknown"
        statuses[key] = statuses.get(key, 0) + 1
    return {"active": sum(1 for it in (p.get("items") or []) if it.get("status") == "running"),
            "max_concurrent": int(p.get("max") or 0), "statuses": statuses}


# 复用态：除 gone（已注销）外都算“该岗位在本工单还有会话”。
# 真实数据里工单角色行是 spawned、空闲会话是 idle，只认 queued/running/stalled
# 会把闲置会话判成不存在，于是重复 spawn 又造一条，同岗并发互相覆盖。
REUSE_EXCLUDED_STATUSES = {"gone"}
# 活跃态优先：有在途会话就先交给它，其次才轮到空闲/已派生的历史会话。
REUSE_ACTIVE_STATUSES = {"queued", "running", "stalled"}
# 脏数据兜底：状态相同时按 id 定序，保证同一输入每次选中的是同一条。
REUSE_FALLBACK_STATUSES = {"spawned", "idle"}


def _reuse_rank(rec):
    status = str(rec.get("status") or "")
    if status in REUSE_ACTIVE_STATUSES:
        return 0
    if status in REUSE_FALLBACK_STATUSES:
        return 1
    return 2


def _reuse_order(rec):
    # 新的在前：created 越大越新，updated 作次序，id 兜底保证全序。
    try:
        created = float(rec.get("created") or 0)
    except (TypeError, ValueError):
        created = 0.0
    try:
        updated = float(rec.get("updated") or 0)
    except (TypeError, ValueError):
        updated = 0.0
    return (_reuse_rank(rec), -created, -updated, str(rec.get("id") or ""))


def reuse_target(p):
    """复用目标：同 ticket、同 role、未 gone 的会话里做确定性选择。

    纯形状判定，不读盘、不取时钟。选择规则（同一输入结果恒定）：
    1) 活跃（queued/running/stalled）优先，其次 spawned/idle 等非 gone 态；
    2) 同档内 created 新者优先，再 updated，最后按 id 升序兜底。
    历史脏数据里有多条同岗会话时只选一条，不合并也不删除（清理另开工单）。
    """
    ticket = str(p.get("ticket") or "")
    role = str(p.get("role") or "")
    if not ticket or not role:
        return {"item": None}
    dups = [rec for rec in (p.get("records") or [])
            if isinstance(rec, dict)
            and str(rec.get("ticket") or "") == ticket
            and str(rec.get("role") or "") == role
            and str(rec.get("status") or "") not in REUSE_EXCLUDED_STATUSES]
    if not dups:
        return {"item": None}
    dups.sort(key=_reuse_order)
    return {"item": dups[0]}


def active_same_role(p):
    """同工单同岗在途查重：筛出同 ticket、同 role 且状态在途的已有会话。

    纯形状判定，不读盘、不取时钟；ticket 或 role 任一为空时不并线，返回空。
    编排重试/重复触发时，spawn 据此复用已有在途会话，避免同岗并发两条线。
    """
    ticket = p.get("ticket") or ""
    role = p.get("role") or ""
    if not ticket or not role:
        return {"items": []}
    dups = [rec for rec in (p.get("records") or [])
            if isinstance(rec, dict)
            and rec.get("ticket") == ticket
            and rec.get("role") == role
            and rec.get("status") in ACTIVE_STATUSES]
    return {"items": dups}


def waitingp(p):
    """判断本轮是否停在等待用户输入：末次 assistant 纯文本收尾，且自上一条用户消息
    起没有任何推进/交付类工具调用。纯计算，不碰盘、不取时钟。

    场景：需求信息不足时，对话型会话列出缺失项、向用户提问后结束本轮；此时尚无产物
    或编排动作，闭环不应回催、复盘或再驱动，保持 idle 等用户插话。后台自动会话（pm/
    role）自主推进，不设等待闸门，按终态判定回催或收口。
    """
    if (p.get("kind") or "") in AUTO_KINDS:
        return {"waiting": False, "reason": "auto_session"}
    msgs = p.get("messages") or []
    if not msgs:
        return {"waiting": False, "reason": "empty"}
    last = msgs[-1]
    if last.get("role") != "assistant" or last.get("tool_calls"):
        return {"waiting": False, "reason": "active"}
    cut = 0
    for i in range(len(msgs) - 1, -1, -1):
        if msgs[i].get("role") == "user":
            cut = i + 1
            break
    segment = msgs[cut:]
    advanced = any(
        m.get("name") in ADVANCE_TOOLS
        for m in segment if m.get("role") == "tool"
    )
    if advanced:
        return {"waiting": False, "reason": "advanced"}
    return {"waiting": True, "reason": "awaiting_user"}



EVIDENCE_ROLES = {"developer": "dev-report.md", "qa": "qa.md", "tester": "qa.md"}


def _evidence_text(rec, now):
    """从真实会话消息生成工单证据件；机器生成，不靠角色手写空文件。

    证据只取可核验的会话事实：任务、工具调用、工具回执、收口结论。不复制系统
    提示词，避免把长人设塞进交付件。
    """
    role = str(rec.get("role") or "")
    ticket = str(rec.get("ticket") or "")
    project = str(rec.get("project") or "")
    fname = EVIDENCE_ROLES.get(role)
    if not fname or not ticket or not project:
        return []
    msgs = rec.get("messages") or []
    lines = ["# %s evidence (%s)" % (ticket, fname.rsplit(".", 1)[0]),
             "", "- role: %s" % role, "- session: %s" % (rec.get("id") or ""),
             "- generated: %s" % (now or ""), "", "## task and result"]
    for m in msgs:
        if m.get("role") == "user" and m.get("kind") != "knowledge-context":
            text = str(m.get("content") or "").strip()
            if text:
                lines.append("- task: " + text[:160].replace("\n", " "))
        if m.get("role") == "assistant" and not m.get("tool_calls"):
            text = str(m.get("content") or "").strip()
            if text:
                lines.append("- result: " + text[:1000].replace("\n", " "))
    lines += ["", "## execution"]
    for m in msgs:
        for call in (m.get("tool_calls") or []):
            fn = (call.get("function") or {})
            name = fn.get("name") or call.get("name") or ""
            args = fn.get("arguments") or ""
            lines.append("- call `%s` %s" % (name, str(args)[:500]))
        if m.get("role") == "tool":
            text = str(m.get("content") or "").strip()
            if text:
                lines.append("  - result: " + text[:700].replace("\n", " "))
    text = "\n".join(lines) + "\n"
    return [{"kind": "write_workspace_text", "module": "agent/sessions",
             "project": project, "ticket": ticket,
             "path": "docs/%s" % fname,
             "module_path": "projects/%s/tickets/%s/docs/%s" % (project, ticket, fname),
             "text": text[:12000]}]


def evidence_plan(p):
    """工单证据效果：只对开发/QA 角色生成，PM 与普通会话不落。"""
    return {"effects": _evidence_text(p.get("rec") or {}, p.get("now") or "")}


def flow_plan(p):
    """一轮收尾后的闭环动作清单：三态判定已在 library.review，这里只翻译成 effects。

    repush    回催缺口：追加回催消息、计数落盘、后台再跑一轮；
    pass      达标：追加复盘提示、后台再跑一轮，由模型自行决定是否沉淀知识；
    exhausted 超上限：标记卡点、记工单备注，不再回催。
    纯计算，不碰盘；写盘与再驱动都交 effect，由 runtime.apply 落地。
    """
    rec = dict(p.get("rec") or {})
    review = p.get("review") or {}
    verdict = review.get("verdict") or "pass"
    meta = dict(rec.get("meta") or {})
    meta["retries"] = review.get("retries") or 0
    rec["meta"] = meta
    sid = rec.get("id")
    paths = p.get("paths") or {}
    _t = paths.get("session") or ""
    def _rp(s):
        return _t.format(id=s) if _t else s
    effects = []
    if not sid:
        # 会话标识缺失：不写盘、不再驱动，避免落出 sessions/None.yaml 孤儿
        return {"verdict": verdict, "rec": rec, "effects": []}
    # 证据件由机器按真实消息生成：角色可以忘记写，PM 不能因此判空。
    effects.extend(evidence_plan({"rec": rec, "now": p.get("now")}).get("effects") or [])
    wait = waitingp({"messages": rec.get("messages"), "kind": rec.get("kind")})
    if wait["waiting"]:
        # 停在等待用户输入：只落盘保持 idle，不回催、不复盘、不再驱动，等用户插话。
        effects.append({"kind": "write", "module": "agent/logs",
                        "path": _rp(sid), "value": rec})
        return {"verdict": "waiting", "waiting": True, "reason": wait["reason"],
                "rec": rec, "effects": effects}
    if meta.get("role_state") in ("blocked", "failed"):
        # 系统已裁决 blocked/failed：自动轨必须停手，交 PM/人工补角色或结单；
        # 继续自动回催会把“缺评审/缺测试”变成无限重跑。
        rec["status"] = "idle"
        effects.append({"kind": "write", "module": "agent/logs",
                        "path": _rp(sid), "value": rec})
        return {"verdict": meta.get("role_state"), "rec": rec, "effects": effects}
    if verdict == "repush":
        rec = appendmsg({"rec": rec, "text": p.get("repush_text") or "",
                         "kind": "note", "now": p.get("now") or ""})
        # 没有有效 stage 时不自动再跑，否则会无限空转；交 PM/用户显式决定下一步。
        cur = str(meta.get("stage") or "")
        alert = str((meta.get("stage_alert") or {}).get("code") or "")
        if cur and alert not in ("stage_unset", "unknown_stage"):
            effects.append({"kind": "write", "module": "agent/logs",
                            "path": _rp(sid), "value": rec})
            effects.append({"kind": "dispatch", "id": "session-run", "key": sid,
                            "queue": True, "input": {"id": sid}})
        else:
            # 回催文案落盘只是为了让人看见缺口；没有派发就不能把会话留在 queued，
            # 否则会永远等一个不存在的下一轮。显式复位 idle，等 PM/用户插话。
            rec["status"] = "idle"
            effects.append({"kind": "write", "module": "agent/logs",
                            "path": _rp(sid), "value": rec})
    elif verdict == "pass":
        machine = meta.get("machine") or {}
        terminals = machine.get("terminals") or []
        cur = meta.get("stage") or ""
        at_terminal = (not terminals) or (cur in terminals)
        already = bool(meta.get("retrospected"))
        enabled = _retrospect_enabled(p)
        if not at_terminal:
            # 流程还没走到终态：有有效 stage 才再跑一轮推进；缺 stage 时停住，
            # 不再靠自动回灌制造空转。
            # 末条正文指纹由注册壳经 codec.digest 注入（tail_sig）；直接调用
            # 拿不到注入时退回长度指纹，至少保住“同文复读=无进展”的机械判定。
            tail_sig = str(p.get("tail_sig") or "") or _tail_sig(_tail_text(rec), "")
            auto = _auto_step(meta, cur, tail_sig)
            meta["auto"] = auto
            rec["meta"] = meta
            idle_cap = int(p.get("idle_rounds") or 0)
            # 跟踪等待不是空转：派生角色还在途时，PM 的轮询是等人不是磨洋工，
            # 不累计停摆；角色终态（completed/blocked/failed）后仍无动作才算无进展。
            rows = [r for r in (p.get("roles") or []) if isinstance(r, dict)]
            waiting = [r for r in rows
                       if str(r.get("session") or "") != str(sid)
                       and str(r.get("status") or "")
                       in ("spawned", "queued", "running", "working", "stalled")]
            # 无进展只认阶段/清单/动作证据不变的空转；不再设“同一阶段自动续跑
            # 轮次上限”——那是拿秒表催工，不是状态机裁决。
            stalled = idle_cap > 0 and auto["same"] >= idle_cap and not waiting
            if not stalled:
                meta.pop("stalled", None)
            effects.append({"kind": "write", "module": "agent/logs",
                            "path": _rp(sid), "value": rec})
            alert = str((meta.get("stage_alert") or {}).get("code") or "")
            if cur and alert not in ("stage_unset", "unknown_stage") and not stalled:
                effects.append({"kind": "dispatch", "id": "session-run", "key": sid,
                                "queue": True, "input": {"id": sid}})
            elif stalled:
                text = _stalled_text(p, auto)
                if text:
                    rec = appendmsg({"rec": rec, "text": text, "kind": "note",
                                     "now": p.get("now") or ""})
                rec["meta"]["stalled"] = {"stage": cur, "runs": auto["runs"],
                                          "same": auto["same"]}
                # 无进展不是“停住等人工裁决”：转 blocked 并带原因交 PM 按
                # blocked.reason 处理（补任务书/换人/结单），自动轨到此为止。
                rec["meta"]["role_state"] = "blocked"
                rec["meta"]["blocked"] = {"reason": "stage_stalled", "stage": cur,
                                          "missing": list(review.get("missing") or [])}
                # 自动轨到头必须回到 idle：留在 queued 会永远等一个不存在的下一轮。
                rec["status"] = "idle"
                effects[-1]["value"] = rec
        elif not already and enabled:
            meta["retrospected"] = True
            rec["meta"] = meta
            rec = appendmsg({"rec": rec, "text": p.get("retrospect_text") or "",
                             "kind": "note", "now": p.get("now") or ""})
            effects.append({"kind": "write", "module": "agent/logs",
                            "path": _rp(sid), "value": rec})
            effects.append({"kind": "dispatch", "id": "session-run", "key": sid,
                            "queue": True, "input": {"id": sid}})
        else:
            effects.append({"kind": "write", "module": "agent/logs",
                            "path": _rp(sid), "value": rec})
    else:
        effects.append({"kind": "write", "module": "agent/logs",
                        "path": _rp(sid), "value": rec})
        effects.append({"kind": "demand", "id": "ticket-note",
                        "input": {"id": p.get("ticket"),
                                  "text": p.get("exhausted_text") or ""}})
    return {"verdict": verdict, "rec": rec, "effects": effects}
