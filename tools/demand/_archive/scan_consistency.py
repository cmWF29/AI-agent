# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\scan_consistency.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：code_scope.py（函数作用域收窄）；静态一致性扫描仅供追溯

"""需求 × 实现 机械一致性扫描器（五类）。

只做静态对照，不下判断结论：列出「代码里有、需求正文里没写」与「正文写了、代码里没有」的
符号，供 impl 核对时逐条判定 conflict / undeclared / missing。

五类：
  1 key_vs_io       返回体/入参键名      vs what/how 的 io 描述
  2 code_vs_errors  错误码               vs what.errors + how.errors
  3 default_vs_none 代码兜底默认值        vs 正文「必填/无默认」声明
  4 path_vs_storage 落盘路径/常量        vs how.storage
  5 route_vs_route  注册路由名           vs 全文（how.route / how.do / io）

用法：
  python E:\\AI\\scan_consistency.py [--only id1,id2] [--json out.json] [--md out.md]
"""
import argparse
import ast
import json
import os
import re
import sys

import yaml

REPO = r"E:\AI\hive-ai"
DEM_DIR = os.path.join(REPO, "ai_new", "modules", "agent_common", "demand_engine", "data", "demands")
MOD_ROOTS = [os.path.join(REPO, "ai_new", "modules", "agent"),
             os.path.join(REPO, "ai_new", "modules", "agent_common")]

PRIMITIVE = {"store", "codec", "clock", "runtime", "config", "trace", "api", "graph",
             "exec", "hooks", "host", "memory", "net", "plat", "scope", "ops", "boot",
             "llm", "react", "tools", "http"}

GENERIC = {
    "ok", "code", "error", "errors", "status", "message", "msg", "value", "data",
    "item", "items", "name", "title", "ts", "total", "as", "out", "with", "call",
    "lit", "get", "module", "path", "echo", "effect", "effects", "payload", "input",
    "caller", "reason", "detail", "details", "list", "id", "kind", "verb", "type",
    "text", "limit", "offset", "count", "row", "rows", "entry", "entries",
}
CODE_RE = re.compile(r"^[a-z][a-z0-9_]{2,40}$")
KEY_RE = re.compile(r"^[a-z][a-z0-9_]{1,40}$")
PATH_RE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.\-]*(\{[A-Za-z0-9_]+\}|[A-Za-z0-9_.\-])*(/[A-Za-z0-9_.\-{}*]+)+$")
MIME_RE = re.compile(r"^[a-z]+/[a-z0-9.+\-]+$")
IP_RE = re.compile(r"^\d+\.\d+\.\d+\.\d+/\d+$|^[0-9a-f:]+/\d+$")


# ---------------------------------------------------------------- 定位实现
def module_dir(dem_id, rec):
    calls = []
    for step in ((rec.get("how") or {}).get("do") or []):
        if isinstance(step, dict) and isinstance(step.get("call"), str):
            calls.append(step["call"])
    ordered = [c for c in calls if c.split(".")[0] not in PRIMITIVE] + \
              [c for c in calls if c.split(".")[0] in PRIMITIVE]
    for call in ordered:
        mod = call.split(".")[0]
        for root in MOD_ROOTS:
            p = os.path.join(root, mod)
            if os.path.isdir(p):
                return p, mod, call.split(".", 1)[1] if "." in call else None
    for root in MOD_ROOTS:
        for cand in (dem_id.split("-")[0], dem_id.replace("-", "_")):
            p = os.path.join(root, cand)
            if os.path.isdir(p):
                return p, cand, None
    return None, None, None


def module_files(ddir):
    out = []
    top = os.path.join(ddir, "__init__.py")
    if os.path.exists(top):
        out.append(top)
    priv = os.path.join(ddir, "private")
    if os.path.isdir(priv):
        for n in sorted(os.listdir(priv)):
            if n.endswith(".py"):
                out.append(os.path.join(priv, n))
    return out


