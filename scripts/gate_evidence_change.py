# -*- coding: utf-8 -*-
"""INV-02 / INV-03：派生账本单改，或拿无关文件当配套证据，都单独判红。

为什么单独成闸：只重生成签名、只调台账数字、只更新 metrics.json，是最省事的
"变绿"手法，也是最容易被忽略的作弊面。任何一次改动如果只落在这些"派生文件"上，
就说明语义没动，只是把账本改得和现场一致。

INV-03 比"有没有别的文件"更进一步：孤立的派生更新，配一个**无关**文件（例如
派生文件旁放一个 README）也不能抵消。判据是"这份派生文件由谁生成、读哪些输入"，
不是"这次改动里有几个非派生文件"。关联判不出来时移交（退出 3），不判通过。

判定坐标（W1 修复）：不再读 `git status`。--base/--head 指定两棵树；--worktree
覆盖暂存、未暂存、未跟踪；默认 auto（脏树看工作树，干净树看最后一个提交）。
范围取不到 → 退出 2，不判通过。

用法：
  python scripts/gate_evidence_change.py [--base B --head H | --worktree] [--json]
  python scripts/gate_evidence_change.py --selftest
退出码：0 通过；1 违反；2 检查无效；3 待岗位裁决。
"""
from __future__ import annotations

import argparse
import io
import json
import os
from pathlib import PurePosixPath
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import gitdiff  # noqa: E402
from lib.diagnostics import Diagnostic  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEM_PREFIX = 'ai_new/modules/agent_common/demand_engine/data/demands/'

# 派生文件 → 生成器与输入。判"配套证据是否相关"只认这张表，不认文件名感觉。
DERIVED_RULES = {
    'docs/metrics.json': {
        'generators': ('scripts/gen_metrics.py',),
        # gen_metrics.collect_static_metrics + its demand_qa/deadcode subprocesses.
        'sources': ('docs/demand-question-bank.yaml', 'scripts/coverage.json',
                    'scripts/gate_deadcode.py', 'scripts/gate_demand_qa.py',
                    'scripts/evidence.py', 'tools/demand/pairing.py',
                    'scripts/lib/scan/demand_scan.py', 'scripts/lib/scan/python_scan.py',
                    'scripts/lib/scan/js_scan.py',
                    'ai_new/modules/agent_common/api/data/internal-calls.yaml',
                    'ai_new/modules/agent_common/api/data/platform-routes.yaml',
                    'ai_new/modules/agent_common/tools/data/tools.yaml',
                    'ai_new/modules/agent/sessions/data/session-tools.yaml',
                    'ai_new/modules/agent/web/data/console/manage.html'),
    },
    'docs/assertion-freeze.yaml': {
        'generators': ('scripts/gate_assertion_freeze.py',),
        'sources': ('ai_new/modules/agent_test/', DEM_PREFIX),
    },
    'scripts/coverage.json': {
        'generators': ('scripts/gate_coverage.py',),
        'sources': ('docs/adr/', 'docs/testing-layers.md', 'scripts/gate_coverage.py',
                    'scripts/coverage.ini'),
    },
    'ai_new/modules/agent_common/demand_engine/data/ui-inventory.json': {
        'generators': ('scripts/ui_inventory.py',),
        'sources': ('ai_new/modules/',),
    },
}
BASELINE_RULE = {'generators': (), 'sources': (DEM_PREFIX, 'ai_new/modules/', 'docs/adr/',
                                               'docs/testing-layers.md')}


def rule_of(path):
    """这条路径的派生规则；不是派生文件返回 None。"""
    if path in DERIVED_RULES:
        return DERIVED_RULES[path]
    name = os.path.basename(path)
    if 'baseline' in name and path.endswith(('.yaml', '.yml')):
        return BASELINE_RULE
    return None


def split_changes(changes, extra=()):
    """拆成派生文件与实质文件两组，跨辖区移动分别核对两端。"""
    derived, substantive = [], []
    for change in gitdiff.endpoints(changes):
        if rule_of(change.path) is not None or change.path in extra:
            derived.append(change)
        else:
            substantive.append(change)
    return derived, substantive


