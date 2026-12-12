# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\ledger_two_level.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：write_back_spec.py（常规台账追加）；两级门禁批次脚本仅供追溯

# -*- coding: utf-8 -*-
"""两级门禁的台账落地：requirement-blocked / impl-blocked / done。

读两份门禁结果（E:\\AI\\batches\\gate-runs\\_all204-{clarify,impl}-after.csv），
给 drift-ledger.json 的每条需求加 `gate` 字段（requirement / impl / state），
并把总表写到 E:\\AI\\batches\\two-level-gate.md。

判定：
    done                  需求完备门禁绿（answered 完整、partial=0、unspecified=0）且实现门禁绿（drift=0）
    requirement-blocked   需求完备门禁红（缺口归需求侧，实现修得再好也停在需求）
    impl-blocked          需求完备门禁绿、实现门禁红（drift>0 或未核对）
用法：python E:\\AI\\ledger_two_level.py [--dry]
"""
import csv
import io
import json
import os
import shutil
import sys

BATCH = r'E:\AI\batches'
LEDGER = r'E:\AI\drift-ledger.json'
BAK = r'E:\AI\drift-ledger.json.twolv-before'
OUT = os.path.join(BATCH, 'two-level-gate.md')


def load_csv(name):
    path = os.path.join(BATCH, 'gate-runs', name)
    return {r['id']: r for r in csv.DictReader(io.open(path, encoding='utf-8-sig'))}


def state_of(req_row, impl_row):
    req_ok = str(req_row.get('exit')) == '0'
    impl_ok = impl_row is not None and str(impl_row.get('exit')) == '0'
    if req_ok and impl_ok:
        return 'done', req_ok, impl_ok
    if not req_ok:
        return 'requirement-blocked', req_ok, impl_ok
    return 'impl-blocked', req_ok, impl_ok


def main():
    dry = '--dry' in sys.argv
    cla = load_csv('_all204-clarify-after.csv')
    imp = load_csv('_all204-impl-after.csv')
    ledger = json.load(io.open(LEDGER, encoding='utf-8'))
    rows = []
    for did in sorted(cla):
        st, req_ok, impl_ok = state_of(cla[did], imp.get(did))
        rows.append((did, st, cla[did], imp.get(did)))
        if did in ledger and isinstance(ledger[did], dict):
            ledger[did]['gate'] = {
                'requirement': 'pass' if req_ok else 'blocked',
                'impl': 'pass' if impl_ok else 'blocked',
                'state': st,
            }
    counts = {}
    for _d, st, _c, _i in rows:
        counts[st] = counts.get(st, 0) + 1
    if not dry:
        if not os.path.isfile(BAK):
            shutil.copy2(LEDGER, BAK)
        with io.open(LEDGER, 'w', encoding='utf-8') as f:
            json.dump(ledger, f, ensure_ascii=False, indent=2)
            f.write(u'\n')
    L = [u'# 两级门禁台账（204 条）', u'',
         u'- `--clarify`＝需求完备门禁：answered 完整、partial=0、unspecified=0（衡量需求写没写完）',
         u'- `--impl`＝实现符合门禁：drift（missing/undeclared/conflict）=0（衡量实现有没有违背需求）',
         u'- 状态：`done` 两级皆绿；`requirement-blocked` 需求侧有缺口；`impl-blocked` 需求绿但实现红或未核对',
         u'- 数据源：`batches/gate-runs/_all204-clarify-after.csv`、`_all204-impl-after.csv`；'
         u'台账字段：`drift-ledger.json` 每条需求的 `gate`', u'',
         u'## 汇总', u'', u'| 状态 | 条数 |', u'|---|---|']
    for st in ('done', 'requirement-blocked', 'impl-blocked'):
        L.append(u'| %s | %d |' % (st, counts.get(st, 0)))
    L += [u'', u'## 逐条（204）', u'',
          u'| id | 状态 | clarify a/p/na/u | impl drift |', u'|---|---|---|---|']
    for did, st, c, i in rows:
        ca = 'NOFILE' if c.get('answered') == 'NOFILE' else '%s/%s/%s/%s' % (
            c['answered'], c['partial'], c['na'], c['unspecified'])
        ii = 'NOFILE' if (i is None or i.get('drift') == 'NOFILE') else i['drift']
        L.append(u'| %s | %s | %s | %s |' % (did, st, ca, ii))
    if not dry:
        io.open(OUT, 'w', encoding='utf-8').write(u'\n'.join(L) + u'\n')
    print('done=%d requirement-blocked=%d impl-blocked=%d  (ledger 更新 %d 条)'
          % (counts.get('done', 0), counts.get('requirement-blocked', 0),
             counts.get('impl-blocked', 0), len(ledger)))
    print('report: %s' % OUT)
    return 0


if __name__ == '__main__':
    sys.exit(main())