def build_funcs(ddir):
    """{函数名: (node, 相对路径)}，同名后者不覆盖前者（私有模块优先保留 __init__）。"""
    table = {}
    for fp in module_files(ddir):
        try:
            tree = ast.parse(open(fp, encoding="utf-8").read())
        except SyntaxError:
            continue
        rel = os.path.relpath(fp, REPO).replace("\\", "/")
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                table.setdefault(node.name, (node, rel))
    return table


def route_map(ddir):
    """{handler 函数名: 注册路由名}，取 setup() 里的 ("m.fn", _route_x) 元组。"""
    out = {}
    for fp in module_files(ddir):
        try:
            tree = ast.parse(open(fp, encoding="utf-8").read())
        except SyntaxError:
            continue
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == "setup":
                for sub in ast.walk(node):
                    if isinstance(sub, ast.Tuple) and len(sub.elts) == 2:
                        a, b = sub.elts
                        if isinstance(a, ast.Constant) and isinstance(a.value, str) \
                                and isinstance(b, ast.Name):
                            out[b.id] = a.value
                    if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute) \
                            and sub.func.attr == "register" and len(sub.args) >= 2:
                        a, b = sub.args[0], sub.args[1]
                        if isinstance(a, ast.Constant) and isinstance(a.value, str) \
                                and isinstance(b, ast.Name):
                            out[b.id] = a.value
    return out


def reachable(funcs, roots, depth=3):
    """从 roots 出发按调用名做 BFS，返回可达函数节点与各自来源。"""
    seen = {}
    frontier = [r for r in roots if r in funcs]
    for r in frontier:
        seen[r] = funcs[r][1]
    for _ in range(depth):
        nxt = []
        for name in frontier:
            node = funcs[name][0]
            for sub in ast.walk(node):
                if isinstance(sub, ast.Call):
                    fn = sub.func
                    callee = fn.id if isinstance(fn, ast.Name) else (
                        fn.attr if isinstance(fn, ast.Attribute) else "")
                    if callee in funcs and callee not in seen:
                        seen[callee] = funcs[callee][1]
                        nxt.append(callee)
        frontier = nxt
        if not frontier:
            break
    return [(funcs[n][0], seen[n]) for n in seen]


