# -*- coding: utf-8 -*-
"""断言形态多样性（反向指标）：防止用「拆碎需求、写琐碎断言」绕过变异判据。

只靠单条判据永远能被绕：把一条需求拆成十条、每条只断言一个字段，或整批都挂同一种
`state:` 锚点，形式上"每步都有断言"，实际上没有区分力。所以额外看分布：

  1. 同一条需求里，>50% 的答案 value 逐字相同且长度 ≥10 → 复制粘贴，判红；
  2. 一个模块（do 首个 call 的前缀）里 ≥10 条答案、>85% 只用同一种锚点类型，
     且 `state:` 符号平均长度 <12 → 锚点形态单一且过短（等于没锚），判红；
  3. 一个用例文件里 ≥30 个断言、>90% 用同一种 assert 方法 → 断言形态单一，判红。

阈值写在 THRESH 里，改阈值必须同时改本文件与 docs/testing-layers.md，不许悄悄放宽。

用法：python scripts/gate_assertion_diversity.py [--dem-dir DIR] [--selftest]
退出码：无红 0；有红 1；目录缺失 2。
"""
from __future__ import annotations

import argparse
import collections
import glob
import io
import os
import re
import shutil
import sys
import tempfile

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEM = os.path.join(ROOT, 'ai_new', 'modules', 'agent_common', 'demand_engine', 'data', 'demands')
TESTS = os.path.join(ROOT, 'ai_new', 'modules', 'agent_test', 'private')
THRESH = {'same_value_ratio': 0.5, 'kind_ratio': 0.85, 'min_kind_answers': 10,
          'min_symbol_len': 12, 'assert_ratio': 0.9, 'min_asserts': 30}


def anchor_kind(vb):
    vb = str(vb or '')
    for pref in ('test:', 'state:', 'quote:', 'expect:'):
        if vb.startswith(pref):
            return pref[:-1]
    return 'none'


def module_of(rec):
    stack, mods = [rec.get('do')], []
    while stack:
        node = stack.pop()
        if isinstance(node, dict):
            for k in ('call', 'send'):
                if k in node:
                    mods.append(str(node[k]).split('.')[0])
            for k in ('when', 'foreach'):
                stack.append(node.get('do'))
            if isinstance(node['append'], dict) if isinstance(node.get('append'), dict) else False:
                stack.append(node['append'].get('do'))
        elif isinstance(node, list):
            stack.extend(node)
    return mods[0] if mods else 'platform'


def scan_answers(dem_dir):
    problems = []
    mod_answers = collections.defaultdict(list)
    test_files = set()
    for p in sorted(glob.glob(os.path.join(dem_dir, '*.yaml'))):
        rec = yaml.safe_load(io.open(p, encoding='utf-8').read()) or {}
        if rec.get('enabled', True) is False:
            continue
        did = os.path.basename(p)[:-5]
        mod = module_of(rec)
        vals = []
        for qid, val in (rec.get('answers') or {}).items():
            if not isinstance(val, dict) or 'na' in val:
                continue
            v = str(val.get('value') or '').strip()
            vb = str(val.get('verified_by') or '').strip()
            vals.append(v)
            mod_answers[mod].append((did, vb))
            if vb.startswith('test:') and '::' in vb:
                test_files.add(vb.split(':', 1)[1].split('::', 1)[0].strip())
        if vals:
            c = collections.Counter(v for v in vals if len(v) >= 10)
            if c:
                top, n = c.most_common(1)[0]
                if n / float(len(vals)) > THRESH['same_value_ratio']:
                    problems.append('%s：%d/%d 条答案 value 逐字相同（复制粘贴）：%s…'
                                    % (did, n, len(vals), top[:24]))
    for mod, rows in sorted(mod_answers.items()):
        if len(rows) < THRESH['min_kind_answers']:
            continue
        c = collections.Counter(anchor_kind(vb) for _, vb in rows)
        kind, n = c.most_common(1)[0]
        if n / float(len(rows)) > THRESH['kind_ratio'] and kind == 'state':
            syms = [vb.split('::', 1)[1] for _, vb in rows
                    if vb.startswith('state:') and '::' in vb]
            avg = sum(len(s) for s in syms) / float(len(syms) or 1)
            if avg < THRESH['min_symbol_len']:
                problems.append('%s：%d/%d 条答案只用 state 锚点、符号平均 %.1f 字（< %d）'
                                '——形态单一且过短，等于没锚'
                                % (mod, n, len(rows), avg, THRESH['min_symbol_len']))
    return problems, test_files


