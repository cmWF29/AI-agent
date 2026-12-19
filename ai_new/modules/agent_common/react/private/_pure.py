"""Extract messages from replies and format tool definitions for the model. The react-run demand owns the loop."""
from __future__ import annotations


def schema(p):
    props, required = {}, []
    for item in p.get("tool") or []:
        raw = item.get("type") or "string"
        t = "array" if raw == "list" else raw
        prop = {"type": t}
        if item.get("enum"):
            prop["enum"] = list(item["enum"])
        if item.get("desc"):
            prop["description"] = item["desc"]
        if item.get("variants"):
            variants = item["variants"]
            prop["enum"] = list(variants)
            signatures = []
            for action, fields in variants.items():
                names = [arg["name"] for arg in p["tool"] if arg.get("required") and arg["name"] != item["name"]]
                names.extend(fields.get("required", []))
                names.extend(key + "?" for key in fields.get("optional", []))
                signatures.append(action + "(" + ", ".join(names) + ")")
            forms = f"Fields by {item['name']} (? optional). " + " ".join(signatures)
            prop["description"] = " ".join(filter(None, (item.get("desc"), forms)))
        if t == "array":
            # Legacy extensions may leave the item schema unconstrained.
            items = item.get("items")
            prop["items"] = dict(items) if isinstance(items, dict) else {}
        props[item["name"]] = prop
        if item.get("required"):
            required.append(item["name"])
    fn = {"name": p.get("name"), "parameters": {"type": "object", "properties": props,
                                                 "required": required}}
    if p.get("name") in {"memory", "todo", "means", "shell", "done"}:
        fn["parameters"]["additionalProperties"] = False
    if p.get("name") == "memory" and {"number", "query"} <= props.keys():
        fn["parameters"]["oneOf"] = [{"required": ["number"]}, {"required": ["query"]}]
    for key in ("argv", "tasks"):
        if p.get("name") in ("shell", "todo") and key in props:
            props[key]["minItems"] = 1
    if p.get("desc"):
        fn["description"] = p["desc"]
    return {"type": "function", "function": fn}


def stage_schema(p):
    """The system message supplies the current stage. The schema receives the whole graph."""
    stages = [str(x) for x in ((p.get("stage_contract") or {}).get("by_id") or {})]
    to = {"type": "string", "description": "Choose a reachable target ID using the current stage "
          "and next steps in the system message. Follow next IDs when returned."}
    if stages:
        to["enum"] = stages
        to["description"] += " The enum includes all declared IDs. Reachability and gates still apply."
    props = {
        "to": to,
        "reply": {"type": "string", "description": "Response for the user or next role."},
        "summary": {"type": "string", "description": "Progress to carry into the next turn."},
        "verdict": {"type": "string", "enum": ["accepted", "rejected", "blocked"],
                    "description": "Acceptance or closure decision when required."},
        "checklist": {"type": "array", "items": {"type": "string"},
                      "description": "Exact IDs of completed must items for the stages being left."},
        "violations": {"type": "array", "items": {"type": "string"},
                       "description": "Verbatim rules violated this turn."},
        "questions": {"type": "array", "items": {"type": "object"},
                      "description": "Decisions for the user. Give each question a text field and optional options."},
    }
    return {"type": "function", "function": {
        "name": "stage_transition",
        "description": "Call alone to request a stage change after completing required actions. "
                       "Approval ends the turn. On rejection, check missing evidence and next targets.",
        "parameters": {"type": "object", "properties": props, "required": ["to", "reply"]}}}


def schemas(p):
    out = [schema({"name": t["name"], "desc": t.get("desc"),
                   "tool": t.get("params")}) for t in p.get("tools") or []]
    # report_blocked 无论是否迁移都开：空转收口是机制出口，不是阶段特权。
    # 排在迁移工具前，stage_transition 保持表尾不变。
    out.append(report_blocked_schema({}))
    if p.get("allow_stage"):
        out.append(stage_schema(p))
    return out