def scan_py(ddir, handlers):
    funcs = build_funcs(ddir)
    roots = []
    for h in handlers:
        for cand in (h, "_route_" + h, "route_" + h):
            if cand in funcs:
                roots.append(cand)
    out = {"keys": {}, "codes": {}, "defaults": {}, "paths": {}, "routes": {}}
    for node, rel in reachable(funcs, roots):
        for sub in ast.walk(node):
            if isinstance(sub, ast.Call):
                fn = sub.func
                fname = fn.id if isinstance(fn, ast.Name) else (
                    fn.attr if isinstance(fn, ast.Attribute) else "")
                if fname in ("_err", "err", "ApiError", "_fail"):
                    if sub.args and isinstance(sub.args[0], ast.Constant) \
                            and isinstance(sub.args[0].value, str) and CODE_RE.match(sub.args[0].value):
                        out["codes"].setdefault(sub.args[0].value, set()).add("%s:%d" % (rel, sub.lineno))
                if fname == "append" and sub.args and isinstance(sub.args[0], ast.Constant) \
                        and isinstance(sub.args[0].value, str) and CODE_RE.match(sub.args[0].value):
                    base = fn.value.id if isinstance(fn.value, ast.Name) else ""
                    if "err" in base.lower() or "code" in base.lower():
                        out["codes"].setdefault(sub.args[0].value, set()).add("%s:%d" % (rel, sub.lineno))
                for kw in sub.keywords:
                    if kw.arg == "code" and isinstance(kw.value, ast.Constant) \
                            and isinstance(kw.value.value, str) and CODE_RE.match(kw.value.value):
                        out["codes"].setdefault(kw.value.value, set()).add("%s:%d" % (rel, sub.lineno))
                if fname == "get" and isinstance(fn, ast.Attribute) and sub.args \
                        and isinstance(sub.args[0], ast.Constant) and isinstance(sub.args[0].value, str):
                    k = sub.args[0].value
                    base = fn.value.id if isinstance(fn.value, ast.Name) else ""
                    if len(sub.args) >= 2:
                        d = sub.args[1]
                        meaningful = False
                        if isinstance(d, ast.Constant):
                            v = d.value
                            meaningful = isinstance(v, (int, float)) and not isinstance(v, bool) or \
                                (isinstance(v, str) and v.strip() != "") or v is True
                        elif isinstance(d, ast.Dict):
                            meaningful = len(d.keys) > 0
                        elif isinstance(d, ast.List):
                            meaningful = len(d.elts) > 0
                        if meaningful:
                            out["defaults"].setdefault("%s%s" % (base + "." if base else "", k),
                                                       set()).add("%s:%d" % (rel, sub.lineno))
                    if base not in ("ctx", "api", "cfg", "config", "tpl", "msg", "env",
                                    "os", "sys", "self", "cls", "state", "ctx2"):
                        if KEY_RE.match(k) and k not in GENERIC:
                            out["keys"].setdefault(k, set()).add("%s:%d" % (rel, sub.lineno))
                if isinstance(sub, ast.BoolOp) and isinstance(sub.op, ast.Or) and sub.values:
                    left = sub.values[0]
                    right = sub.values[1] if len(sub.values) > 1 else None
                    if isinstance(left, ast.Call) and isinstance(left.func, ast.Attribute) \
                            and left.func.attr == "get" and left.args \
                            and isinstance(left.args[0], ast.Constant) \
                            and isinstance(left.args[0].value, str):
                        meaningful = False
                        if isinstance(right, ast.Constant):
                            v = right.value
                            meaningful = (isinstance(v, (int, float)) and not isinstance(v, bool)) \
                                or (isinstance(v, str) and v.strip() != "") or v is True
                        elif isinstance(right, ast.Dict):
                            meaningful = len(right.keys) > 0
                        elif isinstance(right, ast.List):
                            meaningful = len(right.elts) > 0
                        if meaningful:
                            base = left.func.value.id if isinstance(left.func.value, ast.Name) else ""
                            out["defaults"].setdefault(
                                "%s%s" % (base + "." if base else "", left.args[0].value),
                                set()).add("%s:%d" % (rel, sub.lineno))
            if isinstance(sub, ast.BoolOp) and isinstance(sub.op, ast.Or) and sub.values:
                left = sub.values[0]
                right = sub.values[1] if len(sub.values) > 1 else None
                if isinstance(left, ast.Call) and isinstance(left.func, ast.Attribute) \
                        and left.func.attr == "get" and left.args \
                        and isinstance(left.args[0], ast.Constant) \
                        and isinstance(left.args[0].value, str):
                    meaningful = False
                    if isinstance(right, ast.Constant):
                        v = right.value
                        meaningful = (isinstance(v, (int, float)) and not isinstance(v, bool)) \
                            or (isinstance(v, str) and v.strip() != "") or v is True
                    elif isinstance(right, ast.Dict):
                        meaningful = len(right.keys) > 0
                    elif isinstance(right, ast.List):
                        meaningful = len(right.elts) > 0
                    if meaningful:
                        base = left.func.value.id if isinstance(left.func.value, ast.Name) else ""
                        out["defaults"].setdefault(
                            "%s%s" % (base + "." if base else "", left.args[0].value),
                            set()).add("%s:%d" % (rel, sub.lineno))
            if isinstance(sub, ast.Dict):
                for kk in sub.keys:
                    if isinstance(kk, ast.Constant) and isinstance(kk.value, str):
                        v = kk.value
                        if KEY_RE.match(v) and v not in GENERIC:
                            out["keys"].setdefault(v, set()).add("%s:%d" % (rel, sub.lineno))
            if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                v = sub.value
                if PATH_RE.match(v) and not MIME_RE.match(v) and not IP_RE.match(v) \
                        and "**" not in v and "<" not in v and len(v) < 70:
                    out["paths"].setdefault(v, set()).add("%s:%d" % (rel, sub.lineno))
    out["routes"] = route_map(ddir)
    # 模块级路径常量（_STATE_PATH / _DIR / 大写常量）
    for fp in module_files(ddir):
        try:
            tree = ast.parse(open(fp, encoding="utf-8").read())
        except SyntaxError:
            continue
        rel = os.path.relpath(fp, REPO).replace("\\", "/")
        for node in tree.body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1 \
                    and isinstance(node.targets[0], ast.Name) and isinstance(node.value, ast.Constant) \
                    and isinstance(node.value.value, str) and "/" in node.value.value:
                name = node.targets[0].id
                if (name.isupper() or "PATH" in name or "DIR" in name) and "_MODULE" not in name \
                        and not node.value.value.startswith("agent/") \
                        and not node.value.value.startswith("agent_common/"):
                    out["paths"].setdefault("%s=%s" % (name, node.value.value), set()).add(
                        "%s:%d" % (rel, node.lineno))
    return out, funcs


