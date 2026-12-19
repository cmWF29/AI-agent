"""Store structured working memory from a separate compressor. Business roles only read the result."""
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
    """Compress complete messages into replacement state. Retain the last usable state on error."""
    messages = [{k: v for k, v in message.items() if k not in ("wire", "observation_error")}
                if isinstance(message, dict) else message for message in payload.get("messages") or []]
    previous = _pure.normalize({"state": payload.get("previous") or {}})
    prompt = payload.get("prompt") or ""
    # 失败轮没有可交付的新事实：不再打一次压缩模型，避免上游故障时多一次超时。
    if payload.get("failed") or not messages:
        return {"ok": True, "state": previous, "fallback": False, "calls": 0,
                "errors": []}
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
        if not source:
            errors.append("Could not encode working memory input")
            break
        # 模型偶发输出坏 JSON 时重试一次；网络失败不重试，避免上游故障翻倍超时。
        dec = {"ok": False}
        for attempt in range(2):
            resp = await ctx.api.acall("llm.chat", {
                "messages": [{"role": "system", "content": prompt},
                             {"role": "user", "content": source}],
                "temperature": 0.1}, caller="platform:memory")
            calls += 1
            if not isinstance(resp, dict) or not resp.get("ok"):
                errors.append(str(resp.get("error") or "llm failed") if isinstance(resp, dict) else "llm failed")
                break
            if resp.get("finish") not in (None, "stop") or resp.get("tool_calls"):
                errors.append("Incomplete compressor response")
                break
            dec = ctx.api.call("codec.json_decode",
                               {"text": _strip(resp.get("content") or "")},
                               caller="platform:memory")
            if dec.get("ok") and isinstance(dec.get("value"), dict):
                break
            dec = {"ok": False}
            errors.append("compressor json invalid")
            if attempt == 0:
                errors.append("compressor json retry")
        if not dec.get("ok"):
            break
        # 压缩者输出的是“合并后的完整工作记忆”，不是增量：旧结论由它判断保留或淘汰，
        # 再 merge 会把所有历史重新追加回来，记忆就变成了只增不减的账本。
        nxt = _pure.normalize({"state": dec.get("value") or {}, "now": now})
        if any(nxt.get(k) for k in _pure.ENTRY_KINDS) or not any(state.get(k) for k in _pure.ENTRY_KINDS):
            state = nxt
    # 系统不做实体级“保真校验”：哪条旧事实仍有效、哪条被新结论取代、路径该不该留，
    # 都是语义判断，属于压缩者的职责。系统只保证结构可解析；模型失败时保留上一份
    # 有效记忆，不再把原始回执 merge 回来制造膨胀。
    fallback = bool(errors)
    state["fallback"] = fallback
    return {"ok": True, "state": state, "fallback": fallback,
            "calls": calls, "errors": errors}


def setup(ctx):
    ctx.api.register("memory.render", _pure.render,
                     "工作记忆渲染成角色可读块", module="memory")
    ctx.api.register("memory.compress", _route_compress,
                     "Compress a turn into structured working memory and retain the last usable state on error.",
                     module="memory")
    return True
