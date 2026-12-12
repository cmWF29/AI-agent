# -*- coding: utf-8 -*-
"""门禁四分类自测（§8.3/§8.4）：不碰真实需求，只在临时目录造小 yaml + clarify.json。

四个用例（都必须命中预期退出码与计数行，否则自测失败）：
  1) 全 answered                      -> PASS, exit 0
  2) 含 partial（带 gap）             -> FAIL, exit 1, 有 PARTIAL 行
  3) 含 unspecified（value=unknown） -> FAIL, exit 1, 有 UNSPEC 行
  4) 全 na 且 by 逐字引用需求正文     -> PASS, exit 0

夹具的作答集 = 该 yaml 的**全部活跃题**（题单全集）：clarify 门禁按题单判，
漏答一题即 unspecified，所以自测必须把每题都写上，否则测的是"漏答也算绿"。

用法：python tools/demand/gate_selftest.py [--root PATH] [--selftest]
"""
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

from _demand_common import prepare, selftest_ok  # noqa: E402

USAGE = """usage: gate_selftest.py [--root PATH] [--ai-root PATH] [--selftest]"""

# 需求正文极简：na 的 by 需要逐字命中，故留一句短的可引用片段
YAML = u"""id: {id}
title: 门禁自测需求
description: 自测用最小需求：调用方只需拿到结果，不涉及落盘。
"""

ANCHOR = 'state:scripts/gate_demand_qa.py::partial_gap'


