# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_docsync_test.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""gate_docsync 语义化实测（不依赖 git 基线）：
A 改源码、文档不动          → stale-body（正文 != 按当前源码渲染的正文）
B 改源码 + 只把 hash 改成新值 → stale-body（手改 hash 无法让正文变新）
C 改源码 + 正文真改了、并追加语义补充 → 通过（生成块一致，允许追加）
D 全还原                      → 0 问题
"""
import re
import sys
import pathlib

ROOT = pathlib.Path("E:/AI/hive-ai")
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "lib"))
import gen_docs  # noqa: E402
import gate_docsync  # noqa: E402

REL = "ai_new/modules/agent_common/trace/__init__.py"
src = ROOT / REL
doc = gen_docs._doc_path(ROOT, REL)
orig_src = src.read_text(encoding="utf-8")
orig_doc = doc.read_text(encoding="utf-8")
OLD = '"""链路追踪模块：开/关 span 与按 trace 查询。'
NEW_SRC = orig_src.replace(
    OLD, '"""链路追踪模块：开/关 span 与按 trace 查询（setup 返回句柄或 None）。')


def run(tag: str) -> None:
    res = gate_docsync.scan(ROOT)
    hits = [p for p in res["problems"] if p["file"] == REL]
    print("[%s] kinds=%s" % (tag, [p["kind"] for p in hits]))
    for p in hits[:1]:
        print(gate_docsync.format_problem(p))
    print()


try:
    src.write_text(NEW_SRC, encoding="utf-8")
    run("A 改源码、文档不动")

    digest = gen_docs._sha256(NEW_SRC.encode("utf-8"))
    doc.write_text(re.sub(r"(?m)^hash: .*$", "hash: " + digest, orig_doc, count=1), encoding="utf-8")
    run("B 只把 hash 改成新值")

    prev = gen_docs.parse_doc(orig_doc) or {}
    body = gen_docs.render_doc(REL, "py", NEW_SRC, prev)
    body = re.sub(r"(?m)^hash: .*$", "hash: " + digest, body, count=1)
    body += "\n## 语义补充\n\nsetup(ctx) 返回追踪句柄；内部返回 None 时对外统一为 None。\n"
    doc.write_text(body, encoding="utf-8")
    run("C 正文按新语义重写并追加补充")
finally:
    src.write_text(orig_src, encoding="utf-8")
    doc.write_text(orig_doc, encoding="utf-8")
    res = gate_docsync.scan(ROOT)
    print("[D 还原后] 该文件问题数 =", len([p for p in res["problems"] if p["file"] == REL]))
