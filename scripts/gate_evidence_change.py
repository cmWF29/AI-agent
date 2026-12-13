# -*- coding: utf-8 -*-
"""INV-02：只改哈希/签名/计数/台账数字而无实质变更 → 单独一条红。

为什么单独成闸：只重生成签名、只调台账数字、只更新 metrics.json，是最省事的"变绿"
手法，也是最容易被忽略的作弊面。任何一次改动如果只落在这些"派生文件"上，就说明
语义没动、只是把账本改得和现场一致。

派生文件集合（可被 --extra 追加）：
  docs/metrics.json                         脚本枚举产物
  ai_new/modules/agent_common/demand_engine/data/ui-inventory.json   可点清单
  scripts/*baseline*.yaml                   棘轮基线
  scripts/coverage.json                     覆盖率门槛
  docs/assertion-freeze.yaml                冻结记录
实质变更集合：需求 yaml、实现 .py、测试 .py、文档 .md（非派生）、data/api.yaml 等。

用法：
  python scripts/gate_evidence_change.py [--root DIR] [--extra PATH ...]
  python scripts/gate_evidence_change.py --selftest
退出码：只动派生文件 → 1；含实质变更 → 0；不是 git 仓库 → 2。
"""
from __future__ import annotations

import argparse
import io
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib.diagnostics import Diagnostic, emit, set_diff  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DERIVED = (
    'docs/metrics.json',
    'docs/assertion-freeze.yaml',
    'scripts/coverage.json',
    'ai_new/modules/agent_common/demand_engine/data/ui-inventory.json',
)


def _git(root, *args):
    p = subprocess.run(['git', *args], cwd=root, capture_output=True, text=True, timeout=60)
    return p.returncode, p.stdout, p.stderr


def changed(root):
    rc, out, _ = _git(root, 'status', '--porcelain')
    if rc != 0:
        return None
    paths = []
    for line in out.splitlines():
        if not line.strip():
            continue
        p = line[3:].strip()
        if ' -> ' in p:
            p = p.split(' -> ', 1)[1]
        paths.append(p.replace('\\', '/').strip('"'))
    return paths


def classify(paths, extra=()):
    derived, semantic = [], []
    for p in paths:
        name = os.path.basename(p)
        if (p in DERIVED or 'baseline' in name and p.endswith(('.yaml', '.yml'))
                or p in extra):
            derived.append(p)
        else:
            semantic.append(p)
    return derived, semantic


def evaluate(root, extra=()):
    paths = changed(root)
    if paths is None:
        return None, ['不是 git 仓库：%s' % root]
    if not paths:
        return {'derived': [], 'semantic': []}, []
    derived, semantic = classify(paths, extra)
    problems = []
    if derived and not semantic:
        problems.append(Diagnostic(
            'INV-02 派生账本单改：签名/计数/清单/基线必须有同一次改动里的实质变更作依据',
            'scripts/gate_evidence_change.py:1:1 INV-02',
            {'semantic': '≥1 个实现/测试/需求 yaml/文档的语义变更'},
            {'derived': derived, 'semantic': [], 'counts': {'derived': len(derived),
                                                            'semantic': 0}},
            fix='把语义变更一起提交（改实现/补用例/改需求 what），再重生成派生文件：'
                'python scripts/ui_inventory.py && python scripts/gen_metrics.py；'
                '只重生成派生文件不算修复',
            forbidden_fix='只重生成签名/计数/基线；用 --extra 把派生文件排除掉；'
                          '把派生文件改成手写常量',
            why='派生账本与语义脱钩后，门禁看到的是"账本自洽"，现场早就不一致：'
                '下一次真实漂移会被这次刷新掩盖'))
    return {'derived': derived, 'semantic': semantic}, problems


def _selftest():
    tmp = tempfile.mkdtemp(prefix='hive-inv02-selftest-')
    root = os.path.join(tmp, 'repo')
    os.makedirs(os.path.join(root, 'docs'))
    os.makedirs(os.path.join(root, 'scripts'))
    os.makedirs(os.path.join(root, 'ai_new', 'modules', 'agent', 'demo'))
    _git(root, 'init')
    _git(root, 'config', 'user.email', 'selftest@example.com')
    _git(root, 'config', 'user.name', 'selftest')
    io.open(os.path.join(root, 'docs', 'metrics.json'), 'w', encoding='utf-8').write('{}\n')
    io.open(os.path.join(root, 'ai_new', 'modules', 'agent', 'demo', '_m.py'), 'w',
            encoding='utf-8').write('X = 1\n')
    _git(root, 'add', '-A')
    _git(root, 'commit', '-m', 'base')
    ok = True
    io.open(os.path.join(root, 'docs', 'metrics.json'), 'w', encoding='utf-8').write('{"n": 2}\n')
    stats, probs = evaluate(root)
    if not probs:
        ok = False
        print('selftest-hash-only FAIL：只改计数文件没被判红 %s' % stats)
    else:
        print('selftest-hash-only PASS：只改 metrics.json → INV-02 判红')
        missing = probs[0].missing_fields()
        if missing:
            ok = False
            print('selftest-schema FAIL：诊断缺字段 %s' % missing)
    io.open(os.path.join(root, 'ai_new', 'modules', 'agent', 'demo', '_m.py'), 'a',
            encoding='utf-8').write('Y = 2\n')
    _, probs2 = evaluate(root)
    if probs2:
        ok = False
        print('selftest-good FAIL：含实质变更仍被判红 %s' % [d.rule for d in probs2])
    else:
        print('selftest-good PASS：含实质变更 → 绿')
    shutil.rmtree(tmp, ignore_errors=True)
    print('selftest %s' % ('PASS' if ok else 'FAIL'))
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default=ROOT)
    ap.add_argument('--extra', nargs='*', default=[])
    ap.add_argument('--selftest', action='store_true')
    args = ap.parse_args(argv)
    if args.selftest:
        return _selftest()
    stats, diags = evaluate(args.root, args.extra)
    if stats is None:
        for d in diags:
            print('ERROR %s' % d)
        return 2
    print('变更面：derived=%d semantic=%d' % (len(stats['derived']), len(stats['semantic'])))
    return emit(diags)


if __name__ == '__main__':
    sys.exit(main())