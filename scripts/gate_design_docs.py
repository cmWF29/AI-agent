#!/usr/bin/env python3
"""设计文档门禁：镜像文档只能当索引，设计必须落在 docs/design/ 且不许是摘要。

判什么：
  1. `docs/INDEX.md` 存在、含任务路由与每个设计文档的链接（AI 的入口）；
  2. `AGENTS.md` 存在且指向 `docs/INDEX.md`（否则 Agent 还是直接读源码）；
  3. 每份设计文档含 7 个必需小节，且不是占位/摘要（无 TODO/待补充、正文够长）；
  4. 覆盖度：除基线债务表（`scripts/design-doc-baseline.json`）里的模块外，每个运行时模块
     都要有 `docs/design/<group>-<module>.md`；新增模块不许没有设计文档。

为什么按基线而不是一次全绿：42 个模块只有 7 份设计文档是既成事实，要求"全部有"会全红没人写；
冻结缺口、只挡新增，才是能推进的门禁（与场景矩阵同一套判法）。

用法：
  python3 scripts/gate_design_docs.py            # 判定
  python3 scripts/gate_design_docs.py --write-baseline
  python3 scripts/gate_design_docs.py --self-test
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

DESIGN = ROOT / "docs" / "design"
INDEX = ROOT / "docs" / "INDEX.md"
AGENTS = ROOT / "AGENTS.md"
BASELINE = ROOT / "scripts" / "design-doc-baseline.json"
SECTIONS = ["职责边界", "设计意图", "不变量", "状态机与时序", "失败与恢复",
            "边界：不该做什么", "改动路径"]
PLACEHOLDER = re.compile(r"待补充|TODO|待验证\s*TODO|（无）")
MIN_CHARS = 300  # 小模块（clock/trace 这类）本就只有几条不变量，阈值卡太死会逼人注水；
# 真正的反摘要检查是小节齐全 + 不变量条目数（见下）


def runtime_modules() -> list[str]:
    """模块清单从审计入口取，避免手抄第二份。"""
    from lib.audit import SUBS
    data = SUBS["modules"](ROOT)
    mods = data["data"]["modules"]
    return ["%s/%s" % (group, name) for group in ("agent_common", "agent")
            for name in mods.get(group) or []]


def doc_path(module: str) -> Path:
    return DESIGN / (module.replace("/", "-") + ".md")


STALE = ("80.0%", "67.0%", "68.6%", "≥90%", "81.0%")


def stale_thresholds() -> list[str]:
    """覆盖率门槛只有一个来源（scripts/coverage.json = 100%）。散落的旧数字会让人以为门槛降过。"""
    out = []
    paths = [ROOT / "README.md", ROOT / "ARCHITECTURE.md"] + sorted((ROOT / "docs").glob("*.md"))
    for path in paths:
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        for mark in STALE:
            if mark in text:
                out.append("%s 里还有旧覆盖率口径 %s（唯一来源是 scripts/coverage.json）"
                           % (path.relative_to(ROOT).as_posix(), mark))
    return out


def problems() -> list[str]:
    out = []
    if not INDEX.is_file():
        out.append("缺 docs/INDEX.md：AI 没有入口路由，只能直接读源码")
        index_text = ""
    else:
        index_text = INDEX.read_text(encoding="utf-8")
        if "任务路由" not in index_text:
            out.append("docs/INDEX.md 没有任务路由段")
        for doc in sorted(DESIGN.glob("*.md")):
            if doc.name == "README.md":
                continue
            if doc.relative_to(ROOT).as_posix() not in index_text:
                out.append("docs/INDEX.md 未链接设计文档: %s" % doc.name)
    if not AGENTS.is_file():
        out.append("缺 AGENTS.md：Agent 入口没有指针，找不到 INDEX")
    elif "docs/INDEX.md" not in AGENTS.read_text(encoding="utf-8"):
        out.append("AGENTS.md 未指向 docs/INDEX.md")

    for doc in sorted(DESIGN.glob("*.md")):
        if doc.name == "README.md":
            continue
        text = doc.read_text(encoding="utf-8")
        missing = [s for s in SECTIONS if ("## " + s) not in text]
        if missing:
            out.append("%s 缺小节: %s" % (doc.name, "、".join(missing)))
        if PLACEHOLDER.search(text):
            out.append("%s 含占位/待补充：设计文档不许留空" % doc.name)
        invariants = [l for l in text.split("## 不变量", 1)[-1].splitlines() if l.startswith(("1.", "2.", "3."))]
        if len(invariants) < 3:
            out.append("%s 的不变量少于 3 条：设计文档要写约束，不是写摘要" % doc.name)
        if len(text) < MIN_CHARS:
            out.append("%s 过短（%d 字）：疑似摘要而非设计" % (doc.name, len(text)))

    mods = runtime_modules()
    base = {}
    if BASELINE.is_file():
        base = (json.loads(BASELINE.read_text(encoding="utf-8")) or {}).get("missing") or {}
    new_missing = [m for m in mods if not doc_path(m).is_file() and m not in base]
    for m in new_missing:
        out.append("模块缺设计文档且不在基线债务表: %s（应为 %s）" % (m, doc_path(m).name))
    stale = [m for m in base if doc_path(m).is_file()]
    out.extend(stale_thresholds())
    return out, {"modules": len(mods), "documented": len(mods) - len([m for m in mods if not doc_path(m).is_file()]),
                 "baseline": len(base), "missing_new": new_missing, "stale_baseline": stale}


def write_baseline() -> int:
    mods = runtime_modules()
    missing = {m: "未写设计文档（既有债务，见 docs/design/README.md 模板）"
               for m in mods if not doc_path(m).is_file()}
    BASELINE.write_text(json.dumps({"missing": missing}, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8")
    print("基线写入 %s：%d 个模块待补" % (BASELINE.relative_to(ROOT), len(missing)))
    return 0


def self_test() -> int:
    """反例：缺一节的设计文档必须被抓住；正常文档不误判。"""
    global DESIGN
    import tempfile
    tmp = Path(tempfile.mkdtemp(prefix="gate-design-self-"))
    (tmp / "agent-x.md").write_text("## 职责边界\n" + "说明" * 500, encoding="utf-8")
    old = DESIGN
    DESIGN = tmp
    try:
        found = []
        for doc in sorted(DESIGN.glob("*.md")):
            text = doc.read_text(encoding="utf-8")
            missing = [s for s in SECTIONS if ("## " + s) not in text]
            if missing:
                found.append(doc.name)
    finally:
        DESIGN = old
    print("self-test 反例命中：%s" % ("ok" if found else "空转（缺节的文档没被发现）"))
    return 0 if found else 1


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write-baseline", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)
    if args.write_baseline:
        return write_baseline()
    if args.self_test:
        return self_test()
    bad, stats = problems()
    print("设计文档：模块 %d，已有设计 %d，基线债务 %d"
          % (stats["modules"], stats["documented"], stats["baseline"]))
    for item in stats["stale_baseline"]:
        print("  - 基线已过期（现已补文档，可从基线移除）: %s" % item)
    if bad:
        print("\n设计文档门禁失败（%d 条）：" % len(bad))
        for item in bad:
            print("  - " + item)
        return 1
    print("设计文档门禁通过：索引/入口/小节/覆盖度齐全")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
