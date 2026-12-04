"""工作记忆：逐轮语义压缩的结构化契约与保真校验。

只做纯数据成形：不读盘、不调模型、不取时钟。压缩者产出的 state 由本模块
归一、合并、渲染与校验；任何路径/数字/ID 缺失都可回退到原轮消息。
"""
from __future__ import annotations

import re

ENTRY_KINDS = ("facts", "decisions", "artifacts", "open", "conflicts")
# 兜底态首行标记：字面量固定，不加前缀/时间戳，QA 与角色都按整行比对。
FALLBACK_MARK = "兜底原文，需回查"

_PATH = re.compile(r"(?:[A-Za-z0-9_.-]+/)+[A-Za-z0-9_.{}*/-]+|(?:[A-Za-z0-9_.-]+\.(?:md|yaml|yml|json|py|txt|sh|html))")
_ID = re.compile(r"(?:T-\d{8}-\d{4}|pm-\d+|role-\d+|req\.\w+|t-\d{8}-\d{4})")
# 只校验带语义单位的数字。工具回执里的时间戳、seq、offset、字节数、行号
# 是协议元数据，不是业务结论；把它们当“必须逐字保留的实体”会把正常压缩误判成丢事实。
_NUM = re.compile(r"\b\d+(?:\.\d+)?\s*(?:步|字符|条|篇|份|个|项|次|轮|张|人|天|周|小时|分钟|秒|B|KB|MB|GB|%|元|失败|通过|用例|文件|字节)")


def empty(p=None):
    """空工作记忆；时间由调用方给，纯函数不取时钟。"""
    p = p or {}
    return {"version": 1, "facts": [], "decisions": [], "artifacts": [],
            "open": [], "conflicts": [], "fallback": False,
            "updated_at": p.get("now") or ""}


def _text(value):
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()
    return str(value).strip()


def _source(value):
    """来源定型：字符串原样；dict 只留可复核字段，避免把隐藏载荷带进提示词。"""
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, dict):
        out = {}
        for k in ("kind", "path", "call", "seq", "ticket", "exit_code", "bytes"):
            if value.get(k) not in (None, ""):
                out[k] = value.get(k)
        return out
    return ""


def _items(value, keys):
    out = []
    for item in value if isinstance(value, list) else []:
        if isinstance(item, str):
            text = item.strip()
            if text:
                out.append({"text": text})
            continue
        if not isinstance(item, dict):
            continue
        rec = {}
        for k in keys:
            if item.get(k) not in (None, ""):
                rec[k] = item.get(k)
        if rec.get("text") or rec.get("path") or rec.get("key"):
            out.append(rec)
    return out


def normalize(p):
    """把模型输出钉死到契约：只收已知列表，空值丢弃，来源保留可复核字段。"""
    raw = p.get("state") if isinstance(p.get("state"), dict) else (p or {})
    state = empty({"now": p.get("now")})
    state["facts"] = _items(raw.get("facts"), ("id", "text", "source", "evidence"))
    state["decisions"] = _items(raw.get("decisions"), ("text", "source", "status"))
    state["artifacts"] = _items(raw.get("artifacts"), ("path", "bytes", "source"))
    state["open"] = [x["text"] for x in _items(raw.get("open"), ("text",))
                     if x.get("text")]
    state["conflicts"] = _items(raw.get("conflicts"), ("key", "text", "old", "new", "source"))
    state["fallback"] = bool(raw.get("fallback"))
    for rec in state["facts"] + state["decisions"] + state["artifacts"] + state["conflicts"]:
        if isinstance(rec.get("source"), dict):
            rec["source"] = _source(rec["source"])
    return state


def _dedupe(items, fields):
    seen, out = set(), []
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        key = tuple(_text(item.get(k)) for k in fields)
        if not any(key):
            continue
        if key in seen:
            continue
        seen.add(key)
        out.append(item)
    return out


def merge(p):
    """旧记忆 + 本轮增量：数组去重，不覆盖旧结论；冲突只登记不抹掉。"""
    old = normalize({"state": p.get("previous") or {}})
    new = normalize({"state": p.get("delta") or {}, "now": p.get("now")})
    out = empty({"now": p.get("now") or old.get("updated_at") or new.get("updated_at")})
    out["facts"] = _dedupe(old["facts"] + new["facts"], ("text", "source"))
    out["decisions"] = _dedupe(old["decisions"] + new["decisions"], ("text", "source"))
    out["artifacts"] = _dedupe(old["artifacts"] + new["artifacts"], ("path", "bytes"))
    out["open"] = _dedupe([{"text": x} for x in old["open"] + new["open"]], ("text",))
    out["conflicts"] = _dedupe(old["conflicts"] + new["conflicts"], ("key", "old", "new"))
    out["fallback"] = bool(old.get("fallback"))
    out["open"] = [x["text"] for x in out["open"]]
    for i, fact in enumerate(out["facts"], 1):
        fact.setdefault("id", "F%d" % i)
    return out


