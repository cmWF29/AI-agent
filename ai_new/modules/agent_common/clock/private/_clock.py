"""Read the clock, sleep, convert between timestamps and text and calculate timer schedules."""
from __future__ import annotations

import datetime
import time


def now():
    ts = time.time()
    return {"ts": ts, "iso": iso(ts)}


# 平台契约：对外时间统一 UTC+8 的 ISO8601，形如 2026-12-12T09:30:00+08:00。
# 中国自 1991 年起无夏令时，固定偏移与 Asia/Shanghai 等价，且不依赖 tzdata。
_CST = datetime.timezone(datetime.timedelta(hours=8))


def iso(ts=None):
    value = time.time() if ts is None else float(ts)
    return datetime.datetime.fromtimestamp(value, _CST).strftime("%Y-%m-%dT%H:%M:%S+08:00")


def parse_iso(value):
    """Interpret an absolute time only. An absent zone never assumes host local time."""
    stamp = datetime.datetime.fromisoformat(value)
    if stamp.utcoffset() is None:
        raise ValueError(value)
    return stamp.timestamp()


def iso_value(value):
    """单个时间点：空值原样、已是 ISO 文本不二次转换、其余按 epoch 秒转成 +08:00 ISO。
    非数值又不是 ISO 的原样返回——转换不了的东西不该被悄悄改写成当下时刻。"""
    if value is None or value == "" or isinstance(value, bool):
        return value
    if isinstance(value, str):
        if "T" in value:
            return value
        try:
            value = float(value)
        except ValueError:
            return value
    if not isinstance(value, (int, float)):
        return value
    return iso(float(value))


def iso_fields(obj, fields):
    """把对象外层的时间点字段统一成 +08:00 ISO；只认调用方点名的字段，
    嵌套结构由调用方逐层传，避免按名字猜出哪一层是时间。"""
    if not isinstance(obj, dict):
        return obj
    out = dict(obj)
    for field in fields:
        if field in out:
            out[field] = iso_value(out[field])
    return out


def sleep(seconds):
    time.sleep(max(0.0, float(seconds or 0)))
    return {"slept": float(seconds or 0)}


def monotonic():
    return {"ts": time.monotonic()}


def setup(ctx):
    ctx.api.register("clock.now", lambda c, p: now(), "现在（epoch 秒 + ISO）", module="clock")
    return True
