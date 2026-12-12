# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_answers_last.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性答案源脚本，历史产物已落盘，核心流程见 demand_questions.py / merge_spec.py / write_back_spec.py

# -*- coding: utf-8 -*-
"""补齐 5 条剩余需求：api-notify / logs-index / ops-logs / view-forms / view-logs 的日志族。"""

import sys

sys.path.insert(0, r"E:/AI")
from _append_answers import append  # noqa: E402

E = "expect:1"

VIEW_LOG = {
    "Q.log.body": ("该视图不产生日志行：只渲染区块，运行事件由 ops-record 统一记", E),
    "Q.log.maxlen": ("不适用：视图不落日志", E),
    "Q.log.rotate": ("不适用：视图不落日志", E),
    "Q.log.sensitive": ("不适用：视图不落日志", E),
    "Q.log.level": ("不适用：视图不落日志", E),
    "Q.log.fields": ("不适用：视图不落日志", E),
    "Q.log.place": ("不适用：视图不落日志，事件表由 ops-record 写 agent/logs/ops-<day>.jsonl", E),
    "Q.log.fail": ("不适用：视图不写日志，渲染失败只影响该区块", E),
}

FORM_LOG = dict(VIEW_LOG)
FORM_LOG.update({
    "Q.log.body": ("表单提交不单独记日志：动作落到各自 demand，运行事件由 ops-record 记", E),
    "Q.log.fail": ("表单提交失败显示错误态，不写日志行", E),
})

NOTIFY = {
    "Q.log.body": ("无日志行：事件投递不留正文，只有 delivered 清单", E),
    "Q.log.maxlen": ("不适用", E),
    "Q.log.rotate": ("不适用", E),
    "Q.log.sensitive": ("不适用：不落事件负载", E),
    "Q.log.level": ("不适用", E),
    "Q.log.fields": ("不适用", E),
    "Q.log.place": ("不落盘：投递只在内存总线上发生", E),
    "Q.log.fail": ("投递失败只回 ok=false，不重试、不计数", E),
}

LIDX = {
    "Q.log.body": ("索引条目：{kind,name,path,count}；正文分散在各留档文件里", E),
    "Q.log.maxlen": ("无上限", E),
    "Q.log.rotate": ("不轮转；留档容量靠 archive-gc 压缩", E),
    "Q.log.sensitive": ("不脱敏：路径与名称原样", E),
    "Q.log.level": ("无级别：按 kind 分类而非级别", E),
    "Q.log.fields": ("必含 kind/name/path；count 可缺省", E),
    "Q.log.place": ("agent/logs/_index.yaml；目录由 store 写盘时创建", E),
    "Q.log.fail": ("索引写失败不阻断留档写入，下次扫盘补登", E),
    "Q.log.index": ("一对多：一类的正文多份，索引一条汇总；扫盘补登", E),
}

OLOG = {
    "Q.log.body": ("单行 JSON：{ts,level,event,detail}；与 ops-record 写出的行同构", E),
    "Q.log.maxlen": ("无上限；界面只显示前 30 条", E),
    "Q.log.rotate": ("按天分文件，由 ops-record 落盘时决定", E),
    "Q.log.sensitive": ("detail 原样展示，不做脱敏", E),
    "Q.log.level": ("级别取事件自带 level（info/warn/error）", E),
    "Q.log.fields": ("必含 ts/event；level/detail 可缺省", E),
    "Q.log.place": ("读 agent/logs/ops-<day>.jsonl，不写", E),
    "Q.log.fail": ("读失败只让本区块空态", E),
}

for name, extra in [
    ("view-forms", FORM_LOG), ("view-logs", VIEW_LOG), ("api-notify", NOTIFY),
    ("logs-index", LIDX), ("ops-logs", OLOG),
]:
    print(name, append(name, extra))
