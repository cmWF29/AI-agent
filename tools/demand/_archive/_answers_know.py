# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_answers_know.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性答案源脚本，历史产物已落盘，核心流程见 demand_questions.py / merge_spec.py / write_back_spec.py

# -*- coding: utf-8 -*-
"""knowledge 7 条 + library 3 条读面 + position 3 条。"""

import sys

sys.path.insert(0, r"E:/AI")
from _apply_answers import apply  # noqa: E402
from _rb import rb  # noqa: E402

K = "knowledge"

INDEX = rb(
    judge="索引 = 公共/项目/工单三级知识树，节点按目录聚合",
    same="index 出树与计数，list 出平铺条目：同一批文件两种视图",
    post="{tree, counts:{public,project,ticket}} 形态的索引",
    shape="tree 节点含 name/kind/children；counts 三键为整数",
    empty="知识库为空 → 树为空数组、计数为 0",
    codes="无自有错误码",
    entry="知识库页",
    consist="id knowledge-index ↔ knowledge.index",
    owner=K,
)

LIST = rb(
    judge="列表 = 按 scope（公共/项目/工单）过滤后的知识条目",
    same="scope 与 read 的定位参数同一套取值",
    post="{items:[{id,path,scope,title}]}",
    shape="items 每项 id/path/scope/title",
    empty="该 scope 下无文档 → {items: []}",
    codes="bad_scope 400",
    entry="知识库页与岗位工具",
    order="config 取根 → 读 scope → store.id 归一 → knowledge.scope 解析 → glob → screen",
    inp="scope 必填（public/project/ticket），project/ticket 定位参数按 scope 给",
    consist="id knowledge-list ↔ knowledge.scope + knowledge.screen",
    owner=K,
)

OVERVIEW = rb(
    judge="总览 = 三级知识的篇数与最近变更",
    same="overview 只出计数，index 出树",
    post="{counts, recent} 形态",
    shape="counts 三键整数；recent 为条目数组",
    empty="空库 → counts 全 0",
    codes="无自有错误码",
    entry="知识库页头部统计",
    consist="id knowledge-overview ↔ knowledge.overview",
    owner=K,
    lst="不适用：总览只给计数与最近若干条",
)

READ = rb(
    judge="命中 = scope 解析出的绝对路径存在且可读",
    same="read 与 list 同一 scope 口径；read 读正文，list 只列名",
    post="文档视图（id/path/scope/title/text）",
    shape="{id,path,scope,title,text}；text 为 UTF-8 正文",
    empty="文档不存在 → not_found 404",
    codes="bad_scope 400、not_found 404",
    entry="知识库文档页、岗位知识注入",
    order="config → 读 scope → store.id 归一 → knowledge.scope → knowledge.doc → read_text → present",
    inp="scope 与 id（或 path）必填",
    consist="id knowledge-read ↔ knowledge.doc + knowledge.present",
    owner=K,
)

SEARCH = rb(
    judge="命中 = 词在正文中出现；大小写不敏感",
    same="search 是全库扫，list 是按 scope 列",
    post="{items:[{path,scope,line,text}], total}",
    shape="items 每条带命中行与上下文",
    empty="无命中 → {items: [], total: 0}",
    codes="query_required 400",
    entry="知识库搜索框、岗位检索工具",
    order="config 取根与预算 → walk_text → knowledge.search",
    inp="query 必填；scope 可选",
    lst="受扫描预算限制，超出后 total 只报已扫到的命中数",
    sort="按路径字典序",
    consist="id knowledge-search ↔ knowledge.search",
    owner=K,
)

COMPOSE = rb(
    judge="组装成功 = 按 scope 与查询拼出可注入提示词的知识块",
    same="compose 是给模型用的拼接，search 是给人看的命中",
    post="{text, sources:[path]} 形态的知识块",
    shape="{text, sources}",
    empty="没有命中 → text 为空串、sources 为空数组",
    codes="无自有错误码",
    entry="岗位提示词组装（knowledge-compose 需求链）",
    order="config → walk_text → knowledge.compose",
    inp="scope/query/预算由调用方给",
    lst="受预算限制，超出截断并保留来源清单",
    consist="id knowledge-compose ↔ knowledge.compose",
    owner=K,
)

