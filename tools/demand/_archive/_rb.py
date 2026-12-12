# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_rb.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性需求答题/视图装配辅助，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""通用读需求 22 题装配：只填本需求特有的事实，其余给统一口径。"""

E = "expect:1"


def rb(*, judge, same, post, shape, empty, codes, entry, consist, owner,
       unit="无计数单位；时间为 ISO8601", order="读盘 → 纯函数成形 → 返回", inp="无必填入参",
       lst="全量返回，不截断", sort="顺序 = walk 枚举序，不承诺稳定",
       hidden="无副作用：只读盘再成形", silent="不吞异常", auth="对外 API；HTTP 需 token",
       over=None):
    d = {
        "Q.term.judge": (judge, E),
        "Q.term.same": (same, E),
        "Q.term.unit": (unit, E),
        "Q.act.post": (post, E),
        "Q.act.hidden": (hidden, E),
        "Q.act.order": (order, E),
        "Q.bound.input": (inp, E),
        "Q.bound.list": (lst, E),
        "Q.bound.sort": (sort, E),
        "Q.data.shape": (shape, E),
        "Q.data.empty": (empty, E),
        "Q.data.encoding": ("UTF-8；时间 ISO8601", E),
        "Q.default.silent": ("无默认参数", E),
        "Q.default.conflict": ("无 config 项", E),
        "Q.fail.codes": (codes, E),
        "Q.fail.silent": (silent, E),
        "Q.trig.entry": (entry, E),
        "Q.auth.who": (auth, E),
        "Q.life.owner": (owner + " 模块 owner", E),
        "Q.life.retire": ("该口径并入相邻需求时删除", E),
        "Q.compat.rename": ("改返回键断视图与调用方，不兼容", E),
        "Q.consist.name": (consist, E),
    }
    d.update(over or {})
    return d
