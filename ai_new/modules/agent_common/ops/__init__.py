"""运维模块：总览、记录、日志的纯计算。读写走 store 需求。"""
from __future__ import annotations

from .private import _pure


def _events_with_codec(ctx, payload):
    """日志行解析用平台 codec：ops 是纯计算模块，不在私有层自建编解码。"""
    payload = dict(payload or {})
    if "parse_json" not in payload:
        payload["parse_json"] = lambda text: ctx.api.call(
            "codec.json_decode", {"text": text}, caller=None).get("value")
    return _pure.events(payload)


def setup(ctx):
    for name, fn in [
        ("ops.assemble", _pure.assemble),
        ("ops.record", _pure.record),
        ("ops.spans_events", _pure.spans_events),
        ("ops.merge_events", _pure.merge_events),
        ("ops.tail", _pure.tail),
        ("ops.export_path", _pure.export_path),
        ("ops.log_line", _pure.log_line),
    ]:
        ctx.api.register(name, lambda payload, fn=fn: fn(payload), module="ops")
    ctx.api.register("ops.events", _events_with_codec,
                     "运行记录事件行：JSONL 行解析走平台 codec，坏行保留原文", module="ops")
    return True