def render(p):
    """渲染成角色可读的“工作记忆”；不叫摘要，不暴露压缩者。"""
    state = normalize({"state": p.get("memory") or {}})
    if not any(state.get(k) for k in ENTRY_KINDS):
        return {"text": ""}
    lines = []
    # 兜底态必须自称兜底：调用方要能一眼看出这批事实来自 fallback，不是常规压缩结果。
    if state.get("fallback"):
        lines.append(FALLBACK_MARK)
    lines += ["## 工作记忆", "以下事实带来源；需要细节时先读来源/句柄，禁止凭印象补全。"]
    for title, key in (("事实", "facts"), ("决定", "decisions"),
                       ("产物", "artifacts"), ("未决", "open"),
                       ("冲突", "conflicts")):
        items = state.get(key) or []
        if not items:
            continue
        lines.append("### " + title)
        for i, item in enumerate(items, 1):
            if isinstance(item, str):
                lines.append("- " + item)
                continue
            label = item.get("id") or ("%s%d" % (key[0].upper(), i))
            if key == "conflicts":
                text = "%s：%s → %s" % (item.get("key") or "", item.get("old") or "",
                                       item.get("new") or "")
            else:
                text = item.get("text") or item.get("path") or item.get("key") or ""
            if item.get("bytes") not in (None, ""):
                text += "（%s B）" % item.get("bytes")
            src = item.get("source") or ""
            if isinstance(src, dict):
                src = " · ".join("%s=%s" % (k, v) for k, v in src.items())
            evidence = item.get("evidence") or ""
            if isinstance(evidence, dict):
                evidence = " · ".join("%s=%s" % (k, v) for k, v in evidence.items())
            tail = ""
            if evidence:
                tail += "（证据：%s）" % evidence
            if src:
                tail += "（来源：%s）" % src
            lines.append("- [%s] %s%s" % (label, text, tail))
    return {"text": "\n".join(lines).strip()}


def _paths(text):
    """只收文件型路径。目录、上游 URL、wire 轨迹是运行元数据，不是业务实体。"""
    out = []
    for path in _PATH.findall(text):
        if path.startswith(("wire/", "http://", "https://")):
            continue
        last = path.rsplit("/", 1)[-1]
        if "/" in path and "." not in last:
            continue
        out.append(path)
    return out


def collect_entities(p):
    """从原始轮次中抽出不可丢的实体：文件路径、工单/会话 ID、带单位数字。

    `wire/<id>/<ts>.jsonl` 是运行轨迹，路径里的会话 ID 也是协议元数据，
    不能当成用户业务实体；否则一次正常的语义压缩会被判“丢事实”。
    """
    text = p.get("text") or ""
    wireless = re.sub(r"wire/[^\s\"',}]+", " ", text)
    return sorted(set(_paths(text) + _ID.findall(wireless) + _NUM.findall(text)))


def _flatten(v):
    if isinstance(v, dict):
        return " ".join(_flatten(x) for x in v.values())
    if isinstance(v, (list, tuple)):
        return " ".join(_flatten(x) for x in v)
    return _text(v)


def _norm_entity(text):
    return re.sub(r"\s+", "", text or "")


def validate(p):
    """保真校验：用户明确约束必须出现；新增路径视为编造风险。

    `required` 只放用户原话：助理举例里的“23 小时 vs 25 小时”、工具回执里的
    协议数字不是业务约束；把它们当硬实体会让一次正常的语义压缩误落原轮兜底。
    """
    source = p.get("source") or ""
    required = p.get("required") or source
    state = p.get("state") or {}
    body = _flatten(state)
    body_norm = _norm_entity(body)
    missing = [x for x in collect_entities({"text": required})
               if _norm_entity(x) not in body_norm]
    # 只检查路径型新增，避免把模型合理的概括词当幻觉。
    invented = [x for x in sorted(set(_paths(body)))
                if x not in source]
    return {"ok": not missing and not invented, "missing": missing,
            "invented": invented}


def fallback(p):
    """模型失败时的确定性兜底：不丢路径/ID/数字，按消息原序落事实与决定。"""
    msgs = p.get("messages") or []
    state = empty({"now": p.get("now")})
    state["fallback"] = True
    for i, msg in enumerate(msgs):
        role = msg.get("role") if isinstance(msg, dict) else ""
        text = _text((msg or {}).get("content") if isinstance(msg, dict) else msg)
        if not text:
            continue
        src = {"kind": "message", "seq": i, "role": role}
        if role == "user":
            state["decisions"].append({"text": text, "source": src})
        elif role == "tool":
            state["facts"].append({"text": text, "source": src})
        elif role == "assistant" and text.strip():
            state["facts"].append({"text": text, "source": src})
    return state


def chunk(p):
    """按字符预算切轮次，仅切消息边界，不丢消息；用于压缩者分块而非截断事实。"""
    limit = max(int(p.get("limit") or 1), 1)
    items = list(p.get("messages") or [])
    out, cur, size = [], [], 0
    for msg in items:
        text = _text((msg or {}).get("content") if isinstance(msg, dict) else msg)
        n = len(text)
        if cur and size + n > limit:
            out.append(cur)
            cur, size = [], 0
        cur.append(msg)
        size += n
    if cur:
        out.append(cur)
    return {"chunks": out}
