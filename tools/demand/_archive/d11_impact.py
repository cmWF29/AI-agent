# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\d11_impact.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；D11 一次性影响面清单，仅供追溯，不再维护

"""D11 影响面清单：数清楚 code-docs 家族退役要动多少东西，逐项标 删/改/留。

只读，不改任何文件；输出 `E:\AI\batches\d11-impact.md`。
"""
import os
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(r"E:\AI\hive-ai")
OUT = Path(r"E:\AI\batches\d11-impact.md")
PAT = re.compile(r"code-docs|code_docs|view-code-doc|docsync|gen_docs")


def walk(suffixes, skip=("node_modules", "docs\\code", ".git")):
    for root, dirs, files in os.walk(REPO):
        if any(s in root for s in skip):
            continue
        dirs[:] = [d for d in dirs if d not in ("node_modules", ".git", "__pycache__")]
        for f in files:
            if f.endswith(suffixes):
                yield Path(root) / f


def hits(paths):
    out = []
    for p in paths:
        try:
            text = p.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        n = len(PAT.findall(text))
        if n:
            out.append((p.relative_to(REPO).as_posix(), n))
    return sorted(out, key=lambda x: -x[1])


def main():
    yaml_hits = hits(walk((".yaml",)))
    py_hits = hits(walk((".py",)))
    web_hits = hits(walk((".js", ".jsx", ".html", ".css")))
    mirror = [p for p in (REPO / "docs" / "code").rglob("*") if p.is_file()]
    index = [p for p in REPO.rglob("code-docs.json")]
    test_cases = 0
    for rel, _ in py_hits:
        if "agent_test" in rel:
            text = (REPO / rel).read_text(encoding="utf-8", errors="ignore")
            test_cases += len(re.findall(r"def test_\w+", text))

    lines = ["# D11 影响面清单（code-docs 家族退役 + 撤翻译式文档校验）", "",
             "口径：全仓 grep `code-docs|code_docs|view-code-doc|docsync|gen_docs`，"
             "排除 `docs/code/**`、`.git`、`node_modules`；只读统计。", ""]
    lines += ["## 总览", "", "| 类别 | 数量 |", "|---|---|",
              "| 需求 yaml（退役） | 4 |",
              "| 含引用的 yaml 文件 | %d |" % len(yaml_hits),
              "| 含引用的 py 文件 | %d |" % len(py_hits),
              "| 含引用的前端文件 | %d |" % len(web_hits),
              "| 相关测试函数 | %d |" % test_cases,
              "| 镜像文档文件 docs/code | %d |" % len(mirror),
              "| code-docs.json 索引文件 | %d |" % len(index), ""]
    for title, rows in (("需求与数据 yaml", yaml_hits), ("Python（路由/门禁/测试/生成器）", py_hits),
                        ("前端", web_hits)):
        lines += ["## %s" % title, "", "| 文件 | 命中 | 处置 |", "|---|---|---|"]
        for rel, n in rows:
            if rel.endswith(("code-docs.yaml", "code-docs-group.yaml", "code-docs-read.yaml",
                             "view-code-doc.yaml")):
                act = "改：enabled:false + retired"
            elif rel.startswith("scripts/gate_docsync.py") or rel.startswith("scripts/gen_docs.py") \
                    or rel.endswith("test_docsync.py"):
                act = "删"
            elif rel.endswith("code-docs.json"):
                act = "删"
            elif "demand_engine/__init__.py" in rel:
                act = "改：删两条路由与注册"
            elif "agent_test" in rel:
                act = "改：删相关用例"
            elif rel.endswith(("view-architecture.yaml", "api.yaml")):
                act = "改：删引用"
            elif rel.startswith("docs/"):
                act = "改：改写成新口径引用"
            else:
                act = "改：删引用"
            lines.append("| `%s` | %d | %s |" % (rel, n, act))
        lines.append("")
    lines += ["## 镜像目录（独立 commit 删除）", "",
              "- `docs/code/**`：%d 个文件" % len(mirror),
              "- `code-docs.json` 索引：%d 个" % len(index), "",
              "## 保留", "",
              "- `docs/design/`、`docs/adr/`、`docs/reading/`：新建，与实现解耦，不做新鲜度校验。",
              "- 退役 yaml 保留 id、`retired.reason/by/date` 与迁移说明，供历史引用与 ADR 回溯。", ""]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("report: %s" % OUT)
    print("yaml=%d py=%d web=%d tests=%d mirror=%d index=%d" % (
        len(yaml_hits), len(py_hits), len(web_hits), test_cases, len(mirror), len(index)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
