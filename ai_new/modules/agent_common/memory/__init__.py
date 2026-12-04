"""工作记忆：独立压缩者的落点，业务角色只读结构化记忆，不感知压缩过程。"""
from __future__ import annotations


from .private import _pure


def _strip(text):
    t = (text or "").strip()
    if t.startswith("```"):
        body = t[3:].strip()
        if body.endswith("```"):
            body = body[:-3].strip()
        if not body:
            return ""
        if "\n" in body:
            body = body.split("\n", 1)[-1]
        else:
            parts = body.split(None, 1)
            body = parts[1] if len(parts) == 2 else parts[0]
        t = body.strip()
    i, j = t.find("{"), t.rfind("}")
    if i != -1 and j > i:
        t = t[i:j + 1]
    return t


def _encoded(value):
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        return str(value.get("text") or value.get("value") or value.get("result") or "")
    return ""


async def _route_compress(ctx, payload):
    """一轮一压：源轮次全量进压缩者，输出结构化 memory；失败走确定性兜底。

    分块只按消息边界切，不截断消息；每块都带上一块结果，最后做实体保真校验。
    """
    messages = list(payload.get("messages") or [])
    previous = _pure.normalize({"state": payload.get("previous") or {}})
    prompt = payload.get("prompt") or ""
    # 失败轮没有可交付的新事实：不再打一次压缩模型，避免上游故障时多一次超时。
    if payload.get("failed") or not messages:
        return {"ok": True, "state": previous, "fallback": False, "calls": 0,
                "missing": [], "invented": [], "errors": []}
    now = payload.get("now") or ""
    limit = int(payload.get("chunk_chars") or 60000)
    chunks = _pure.chunk({"messages": messages, "limit": limit}).get("chunks") or []
    state = previous
    calls, errors = 0, []
    for chunk_msgs in chunks:
        if not prompt:
            errors.append("compressor prompt missing")
            break
        source = _encoded(ctx.api.call("codec.json_encode",
                                       {"value": {"previous": state, "round": chunk_msgs}},
                                       caller="platform:memory"))
        # 模型偶发输出坏 JSON 时重试一次；网络失败不重试，避免上游故障翻倍超时。
        dec = {"ok": False}
        for attempt in range(2):
            resp = await ctx.api.acall("llm.chat", {
                "messages": [{"role": "system", "content": prompt},
                             {"role": "user", "content": source}],
                "temperature": 0.1}, caller="platform:memory")
            calls += 1
            if not isinstance(resp, dict) or not resp.get("ok"):
                errors.append(str((resp or {}).get("error") or "llm failed"))
                break
            dec = ctx.api.call("codec.json_decode",
                               {"text": _strip(resp.get("content") or "")},
                               caller="platform:memory")
            if dec.get("ok"):
                break
            errors.append("compressor json invalid")
            if attempt == 0:
                errors.append("compressor json retry")
        if not dec.get("ok"):
            break
        state = _pure.merge({"previous": state, "delta": dec.get("value") or {},
                             "now": now})
    source_text = _encoded(ctx.api.call("codec.json_encode",
                                         {"value": {"previous": previous, "round": messages}},
                                         caller="platform:memory"))
    required_text = _encoded(ctx.api.call("codec.json_encode", {
        "value": [m for m in messages if isinstance(m, dict) and m.get("role") == "user"],
        "caller": "platform:memory"}))
    check = _pure.validate({"source": source_text, "required": required_text,
                            "state": state})
    fallback = False
    if not check.get("ok"):
        state = _pure.merge({"previous": previous,
                             "delta": _pure.fallback({"messages": messages, "now": now}),
                             "now": now})
        fallback = True
        check = _pure.validate({"source": source_text, "required": required_text,
                                "state": state})
    state["fallback"] = bool(fallback)
    return {"ok": check.get("ok", False), "state": state, "fallback": fallback,
            "calls": calls, "missing": check.get("missing") or [],
            "invented": check.get("invented") or [], "errors": errors}


def setup(ctx):
    ctx.api.register("memory.render", _pure.render,
                     "工作记忆渲染成角色可读块", module="memory")
    ctx.api.register("memory.compress", _route_compress,
                     "逐轮压缩：独立提示词 → 结构化工作记忆 → 实体保真校验",
                     module="memory")
    return True
