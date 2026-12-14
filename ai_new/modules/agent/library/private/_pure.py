"""Merge, query and format seed and user records without disk or clock access."""
from __future__ import annotations

def _glob_one(text, pattern):
    """`*` `?` 通配，纯字符比较，不借标准库。"""
    if not pattern:
        return text == ""
    head, rest = pattern[0], pattern[1:]
    if head == "*":
        if not rest:
            return True
        for i in range(len(text) + 1):
            if _glob_one(text[i:], rest):
                return True
        return False
    if head == "?":
        return bool(text) and _glob_one(text[1:], rest)
    return bool(text) and text[0] == head and _glob_one(text[1:], rest)


def _glob(path, pattern):
    parts = [p for p in pattern.split("/") if p not in ("", ".")]
    segs = [s for s in path.split("/") if s not in ("", ".")]
    return _glob_path(segs, parts)


def _glob_path(segs, parts):
    if not parts:
        return not segs
    head, rest = parts[0], parts[1:]
    if head == "**":
        for i in range(len(segs) + 1):
            if _glob_path(segs[i:], rest):
                return True
        return False
    return bool(segs) and _glob_one(segs[0], head) and _glob_path(segs[1:], rest)




def _records(p):
    seed = p.get("seed") or {}
    user = p.get("user") or {}
    kind = p.get("kind") or "roles"
    seed_recs = seed.get(kind) or []
    # 种子定义的条目恒以种子为准：下面按 rid 覆盖写入，用户覆盖层同名副本
    # 不挤掉种子契约；覆盖层只登记运行时新增的自建条目。
    out = {rid: dict(rec) for rid, rec in user.items()}
    for rec in seed_recs:
        rid = rec.get("id")
        if not rid:
            continue
        out[rid] = dict(rec, builtin=True)
    return out


def _note_ok(notes, min_len):
    """结论备注达标：存在至少一条达到最小长度的非空备注。

    条目可为纯文本；dict 条目按 event 过滤（event 存在且非 note 的系统事件不计）。
    """
    for n in notes or []:
        if isinstance(n, dict):
            if n.get("event") and n.get("event") != "note":
                continue
            txt = str(n.get("text") or "")
        else:
            txt = str(n or "")
        if len(txt.strip()) >= int(min_len or 1):
            return True
    return False


def _check_desc(c, tpl):
    """单条流程检查规则翻成可读中文；形状来自 flows 记录，缺字段不报错。"""
    tpl = tpl or {}
    kind = c.get("kind")
    paths = c.get("paths") or []
    joined = "、".join(paths)
    minb = c.get("min_bytes")
    if kind == "contains":
        head = (tpl.get("check_contains") or "").format(text=c.get("text") or "")
    elif kind == "note":
        head = tpl.get("check_note") or ""
    else:
        match = c.get("match") or "all"
        if match == "any":
            head = (tpl.get("check_any") or "").format(paths=joined)
        else:
            head = (tpl.get("check_all") or "").format(paths=joined)
    if minb:
        head += (tpl.get("check_min_bytes") or "").format(minb=minb)
    return head


def _position(rec, flow, prompt_text="", tpl=None):
    """岗位 = 系统提示词引用 + 红线/必做 + 工具清单 + 自己的状态机与验收检查。

    状态集/转移/检查项直接写在岗位记录里（checks/states/kind），不再另存流程实体；
    只有被多个岗位复用的子流程才留在流程库，靠状态节点 ref 指过去。
    正文取提示词文件内容；提示词归属模块由记录 prompt_module 标注。
    """
    tpl = tpl or {}
    flow = flow or rec
    checks = [dict(c, desc=_check_desc(c, tpl)) for c in (flow.get("checks") or [])]
    stages = flow.get("states") or flow.get("stages") or []
    must_outputs = []
    for c in checks:
        must_outputs.extend(c.get("paths") or [])
    flow_id = rec.get("flow") or flow.get("id") or ""
    return {"id": rec.get("id"), "cn": rec.get("cn"),
            "prompt_file": rec.get("prompt_file"),
            "prompt_module": rec.get("prompt_module") or "agent/library",
            "prompt": prompt_text or "",
            "must_outputs": must_outputs,
            "forbidden": rec.get("forbidden") or [],
            "must_dos": rec.get("must_dos") or [],
            "tools": rec.get("tools") or [],
            "flow_id": flow_id,
            "stages": stages,
            "skill": rec.get("skill") or "",
            "builtin": bool(rec.get("builtin")),
            "readonly": bool(rec.get("readonly")),
            "system": bool(rec.get("system")),
            "flow": {"id": flow.get("id") or flow_id,
                     "cn": flow.get("cn") or "",
                     "checks": checks,
                     "states": stages}}


def reviewp(p):
    """一轮收尾评审：缺口清单 + 已回催次数 → 三态判定（纯计算，不带时钟）。

    pass      没有缺口，本轮交付达标；
    repush    有缺口且未超上限：计数 +1，交回催缺口清单；
    exhausted 有缺口但重试已到上限：不再催，留卡点交上层裁决。
    重试上限由需求层从配置传入，纯函数不持有策略默认值。
    """
    missing = p.get("missing") or []
    retries = int(p.get("retries") or 0)
    limit = int(p.get("max_retries"))
    text = "; ".join(_gap_text(g) for g in missing)
    if not missing:
        return {"verdict": "pass", "missing": [], "missing_text": "",
                "retries": retries, "repush": []}
    if retries < limit:
        return {"verdict": "repush", "missing": missing, "missing_text": text,
                "retries": retries + 1, "repush": missing}
    return {"verdict": "exhausted", "missing": missing, "missing_text": text,
            "retries": retries, "repush": []}


def _collect_ids(nodes, prefix, refs, alias):
    for node in nodes or []:
        if not isinstance(node, dict):
            continue
        nid = node.get("id")
        if not nid:
            # 根级 ref：子流程直接展开到当前前缀，不额外造一个包装态。
            if node.get("ref") and refs:
                _collect_ids(refs[node["ref"]], prefix, refs, alias)
            continue
        path = node.get("path") or (nid if not prefix else prefix + "." + nid)
        alias[nid] = path
        sub = node.get("children")
        if node.get("ref") and refs:
            sub = refs[node["ref"]]
        _collect_ids(sub, path, refs, alias)


def _flatten_states(nodes, prefix, depth, refs, out, parents, children, depths):
    alias = {}
    _collect_ids(nodes, prefix, refs, alias)
    for node in nodes or []:
        if not isinstance(node, dict):
            continue
        nid = node.get("id")
        if not nid:
            # 根级 ref：把子流程状态直接挂到当前前缀，避免生成只有 ref 的假工位。
            if node.get("ref") and refs:
                _flatten_states(refs[node["ref"]], prefix, depth, refs, out, parents, children, depths)
            continue
        path = node.get("path") or (nid if not prefix else prefix + "." + nid)
        rec = dict(node)
        rec["path"] = path
        ref_id = node.get("ref")
        nexts = []
        for x in node.get("next") or []:
            if ref_id and x == ref_id and refs and refs[ref_id]:
                first = refs[ref_id][0]
                nexts.append(path + "." + (first.get("id") or ""))
            else:
                nexts.append(alias.get(x, x))
        rec["next"] = nexts
        if prefix:
            parents[path] = prefix
        children.setdefault(path, [])
        depths[path] = depth
        out.append(rec)
        if prefix:
            children[prefix].append(path)
        sub = node.get("children")
        if node.get("ref") and refs:
            sub = refs[node["ref"]]
        _flatten_states(sub, path, depth + 1, refs, out, parents, children, depths)


def _active_list(p):
    """归一活跃状态集合：active 列表优先；否则回退单值 stage。"""
    act = p.get("active")
    if isinstance(act, list):
        return [str(x).strip() for x in act if str(x).strip()]
    stage = str(p.get("stage") or "").strip()
    return [stage] if stage else []


def _size_ok(path, c, sizes, contents):
    """文件字节下限：大小只认盘上/清单给出的 size，不从正文字数猜。"""
    floor = int(c.get("min_bytes") or 0)
    if floor <= 0:
        return True
    size = (sizes or {}).get(path)
    if size is None and path in (contents or {}):
        size = len((contents.get(path) or "").encode("utf-8"))
    return size is not None and int(size) >= floor


def _check_missing(checks, files, contents, tpl, notes=None, sizes=None, artifacts=None):
    """单状态交付件条件判定：复用 glob/contains/note/artifact 规则，返回未达标项。

    只校验交付件是否落盘达标，不做任何语义判断；规则形状来自流程记录。
    notes 为本轮结论备注条目（dict 含 text 或字符串），供 note 类检查依据；
    sizes 为交付件路径→字节数，min_bytes 只认这个客观值；
    artifacts 为本会话真实成功写盘记录（path/size），供 artifact 类客观证据判定。
    """
    missing = []
    for c in checks:
        kind = c.get("kind")
        if kind == "glob":
            paths = c.get("paths") or []
            match = c.get("match") or "all"
            floor = int(c.get("min_bytes") or 0)
            if match == "any":
                if not any(_glob(f, pat) and _size_ok(f, c, sizes, contents)
                           for f in files for pat in paths):
                    missing.append({"kind": kind, "paths": paths, "match": match,
                                    "min_bytes": floor,
                                    "reason": tpl.get("missing_any") or ""})
            else:
                for pat in paths:
                    if not any(_glob(f, pat) and _size_ok(f, c, sizes, contents) for f in files):
                        missing.append({"kind": kind, "path": pat, "match": match,
                                        "min_bytes": floor})
        elif kind == "contains":
            text = c.get("text")
            if not any(text and text in (contents.get(f) or "") for f in files):
                missing.append({"kind": kind, "text": text,
                                "reason": tpl.get("missing_contains") or ""})
        elif kind == "note":
            if not _note_ok(notes, c.get("min_len")):
                missing.append({"kind": kind,
                                "reason": tpl.get("missing_note") or ""})
        elif kind == "artifact":
            # 只认本会话真实成功的 artifact_write 回执：模型文字里写“已落盘”不算证据。
            floor = int(c.get("min_bytes") or 0)
            if not _artifact_ok(artifacts, floor, c.get("min_count")):
                missing.append({"kind": kind, "min_bytes": floor,
                                "min_count": int(c.get("min_count") or 1),
                                "reason": tpl.get("missing_artifact") or ""})
    return missing