def report_blocked_schema(p):
    """The ledger lookup uses the exact signature, excluding its display count."""
    return {"type": "function", "function": {
        "name": "report_blocked",
        "description": "Call alone when a repeated failure in the system ledger blocks progress. "
                       "A verified signature and sufficient count lock the run for human help. "
                       "If evidence_unverified, check the signature or change approach.",
        "parameters": {"type": "object",
                       "properties": {
                           "code": {"type": "string",
                                    "description": "Copy only tool|error_code|fingerprint from one ledger entry. "
                                                   "Stop before the space and × count. For tool|err|1234abcd × 2 "
                                                   'send "tool|err|1234abcd".'},
                           "reply": {"type": "string",
                                     "description": "Explain what failed, what is missing and what help is needed."}},
                       "required": ["code"]}}}


def assistant(p):
    """助手消息成形：正文 + 工具调用 + 时刻；带了上游网络报文就一并挂上，方便回查原文。

    收口轮带 questions 时原样挂到消息上：问题卡是消息的一部分，刷新后仍随历史回放。
    """
    msg = {"role": "assistant", "content": p.get("content") or ""}
    calls = p.get("tool_calls") or []
    if calls:
        msg["tool_calls"] = calls
    if p.get("at"):
        msg["at"] = p["at"]
    questions = p.get("questions")
    if isinstance(questions, (list, tuple)) and questions:
        msg["questions"] = list(questions)
    wire = p.get("wire")
    if isinstance(wire, dict) and wire:
        msg["wire"] = wire
    return msg


def wire_pointer(p):
    """报文指针：正文落独立 wire 文件，会话消息只留定位与摘要。

    请求体不再随每条 assistant 消息进 session YAML；回读时按 ref+id 取原文。
    """
    w = p.get("wire") or {}
    if not isinstance(w, dict) or not w:
        return None
    return {"id": str(p.get("id") or ""),
            "ref": str(p.get("ref") or ""),
            "url": str(w.get("url") or ""),
            "method": str(w.get("method") or "POST"),
            "model": str(w.get("model") or ""),
            "status": w.get("status"),
            "stream": bool(w.get("stream")),
            "req_len": len(str(w.get("request") or "")),
            "res_len": len(str(w.get("response") or ""))}


def toolnames(p):
    return [((c.get("function") or {}).get("name")) for c in p.get("tool_calls") or []]


def args(p):
    value = p.get("value")
    return value if isinstance(value, dict) else {}


def toolmsg(p):
    msg = {"role": "tool", "tool_call_id": p.get("id"),
           "name": p.get("name") or "", "content": p.get("content", "{}")}
    if p.get("at"):
        msg["at"] = p["at"]
    return msg


def step(p):
    return {"index": p.get("index"), "content": p.get("content") or "",
            "tools": p.get("tools") or []}


USAGE_KEYS = ("prompt_tokens", "completion_tokens", "total_tokens",
              "cache_hit_tokens", "cache_miss_tokens")


def acc_usage(p):
    """用量账目累加：acc + add → 新账目；add 为空原样返回 acc。

    纯算术，账目形状由 llm.usage_norm 定死；calls 只数真实带 usage 的调用，
    上游没回 usage 的调用宁可不计，不折算不编造。
    """
    acc = dict(p.get("acc") or {})
    add = p.get("add")
    if not isinstance(add, dict) or not add:
        return acc
    for key in USAGE_KEYS:
        try:
            acc[key] = int(acc.get(key) or 0) + int(add.get(key) or 0)
        except (TypeError, ValueError):
            acc[key] = int(acc.get(key) or 0)
    acc["calls"] = int(acc.get("calls") or 0) + 1
    return acc


# ---- 空转治理：失败签名账本、循环探针、再驱动门禁 ----
# 判“同一失败是否在重复”只做哈希与计数的机械比对，不判“模型想干什么”——
# 语义判断不是机制该做的，重复与否才是机制能做的。

# 机制性锁定原因：同签名循环 / 项目绑定错位 / 环境损坏。这类锁下重跑只会复读，
# 命中即停自动驱动、转人工。sessions/_run_pure.HOLD_REASONS 同名同义（模块间禁
# import，各持一份字面量，改一处必须同步另一处）。
HOLD_REASONS = ("bind_mismatch", "loop_detected", "env_broken")
# 人工冻结：工单被显式冻结时打的锁。同为再驱动门禁原因，但语义是「人叫停的」：
# 机制锁等人工插话解禁，冻结等解冻或人工插话。sessions/_run_pure.FREEZE_REASON 同名同义。
FREEZE_REASON = "manual_freeze"