def scan_concentration(dem_dir, limit=10):
    """单锚点承载上限：一个锚点被超过 N 条答案共用，说明答案是"复用凑数"而不是逐步验证。

    依据：一条断言只可能证明它自己那个端点；把 50 条答案挂在同一个用例上，
    该用例一旦改红，50 条同时红——它证明的是"用例还在"，不是"这 50 步都对"。
    """
    problems = []
    per_demand = collections.defaultdict(collections.Counter)
    for p in sorted(glob.glob(os.path.join(dem_dir, '*.yaml'))):
        rec = yaml.safe_load(io.open(p, encoding='utf-8').read()) or {}
        if rec.get('enabled', True) is False:
            continue
        did = os.path.basename(p)[:-5]
        for qid, val in (rec.get('answers') or {}).items():
            if not isinstance(val, dict) or 'na' in val:
                continue
            vb = str(val.get('verified_by') or '').strip()
            if vb:
                per_demand[did][vb] += 1
    for did, c in sorted(per_demand.items()):
        total = sum(c.values())
        for anchor, n in c.most_common(3):
            if n > limit:
                problems.append('%s：锚点 %s 承载 %d/%d 条答案（上限 %d）——单用例不可能逐步证明这么多步，'
                                '按 (kind, ref) 拆到该步真实落点，或补该步专属用例'
                                % (did, anchor[:70], n, total, limit))
    return problems


def scan_tests(test_files):
    problems = []
    for fname in sorted(test_files):
        path = os.path.join(TESTS, fname)
        if not os.path.isfile(path):
            continue
        src = io.open(path, encoding='utf-8', errors='ignore').read()
        methods = re.findall(r'self\.(assert\w+)\(', src)
        if len(methods) < THRESH['min_asserts']:
            continue
        c = collections.Counter(methods)
        m, n = c.most_common(1)[0]
        if n / float(len(methods)) > THRESH['assert_ratio']:
            problems.append('%s：%d/%d 个断言都是 self.%s（形态单一，拆碎式凑数）'
                            % (fname, n, len(methods), m))
    return problems


def _selftest():
    tmp = tempfile.mkdtemp(prefix='hive-diversity-selftest-')
    dem = os.path.join(tmp, 'demands')
    tests = os.path.join(tmp, 'tests')
    os.makedirs(dem)
    os.makedirs(tests)
    same = {q: {'value': '同一句被复制到很多题里凑数', 'verified_by': 'state:ai_new/x.py::abc'}
            for q in ('Q.a%d' % i for i in range(20))}
    io.open(os.path.join(dem, 'bad-same.yaml'), 'w', encoding='utf-8', newline='\n').write(
        yaml.safe_dump({'id': 'bad-same', 'do': [{'call': 'demo.x'}], 'answers': same},
                       allow_unicode=True))
    single = {q: {'value': '不同的值 %d' % i, 'verified_by': 'state:ai_new/x.py::a'}
              for i, q in enumerate('Q.b%d' % j for j in range(14))}
    io.open(os.path.join(dem, 'bad-kind.yaml'), 'w', encoding='utf-8', newline='\n').write(
        yaml.safe_dump({'id': 'bad-kind', 'do': [{'call': 'demo.x'}], 'answers': single},
                       allow_unicode=True))
    diverse = {q: {'value': '字段 %s 落库为 X' % q,
                   'verified_by': ('test:t_good.py::test_%s' % q if i % 2 else
                                   'state:ai_new/modules/agent/demo/private/_s.py::status')}
               for i, q in enumerate('Q.c%d' % j for j in range(20))}
    io.open(os.path.join(dem, 'good.yaml'), 'w', encoding='utf-8', newline='\n').write(
        yaml.safe_dump({'id': 'good', 'do': [{'call': 'goodmod.x'}], 'answers': diverse},
                       allow_unicode=True))
    io.open(os.path.join(tests, 't_bad.py'), 'w', encoding='utf-8', newline='\n').write(
        'def test_x(self):\n' + '    self.assertTrue(1)\n' * 40)
    global TESTS
    old_tests = TESTS
    TESTS = tests
    probs, tfiles = scan_answers(dem)
    probs += scan_tests(tfiles)
    ok = any('逐字相同' in p for p in probs) and any('形态单一且过短' in p for p in probs)
    if ok:
        print('selftest-bad PASS：复制粘贴 + 单一短锚点 都被判红')
    else:
        ok = False
        print('selftest-bad FAIL：退化输入没被判红 %s' % probs)
    io.open(os.path.join(dem, 'good.yaml'), 'a', encoding='utf-8').write('')
    prob_good = [p for p in probs if p.startswith('good')]
    if prob_good:
        ok = False
        print('selftest-good FAIL：正常需求被判红 %s' % prob_good)
    else:
        print('selftest-good PASS：正常需求不红')
    TESTS = old_tests
    shutil.rmtree(tmp, ignore_errors=True)
    print('selftest %s' % ('PASS' if ok else 'FAIL'))
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--dem-dir', default=DEM)
    ap.add_argument('--selftest', action='store_true')
    args = ap.parse_args(argv)
    if args.selftest:
        return _selftest()
    if not os.path.isdir(args.dem_dir):
        print('ERROR 需求目录不存在：%s' % args.dem_dir)
        return 2
    probs, tfiles = scan_answers(args.dem_dir)
    probs += scan_tests(tfiles)
    conc = scan_concentration(args.dem_dir)
    probs += conc
    print('断言形态：用例文件=%d 命中=%d（其中锚点集中度 %d）' % (len(tfiles), len(probs), len(conc)))
    for p in probs[:20]:
        print('RED %s' % p)
    print('GATE %s' % ('FAIL' if probs else 'PASS'))
    return 1 if probs else 0


if __name__ == '__main__':
    sys.exit(main())