def _artifact_ok(artifacts, min_bytes, min_count=None):
    """真实写盘证据：去重后只统计达到字节下限的条目，再核条数。"""
    rows = []
    for a in artifacts or []:
        if isinstance(a, dict):
            path, size = str(a.get("path") or ""), int(a.get("size") or 0)
        else:
            path, size = str(a or ""), 0
        if path and size >= min_bytes and path not in rows:
            rows.append(path)
    return len(rows) >= max(1, int(min_count or 1))


def stage_contractp(p):
    """状态机契约定形：states/stages 列表（可嵌套 children、可 ref 引用子流程）→ 路径索引、初始与终态集合。

    refs 是子流程契约表：节点 ref=R 时把 refs[R] 以 父.R 前缀并入索引；next 引用写全路径。
    """
    machine = p.get("machine") or {}
    raw = p.get("states") or p.get("stages") or machine.get("states") or []
    refs = p.get("refs") or machine.get("refs") or {}
    out, parents, children, depths = [], {}, {}, {}
    _flatten_states(raw, "", 0, refs, out, parents, children, depths)
    by = {s["path"]: s for s in out}
    initial = out[0]["path"] if out else ""
    terminals = [s["path"] for s in out if s.get("terminal")]
    return {"states": out, "stages": out, "by_id": by, "initial": initial,
            "terminals": terminals, "parents": parents, "children": children,
            "depth": depths, "checks": p.get("checks") or machine.get("checks") or []}


def stage_refsp(p):
    """子流程引用表：流程记录中 kind=process 的条目归成 {id: states}，供契约 ref 展开。

    纯表提取，不内嵌任何流程节点；记录形状来自种子与用户流程库。
    """
    flows = _records({"seed": p.get("seed"), "user": p.get("flows"), "kind": "flows"})
    refs = {}
    for rid, rec in flows.items():
        if rec.get("kind") == "process":
            refs[rid] = rec.get("states") or []
    return {"refs": refs}


def flow_to_statesp(p):
    """旧流程 nodes/edges 归一为状态机 states：边转 next 邻接，无出边者标终态。"""
    nodes = p.get("nodes") or []
    nexts = {n: [] for n in nodes}
    for edge in p.get("edges") or []:
        if isinstance(edge, (list, tuple)) and len(edge) == 2:
            a, b = edge
            if a in nexts and b not in nexts[a]:
                nexts[a].append(b)
    states = [{"id": n, "next": nexts[n], "terminal": not nexts[n]} for n in nodes]
    return {"states": states}


def stage_apply_overridesp(p):
    """动态并入状态机覆盖：add 增节点，remove 删节点及其出边，edges 追加邻接。

    纯数据成形，不读盘；返回并入后的 states 列表。内置保护由需求层在调用前判定。
    """
    base = p.get("states") or p.get("stages") or []
    by = {s.get("id"): dict(s) for s in base if isinstance(s, dict) and s.get("id")}
    # ref 节点没有 id，仍须原样透传并保持原位置：先展开 refs 再套覆盖会丢掉子流程，
    # 导致 PM 这类只声明 {ref} 的岗位拿到空状态机。
    order = [s.get("id") for s in base if isinstance(s, dict)]
    for node in p.get("add") or []:
        if isinstance(node, dict) and node.get("id"):
            if node["id"] not in by:
                order.append(node["id"])
            by[node["id"]] = dict(node)
    for rid in p.get("remove") or []:
        by.pop(rid, None)
        for rec in by.values():
            rec["next"] = [x for x in (rec.get("next") or []) if x != rid]
    for edge in p.get("edges") or []:
        if isinstance(edge, (list, tuple)) and len(edge) == 2:
            a, b = edge
            if a in by and b in by and b not in by[a].get("next", []):
                by[a].setdefault("next", []).append(b)
    out = []
    for s in base:
        if not isinstance(s, dict):
            continue
        sid = s.get("id")
        rec = by.get(sid) if sid else dict(s)
        if rec:
            out.append(rec)
    added = {s.get("id") for s in base if isinstance(s, dict) and s.get("id")}
    for sid in order:
        if sid not in added and sid in by:
            out.append(by[sid])
    return {"states": out}


def stage_conditionsp(p):
    """汇总活跃状态交付件条件缺口：各活跃状态 checks 跑落盘校验，不做语义判断。

    岗位级 checks 只在活跃集合触及终态时参与：它是交付门槛，不是早期阶段的进度门槛。
    """
    contract = p.get("contract") or {}
    by = contract.get("by_id") or {}
    active = _active_list(p)
    tpl = p.get("tpl") or {}
    files = p.get("files") or []
    contents = p.get("contents") or {}
    notes = p.get("notes") or []
    sizes = p.get("sizes") or {}
    artifacts = p.get("artifacts") or []
    missing = []
    # 岗位级 checks 是终态交付门槛：流程没走到终态前不该拿它回催，
    # 否则受理/澄清这种早期阶段会一直被“任一命中即可”卡住重试。
    terminals = contract.get("terminals") or []
    if active and any(x in terminals for x in active):
        missing.extend(_check_missing(contract.get("checks") or [], files, contents, tpl, notes, sizes, artifacts))
    for path in active:
        rec = by.get(path) or {}
        missing.extend(_check_missing(rec.get("checks") or [], files, contents, tpl, notes, sizes, artifacts))
    return {"missing": missing}


def _stage_path(by, start, target):
    """状态机最短路径：从 start 沿 next 走到 target，含两端；不可达返回 None。

    一轮会话可能连做多步（受理→澄清→计划→分派→执行），状态机必须允许一次推进多跳，
    但路径上的每一跳门禁都要交齐，不能借“跨步”绕过中间态的交付条件。
    """
    if not start or not target or start not in by or target not in by:
        return None
    if start == target:
        return [start]
    queue = [(start, [start])]
    seen = {start}
    while queue:
        node, path = queue.pop(0)
        for nxt in (by.get(node) or {}).get("next") or []:
            nx = str(nxt)
            if nx in seen or nx not in by:
                continue
            if nx == target:
                return path + [nx]
            seen.add(nx)
            queue.append((nx, path + [nx]))
    return None


def _edge_verdict(cond):
    """从迁移边 when 文案里取结构化验收条件：只认 `verdict=accepted/rejected/blocked`。

    自由文本（如“实现完成待自验”）是给人看的说明，不参与机器校验；一旦写了 verdict=，
    就必须与模型 finish 的 verdict 字段一致，正文里的“通过”不算。
    """
    text = str(cond or "").strip()
    for token in text.replace("，", " ").replace(",", " ").split():
        if token.startswith("verdict="):
            want = token.split("=", 1)[1].strip().lower()
            if want in ("accepted", "rejected", "blocked"):
                return want
    return ""


def _path_excluded(path, patterns):
    """路径是否落在调用方显式给的通配里：与交付件 checks 同一套纯通配，不借标准库。"""
    name = str(path or "").replace("\\", "/")
    return any(_glob(name, str(x).replace("\\", "/"))
               for x in (patterns or []) if str(x))


# 必交项证据类型的单一来源：状态机判定与契约审计都从这里取，别在两处各写一份。
# 语义：tool=本阶段真实调用过的工具；artifact=真实落盘的交付件；command=真实执行过的命令行。
EVIDENCE_KINDS = ("tool", "artifact", "command")
# command 证据只能对应这三种“系统可校验的动作”，命令字符串无法冒充其它动作。
COMMAND_EVIDENCE_KINDS = ("branch", "write", "commit")

def git_status_entries(p):
    """把 ``git status --porcelain=v1 -z`` 的输出拆成状态项，每项形如 ``XY 路径``。

    NUL 分隔，含空格的路径不会被拆坏；改名/复制项是“新路径 NUL 旧路径”两段，只留新路径。
    """
    fields = str((p or {}).get("text") or "").split("\x00")
    out = []
    i = 0
    while i < len(fields):
        item = fields[i]
        i += 1
        if len(item) < 4:
            continue
        if "R" in item[:2] or "C" in item[:2]:
            i += 1
        out.append("%s %s" % (item[:2], item[3:].replace("\\", "/")))
    return {"entries": out}


def git_hash_paths(p):
    """从状态项里挑出要算内容指纹的路径：没被删除、没在冲突里、不是目录项的变更。

    只看状态项不够：进入阶段前就已经是“已修改”的文件（特性分支上实现完未提交是常态）
    在只读阶段再被改，状态项不会变。内容指纹不变的时候才算没动。
    """
    out = []
    for item in (p or {}).get("entries") or []:
        item = str(item)
        if len(item) < 4 or item[0] in "DU!" or item[1] in "DU" or item.endswith("/"):
            continue
        out.append(item[3:])
    return {"paths": out}


def git_fingerprints(p):
    """把 ``git hash-object --stdin-paths`` 的输出对回输入路径：路径 → 内容指纹。

    行数与路径数对不上、或不是 40/64 位十六进制，整表作废（fingerprints 回 None）：
    错位的指纹不能当证据，回空表会被当成“内容都没变”，更不能用。没有要算的路径才是空表。
    """
    paths = [str(x) for x in (p.get("paths") or [])]
    lines = [x.strip().lower() for x in str(p.get("text") or "").split("\n") if x.strip()]
    hexdigits = set("0123456789abcdef")
    if len(paths) != len(lines) or any(
            len(x) not in (40, 64) or set(x) - hexdigits for x in lines):
        return {"fingerprints": None}
    return {"fingerprints": dict(zip(paths, lines))}


def workspace_changes(p):
    """只读阶段的工作区变更：状态项相对阶段快照的差集，加上内容指纹变了的文件。

    “源码是否被改”只认真实仓库工作区的变化，不看文件后缀：后缀表认不出 C#/Kotlin/Swift，
    也说不清一个项目里什么算代码。快照由调用方在进入阶段时留（状态项 + 指纹）。
    本阶段新增或状态变过的状态项、指纹与快照不同的文件，都算改动；基线里的状态项
    消失（被还原/提交）不算。exclude 是调用方显式传的路径通配，纯函数不内置任何路径。
    """
    exclude = [str(x) for x in (p.get("exclude") or []) if str(x)]
    base = set(str(x) for x in (p.get("baseline") or []) if str(x))
    base_fp = p.get("base_fp") or {}
    changed = set()
    for item in (p.get("current") or []):
        item = str(item)
        if not item or item in base:
            continue
        if not _path_excluded(item[3:], exclude):
            changed.add(item[3:])
    for path, sha in (p.get("cur_fp") or {}).items():
        if str(path) not in changed and base_fp.get(path) != sha:
            if not _path_excluded(path, exclude):
                changed.add(str(path))
    return {"changes": sorted(changed)}


