"""Audit all role state machine contracts before failures reach production.

Run python scripts/audit_flow_contract.py. Each violation returns a nonzero
status and fails CI. Rules read only seed and flows and require no session logs.
"""
from __future__ import annotations

import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ai_new.modules.agent.library.private import _pure as lib

SEED = ROOT / "ai_new" / "modules" / "agent" / "library" / "data" / "seed.yaml"
ALLOWED_CHECK_KINDS = {"glob", "contains", "note", "artifact"}
# 必交项证据类型不在本脚本里另立一份：直接读岗位库的声明，避免实现与审计各写一张表。
EVIDENCE_MODIFIERS = {"min_bytes", "min_count"}   # 只修饰 artifact 证据，不单独算证据类型


def build():
    seed = yaml.safe_load(SEED.read_text(encoding="utf-8"))
    refs = lib.stage_refsp({"seed": seed})["refs"]
    contracts = {}
    for role in seed.get("roles") or []:
        if role.get("states"):
            contracts[role["id"]] = (
                role, lib.stage_contractp({"states": role["states"], "refs": refs}))
    return seed, refs, contracts


def evidence_error(gid, ev):
    """必交项证据规则的问题；没有问题时回空串。

    证据类型与 command 种类都读岗位库声明，这里不另立一份枚举。
    """
    if not isinstance(ev, dict) or not ev:
        return f"必交项 {gid} 没有系统证据规则"
    stray = sorted(set(ev) - set(lib.EVIDENCE_KINDS) - EVIDENCE_MODIFIERS)
    if stray:
        return f"必交项 {gid} 的证据类型不受支持: {stray}"
    if not (ev.get("tool") or ev.get("artifact") or ev.get("command")):
        return f"必交项 {gid} 没有系统证据规则"
    if ev.get("command") and str(ev.get("command")) not in lib.COMMAND_EVIDENCE_KINDS:
        return f"必交项 {gid} 的 command 证据种类不受支持: {ev.get('command')}"
    return ""


def _must(state):
    return [m for m in ((state or {}).get("gate") or {}).get("must") or []
            if isinstance(m, dict)]


