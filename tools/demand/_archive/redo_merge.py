# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\redo_merge.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：merge_spec.py；redo 局部合并为一次性流程，仅供追溯

# -*- coding: utf-8 -*-
"""把 spec-out/redo/<id>.redo.json 的重答结果合并回 spec-out/<id>.clarify.json。

规则：
- 只替换 redo 清单里的 qid，其余题（keep）一字不动；
- 合并前备份到 spec-out/_clarify-before-redo/<id>.json（已存在不覆盖，留最早原件）；
- 顶层 gaps 同步为「value=unknown 的题」的 gap 文案（与门禁 unspecified 口径一致）；
- 校验：redo qid 全覆盖、无多余 qid、na 有 by、非 na 有 verified_by、partial/unknown 有 gap。
用法：python E:\AI\redo_merge.py [--dry] <id> [<id> ...]
"""
import io
import json
import os
import shutil
import sys

SPEC = r'E:\AI\spec-out'
REDO = os.path.join(SPEC, 'redo')
BAK = os.path.join(SPEC, '_clarify-before-redo')
IDS = ['click-machine', 'code-docs-group', 'code-docs-read', 'code-docs',
       'console-chrome', 'console-shell', 'cloud-audit-list', 'cloud-configure',
       'cloud-connection-test', 'cloud-probe-roundtrip', 'cloud-profile-delete',
       'cloud-profile-get']


def plan(did):
    p = os.path.join(r'E:\AI\tmp-probe\redo', did + '.qids.json')
    return json.load(io.open(p, encoding='utf-8'))['redo_qids']


def value_of(v):
    return v.get('value') if isinstance(v, dict) else v


def is_unknown(v):
    raw = value_of(v)
    return isinstance(raw, str) and raw.strip().lower() == 'unknown'


def check_entry(qid, e):
    bad = []
    if not isinstance(e, dict):
        return ['%s 不是对象' % qid]
    if 'na' in e and 'by' in e:
        if not str(e.get('na') or '').strip() or not str(e.get('by') or '').strip():
            bad.append('%s na/by 为空' % qid)
        return bad
    if not str(e.get('value') or '').strip():
        bad.append('%s value 为空' % qid)
    if is_unknown(e):
        if not str(e.get('gap') or '').strip():
            bad.append('%s unknown 缺 gap' % qid)
    else:
        if not str(e.get('verified_by') or '').strip():
            bad.append('%s 非 na 缺 verified_by' % qid)
        if str(e.get('gap') or '').strip() and '仍缺' not in str(e['gap']):
            bad.append('%s gap 未按「已能推出 A；仍缺 B」书写' % qid)
    return bad


def merge(did, dry):
    cpath = os.path.join(SPEC, did + '.clarify.json')
    rpath = os.path.join(REDO, did + '.redo.json')
    if not os.path.isfile(rpath):
        return 'MISSING redo 产物 %s' % rpath
    cl = json.load(io.open(cpath, encoding='utf-8'))
    rd = json.load(io.open(rpath, encoding='utf-8'))
    want = set(plan(did))
    got = set(rd.get('answers') or {})
    problems = []
    if got != want:
        problems.append('qid 不一致：缺 %s 多 %s'
                        % (sorted(want - got), sorted(got - want)))
    for qid in sorted(got & want):
        problems.extend(check_entry(qid, rd['answers'][qid]))
    if problems:
        return 'REJECT %s：%s' % (did, '；'.join(problems[:6]))
    if not dry:
        if not os.path.isdir(BAK):
            os.makedirs(BAK)
        bpath = os.path.join(BAK, did + '.json')
        if not os.path.isfile(bpath):
            shutil.copy2(cpath, bpath)
    ans = cl.get('answers') or {}
    for qid in sorted(want):
        ans[qid] = rd['answers'][qid]
    cl['answers'] = ans
    cl['gaps'] = {q: str(e.get('gap')).strip() for q, e in ans.items()
                  if isinstance(e, dict) and is_unknown(e) and str(e.get('gap') or '').strip()}
    if not dry:
        with io.open(cpath, 'w', encoding='utf-8') as f:
            json.dump(cl, f, ensure_ascii=False, indent=2)
            f.write(u'\n')
    n_ans = sum(1 for q in want if not is_unknown(ans[q]) and 'na' not in ans[q]
                and not str(ans[q].get('gap') or '').strip())
    return 'OK %s：替换 %d 题（完整答案 %d / 带缺口 %d）' % (
        did, len(want), n_ans, len(want) - n_ans)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    dry = '--dry' in sys.argv
    ids = args or IDS
    for did in ids:
        print(merge(did, dry))
    return 0


if __name__ == '__main__':
    sys.exit(main())