# ---------------------------------------------------------------- 需求正文
def flat(o):
    if isinstance(o, str):
        return o
    if isinstance(o, dict):
        return " ".join(flat(v) for v in o.values())
    if isinstance(o, (list, tuple)):
        return " ".join(flat(v) for v in o)
    return ""


def body_texts(rec, dem_dir):
    recs, seen, queue = [rec], set(), list(rec.get("inherit") or [])
    while queue:
        dep = queue.pop(0)
        if dep in seen:
            continue
        seen.add(dep)
        p = os.path.join(dem_dir, dep + ".yaml")
        if os.path.exists(p):
            try:
                d = yaml.safe_load(open(p, encoding="utf-8")) or {}
            except Exception:
                continue
            recs.append(d)
            queue.extend(d.get("inherit") or [])
    io, err, st, allt = [], [], [], []
    for r in recs:
        what, how = r.get("what") or {}, r.get("how") or {}
        allt += [flat(r.get("title")), flat(what), flat(how)]
        io += [flat(what.get("observable")), flat(what.get("inputs")),
               flat(what.get("promise")), flat(how.get("io"))]
        err += [flat(what.get("errors")), flat(how.get("errors"))]
        st += [flat(what.get("observable")), flat(how.get("storage"))]
    return {"io": " ".join(io), "errors": " ".join(err), "storage": " ".join(st),
            "all": " ".join(allt)}


def mentioned(sym, text):
    if not sym:
        return False
    s = sym.split("=")[-1]
    return s in text or s.replace("_", " ") in text


def scan_demand(dem_dir, dem_id):
    ypath = os.path.join(dem_dir, dem_id + ".yaml")
    if not os.path.exists(ypath):
        return {"id": dem_id, "skip": "no yaml"}
    rec = yaml.safe_load(open(ypath, encoding="utf-8")) or {}
    if rec.get("enabled") is False:
        return {"id": dem_id, "skip": "disabled"}
    ddir, mod, fn = module_dir(dem_id, rec)
    if not ddir:
        return {"id": dem_id, "skip": "no module dir"}
    handlers = [fn] if fn else []
    if not handlers:
        for step in ((rec.get("how") or {}).get("do") or []):
            if isinstance(step, dict) and isinstance(step.get("call"), str):
                handlers.append(step["call"].split(".", 1)[-1])
    raw, _ = scan_py(ddir, handlers)
    txt = body_texts(rec, dem_dir)
    found = {}

    def diff(kind, symbols, text_key, allow_all=True):
        miss = []
        for sym, where in sorted(symbols.items()):
            ok = mentioned(sym, txt[text_key]) or (allow_all and mentioned(sym, txt["all"]))
            if not ok:
                miss.append({"sym": sym, "at": sorted(where)[:3]})
        found[kind] = miss

    # 键名只认 what + how.io 的声明；how.do 只是接线，不算声明
    diff("key_vs_io", raw["keys"], "io", allow_all=False)
    diff("code_vs_errors", raw["codes"], "errors")
    diff("path_vs_storage", raw["paths"], "storage")
    # 路由：按 handler→route 反查，只比对本需求的 handler
    own = {v: {k} for k, v in raw["routes"].items()
           if not handlers or any(k == h or k == "_route_" + h for h in handlers)}
    if not own and handlers:
        own = {v: {k} for k, v in raw["routes"].items()}
    diff("route_vs_route", own, "all")

    nodefault = any(w in txt["all"] for w in ("必填", "无默认", "不做兜底默认", "不做兜底"))
    defaults = [{"sym": k, "at": sorted(v)[:3]} for k, v in sorted(raw["defaults"].items())]
    found["default_vs_none"] = defaults if nodefault else []
    return {"id": dem_id, "module": mod, "dir": os.path.relpath(ddir, REPO).replace("\\", "/"),
            "handlers": handlers, "nodefault_declared": nodefault, "findings": found,
            "counts": {k: len(v) for k, v in found.items()}}


