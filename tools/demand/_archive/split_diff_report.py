# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\split_diff_report.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：split_demand_yaml.py --dry；204 条迁移报告仅供追溯

# -*- coding: utf-8 -*-
"""204 条全量迁移的逐条等价指纹（对照 spec-out/_yaml-before-split 原件）。

判据与迁移脚本一致：current 经 _schema.flatten 后与原件归一化深比较必相等；
指纹 = 归一化后 JSON 的 sha1 前 16 位（原件与合回结果必然相同，不同即记 DIFF）。
输出：E:\\AI\\batches\\yaml-split-diff-204.md
"""
import hashlib
import io
import json
import os
import sys

import yaml

REPO = r'E:\AI\hive-ai'
DEM = os.path.join(REPO, 'ai_new', 'modules', 'agent_common', 'demand_engine', 'data', 'demands')
BAK = r'E:\AI\spec-out\_yaml-before-split'
OUT = r'E:\AI\batches\yaml-split-diff-204.md'
SPLIT_LINE = '| id | 行数 before→after | 等价指纹 | what.unspecified | 结论 |'


def schema():
    import importlib.util
    p = os.path.join(REPO, 'ai_new', 'modules', 'agent_common', 'demand_engine',
                     'private', '_schema.py')
    spec = importlib.util.spec_from_file_location('_schema_diff', p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def canon(obj):
    if isinstance(obj, dict):
        return {str(k): canon(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [canon(v) for v in obj]
    return obj


def sha(obj):
    return hashlib.sha1(json.dumps(canon(obj), sort_keys=True,
                                   ensure_ascii=False).encode('utf-8')).hexdigest()[:16]


def main():
    S = schema()
    ids = sorted(os.path.splitext(n)[0] for n in os.listdir(DEM) if n.endswith('.yaml'))
    rows, diffs = [], []
    for did in ids:
        cur_p = os.path.join(DEM, did + '.yaml')
        bak_p = os.path.join(BAK, did + '.yaml')
        cur_text = io.open(cur_p, encoding='utf-8').read()
        cur = yaml.safe_load(cur_text) or {}
        has_bak = os.path.isfile(bak_p)
        bak = (yaml.safe_load(io.open(bak_p, encoding='utf-8').read()) or {}) if has_bak else None
        back = S.flatten(cur)
        ok = has_bak and canon(back) == canon(bak)
        unspec = ((cur.get('what') or {}).get('unspecified')
                  if isinstance(cur.get('what'), dict) else None)
        rows.append((did, len(bak_p and io.open(bak_p, encoding='utf-8').read().splitlines() or []),
                     len(cur_text.splitlines()), sha(bak) if has_bak else '-', sha(back),
                     '—' if unspec is None else len(unspec), 'OK' if ok else 'DIFF'))
        if not ok:
            diffs.append(did)
    L = [u'# 204 条需求 yaml 拆分：逐条等价指纹', u'',
         u'判据：`flatten(current) == 原件`（归一化 JSON 深比较）；指纹取 sha1 前 16 位，'
         u'原件与合回结果必须相同。原件来自 `spec-out/_yaml-before-split/`。', u'',
         u'| 合计 | %d 条 | 等价 %d | 不等价 %d |' % (len(rows), len(rows) - len(diffs), len(diffs)), u'',
         u'| id | 行数 before→after | 原件指纹 | 合回指纹 | what.unspecified 条数 | 结论 |',
         u'|---|---|---|---|---|---|']
    for did, lb, la, sb, sa, nu, verdict in rows:
        L.append(u'| %s | %d→%d | %s | %s | %s | %s |' % (did, lb, la, sb, sa, nu, verdict))
    L += [u'', u'## 不等价清单', u'']
    L += [u'- %s' % d for d in diffs] if diffs else [u'（无）']
    io.open(OUT, 'w', encoding='utf-8').write(u'\n'.join(L) + u'\n')
    print('total=%d ok=%d diff=%d -> %s' % (len(rows), len(rows) - len(diffs), len(diffs), OUT))
    return 0 if not diffs else 1


if __name__ == '__main__':
    sys.exit(main())
