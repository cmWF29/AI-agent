# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\draft_stats.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：validate_req_draft.py / write_back_req.py

# -*- coding: utf-8 -*-
"""草案统计：每条草案的来源三分类计数（新增列表条目口径）+ what 子段仍未覆盖情况。

用法：python E:\\AI\\draft_stats.py [<id> ...]
输出：E:\\AI\\batches\\req-draft-stats.md
"""
import io
import os
import re
import sys

AI = r'E:\AI'
REPO = os.path.join(AI, 'hive-ai')
DEM = os.path.join(REPO, 'ai_new', 'modules', 'agent_common', 'demand_engine', 'data', 'demands')
DRAFT = os.path.join(AI, 'batches', 'req-draft')
OUT = os.path.join(AI, 'batches', 'req-draft-stats.md')

SUBS = ['observable', 'forbidden', 'inputs', 'errors', 'nfr']
HOW = ['io', 'errors', 'storage']
SRC = re.compile(r'#\s*来源:\s*(原句|项目规则|平台约定)')
ITEM = re.compile(r"^\s*-\s+['\"]?")


def parse(path):
    """返回 {段: [(行号, 文本, 来源类别)]}，只收 what 五子段与 how.io/errors/storage 的列表项。"""
    lines = io.open(path, encoding='utf-8').read().splitlines()
    cur = None      # 当前 what 子段
    cur_how = None  # 当前 how 子段
    in_what = False
    in_how = False
    out = {}
    for i, ln in enumerate(lines, 1):
        s = ln.strip()
        if re.match(r'^what:\s*(#.*)?$', s):
            in_what, in_how, cur, cur_how = True, False, None, None
            continue
        if re.match(r'^how:\s*(#.*)?$', s):
            in_what, in_how, cur, cur_how = False, True, None, None
            continue
        m = re.match(r'^([a-z_]+):\s*(#.*)?$', s)
        if m and m.group(1) in ('answers', 'gaps'):
            in_what, in_how, cur, cur_how = False, False, None, None
            continue
        if in_what and m:
            cur = m.group(1) if m.group(1) in SUBS else None
            continue
        if in_how and m:
            cur_how = m.group(1) if m.group(1) in HOW else None
            continue
        if not ITEM.match(ln):
            continue
        seg = cur if in_what else (('how.' + cur_how) if cur_how else None)
        if not seg:
            continue
        m = SRC.search(ln)
        cat = m.group(1) if m else '无'
        out.setdefault(seg, []).append((i, s, cat))
    return lines, out


def main(argv):
    ids = argv or sorted(os.path.splitext(n)[0] for n in os.listdir(DRAFT)
                         if n.endswith('.yaml'))
    L = [u'# 需求草案统计（来源三分类 / 未覆盖子段）', u'',
         u'口径：只统计 what 五子段与 how.io/errors/storage 下的列表条目；'
         u'来源取该行 `# 来源:` 标注的首类（原句/项目规则/平台约定），无标注记「无」。', u'',
         u'| id | observable | forbidden | inputs | errors | nfr | how.io | how.errors | how.storage | 合计 | 原句 | 项目规则 | 平台约定 | 无来源 | unspecified |',
         u'|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|']
    tot = {}
    for did in ids:
        p = os.path.join(DRAFT, did + '.yaml')
        if not os.path.isfile(p):
            L.append(u'| %s | - | - | - | - | - | - | - | - | - | - | - | - | NO-DRAFT |' % did)
            continue
        lines, seg = parse(p)
        cnt = {}
        c = {u'原句': 0, u'项目规则': 0, u'平台约定': 0, u'无': 0}
        total = 0
        for k in SUBS + ['how.io', 'how.errors', 'how.storage']:
            items = seg.get(k, [])
            cnt[k] = len(items)
            total += len(items)
            for _i, _t, cat in items:
                c[cat] = c.get(cat, 0) + 1
        text = u'\n'.join(lines)
        m = re.search(r'^\s*unspecified:\s*\[(.*?)\]', text, re.M | re.S)
        uns = (m.group(1).strip() or u'—') if m else u'（无该键）'
        for k in SUBS + ['how.io', 'how.errors', 'how.storage']:
            tot[k] = tot.get(k, 0) + cnt[k]
        for k in c:
            tot[k] = tot.get(k, 0) + c[k]
        tot['total'] = tot.get('total', 0) + total
        L.append(u'| %s | %s | %s | %s | %s | %s | %s | %s | %s | %d | %d | %d | %d | %d | %s |' % (
            did, cnt['observable'], cnt['forbidden'], cnt['inputs'], cnt['errors'], cnt['nfr'],
            cnt['how.io'], cnt['how.errors'], cnt['how.storage'], total,
            c[u'原句'], c[u'项目规则'], c[u'平台约定'], c[u'无'], uns))
    L.append(u'| **合计** | %s | %s | %s | %s | %s | %s | %s | %s | %d | %d | %d | %d | %d | — |' % (
        tot.get('observable', 0), tot.get('forbidden', 0), tot.get('inputs', 0),
        tot.get('errors', 0), tot.get('nfr', 0), tot.get('how.io', 0), tot.get('how.errors', 0),
        tot.get('how.storage', 0), tot.get('total', 0), tot.get(u'原句', 0), tot.get(u'项目规则', 0),
        tot.get(u'平台约定', 0), tot.get(u'无', 0)))
    io.open(OUT, 'w', encoding='utf-8').write(u'\n'.join(L) + u'\n')
    for ln in L:
        print(ln)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