KINDS = ("key_vs_io", "code_vs_errors", "default_vs_none", "path_vs_storage", "route_vs_route")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dem-dir", default=DEM_DIR)
    ap.add_argument("--only", default=None)
    ap.add_argument("--json", default=None)
    ap.add_argument("--md", default=None)
    args = ap.parse_args()
    ids = [x.strip() for x in args.only.split(",")] if args.only else [
        n[:-5] for n in sorted(os.listdir(args.dem_dir)) if n.endswith(".yaml")]
    rows = [scan_demand(args.dem_dir, i) for i in ids]
    tot = {k: 0 for k in KINDS}
    scanned = hit_rows = 0
    for r in rows:
        if "findings" not in r:
            continue
        scanned += 1
        if any(r["counts"].values()):
            hit_rows += 1
        for k, v in r["counts"].items():
            tot[k] += v
    print("demands=%d scanned=%d 命中条目=%d" % (len(ids), scanned, hit_rows))
    print("命中：键名 %d / 错误码 %d / 默认值 %d / 落盘路径 %d / 路由 %d" % (
        tot["key_vs_io"], tot["code_vs_errors"], tot["default_vs_none"],
        tot["path_vs_storage"], tot["route_vs_route"]))
    for r in rows:
        if "findings" not in r:
            print("SKIP %-28s %s" % (r["id"], r["skip"]))
            continue
        c = r["counts"]
        if any(c.values()):
            print("%-28s 键%-3d 码%-3d 默认%-3d 路径%-3d 路由%-3d  %s" % (
                r["id"], c["key_vs_io"], c["code_vs_errors"], c["default_vs_none"],
                c["path_vs_storage"], c["route_vs_route"], r["module"]))
    if args.json:
        json.dump({"total": tot, "rows": rows}, open(args.json, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
        print("json → %s" % args.json)
    if args.md:
        with open(args.md, "w", encoding="utf-8") as fh:
            fh.write("# 机械一致性扫描\n\n")
            fh.write("| 需求 | 键名 | 错误码 | 默认值 | 落盘路径 | 路由 |\n|---|---|---|---|---|---|\n")
            for r in rows:
                if "findings" not in r:
                    continue
                c = r["counts"]
                fh.write("| %s | %d | %d | %d | %d | %d |\n" % (
                    r["id"], c["key_vs_io"], c["code_vs_errors"], c["default_vs_none"],
                    c["path_vs_storage"], c["route_vs_route"]))
            fh.write("\n## 明细\n\n")
            for r in rows:
                if "findings" not in r or not any(r["counts"].values()):
                    continue
                fh.write("### %s\n\n" % r["id"])
                for kind in KINDS:
                    items = r["findings"][kind]
                    if items:
                        fh.write("- %s：%s\n" % (kind, "，".join(
                            "`%s`(%s)" % (i["sym"], i["at"][0]) for i in items)))
                fh.write("\n")
        print("md → %s" % args.md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