def _stage_slice(items, stage):
    """只取属于当前阶段的证据：上一阶段的写盘/命令不能算到下一阶段头上。"""
    out = []
    for item in items or []:
        if not isinstance(item, dict):
            continue
        at = str(item.get("stage") or "")
        if not at or at == str(stage or ""):
            out.append(item)
    return out


def _hard_forbidden(rules, called, artifacts, commands, role, roles,
                    changes=None, data_exclude=None,
                    branch=None, main_branches=None, ticket=""):
    """系统硬红线：只认真实动作、写盘与工单角色终态，不接受模型自报 violations。

    changes 是调用方按 git 状态差集算出的“本阶段工作区变更”；data_exclude 是调用方
    显式传的运行数据路径通配；branch / main_branches / ticket 是仓库当前分支与主干名单。
    全部由调用方给，纯函数不读配置、不猜默认路径。
    """
    hits = []
    arts = [a for a in (artifacts or []) if isinstance(a, dict)]
    for rule in rules or []:
        if not isinstance(rule, dict):
            continue
        kind = str(rule.get("kind") or "")
        text = str(rule.get("text") or "")
        if kind == "no_code_write":
            # 只看真实仓库工作区在本阶段的变化。工单交付件是岗位文档，不是源码：
            # 以前按交付件路径的后缀推断“写了代码”，docs 里的 .py 快照会被误拦，
            # 而 C#、Kotlin、Swift 的真实改动反而认不出来。
            changed = [str(x).strip() for x in (changes or []) if str(x).strip()]
            if changed:
                hits.append(text or "workspace changed in read-only stage: %s" % changed[0])
        elif kind == "no_shell_write":
            bad = [c.get("argv") or [] for c in commands
                   if _is_write_cmd(c.get("argv") or [], data_exclude)]
            if bad:
                hits.append(text or "code/test file rewritten via shell")
        elif kind == "artifact_min":
            floor = int(rule.get("min_bytes") or 40)
            if not _artifact_ok(arts, floor):
                hits.append(text or "artifact below min bytes")
        elif kind == "tool_forbid":
            bad = [str(x) for x in (rule.get("tools") or []) if str(x) in called]
            if bad:
                hits.append(text or "forbidden tool called: %s" % bad[0])
        elif kind == "git_guard":
            # 没有工作分支就直接 commit/push，视为在主干预；强推单独命中。
            # 分支优先看仓库真实状态，命令证据退为补充（跨阶段建的分支也能被认出来）。
            # 命令只认成功回执：失败的 checkout -b 不算建过分支，失败的 commit
            # 也没有落提交；强推/CI 绕过仍按意图判（试过就算违规）。
            ok_cmds = [c for c in commands if (c or {}).get("ok") is True]
            made_branch = _work_branchp(branch, main_branches, ticket) \
                or any(_is_branch_cmd(c.get("argv") or []) for c in ok_cmds)
            raw = [c for c in ok_cmds if _is_git_write(c.get("argv") or [])]
            if raw and not made_branch:
                hits.append(text or "commit/push without feature branch")
            if any(_is_force_push(c.get("argv") or []) for c in commands):
                hits.append(text or "force push used")
            if any(_is_ci_bypass(c.get("argv") or []) for c in commands):
                hits.append(text or "CI gate bypassed")
        elif kind == "ci_guard":
            if any(_is_ci_bypass(c.get("argv") or []) for c in commands):
                hits.append(text or "CI gate bypassed")
        elif kind == "review_guard":
            others = [r for r in (roles or []) if isinstance(r, dict)
                      and str(r.get("role") or "") not in ("", "developer", str(role or ""))]
            # 内环没有工单角色表时只放行到外层再裁决；有角色表就必须有别的 completed 角色。
            if role == "developer" and roles and not any(
                    str(r.get("role_state") or r.get("status") or "") == "completed" for r in others):
                hits.append(text or "merge without peer review")
        elif kind == "install_guard":
            for c in commands:
                argv = [str(x) for x in (c.get("argv") or [])]
                if argv and argv[0] == "sudo":
                    hits.append(text or "privileged install used")
                    break
                if len(argv) >= 3 and argv[0] in ("pip", "pip3") and argv[1] == "install":
                    pkgs = [x for x in argv[2:] if not x.startswith("-")]
                    if any("==" not in x for x in pkgs):
                        hits.append(text or "unpinned dependency install")
                        break
    return hits


def _git_sub(argv):
    """剥掉 git 全局选项后取子命令：``git -C /workspace checkout -b`` 也是拉分支。
    只认在子命令前出现的全局选项，避免把子命令自己的 -c/-C 误当全局。"""
    argv = [str(x) for x in (argv or [])]
    if not argv or argv[0] != "git":
        return "", []
    rest = argv[1:]
    while rest:
        head = rest[0]
        if head in ("-C", "--git-dir", "--work-tree", "-c"):
            rest = rest[2:]
            continue
        if head.startswith(("--git-dir=", "--work-tree=")):
            rest = rest[1:]
            continue
        break
    if not rest:
        return "", []
    return rest[0], rest[1:]


def _is_branch_cmd(argv):
    # 只认真正切换工作分支的命令；`git branch foo` 只创建引用，不改变当前分支。
    sub, args = _git_sub(argv)
    return (sub == "checkout" and "-b" in args) or (sub == "switch" and "-c" in args)


def _is_git_write(argv):
    sub, _args = _git_sub(argv)
    return sub in ("commit", "push", "merge")


def _is_force_push(argv):
    sub, args = _git_sub(argv)
    return sub == "push" and any(
        x in ("--force", "-f", "--force-with-lease") for x in args)


def _is_write_cmd(argv, data_exclude=None):
    """代码/测试写动作的粗粒度白名单反向判定：只拦明确的写/删/替换命令。"""
    if not argv:
        return False
    cmd = argv[0]
    if cmd in ("rm", "mv", "cp", "tee", "touch", "truncate"):
        return True
    if cmd == "sed" and any(x.startswith("-i") or x == "--in-place" for x in argv[1:]):
        return True
    if cmd in ("python", "python3") and "-c" in argv:
        # -c 是执行一段代码，不是天然写盘：只认明确的写/删/改文件调用，
        # 否则模型用 python -c 做只读探针会被误判成改代码，卡死阶段迁移。
        code = " ".join(str(x) for x in argv[argv.index("-c") + 1:])
        return _python_code_writes(code, data_exclude)
    return False


def _python_code_writes(code, data_exclude=None):
    """粗判一段 Python 代码是否在禁写阶段改文件；只读 open 不算写。

    不看文件后缀：写调用的目标只要落在运行数据目录（调用方显式给）之外就算写，
    目标解析不到时保守判写。门禁管的是仓库被改，不是命令执行时产生的任何磁盘副作用。
    """
    text = str(code or "")
    targets = _open_write_targets(text)
    if targets:
        return any(not path or not _path_excluded(path, data_exclude)
                   for path in targets)
    write_calls = (".write(", ".write_text(", ".write_bytes(", "os.remove(",
                   "os.unlink(", "os.rename(", "os.rmdir(", "shutil.copy(",
                   "shutil.move(", "shutil.rmtree(")
    return any(x in text for x in write_calls)


def _open_write_targets(text):
    """取所有 open 调用（写模式）的目标表达式解析值；解析不到给空串。"""
    out = []
    i = 0
    while True:
        i = text.find("open" + "(", i)
        if i < 0:
            return out
        j = text.find(")", i)
        if j < 0:
            return out
        inner = text[i + 5:j]
        parts = inner.split(",")
        if len(parts) >= 2:
            mode = parts[1].strip().strip("'\"")
            if mode[:1] in ("w", "a", "x"):
                expr = parts[0].strip()
                path = ""
                if expr[:1] in ("'", '\"'):
                    path = expr.strip("'\"")
                elif expr.isidentifier():
                    for quote in ("'", '\"'):
                        key = expr + "=" + quote
                        k = text.find(key)
                        if k >= 0:
                            v = text[k + len(key):]
                            q = v.find(quote)
                            if q >= 0:
                                path = v[:q]
                                break
                out.append(path)
        i = j + 1

def _is_command_evidence(argv, kind):
    """把“分支/写盘/提交”从泛化 shell 证据里拆出来，避免只读命令冒充阶段动作。

    表驱动：支持的种类就是 COMMAND_EVIDENCE_KINDS，契约审计直接读这张表，不会与实现漂移。
    """
    hand = {
        "branch": lambda a: _is_branch_cmd(a),
        "write": lambda a: _is_write_cmd(a),
        "commit": lambda a: len(a) >= 2 and a[0] == "git" and a[1] == "commit",
    }
    fn = hand.get(str(kind or ""))
    return bool(fn and fn([str(x) for x in (argv or [])]))


def _ticket_in_name(name, ticket):
    """工单号必须整段命中分支名：T-1 不能借 T-10 的前缀冒充证据。

    纯字符比较（本模块不引标准库）：命中位置的前一个字符不能是字母数字，
    后一个字符不能是数字；``feat/T-1-x``、``T-1`` 命中，``T-10``、``xT-1`` 不命中。
    """
    low = str(name or "").lower()
    tk = str(ticket or "").strip().lower()
    if not tk:
        return True
    start = low.find(tk)
    while start >= 0:
        end = start + len(tk)
        before = low[start - 1] if start else ""
        after = low[end] if end < len(low) else ""
        if not before.isalnum() and not after.isdigit():
            return True
        start = low.find(tk, start + 1)
    return False


def _work_branchp(branch, mains=None, ticket=""):
    """当前工作分支能否作为“已在特性分支上”的客观证据。

    证据是仓库的真实状态，不是本会话敲过的命令：分支早已存在（续跑、多棒、人工预建）时
    也成立，不再逼岗位重敲 ``checkout -b``。仍守住的：不能在主干上、不能游离头、
    给了工单号时分支名必须含工单号（对应“分支名含工单号或特性名”）。
    """
    name = str(branch or "").strip()
    if not name or name == "HEAD" or " " in name:
        return False
    known = [str(x) for x in (mains or []) if str(x)]
    if not known:
        return False   # 不知道主干是哪条，就不能断言“不在主干上”：信息不足不认证据
    if name in known:
        return False
    if not _ticket_in_name(name, ticket):
        return False
    return True