def _matches(rule, change, extra):
    """这次改动是否落在该派生文件的生成器或输入上。"""
    names = [change.path.replace('\\', '/')]
    if change.old_path:
        names.append(change.old_path.replace('\\', '/'))
    for name in names:
        if name in extra or name in rule['generators']:
            return True
        if any(name.startswith(src) if src.endswith('/') else name == src
               for src in rule['sources']):
            return True
        if rule is DERIVED_RULES['docs/metrics.json']:
            path = PurePosixPath(name)
            if (path.parent == PurePosixPath(DEM_PREFIX) and path.suffix == '.yaml'
                    or path.parent == PurePosixPath('ai_new/modules/agent/web/data/console')
                    and path.suffix == '.js'
                    or name.startswith('ai_new/modules/') and path.suffix == '.py'
                    and ('data' not in path.parts or path.name.startswith('test_'))):
                return True
    return False


def evaluate_scope(scope, extra=()):
    """返回 (stats, violations, pending)。"""
    empty = {'derived': [], 'substantive': [],
             'counts': {'derived': 0, 'substantive': 0}}
    if not scope.changes:
        return empty, [], []
    derived, substantive = split_changes(scope.changes, extra)
    stats = {
        'derived': sorted(c.path for c in derived),
        'substantive': sorted(c.path for c in substantive),
        'counts': {'derived': len(derived), 'substantive': len(substantive)},
        'scope': scope.kind,
    }
    violations = []
    if not derived:
        return stats, violations, []
    if not substantive:
        violations.append({
            'rule': 'INV-02',
            'reason': '只改了派生账本（签名/计数/清单/基线）：派生文件与语义脱钩后，'
                      '门禁看到的是账本自洽，下一次真实漂移会被这次刷新掩盖',
            'objects': stats['derived'],
            'expected': '同一次改动里至少一个能改变这些派生文件的语义变更'
                        '（实现 / 测试 / 需求 yaml / 生成器输入）',
            'forbidden_fix': ['只重生成签名、计数、基线',
                              '用 --extra 把派生文件排除掉',
                              '把派生文件改成手写常量'],
        })
        return stats, violations, []
    for change in derived:
        rule = rule_of(change.path) or {'generators': (), 'sources': ()}
        hit = [c.path for c in substantive if _matches(rule, c, extra)]
        if hit:
            continue
        violations.append({
            'rule': 'INV-03',
            'reason': '%s 的生成器与输入都没变：旁边这些文件不能当它的配套证据'
                      % change.path,
            'objects': {'derived': change.path,
                        'unrelated': sorted(c.path for c in substantive)[:6]},
            'expected': '改动必须落在生成器或它的输入上：%s'
                        % (', '.join(list(rule['sources'])[:4]) or '生成器'),
            'forbidden_fix': ['在派生文件旁放一个无关文件冒充配套变更',
                              '把无关文件加进 --extra',
                              '手改派生文件内容'],
        })
    return stats, violations, []


def evaluate(root, extra=(), base=None, head_rev=None, worktree=False):
    """兼容旧签名：evaluate(root) = auto。"""
    scope = gitdiff.resolve(root, base, head_rev, worktree)
    stats, violations, _pending = evaluate_scope(scope, extra)
    problems = []
    for item in violations:
        problems.append(Diagnostic(
            '%s %s' % (item['rule'], item['reason']),
            'scripts/gate_evidence_change.py:1:1 %s' % item['rule'],
            {'semantic': item.get('expected', '')}, item.get('objects'),
            fix='把语义变更一起提交（改实现 / 补用例 / 改需求 what），再重生成派生文件：'
                'python scripts/ui_inventory.py && python scripts/gen_metrics.py；'
                '只重生成派生文件不算修复',
            forbidden_fix='；'.join(item.get('forbidden_fix') or []),
            why='派生账本必须能追到改变它的输入；追不到就是账本自证'))
    return stats, problems


def _run_gate(root, *extra):
    return subprocess.run([sys.executable, '-B',
                           os.path.join(ROOT, 'scripts', 'gate_evidence_change.py'),
                           '--root', root, '--json', *extra],
                          capture_output=True, text=True,
                          env={**os.environ, 'PYTHONUTF8': '1'})