def audit():
    seed, refs, contracts = build()
    bad = []

    def add(rid, kind, msg):
        bad.append(f"{rid}:{kind}: {msg}")

    for rid, (role, c) in contracts.items():
        by = c["by_id"]
        initial = c["initial"]
        if initial not in by:
            add(rid, "initial", "入口状态不在契约内")
            continue
        if not c["terminals"]:
            add(rid, "terminal", "没有任何终态，流程永远收不了口")
        # 可达性：每个状态都要能从入口走到，否则就是死状态/断头
        for path in by:
            if lib._stage_path(by, initial, path) is None:
                add(rid, "reachable", f"{path} 从入口不可达")
        for path, st in by.items():
            nxt = st.get("next") or []
            for n in nxt:
                if n not in by:
                    add(rid, "edge", f"{path} -> {n} 目标不存在")
                if n == path:
                    add(rid, "edge", f"{path} 自环")
            if st.get("terminal") and nxt:
                add(rid, "terminal", f"{path} 标终态却还有出边 {nxt}")
            if not st.get("terminal") and not nxt:
                add(rid, "deadend", f"{path} 非终态却没有出边")
            for t in c["terminals"]:
                if lib._stage_path(by, initial, t) is None:
                    add(rid, "terminal", f"终态 {t} 从入口不可达")
        # 包装态：自己没有 tools，就只能是子流程入口，且 next 必须精确指向首态
        role_tools = set(role.get("tools") or [])
        for path, st in by.items():
            own = list(st.get("tools") or [])
            for tool in own:
                if role_tools and tool not in role_tools:
                    add(rid, "tools", f"{path} 声明了岗位工具集外的 {tool}")
            if own or not (st.get("next") or []):
                continue
            ref = st.get("ref")
            firsts = []
            if ref and refs.get(ref):
                firsts = [path + "." + str(x.get("id")) for x in refs[ref][:1]]
            for n in st.get("next") or []:
                if ref and firsts and n not in firsts:
                    add(rid, "wrapper", f"{path}(ref={ref}) 下一跳 {n} 不是子流程首态")
                if n in c["terminals"] and n != path:
                    add(rid, "wrapper", f"{path} 包装态直连终态 {n}")
        # 必交项：id 全局唯一、前缀落在本状态、不能空文案
        seen_must = set()
        for path, st in by.items():
            for m in _must(st):
                gid = str(m.get("id") or "")
                if not gid:
                    add(rid, "must", f"{path} 存在无 id 的必交项")
                    continue
                if gid in seen_must:
                    add(rid, "must", f"必交项 id 重复 {gid}")
                seen_must.add(gid)
                # ref 展开后状态带父前缀，而 gate id 仍用子流程原名；前缀允许两种书写
                prefix = gid.rsplit(".", 1)[0]
                if not (path == prefix or path.endswith("." + prefix)
                        or prefix.endswith("." + path)):
                    add(rid, "must", f"必交项 {gid} 不在状态 {path} 命名空间")
                if not str(m.get("text") or "").strip():
                    add(rid, "must", f"必交项 {gid} 没有可读文案")
                why = evidence_error(gid, m.get("evidence"))
                if why:
                    add(rid, "must", why)
            gate = st.get("gate") or {}
            if gate.get("forbid") and not gate.get("hard"):
                add(rid, "forbid", f"{path} 有红线却无硬规则")
            for ck in st.get("checks") or []:
                kind = ck.get("kind")
                if kind not in ALLOWED_CHECK_KINDS:
                    add(rid, "check", f"{path} 未知条件类型 {kind}")
                if kind == "note" and int(ck.get("min_len") or 0) < 1:
                    add(rid, "check", f"{path} note 条件缺 min_len")
                if kind == "glob" and not ck.get("paths"):
                    add(rid, "check", f"{path} glob 条件缺 paths")
                if kind == "artifact" and int(ck.get("min_bytes") or 0) < 1:
                    add(rid, "check", f"{path} artifact 条件缺 min_bytes")
                if kind == "contains" and not (ck.get("path") and ck.get("text")):
                    add(rid, "check", f"{path} contains 条件缺 path/text")
        # 跨岗位最低要求：任何带 terminal 的岗位，终态必须有一条必交项（收口要留痕）
        for t in c["terminals"]:
            if not _must(by.get(t)):
                add(rid, "gate", f"终态 {t} 没有必交项，收口无留痕")

    # PM 知识沉淀：结单路径必须穿过知识态，且知识态自己要有写/读工具与 note 条件
    pm = contracts.get("pm", (None, None))[1]
    if pm:
        by, initial = pm["by_id"], pm["initial"]
        kid = next((i for i in by if i == "req.knowledge"
                    or i.endswith(".req.knowledge")), "")
        for t in pm["terminals"]:
            path = lib._stage_path(by, initial, t) or []
            if kid not in path:
                add("pm", "knowledge", f"结单路径 {path} 未经过知识态")
        k = by.get(kid)
        if not k:
            add("pm", "knowledge", "缺少 req.knowledge 状态")
        else:
            tools = set(k.get("tools") or [])
            need = {"knowledge_read", "knowledge_write", "artifact_read", "ticket_note"}
            if not need <= tools:
                add("pm", "knowledge", f"知识态缺工具 {need - tools}")
            if not any(ck.get("kind") == "note" for ck in k.get("checks") or []):
                add("pm", "knowledge", "知识态没有结论备注长度条件")

    return contracts, bad


def main():
    contracts, bad = audit()
    print(f"审计岗位 {len(contracts)} 个")
    for line in bad:
        print(f"[FAIL] {line}")
    if bad:
        return 1
    print("[OK] 状态机契约无违规")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