def git_branch(p):
    """解析 ``git rev-parse --abbrev-ref HEAD``：当前工作分支名，游离头时 branch 为空。"""
    line = (str(p.get("text") or "").split("\n") or [""])[0].strip()
    if not line or " " in line:
        return {"branch": "", "detached": False}   # 空输出/报错文本：没有分支，也不是游离头
    if line == "HEAD":
        return {"branch": "", "detached": True}
    return {"branch": line, "detached": False}


def _is_ci_bypass(argv):
    sub, args = _git_sub(argv)
    return any(x in ("--no-verify", "--skip-ci", "CI=false") for x in argv) or (
        sub == "push" and "--no-verify" in args)


# 命令证据类型的补法提示：只翻译本文件 _is_command_evidence 已识别的 kind，
# 不新增业务策略。缺项反馈要让模型知道“补什么动作”，而不是只看到一个 gid。
_CMD_NEED_HINT = {
    "branch": "真实执行 git checkout -b / git switch -c 拉含工单号的特性分支",
    "write": "真实执行 sed -i / patch 等落码命令改文件",
    "commit": "真实执行 git commit 提交",
}


def _need_item(gid, text, ev, tpl):
    """缺项明细：id + 需求原文 + 证据补法。补法只翻译已声明的 evidence 规格。

    纯函数不带默认数据：text 与 evidence 都来自阶段数据（seed），
    这里只把规格渲染成可执行的“缺哪条、补什么、要什么证据”；
    文案模板走 tpl（messages.yaml 注入），代码只留英文兜底。
    """
    ev = ev if isinstance(ev, dict) else {}
    tpl = tpl if isinstance(tpl, dict) else {}
    parts = []
    tool = str(ev.get("tool") or "")
    if tool:
        parts.append((tpl.get("need_tool")
                      or "tool:{tool} (called for real: {tool})").format(tool=tool))
    cmd = str(ev.get("command") or "")
    if cmd:
        hint = _CMD_NEED_HINT.get(cmd) or (
            tpl.get("need_cmd_default")
            or "run a {cmd}-type command successfully").format(cmd=cmd)
        parts.append("command:%s（%s）" % (cmd, hint))
    if ev.get("artifact"):
        spec = "artifact"
        if int(ev.get("min_bytes") or 0):
            spec += "(min_bytes=%d)" % int(ev.get("min_bytes") or 0)
        if ev.get("min_count"):
            spec += "(min_count=%s)" % ev.get("min_count")
        parts.append((tpl.get("need_artifact")
                      or "{spec} (artifact_write receipt ok)").format(spec=spec))
    if not parts:
        parts.append((tpl.get("need_check")
                      or "check this checklist item (stage_transition checklist {gid})"
                      ).format(gid=gid))
    return {"id": gid, "text": text, "need": "；".join(parts)}