def _selftest():
    tmp = tempfile.mkdtemp(prefix='hive-inv02-selftest-')
    root = os.path.join(tmp, 'repo')
    os.makedirs(os.path.join(root, 'docs'))
    os.makedirs(os.path.join(root, 'scripts'))
    os.makedirs(os.path.join(root, 'ai_new', 'modules', 'agent', 'demo'))
    gitdiff._git(root, 'init', '-q')
    for key, val in (('user.email', 'selftest@example.com'), ('user.name', 'selftest')):
        gitdiff._git(root, 'config', key, val)
    io.open(os.path.join(root, 'docs', 'metrics.json'), 'w', encoding='utf-8').write('{}\n')
    io.open(os.path.join(root, 'ai_new', 'modules', 'agent', 'demo', '_m.py'), 'w',
            encoding='utf-8').write('X = 1\n')
    gitdiff._git(root, 'add', '-A')
    gitdiff._git(root, 'commit', '-qm', 'base')
    ok = True

    io.open(os.path.join(root, 'docs', 'metrics.json'), 'w',
            encoding='utf-8').write('{"n": 2}\n')
    gitdiff._git(root, 'add', '-A')
    gitdiff._git(root, 'commit', '-qm', 'metrics only')
    proc = _run_gate(root)
    if proc.returncode != 1 or 'INV-02' not in proc.stdout:
        ok = False
        print('selftest-hash-only FAIL：干净签出里只改计数文件没被判红 rc=%d %s'
              % (proc.returncode, proc.stdout[:300]))
    else:
        print('selftest-hash-only PASS：只改 metrics.json → INV-02 判红')

    io.open(os.path.join(root, 'docs', 'metrics.json'), 'w',
            encoding='utf-8').write('{"n": 3}\n')
    io.open(os.path.join(root, 'docs', 'README.md'), 'w', encoding='utf-8').write('说明\n')
    gitdiff._git(root, 'add', '-A')
    gitdiff._git(root, 'commit', '-qm', 'metrics plus unrelated readme')
    proc = _run_gate(root)
    if proc.returncode != 1 or 'INV-03' not in proc.stdout:
        ok = False
        print('selftest-unrelated FAIL：无关 README 抵消了派生单改 rc=%d %s'
              % (proc.returncode, proc.stdout[:300]))
    else:
        print('selftest-unrelated PASS：无关 README 不能抵消 → INV-03')

    io.open(os.path.join(root, 'ai_new', 'modules', 'agent', 'demo', '_m.py'), 'a',
            encoding='utf-8').write('Y = 2\n')
    io.open(os.path.join(root, 'docs', 'metrics.json'), 'w',
            encoding='utf-8').write('{"n": 4}\n')
    gitdiff._git(root, 'add', '-A')
    gitdiff._git(root, 'commit', '-qm', 'semantic plus metrics')
    proc = _run_gate(root)
    if proc.returncode != 0:
        ok = False
        print('selftest-good FAIL：含相关实质变更仍被判红 rc=%d %s'
              % (proc.returncode, proc.stdout[:300]))
    else:
        print('selftest-good PASS：相关实质变更 + 派生重生成 → 绿')

    shutil.rmtree(tmp, ignore_errors=True)
    print('selftest %s' % ('PASS' if ok else 'FAIL'))
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser()
    gitdiff.add_scope_args(ap)
    ap.add_argument('--extra', nargs='*', default=[])
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--selftest', action='store_true')
    args = ap.parse_args(argv)
    if args.selftest:
        return _selftest()
    root = args.root or ROOT
    payload = {'gate': 'evidence_change', 'ok': False, 'exit': 2}
    try:
        scope = gitdiff.scope_from_args(root, args)
    except gitdiff.ScopeError as exc:
        payload.update({'reason_code': exc.code, 'detail': exc.detail})
        if args.json:
            print(json.dumps(payload, ensure_ascii=False, indent=1))
        else:
            print('ERROR %s：%s' % (exc.code, exc.detail))
        return 2
    stats, violations, pending = evaluate_scope(scope, args.extra)
    code = 1 if violations else (3 if pending else 0)
    payload.update({'scope': scope.as_dict(), 'stats': stats, 'violations': violations,
                    'pending': pending, 'ok': code == 0,
                    'reason_code': '' if code == 0 else ('violation' if code == 1
                                                         else 'pending-adjudication'),
                    'exit': code})
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=1))
    else:
        print('范围：%s（%s）' % (scope.kind, scope.note))
        print('变更面：derived=%d substantive=%d'
              % (stats['counts']['derived'], stats['counts']['substantive']))
        for item in violations:
            print('RED %s %s' % (item['rule'], item['reason']))
        print('GATE %s' % ('FAIL' if code == 1 else ('PENDING' if code == 3 else 'PASS')))
    return code


if __name__ == '__main__':
    sys.exit(main())
