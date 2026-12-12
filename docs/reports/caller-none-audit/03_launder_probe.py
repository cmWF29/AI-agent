# -*- coding: utf-8 -*-
"""H 探针：模块借 demand_engine 洗白。tickets 台账里没有 projects，但可以点名需求让引擎代跑。"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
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

work = Path(tempfile.mkdtemp(prefix="ai_new_probe4_"))
data = work / "data"
_fixtures.stage(data)
_fixtures.write_config(data, {
    "server": {"host": "127.0.0.1", "port": 0, "token": ""},
    "llm": {"base_url": "http://stub.local/v1", "api_key": "k", "model": "stub"},
    "tickets": {"stall_check": {"enabled": False}},
})
os.environ["AI_NEW_DATA"] = str(data)
ctx = Context(data)
_build(ctx, start_phase=False)

doc = yaml.safe_load(open(str(ROOT / "ai_new/modules/agent_common/api/data/internal-calls.yaml"),
                           encoding="utf-8"))
ledger = {r.get("caller"): set(r.get("targets") or ()) for r in (doc.get("calls") or [])}
print("tickets 台账:", sorted(ledger.get("tickets") or ()))
print("台账里有 projects 吗:", "projects" in (ledger.get("tickets") or set()))
print("PLATFORM_UTILS 是否含 demand_engine:", "demand_engine" in __import__(
    "ai_new.modules.agent_common.api.private._registry", fromlist=["x"]).PLATFORM_UTILS)
print()

# 以 tickets 身份进入（module:tickets），先直接点名 projects.create：应被台账拦
def _direct_projects(ctx_, payload):
    try:
        return {"ok": True, "r": ctx_.api.call(
            "knowledge.save",
            {"name": "越界-直调", "content": "x", "layer": "project", "project": "p1"},
            caller=None)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "code": getattr(exc, "code", ""), "error": str(exc)[:90]}


def _launder(ctx_, payload):
    """同一目标，改走 demand_engine.run：引擎是平台件，模块调它不算越界。"""
    try:
        return {"ok": True, "r": ctx_.api.call(
            "demand_engine.run",
            {"id": "knowledge-write",
             "input": {"name": "越界-洗白", "content": "x",
                       "layer": "project", "project": "p1"}},
            caller=None)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "code": getattr(exc, "code", ""), "error": str(exc)[:90]}


ctx.api.register("tickets.__direct_projects", _direct_projects, module="tickets")
ctx.api.register("tickets.__launder", _launder, module="tickets")

print("H1 tickets 身份直调 projects.create（台账未登记，应拒）:")
print("   ", ctx.api.call("tickets.__direct_projects", {}, caller="platform:boot", direct=True))

print("\nH2 tickets 身份改走 demand_engine.run -> projects-create 需求（同一效果）:")
out = ctx.api.call("tickets.__launder", {}, caller="platform:boot", direct=True)
r = (out.get("r") or {})
print("   ok=%s calls=%s failed=%s" % (r.get("ok"), r.get("calls"),
                                       (r.get("failed") or {}).get("code")))

try:
    if getattr(ctx, "http", None) is not None:
        ctx.http.server_close()
except Exception:
    pass
os.environ.pop("AI_NEW_DATA", None)
shutil.rmtree(work, ignore_errors=True)
