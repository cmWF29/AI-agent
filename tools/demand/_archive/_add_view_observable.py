# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_add_view_observable.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性题库增量写入，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""给 3 条视图需求补 what.observable：每个可见元素写成「槽位 + 尺寸档 + 形态」的可断言句子，
另给一个元素写 mobile / desktop 两行矩阵。幂等：已含 observable 的跳过。"""
import io
import os

DEM = r"E:/AI/hive-ai/ai_new/modules/agent_common/demand_engine/data/demands"
SRC = "# 来源: 平台约定 依据：platform-ui-contract 几何令牌 + 设计系统一致性"
OLD = "  unspecified: [observable, forbidden, inputs, errors, nfr]"

BLOCKS = {
    "view-projects-list": """  observable:
  - '标题「项目」：槽位 页头主区 · 第 1 位 · 左对齐 · 间距 16；尺寸 desktop 行高 24 单行 / mobile 行高 20 单行；形态 纯文本 · 无图标 · 无容器（不适用圆角）。'  # SRC
  - '动作「＋ 新建项目」：槽位 页头主区右侧控件位 · 第 1 位 · 右对齐 · 与标题间距 desktop 16 / mobile 12；尺寸 desktop 高 32、宽 ≥ 96 / mobile 高 44 且命中区 ≥ 44×44；形态 填充主色按钮 · 圆角 8 · 字符图标 ＋。'  # SRC
  - '统计行（项目 / 工单 / 已归档）：槽位 主区第 1 段 · 顺序 项目→工单→已归档 · 左对齐 · 间距 8；尺寸 desktop 12 列栅格各占 4 列 / mobile 单列三行等高 48；形态 纯文本指标 · 无边框 · 无卡片容器。'  # SRC
  - '项目卡片：槽位 主区「进行中」段内 · 按 tree.items 顺序 · 左对齐 · 卡片间距 16；尺寸 desktop 12 列栅格每行 3 张（各 4 列）/ mobile 单列每行 1 张；形态 卡片容器 · 圆角 12 · 边框 1px 描边 · 整块可点且命中区等于卡片边界。'  # SRC
  - '已归档徽标：槽位 卡片标题行 · 第 2 位 · 右对齐 · 与标题间距 4；尺寸 desktop 高 20 / mobile 高 20（不可点，不受 44 最小触控约束）；形态 徽标 · 圆角 full · 无边框 · 纯文本「已归档」。'  # SRC
  - '溢出与层级：卡片标题与 meta 一律单行省略（尾部 …）；卡片内不出现横向滚动；页面纵向滚动只发生在主区一层，浮层（新建项目对话框）永远盖在卡片之上。'  # SRC
  - '端覆盖：mobile 与 desktop 均覆盖（menu.mobile=true 且底部 tab 第 1 位）；不支持的一端无。'  # SRC
  - '端矩阵（项目卡片一行，只写与基线不同的项）：mobile → 槽位 单列第 n 张 / 尺寸档 通栏 × 高 88 / 形态 卡片 圆角 12 / 命中区 等于卡片；desktop → 槽位 三列第 n 张 / 尺寸档 4 列 × 高 96 / 形态 卡片 圆角 12 hover 抬升 1px / 命中区 等于卡片。'  # SRC
  - '跨端一致性：同一张卡片两端的可点结果与跳转目标一致，权限与可见性一致（不按端隐藏字段）；差异仅限上一条矩阵声明的槽位与尺寸。'  # SRC
  unspecified: [forbidden, inputs, errors, nfr]""".replace("# SRC", SRC),

    "view-ops": """  observable:
  - '标题「运维」与副标题「运行记录只读，扫描手动触发」：槽位 页头主区 · 第 1 位（标题）与第 2 位（副标题）· 左对齐 · 间距 4；尺寸 desktop 24 / 16 · mobile 20 / 14，均单行；形态 纯文本 · 无图标 · 无容器。'  # SRC
  - '动作「扫停滞」与「导出数据」：槽位 页头主区右侧控件位 · 顺序 扫停滞第 1 位、导出数据第 2 位 · 右对齐 · 按钮间距 8；尺寸 desktop 高 32 / mobile 高 44 且命中区 ≥ 44×44；形态 扫停滞为填充主色按钮、导出数据为描边次按钮 · 圆角 8。'  # SRC
  - '统计行（overview）：槽位 主区第 1 段 · 左对齐 · 间距 8；尺寸 desktop 12 列栅格每行 3 项 / mobile 单列每行 1 项；形态 纯文本指标 · 无卡片。'  # SRC
  - '导出表单（ops.export）：槽位 浮层层 · 屏幕居中 · 与背景遮罩间距 0；尺寸 desktop 宽 480 高自适应 / mobile 通栏 × 高自适应；形态 对话框 · 圆角 12 · 1px 描边 · 遮罩盖住主区全部内容且遮罩层不可滚动。'  # SRC
  - '日志区块（logs）：槽位 主区第 3 段 · 左对齐 · 间距 16；尺寸 desktop 通栏 / mobile 通栏；形态 卡片容器 · 圆角 12；内容多行 2 行截断，滚动发生在区块自身一层，页面不再嵌套滚动。'  # SRC
  - '端覆盖：mobile 与 desktop 均覆盖（menu.mobile=true）；不支持的一端无。'  # SRC
  - '端矩阵（导出表单一行，只写与基线不同的项）：mobile → 槽位 浮层全屏底部抽屉 / 尺寸档 通栏 × 高自适应 / 形态 抽屉 圆角 12（上圆角）/ 命中区 关闭按钮 ≥ 44×44；desktop → 槽位 浮层居中 / 尺寸档 宽 480 × 高自适应 / 形态 对话框 圆角 12 / 命中区 关闭按钮 32×32 且 hover 可见。'  # SRC
  - '跨端一致性：扫描与导出两端提交的后端调用与结果一致（同一 demand、同一 params）；只读语义两端一致，不存在一端隐藏「扫停滞」。'  # SRC
  unspecified: [forbidden, inputs, errors, nfr]""".replace("# SRC", SRC),

    "view-cloud": """  observable:
  - '标题「云端资料库」与副标题：槽位 页头主区 · 标题第 1 位、副标题第 2 位 · 左对齐 · 间距 4；尺寸 desktop 24 / 16 · mobile 20 / 14；副标题 desktop 单行、mobile 2 行截断；形态 纯文本 · 无容器。'  # SRC
  - '会话区（chat / config）：槽位 主区单列通栏 · 第 1 段 · 左对齐 · 间距 16；尺寸 desktop 通栏（最大宽 960 居中）/ mobile 通栏；形态 卡片容器 · 圆角 12 · 无边框 · 消息气泡圆角 12、对方左对齐、本人右对齐。'  # SRC
  - '输入框：槽位 会话区底部 · 第 1 位 · 左对齐 · 与消息区间距 12；尺寸 desktop 高 44 / mobile 高 44 且命中区 ≥ 44×44；形态 输入容器 · 圆角 8 · 1px 描边 · 获得焦点时描边变主色（键盘焦点与鼠标焦点同一样式）。'  # SRC
  - '空态文案「说说要接哪种云端、端点和同步范围」：槽位 会话区中央 · 居中 · 间距 16；尺寸 desktop 宽 ≤ 480 / mobile 通栏；形态 纯文本 · 次要色 · 无容器。'  # SRC
  - '长消息：单条消息超过 2 行按 2 行截断并给「展开」；会话区自身纵向滚动一层，页面不滚动；浮层（若有）永远在最上。'  # SRC
  - '端覆盖：mobile 与 desktop 均覆盖（menu.mobile=true）；不支持的一端无。'  # SRC
  - '端矩阵（输入框一行，只写与基线不同的项）：mobile → 槽位 会话区底部通栏 / 尺寸档 通栏 × 高 44 / 形态 输入容器 圆角 8 / 命中区 ≥ 44×44、发送按钮 44×44；desktop → 槽位 会话区底部（最大宽 960 内）/ 尺寸档 通栏 × 高 44 / 形态 输入容器 圆角 8 hover 描边加深 / 命中区 发送按钮 32×32 且 hover 可见。'  # SRC
  - '跨端一致性：同一消息两端可见范围一致（hide_roles: [system] 两端都隐藏），凭证在两端的任何视图与接口返回里都不出现；差异仅限上一条矩阵声明的槽位与尺寸。'  # SRC
  unspecified: [forbidden, inputs, errors, nfr]""".replace("# SRC", SRC),
}

for did, block in BLOCKS.items():
    p = os.path.join(DEM, did + ".yaml")
    txt = io.open(p, encoding="utf-8").read()
    if "\n  observable:" in txt:
        print("skip(已有 observable)", did)
        continue
    if OLD not in txt:
        print("锚点缺失", did)
        continue
    io.open(p, "w", encoding="utf-8", newline="\n").write(txt.replace(OLD, block, 1))
    print("补写完成", did)