def stage_transitionp(p):
    """校验自报状态与转移边；源状态交付件条件达标才放行。

    ok               合法（原地停留、开局进初始、边可达且条件达标）；
    unset            本轮未上报状态，直通保留活跃态；
    unknown_stage    自报状态不在契约内；
    illegal_start   开局未进初始状态；
    illegal_edge     相对活跃态的跳转不在 next 表内；
    already_at_stage 非终态原地“迁移”被拒，避免模型把空操作当成推进；
    condition_unmet  源状态交付件条件未达标，保留活跃态。

    nxt 可为单状态或多目标列表：一次分叉并行进入多条分支，活跃集合并入全部目标；
    终态源在转移后从活跃集合摘除，非终态源保留。
    """
    contract = p.get("contract") or {}
    by = contract.get("by_id") or {}
    tpl = p.get("tpl") or {}
    nxt_raw = p.get("nxt")
    if isinstance(nxt_raw, list):
        targets = [str(x).strip() for x in nxt_raw if str(x).strip()]
    else:
        targets = [str(nxt_raw or "").strip()] if str(nxt_raw or "").strip() else []
    active_raw = p.get("active")
    prev = []
    if isinstance(active_raw, list):
        prev = [str(x).strip() for x in active_raw if str(x).strip()]
    prev_raw = p.get("prev")
    if isinstance(prev_raw, list):
        prev = [str(x).strip() for x in prev_raw if str(x).strip()]
    elif str(prev_raw or "").strip():
        prev = [str(prev_raw).strip()]
    # 当前态以单值 prev 为准；活跃集是并发分支并集，其首项不能顶替当前态。
    cur = prev_raw if isinstance(prev_raw, str) and prev_raw.strip() else (prev[0] if prev else "")
    terminals = set(str(x) for x in (contract.get("terminals") or []))
    # 终态只能有一个真源：契约里 by_id.*.terminal 是渲染与流程定义直接读的字段，
    # 不能因为它没同步抄进 terminals 列表就把终态当非终态，导致原地收口被误拒。
    terminals |= {str(k) for k, v in by.items()
                  if isinstance(v, dict) and v.get("terminal")}
    if not targets:
        # 终态不是“再迁移一次才完成”：本轮没有申报新目标时，按当前终态做一次
        # 原地门禁核验。交付件齐了就直接判完成，缺证据仍原地拒绝，不能靠模型再喊一次迁移。
        if p.get("stay_terminal") and cur in terminals:
            targets = [cur]
        elif p.get("require_stage"):
            # 岗位会话要求每轮显式上报 stage；缺报就是空转，不能悄悄保留旧态。
            return {"ok": False, "code": "stage_unset", "stage": cur, "active": prev}
        else:
            return {"ok": True, "code": "unset", "stage": cur, "active": prev}
    for t in targets:
        if t not in by:
            return {"ok": False, "code": "unknown_stage",
                    "stage": cur, "active": prev}
    if not prev:
        if targets == [contract.get("initial")]:
            return {"ok": True, "code": "ok", "stage": targets[0], "active": list(targets)}
        return {"ok": False, "code": "illegal_start", "stage": "", "active": []}
    # 边可达：目标须由活跃源经 next 表可达；一轮可多跳，但路径必须存在。
    paths = {}
    for t in targets:
        if t in prev:
            continue
        cand = [_stage_path(by, x, t) for x in prev]
        cand = [path for path in cand if path]
        if not cand:
            return {"ok": False, "code": "illegal_edge",
                    "stage": cur, "active": prev}
        paths[t] = min(cand, key=len)
    # 自检清单：要离开的源状态，must 项必须全部交齐；只允许原地停留时免检。
    verdict = str(p.get("verdict") or "").strip().lower()
    checked = set(str(x) for x in (p.get("checked") or []) if str(x))
    violations = [str(x) for x in (p.get("violations") or []) if str(x)]
    if violations:
        return {"ok": False, "code": "forbidden_hit", "stage": cur, "active": prev,
                "violations": violations}
    # 非终态原地“迁移”是空操作：返回 ok 会让模型误以为阶段已推进，随后
    # 反复对当前态调 stage_transition，既不做事也不换阶段，最终被熔断。
    # 阶段推进只能落到新目标；终态允许原地核验，因为终态不是“再迁移一次
    # 才完成”，而是按当前交付件复核是否收口。
    stay_gate = any(
        bool(((by.get(x) or {}).get("gate") or {}).get("stay_gate"))
        for x in prev)
    if all(t in prev for t in targets) and cur not in terminals and not stay_gate:
        # 明确告诉模型“你已经在 X，下一步只能是 Y”：只回 already_at_stage
        # 时模型会以为刚才那次调用就是推进，接着正文结束并触发熔断。
        nxt = [str(x) for x in ((by.get(cur) or {}).get("next") or [])]
        return {"ok": False, "code": "already_at_stage",
                "stage": cur, "active": prev, "next": nxt}
    missing = []
    missing_detail = []
    leaving = [x for x in prev if not all(t == x for t in targets)]
    # 多跳路径上的中间态也要交齐门禁：跨步不能成为绕过中间态交付条件的后门。
    via = []
    for path in paths.values():
        via.extend(path[:-1])
    todo_items = p.get("todos") or []
    todo_n = len(todo_items) if isinstance(todo_items, list) else 0
    called = set(str(x) for x in (p.get("called_tools") or []) if str(x))
    called |= set(str(x) for x in (p.get("recorded_actions") or []) if str(x))
    artifacts = list(p.get("artifacts") or [])
    for a in (p.get("recorded_artifacts") or []):
        if isinstance(a, dict) and a.get("path") and a not in artifacts:
            artifacts.append(a)
        elif isinstance(a, str) and a not in artifacts:
            artifacts.append(a)
    commands = p.get("commands") or []
    # 只读阶段是否改了源码：调用方按 git 状态差集算好显式传入，取不到证据时带 unchecked。
    # 这里不补默认路径、不猜工作区：纯函数没有环境可查。
    raw_changes = p.get("changes")
    changes = [str(x) for x in raw_changes if str(x)] if isinstance(raw_changes, list) else []
    unchecked = (["no_code_write:%s" % str(p.get("changes_unchecked"))]
                  if p.get("changes_unchecked") else [])
    data_exclude = [str(x) for x in (p.get("data_exclude") or []) if str(x)]
    # 分支证据：仓库当前分支 + 主干名单 + 工单号，都由调用方显式给。
    branch = str(p.get("branch") or "")
    main_branches = [str(x) for x in (p.get("main_branches") or []) if str(x)]
    ticket = str(p.get("ticket") or "")
    role = str(p.get("role") or "")
    roles = p.get("roles") or []
    if isinstance(roles, dict):
        roles = list(roles.values())
    def evidence_ok(it):
        """With declared evidence, accept only real tool actions or write receipts."""
        ev = (it or {}).get("evidence") or {}
        if not isinstance(ev, dict) or not ev:
            return None
        tool = str(ev.get("tool") or "")
        if tool and tool not in called:
            # 工单层只读的两条入口等价：ticket_read_doc 与 artifact_read 都是
            # 对同一份交付件的只读回执。不能因为模型叫了另一个名字就判未交，
            # 否则状态机会逼模型为了工具名空转重跑。
            read_aliases = {"ticket_read_doc": "artifact_read",
                            "artifact_read": "ticket_read_doc"}
            if not (tool in read_aliases and read_aliases[tool] in called):
                return False
        if ev.get("artifact") and not _artifact_ok(
                artifacts, int(ev.get("min_bytes") or 0), ev.get("min_count")):
            return False
        cmd_kind = str(ev.get("command") or "")
        if cmd_kind:
            # 命令证据与处理器同口径：只有 ok is True 的真实执行才算数，
            # 失败/缺 ok 的命令（如被拒的 checkout -b）不能冒充分支或提交证据。
            seen = any(_is_command_evidence(c.get("argv") or [], cmd_kind)
                       for c in (commands or []) if (c or {}).get("ok") is True)
            # 分支证据有第二来源：仓库当前就在本工单的工作分支上（分支已存在时不会再敲建分支）。
            if not seen and not (cmd_kind == "branch" and _work_branchp(
                    p.get("branch"), p.get("main_branches"), p.get("ticket"))):
                return False
        return True
    def collect(x):
        rec = by.get(x) or {}
        gate = rec.get("gate") or {}
        for it in (gate.get("must") or []):
            gid = str((it or {}).get("id") or "")
            ev = evidence_ok(it)
            # evidence 为 None 表示该条仍是清单项；True 表示系统已拿到客观证据。
            if ev is False or (ev is None and gid and gid not in checked):
                if gid and gid not in missing:
                    missing.append(gid)
                    missing_detail.append(_need_item(
                        gid, str((it or {}).get("text") or ""),
                        (it or {}).get("evidence") or {}, tpl))
        # 清单不是提示词：阶段数据声明 todo_min 后，没有足够条目就原地拒绝迁移。
        need = int(gate.get("todo_min") or 0)
        if need and todo_n < need and "todo>=%d" % need not in missing:
            missing.append("todo>=%d" % need)
            missing_detail.append({"id": "todo>=%d" % need,
                                   "text": tpl.get("need_todo") or "todo checklist short",
                                   "need": "todo>=%d" % need})
        # 动作门禁：阶段数据声明 required_tools 后，必须在本阶段真实调用过对应工具。
        for tool in (gate.get("required_tools") or []):
            tid = "tool:%s" % str(tool)
            if str(tool) not in called and tid not in missing:
                missing.append(tid)
                missing_detail.append({"id": tid,
                                       "text": tpl.get("need_required_tool")
                                       or "this stage requires real use of the tool",
                                       "need": (tpl.get("need_tool")
                                                or "tool:{tool} (called for real: {tool})"
                                                ).format(tool=str(tool))})
    for x in leaving + [v for v in via if v not in leaving]:
        collect(x)
    # 进入终态时终态自己的 gate 也要交齐：不能只过源态门禁就宣布“完成”。
    # 这是终态裁决，不是提示词：调用方显式打开 check_target_terminal 才生效，
    # 兼容旧调用与纯函数单测。
    if p.get("check_target_terminal"):
        for t in targets:
            rec = by.get(t) or {}
            if t not in prev and rec.get("terminal") and rec.get("check_on_enter"):
                collect(t)
    # 原地停留默认免检；终态或需要在本阶段收口的节点可声明 stay_gate 强制核验。
    for x in [t for t in targets if t in prev]:
        rec = by.get(x) or {}
        # 原地停留默认免检；终态不同：只要它声明了进场核验，就必须按当前证据核验，
        # 否则模型纯正文结束时可以在没有交付件的情况下把终态算作完成。
        if (rec.get("gate") or {}).get("stay_gate") or (
                rec.get("terminal") and rec.get("check_on_enter")):
            collect(x)
    # 迁移边声明的结构化验收条件：req.accept→knowledge 必须 accepted，→execute 必须 rejected；
    # 正文写“验收通过/打回”不构成结论，缺 verdict 就原地拒绝。
    for t in targets:
        if t in prev:
            continue
        src = next((x for x in prev if t in ((by.get(x) or {}).get("next") or [])), "")
        want = _edge_verdict(((by.get(src) or {}).get("when") or {}).get(t))
        if want and verdict != want:
            return {"ok": False, "code": "verdict_unmet", "stage": cur, "active": prev,
                    "missing": ["verdict=%s" % want],
                    "missing_detail": [{"id": "verdict=%s" % want,
                                        "text": (tpl.get("need_verdict")
                                                 or "edge requires verdict {want}"
                                                 ).format(want=want),
                                        "need": (tpl.get("need_verdict_need")
                                                 or "verdict={want} (real conclusion in body, no placeholder)"
                                                 ).format(want=want)}]}
    if missing:
        return {"ok": False, "code": "checklist_unmet", "stage": cur, "active": prev,
                "missing": missing, "missing_detail": missing_detail}

    hard_hits = []
    for x in leaving + [v for v in via if v not in leaving]:
        hard_hits.extend(_hard_forbidden(((by.get(x) or {}).get("gate") or {}).get("hard") or [],
                                         called, _stage_slice(artifacts, x),
                                         _stage_slice(commands, x), role, roles,
                                         changes=changes if x == cur else [],
                                         data_exclude=data_exclude,
                                         branch=branch, main_branches=main_branches,
                                         ticket=ticket))
    # 终态硬红线不依赖 checklist 开关：不进终态也要拦，进了终态更要拦。
    for t in targets:
        rec = by.get(t) or {}
        if rec.get("terminal") and rec.get("check_on_enter"):
            # 终态交付件是在进入终态前写的（通常还挂在 verify），不能按 target
            # 阶段过滤掉，否则“报告已落盘”会被终态门禁误判成空交付。
            hard_hits.extend(_hard_forbidden((rec.get("gate") or {}).get("hard") or [],
                                             called, artifacts,
                                             _stage_slice(commands, t), role, roles,
                                             branch=branch, main_branches=main_branches,
                                             ticket=ticket))
    if hard_hits:
        return {"ok": False, "code": "forbidden_hit", "stage": cur, "active": prev,
                "violations": hard_hits, "unchecked": unchecked}

    # 源状态交付件条件：有源将离开其 checks 须落盘达标；原地停留不强制。
    # react 内环只看图与清单，交付件由收尾钩子带盘上文件复核，避免拿空文件列表误拒。
    if p.get("conditions") is not False:
        files, contents, notes = (p.get("files") or [], p.get("contents") or {},
                                  p.get("notes") or [])
        sizes = p.get("sizes") or {}
        artifacts = p.get("artifacts") or []
        checked_states = [x for x in prev if any(t != x for t in targets)]
        for path in paths.values():
            checked_states.extend(path[:-1])
        if p.get("check_target_terminal"):
            for t in targets:
                rec = by.get(t) or {}
                if t not in prev and rec.get("terminal") and rec.get("check_on_enter"):
                    checked_states.append(t)
        for x in checked_states:
            rec = by.get(x) or {}
            failed = _check_missing(rec.get("checks") or [], files, contents, tpl, notes, sizes, artifacts)
            if failed:
                # 结构性反馈：只报哪条交付件规则未达标（路径/大小/匹配方式），
                # 不解读内容。模型据此知道该补哪个文件，而不是无信息地原地重试。
                def _mtext(m):
                    if m.get("kind") == "glob":
                        pats = "、".join(m.get("paths") or ([m["path"]] if m.get("path") else []))
                        return (tpl.get("cond_missing_glob") or "missing artifact ({match}): {paths}, at least {minb} bytes").format(
                            match=m.get("match") or "all", paths=pats,
                            minb=int(m.get("min_bytes") or 0))
                    if m.get("kind") == "artifact":
                        return (tpl.get("cond_missing_artifact") or "missing written artifact(s): at least {minb} bytes x{count}").format(
                            minb=int(m.get("min_bytes") or 0),
                            count=int(m.get("min_count") or 1))
                    if m.get("kind") == "contains":
                        return (tpl.get("cond_missing_contains") or "artifact missing required text: {text}").format(
                            text=m.get("text") or "")
                    return (tpl.get("cond_missing_kind") or "missing artifact condition: {kind}").format(
                        kind=m.get("kind") or "")
                return {"ok": False, "code": "condition_unmet",
                        "stage": cur, "active": prev,
                        "missing": [dict(item, stage=x, text=_mtext(item))
                                    for item in failed]}
    # 活跃集合：离开的当前态要摘掉，并行分支上的兄弟态保留；目标态并入。
    kept = [x for x in prev if x != cur and not (by.get(x) or {}).get("terminal")]
    for t in targets:
        if t not in kept:
            kept.append(t)
    return {"ok": True, "code": "ok", "stage": targets[0], "active": kept,
            "unchecked": unchecked}


def stage_forbiddenp(p):
    """动作执行点的硬红线预检：把当前阶段的 hard 规则对着“即将执行的动作”先判一次。

    硬红线不能只在阶段迁移时检查：模型可以停在 understand 用 shell 改完代码，
    等收尾迁移时才被 forbidden_hit 拒绝，此时证据已污染当前阶段，既回不去也出不去。
    执行前拒绝并回 next，模型只能先迁移到有写权限的阶段，再落动作。

    no_code_write 不在动作点判：它只认真实仓库工作区的变化（git 状态差集），那是迁移
    时由调用方带进来的证据；工单交付件是岗位文档，写交付件本身永远不算改代码。
    shell 写动作由 no_shell_write 在这里当场拦。
    """
    contract = p.get("contract") or {}
    by = contract.get("by_id") or {}
    stage = str(p.get("stage") or "")
    rec = by.get(stage) or {}
    hard = (rec.get("gate") or {}).get("hard") or []
    tool = str(p.get("tool") or "")
    all_commands = list(p.get("commands") or [])
    commands = list(_stage_slice(all_commands, stage))
    artifacts = list(_stage_slice(p.get("artifacts") or [], stage))
    if tool == "shell":
        commands.append({"argv": list(p.get("argv") or []), "stage": stage,
                         "ok": True})
        all_commands.append({"argv": list(p.get("argv") or []), "stage": stage,
                             "ok": True})
    if tool == "artifact_write":
        path = str(p.get("path") or "")
        artifacts.append({"path": path, "size": int(p.get("size") or 0),
                          "stage": stage})
    hits = []
    # 执行点只判“这个动作本身违不违规”。artifact_min 是阶段收口的存量条件，
    # 不是单条 shell/写盘动作的红线：把它带进来会把 deliver 阶段的只读 git status
    # 也判成“终态没有交付件”，整个终端阶段被锁死。
    action_kinds = {"no_shell_write", "tool_forbid",
                    "git_guard", "ci_guard", "install_guard", "review_guard"}
    # git_guard 看整条执行链（分支可能建在上一阶段）；no_shell_write 只看当前阶段，
    # 否则 verify 会被 implement 的历史写动作误伤。
    for rule in hard:
        kind = str((rule or {}).get("kind") or "")
        if kind not in action_kinds:
            continue
        if kind == "no_shell_write" and tool != "shell":
            continue
        if kind in ("git_guard", "ci_guard", "install_guard") and tool != "shell":
            continue
        cmds = all_commands if kind == "git_guard" else commands
        hits.extend(_hard_forbidden([rule], [tool], artifacts, cmds,
                                    str(p.get("role") or ""), p.get("roles") or [],
                                    data_exclude=[str(x) for x in (p.get("data_exclude") or []) if str(x)],
                                    branch=p.get("branch"),
                                    main_branches=p.get("main_branches"),
                                    ticket=str(p.get("ticket") or "")))
    return {"ok": not hits, "hits": hits, "stage": stage,
            "next": [str(x) for x in (rec.get("next") or [])]}