# 错误码属于“环境坏了”而非“调用姿势不对”的集合：命中即 env_broken，其余是 loop_detected。
ENV_ERROR_CODES = ("not_found", "unavailable", "workspace_unavailable", "config_invalid")


def error_signature(p):
    """工具失败签名：工具名 + 错误码 + 错误文本指纹。成功回执无签名（空串）。

    只认“同一失败重复出现”：签名相同即同一堵墙，换工具/换错误文本就不算重试撞墙。
    不做语义判断——“空转还是复杂逻辑”机制判不了，机制只判重复。
    摘要也是能力：错误文本指纹由调用方经 codec.digest 算好传入，纯函数不自带 hashlib。"""
    out = p.get("out")
    if not isinstance(out, dict) or out.get("ok") is True:
        return {"signature": ""}
    code = str(out.get("code") or "")
    err = str(out.get("error") or "")
    if not code and not err:
        return {"signature": ""}
    digest = str(p.get("digest") or "")[:8]
    return {"signature": "%s|%s|%s" % (str(p.get("name") or ""), code, digest)}


def fail_ledger(p):
    """失败账本步进：签名累计计数（总账）+ 连续计数（streak）。

    总账只增不减，跨轮累计，是 report_blocked 的证据账；streak 只看同签名连续失败，
    不同签名或真实进展（progress，调用方按工作区证据增量给定）都把连续计数断开。"""
    ledger = dict(p.get("ledger") or {})
    streak = dict(p.get("streak") or {})
    sig = str(p.get("signature") or "")
    progress = bool(p.get("progress"))
    if not sig:
        if progress:
            streak = {}
        return {"ledger": ledger, "streak": streak}
    ledger[sig] = int(ledger.get(sig) or 0) + 1
    if progress or str(streak.get("signature") or "") != sig:
        streak = {"signature": sig, "count": 1}
    else:
        streak = {"signature": sig, "count": int(streak.get("count") or 0) + 1}
    return {"ledger": ledger, "streak": streak}


def loop_probe(p):
    """空转裁决：同签名连续失败达到 limit 即判循环、终止本轮。纯计数比较。

    limit 必须由调用方从配置显式给入（需求显式化），<=0 视为未配置由能力层报错，
    这里不设默认值。"""
    streak = p.get("streak") or {}
    limit = int(p.get("limit") or 0)
    count = int(streak.get("count") or 0)
    sig = str(streak.get("signature") or "")
    if limit <= 0 or count < limit:
        return {"loop": False, "signature": sig, "count": count, "code": ""}
    parts = sig.split("|")
    err_code = parts[1] if len(parts) > 1 else ""
    code = "env_broken" if err_code in ENV_ERROR_CODES else "loop_detected"
    return {"loop": True, "signature": sig, "count": count, "code": code}


def fail_note(p):
    """失败账本注记：把“同签名已失败 N 次，禁止重试”写成系统注记，重建载荷时强制注入。

    压缩把旧轨迹折成摘要会丢失败记忆；总账活在 meta（结构化计数表），注记每轮
    从总账重建，压缩丢不了。只列计数 ≥2 的签名，单次失败不打扰。"""
    tpl = p.get("tpl") or ""
    rows = []
    for sig, n in sorted((p.get("ledger") or {}).items()):
        try:
            count = int(n)
        except (TypeError, ValueError):
            continue
        if count >= 2:
            rows.append("%s × %d" % (sig, count))
    if not rows or not tpl:
        return {"text": ""}
    return {"text": tpl.replace("{fails}", "；".join(rows[:12]))}


