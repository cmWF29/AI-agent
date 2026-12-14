# -*- coding: utf-8 -*-
"""机械闭环：spec-out/<id>.json -> 备份 -> 只换 answers/gaps 块 -> 回查 -> 门禁 -> 台账。

用法：
    python tools/demand/write_back_spec.py <id> [<id> ...] [--write]
                                        [--root PATH] [--ai-root PATH] [--selftest]

铁律（交接文档 §4/§6/坑一/坑二）：
- 写回前备份当前 yaml 到 <ai-root>/spec-out/_yaml-before/（按版本另存）。
- 只替换 answers 和 gaps 块，保留块外字节。
- 非 na 答案必须带合法 verified_by（expect:<n> / test:<f>::<fn> / state:<rel>::<sym>）。
- 语义题（Q.term.*/Q.bound.*/Q.act.promise*/Q.act.reject*）禁止裸 expect:1，必须 state: 锚到具体行/符号。
- na 答案：JSON 里给 value="na" + na + by + 至少一条证据；写回 yaml 只落 {na,by}。
- 写后跑 verify_spec_out.check 与 gate_demand_qa --only；任一失败默认回滚备份。
- 完成状态另由 mark_queue_done.py 独立查验。
本脚本不做语义判断；锚点合法性只调门禁 resolve_anchor。
"""
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _demand_common import default_root, prepare, selftest_ok  # noqa: E402
import verify_spec_out  # noqa: E402
import write_back_safe as safe  # noqa: E402

SEMANTIC = ("Q.term.", "Q.bound.", "Q.act.promise", "Q.act.reject")
USAGE = """usage: write_back_spec.py <id> [<id> ...] [--write]
                         [--root PATH] [--ai-root PATH] [--selftest]"""


