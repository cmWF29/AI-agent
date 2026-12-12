# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_add_put_family.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性题库增量写入，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""把「落点族」17 条单变量问写进题库（只增不删）。"""
import io
import yaml

P = r'E:\AI\hive-ai\docs\demand-question-bank.yaml'

Q = [
    ("Q.put.path", "落点路径由什么决定？", "path_rule", ["固定常量", "模板+参数", "上游给定"],
     "<取值>；模板若含参数，写清每个参数从哪个键来", "按配置决定",
     "archive-gc（只说了压到 artifact 面，没说路径规则）"),
    ("Q.put.mkdir", "落点目录不存在时是否创建？", "mkdir", ["是", "否"],
     "是/否；若否，目录缺失时报哪个码", "自动处理",
     "archive-gc（压缩前是否建目录未声明）"),
    ("Q.put.format", "落点用什么序列化格式？", "format", ["json", "yaml", "text", "jsonl", "二进制"],
     "格式名；多记录时说明是数组还是逐行", "标准格式",
     "archive（companion 文件的形状未声明）"),
    ("Q.put.encoding", "落点用什么字符编码？", "encoding", ["utf-8", "其他（写明）"],
     "编码名；是否带 BOM", "utf-8",
     "logs（append_text 由调用方拼，编码无约定）"),
    ("Q.put.compress", "落点是否压缩？", "compress", ["无", "gzip", "zstd"],
     "压缩算法与级别；读方如何得知已压缩", "视情况",
     "archive-gc（压缩产物怎么被读回未声明）"),
    ("Q.put.newline", "落点使用哪种换行符？", "newline", ["LF", "CRLF", "无换行"],
     "LF/CRLF/无；多平台写出是否统一", "跟随系统",
     "logs（日志行分隔在 Win/Linux 上可能不一致）"),
    ("Q.put.trailing", "文件末尾是否补一个换行？", "trailing_newline", ["是", "否"],
     "是/否；追加时是否每次补", "无所谓",
     "logs（追加拼接靠调用方自带换行）"),
    ("Q.put.order", "字段顺序是否稳定？", "order_stable", ["稳定（按声明序）", "不保证"],
     "稳定则声明排序依据；不稳定则说明下游不得依赖", "json 无所谓",
     "demands-manifest（分组与条目的顺序未声明）"),
    ("Q.put.pretty", "是否美化缩进？", "pretty", ["是（缩进数）", "否"],
     "是则给缩进宽度；否则说明单行输出", "好看点",
     "archive（索引文件是否可读未声明）"),
    ("Q.put.granularity", "写入粒度是什么？", "granularity", ["整文件覆盖", "追加", "分片多文件", "单文件多记录"],
     "四选一；分片则给分片键", "按需",
     "archive（单文件压缩 vs 分片未声明）"),
    ("Q.put.sep", "（粒度=追加时）记录之间如何分隔？", "sep", ["换行", "JSONL", "定长前缀"],
     "分隔方式；同时给单条记录的最大长度", "换行",
     "logs（追加没有分隔约定）"),
    ("Q.put.atomic", "写入是否原子（先写临时文件再改名）？", "atomic_write", ["是", "否"],
     "是则给临时文件命名规则；否则说明半成品可见的后果", "直接写",
     "archive（压缩到一半崩溃会留下什么）"),
    ("Q.put.fsync", "写入后是否 fsync 到盘？", "fsync", ["是", "否"],
     "是/否；否时说明掉电丢失的容忍范围", "不需要",
     "archive（落盘持久性未声明）"),
    ("Q.put.half", "写一半是否允许被读到？", "half_visible", ["允许", "不允许"],
     "不允许则说明读方靠什么互斥（锁/标记/改名）", "不会发生",
     "archive（读方是否可能读到未完成的归档）"),
    ("Q.put.max", "单个落点的体积或条数上限是多少？", "max_bytes", ["字节数", "条数", "无上限"],
     "给具体数值与来源（config 键/常量）", "不限",
     "logs（日志文件是否会无限增长未声明）"),
    ("Q.put.over", "超过上限时怎么办？", "over_limit", ["拒绝写入", "滚动新文件", "截断", "告警后继续"],
     "四选一；截断则给截断位置（头/尾）", "报错",
     "logs（超限行为未声明）"),
    ("Q.put.cleaner", "谁清理旧的落点？", "cleaner", ["本需求自己", "外部 GC", "无人清理"],
     "责任人；外部则写清是哪个需求/定时器，周期多少", "自然会有",
     "archive-gc（GC 自己不跑，清理责任人缺失）"),
]

lines = []
lines.append('\n# ══ 落点族：写一个落点（17 条单变量问，样板）══\n')
for qid, ask, key, domain, shape, bad, raised in Q:
    lines.append('- id: %s\n' % qid)
    lines.append('  base: false\n')
    lines.append('  ask: "%s"\n' % ask)
    lines.append('  why: "落点的每一个细节都会变成下游的隐藏约定；不写就是赌对方猜得一样"\n')
    lines.append('  applies_to: [has_write]\n')
    lines.append('  answer_at: "answers.%s"\n' % qid)
    lines.append('  answer_key: "%s"\n' % key)
    lines.append('  domain: [%s]\n' % ', '.join('"%s"' % d for d in domain))
    lines.append('  answer_shape: "%s"\n' % shape)
    lines.append('  bad: "%s"\n' % bad)
    if qid == 'Q.put.sep':
        lines.append('  followup_if: "Q.put.granularity == 追加"\n')
    lines.append('  raised_while: "%s"\n' % raised)
    lines.append('  status: active\n')
    lines.append('\n')

block = ''.join(lines)

s = io.open(P, encoding='utf-8').read()
if 'Q.put.path' not in s:
    s = s.rstrip('\n') + '\n' + block
    io.open(P, 'w', encoding='utf-8').write(s)

d = yaml.safe_load(io.open(P, encoding='utf-8').read())
qs = d['questions']
print('total=%d base=%d put=%d' % (len(qs), sum(1 for q in qs if q.get('base')),
                                   sum(1 for q in qs if q['id'].startswith('Q.put.'))))
ids = [q['id'] for q in qs]
assert len(ids) == len(set(ids)), 'duplicate id'
print('ok')
