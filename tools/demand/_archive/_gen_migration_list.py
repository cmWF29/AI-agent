# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_gen_migration_list.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性诊断/搬运/历史脚本，仅供追溯，不再维护

import io
import json
import os
import yaml

ROOT = r'E:\AI\hive-ai'
DEM = os.path.join(ROOT, 'ai_new', 'modules', 'agent_common', 'demand_engine', 'data', 'demands')

DONE = {'archive-gc', 'demands-list', 'views-list', 'demands-manifest', 'api-snapshot'}


def steps_of(do):
    out = []
    for st in do or []:
        if not isinstance(st, dict):
            continue
        if 'call' in st:
            out.append(str(st['call']))
        elif 'send' in st:
            out.append('send:' + str(st['send']))
        elif 'when' in st:
            out.append('when?')
        elif 'foreach' in st:
            out.append('foreach?')
        elif 'append' in st:
            out.append('append')
    return out


rows = []
for name in sorted(os.listdir(DEM)):
    if not name.endswith('.yaml'):
        continue
    rec = yaml.safe_load(io.open(os.path.join(DEM, name), encoding='utf-8')) or {}
    did = str(rec.get('id') or name[:-5])
    routes = steps_of(rec.get('do'))
    mods = sorted({r.split('.')[0] for r in routes if '.' in r}) or ['(无路由)']
    rows.append({
        'id': did,
        'mod': mods[0],
        'routes': routes,
        'tags': rec.get('tags') or [],
        'view': (rec.get('view') or {}).get('key') if isinstance(rec.get('view'), dict) else None,
        'on': list(rec.get('on') or []),
        'done': did in DONE,
        'annotated': 'means' in rec and 'outcomes' in rec,
    })

groups = {}
for r in rows:
    groups.setdefault(r['mod'], []).append(r)

lines = []
lines.append('# 需求语义化迁移清单\n')
lines.append('一份 204 步的作业单。每条需求一行：读原文 → 读路由代码 → 把语义写回 yaml。')
lines.append('')
lines.append('- 机器只做两件事：生成这张清单、最后跑校验。**语义不由机器生成**。')
lines.append('- 状态：`✅ 已迁移` / `⬜ 待迁移`。每一步完成前，`means` / `outcomes` / `gaps` 三块必须由人（模型）读完代码后写出。')
lines.append('')
done_n = sum(1 for r in rows if r['done'])
lines.append('进度：%d / %d' % (done_n, len(rows)))
lines.append('')
lines.append('| # | 状态 | 需求 | 模块 | 步骤 | 触发 |')
lines.append('| --- | --- | --- | --- | --- | --- |')
i = 0
for mod in sorted(groups, key=lambda m: (-len(groups[m]), m)):
    for r in groups[mod]:
        i += 1
        trig = []
        if r['view']:
            trig.append('view:' + r['view'])
        if r['on']:
            trig.append('on:' + ','.join(r['on']))
        if not trig:
            trig.append('callable')
        mark = '✅' if r['done'] else '⬜'
        lines.append('| %d | %s | `%s` | %s | %d | %s |' % (
            i, mark, r['id'], mod, len(r['routes']), ' '.join(trig)))
lines.append('')
lines.append('## 批次\n')
lines.append('按模块成批推进，一批读透一个模块的代码，改完再下一批。')
lines.append('')
batch = 0
for mod in sorted(groups, key=lambda m: (-len(groups[m]), m)):
    batch += 1
    ids = [r['id'] for r in groups[mod] if not r['done']]
    if not ids:
        continue
    lines.append('%d. **%s**（%d 条待改）：%s' % (batch, mod, len(ids), '、'.join('`%s`' % x for x in ids)))
lines.append('')

io.open(os.path.join(ROOT, 'docs', 'demands-migration.md'), 'w', encoding='utf-8', newline='\n').write('\n'.join(lines))
print('rows=%d done=%d mods=%d' % (len(rows), done_n, len(groups)))
print(sorted(groups, key=lambda m: -len(groups[m]))[:12])