def _gate(root):
    gate_path = os.path.join(str(root), 'scripts', 'gate_demand_qa.py')
    spec = importlib.util.spec_from_file_location('gate_demand_qa', gate_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def active_qids(gate, did):
    rec = yaml.safe_load(YAML.format(id=did)) or {}
    bank = yaml.safe_load(io.open(gate.BANK, encoding='utf-8').read())['questions']
    ev = gate.evaluate_demand(rec, bank)
    return ev['need']


def build(root, base):
    if os.path.isdir(base):
        shutil.rmtree(base)
    gate = _gate(root)
    dem = os.path.join(base, 'demands')
    cla = os.path.join(base, 'clarify')
    os.makedirs(dem)
    os.makedirs(cla)
    cases = []
    for did, label, kind, code, mark in [
            ('zz-selftest-answered', 'all answered', 'answered', 0, None),
            ('zz-selftest-partial', 'contains partial', 'partial', 1, 'PARTIAL '),
            ('zz-selftest-unspec', 'contains unspecified', 'unspec', 1, 'UNSPEC  '),
            ('zz-selftest-na', 'all na verbatim', 'na', 0, None)]:
        with io.open(os.path.join(dem, did + '.yaml'), 'w', encoding='utf-8', newline='\n') as f:
            f.write(YAML.format(id=did))
        qids = active_qids(gate, did)
        ans = {}
        for qid in qids:
            if kind == 'na':
                ans[qid] = {'na': '不涉及落盘', 'by': '不涉及落盘'}
            else:
                ans[qid] = {'value': '自测值：%s 的确定答复' % qid, 'verified_by': ANCHOR}
        if kind == 'partial':
            first = qids[0]
            ans[first] = {'value': '自测值：%s 的确定答复' % first, 'category': 'partial',
                          'gap': '已能推出主体；仍缺缺省值', 'verified_by': ANCHOR}
        if kind == 'unspec':
            first = qids[0]
            ans[first] = {'value': 'unknown', 'gap': '未声明该维度'}
        with io.open(os.path.join(cla, did + '.clarify.json'), 'w', encoding='utf-8', newline='\n') as f:
            json.dump({'demand': did, 'answers': ans}, f, ensure_ascii=False, indent=2)
        n = len(qids)
        if kind == 'answered':
            counts = 'answered=%d partial=0 na=0 unspecified=0' % n
        elif kind == 'partial':
            counts = 'answered=%d partial=1 na=0 unspecified=0' % (n - 1)
        elif kind == 'unspec':
            counts = 'answered=%d partial=0 na=0 unspecified=1' % (n - 1)
        else:
            counts = 'answered=0 partial=0 na=%d unspecified=0' % n
        cases.append((did, label, code, counts, mark))
    # 实现门禁夹具：同一 id 挂一条 undeclared drift，用来证明两级门禁互不影响
    ver = os.path.join(base, 'verify')
    os.makedirs(ver)
    with io.open(os.path.join(ver, 'zz-selftest-answered.verify.json'), 'w',
                 encoding='utf-8', newline='\n') as f:
        json.dump({'demand': 'zz-selftest-answered', 'drift': [
            {'kind': 'undeclared', 'severity': 'low', 'file': 'x.py', 'line': 1,
             'why': '自测：实现多写了需求没声明的一步'}]}, f, ensure_ascii=False, indent=2)
    return dem, cla, ver, cases


def run_selftest(root: Path):
    base = tempfile.mkdtemp(prefix='d10-gate-selftest-')
    gate_path = os.path.join(str(root), 'scripts', 'gate_demand_qa.py')
    dem, cla, ver, cases = build(root, base)
    rows = []
    bad = 0
    for did, label, code, counts, mark in cases:
        p = subprocess.run([sys.executable, gate_path, '--clarify', '--only', did,
                            '--dem-dir', dem, '--clarify-dir', cla],
                           capture_output=True, text=True, encoding='utf-8', errors='replace')
        out = p.stdout or ''
        got_code = p.returncode
        got_counts = next((l.strip() for l in out.splitlines()
                           if l.startswith('answered=')), '<none>')
        got_gate = 'PASS' if re.search(r'GATE PASS', out) else 'FAIL'
        ok = (got_code == code and got_counts == counts
              and ((mark is None) or (mark in out)))
        bad += 0 if ok else 1
        rows.append((did, label, code, got_code, counts, got_counts, got_gate,
                     'OK' if ok else 'MISMATCH'))
        if not ok:
            print('--- %s stdout ---' % did)
            print(out)
    print('%-22s %-20s %4s %4s %-45s %-45s %-5s %s' % (
        'id', 'case', 'want', 'got', 'want counts', 'got counts', 'gate', 'verdict'))
    for r in rows:
        print('%-22s %-20s %4d %4d %-45s %-45s %-5s %s' % r)

    # 第四例：实现门禁 drift 红，且不改变同一条的 clarify 结论
    did = 'zz-selftest-answered'
    pi = subprocess.run([sys.executable, gate_path, '--impl', '--only', did,
                         '--dem-dir', dem, '--verify-dir', ver],
                        capture_output=True, text=True, encoding='utf-8', errors='replace')
    oi = pi.stdout or ''
    impl_ok = (pi.returncode == 1 and 'GATE FAIL' in oi and 'DRIFT   ' in oi)
    pc = subprocess.run([sys.executable, gate_path, '--clarify', '--only', did,
                         '--dem-dir', dem, '--clarify-dir', cla],
                        capture_output=True, text=True, encoding='utf-8', errors='replace')
    clarify_ok = (pc.returncode == 0 and 'GATE PASS' in (pc.stdout or ''))
    ok = impl_ok and clarify_ok
    bad += 0 if ok else 1
    print('%-22s %-20s %4d %4d %-45s %-45s %-5s %s' % (
        did, 'impl drift red / clarify intact', 1, pi.returncode,
        'GATE FAIL + DRIFT', 'FAIL' if 'GATE FAIL' in oi else 'PASS',
        'FAIL', 'OK' if ok else 'MISMATCH'))
    print('   clarify 复跑：exit=%d %s（drift 不影响需求完备门禁）' % (
        pc.returncode, 'PASS' if clarify_ok else 'FAIL'))
    if not ok:
        print(oi)
    print('')
    print('SELFTEST %s (%d/%d)' % ('PASS' if bad == 0 else 'FAIL', len(rows) - bad, len(rows)))
    print('fixtures: %s' % base)
    return 0 if bad == 0 else 1


def selftest(root: Path, ai_root: Path) -> int:
    return run_selftest(root)


def cli(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    _args, root, _ai_root = prepare(argv, USAGE, selftest)
    return run_selftest(root)


if __name__ == '__main__':
    sys.exit(cli())
