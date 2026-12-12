# -*- coding: utf-8 -*-
"""可点 DOM 签名的取料口径：视图需求只认 view 区块，其余源文件认原文。

为什么不是整文件哈希：需求 yaml 的 answers 是语义补充，不参与渲染；
把它算进签名会让「答题」触发「DOM 清单过期」，逼人重扫浏览器才能过门禁。
"""

import io
import json
import os

import yaml

def _demand_flat(rec):
    """需求 yaml 的 what/how 两段式合回平面记录：所有读取入口都从这里过。"""
    if not isinstance(rec, dict) or not ("what" in rec or "how" in rec):
        return rec
    cached = globals().get("_DEMAND_SCHEMA_MOD")
    if cached is None:
        import importlib.util as _ilu
        import os as _os
        _d = _os.path.dirname(_os.path.abspath(__file__))
        while _d and not _os.path.isdir(_os.path.join(_d, "ai_new")):
            _n = _os.path.dirname(_d)
            if _n == _d:
                break
            _d = _n
        _p = _os.path.join(_d, "ai_new", "modules", "agent_common",
                           "demand_engine", "private", "_schema.py")
        _spec = _ilu.spec_from_file_location("_demand_schema_flat", _p)
        cached = _ilu.module_from_spec(_spec)
        _spec.loader.exec_module(cached)
        globals()["_DEMAND_SCHEMA_MOD"] = cached
    return cached.flatten(rec)


def view_only(path):
    d = _demand_flat(yaml.safe_load(io.open(path, encoding="utf-8")) or {})
    view = d.get("view")
    if view is None:
        return b""
    return json.dumps(view, sort_keys=True, ensure_ascii=False).encode("utf-8")


def signed_bytes(path, root):
    """签名用字节：view-*.yaml 取 view 区块，其它源文件取全文（换行归一）。"""
    rel = os.path.relpath(path, root).replace(os.sep, "/")
    if rel.startswith("ai_new/modules/agent_common/demand_engine/data/demands/view-"):
        return view_only(path)
    return io.open(path, "rb").read().replace(b"\r\n", b"\n")