def report_check(p):
    """report_blocked 防谎报核验：声称的证据码必须真实命中失败账本且计数达标。

    模型只能上报“系统已经见过的失败”，凭空捏造的证据码不予落锁。"""
    code = str(p.get("code") or "")
    ledger = p.get("ledger") or {}
    need = int(p.get("min") or 0)
    count = int(ledger.get(code) or 0)
    if not code or count <= 0 or (need > 0 and count < need):
        return {"ok": False, "count": count, "signature": code, "reason": ""}
    parts = code.split("|")
    err_code = parts[1] if len(parts) > 1 else ""
    reason = "env_broken" if err_code in ENV_ERROR_CODES else "loop_detected"
    return {"ok": True, "count": count, "signature": code, "reason": reason}


def run_hold(p):
    """再驱动门禁：带机制锁（loop_detected/bind_mismatch/env_broken）或人工冻结
    （manual_freeze）的会话拒绝再跑。

    PM 催办、巡检、resume 全部经由此门命中即转人工；人工插话（human 消息）
    由 sessions 侧解禁，这里只认锁不认人。"""
    meta = p.get("meta") or {}
    reason = str((meta.get("blocked") or {}).get("reason") or "")
    if reason in HOLD_REASONS or reason == FREEZE_REASON:
        return {"hold": True, "reason": reason}
    return {"hold": False, "reason": ""}


REFERENCE_KINDS = {"knowledge-context", "task-context", "todo-context", "handoff", "working-memory"}


def current_inputs(messages):
    """Keep consecutive requests together, excluding inherited session material."""
    fresh = []
    for message in reversed(messages):
        if message.get("kind") in REFERENCE_KINDS or message.get("role") == "system":
            continue
        if message.get("role") == "user":
            fresh.append(message)
        elif fresh:
            break
    return list(reversed(fresh))


def result(p):
    msgs = p.get("messages") or []
    round_msgs = current_inputs(msgs) + list(p.get("new_messages") or [])
    return {"steps": p.get("steps") or 0, "messages": msgs,
            "round_messages": round_msgs,
            "last": msgs[-1] if msgs else None, "cancelled": bool(p.get("cancelled")),
            "failed": p.get("failed"), "summary": p.get("summary"),
            "memory": p.get("memory"),
            "summary_by_model": bool(p.get("summary_by_model")),
            "new_messages": p.get("new_messages") or [],
            "stage": p.get("stage") or "",
            "stage_approved": bool(p.get("stage_approved")),
            "verdict": _verdict(p.get("verdict")),
            "checklist": p.get("checklist") or [],
            "violations": p.get("violations") or [],
            "todos": p.get("todos"),
            # 阶段账本是收尾门禁的客观证据：动作/写盘/命令必须随结果交给编排层，
            # 否则 session-run 复核时永远拿到空清单，合法迁移会被判成未交齐。
            "stage_actions": p.get("stage_actions") or [],
            "stage_artifacts": p.get("stage_artifacts") or [],
            "stage_commands": p.get("stage_commands") or [],
            # 用量账本同理：本轮累计随结果交给编排层落盘，token 成本才有账可查。
            "usage": p.get("usage") or {},
            # 失败账本随结果带出、随轮落盘：跨轮“同签名已失败 N 次”的唯一证据源，
            # 丢了它压缩就丢失败记忆，下一轮只会原样重试。
            "err_ledger": p.get("err_ledger") or {},
            "err_streak": p.get("err_streak") or {},
            "wire_path": p.get("wire_path") or "",
            "wire_text": p.get("wire_text") or ""}


# ---- 上下文治理：历史摘要、发往视图、大输出分级 ----

def summary_msg(p):
    """滚动摘要消息成形：role 留 assistant 供上游识别，kind 标记摘要只供展示/治理。"""
    text = p.get("summary") or ""
    if not text.strip():
        return None
    return {"role": "assistant", "kind": "summary", "content": "Earlier turn summary\n" + text.strip()}


TRANSIENT_SYSTEM_KINDS = {"stage-nudge", "stage-reject"}


