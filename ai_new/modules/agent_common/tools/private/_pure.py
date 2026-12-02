"""工具库纯函数：记录合并、依赖就绪判定、清单成形。不读盘、不探测、不执行。

探测快照（哪些命令/包/凭证在位）由闭环能力从 host/config 取来交入；
这里只给定快照做判定与文本成形，不自己碰主机与环境。
"""
from __future__ import annotations


# 依赖分类枚举键：结构性分类保留代码；其中文展示标签由模板表传入。
_DEP_KIND_IDS = ("cli", "pip", "env", "config", "resources")

# 所有岗位都可用的安全工具：只读检索、读写交付件与知识、工单备注、待办。
# 这里做兜底注入，避免某个阶段/岗位漏登记后直接“没有工具可用”。
_SAFE_TOOLS = {"repo_read", "artifact_read", "artifact_write", "knowledge_read",
               "knowledge_search", "ticket_read_doc", "ticket_note", "todo"}
# PM 的编排权也常驻：否则 owner 包装态只拿到受理工具，明明要派活却“没有 role_spawn”。
_ORCH_TOOLS = {"role_spawn", "role_task", "ticket_split", "prompt_read", "prompt_patch"}


def merge(p):
    """内置注册表清单 ∪ 外部登记记录（data/tools.yaml）；内置优先，外部不覆盖同名。

    disabled 为已禁用 Skill 标识集合：归属这些 Skill 的外部工具不进合并清单。
    """
    builtin = p.get("builtin") or []
    external = p.get("external") or {}
    disabled = set(p.get("disabled") or [])
    seen = {t.get("name") for t in builtin if t.get("name")}
    items = [dict(t) for t in builtin]
    for name, rec in (external or {}).items():
        if not name or name in seen:
            continue
        row = dict(rec or {})
        row.setdefault("name", name)
        row.setdefault("builtin", False)
        if row.get("skill") and row["skill"] in disabled:
            continue
        items.append(row)
    items.sort(key=lambda x: x.get("name") or "")
    return {"items": items}


def pickp(p):
    """合并清单按岗位名单交集裁剪；名单为空按会话类型放行。disabled 为项目禁用工具名集合，不进运行名单。

    成形归模块，注册表与外部候选由路由给齐。
    """
    items = p.get("items") or []
    allow = p.get("tools") or []
    kind = p.get("kind")
    disabled = set(p.get("disabled") or [])
    if allow:
        wanted = set(allow) | _SAFE_TOOLS
        if kind == "pm":
            wanted |= _ORCH_TOOLS
        base = [t for t in items if t.get("name") in wanted]
    else:
        base = [t for t in items
                if not t.get("kinds") or (kind and kind in (t.get("kinds") or []))]
    base = [t for t in base if t.get("name") not in disabled]
    return {"items": [{"name": t.get("name"), "desc": t.get("desc"),
                       "params": t.get("params"), "module": t.get("module")}
                      for t in base]}


def scope(items, kind):
    """按来源裁剪清单：builtin=代码内置工具库，external=外部登记/拆解来的工具，all=全量。

    内置与外部工具的划分在此成形；视图只按组取数，不在前端做判断。
    """
    items = items or []
    if kind == "builtin":
        return [t for t in items if t.get("builtin")]
    if kind == "external":
        return [t for t in items if not t.get("builtin")]
    return list(items)


def _missing_for(deps, snapshot):
    """按依赖分类对照快照，列出缺项；resources 不在在线探测范围，只登记不判。"""
    deps = deps or {}
    snap = snapshot or {}
    missing = []
    for kind in _DEP_KIND_IDS:
        names = deps.get(kind) or []
        if kind == "resources":
            continue
        present = snap.get(kind) or {}
        for name in names:
            name = str(name or "")
            if not name:
                continue
            ok = present.get(name)
            if kind in ("env", "config"):
                ok = bool(ok)
            if not ok:
                missing.append({"kind": kind, "name": name})
    return missing


def probe(p):
    """单条工具依赖 → 就绪状态；缺什么记清楚，不在这里装东西。"""
    deps = p.get("deps") or {}
    missing = _missing_for(deps, p.get("snapshot"))
    return {"status": "ok" if not missing else "missing", "missing": missing}


def _dep_label(tpl, kind):
    return (tpl or {}).get("label_" + kind) or kind


def _deps_text(deps, tpl):
    deps = deps or {}
    parts = []
    for kind in _DEP_KIND_IDS:
        names = [str(x) for x in (deps.get(kind) or []) if str(x or "")]
        if names:
            parts.append("%s: %s" % (_dep_label(tpl, kind), "、".join(names)))
    return "；".join(parts) if parts else ((tpl or {}).get("label_none") or "")


def _missing_text(missing, tpl):
    if not missing:
        return ""
    return "、".join("%s:%s" % (_dep_label(tpl, m.get("kind")), m.get("name"))
                     for m in missing)


