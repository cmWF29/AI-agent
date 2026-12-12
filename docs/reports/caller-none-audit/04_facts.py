# -*- coding: utf-8 -*-
"""出报告用的口径统计（不猜，全部从真装配 + AST + YAML 现算）。"""
from __future__ import annotations

import ast
import glob
import json
import os
import re
import shutil
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]  # docs/reports/caller-none-audit/x.py -> 仓库根
sys.path.insert(0, str(ROOT))
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

MODULES = ROOT / "ai_new" / "modules"
API_DATA = MODULES / "agent_common" / "api" / "data"
DEMANDS = MODULES / "agent_common" / "demand_engine" / "data" / "demands"


def owner_of(path: Path) -> str:
    rel = path.relative_to(MODULES).parts
    if rel[0] in ("agent_common", "agent_test"):
        return rel[1] if len(rel) > 1 and (MODULES / rel[0] / rel[1]).is_dir() and rel[0] != "agent_test" else rel[0]
    return rel[1] if len(rel) > 1 else rel[0]


def scan_sites():
    rows = []
    for p in sorted(MODULES.rglob("*.py")):
        s = str(p)
        if "__pycache__" in s:
            continue
        if "/data/" in s.replace("\\", "/"):
            continue
        try:
            tree = ast.parse(p.read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            f = node.func
            if not (isinstance(f, ast.Attribute) and f.attr in ("call", "acall", "notify")):
                continue
            if not (isinstance(f.value, ast.Attribute) and f.value.attr == "api"):
                continue
            route = node.args[0].value if node.args and isinstance(node.args[0], ast.Constant) else ""
            kw = next((k.value for k in node.keywords if k.arg == "caller"), None)
            pos3 = node.args[2] if len(node.args) >= 3 else None
            if kw is not None:
                kind = "none" if (isinstance(kw, ast.Constant) and kw.value is None) else "explicit"
                detail = "None" if kind == "none" else ast.unparse(kw)
            elif pos3 is not None:
                kind = "none" if (isinstance(pos3, ast.Constant) and pos3.value is None) else "explicit"
                detail = "None" if kind == "none" else ast.unparse(pos3)
            else:
                kind, detail = "omitted", ""
            rows.append({"file": p.relative_to(ROOT).as_posix(), "line": node.lineno,
                         "owner": owner_of(p), "is_test": "/agent_test/" in str(p).replace("\\", "/"),
                         "layer": "private" if "/private/" in str(p).replace("\\", "/") else "public",
                         "route": route, "kind": kind, "detail": detail})
    return rows


def load(rel, key):
    p = ROOT / rel
    return set(((yaml.safe_load(p.read_text(encoding="utf-8")) or {}).get(key) or {})) if p.exists() else set()


print("=" * 70)
rows = scan_sites()
prod = [r for r in rows if not r["is_test"]]
print("调用点总数 %d ；生产 %d ；测试 %d" % (len(rows), len(prod), len(rows) - len(prod)))
k = Counter(r["kind"] for r in prod)
print("  生产分布:", dict(k))
print("  显式 caller 取值:", dict(Counter(r["detail"] for r in prod if r["kind"] == "explicit")))
print("\n按模块（生产，caller 缺省/None 计）:")
per = defaultdict(lambda: [0, 0])
for r in prod:
    per[r["owner"]][0] += 1
    if r["kind"] != "explicit":
        per[r["owner"]][1] += 1
for m, (tot, no) in sorted(per.items(), key=lambda kv: -kv[1][1])[:16]:
    print("   %-14s 调用 %3d  其中无显式身份 %3d" % (m, tot, no))
print("\n按层（生产）:")
print("   public(__init__.py 路由层) 无身份 %d ；private(内层实现) 无身份 %d"
      % (len([r for r in prod if r["layer"] == "public" and r["kind"] != "explicit"]),
         len([r for r in prod if r["layer"] == "private" and r["kind"] != "explicit"])))

# 跨模块直调 vs 台账
ledger = {}
doc = yaml.safe_load((API_DATA / "internal-calls.yaml").read_text(encoding="utf-8")) or {}
for row in doc.get("calls") or []:
    ledger[row.get("caller")] = set(row.get("targets") or ())
PLATFORM = set()
from ai_new.modules.agent_common.api.private import _registry  # noqa: E402
PLATFORM = set(_registry.PLATFORM_UTILS)
cross, unreg = 0, []
for r in prod:
    tgt = (r["route"] or "").split(".")[0]
    if not tgt or tgt == r["owner"]:
        continue
    cross += 1
    if r["owner"] in ("agent_common", "agent_test"):
        continue
    if tgt in PLATFORM or tgt in ledger.get(r["owner"], ()):
        continue
    unreg.append((r["owner"], r["route"], r["file"], r["line"]))
print("\n跨模块直调 %d 处（含平台件）；业务模块未登记 %d 处" % (cross, len(unreg)))
for x in unreg[:15]:
    print("   ", x)

# 真装配口径的路由清单
from ai_new.modules.agent_common.boot.private._boot import _build  # noqa: E402
from ai_new.modules.agent_common.boot.private._context import Context  # noqa: E402
from ai_new.modules.agent_test.private import _fixtures  # noqa: E402

work = Path(tempfile.mkdtemp(prefix="ai_new_facts_"))
data = work / "data"
_fixtures.stage(data)
_fixtures.write_config(data, {"server": {"host": "127.0.0.1", "port": 0, "token": ""},
                              "llm": {"base_url": "http://stub.local/v1", "api_key": "k", "model": "stub"},
                              "tickets": {"stall_check": {"enabled": False}}})
os.environ["AI_NEW_DATA"] = str(data)
ctx = Context(data)
_build(ctx, start_phase=False)

allr = ctx.api._routes
internal = sorted(n for n, r in allr.items() if r.get("internal"))
print("\n" + "=" * 70)
print("真装配注册路由 %d 条，其中 internal（HTTP 不放行）%d 条:" % (len(allr), len(internal)))
print("   " + ", ".join(internal))

def routes_of(node, out):
    if isinstance(node, dict):
        for kk in ("call", "send"):
            if isinstance(node.get(kk), str):
                out.add(node[kk])
        for v in node.values():
            routes_of(v, out)
    elif isinstance(node, list):
        for v in node:
            routes_of(v, out)


dem = set()
for p in DEMANDS.glob("*.yaml"):
    routes_of((yaml.safe_load(p.read_text(encoding="utf-8")) or {}).get("do"), dem)
capdoc = yaml.safe_load((API_DATA / "capability-routes.yaml").read_text(encoding="utf-8")) or {}
for name, spec in (capdoc.get("capabilities") or {}).items():
    if name in dem:
        dem |= set(spec.get("calls") or ())
plat = load("ai_new/modules/agent_common/api/data/platform-routes.yaml", "routes")
stray = sorted(set(allr) - dem - plat)
print("\n静态口径：需求 do 树(含聚合能力内部路由) %d ；平台清单 %d ；** 两者都不沾 ** %d"
      % (len(set(allr) & dem), len(set(allr) & plat), len(stray)))
if stray:
    print("   " + ", ".join(stray))

print("\n平台清单里的 caller 分档:", dict(Counter(
    (v or {}).get("caller") for v in (
        yaml.safe_load((API_DATA / "platform-routes.yaml").read_text(encoding="utf-8")) or {}
    ).get("routes", {}).values())))

try:
    if getattr(ctx, "http", None) is not None:
        ctx.http.server_close()
except Exception:
    pass
os.environ.pop("AI_NEW_DATA", None)
shutil.rmtree(work, ignore_errors=True)
