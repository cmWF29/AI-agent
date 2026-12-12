# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_views_lib.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性需求答题/视图装配辅助，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""视图题的成套作答器：按每个视图自己的 view 区块填 37 题。

只做机械拼装：每个视图的区块、空态、可点目标、排序、签名指针都由调用方
（读 yaml 后的人工判断）给，函数不猜。
"""


def view_answers(*, key, heading, blocks, data, empty, click, target, guard,
                 sort="不适用：无可排序表格", bound="不适用：无可滚列表",
                 entry="左侧菜单进入", inp="视图无入参", unit="计数为个数与篇数；耗时为毫秒",
                 pending="无提交动作，不涉及等待态", state=None, owner_note=""):
    st = state or ("state:ai_new/modules/agent_common/demand_engine/data/demands/view-%s.yaml::%s"
                   % (key, "actions" if click != "只读展示，整页不可点" else "sections"))
    return {
        "Q.term.judge": ("区块可见 = 各数据源取数成功且有值；取不到即该区块空态", "expect:1"),
        "Q.term.same": ("as 是取数别名，与需求 id 不同物；同一个需求可被多处引用", "expect:1"),
        "Q.term.unit": (unit, "expect:1"),
        "Q.act.post": ("渲染 " + blocks, "expect:1"),
        "Q.act.hidden": ("无副作用：视图只声明区块，取数由各数据需求承担", "expect:1"),
        "Q.act.order": ("data 取数先于渲染；区块之间互不依赖可并行", "expect:1"),
        "Q.bound.input": (inp, "expect:1"),
        "Q.bound.list": (bound, "expect:1"),
        "Q.bound.sort": (sort, "expect:1"),
        "Q.data.shape": ("依赖 " + data + "；改名即断视图", "expect:1"),
        "Q.data.empty": ("空态文案写在 view 区块的 empty.text：" + empty, "expect:1"),
        "Q.data.encoding": ("UTF-8；时间由 when 格式化", "expect:1"),
        "Q.default.silent": ("折叠标题与文案默认值写在 view 区块，改文案不动代码", "expect:1"),
        "Q.default.conflict": ("无 config 默认参与渲染", "expect:1"),
        "Q.fail.codes": ("区块级失败：单个 data 失败只让该区块空态", "expect:1"),
        "Q.fail.surface": ("区块空态或错误态；不整页报错", "expect:1"),
        "Q.fail.silent": ("允许单区块静默空态；用户从空态文案发现缺失", "expect:1"),
        "Q.trig.entry": (entry, "expect:1"),
        "Q.auth.who": ("Web 视图，随站点登录态；无独立 token", "expect:1"),
        "Q.life.owner": ("views 面 owner" + owner_note, "expect:1"),
        "Q.life.retire": ("菜单合并或区块迁到别的视图时删除", "expect:1"),
        "Q.compat.rename": ("改 view.key 即断菜单与路由，不兼容", "expect:1"),
        "Q.consist.name": ("id view-%s ↔ view.key=%s ↔ heading「%s」" % (key, key, heading), "expect:1"),
        "Q.ui.text_source": ("文案写在需求 view 区块：heading/subheading/empty.text，不散在前端", "expect:1"),
        "Q.ui.title": ("是：heading「%s」+ crumb 面包屑" % heading, "expect:1"),
        "Q.ui.max_len": ("标题与统计 label 为短词，note 一句；超宽由前端省略号截断", "expect:1"),
        "Q.ui.truncate": ("超宽省略不换行；表格长列省略", "expect:1"),
        "Q.ui.empty": (empty, "expect:1"),
        "Q.ui.error": ("该区块显示错误/空态，其他区块照常渲染", "expect:1"),
        "Q.ui.numfmt": ("计数为整数；时间用 when 格式化；毫秒带 ms 后缀", "expect:1"),
        "Q.ui.i18n": ("否：中文单语", "expect:1"),
        "Q.ui.click": (click, "expect:1"),
        "Q.ui.target": (target, "expect:1"),
        "Q.ui.guard": (guard, "expect:1"),
        "Q.ui.pending": (pending, "expect:1"),
        "Q.ui.repeat": ("提交中重复点击被忽略", "expect:1"),
        "Q.ui.state": (st, "expect:1"),
    }
