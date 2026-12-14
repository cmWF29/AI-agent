"""Derive module data/api.yaml input contracts from registered routes and actual demand arguments.

The .gitignore rules once excluded all data for artifacts, ops and projects, so
their untracked api.yaml files disappeared during cleanup. Derive in fields from
with keys in the demand do tree to avoid omissions during manual transcription.
"""
import os
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "ai_new/modules/agent_test/private"))

from ai_new.modules.agent_common.boot.private._boot import _build as build  # noqa: E402
from ai_new.modules.agent_common.boot.private._context import Context  # noqa: E402
from _fixtures import module_data, stage, write_config  # noqa: E402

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

TARGETS = {
    "artifacts": ("agent", "artifacts"),
    "ops": ("agent_common", "ops"),
    "projects": ("agent", "projects"),
}
HEAD = (
    "# 消息契约：本模块每条能力收什么、回什么。\n"
    "# in 字段由需求 with 键反推（scripts/gen_module_contracts.py 生成，可复跑）；\n"
    "# 改动路由或需求传参后重跑脚本，别手抄。\n"
)


def _walk(stmts):
    for st in stmts or []:
        if not isinstance(st, dict):
            continue
        if st.get("call"):
            yield st
        yield from _walk(st.get("do"))


def collect_inputs(prefix):
    keys = {}
    demands_dir = module_data("agent_common", "demand_engine") / "demands"
    for path in sorted(demands_dir.glob("*.yaml")):
        rec = _demand_flat(yaml.safe_load(path.read_text(encoding="utf-8")) or {})
        for st in _walk([rec]):
            route = st.get("call") or ""
            if not route.startswith(prefix + "."):
                continue
            for key in (st.get("with") or {}):
                keys.setdefault(route, set()).add(key)
    return keys


def main():
    tmp = tempfile.TemporaryDirectory()
    root = Path(tmp.name)
    stage(root)
    write_config(root, {"server": {"host": "127.0.0.1", "port": 0, "token": "t"},
                        "tickets": {"stall_check": {"enabled": False}}})
    os.environ["AI_NEW_DATA"] = str(root)
    ctx = Context(root)
    build(ctx)

    written = []
    for name, (group, mod) in TARGETS.items():
        routes = sorted(r for r in ctx.api._routes if r.split(".")[0] == name)
        inputs = collect_inputs(name)
        spec = {}
        for route in routes:
            fields = sorted(inputs.get(route) or [])
            spec[route] = {"in": {f: {"type": "any", "req": False} for f in fields},
                           "out": {}}
        dest = ROOT / "ai_new/modules" / group / mod / "data" / "api.yaml"
        body = {"module": name, "routes": spec}
        text = HEAD + yaml.safe_dump(body, allow_unicode=True, sort_keys=False, width=120)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding="utf-8")
        written.append((str(dest.relative_to(ROOT)), len(routes)))
    tmp.cleanup()
    for path, n in written:
        print("wrote %s (%d routes)" % (path, n))
    sys.stdout.flush()
    os._exit(0)   # 装配会起服务线程，写完即退


if __name__ == "__main__":
    main()