def context_view(p):
    """Project instructions, separate references and the current requests without changing the archive."""
    msgs = p.get("messages") or []
    system = [m for m in msgs if m.get("role") == "system"]
    stage = str(p.get("stage") or "")
    stable = [m for m in system if m.get("kind") not in TRANSIENT_SYSTEM_KINDS]
    transient = [m for m in system if m.get("kind") in TRANSIENT_SYSTEM_KINDS]
    keep = None
    for m in reversed(transient):
        if stage and str(m.get("stage") or "") != stage:
            continue
        keep = m
        break
    if keep is not None:
        stable.append(keep)
    system = stable
    # 老存档可能被并入了多份人设/流程块（历史快照回灌）。发上游前只保留一份：
    # 人设取首条（每轮原地刷新，首条带最新阶段）；流程块取与当前阶段匹配的那条，
    # 匹配不到才退回最后一条。否则模型会同时看到“当前阶段 A”和“当前阶段 B”。
    current_stage = str(p.get("stage") or "")
    flows = [m for m in system if m.get("kind") == "flow-context"]
    best_flow = None
    if flows:
        best_flow = next((m for m in flows
                          if current_stage
                          and current_stage in ((m.get("constraint") or {}).get("active") or [])),
                         None) or flows[-1]
    persona_kept = False
    flow_kept = False
    deduped = []
    for m in system:
        kind = m.get("kind")
        if kind == "flow-context":
            if flow_kept or best_flow is None:
                continue
            deduped.append(best_flow)
            flow_kept = True
        elif kind is None:
            if persona_kept:
                continue
            persona_kept = True
            deduped.append(m)
        else:
            deduped.append(m)
    system = deduped
    view = list(system)
    view.extend(m for m in msgs if m.get("role") == "user" and m.get("kind") in REFERENCE_KINDS)
    handoff = str(p.get("handoff_text") or "")
    if handoff.strip():
        view.append(dict(role="user", kind="handoff", content="Handoff record (reference only)\n" + handoff))
    memory = str(p.get("memory_text") or "")
    if memory.strip():
        view.append(dict(role="assistant", kind="working-memory", content=memory))
    else:
        smsg = summary_msg({"summary": p.get("summary")})
        if smsg:
            view.append(smsg)
    view.extend(current_inputs(msgs))
    return {"messages": view}


def compact_view(p):
    """Replace older exchanges with state and keep references, requests and recent pairs intact."""
    msgs = list(p.get("messages") or [])
    system = [m for m in msgs if m.get("role") == "system" or m.get("kind") in REFERENCE_KINDS]
    rest = [m for m in msgs if m.get("role") != "system" and m.get("kind") not in REFERENCE_KINDS]
    keep = max(1, int(p.get("keep") or 2))
    starts = [i for i, m in enumerate(rest)
              if m.get("role") == "assistant" and m.get("tool_calls")]
    start = starts[max(0, len(starts) - keep)] if starts else len(rest)
    view = list(system)
    smsg = summary_msg({"summary": p.get("summary")})
    if smsg:
        view.append(smsg)
    view.extend(current_inputs(rest[:start]))
    view.extend(rest[start:])
    return {"messages": view}


def _sig(m):
    """消息同一条判据：只比角色与正文，时间/序号变化不算另起一条。"""
    m = m or {}
    return (m.get("role"), str(m.get("content") or ""))


def _merge_tail(base, msgs):
    """把「快照尾部有、本轮消息里丢了」的条目按原位补回去。

    本轮可能是从更早的入参重建消息的：重建时快照末尾新追加的条目就被落下了。
    只补公共前缀之后的尾部，前缀之前的压缩结果不动。
    """
    base = list(base or [])
    msgs = list(msgs or [])
    prefix = 0
    while prefix < len(base) and prefix < len(msgs) \
            and _sig(base[prefix]) == _sig(msgs[prefix]):
        prefix += 1
    seen = {_sig(m) for m in msgs}
    # 只补对话条目：system 每轮都会重刷，把旧的那条搬回来就变成两份人设
    tail = [m for m in base[prefix:]
            if _sig(m) not in seen and (m or {}).get("role") != "system"]
    return msgs[:prefix] + tail + msgs[prefix:] if tail else msgs


