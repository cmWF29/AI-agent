# -*- coding: utf-8 -*-
"""真装配 A/B 探针（第二版）：走真实 demand_engine.run 入口，复现越界链路。

A 路径（真实业务链路）：
  HTTP 闸 platform:http -> demand_engine.run -> 需求 do 树 -> tickets 能力（caller=None）
  -> 模块内部再 caller=None 调一个"tickets 无权、也没登记"的业务路由

B 路径（同一段模块代码，模块自身作用域进入）：应当被 internal-calls 台账拦下
"""
from __future__ import annotations

import glob
import os
import shutil
import sys
import tempfile
import threading
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]  # docs/reports/caller-none-audit/x.py -> 仓库根
sys.path.insert(0, str(ROOT))
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

from ai_new.modules.agent_common.boot.private._boot import _build  # noqa: E402
from ai_new.modules.agent_common.boot.private._context import Context  # noqa: E402
from ai_new.modules.agent_test.private import _fixtures  # noqa: E402

work = Path(tempfile.mkdtemp(prefix="ai_new_probe2_"))
data = work / "data"
_fixtures.stage(data)
_fixtures.write_config(data, {
    "server": {"host": "127.0.0.1", "port": 0, "token": ""},
    "llm": {"base_url": "http://stub.local/v1", "api_key": "k", "model": "stub"},
    "tickets": {"stall_check": {"enabled": False}},
})

# 临时需求：只有一步。do 树里 caller 由引擎写成 None，这是现有实现的事实。
dmd = data / "agent_common" / "demand_engine" / "demands"
dmd.mkdir(parents=True, exist_ok=True)
(dmd / "probe-intrusion.yaml").write_text(
    "id: probe-intrusion\n"
    "title: 越界探针（临时，不提交）\n"
    "tags: [probe]\n"
    "enabled: true\n"
    "callable: true\n"
    "completion: inline\n"
    "'on': []\n"
    "do:\n"
    "- call: tickets.__intrusion\n"
    "  as: step\n", encoding="utf-8")

os.environ["AI_NEW_DATA"] = str(data)
ctx = Context(data)
_build(ctx, start_phase=False)

doc = yaml.safe_load(open(str(ROOT / "ai_new/modules/agent_common/api/data/internal-calls.yaml"),
                           encoding="utf-8"))
ledger = {r.get("caller"): set(r.get("targets") or ()) for r in (doc.get("calls") or [])}

TARGET = None
for cand in ("knowledge.overview", "knowledge.list", "artifacts.group", "logs.index", "cloud.status"):
    spec = ctx.api.contract(cand).get("in") or {}
    need = [k for k, v in spec.items() if isinstance(v, dict) and v.get("req")]
    if ctx.api.route(cand) is not None and not need:
        TARGET = cand
        break

print("目标路由:", TARGET)
print("tickets 台账授权:", sorted(ledger.get("tickets") or ()))
print("目标是否已对 tickets 登记:", TARGET.split(".")[0] in (ledger.get("tickets") or set()))
print("internal_call_mode:", (ctx.cfg.get("api") or {}).get("internal_call_mode"))
print()


def _probe(ctx_, payload):
    try:
        out = ctx_.api.call(TARGET, {}, caller=None)
        return {"ok": True, "leak": True, "keys": sorted(out)[:5] if isinstance(out, dict) else "?"}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "leak": False, "code": getattr(exc, "code", ""),
                "error": str(exc)[:100]}


ctx.api.register("tickets.__intrusion", _probe, module="tickets")

print("=" * 78)
print("A 真实链路：demand_engine.run（HTTP 闸身份）-> probe-intrusion 需求 -> tickets 能力 -> caller=None")
try:
    a = ctx.api.call("demand_engine.run",
                     {"id": "probe-intrusion", "input": {}},
                     caller="platform:http", direct=True)
    print("   需求返回:", {k: a.get(k) for k in ("ok", "demand", "calls") if k in a})
    step = (a.get("result") or {})
    print("   能力内部结果:", step)
except Exception as exc:  # noqa: BLE001
    print("   被拒:", getattr(exc, "code", ""), exc)

print("\nB 同一段能力代码，模块自身作用域进入（platform:boot 直连只是为了绕过 HTTP 准入表）")
try:
    b = ctx.api.call("tickets.__intrusion", {}, caller="platform:boot", direct=True)
    print("   结果:", b)