RM_PROJECT = rb(
    judge="删除成功 = 项目知识目录整棵被移除并返回 removed 回执",
    same="remove-project 删整个项目知识目录；单篇删除不在本需求",
    post="{ok, project, removed:[路径] 或计数}",
    shape="removed 为被删条目数或路径列表",
    empty="项目知识目录不存在 → 空操作成功",
    codes="bad_project 400",
    entry="项目删除的级联清理",
    order="config → store.id 归一 → knowledge.project_dir → remove_dir → removed",
    inp="project 必填",
    hidden="有副作用：删目录（不可恢复）",
    consist="id knowledge-remove-project ↔ knowledge.removed",
    owner=K,
)

LIB_GET = rb(
    judge="命中 = kind（roles/skills/flows/tools）+ id 在种子或用户库里存在",
    same="get 取单条，list 列整类",
    post="条目视图 + item",
    shape="{item:{id,kind,...}}；item 可空",
    empty="找不到 → not_found 404",
    codes="not_found 404、bad_kind 400",
    entry="岗位/技能/流程详情页、岗位工具",
    order="读 seed → 读用户库 → library.get",
    inp="kind 与 id 必填",
    consist="id library-get ↔ library.get",
    owner="library",
)

LIB_CHECK = rb(
    judge="校验通过 = 条目的 stages/checks/tools 引用都能在库里解析到",
    same="check 只报问题不改档；design 才写",
    post="{ok, problems:[{path,reason}]}",
    shape="problems 每项 path/reason",
    empty="无问题 → problems 为空数组",
    codes="无自有错误码：问题进 problems",
    entry="库编辑保存前校验、门禁前置检查",
    order="读 seed/用户库 → library.get → library.check",
    inp="kind 与 id 必填",
    consist="id library-check ↔ library.check",
    owner="library",
)

LIB_SUMMARY = rb(
    judge="摘要 = 各类条目计数与关键统计（岗位数/技能数/流程数）",
    same="summary 给计数，list 给条目",
    post="{counts:{roles,skills,flows,tools}, ...}",
    shape="counts 为整数四键",
    empty="空库 → counts 全 0",
    codes="无自有错误码",
    entry="资产页统计、运维总览",
    consist="id library-summary ↔ library.summary",
    owner="library",
)

POS_GET = rb(
    judge="命中 = 岗位 id 在库里存在，且提示词文件可读",
    same="get 取单个岗位，list 列全部",
    post="岗位详情（cn/stages/must_outputs/must_dos/forbidden/prompt）",
    shape="六键 + prompt 正文",
    empty="岗位不存在 → not_found 404",
    codes="not_found 404",
    entry="岗位详情页、派岗前读取",
    order="读库 → library.get → prompt_path → read_text → library.position",
    inp="id 必填",
    consist="id position-get ↔ library.position",
    owner="library",
)

POS_LIST = rb(
    judge="列表 = 库里全部岗位条目",
    same="list 与 get 同一份库",
    post="{items:[岗位条目]}",
    shape="items 每项 id/cn/kind",
    empty="空库 → {items: []}",
    codes="无自有错误码",
    entry="岗位页、派岗选择器",
    consist="id position-list ↔ library.positions",
    owner="library",
)

POS_TOOLS = rb(
    judge="岗位工具 = 岗位契约里声明的工具集合，按当前阶段过滤",
    same="tools 按岗位+阶段裁剪，tools-list 列全部内置工具",
    post="{items:[工具]}",
    shape="items 每项 name/desc",
    empty="岗位未声明工具 → {items: []}",
    codes="not_found 404（岗位缺失）",
    entry="会话驱动组装工具面",
    order="读库 → library.get → tools.pick",
    inp="role 与 kind/stage 由会话给",
    consist="id position-tools ↔ tools.pick",
    owner="tools",
)

for name, ans in [
    ("knowledge-index", INDEX), ("knowledge-list", LIST), ("knowledge-overview", OVERVIEW),
    ("knowledge-read", READ), ("knowledge-search", SEARCH), ("knowledge-compose", COMPOSE),
    ("knowledge-remove-project", RM_PROJECT), ("library-get", LIB_GET),
    ("library-check", LIB_CHECK), ("library-summary", LIB_SUMMARY),
    ("position-get", POS_GET), ("position-list", POS_LIST), ("position-tools", POS_TOOLS),
]:
    print(name, apply(name, ans))
