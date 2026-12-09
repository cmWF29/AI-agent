"""生成 ARCHITECTURE.md 的事实块与模块职责表：数字与清单只从代码/清单里算，不手写。

用法：
    python3 scripts/gen_architecture_facts.py --write   # 重写文档里的两处生成区
    python3 scripts/gen_architecture_facts.py --check   # 与当前文档比对，不一致即红
    python3 scripts/gen_architecture_facts.py --self-test

生成区用标记圈定，改文档结构时只动标记之外的文字：
    <!-- ARCH-FACTS:BEGIN --> … <!-- ARCH-FACTS:END -->
    <!-- MODULE-TABLE:BEGIN --> … <!-- MODULE-TABLE:END -->
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULES = ROOT / "ai_new" / "modules"
DOC = ROOT / "ARCHITECTURE.md"
DESIGN = ROOT / "docs" / "design"
CHECKS = ROOT / "ai_new" / "modules" / "agent_test" / "data" / "checks.yaml"
DEMANDS = MODULES / "agent_common" / "demand_engine" / "data" / "demands"
PLATFORM = MODULES / "agent_common" / "api" / "data" / "platform-routes.yaml"
COVERAGE = ROOT / "scripts" / "coverage.json"

FACTS_BEGIN = "<!-- ARCH-FACTS:BEGIN -->"
FACTS_END = "<!-- ARCH-FACTS:END -->"
TABLE_BEGIN = "<!-- MODULE-TABLE:BEGIN -->"
TABLE_END = "<!-- MODULE-TABLE:END -->"
HEADS = ("模块数、启动模块、验收组、路由、需求：这一块由 `scripts/gen_architecture_facts.py` 生成，"
         "不接受手写数字")


def _groups():
    out = {}
    for g in sorted(p for p in MODULES.iterdir() if p.is_dir()):
        mods = sorted(m.name for m in g.iterdir()
                      if m.is_dir() and (m / "__init__.py").is_file() and not m.name.startswith("_"))
        if (g / "__init__.py").is_file():          # 组即模块（agent_test）
            mods = [g.name]
        out[g.name] = mods
    return out


def _init(group, module):
    """组即模块（agent_test）时 __init__.py 在组根，不在同名子目录里。"""
    p = MODULES / group / module / "__init__.py"
    return p if p.is_file() else MODULES / group / "__init__.py"


def _startup():
    names = []
    for g, mods in _groups().items():
        for m in mods:
            init = _init(g, m)
            if re.search(r"^def start\(", init.read_text(encoding="utf-8"), re.M):
                names.append("%s/%s" % (g, m))
    return sorted(names)


def _count(pattern, roots=None):
    n = 0
    for g, mods in _groups().items():
        for m in mods:
            n += len(re.findall(pattern, _init(g, m).read_text(encoding="utf-8")))
    return n


def facts():
    groups = _groups()
    total = sum(len(v) for k, v in groups.items() if k != "agent_test")
    checks = 0
    enabled = 0
    if CHECKS.is_file():
        text = CHECKS.read_text(encoding="utf-8")
        checks = len(re.findall(r"^\s*- id:", text, re.M))          # 含嵌套子用例
        top = len(re.findall(r"^- id:", text, re.M))                  # 顶层组（test_start 的执行单位）
        enabled = len(re.findall(r"^  enabled: true", text, re.M))
    demands = len(list(DEMANDS.glob("*.yaml"))) if DEMANDS.is_dir() else 0
    routes = _count(r"ctx\.api\.register\(")
    platform = 0
    if PLATFORM.is_file():
        text = PLATFORM.read_text(encoding="utf-8")
        platform = len(re.findall(r"^\s{2}[\w.\-]+:\s*$", text.split("routes:", 1)[-1], re.M))
    root_py = sorted(p.name for p in ROOT.glob("*.py"))
    cov = json.loads(COVERAGE.read_text(encoding="utf-8")) if COVERAGE.is_file() else {}
    rows = [
        ("公共能力模块数", "%d（agent_common）" % len(groups.get("agent_common", [])),
         "ai_new/modules/agent_common/*/__init__.py"),
        ("业务能力模块数", "%d（agent）" % len(groups.get("agent", [])),
         "ai_new/modules/agent/*/__init__.py"),
        ("运行时模块合计", "%d（不含评审者 agent_test）" % total, "上两行相加"),
        ("评审者", "%d（agent_test，组即模块）" % len(groups.get("agent_test", [])), "ai_new/modules/agent_test/"),
        ("启动阶段模块（导出 start）", "%d：%s" % (len(_startup()), "、".join(x.split("/")[-1] for x in _startup())),
         "各模块 __init__.py 是否导出 def start"),
        ("验收组", "%d 启用 / %d 顶层组 / %d 条（含子用例）" % (enabled, top, checks),
         "agent_test/data/checks.yaml"),
        ("需求条数", "%d" % demands, "demand_engine/data/demands/*.yaml"),
        ("注册路由条数", "%d（静态 `ctx.api.register(` 计数）" % routes, "各模块 __init__.py"),
        ("平台入口登记", "%d" % platform, "api/data/platform-routes.yaml"),
        ("根目录脚本", "%d：%s" % (len(root_py), "、".join(root_py)), "仓库根 *.py"),
        ("覆盖率口径", "行 %.1f%% / 分支 %.1f%% / 关键模块 %.1f%% / 改动行 %.1f%%"
         % (cov.get("line", 0), cov.get("branch", 0), cov.get("critical", 0), cov.get("changed_line", 0)),
         "scripts/coverage.json（唯一门槛来源）"),
    ]
    body = [FACTS_BEGIN, "", "> " + HEADS, "", "| 事实 | 值 | 来源 |", "| --- | --- | --- |"]
    body += ["| %s | %s | %s |" % r for r in rows]
    body += ["", FACTS_END]
    return "\n".join(body)


def _duty(group, module):
    doc = DESIGN / ("%s-%s.md" % (group, module))
    if doc.is_file():
        text = doc.read_text(encoding="utf-8")
        m = re.search(r"## 职责边界\n+(.+?)(?:\n\n|\Z)", text, re.S)
        if m:
            return " ".join(m.group(1).split())
    init = _init(group, module)
    doc_s = (init.read_text(encoding="utf-8").strip().splitlines() or [""])[0]
    return " ".join(doc_s.strip().strip('"').split()) or "（缺文档）"


def tables():
    groups = _groups()
    out = [TABLE_BEGIN, "",
           "> 本表由 `scripts/gen_architecture_facts.py --write` 生成：模块清单来自目录，"
           "职责一句来自 `docs/design/<组>-<模块>.md` 的“职责边界”首段。改职责先改设计文档。",
           ""]
    for g, title in (("agent_common", "agent_common（公共能力）"),
                     ("agent", "agent（业务能力）"),
                     ("agent_test", "agent_test（评审者）")):
        out += ["**%s**" % title, "", "| 模块 | 只负责 |", "| --- | --- |"]
        for mods in [groups.get(g, [])]:
            for m in mods:
                out.append("| %s | %s |" % (m, _duty(g, m)))
        out.append("")
    out += [TABLE_END]
    return "\n".join(out)


def render(text):
    if FACTS_BEGIN in text and FACTS_END in text:
        pre, rest = text.split(FACTS_BEGIN, 1)
        _, post = rest.split(FACTS_END, 1)
        text = pre + facts() + post
    if TABLE_BEGIN in text and TABLE_END in text:
        pre, rest = text.split(TABLE_BEGIN, 1)
        _, post = rest.split(TABLE_END, 1)
        text = pre + tables() + post
    return text


def problems(text=None):
    text = DOC.read_text(encoding="utf-8") if text is None else text
    out = []
    for name, marker in (("事实块", FACTS_BEGIN), ("模块表", TABLE_BEGIN)):
        if marker not in text:
            out.append("ARCHITECTURE.md 缺少生成区标记：%s" % name)
    if out:
        return out
    want = render(DOC.read_text(encoding="utf-8"))
    if want != DOC.read_text(encoding="utf-8"):
        out.append("ARCHITECTURE.md 生成区已过期：跑 `python3 scripts/gen_architecture_facts.py --write`")
    return out


def main(argv):
    if "--self-test" in argv:
        sample = "x\n" + FACTS_BEGIN + "\n| 事实 | 值 | 来源 |\n| a | 1 | b |\n" + FACTS_END + "\ny\n"
        try:
            caught = bool(problems(sample))
        except Exception:
            caught = True
        print("self-test: %s" % ("ok" if caught else "FAILED（陈旧生成区未被发现）"))
        return 0 if caught else 1
    if "--write" in argv:
        DOC.write_text(render(DOC.read_text(encoding="utf-8")), encoding="utf-8")
        print("已写入 ARCHITECTURE.md 生成区")
        return 0
    bad = problems()
    print("\n".join(bad) if bad else "架构文档事实块与代码一致")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