except Exception as exc:  # noqa: BLE001
    print("   被拒:", getattr(exc, "code", ""), exc)

print("\nC 平台身份万能钥匙：caller='platform:demand_engine' 直接点名业务路由")
try:
    c = ctx.api.call(TARGET, {}, caller="platform:demand_engine", direct=True)
    print("   结果: 通过，返回 keys =", sorted(c)[:5] if isinstance(c, dict) else type(c))
except Exception as exc:  # noqa: BLE001
    print("   被拒:", getattr(exc, "code", ""), exc)

print("\nD 后台线程空作用域 caller=None（模拟定时器/线程池/装配期）")
box = {}


def _bg():
    try:
        box["r"] = ctx.api.call(TARGET, {}, caller=None)
    except Exception as exc:  # noqa: BLE001
        box["e"] = exc


th = threading.Thread(target=_bg)
th.start()
th.join()
print("   结果:", "通过（空身份->platform:boot）" if "e" not in box else "被拒: %s" % getattr(box["e"], "code", ""))

print("\nE internal=True 路由清单（HTTP 拒绝，但平台身份可直调）:")
# routes() 只列公开面，internal 路由在它里面永远看不到，必须读 _routes
internal = sorted(n for n, r in ctx.api._routes.items() if r.get("internal"))
print("   共 %d 条: %s" % (len(internal), internal))

print("\nF 现存未登记调用对 artifacts -> scope.resolve 的 A/B（这条真实存在于生产代码）")
ledger_art = set(ledger.get("artifacts") or ())
print("   artifacts 台账:", sorted(ledger_art), "| scope 在台账内:", "scope" in ledger_art)


def _art_probe(ctx_, payload):
    try:
        out = ctx_.api.call("scope.resolve", {"raw": "x", "kind": "path"}, caller=None)
        return {"ok": True, "leak": True, "value": str(out)[:30]}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "leak": False, "code": getattr(exc, "code", "")}


def _art_trampoline(ctx_, payload):
    return ctx_.api.call("artifacts.__intrusion", {}, caller=None)


ctx.api.register("artifacts.__intrusion", _art_probe, module="artifacts")
ctx.api.register("demand_engine.__trampoline2", _art_trampoline, module="demand_engine")
print("   A(需求链身份):", ctx.api.call("demand_engine.__trampoline2", {},
                                        caller="platform:demand_engine", direct=True))
print("   B(artifacts 自身身份):", ctx.api.call("artifacts.__intrusion", {},
                                              caller="platform:boot", direct=True))

print("\n" + "=" * 78)
names = {r["name"] for r in ctx.api.routes()}
dem = set()


def walk(node):
    if isinstance(node, dict):
        for k in ("call", "send"):
            if isinstance(node.get(k), str):
                dem.add(node[k])
        for v in node.values():
            walk(v)
    elif isinstance(node, list):
        for v in node:
            walk(v)


for p in glob.glob(str(ROOT / "ai_new/modules/agent_common/demand_engine/data/demands/*.yaml")):
    walk((yaml.safe_load(open(p, encoding="utf-8")) or {}).get("do"))


def keys(rel, key):
    p = ROOT / rel
    return set(((yaml.safe_load(p.read_text(encoding="utf-8")) or {}).get(key) or {})) if p.exists() else set()


plat = keys("ai_new/modules/agent_common/api/data/platform-routes.yaml", "routes")
cap = keys("ai_new/modules/agent_common/api/data/capability-routes.yaml", "capabilities")
unowned = sorted(n for n in names if n not in dem and n not in plat and n not in cap)
print("真实注册路由: %d ；需求登记 %d ；平台 %d ；能力表 %d ；** 三处都无 ** %d"
      % (len(names), len(names & dem), len(names & plat), len(names & cap), len(unowned)))
print("无主路由清单:")
for n in unowned:
    print("   %-34s module=%s" % (n, ctx.api.route(n).get("module")))

try:
    if getattr(ctx, "http", None) is not None:
        ctx.http.server_close()
except Exception:
    pass
os.environ.pop("AI_NEW_DATA", None)
shutil.rmtree(work, ignore_errors=True)