# 所有岗位、所有阶段都可用的安全工具：只读检索、读交付件、写交付件、读知识、写工单备注、待办。
# 不再让“这个阶段没给 shell/artifact_write”变成死路；有副作用的派单/结单/shell 仍按阶段裁剪。
_ALWAYS_TOOLS = {"repo_read", "artifact_read", "artifact_write", "knowledge_read",
                 "knowledge_search", "ticket_read_doc", "ticket_note", "todo"}


def stage_toolsp(p):
    """按活跃状态裁剪工具清单：安全工具全局放行，专用工具按活跃状态取并集。

    包装态（只有 ref/子流程、自己没有 tools）不能回退全集，否则 ticket_close 这类
    终态工具在最外层就可见；改为取它 next 首步的工具，只够推进到子流程入口。
    """
    contract = p.get("contract") or {}
    by = contract.get("by_id") or {}
    active = _active_list(p)
    if not active and contract.get("initial"):
        active = [str(contract["initial"])]
    items = p.get("items") or []
    allow, has_allow = set(), False
    for path in active:
        tools = (by.get(path) or {}).get("tools")
        if tools:
            has_allow = True
            allow.update(tools)
    if not has_allow:
        # 包装态：沿 next 找第一个真正带 tools 的状态（限步防环）
        allow = _next_tools(by, active)
        has_allow = bool(allow)
    if not has_allow:
        return {"items": list(items)}
    allow.update(_ALWAYS_TOOLS)
    kept = []
    for t in items:
        name = t.get("name") if isinstance(t, dict) else t
        if name in allow:
            kept.append(t)
    return {"items": kept}


def _next_tools(by, active, hops=3):
    """从包装态沿 next 找首个带 tools 的状态，返回其工具集；找不到给空。"""
    seen, frontier = set(active), list(active)
    for _ in range(hops):
        nxt = []
        for path in frontier:
            for n in (by.get(path) or {}).get("next") or []:
                if n in seen:
                    continue
                seen.add(n)
                tools = (by.get(n) or {}).get("tools")
                if tools:
                    return set(tools)
                nxt.append(n)
        frontier = nxt
        if not frontier:
            break
    return set()


def stage_blockp(p):
    """把活跃状态契约拼成注入 system 的文本段；标题与措辞来自模板，状态内容来自数据。"""
    tpl = p.get("tpl") or {}
    contract = p.get("contract") or {}
    by = contract.get("by_id") or {}
    if not by:
        return {"system": ""}
    active = _active_list(p) or [str(contract.get("initial") or "")]
    checked = p.get("checked") or []
    if isinstance(checked, dict):
        checked = checked.get("checked") or []
    checked = {str(x.get("id") if isinstance(x, dict) else x)
               for x in checked if (x.get("id") if isinstance(x, dict) else x)}
    lines = []
    head = tpl.get("heading_stage") or ""
    if head:
        lines.append(head)
    alert = p.get("alert") or p.get("stage_alert") or {}
    gate_alert = p.get("gate_alert") or {}
    if alert.get("code"):
        lines.append((tpl.get("stage_alert") or "").format(code=alert.get("code") or ""))
        for m in gate_alert.get("missing") or alert.get("missing") or []:
            text = m.get("text") if isinstance(m, dict) else str(m)
            lines.append((tpl.get("gate_alert_item") or "- {text}").format(text=text))
        for v in gate_alert.get("violations") or alert.get("violations") or []:
            text = v.get("text") if isinstance(v, dict) else str(v)
            lines.append((tpl.get("gate_violation_item") or "- {text}").format(text=text))
    for path in active:
        rec = by.get(path) or {}
        if not rec:
            continue
        cur = (tpl.get("stage_current") or "").format(cn=rec.get("cn") or path, id=path)
        if cur:
            lines.append(cur)
        desc = rec.get("desc") or ""
        if desc:
            lines.append((tpl.get("stage_desc") or "").format(desc=desc))
        nxt = rec.get("next") or []
        if nxt:
            labels = []
            for target in nxt:
                label = by.get(target, {}).get("cn")
                labels.append(f"{label} ({target})" if label and label != target else target)
            lines.append((tpl.get("stage_next") or "").format(next="、".join(labels)))
        elif rec.get("terminal"):
            lines.append(tpl.get("stage_terminal") or "")
    # 本步清单跟着 system 走：上下文压缩只留 system，清单不能只挂在流程约束消息里
    gate_lines = []
    for path in active:
        rec = by.get(path) or {}
        gate = rec.get("gate") or {}
        for it in gate.get("must") or []:
            mid = (it or {}).get("id") or ""
            done = mid and mid in checked
            gt = (tpl.get("gate_must_done") if done else tpl.get("gate_must")) or ""
            if gt:
                text = (it or {}).get("text") or ""
                ev = (it or {}).get("evidence") or {}
                hints = []
                if ev.get("tool"):
                    hints.append((tpl.get("gate_ev_tool") or "tool {tool}").format(tool=ev["tool"]))
                cmd_kind = str(ev.get("command") or "")
                if cmd_kind:
                    hints.append((tpl.get("gate_ev_" + cmd_kind) or
                                  tpl.get("gate_ev_command") or "run {kind} command").format(kind=cmd_kind))
                if ev.get("artifact"):
                    floor = int(ev.get("min_bytes") or 0)
                    count = int(ev.get("min_count") or 1)
                    hints.append((tpl.get("gate_ev_artifact") or "written artifact >= {minb} bytes{count}").format(
                        minb=floor,
                        count=((tpl.get("gate_ev_count") or ", {count} files").format(count=count)
                               if count > 1 else "")))
                if hints:
                    # 系统只做结构核对，但必须把核对载体说清楚：模型看到的是
                    # “这一条要真实调用哪个工具/落什么文件”，而不是只有一句空泛的“系统核验”。
                    text += (tpl.get("gate_must_evidence") or "") + "：" + "；".join(hints)
                gate_lines.append(gt.format(id=mid, text=text))
        for tool in gate.get("required_tools") or []:
            gt = tpl.get("gate_required_tool") or ""
            if gt:
                gate_lines.append(gt.format(tool=tool))
        for f in gate.get("forbid") or []:
            gt = tpl.get("gate_forbid") or ""
            if gt:
                gate_lines.append(gt.format(text=f))
    if gate_lines and tpl.get("heading_gate"):
        lines.append(tpl["heading_gate"])
        lines.extend(gate_lines)
        if tpl.get("gate_rule"):
            lines.append(tpl["gate_rule"])
    if tpl.get("stage_rule"):
        lines.append(tpl["stage_rule"])
    return {"system": "\n".join(lines)}


def flow_contextp(p):
    """把流程契约定形成独立结构化约束块：流程标识/状态全集/当前活跃态/可转移/验收标准。

    data 部分（flow/active/states/checks）存档供后端与前端；content 是渲染后的可读文本，
    进 LLM 上下文。纯数据成形，文案来自模板，不读盘不取时钟。
    """
    tpl = p.get("tpl") or {}
    contract = p.get("contract") or {}
    by = contract.get("by_id") or {}
    active = _active_list(p) or [str(contract.get("initial") or "")]
    flow = p.get("flow") or {}
    states = []
    for path, rec in by.items():
        states.append({"id": path, "cn": rec.get("cn") or path,
                       "desc": rec.get("desc") or "",
                       "next": rec.get("next") or [],
                       "when": rec.get("when") or {},
                       "gate": rec.get("gate") or {},
                       "terminal": bool(rec.get("terminal"))})
    checks = [dict(c, desc=_check_desc(c, tpl)) for c in (p.get("checks") or [])]
    lines = []
    head = tpl.get("heading_flow_context") or tpl.get("heading_stage") or ""
    if head:
        lines.append(head)
    flow_cn = flow.get("cn") or ""
    flow_name_tpl = tpl.get("flow_name") or ""
    if flow.get("id") and flow_name_tpl:
        lines.append(flow_name_tpl.format(cn=flow_cn, id=flow.get("id")))
    for path in active:
        rec = by.get(path) or {}
        cur = (tpl.get("stage_current") or "").format(cn=rec.get("cn") or path, id=path)
        if cur:
            lines.append(cur)
        desc = rec.get("desc") or ""
        if desc:
            lines.append((tpl.get("stage_desc") or "").format(desc=desc))
        nxt = rec.get("next") or []
        if nxt:
            nxt_cn = [by.get(x, {}).get("cn") or x for x in nxt]
            lines.append((tpl.get("stage_next") or "").format(next="、".join(nxt_cn)))
        elif rec.get("terminal"):
            lines.append(tpl.get("stage_terminal") or "")
    # ---- 状态机全貌：分支、回退与迁移条件都要进提示词，模型不能只看到"当前阶段" ----
    sm_head = tpl.get("heading_state_machine") or ""
    if sm_head and by:
        lines.append(sm_head)
    for path, rec in by.items():
        t = (tpl.get("machine_state_cur") if path in active else tpl.get("machine_state")) or ""
        if t:
            lines.append(t.format(cn=rec.get("cn") or path, id=path, desc=rec.get("desc") or ""))
        for to in (rec.get("next") or []):
            trec = by.get(to) or {}
            cond = (rec.get("when") or {}).get(to) or ""
            e = (tpl.get("machine_edge") if cond else tpl.get("machine_edge_plain")) or ""
            if e:
                lines.append(e.format(cn=trec.get("cn") or to, id=to, when=cond))
        musts = [it.get("id") for it in (rec.get("gate") or {}).get("must") or []
                 if (it or {}).get("id")]
        if musts and tpl.get("machine_gate"):
            lines.append(tpl["machine_gate"].format(musts="、".join(musts)))
    # ---- 本步清单：must 打勾项 + forbid 红线，直接随状态机下发 ----
    gate_head = tpl.get("heading_gate") or ""
    gate_lines = []
    for path in active:
        rec = by.get(path) or {}
        gate = rec.get("gate") or {}
        for it in gate.get("must") or []:
            gt = tpl.get("gate_must") or ""
            if gt:
                gate_lines.append(gt.format(id=(it or {}).get("id") or "", text=(it or {}).get("text") or ""))
        for f in gate.get("forbid") or []:
            gt = tpl.get("gate_forbid") or ""
            if gt:
                gate_lines.append(gt.format(text=f))
    all_musts = [it.get("id") for rec in by.values()
                 for it in (rec.get("gate") or {}).get("must") or [] if (it or {}).get("id")]
    if gate_lines and gate_head:
        lines.append(gate_head)
        lines.extend(gate_lines)
        if tpl.get("gate_rule"):
            lines.append(tpl.get("gate_rule"))
    # 多跳时路径上每一态都要交清单：总规模板在，就不等活跃态自己长清单。
    if all_musts and tpl.get("gate_rule") and not (gate_lines and gate_head):
        lines.append(tpl.get("gate_rule"))
    checks_head = tpl.get("heading_checks") or ""
    if checks:
        if checks_head:
            lines.append(checks_head)
        for c in checks:
            lines.append("- " + (c.get("desc") or ""))
    if tpl.get("stage_rule"):
        lines.append(tpl["stage_rule"])
    return {"kind": "flow-context",
            "flow": {"id": flow.get("id") or "", "cn": flow_cn},
            "active": active, "states": states, "checks": checks,
            "content": "\n".join(lines)}


