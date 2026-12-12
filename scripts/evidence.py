# -*- coding: utf-8 -*-
"""证据寻址：证据身份是内容，不是行号。

为什么：`file:123` 只说明「写这句话的那一刻它在那儿」。上方插一行、跑一次格式化，
行号就漂，旧 drift 与旧用例锚点随之腐烂；而且行号本身不证明任何事。所以：

- 证据身份 = `{file, symbol?, quote, quote_sha256}`：quote 必须逐字出现在文件里，
  `quote_sha256` 是 quote 规范化（去首尾空白、统一换行）后的 sha256，防篡改、
  防「同一句话在别处复制」冒充。
- 作用域身份 = `{file, symbol?, body_sha256}`：函数搬家不影响，函数体改了就失效，
  语义是「这段代码变了」而不是「它挪了两行」。
- 只有文件粒度的范围清单 = `{file, file_sha256}`。
- 行号一律**读取时现算**：`locate()` 只用来给报告标「现在在第几行」，不许写进 json、
  不许当判据。

锚点（verified_by）新形态：
  quote:<仓库相对路径>::<逐字片段>          片段必须在文件里逐字命中
  quote:<仓库相对路径>::sha256:<64 位十六进制>  必须命中同一条答案 evidence 里的 quote_sha256
`state:<路径>::<符号>` 语义不变（本来就是内容子串匹配）。

自测：python scripts/evidence.py --selftest
报告：python scripts/evidence.py --verify-file E:/AI/spec-out/_impl/xxx.verify.json
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import io
import json
import os
import re
import sys
import tempfile
import textwrap

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIN_QUOTE_CHARS = 12
LEGACY_LINE_ANCHOR = re.compile(r"^[^\s:]+\.(py|js|json|yaml|yml|md|txt|html|css):\d+$")
SCOPE_HASH_RE = re.compile(r"^[0-9a-f]{64}$")


# ---------------------------------------------------------------- 规范化与哈希
def norm_text(text: str) -> str:
    """统一换行、去首尾空白；只做这两件事，保证同一句话永远同一 hash。"""
    return str(text or "").replace("\r\n", "\n").replace("\r", "\n").strip()


def sha256_text(text: str) -> str:
    return hashlib.sha256(norm_text(text).encode("utf-8")).hexdigest()


def file_text(rel: str, root: str = ROOT) -> str | None:
    path = os.path.join(root, rel)
    if not os.path.isfile(path):
        return None
    return io.open(path, encoding="utf-8", errors="ignore").read()


def file_sha256(rel: str, root: str = ROOT) -> str | None:
    text = file_text(rel, root)
    return None if text is None else sha256_text(text)


def dir_sha256(rel: str, root: str = ROOT) -> str | None:
    """目录粒度的作用域身份：文件名+各文件内容哈希排序后再哈希。

    目录清单也是「范围」，它同样不该靠行号或路径字符串证明自己没变。
    """
    path = os.path.join(root, rel)
    if not os.path.isdir(path):
        return None
    rows = []
    for base, _dirs, files in os.walk(path):
        for name in sorted(files):
            full = os.path.join(base, name)
            sub = os.path.relpath(full, root).replace("\\", "/")
            rows.append("%s:%s" % (sub, sha256_text(
                io.open(full, encoding="utf-8", errors="ignore").read())))
    return sha256_text("\n".join(sorted(rows)))


def body_sha256(rel: str, symbol: str, root: str = ROOT) -> str | None:
    """符号（函数/方法）体的 hash：搬家不变，体改了变。"""
    text = file_text(rel, root)
    if text is None or not symbol:
        return None
    if not rel.endswith(".py"):
        return _js_body_sha256(text, symbol)
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return _js_body_sha256(text, symbol)
    lines = text.splitlines()
    for node in ast.walk(tree):
        name = getattr(node, "name", None)
        if name != symbol or not isinstance(
                node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        start = min([node.lineno] + [d.lineno for d in getattr(node, "decorator_list", [])])
        end = getattr(node, "end_lineno", None) or len(lines)
        body = "\n".join(lines[start - 1:end])
        return sha256_text(textwrap.dedent(body))
    return None


# ---------------------------------------------------------------- 读取时定位
def _js_body_sha256(text: str, symbol: str) -> str | None:
    """前端函数体 hash：`function name(...)` / `const name = (...) =>` / `name(...) {`。

    与非 JS 语言无关，只做花括号配对；找不到符号返回 None，绝不做猜测性匹配。
    """
    if not symbol:
        return None
    pattern = re.compile(
        r"(?:function\s+" + re.escape(symbol) + r"\s*\(|"
        r"(?:const|let)\s+" + re.escape(symbol) + r"\s*=\s*(?:async\s*)?(?:function\s*)?\(|"
        r"(?:^|\n)\s*" + re.escape(symbol) + r"\s*\([^;{]*\)\s*\{)")
    m = pattern.search(text)
    if not m:
        return None
    start = m.start()
    brace = text.find("{", m.end() - 1)
    if brace < 0:
        return None
    depth = 0
    for i in range(brace, len(text)):
        ch = text[i]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return sha256_text(textwrap.dedent(text[start:i + 1]))
    return None


def locate(rel: str, quote: str, root: str = ROOT) -> dict:
    """把 quote 现算成当前行号：只给报告展示用，不参与判定。"""
    text = file_text(rel, root)
    out = {"file": rel, "line": None, "text": ""}
    if text is None or not norm_text(quote):
        return out
    idx = text.find(norm_text(quote))
    if idx < 0:
        return out
    out["line"] = text.count("\n", 0, idx) + 1
    out["text"] = text.splitlines()[out["line"] - 1].strip()
    return out


# ---------------------------------------------------------------- 证据校验
def check_item(item: dict, root: str = ROOT, require_identity: bool = False) -> list[str]:
    """校验一条证据/结论条目的内容寻址身份。返回问题列表，空=合格。

    require_identity=True 用于 drift：结论必须有内容身份，只有行号一律判红。
    """
    problems: list[str] = []
    if not isinstance(item, dict):
        return ["证据条目不是对象"]
    # 口径类债务：主张的是「正文/机制没有」，证据是缺席本身，不是某段代码。
    # 这类条目必须显式标 prose-only 且 detail 足够具体，不能拿它当代码结论用。
    if str(item.get("evidence_status") or "") == "prose-only":
        detail = norm_text(item.get("detail") or item.get("why") or "")
        total = detail + norm_text(item.get("question") or "")
        if len(detail) < 20 or len(total) < 60:
            problems.append("prose-only 债务写得太笼统（缺什么/影响哪一块都没说），不当作已登记")
        return problems
    rel = str(item.get("file") or "").strip()
    quote = item.get("quote")
    has_quote = bool(norm_text(quote))
    has_hash = str(item.get("quote_sha256") or "").strip()
    symbol = str(item.get("symbol") or "").strip()
    has_body = str(item.get("body_sha256") or "").strip()
    has_file_scope = bool(str(item.get("file_sha256") or "").strip())

    if not rel:
        problems.append("证据缺 file")
        return problems
    has_dir_scope = bool(str(item.get("dir_sha256") or "").strip())
    if has_dir_scope:
        actual = dir_sha256(rel, root)
        if actual is None:
            problems.append("目录不存在：%s" % rel)
        elif actual != str(item.get("dir_sha256")).strip():
            problems.append("%s 的目录内容哈希变了" % rel)
        return problems
    if file_text(rel, root) is None:
        problems.append("文件不存在：%s" % rel)

    if has_quote:
        if len(norm_text(quote)) < MIN_QUOTE_CHARS:
            problems.append("quote 太短（< %d 字符），不足以定位" % MIN_QUOTE_CHARS)
        src = file_text(rel, root)
        if src is not None and norm_text(quote) not in src.replace("\r\n", "\n"):
            problems.append("quote 不在 %s 里（内容已改或句子被挪走）" % rel)
        if not has_hash:
            problems.append("quote 缺 quote_sha256（防篡改哈希是证据的一部分）")
        elif sha256_text(quote) != has_hash:
            problems.append("quote_sha256 不匹配（quote 被改过）")
        return problems

    if has_body:
        if not symbol:
            problems.append("body_sha256 缺 symbol")
        else:
            actual = body_sha256(rel, symbol, root)
            if actual is None:
                problems.append("找不到符号 %s" % symbol)
            elif actual != has_body:
                problems.append("symbol %s 的体哈希变了" % symbol)
        return problems

    if has_file_scope:
        actual = file_sha256(rel, root)
        if actual is None:
            problems.append("文件不存在：%s" % rel)
        elif actual != str(item.get("file_sha256")).strip():
            problems.append("%s 的文件哈希变了" % rel)
        return problems

    if item.get("line") or item.get("locate_hint"):
        problems.append("只有行号没有内容身份：行号不是证据（改挂 quote 或 symbol+body_sha256）")
    elif require_identity:
        problems.append("证据缺内容身份（quote+quote_sha256 或 symbol+body_sha256）")
    return problems


LINE_OK_PARENTS = ("locate_hint", "superseded_claim")


def audit_line_keys(doc, path=""):
    """行号只准待在 locate_hint / superseded_claim 里；别处出现即判红。

    行号是读取时现算的展示字段，一旦被写进 json 当字段用，它就会在下一次上方插入后
    悄悄指向别处——这正是这套证据链要消灭的东西。
    """
    problems = []
    if isinstance(doc, dict):
        for key, value in doc.items():
            here = f"{path}/{key}" if path else key
            if key in ("line", "old_line") and not any(
                    part in LINE_OK_PARENTS for part in path.split("/") if part):
                problems.append(f"行号不是证据：{here} 里的 line 必须改成 locate_hint（展示用）或换成 quote/body_sha256")
            problems.extend(audit_line_keys(value, here))
    elif isinstance(doc, list):
        for idx, value in enumerate(doc):
            problems.extend(audit_line_keys(value, f"{path}/{idx}"))
    return problems


def check_sections(doc: dict, root: str = ROOT, strict_sections=("drift",)) -> dict:
    """校验一份 verify.json 的所有结论区。返回 {section: [(idx, problems)]}。"""
    out: dict[str, list] = {}
    for section in ("drift", "resolved_from_previous", "requirement_debt", "checked_scope"):
        bad = []
        for idx, item in enumerate(doc.get(section) or []):
            if not isinstance(item, dict):
                continue
            if section == "requirement_debt" and item.get("kind") in ("convention-gap",
                                                                     "enforcement-gap",
                                                                     "scope-adjudication",
                                                                     "mechanism-gap") and not item.get("file"):
                # 纯口径类债务可以不带文件身份（它说的是「机制没有」，不是某段代码）
                continue
            require = section in strict_sections
            probs = check_item(item, root, require_identity=require)
            if probs:
                bad.append((idx, probs))
        if bad:
            out[section] = bad
    return out


# ---------------------------------------------------------------- 锚点
def anchor_quote(anchor: str) -> tuple[str, str] | None:
    """quote:<path>::<snippet|sha256:hex> → (path, payload)；不是 quote 锚点返回 None。"""
    if not str(anchor or "").startswith("quote:"):
        return None
    body = anchor.split(":", 1)[1]
    if "::" not in body:
        return ("", "")
    rel, payload = body.split("::", 1)
    return (rel.strip(), payload.strip())


def resolve_quote_anchor(anchor: str, evidence, root: str = ROOT) -> str | None:
    """quote 锚点解析。返回 None=可解析，否则原因。"""
    parsed = anchor_quote(anchor)
    if parsed is None:
        return "不是 quote 锚点"
    rel, payload = parsed
    if not rel or not payload:
        return "quote 锚点要写成 quote:<仓库相对路径>::<逐字片段> 或 quote:<路径>::sha256:<哈希>"
    src = file_text(rel, root)
    if src is None:
        return "找不到证据文件 %s" % rel
    items = [e for e in (evidence or []) if isinstance(e, dict)]
    if payload.lower().startswith("sha256:"):
        want = payload.split(":", 1)[1].strip().lower()
        if not SCOPE_HASH_RE.match(want):
            return "quote sha256 锚点后面要跟 64 位十六进制"
        for ev in items:
            if str(ev.get("quote_sha256") or "").lower() == want:
                quote = ev.get("quote")
                if norm_text(quote) and norm_text(quote) in src.replace("\r\n", "\n"):
                    return None
                return "quote_sha256 对应的 quote 不在 %s 里" % rel
        return "答案 evidence 里没有 quote_sha256=%s 的条目" % want[:12]
    if len(norm_text(payload)) < MIN_QUOTE_CHARS:
        return "quote 锚点片段太短（< %d 字符）" % MIN_QUOTE_CHARS
    if norm_text(payload) not in src.replace("\r\n", "\n"):
        return "%s 里没有这段逐字片段" % rel
    for ev in items:
        stored = str(ev.get("quote_sha256") or "")
        if stored and stored != sha256_text(payload) and norm_text(ev.get("quote")) == norm_text(payload):
            return "quote 与 evidence 里的 quote_sha256 对不上（被改过）"
    return None


def is_legacy_line_anchor(anchor: str) -> bool:
    return bool(LEGACY_LINE_ANCHOR.match(str(anchor or "").strip()))


# ---------------------------------------------------------------- 报告
def report_file(vpath: str, root: str = ROOT) -> str:
    doc = json.load(io.open(vpath, encoding="utf-8"))
    out = ["# 证据定位（行号现算，不存 json）", "", "文件：%s" % vpath, ""]
    for section in ("drift", "resolved_from_previous", "requirement_debt", "checked_scope"):
        items = [i for i in (doc.get(section) or []) if isinstance(i, dict)]
        if not items:
            continue
        out.append("## %s（%d 条）" % (section, len(items)))
        out.append("")
        out.append("| # | file | 现算行号 | quote_sha256 | quote 片段 |")
        out.append("|---|---|---:|---|---|")
        for idx, item in enumerate(items):
            rel = str(item.get("file") or "")
            quote = item.get("quote") or ""
            loc = locate(rel, quote, root) if quote else {"line": None}
            digest = str(item.get("quote_sha256") or "")[:12]
            snippet = norm_text(quote).replace("|", "\\|")[:40]
            out.append("| %d | %s | %s | %s | %s |"
                       % (idx, rel, loc.get("line") or "-", digest or "-", snippet))
        out.append("")
    return "\n".join(out)


# ---------------------------------------------------------------- 自测
def _selftest() -> int:
    tmp = tempfile.mkdtemp(prefix="evidence-")
    rel = "sample.py"
    quote = "def handler(ctx, payload):"
    body = "def handler(ctx, payload):\n    return payload\n"

    def write(text):
        io.open(os.path.join(tmp, rel), "w", encoding="utf-8", newline="\n").write(text)

    ok = True
    # ① 同一 quote 在文件里移动位置：证据仍有效，locate 出行号变化
    write(body)
    ev = {"file": rel, "quote": quote, "quote_sha256": sha256_text(quote)}
    first = check_item(ev, tmp, require_identity=True)
    loc1 = locate(rel, quote, tmp)["line"]
    write("# 上方多了一行注释\n\n" + body)
    second = check_item(ev, tmp, require_identity=True)
    loc2 = locate(rel, quote, tmp)["line"]
    if first or second or loc1 != 1 or loc2 != 3:
        ok = False
        print("case1 FAIL first=%s second=%s loc=%s->%s" % (first, second, loc1, loc2))
    else:
        print("case1 PASS 位置移动后仍有效：locate %s -> %s，hash 不变" % (loc1, loc2))

    # ② quote 改一个字：hash 不匹配判红
    ev2 = {"file": rel, "quote": quote + " ", "quote_sha256": sha256_text(quote + "x")}
    probs = check_item(ev2, tmp, require_identity=True)
    if not any("不匹配" in p for p in probs):
        ok = False
        print("case2 FAIL %s" % probs)
    else:
        print("case2 PASS 改一个字被拦：%s" % probs[0])

    # ③ 只有行号没有 quote：判红
    probs3 = check_item({"file": rel, "line": 3}, tmp, require_identity=True)
    if not any("行号不是证据" in p for p in probs3):
        ok = False
        print("case3 FAIL %s" % probs3)
    else:
        print("case3 PASS 只有行号被拦：%s" % probs3[0])

    # 锚点正反例
    good_anchor = "quote:%s::%s" % (rel, quote)
    bad_anchor = "quote:%s::sha256:%s" % (rel, "0" * 64)
    if resolve_quote_anchor(good_anchor, [ev], tmp) is not None:
        ok = False
        print("anchor-good FAIL")
    if resolve_quote_anchor(bad_anchor, [ev], tmp) is None:
        ok = False
        print("anchor-bad FAIL")
    if not is_legacy_line_anchor("ai_new/x.py:100"):
        ok = False
        print("legacy-anchor FAIL")
    print("selftest %s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="证据寻址：内容即身份，行号只现算")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--verify-file", default=None, help="生成某份 verify.json 的行号现算报告")
    ap.add_argument("--out", default=None, help="报告落盘路径（不给则打印）")
    args = ap.parse_args(argv)
    if args.selftest:
        return _selftest()
    if args.verify_file:
        text = report_file(args.verify_file)
        if args.out:
            io.open(args.out, "w", encoding="utf-8", newline="\n").write(text + "\n")
            print("wrote %s" % args.out)
        else:
            print(text)
        return 0
    ap.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
