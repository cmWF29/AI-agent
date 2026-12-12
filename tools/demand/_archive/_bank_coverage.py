# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_bank_coverage.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性诊断/搬运/历史脚本，仅供追溯，不再维护

import fnmatch
import io
import os
import statistics
import yaml

ROOT = r'E:\AI\hive-ai'
DEM = os.path.join(ROOT, 'ai_new', 'modules', 'agent_common', 'demand_engine', 'data', 'demands')
BANK = os.path.join(ROOT, 'docs', 'demand-question-bank.yaml')

WRITE_HINTS = ('write', 'apply', 'append', 'save', 'delete', 'purge', 'create',
               'split', 'compress', 'archive', 'flush', 'record', 'upload', 'send')


def routes(do):
    out = []
    for st in do or []:
        if isinstance(st, dict):
            if 'call' in st:
                out.append(str(st['call']))
            elif 'send' in st:
                out.append('send:' + str(st['send']))
    return out


def has_write(rec, rs):
    if rec.get('effects'):
        return True
    if any(r == 'runtime.apply' for r in rs):
        return True
    return any(any(h in r.lower() for h in WRITE_HINTS) for r in rs)


def matches(q, rec, rs, text):
    for pred in q.get('applies_to') or []:
        if pred == 'all':
            return True
        if pred == 'has_write' and has_write(rec, rs):
            return True
        if pred == 'has_view' and rec.get('view'):
            return True
        if pred == 'has_event' and rec.get('on'):
            return True
        if pred == 'has_read' and rs:
            return True
        if pred.startswith('route_like:') and any(
                fnmatch.fnmatch(r, pred.split(':', 1)[1]) for r in rs):
            return True
        if pred.startswith('mentions:') and pred.split(':', 1)[1] in text:
            return True
        if pred.startswith('param:'):
            key = pred.split(':', 1)[1]
            for st in rec.get('do') or []:
                if isinstance(st, dict) and isinstance(st.get('with'), dict) and key in st['with']:
                    return True
    return False


bank = yaml.safe_load(io.open(BANK, encoding='utf-8').read())['questions']
counts = []
per_q = {}
for name in sorted(os.listdir(DEM)):
    if not name.endswith('.yaml'):
        continue
    rec = yaml.safe_load(io.open(os.path.join(DEM, name), encoding='utf-8')) or {}
    rs = routes(rec.get('do'))
    text = yaml.safe_dump(rec, allow_unicode=True)
    hit = 0
    for q in bank:
        if q.get('base') or matches(q, rec, rs, text):
            hit += 1
            per_q[q['id']] = per_q.get(q['id'], 0) + 1
    counts.append(hit)

print('demands=%d questions=%d base=%d' % (len(counts), len(bank), sum(1 for q in bank if q.get('base'))))
print('per-demand hits: min=%d median=%d mean=%.1f max=%d total=%d'
      % (min(counts), statistics.median(counts), statistics.mean(counts), max(counts), sum(counts)))
top = sorted(per_q.items(), key=lambda kv: -kv[1])[:8]
print('top hit questions:', top)
zero = [q['id'] for q in bank if q['id'] not in per_q]
print('never-hit questions:', zero)