def install_plan(p):
    """合并后工具清单 + 在位快照 → 安装计划：pip 包可自动装，cli/env/config 需人工处理。

    只算计划不执行；resources 不在在线探测范围，也不进计划。
    """
    snap = p.get("snapshot") or {}
    pip, manual = [], {"cli": [], "env": [], "config": []}
    seen = set()
    for t in p.get("tools") or []:
        deps = t.get("deps") or {}
        for m in _missing_for(deps, snap):
            kind, name = m.get("kind"), str(m.get("name") or "")
            if kind == "pip":
                if name not in seen:
                    seen.add(name)
                    pip.append(name)
            else:
                entry = {"tool": t.get("name") or "", "name": name}
                if entry not in manual[kind]:
                    manual[kind].append(entry)
    return {"pip": pip, "manual": manual,
            "ready": not pip and not any(manual[k] for k in manual)}


def _group_deps(tools, snapshot):
    """遍历工具依赖，按类别聚合成在位 / 缺失两组；缺失项带归属工具。resources 只登记不判。"""
    groups = {kind: {"present": [], "missing": []} for kind in _DEP_KIND_IDS}
    seen = {kind: set() for kind in _DEP_KIND_IDS}
    resources, res_seen = [], set()
    for t in tools or []:
        deps = t.get("deps") or {}
        tname = t.get("name") or ""
        for kind in _DEP_KIND_IDS:
            names = deps.get(kind) or []
            present = snapshot.get(kind) or {}
            for name in names:
                name = str(name or "")
                if not name:
                    continue
                if kind == "resources":
                    if name not in res_seen:
                        res_seen.add(name)
                        resources.append(name)
                    continue
                ok = present.get(name)
                if kind in ("env", "config"):
                    ok = bool(ok)
                if name in seen[kind]:
                    if not ok:
                        for m in groups[kind]["missing"]:
                            if m["name"] == name and tname and tname not in m["tools"]:
                                m["tools"].append(tname)
                    continue
                seen[kind].add(name)
                if ok:
                    groups[kind]["present"].append(name)
                else:
                    groups[kind]["missing"].append(
                        {"name": name, "tools": [tname] if tname else []})
    groups["resources"] = resources
    return groups


def deps_report(p):
    """依赖盘点：合并清单 + 在位快照 → 分类在位/缺失、工具就绪统计与安装计划。

    只读盘点，不装东西；可自动装的缺失 pip 与待人工项随 plan 成形，供视图先检查再决定安装。
    """
    tools = p.get("tools") or []
    snapshot = p.get("snapshot") or {}
    groups = _group_deps(tools, snapshot)
    plan = install_plan({"tools": tools, "snapshot": snapshot})
    ready_tools = sum(1 for t in tools
                      if not _missing_for(t.get("deps") or {}, snapshot))
    manual_missing = sum(len(plan["manual"][k]) for k in plan["manual"])
    return {
        "total": len(tools),
        "ready": ready_tools,
        "missing_tools": len(tools) - ready_tools,
        "can_install": bool(plan["pip"]),
        "install_blocked": not plan["pip"],
        "pip_missing": len(plan["pip"]),
        "manual_missing": manual_missing,
        "plan": plan,
        "groups": groups,
    }


def external_pending(p):
    """外部工具执行占位：后端未接入前回显登记与依赖提示；不碰主机、不执行。"""
    rec = p.get("rec") or {}
    name = p.get("tool") or ""
    tpl = p.get("tpl") or {}
    msg_tpl = tpl.get("external_pending") or ""
    return {"ok": False, "code": "external_pending", "tool": name,
            "desc": rec.get("desc") or "", "args": p.get("args") or {},
            "deps": _deps_text(rec.get("deps") or {}, tpl),
            "message": msg_tpl.format(name=name) if msg_tpl else ""}


def listing(p):
    """合并后工具清单翻成只读清单行：参数、可见类型、依赖、就绪状态都成形为文本。

    disabled_names 为项目禁用工具名集合：行内打 disabled_project 标记，仍展示供重新启用。
    """
    disabled_names = set(p.get("disabled_names") or [])
    tpl = p.get("tpl") or {}
    rows = []
    for t in p.get("tools") or []:
        params = t.get("params") or []
        param_text = "; ".join(
            "%s: %s%s" % (x.get("name") or "", x.get("type") or "string",
                          "*" if x.get("required") else "")
            for x in params)
        kinds = t.get("kinds") or []
        kinds_text = (tpl.get("label_all") or "") if not kinds else "、".join(str(k) for k in kinds)
        deps = t.get("deps") or {}
        status = probe({"deps": deps, "snapshot": p.get("snapshot")})
        rows.append({
            "name": t.get("name") or "",
            "desc": t.get("desc") or "",
            "module": t.get("module") or "",
            "params": param_text,
            "kinds": kinds_text,
            "deps": _deps_text(deps, tpl),
            "status": status["status"],
            "status_text": (tpl.get("label_ready") or "") if status["status"] == "ok" else (tpl.get("label_deps_missing") or ""),
            "missing": _missing_text(status["missing"], tpl),
            "builtin": bool(t.get("builtin")),
            "skill": t.get("skill") or "",
            "disabled_project": t.get("name") in disabled_names,
            "disabled_text": (tpl.get("label_disabled_project") or "") if t.get("name") in disabled_names else "",
            "source": (tpl.get("label_builtin") or "") if t.get("builtin") else (tpl.get("label_external") or ""),
        })
    return {"items": rows}
