# -*- coding: utf-8 -*-
"""门禁报错的统一语义格式。

一条门禁红，必须回答四件事（缺一条就是废话）：

  ✗ <对象> — <一句话说清坏在哪>
    为什么：<语义上的原因，不是"校验失败">
    证据：<具体位置/符号/数值>
    怎么做：<可执行动作，指到文件与段落>
    禁止：<明确列出会被拒绝的敷衍做法>

用法：
    from gate_semantics import problem
    print(problem("docs/code/x.py.md", "源码已改，镜像文档正文没跟上",
                  why="...", evidence=["..."], do="...", forbid="..."))
"""
from __future__ import annotations

from typing import Iterable


def problem(what: str, why: str, *, evidence: Iterable[str] = (),
            do: str, forbid: str) -> str:
    lines = ["✗ " + what, "  为什么：" + why]
    for e in evidence:
        lines.append("  证据：" + str(e))
    lines.append("  怎么做：" + do)
    lines.append("  禁止：" + forbid)
    return "\n".join(lines)


def short(what: str, why: str, *, do: str, forbid: str) -> str:
    """一行版：适合需要紧凑输出的门禁（汇总日志里仍保留语义与禁止项）。"""
    return "✗ %s｜%s｜怎么做：%s｜禁止：%s" % (what, why, do, forbid)