def load_gate(root):
    spec = importlib.util.spec_from_file_location(
        "gate_demand_qa", os.path.join(str(root), "scripts", "gate_demand_qa.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def evidence_precheck(data, root):
    """写前证据/结构预检，口径与 verify_spec_out 一致（不依赖 yaml 旧题集）。"""
    problems = []
    for qid, row in (data.get("answers") or {}).items():
        if not isinstance(row, dict):
            problems.append("%s: 不是对象" % qid)
            continue
        is_na = "na" in row
        if is_na:
            if not (str(row.get("na") or "").strip() and str(row.get("by") or "").strip()):
                problems.append("%s: na 答案缺 na/by" % qid)
        val = str(row.get("value") or "").strip()
        if not val:
            problems.append("%s: value 为空（na 题也请写 value=\"na\"）" % qid)
        evs = row.get("evidence")
        if evs in (None, [], {}):
            if not qid.startswith(SEMANTIC):
                problems.append("%s: 契约题/na 题没有证据" % qid)
            continue
        if isinstance(evs, dict):
            evs = [evs]
        if not isinstance(evs, list):
            problems.append("%s: evidence 不是数组" % qid)
            continue
        for ev in evs:
            if not isinstance(ev, dict):
                problems.append("%s: evidence 项不是对象" % qid)
                continue
            rel = str(ev.get("file") or "").replace("\\", "/")
            try:
                line = int(ev.get("line") or 0)
            except Exception:
                line = 0
            quote = str(ev.get("quote") or "")
            if not rel or line <= 0 or not quote.strip():
                problems.append("%s: evidence 字段不全 %r" % (qid, ev))
                continue
            if not rel.startswith("ai_new/"):
                problems.append("%s: file 应以 ai_new/ 开头：%s" % (qid, rel))
                continue
            ap = os.path.join(str(root), rel)
            if not os.path.isfile(ap):
                problems.append("%s: 文件不存在 %s" % (qid, rel))
                continue
            lines = io.open(ap, encoding="utf-8", errors="replace").read().split("\n")
            if not (1 <= line <= len(lines)):
                problems.append("%s: 行号越界 %s:%d（共 %d 行）" % (qid, rel, line, len(lines)))
                continue
            if quote.strip() not in lines[line - 1]:
                problems.append("%s: quote 未逐字命中 %s:%d「%s」"
                               % (qid, rel, line, quote.strip()[:30]))
    for d in data.get("drift") or []:
        if not isinstance(d, dict):
            problems.append("drift 项不是对象")
            continue
        for k in ("question", "promise", "impl"):
            if not str(d.get(k) or "").strip():
                problems.append("drift 缺 %s" % k)
        # drift 若给了源码位置，同样要求逐字命中（问题必须有据可查）
        rel = str(d.get("file") or "").replace("\\", "/")
        if rel:
            try:
                line = int(d.get("line") or 0)
            except Exception:
                line = 0
            quote = str(d.get("quote") or "")
            if not rel.startswith("ai_new/") or line <= 0 or not quote.strip():
                problems.append("drift 源码位置不全 %s:%s" % (rel, line))
            else:
                ap = os.path.join(str(root), rel)
                if not os.path.isfile(ap):
                    problems.append("drift 文件不存在 %s" % rel)
                else:
                    lines = io.open(ap, encoding="utf-8", errors="replace").read().split("\n")
                    if not (1 <= line <= len(lines)):
                        problems.append("drift 行号越界 %s:%d" % (rel, line))
                    elif quote.strip() not in lines[line - 1]:
                        problems.append("drift quote 未逐字命中 %s:%d「%s」" % (rel, line, quote.strip()[:30]))
    if data.get("gaps") is not None and not isinstance(data.get("gaps"), dict):
        problems.append("gaps 不是对象")
    return problems


def indent_block(text, n=2):
    return "".join((" " * n + ln if ln.strip() else ln) for ln in text.splitlines(True))


def record_drift(did, data, ai_root):
    """把本条的 drift 汇总进 <ai-root>/drift-ledger.json（问题台账，只追加不覆盖历史）。"""
    led_path = os.path.join(str(ai_root), "drift-ledger.json")
    previous = safe._snapshot(led_path)
    led = safe.checked_json(previous) if previous is not None else {}
    row = {"drift": data.get("drift") or [], "gaps": data.get("gaps") or {}}
    old = led.get(did)
    if isinstance(old, dict) and all(old.get(k) == v for k, v in row.items()):
        return
    if old is not None and old != row:
        row["previous"] = old
    led[did] = row
    safe.store_json(led_path, led, previous)


ANCHOR_FORMS = (
    "  三种可锚形态（三选一，参考值必须逐字存在）：\n"
    "    test:<用例文件>::<函数>       例 test:test_demand_closure_tickets.py::test_close_writes_status\n"
    "    state:<实现相对路径>::<符号>  例 state:ai_new/modules/agent_tickets/private/_pure.py::closed_at\n"
    "    quote:<文件路径>::<≥12字片段> 例 quote:docs/requirements.md::工单关闭后不可再追加消息")


def _explain_anchor(qid, vb, why):
    """把"锚点非法"翻成可执行动作：说清哪一类退化、换成什么、以及为什么不算证据。"""
    low = str(vb or "").strip().lower()
    if re.fullmatch(r"expect:\s*1", low):
        head = "单锚 expect:1 是退化锚点：只说明'第 1 组预期'，不证明任何字段/错误码/状态"
    elif low in ("expect:true", "expect:200", "status:200", "http:200", "expect:ok"):
        head = "万能断言：对全集为真，等于没断言（需求改了它也不会红）"
    elif vb.startswith("state:") and not vb.split("::")[-1].strip():
        head = "state 锚点符号为空：空 state 不构成证据"
    elif vb.startswith("state:") and ("demands/" in vb or "docs/" in vb):
        head = "自指锚点：锚到需求 yaml / docs 不是证据，必须锚实现文件或测试"
    else:
        head = "锚点不可解析：%s" % why
    return "%s 锚点非法 %s -> %s\n%s\n  禁止：把 expect:1 换个写法、锚到需求自身、删题、放宽判据" % (
        qid, vb, head, ANCHOR_FORMS)


def _write_one(gate, did, root, ai_root, write=False):
    dem = os.path.join(str(root), "ai_new/modules/agent_common/demand_engine/data/demands")
    out_dir = os.path.join(str(ai_root), "spec-out")
    bak = os.path.join(out_dir, "_yaml-before")
    ypath = os.path.join(dem, did + ".yaml")
    jpath = os.path.join(out_dir, did + ".json")
    if not os.path.isfile(jpath):
        return False, "缺产出文件 %s" % jpath
    data = safe.checked_json(Path(jpath).read_bytes())

    if data.get('demand', did) != did:
        raise safe.Refused('wrong-demand', did, exit_code=2)
    pre = evidence_precheck(data, root)
    if pre:
        return False, "写前预检失败：" + "; ".join(pre[:10])

    raw = Path(ypath).read_bytes()
    doc, dups = safe.load_strict(raw.decode())
    if dups:
        return False, "duplicate-key %s" % dups
    rec = gate.load_record(ypath) if data.get('answers') else doc
    for qid, row in (data.get("answers") or {}).items():
        if not isinstance(row, dict) or "na" in row:
            continue
        vb = str(row.get("verified_by") or "").strip()
        if not vb:
            return False, "%s 缺 verified_by" % qid
        why = gate.resolve_anchor(vb, rec)
        if why:
            return False, _explain_anchor(qid, vb, why)
        if qid.startswith(SEMANTIC) and vb.startswith("expect:"):
            return False, "%s 语义题禁止裸 expect 锚点（质量口径2），请用 state: 锚到具体行/符号" % qid

    updates = {}
    if data.get("answers"):
        updates["answers"] = data["answers"]  # 交给共用 plan 原样预检，不能提前投影丢失 gap
    if data.get("gaps"):
        updates["gaps"] = safe.merge_gaps((doc or {}).get("gaps"), data.get("gaps"))

    try:
        result = safe.write_one(ypath, updates, ("answers", "gaps"), write, bak, safe.sha_bytes(raw))
    except safe.Refused as exc:
        return False, "写回被拒（%s）：%s" % (exc.code, exc.detail)
    if not result["written"]:
        return True, "预演：将改动 %s（加 --write 才落盘）" % (result["edits"] or "无")

    problems, _warns, stat = verify_spec_out.check(did, root, ai_root)
    if problems:
        return False, "写后回查失败：" + "; ".join(problems[:8])

    p = subprocess.run([sys.executable, os.path.join(str(root), "scripts", "gate_demand_qa.py"),
                        "--only", did], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    counts = gate.parse_summary(p.stdout)
    # §8.4：只有门禁通过且 partial=0、unspecified=0 才允许继续（--mark 置 done 的硬门槛）。
    # partial 是「带剩余缺口」的形态，和 unspecified 同为未闭合，不许置 done。
    # counts 缺失（门禁输出异常/旧版）同样 fail-closed，不许置 done。
    gate_ok = (p.returncode == 0 and "GATE PASS" in p.stdout
               and counts is not None and counts["unspecified"] == 0
               and counts.get("partial", 0) == 0)
    if not gate_ok:
        # 原样报错：把门禁 stdout/stderr 直接透出，UNSPEC/PARTIAL 行不吞不改写
        if p.stdout:
            print(p.stdout, end="")
        if p.stderr:
            print(p.stderr, end="", file=sys.stderr)
        if counts is None:
            return False, "门禁输出缺 answered/partial/na/unspecified 四计数行，拒绝置 done"
        part_lines = [l for l in p.stdout.splitlines() if l.startswith("PARTIAL")]
        if counts.get("partial", 0) > 0:
            return False, "门禁未闭合 partial=%d（带剩余缺口），拒绝置 done：%s" % (
                counts["partial"], " | ".join(part_lines[:6]))
        unspec_lines = [l for l in p.stdout.splitlines() if l.startswith("UNSPEC")]
        return False, "门禁未闭合 unspecified=%d，拒绝置 done：%s" % (
            counts["unspecified"], " | ".join(unspec_lines[:6]))

    record_drift(did, data, ai_root)
    return True, "OK 答%d 证据%d 漂移%d 缺口%d" % (
        stat["答"], stat["证据"], stat["漂移"], stat["缺口"])


def selftest(root: Path, ai_root: Path) -> int:
    with tempfile.TemporaryDirectory(prefix="d10-write-back-") as td:
        tmp = Path(td)
        src = tmp / "ai_new" / "x.py"
        src.parent.mkdir(parents=True)
        src.write_text("def f():\n    return 1\n", encoding="utf-8", newline="\n")
        data = {"answers": {"Q.x": {"value": "v", "evidence": [
            {"file": "ai_new/x.py", "line": 2, "quote": "return 1"}]}}}
        assert evidence_precheck(data, tmp) == []
        bad = dict(data)
        bad["answers"] = {"Q.x": {"value": "v", "evidence": [
            {"file": "ai_new/missing.py", "line": 1, "quote": "x"}]}}
        assert evidence_precheck(bad, tmp)
        assert safe.merge_answers({}, {"Q.a": {"value": "x"}, "Q.b": {"na": "n", "by": "b"}}) == {
            "Q.a": {"value": "x"}, "Q.b": {"na": "n", "by": "b"}}
    return selftest_ok("write_back_spec", "证据预检与答案渲染")


@safe.transactional
def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    args, root, ai_root = prepare(argv, USAGE, selftest)
    safe.validate_cli(args, '--mark', '--keep-on-fail')
    ids = [a for a in args if not a.startswith("--")]
    mark = "--mark" in args
    keep = "--keep-on-fail" in args
    write = "--write" in args
    if mark or keep:
        print("拒绝绕过回滚或直接置 done，请使用 mark_queue_done.py 查验派单回执")
        return 2
    if not ids:
        print("usage: write_back_spec.py <id> [<id> ...]")
        return 2
    gate = load_gate(root)
    bad = 0
    for did in ids:
        ok, msg = _write_one(gate, did, root, ai_root, write)
        print(("[PASS] " if ok else "[FAIL] ") + did + "  " + msg, flush=True)
        if not ok:
            bad += 1
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