def _keep_appended(snap, msgs, latest):
    """检查点写盘前保住「本轮快照之后才追加的人类消息」。

    本轮跑着的时候人还能往会话里发话：那条消息落在磁盘记录里，不在本轮快照里。
    检查点若整段覆盖，就把人刚说的话抹掉。这里把盘上新追加的、又不是本轮自己产出的
    消息接在后面；本轮自己写过的检查点消息按签名抵扣，避免重复落库。
    """
    base = list((snap or {}).get("messages") or [])
    msgs = list(msgs or [])
    fresh = list((latest or {}).get("messages") or [])
    extra = fresh[len(base):] if len(fresh) > len(base) else []
    for run_msg in msgs[len(base):]:
        sig = _sig(run_msg)
        for i, extra_msg in enumerate(extra):
            if _sig(extra_msg) == sig:
                del extra[i]
                break
    return msgs + extra if extra else msgs


def checkpoint(p):
    """轮内检查点成形：在会话快照上覆盖本轮累积消息/摘要/步数与时间，供中间落盘。

    纯 dict 拷贝与字段定型，不碰盘、不取时钟（now 由编排层给）。崩溃后磁盘上保留
    最后一条检查点，重启可据此重建存档；跨轮上下文接续仍以 summary 为准。
    """
    rec = dict(p.get("rec") or {})
    msgs = p.get("messages")
    if msgs is not None:
        msgs = _merge_tail((p.get("rec") or {}).get("messages"), msgs)
        msgs = _keep_appended(p.get("rec"), msgs, p.get("latest"))
        rec["messages"] = list(msgs)
    if p.get("summary") is not None:
        rec["summary"] = p.get("summary") or ""
    if p.get("steps") is not None:
        rec["steps"] = p.get("steps") or 0
    if p.get("now"):
        rec["updated"] = p.get("now")
    return rec


def classify_tool(p):
    """工具输出分级：按字符数判定是否超限需落盘只回路径。纯计算，不碰盘。"""
    text = p.get("content") or ""
    threshold = int(p.get("threshold"))
    size = len(text)
    return {"large": size > threshold, "size": size, "threshold": threshold}


def strip_fence(p):
    """剥掉模型常见的 ```json 代码围栏，留出可解析正文；纯字符串处理，不解析 JSON。"""
    t = (p.get("text") or "").strip()
    if t.startswith("```"):
        body = t[3:].strip()
        if body.endswith("```"):
            body = body[:-3].strip()
        # 首行可能是语言标签（json/yaml…）：多行按行切，单行按首个空白切。
        if "\n" in body:
            body = body.split("\n", 1)[-1]
        else:
            parts = body.split(None, 1)
            body = parts[1] if len(parts) == 2 else (parts[0] if parts else "")
        t = body.strip()
    return {"text": t.strip()}


def extract_json(p):
    """从夹带前后解释文字的正文里截取首个 { 到末个 } 的 JSON 区间；无括号则原样返回。纯字符串处理。"""
    t = (p.get("text") or "").strip()
    i, j = t.find("{"), t.rfind("}")
    if i != -1 and j > i:
        return {"text": t[i:j + 1]}
    return {"text": t}


def _textify(value):
    """收口字段定型为字符串：None 为空，其余类型转文本；不做结构化序列化（归 codec）。"""
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    return str(value)


def _questions(value):
    """澄清问题卡片定型：只收可被界面直接渲染的问题与选项。

    问题必须有正文；选项允许字符串或 {label,value}，上限 5 个。形状不对的条目丢弃，
    不让坏数据把整张问题卡带崩。多选/其他输入显式保留；缺省 other=True。
    """
    if not isinstance(value, (list, tuple)):
        return []
    out = []
    for i, item in enumerate(value):
        if not isinstance(item, dict):
            continue
        text = str(item.get("text") or "").strip()
        if not text:
            continue
        opts = []
        raw_opts = item.get("options")
        if isinstance(raw_opts, (list, tuple)):
            for opt in raw_opts[:5]:
                if isinstance(opt, str):
                    label, val = opt.strip(), opt.strip()
                elif isinstance(opt, dict):
                    label = str(opt.get("label") or opt.get("value") or "").strip()
                    val = str(opt.get("value") or label).strip()
                else:
                    continue
                if label and val and not any(x["value"] == val for x in opts):
                    opts.append({"label": label, "value": val})
        out.append({"id": str(item.get("id") or "q%s" % (i + 1)).strip()[:40],
                    "text": text[:400], "multi": bool(item.get("multi")),
                    "options": opts, "other": item.get("other") is not False})
    return out[:6]


