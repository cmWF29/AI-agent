"""需求记录的两段视图：`what`（语义）与 `how`（编排与实现契约）。

为什么有这个文件
----------------
需求 yaml 原先把「对外承诺」和「怎么编排、怎么落盘、键名叫什么」写在同一个平面里，
澄清阶段一碰 `do` / `expect.calls` / `payload` / `view.data` 就等于看了实现契约，
完全不看又答不了入参类题目。于是把一份记录拆成两段：

    what:  claim / promise / observable / forbidden / inputs / errors / nfr   （澄清只读这段）
    how:   route / do / expect{given,calls,payload} / io / errors / storage / view（核对与引擎读）

读写口径收在这一个地方：`flatten()` 把 how 合回旧字段名（do / expect / view），
引擎、门禁、题单脚本继续按旧名字读，运行行为零改动；`split()` 是它的严格逆运算，
迁移脚本用它搬格式，并靠 `flatten(split(x)) == x` 自证「只搬位置、不改语义」。

这里不做任何语义判断，也不生成新内容：what 的 observable / forbidden / inputs /
errors / nfr 由需求方补写，迁移不代笔。
"""
from __future__ import annotations

import copy

# 迁移期在根上原样保留的两段（下一轮试点再归位）：
#   effects —— 引擎与 §3 噪声口径都按根字段读，搬进 what 会改读取路径；
#   touch   —— 数据源失效声明，属于写入路径的编排说明。
ROOT_KEEP = ("effects", "touch")
ROOT_HEAD = ("id", "parent_id", "title", "tags", "enabled", "callable", "on")
HOW_EXPECT = ("given", "calls", "payload")
WHAT_RESERVED = ("claim", "promise", "observable", "forbidden", "inputs", "errors", "nfr")


def is_split(rec):
    return isinstance(rec, dict) and (isinstance(rec.get("what"), dict)
                                      or isinstance(rec.get("how"), dict))


def on_key(rec):
    """`on` 在 YAML 1.1 里未加引号会被解析成布尔 True：两种写法都要读得到。"""
    if not isinstance(rec, dict):
        return None
    if "on" in rec:
        return rec["on"]
    return rec.get(True)


def _drop_bool_on(rec):
    if isinstance(rec, dict) and True in rec and "on" not in rec:
        rec["on"] = rec.pop(True)
    return rec


def flatten(rec):
    """把 what/how 合回旧平面（do / expect / view / description）。

    没有 what/how 的旧记录原样返回，不复制、不改写：迁移期两形态共存。
    """
    if not is_split(rec):
        return rec
    out = copy.deepcopy(rec)
    # 旧平面记录里未加引号的 `on:` 在 YAML 1.1 下是布尔键 True：读路径统一归一成 "on"，
    # 否则引擎/门禁按 rec["on"] 读会漏掉这一类触发声明。
    _drop_bool_on(out)
    what = out.pop("what", None)
    how = out.pop("how", None)
    expect = dict(out.get("expect") or {})
    if isinstance(what, dict):
        if "description" not in out and "claim" in what:
            out["description"] = what["claim"]
        if "promise" in what:
            expect["promise"] = what["promise"]
    if isinstance(how, dict):
        if "do" in how:
            out["do"] = how["do"]
        for key in HOW_EXPECT:
            if key in (how.get("expect") or {}):
                expect[key] = how["expect"][key]
        for key in ("view", "route"):
            if key in how:
                out[key] = how[key]
    if expect:
        out["expect"] = expect
    return out


