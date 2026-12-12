# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_add_layers.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性题库增量写入，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""给题库打领域标签（layer），并补前端文案族 8 题。"""
import io

import yaml

P = r'E:\AI\hive-ai\docs\demand-question-bank.yaml'

BACKEND = ('Q.put.', 'Q.log.', 'Q.conc.', 'Q.crash.', 'Q.perf.', 'Q.obs.',
           'Q.compat.', 'Q.consist.', 'Q.idem.', 'Q.rel.')

UI = [
    ("Q.ui.text_source", "界面文案由什么决定？", "text_source",
     ["硬编码在模板", "来自配置键", "来自接口返回"],
     "<三选一>；配置键则写键名，接口则写字段名", "写死在页面里"),
    ("Q.ui.title", "这个界面是否需要标题栏？", "title_needed",
     ["是（文案写明）", "否"],
     "是则给出标题原文；否说明原因", "有个标题"),
    ("Q.ui.max_len", "文案的显示长度上限是多少？", "max_len",
     ["字符数", "不限制"],
     "给具体字符数（不是像素）；按中英文分别说明", "自适应"),
    ("Q.ui.truncate", "超过上限如何截断？", "truncate",
     ["尾部省略号", "中间省略", "折行", "横向滚动"],
     "四选一；省略号是单个字符还是三个点", "自动省略"),
    ("Q.ui.empty", "空数据时显示什么？", "empty_text",
     ["文案（写明）", "隐藏该区块"],
     "文案原文；或说明整块不渲染", "暂无数据"),
    ("Q.ui.error", "失败时显示什么？", "error_text",
     ["固定文案", "文案+错误码", "仅错误码"],
     "三选一；是否把内部码暴露给用户", "提示失败"),
    ("Q.ui.numfmt", "数字与时间如何格式化？", "num_format",
     ["单位与小数位（写明）", "时间格式与时区（写明）"],
     "数值单位、保留位数、是否千分位；时间格式串与时区", "默认格式"),
    ("Q.ui.i18n", "是否支持多语言？", "i18n",
     ["否", "是（语言清单与默认语言）"],
     "是则给语言清单与回退顺序", "以后再说"),
]

lines = ['\n# ══ 前端文案族：界面显示（8 条单变量问）══\n']
for qid, ask, key, domain, shape, bad in UI:
    lines.append('- id: %s\n' % qid)
    lines.append('  base: false\n')
    lines.append('  layer: [frontend]\n')
    lines.append('  ask: "%s"\n' % ask)
    lines.append('  why: "文案是产品语义的一部分；不写就由实现者随手编，测试也就无法断言"\n')
    lines.append('  applies_to: [has_view]\n')
    lines.append('  answer_at: "answers.%s"\n' % qid)
    lines.append('  answer_key: "%s"\n' % key)
    lines.append('  domain: [%s]\n' % ', '.join('"%s"' % d for d in domain))
    lines.append('  answer_shape: "%s"\n' % shape)
    lines.append('  bad: "%s"\n' % bad)
    lines.append('  raised_while: "views-list（视图规格只说有表单，没说文案与截断）"\n')
    lines.append('  status: active\n\n')

s = io.open(P, encoding='utf-8').read()
if 'Q.ui.text_source' not in s:
    s = s.rstrip('\n') + '\n' + ''.join(lines)
    io.open(P, 'w', encoding='utf-8').write(s)

d = yaml.safe_load(io.open(P, encoding='utf-8').read())
qs = d['questions']
for q in qs:
    if q.get('layer'):
        continue
    q['layer'] = ['backend'] if q['id'].startswith(BACKEND) else ['common']

# 保留原有注释与结构：用文本方式替换，避免 dump 抹掉注释
raw = io.open(P, encoding='utf-8').read()
add = '\n'.join('  layer: [%s]' % ', '.join(q['layer'])
                for q in qs if 'layer: [' not in raw.split('- id: ' + q['id'])[1].split('\n- id: ')[0])
print('need_patch_lines=%d (若>0 用逐条插入脚本)' % len(add.splitlines()) if add else 0)

# 逐条插入：在每条的 answer_at 之前补 layer
out = []
cur = None
for line in raw.splitlines(True):
    if line.startswith('- id: '):
        cur = line[len('- id: '):].strip()
        out.append(line)
        continue
    if cur and line.startswith('  answer_at:') and 'layer:' not in ''.join(out[-6:]):
        layer = next(q['layer'] for q in qs if q['id'] == cur)
        out.append('  layer: [%s]\n' % ', '.join(layer))
    out.append(line)
io.open(P, 'w', encoding='utf-8').write(''.join(out))

d2 = yaml.safe_load(io.open(P, encoding='utf-8').read())
qs2 = d2['questions']
nolayer = [q['id'] for q in qs2 if not q.get('layer')]
print('total=%d layers=%s nolayer=%s' % (
    len(qs2),
    {k: sum(1 for q in qs2 if k in q['layer']) for k in ('common', 'backend', 'frontend')},
    nolayer))