def parse_final(p):
    """拆分收口步的结构化输出：reply 进气泡，summary 存滚动摘要。

    obj 为 codec 已解码/抢救结果；解析失败/非 dict 时整段作答复正文，摘要留空由调用方回退。
    纯计算，不碰盘、不做 JSON 解码。
    """
    content = p.get("content") or ""
    obj = p.get("obj")
    def _list(v):
        """清单字段只收字符串列表：模型给错形状就当空，不让坏数据走成"已交齐"。"""
        if isinstance(v, (list, tuple)):
            return [str(x).strip() for x in v if str(x).strip()]
        if isinstance(v, str) and v.strip():
            return [x.strip() for x in v.replace("，", ",").split(",") if x.strip()]
        return []

    if isinstance(obj, dict) and ("reply" in obj or "summary" in obj or "stage" in obj
                                 or "verdict" in obj or "questions" in obj):
        raw = obj
    else:
        raw = {}
    if raw:
        return {"structured": True,
                "reply": _textify(raw.get("reply")),
                "summary": _textify(raw.get("summary")).strip(),
                "stage": _textify(raw.get("stage")).strip(),
                "verdict": _verdict(raw.get("verdict")),
                "checklist": _list(raw.get("checklist")),
                "violations": _list(raw.get("violations")),
                "questions": _questions(raw.get("questions"))}
    return {"structured": False, "reply": content, "summary": "", "stage": "",
            "verdict": "", "checklist": [], "violations": []}


def _verdict(v):
    """验收结论只认三态白名单：模型写“通过/accepted（正文）”一律不当结构化结论。"""
    text = str(v or "").strip().lower()
    return text if text in ("accepted", "rejected", "blocked") else ""


def summarize(p):
    """滚动摘要收口：模型给了就听模型的，没给就把本轮工具往返压成一段系统兜底。

    为什么必须有：发往上游的上下文只带 system + 滚动摘要 + 最后一条用户指令，
    本轮工具结果不会自动进下一轮载荷。模型没交 summary（步数耗尽/被打断）时，
    这一轮就等于白干，所以按显式字符上限补一段，并标明是系统兜底，避免模型误当自己的结论。
    """
    base = (p.get("summary") or "").strip()
    if p.get("by_model"):
        return {"summary": base, "fallback": False}
    msgs = p.get("messages") or []
    cap = int(p.get("chars") or 0)
    title = p.get("title") or ""
    lines = []
    for m in msgs:
        role = (m or {}).get("role") or ""
        if role == "assistant" and (m or {}).get("tool_calls"):
            names = []
            for c in m.get("tool_calls") or []:
                fn = (c or {}).get("function") or {}
                arg = (fn.get("arguments") or "").strip()
                names.append("%s(%s)" % (fn.get("name") or "?", arg[:60]))
            lines.append("- Call: " + "; ".join(names))
        elif role == "tool":
            body = ((m or {}).get("content") or "").strip().replace("\n", " ")
            lines.append("- Result: " + body[:160])
    if not lines:
        return {"summary": base, "fallback": False}
    text = (title + "\n" if title else "") + "\n".join(lines)
    merged = (base + "\n\n" + text).strip() if base else text
    # 上限是对整段滚动摘要的硬约束，不能只截本轮兜底正文：旧摘要 + 正文拼完仍超限，
    # 下一轮上下文就会比配置的预算大。先拼再截，保留旧摘要的头部信息。
    if cap > 0 and len(merged) > cap:
        merged = merged[:cap] + "…"
    return {"summary": merged, "fallback": True}


def attach_protocol(p):
    """把收口输出协议约定追加到首条 system 消息；无 system 或无协议文本则原样返回。"""
    msgs = list(p.get("messages") or [])
    protocol = (p.get("protocol") or "").strip()
    if not protocol:
        return {"messages": msgs}
    for i, m in enumerate(msgs):
        if m.get("role") == "system":
            msg = dict(m)
            msg["content"] = (str(m.get("content") or "").rstrip() + "\n\n" + protocol).strip()
            msgs[i] = msg
            break
    return {"messages": msgs}