def stage_gapsp(p):
    """把状态约束并入产物缺口：非法跳转告警成一条；无契约直通 base。

    非终态本身不是缺口：每个中间阶段收尾都追加“未到终态”，会让正常推进被当成
    连续失败、几轮就耗尽回催次数。是否该结单由 stage_transition 的边与清单裁决。
    """
    tpl = p.get("tpl") or {}
    alerts = p.get("stage_alert") or {}
    gate = p.get("gate_alert") or {}
    # 迁移被拒时，具体缺口/红线才是下一轮该补的东西；旧 conditions 的 base 可能还是
    # 上一阶段的缺项，继续拼进去会把模型引到错误的复查上。
    if gate and (gate.get("missing") or gate.get("violations")):
        out = []
        for v in gate.get("violations") or []:
            out.append({"kind": "gate", "text": v if isinstance(v, str) else _gap_text(v)})
        # 有缺项明细就渲染成“缺哪条、补什么”，别只丢裸 gid：T-20261206-0006
        # 里 role-65 拿到 "developer.branch.m1" 却不知道要跑 git checkout -b。
        detail = {str((d or {}).get("id") or ""): d
                  for d in (gate.get("missing_detail") or []) if isinstance(d, dict)}
        for m in gate.get("missing") or []:
            if isinstance(m, str) and m in detail:
                out.append({"kind": "gate", "text": _need_line(detail[m], tpl)})
            else:
                out.append({"kind": "gate", "text": m if isinstance(m, str) else _gap_text(m)})
        return {"missing": out}
    missing = list(p.get("base") or [])
    if alerts and alerts.get("code"):
        txt = (tpl.get("stage_alert") or "").format(code=alerts.get("code") or "")
        missing.append({"kind": "stage", "text": txt})
    return {"missing": missing}


def _gap_text(gap):
    """单条缺口成形为可读文本；形状来自 checkp，缺字段不报错。"""
    if not isinstance(gap, dict):
        return str(gap)
    if gap.get("path"):
        return str(gap["path"])
    if gap.get("text"):
        return str(gap["text"])
    if gap.get("reason"):
        return str(gap["reason"])
    return str(gap.get("paths") or gap)


def _need_line(d, tpl):
    """缺项明细成形为“缺哪条：需求原文（补：证据要求）。模板走 tpl。"""
    tpl = tpl if isinstance(tpl, dict) else {}
    mid = str((d or {}).get("id") or "")
    text = str((d or {}).get("text") or "")
    need = str((d or {}).get("need") or "")
    head = "：".join(x for x in (mid, text) if x) or mid
    if not need:
        return head
    return (tpl.get("need_line") or "{head} (fix: {need})").format(head=head, need=need)


def prompt_blocks(p):
    """把岗位自然语言正文与结构化红线/必做拼成系统提示词附加段。

    正文来自数据文件；这里只做结构拼装，不写任何职责正文。
    """
    tpl = p.get("tpl") or {}
    text = p.get("text") or ""
    must = p.get("must_dos") or []
    forbidden = p.get("forbidden") or []
    stage_text = p.get("stage") or ""
    parts = [text] if text else []
    discipline = tpl.get("discipline") or ""
    if discipline:
        parts.append((tpl.get("heading_discipline") or "") + "\n" + discipline
                     if tpl.get("heading_discipline") else discipline)
    if must:
        head = tpl.get("heading_must") or ""
        parts.append(head + "\n" + "\n".join("- %s" % m for m in must) if head
                     else "\n".join("- %s" % m for m in must))
    if forbidden:
        head = tpl.get("heading_forbidden") or ""
        parts.append(head + "\n" + "\n".join("- %s" % m for m in forbidden) if head
                     else "\n".join("- %s" % m for m in forbidden))
    if stage_text:
        parts.append(stage_text)
    return {"system": "\n\n".join(parts)}


def bind_tools(p):
    """岗位×流程×工具三级绑定成形：给每个岗位打上"哪些工具在本项目可用"。

    项目覆盖层只存禁用名，公共库只存岗位工具名单；绑定关系在这里显性摊开，
    视图才能一行看清"这个岗位走哪条流程、手里有哪几件工具、哪件被本项目关了"。
    """
    disabled = set(p.get("disabled") or [])
    kind = p.get("kind") or ""
    items = []
    for row in p.get("items") or []:
        rec = dict(row)
        names = [str(n) for n in (rec.get("tools") or [])]
        bound = [{"name": n, "enabled": (n not in disabled),
                  "source": "builtin"} for n in names]
        live = [b["name"] for b in bound if b["enabled"]]
        rec["bound_tools"] = bound
        rec["tools_enabled"] = live
        rec["tools_disabled"] = [b["name"] for b in bound if not b["enabled"]]
        rec["tools_sum"] = "%d/%d" % (len(live), len(names))
        rec["tools_text"] = "、".join(live) if live else ""
        states = rec.get("stages") or []
        rec["stage_text"] = " → ".join(str((s or {}).get("cn") or (s or {}).get("id") or "")
                                       for s in states if isinstance(s, dict))
        rec["kind"] = kind
        items.append(rec)
    return {"items": items}


def positionp(p):
    """单条岗位：岗位记录 + 关联流程规范合并成形。"""
    rec = p.get("rec") or {}
    prompt_text = p.get("prompt_text") or ""
    tpl = p.get("tpl") or {}
    if not rec:
        pid = p.get("id") or ""
        # 需求 how.do 显式传入的 position_missing 字符串优先；否则用消息表 dict 模板。
        explicit = p.get("tpl_input")
        if isinstance(explicit, str) and explicit:
            t = explicit
        elif isinstance(tpl, dict):
            t = tpl.get("position_missing") or ""
        else:
            t = ""
        return {"ok": False, "code": "not_found", "status": 404,
                "error": t.format(id=pid) if t else ""}
    return _position(rec, p.get("flow") or {}, prompt_text, tpl)


def _disabled_skill_ids(skills):
    """状态为 disabled 的 Skill 标识集合；归属这些 Skill 的岗位/工具/流程不进运行名单。"""
    return {sid for sid, rec in (skills or {}).items()
            if isinstance(rec, dict) and rec.get("status") == "disabled"}


def positionsp(p):
    """岗位列表：岗位记录按 id 关联各自流程规范；禁用 Skill 的岗位摘除。

    disabled_roles 为项目级禁用岗位 id 集合：公共库记录仍展示并打 disabled 标记，供项目重新启用；
    system/readonly 内置条目恒定受保护，不被项目禁用标记摘除。
    """
    roles = _records({"seed": p.get("seed"), "user": p.get("user"), "kind": "roles"})
    disabled = _disabled_skill_ids(p.get("skills"))
    disabled_roles = set(p.get("disabled_roles") or [])
    tpl = p.get("tpl") or {}
    items = []
    for rid, rec in roles.items():
        # 平台内部岗位（如 compressor）只被平台编排调用，不出现在岗位池/派单列表。
        if rec.get("service"):
            continue
        sk = rec.get("skill")
        if sk and sk in disabled:
            continue
        row = _position(rec, rec, "", tpl)
        locked = bool(rec.get("system") or rec.get("readonly"))
        row["disabled"] = (rid in disabled_roles) and not locked
        if row["disabled"]:
            row["disabled_text"] = tpl.get("label_disabled_project") or ""
        else:
            row["disabled_text"] = tpl.get("label_enabled") or ""
        row["locked"] = locked
        items.append(row)
    return {"items": items}


def listp(p):
    kind = p.get("kind") or "roles"
    return {"kind": kind, "items": [dict(r) for r in _records(p).values()]}


def getp(p):
    kind = p.get("kind") or "roles"
    rid = p.get("id") or ""
    rec = _records(p).get(rid)
    if not rec:
        tpl = (p.get("tpl") or {}).get("kind_missing") or ""
        return {"ok": False, "code": "not_found", "status": 404,
                "error": tpl.format(kind=kind, id=rid) if tpl else ""}
    return {"kind": kind, "item": rec}


