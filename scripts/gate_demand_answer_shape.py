#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""需求答案可改动性门禁（D26）：值 / 覆盖链 / 受影响面，三要素缺一即红。

为什么单列一道门禁：Q.default.explicit 与 Q.plat.* 问的是「这个默认值/部署假设改了会碰到谁」。
只写「有默认值」「单点权威」不构成答案——改的时候没人知道自己踩了哪条需求，
所以答案必须同时给出值、覆盖链、受影响面三样，缺任一样就是不可改动。

用法：
  python scripts/gate_demand_answer_shape.py                  # 默认扫 ../spec-out/_mech
  python scripts/gate_demand_answer_shape.py --dir <澄清产物目录>
  python scripts/gate_demand_answer_shape.py --selftest        # 自测：一正一反

退出码：0 = 全绿；1 = 有缺要素；2 = 参数/数据错误。
"""
from __future__ import annotations

import argparse
import io
import json
import os
import sys
import tempfile

DEM = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   "ai_new", "modules", "agent_common", "demand_engine", "data", "demands")
DEFAULT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                           "spec-out", "_mech")

# 需要三要素的题：默认值显式化 + 五个部署端维度
SHAPED = ("Q.default.explicit", "Q.plat.")
COVER = ("覆盖链", ">", "＞")
IMPACT = ("受影响", "受影响面")


def needs_shape(qid: str) -> bool:
    return qid.startswith(SHAPED)


def judge(qid: str, value: str) -> list[str]:
    """返回缺的要素名列表；空列表=合格。"""
    v = (value or "").strip()
    lack = []
    if not v:
        lack.append("值")
    if not any(k in v for k in COVER):
        lack.append("覆盖链")
    if not any(k in v for k in IMPACT):
        lack.append("受影响面")
    return lack


def scan(dirpath: str) -> tuple[list[str], list[str]]:
    reds, checked = [], []
    if not os.path.isdir(dirpath):
        print("✗ 澄清产物目录不存在：%s" % dirpath)
        print("  怎么做：先跑 scripts/gate_demand_qa.py --clarify --clarify-dir <目录> 产出 clarify.json")
        return reds, checked
    for name in sorted(os.listdir(dirpath)):
        if not name.endswith(".clarify.json"):
            continue
        did = name[: -len(".clarify.json")]
        try:
            doc = json.load(io.open(os.path.join(dirpath, name), encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            reds.append("%s: clarify.json 解析失败：%s" % (did, exc))
            continue
        answers = doc.get("answers") or {}
        for qid, ans in answers.items():
            if not needs_shape(qid):
                continue
            if not isinstance(ans, dict):
                continue
            if str(ans.get("value")) in ("na", "unknown"):
                continue
            lack = judge(qid, str(ans.get("value") or ""))
            checked.append("%s %s" % (did, qid))
            if lack:
                reds.append("%s %s 缺要素：%s" % (did, qid, "、".join(lack)))
    return reds, checked


def _selftest() -> int:
    good = ("Python → 3.13 下限 → 无上限 → 更高版本允许 → 不满足时启动即失败 → "
            "依据 平台契约；覆盖链 调用方 > 配置 > 平台令牌 > 代码兜底；受影响面 view-ops、tools-install")
    bad = "Python 3 即可，跨平台"
    ok = judge("Q.dep.runtime", good) == [] and judge("Q.plat.os", bad) != []
    # 目录级一正一反
    tmp = tempfile.mkdtemp(prefix="shape-明-")
    io.open(os.path.join(tmp, "a.clarify.json"), "w", encoding="utf-8").write(
        json.dumps({"demand": "a", "answers": {"Q.default.explicit": {"value": good}}}, ensure_ascii=False))
    reds, checked = scan(tmp)
    if reds or not checked:
        ok = False
    io.open(os.path.join(tmp, "b.clarify.json"), "w", encoding="utf-8").write(
        json.dumps({"demand": "b", "answers": {"Q.plat.os": {"value": bad}}}, ensure_ascii=False))
    reds2, _ = scan(tmp)
    if not reds2:
        ok = False
    print("selftest %s（正例无缺要素 / 反例被拦 / 目录级各一例）" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="答案可改动性：值 / 覆盖链 / 受影响面")
    ap.add_argument("--dir", default=DEFAULT_DIR, help="澄清产物目录")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    if args.selftest:
        return _selftest()
    reds, checked = scan(args.dir)
    print("* 检查 %d 条形状题答案（目录 %s）" % (len(checked), args.dir))
    for r in reds:
        print("  ✗ " + r)
    if reds:
        print("✗ 可改动性门禁红：%d 条答案缺「值 / 覆盖链 / 受影响面」" % len(reds))
        print("  为什么：缺要素的答案改动时没人知道会碰到谁，等于不可改动")
        print("  怎么做：补成「<字段> → 默认 <值> → 依据 <…> → 覆盖链 <a > b > c> → 受影响面 <需求 id 列表 / 用例>」")
        return 1
    print("✓ 可改动性门禁绿：%d 条形状题答案三要素齐备" % len(checked))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