def split(rec):
    """flatten 的逆运算：只搬位置，不生成新内容、不改任何值。

    唯一的「切分」是 D3：把 description / promise 里能逐字切出的分句按维度放进
    what.observable / forbidden / inputs / errors / nfr（原句照抄，不改一个字），
    切不出的维度不编内容，只把名字写进 what.unspecified，让缺口在文件里可见。
    """
    rec = flatten(rec)  # 幂等：已经是两段的记录先合回平面，避免双重包裹
    out = {}
    for key in ROOT_HEAD:
        if key == "on":
            val = on_key(rec)
            if val is not None:
                out["on"] = copy.deepcopy(val)
            continue
        if key in rec:
            out[key] = copy.deepcopy(rec[key])
    what = {}
    claim = rec.get("description")
    if claim is not None:
        what["claim"] = copy.deepcopy(claim)
    expect = rec.get("expect") or {}
    promise = expect.get("promise")
    if promise is not None:
        what["promise"] = copy.deepcopy(promise)
    sliced, unspecified = slice_what(claim, promise)
    for key in WHAT_RESERVED:
        if key in ("claim", "promise"):
            continue
        if sliced.get(key):
            what[key] = sliced[key]
    what["unspecified"] = unspecified
    how = {}
    if "route" in rec:
        how["route"] = copy.deepcopy(rec["route"])
    if "do" in rec:
        how["do"] = copy.deepcopy(rec["do"])
    hexp = {k: copy.deepcopy(expect[k]) for k in HOW_EXPECT if k in expect}
    if hexp:
        how["expect"] = hexp
    if "view" in rec:
        how["view"] = copy.deepcopy(rec["view"])
    if what:
        out["what"] = what
    if how:
        out["how"] = how
    for key in ROOT_KEEP:
        if key in rec:
            out[key] = copy.deepcopy(rec[key])
    # 契约没登记、但文件里真有的根键（means / outcomes / trigger 之类）原样留根：
    # 迁移只搬位置，不许因为"我不认识这个键"就把它的值丢掉。
    handled = set(ROOT_HEAD) | set(ROOT_KEEP) | {
        "what", "how", "description", "do", "expect", "view", "route",
        "answers", "gaps", True, False}
    for key, val in rec.items():
        if key not in handled:
            out[key] = copy.deepcopy(val)
    for key in ("answers", "gaps"):
        if key in rec:
            out[key] = copy.deepcopy(rec[key])
    return out


# ---- D3：从 claim/promise 里逐字切维度 ----
# 顺序即优先级：一句话同时像两个维度时，归先命中的那个（禁承诺 > 失败告知 > 非功能 > 入参 > 结果）。
BUCKET_RULES = (
    ("forbidden", (u"不返回", u"不泄露", u"不落盘", u"不越权", u"不改变", u"不伪造",
                   u"不写", u"禁止", u"不得", u"绝不", u"不许", u"不经")),
    ("errors", (u"失败", u"错误", u"异常", u"不存在", u"越界", u"拒绝", u"返回 4",
                u"返回4", u"409", u"404")),
    ("nfr", (u"并发", u"幂等", u"重试", u"中断", u"恢复", u"原子", u"顺序", u"去重",
             u"串行", u"超时", u"一致")),
    ("inputs", (u"入参", u"参数", u"按 id", u"按路径", u"给定", u"请求", u"传入", u"输入")),
    ("observable", (u"返回", u"输出", u"展示", u"列表", u"视图", u"可见", u"结果",
                    u"回显", u"写入", u"落盘", u"记录")),
)
CLAUSE_SEP = (u"；", u";", u"。", u"\n")


def _clauses(text):
    parts = [text]
    for sep in CLAUSE_SEP:
        nxt = []
        for p in parts:
            nxt.extend(p.split(sep))
        parts = nxt
    return [p.strip() for p in parts if p and p.strip()]


def slice_what(claim, promise):
    """返回 (sliced, unspecified)。sliced 的每一句都必须是 claim/promise 的逐字子串。"""
    src = u"\n".join(t for t in (claim, promise) if isinstance(t, str))
    sliced = {}
    # 第一句是「这条需求是什么」，留在 claim，不重复切进结果维度
    clauses = _clauses(promise if isinstance(promise, str) else u"")
    described = _clauses(claim if isinstance(claim, str) else u"")
    clauses += described[1:]
    for clause in clauses:
        if clause not in src:
            continue
        for bucket, keys in BUCKET_RULES:
            if any(k in clause for k in keys):
                vals = sliced.setdefault(bucket, [])
                if clause not in vals:
                    vals.append(clause)
                break
    unspecified = [k for k in ("observable", "forbidden", "inputs", "errors", "nfr")
                   if not sliced.get(k)]
    return sliced, unspecified
