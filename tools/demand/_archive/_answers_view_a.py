# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_answers_view_a.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性答案源脚本，历史产物已落盘，核心流程见 demand_questions.py / merge_spec.py / write_back_spec.py

# -*- coding: utf-8 -*-
"""view 批次 A：arch / architecture / artifacts / click-machine / cloud-info / cloud / code-doc / forms。"""

import sys

sys.path.insert(0, r"E:/AI")
from _apply_answers import apply  # noqa: E402
from _views_lib import view_answers  # noqa: E402

A = view_answers(
    key="arch", heading="需求契约",
    blocks="流程说明 map、需求清单表（前 40，偏差非 0 靠前）、隐藏参数表、需求树、路由表（前 40）",
    data="data.mf.items / data.mf.groups / data.api.items / data.params.rows",
    empty="暂无需求 / 暂无参数登记 / 暂无路由",
    click="需求树可展开折叠，清单行不跳页",
    target="原地展开收起，不下钻",
    guard="节点无子项时不可展开",
    sort="清单按偏差非 0 优先，其余保持声明序",
    bound="需求清单与路由表各截前 40，count_note 告知总数与全量脚本",
)

B = view_answers(
    key="architecture", heading="架构",
    blocks="生成口径说明 map、源码文档树（同屏源码与镜像）",
    data="data.docs.groups",
    empty="暂无源码文档索引；先跑 scripts/gen_docs.py",
    click="树节点可展开；叶子点开进 code-doc 页",
    target="展开或跳 view-code-doc",
    guard="无文档的源码节点不可点",
)

C = view_answers(
    key="artifacts", heading="文档",
    blocks="统计格 + 交付件树（按归属分组）",
    data="idx.tree / idx.counts",
    empty="流程产出的交付件与非交付件会留档到这里。",
    click="树可展开，叶子可点开查看",
    target="展开分组或打开文件详情",
    guard="空分组不可展开",
)

D = view_answers(
    key="click-machine", heading="点击状态机",
    blocks="统计、页面清单、跳转关系、页内元素、页表、控件表、状态 DAG、控件种类、状态机",
    data="machine（页面/路由/元素/控件/状态）",
    empty="无空态：全部是静态清单",
    click="页表行与状态 DAG 节点可点",
    target="定位到对应控件与状态",
    guard="清单里没有的控件不可点",
    pending="静态展示，无等待态",
)

E = view_answers(
    key="cloud-info", heading="配置信息",
    blocks="空态引导、当前 profile、最近同步、配置变更审计表",
    data="status.profile / status.last_run / data.audit.items",
    empty="在「云端资料库」和配置者对话，告诉它端点、目录与同步范围；配置成功后这里会显示 profile 与同步结果。",
    click="顶部「对话」按钮可点；审计行与 kv 不可点",
    target="返回云端资料库对话页",
    guard="无 profile 时仍可对话，但同步信息显示为空",
    pending="页面跳转即时，无等待态",
)

F = view_answers(
    key="cloud", heading="云端资料库",
    blocks="配置者聊天区 + 输入框 + 成员条",
    data="config（会话视图）/ members（成员两项）",
    empty="说说要接哪种云端、端点和同步范围",
    click="输入框可发消息；成员条不可点",
    target="发消息进会话，由配置者回复并落 profile",
    guard="输入为空时发送键不可用",
    pending="发送中禁用发送键并显示进行中",
    entry="左侧菜单「云端资料库」进入",
    unit="无计数单位；消息时间 ISO8601",
    bound="聊天流默认回最近若干条，更早的走归档读取",
)

G = view_answers(
    key="code-doc", heading="{route.path}",
    blocks="索引信息 kv、源码栏、docs/code 镜像栏",
    data="file / file.source_text / file.doc_text",
    empty="无空态：路径来自生成器索引，取不到即该栏空",
    click="只读展示，整页不可点",
    target="无下钻",
    guard="无",
    entry="从「架构」树点进来",
    unit="无计数单位；行号与字节数为整数",
    bound="不适用：单文件全文",
)

H = view_answers(
    key="forms", heading="表单声明",
    blocks="六张表单：新建项目、重命名项目、配置项目路径、新建工单、结单、修改密码",
    data="forms[].fields 与 submit.demand",
    empty="无空态：表单是声明，不取数",
    click="提交按钮可点；输入框可编辑",
    target="提交对应 demand（project.new / project.rename / project.path / ticket.new / ticket.close / auth.change）",
    guard="必填项为空时提交键不可用",
    pending="提交中按钮禁用并显示进行中",
    entry="各页面右上角动作按钮弹层进入",
    unit="无计数单位",
    bound="不适用",
    state="state:ai_new/modules/agent_common/demand_engine/data/demands/view-forms.yaml::forms",
)

for name, ans in [
    ("view-arch", A), ("view-architecture", B), ("view-artifacts", C),
    ("view-click-machine", D), ("view-cloud-info", E), ("view-cloud", F),
    ("view-code-doc", G), ("view-forms", H),
]:
    print(name, apply(name, ans))