def designp(p):
    """用户记录合并字段；内置角色不许改提示词。"""
    kind = p.get("kind") or "roles"
    rid = p.get("id") or ""
    fields = p.get("fields") or {}
    tpl = p.get("tpl") or {}
    if not rid:
        return {"ok": False, "code": "missing_id", "error": tpl.get("id_required") or ""}
    rec = dict(p.get("record") or {})
    if rec.get("builtin") and kind == "roles" and fields.get("prompt"):
        return {"ok": False, "code": "builtin_protected", "status": 403,
                "error": tpl.get("builtin_role_protected") or ""}
    rec.update(fields)
    rec.setdefault("id", rid)
    rec.setdefault("builtin", False)
    rec["updated"] = p.get("now") or ""
    return rec


def summaryp(p):
    seed = p.get("seed") or {}
    user = p.get("user") or {}
    roles = _records({"seed": seed, "user": user.get("roles") or {}, "kind": "roles"})
    # 流程数统计带状态机的岗位：状态机随岗位走，不再有独立流程实体（子流程库另计）
    flows = sum(1 for r in roles.values() if isinstance(r, dict) and r.get("states"))
    skills = [k for k, v in (p.get("user_skills") or {}).items() if isinstance(v, dict)]
    return {"counts": {"roles": len(roles), "flows": flows, "skills": len(skills)},
            "roles": sorted(roles), "flows": [], "skills": sorted(skills)}


def promptp(p):
    role = p.get("role") or ""
    rec = p.get("rec") or {}
    ref = rec.get("prompt_file")
    if not ref:
        tpl = p.get("tpl") or {}
        t = tpl.get("no_prompt_file") or ""
        return {"ok": False, "code": "no_prompt_file",
                "error": t.format(role=role) if t else ""}
    return {"role": role, "prompt": p.get("text") or "", "ref": ref}


def prompt_fold(p):
    """提示词变更成文：append 追加规则，replace 整段替换；只算文本，不写盘。

    PM 在线上发现角色提示词导致空转时，用 prompt_patch 追加一条带日期的约束，
    下一个会话/下一轮即可生效；不要求 PM 有源码写权限，也不改 roles.yaml。
    """
    old = str(p.get("old") or "")
    add = str(p.get("append") or "").strip()
    mode = str(p.get("mode") or "append")
    if mode == "replace":
        body = str(p.get("text") or "").strip()
    else:
        body = old.rstrip() + ("\n\n" + add if add else "")
    body = body.rstrip() + "\n"
    return {"old_chars": len(old), "new_chars": len(body),
            "changed": body != old, "text": body}

def checkp(p):
    """files: [路径]；contents: {路径: 文本}；notes: 本轮结论备注；checks 来自流程记录。"""
    tpl = p.get("tpl") or {}
    rec = p.get("rec") or {}
    checks = rec.get("checks") or []
    files = p.get("files") or []
    contents = p.get("contents") or {}
    notes = p.get("notes") or []
    sizes = p.get("sizes") or {}
    artifacts = p.get("artifacts") or []
    # 单一判定入口：glob/contains/note/artifact 与字节下限都在 _check_missing，别在两处漂移。
    missing = _check_missing(checks, files, contents, tpl, notes, sizes, artifacts)
    return {"flow": p.get("flow") or "", "missing": missing, "checked": len(checks)}


def kind_file(p):
    """岗位库分库用户记录文件：模板由需求层配置表给出，纯函数只填参。"""
    paths = p.get("paths") or {}
    t = paths.get("record") or ""
    kind = p.get("kind") or ""
    return {"path": t.format(kind=kind) if t else kind}


def prompt_path(p):
    """提示词文件定位：返回所属模块与相对路径；模板由需求层配置表给出，纯函数只填参。

    提示词归属模块由记录 prompt_module 标注（缺省 agent/library）；sessions 侧记录的
    prompt_file 已是相对会话数据根的完整路径，不再套 library 的 prompts 模板。
    """
    paths = p.get("paths") or {}
    rec = p.get("rec") or {}
    module = rec.get("prompt_module") or "agent/library"
    file = p.get("file") or rec.get("prompt_file") or ""
    if module == "agent/sessions":
        return {"module": module, "path": file}
    t = paths.get("prompt") or ""
    return {"module": module, "path": t.format(file=file) if t else file}


def save_record(p):
    """把合并后的记录并回用户记录字典（按 id 映射）；写盘值归岗位库模块。"""
    user = dict(p.get("user") or {})
    rec = p.get("rec") or {}
    rid = rec.get("id")
    if rid:
        user[rid] = dict(rec)
    return {"value": user}


# ---- Skill 单元：聚合岗位/流程/工具，支持禁用与级联卸载 ----

def disabled_p(p):
    """Skill 登记字典 → 已禁用标识清单；供工具/岗位清单按归属摘除。判断归岗位库模块。"""
    return {"ids": sorted(_disabled_skill_ids(p.get("skills")))}


def skills_listp(p):
    """Skill 登记字典 → 清单行：关联岗位中文名、流程在库与否、工具名清单与状态。

    disabled 为项目级禁用 Skill 标识集合：记录仍展示并打 disabled_project 标记，供项目重新启用。
    合并与摘要成形归岗位库模块；各库记录由需求读盘后交入。
    """
    skills = p.get("skills") or {}
    roles = p.get("roles") or {}
    disabled_project = set(p.get("disabled") or [])
    tpl = p.get("tpl") or {}
    items = []
    for sid, rec in skills.items():
        if not isinstance(rec, dict):
            continue
        role_id = rec.get("role") or ""
        flow_id = rec.get("flow") or ""
        tool_names = rec.get("tools") or []
        role_rec = roles.get(role_id) or {}
        disabled = rec.get("status") == "disabled"
        items.append({
            "id": sid,
            "cn": rec.get("cn") or sid,
            "doc": rec.get("doc") or "",
            "source": rec.get("source") or "",
            "version": rec.get("version") or "",
            "status": rec.get("status") or "enabled",
            "status_text": (tpl.get("label_disabled") or "") if disabled else (tpl.get("label_enabled") or ""),
            "disabled_project": sid in disabled_project,
            "disabled_text": (tpl.get("label_disabled_project") or "") if sid in disabled_project else "",
            "role": role_id,
            "role_cn": role_rec.get("cn") or "",
            "flow": flow_id,
            "has_flow": bool(role_rec.get("states")),
            "flow_text": (tpl.get("label_has_flow") or "") if role_rec.get("states") else (tpl.get("label_no_flow") or ""),
            "tools": "、".join(tool_names),
            "tool_names": tool_names,
            "builtin": bool(rec.get("builtin")),
            "created": rec.get("created") or "",
            "updated": rec.get("updated") or "",
        })
    items.sort(key=lambda x: x.get("created") or "", reverse=True)
    return {"items": items}


def skill_statusp(p):
    """翻转 Skill 启用状态；内置 Skill 受保护不改。记录合并归岗位库模块。"""
    sid = (p.get("id") or "").strip()
    rec = dict(p.get("record") or {})
    tpl = p.get("tpl") or {}
    if not sid:
        return {"ok": False, "code": "missing_id", "error": tpl.get("id_required") or ""}
    if rec.get("builtin"):
        return {"ok": False, "code": "builtin_protected", "status": 403,
                "error": tpl.get("builtin_skill_protected") or ""}
    rec["id"] = sid
    rec["status"] = p.get("status") or rec.get("status") or "enabled"
    rec["updated"] = p.get("now") or ""
    return rec


def skill_uninstallp(p):
    """级联卸载：从 Skill 登记及其岗位/流程/工具字典中一并摘除；内置受保护。

    只裁剪字典不写盘；写盘编排归需求。工具按登记名单与 skill 归属双保险清理。
    """
    sid = (p.get("id") or "").strip()
    skills = dict(p.get("skills") or {})
    tpl = p.get("tpl") or {}
    if not sid:
        return {"ok": False, "code": "missing_id", "error": tpl.get("id_required") or ""}
    rec = skills.get(sid)
    if not isinstance(rec, dict):
        tpl_missing = tpl.get("skill_missing") or ""
        return {"ok": False, "code": "not_found", "status": 404,
                "error": tpl_missing.format(id=sid) if tpl_missing else ""}
    if rec.get("builtin"):
        return {"ok": False, "code": "builtin_protected", "status": 403,
                "error": tpl.get("builtin_skill_uninstall_protected") or ""}
    roles = dict(p.get("roles") or {})
    flows = dict(p.get("flows") or {})
    tools = dict(p.get("tools") or {})
    role_id = rec.get("role") or ""
    flow_id = rec.get("flow") or ""
    tool_names = list(rec.get("tools") or [])
    if role_id and role_id in roles:
        del roles[role_id]
    if flow_id and flow_id in flows:
        del flows[flow_id]
    for tn in tool_names:
        if tn in tools:
            del tools[tn]
    for tn, t in list(tools.items()):
        if isinstance(t, dict) and t.get("skill") == sid:
            del tools[tn]
    del skills[sid]
    return {"skills": skills, "roles": roles, "flows": flows, "tools": tools,
            "removed": {"role": role_id, "flow": flow_id, "tools": tool_names}}


def todo_stage(p):
    params = p.get("params")
    if not isinstance(params, dict):
        return dict(ok=False, error="Provide Todo stage parameters")
    if params.get("operation") == "catalog":
        if not p.get("seed"):
            return dict(ok=False, error="Load the role catalog before planning")
        refs = stage_refsp(p)["refs"]
        items = listp(dict(kind="roles", seed=p["seed"], user=p["user"]))["items"]
        disabled = params.get("overrides") or {}
        roles = {}
        for item in items:
            role = item["id"]
            if role in (disabled.get("roles") or []) or not item.get("states") or item.get("enabled") is False:
                continue
            states = stage_apply_overridesp(dict(states=item["states"], remove=disabled.get("states")))["states"]
            contract = stage_contractp(dict(states=states, checks=item.get("checks"), refs=refs))
            if contract["initial"]:
                roles[role] = contract
        return dict(ok=True, roles=roles)
    if params.get("operation") == "select":
        return dict(ok=True, items=stage_toolsp(params)["items"], system=stage_blockp(params)["system"])
    if params.get("operation") == "advance":
        data = dict(params, **p["paths"])
        result = stage_transitionp(data)
        if result.get("ok") and result["stage"] in data["contract"]["terminals"]:
            gaps = stage_conditionsp(dict(data, active=[result["stage"]]))["missing"]
            if gaps:
                return dict(ok=False, error="Missing terminal evidence: " + str(gaps))
        return result
    return dict(ok=False, error="Choose catalog, select or advance")
