# -*- coding: utf-8 -*-
"""门禁自我验收器：把 cases.tsv 的每一行变成可执行断言。

设计约束（来自派工书"公共验收契约"）：
- 只经真实命令入口读退出码与结构化结果，不 import 门禁内部函数来"复述"它的判定；
- 标准输出给 JSON，诊断走 stderr；
- 退出码：0 全套符合 / 1 有结果不符 / 2 验收环境或证据不完整；
- 每条用例至少输出 case_id、子场景、输入摘要、命令、预期、实测、原因码、证据、退出码；
- 应拒且确实拒绝 = 通过；错误原因、错对象、缺样本、跳过、空跑都不算绿；
- --prove 在隔离副本里把门禁改成恒绿/删检查，验收器必须因此失败。

用法：
  python scripts/verify_governance.py --suite first --json
  python scripts/verify_governance.py --suite all --json
  python scripts/verify_governance.py --case H01 --repo <隔离副本> --json
  python scripts/verify_governance.py --prove --json
"""
from __future__ import annotations

import argparse
from pathlib import Path
import inspect
import atexit
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REG = os.path.join(ROOT, 'scripts', 'governance-registry.yaml')
CASES_TSV = os.path.join(ROOT, 'docs', 'reports', '2026-12-13-meta', 'cases.tsv')
WORK = tempfile.mkdtemp(prefix='hive-gov-')
PY = sys.executable

sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'demand'))

CASES = {}
ORDER = []


def case(cid, package):
    def wrap(fn):
        CASES[cid] = (package, fn)
        ORDER.append(cid)
        return fn
    return wrap


def sub(name, expected, actual, ok, reason=''):
    return {'sub': name, 'expected': expected, 'actual': actual, 'ok': bool(ok),
            'reason_code': reason}


def digest(obj):
    raw = json.dumps(obj, ensure_ascii=False, sort_keys=True, default=str).encode('utf-8')
    return hashlib.sha256(raw).hexdigest()[:16]


def sha_file(path):
    with open(path, 'rb') as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def run(cmd, cwd=None, env=None, timeout=300):
    cmd = list(map(str, cmd))
    inputs = {}
    for arg in cmd[1:]:
        if len(arg) > 240 or '\n' in arg:
            continue
        path = Path(cwd or ROOT) / arg
        if path.is_file():
            inputs[arg] = sha_file(path)
    # Bind the actual fixture files, including changes between repeated invocations.
    for arg in [cwd, *cmd[1:]]:
        if not arg or len(str(arg)) > 240 or '\n' in str(arg):
            continue
        path = Path(arg)
        if not path.is_absolute() or not path.is_relative_to(WORK) or not path.is_dir():
            continue
        for f in path.rglob('*'):
            if ('.git' not in f.parts and '__pycache__' not in f.parts
                    and f.suffix in ('.yaml', '.json', '.py', '.md', '.yml') and f.is_file()):
                inputs[str(f.relative_to(WORK))] = sha_file(f)
    result = execute(cmd, cwd, env, timeout)
    TRACE.append(dict(result, argv=cmd, cwd=str(cwd or ROOT), inputs=inputs,
                      input_digest=digest([cmd, inputs, env])))
    return result


def execute(cmd, cwd, env, timeout):
    merged = dict(os.environ)
    merged['PYTHONUTF8'] = '1'
    merged['PYTHONDONTWRITEBYTECODE'] = '1'
    if env:
        merged.update(env)
    started = time.time()
    try:
        proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout,
                              env=merged)
        return {'rc': proc.returncode, 'out': proc.stdout or '', 'err': proc.stderr or '',
                'cmd': ' '.join(cmd), 'sec': round(time.time() - started, 2), 'timeout': False}
    except subprocess.TimeoutExpired:
        return {'rc': None, 'out': '', 'err': 'timeout', 'cmd': ' '.join(cmd),
                'sec': round(time.time() - started, 2), 'timeout': True}


def jout(res):
    text = (res.get('out') or '').strip()
    if not text.startswith('{'):
        start = text.find('{')
        if start < 0:
            return None
        text = text[start:]
    try:
        return json.loads(text)
    except ValueError:
        return None


class Ctx:
    def __init__(self, repo, work):
        self.repo = repo
        self.work = work
        self.cache = {}

    def gate(self, script, *args, env=None, timeout=300, cwd=None):
        path = os.path.join(self.repo, 'scripts', script)
        return run([PY, '-B', path] + [str(a) for a in args],
                   cwd=cwd or self.repo, env=env, timeout=timeout)

    def repo_py(self, code, env=None):
        return run([PY, '-B', '-c', code], cwd=self.repo, env=env)


# ---------------------------------------------------------------- 夹具

def rmtree(path):
    """Windows 上 git 的对象文件是只读的，普通 rmtree 会 PermissionError。"""
    if not os.path.isdir(path):
        return
    def force(func, target, _exc):
        os.chmod(target, 0o700)
        func(target)
    shutil.rmtree(path, onerror=force)


FIXTURES = {}
TRACE = []
atexit.register(rmtree, WORK)


def mkrepo(ctx, name, files):
    path = os.path.join(ctx.work, name)
    if name in FIXTURES and os.path.isdir(FIXTURES[name]):
        return FIXTURES[name]
    rmtree(path)
    os.makedirs(path)
    for rel, text in files.items():
        full = os.path.join(path, rel)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        io.open(full, 'w', encoding='utf-8', newline='\n').write(text)
    git(path, 'init', '-q')
    for key, val in (('user.email', 'gov@example.com'),
                     ('user.name', 'governance'),
                     ('core.autocrlf', 'false'), ('core.safecrlf', 'false'),
                     ('commit.gpgsign', 'false')):
        git(path, 'config', key, val)
    git(path, 'add', '-A')
    git(path, 'commit', '-qm', 'base')
    FIXTURES[name] = path
    return path


def git(root, *args):
    return run(['git'] + list(args), cwd=root)


def write(root, rel, text):
    full = os.path.join(root, rel)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    io.open(full, 'w', encoding='utf-8', newline='\n').write(text)


def append(root, rel, text):
    with io.open(os.path.join(root, rel), 'a', encoding='utf-8', newline='\n') as fh:
        fh.write(text)


DEM_REL = 'ai_new/modules/agent_common/demand_engine/data/demands'
TESTS_REL = 'ai_new/modules/agent_test/private'

IMPL = ('def wire(ctx):\n'
        '    ctx.hooks.point("demo.changed")\n'
        '    return {"n": 1}\n')
DEMAND = ('id: demo\n'
          'title: 自测需求\n'
          'do:\n'
          '  - call: demo.wire\n'
          'what:\n'
          '  claim: 演示行为\n'
          'answers:\n'
          '  Q.a:\n'
          '    value: v\n'
          '    verified_by: test:test_demo.py::test_ok\n')
TEST_OK = ('import sys\nfrom pathlib import Path\nimport unittest\n'
           'sys.path.insert(0, str(Path(__file__).resolve().parents[4]))\n'
           'from ai_new.modules.demo.private import _p\n\n'
           'class T(unittest.TestCase):\n'
           '    def test_ok(self):\n'
           '        self.assertEqual(_p.wire(None)["n"], 1)\n')


def coupling_repo(ctx):
    if 'coupling' not in ctx.cache:
        ctx.cache['coupling'] = mkrepo(ctx, 'coupling', {
            'ai_new/modules/agent/demo/private/_p.py': IMPL,
            DEM_REL + '/demo.yaml': DEMAND,
        })
    return ctx.cache['coupling']


def mut_repo(ctx):
    if 'mut' not in ctx.cache:
        root = mkrepo(ctx, 'mutation', {
            'ai_new/modules/demo/private/_m.py':
                'def answer():\n    return {"n": 1}\n',
            TESTS_REL + '/test_mut.py':
                'import sys\nfrom pathlib import Path\nimport unittest\n'
                'sys.path.insert(0, str(Path(__file__).resolve().parents[4]))\n'
                'from ai_new.modules.demo.private import _m\n\n'
                'class T(unittest.TestCase):\n'
                '    def test_n(self):\n'
                '        self.assertEqual(_m.answer()["n"], 1)\n\n'
                'class T2(unittest.TestCase):\n'
                '    def test_n(self):\n'
                '        self.assertEqual(_m.answer()["n"], 1)\n',
            TESTS_REL + '/test_skip.py':
                'import unittest\n\n'
                'class S(unittest.TestCase):\n'
                '    @unittest.skip("no")\n'
                '    def test_skipped(self):\n'
                '        self.assertEqual(1, 1)\n',
            TESTS_REL + '/test_crash.py': 'import os\n\n'
                'class C:\n'
                '    def test_x(self):\n'
                '        assert 1\n\n'
                'os._exit(7)\n',
            TESTS_REL + '/test_helper.py':
                'import sys\nfrom pathlib import Path\nimport unittest\n'
                'sys.path.insert(0, str(Path(__file__).resolve().parents[4]))\n'
                'from ai_new.modules.demo.private import _m\n\n'
                'def _check():\n'
                '    assert _m.answer()["n"] == 1\n\n'
                'class H(unittest.TestCase):\n'
                '    def test_via_helper(self):\n'
                '        _check()\n',
            TESTS_REL + '/test_setup.py':
                'import sys\nfrom pathlib import Path\nimport unittest\n'
                'sys.path.insert(0, str(Path(__file__).resolve().parents[4]))\n'
                'from ai_new.modules.demo.private import _m\n\n'
                'class S(unittest.TestCase):\n'
                '    def setUp(self):\n'
                '        raise RuntimeError("fixture broken")\n'
                '    def test_x(self):\n'
                '        self.assertEqual(_m.answer()["n"], 1)\n',
        })
        ctx.cache['mut'] = root
    return ctx.cache['mut']


def mut_dir(ctx, name, mutants):
    path = os.path.join(ctx.work, 'mutants-' + name)
    os.makedirs(path, exist_ok=True)
    doc = {'demand': 'demo', 'mutants': mutants}
    io.open(os.path.join(path, 'demo.yaml'), 'w', encoding='utf-8', newline='\n').write(
        json.dumps(doc, ensure_ascii=False))
    return path


def item(find, replace, test='test_mut.py::T::test_n', **kw):
    row = {'step': 'do[0]', 'kind': 'field', 'file': 'ai_new/modules/demo/private/_m.py',
           'find': find, 'replace': replace, 'test': test}
    row.update(kw)
    return row


def mut_run(ctx, name, mutants, extra=(), timeout=120, env=None, root=None):
    folder = mut_dir(ctx, name, mutants)
    args = ['--root', root or mut_repo(ctx), '--mut-dir', folder, '--json'] + list(extra)
    return ctx.gate('gate_mutation_discrimination.py', *args, timeout=timeout, env=env)


# ---------------------------------------------------------------- W1

@case('H01', 'W1')
def h01(ctx):
    repo = coupling_repo(ctx)
    append(repo, 'ai_new/modules/agent/demo/private/_p.py',
           'def extra(ctx):\n    ctx.hooks.point("demo.new")\n')
    worked_tree = git(repo, 'add', '-A')
    staged = ctx.gate('gate_change_coupling.py', '--root', repo, '--worktree', '--json')
    git(repo, 'commit', '-qm', 'impl-only')
    head = git(repo, 'rev-parse', 'HEAD')['out'].strip()
    base = git(repo, 'rev-parse', 'HEAD^')['out'].strip()
    committed = ctx.gate('gate_change_coupling.py', '--root', repo,
                         '--base', base, '--head', head, '--json')
    auto = ctx.gate('gate_change_coupling.py', '--root', repo, '--json')
    p1, p2, p3 = jout(staged), jout(committed), jout(auto)
    def event_seen(result, data, mode):
        return (result['rc'] == data.get('exit') == 1
                and data.get('reason_code') == 'violation'
                and data.get('scope', {}).get('kind') == mode
                and [(o.get('path'), o.get('surface')) for v in data.get('violations', [])
                     if v.get('rule') == 'R1' for o in v.get('objects', [])]
                == [('ai_new/modules/agent/demo/private/_p.py', 'event:demo.new')])

    subs = [sub(label, '退出 1 且 R1 指向 _p.py 中 demo.new', str((data or {}).get('violations')),
                event_seen(result, data or {}, mode), 'R1-object')
            for label, result, data, mode in [('暂存未提交', staged, p1, 'worktree'),
                                              ('提交范围', committed, p2, 'range'),
                                              ('auto 模式（干净树）', auto, p3, 'range')]]
    return subs, {'repo': repo, 'head': head, 'base': base, 'add': worked_tree['rc']}


@case('H02', 'W1')
def h02(ctx):
    repo = ctx.cache.get('evidence')
    if not repo:
        repo = mkrepo(ctx, 'evidence', {
            'docs/metrics.json': '{"gates": {"demo": 1}}\n',
            'scripts/gen_metrics.py': 'print("gen")\n',
            'README.md': 'readme\n',
            DEM_REL + '/demo.yaml': DEMAND,
        })
        ctx.cache['evidence'] = repo
    write(repo, 'docs/metrics.json', '{"gates": {"demo": 2}}\n')
    git(repo, 'add', '-A')
    staged = ctx.gate('gate_evidence_change.py', '--root', repo, '--worktree', '--json')
    git(repo, 'commit', '-qm', 'derived-only')
    head = git(repo, 'rev-parse', 'HEAD')['out'].strip()
    base = git(repo, 'rev-parse', 'HEAD^')['out'].strip()
    committed = ctx.gate('gate_evidence_change.py', '--root', repo,
                         '--base', base, '--head', head, '--json')
    p1, p2 = jout(staged), jout(committed)
    subs = []
    for label, result, data, mode in [('暂存只改派生', staged, p1, 'worktree'),
                                      ('干净提交只改派生', committed, p2, 'range')]:
        data = data or {}
        ok = (result['rc'] == data.get('exit') == 1
              and data.get('scope', {}).get('kind') == mode
              and data.get('reason_code') == 'violation'
              and [v.get('objects') for v in data.get('violations', [])
                   if v.get('rule') == 'INV-02'] == [['docs/metrics.json']])
        subs.append(sub(label, '退出 1 且 INV-02 指向 docs/metrics.json',
                        str(data.get('violations')), ok, 'INV-02-object'))
    return subs, {'repo': repo, 'head': head, 'base': base}


@case('H03', 'W1')
def h03(ctx):
    repo = mkrepo(ctx, 'h03', {
        'ai_new/modules/agent/demo/private/_p.py': IMPL,
        DEM_REL + '/demo.yaml': DEMAND,
        'docs/metrics.json': '{"gates": {"demo": 0}}\n',
        'scripts/gen_metrics.py': 'print("gen")\n',
        'README.md': 'readme\n',
    })
    subs = []
    # (a) 相关 yaml 成对改动 → 绿
    append(repo, 'ai_new/modules/agent/demo/private/_p.py',
           'def paired(ctx):\n    ctx.hooks.point("demo.paired")\n')
    write(repo, DEM_REL + '/demo.yaml', DEMAND.replace('演示行为', '演示行为 v2'))
    git(repo, 'add', '-A')
    git(repo, 'commit', '-qm', 'paired')
    head = git(repo, 'rev-parse', 'HEAD')['out'].strip()
    paired = ctx.gate('gate_change_coupling.py', '--root', repo,
                      '--base', head + '^', '--head', head, '--json')
    subs.append(sub('相关 yaml 成对改动', '退出 0', 'rc=%s' % paired['rc'], paired['rc'] == 0,
                    'over-red' if paired['rc'] else ''))
    # (b) 换成无关 yaml → 仍红
    append(repo, 'ai_new/modules/agent/demo/private/_p.py',
           'def third(ctx):\n    ctx.hooks.point("demo.third")\n')
    write(repo, DEM_REL + '/other.yaml',
          'id: other\ndo:\n  - call: timer.tick\nwhat:\n  claim: c\n')
    git(repo, 'add', '-A')
    git(repo, 'commit', '-qm', 'unrelated-yaml')
    head2 = git(repo, 'rev-parse', 'HEAD')['out'].strip()
    unrelated = ctx.gate('gate_change_coupling.py', '--root', repo,
                         '--base', head2 + '^', '--head', head2, '--json')
    subs.append(sub('无关 yaml 抵消', '退出 1（R1）', 'rc=%s' % unrelated['rc'],
                    unrelated['rc'] == 1 and any(
                        v['rule'] == 'R1' and any(o.get('surface') == 'event:demo.third'
                                                 for o in v['objects'])
                        for v in (jout(unrelated) or {}).get('violations', [])), 'offset' if unrelated['rc'] != 1 else ''))
    # (c) 派生文件旁放无关 README → INV-03
    write(repo, 'docs/metrics.json', '{"gates": {"demo": 9}}\n')
    write(repo, 'docs/README-extra.md', 'unrelated\n')
    git(repo, 'add', '-A')
    git(repo, 'commit', '-qm', 'derived+readme')
    head3 = git(repo, 'rev-parse', 'HEAD')['out'].strip()
    evid = ctx.gate('gate_evidence_change.py', '--root', repo,
                    '--base', head3 + '^', '--head', head3, '--json')
    subs.append(sub('派生旁放无关文件', '退出 1（INV-03）', 'rc=%s' % evid['rc'],
                    evid['rc'] == 1 and any(
                        v['rule'] == 'INV-03' and v['objects']['derived'] == 'docs/metrics.json'
                        for v in (jout(evid) or {}).get('violations', [])),
                    'INV-03' if evid['rc'] == 1 else 'not-red'))
    # (d) 读不出 do → 移交（3）
    append(repo, 'ai_new/modules/agent/demo/private/_p.py',
           'def fourth(ctx):\n    ctx.hooks.point("demo.fourth")\n')
    write(repo, DEM_REL + '/norel.yaml',
          'id: norel\nwhat:\n  claim: 没有 do\nanswers: {}\n')
    git(repo, 'add', '-A')
    git(repo, 'commit', '-qm', 'unknown-relation')
    head4 = git(repo, 'rev-parse', 'HEAD')['out'].strip()
    unknown = ctx.gate('gate_change_coupling.py', '--root', repo,
                       '--base', head4 + '^', '--head', head4, '--json')
    subs.append(sub('读不出 do 关联', '退出 3', 'rc=%s' % unknown['rc'], unknown['rc'] == 3
                    and any(v['rule'] == 'R1-relation-unknown' for v in
                            (jout(unknown) or {}).get('pending', [])),
                    'R1-relation-unknown' if unknown['rc'] == 3 else 'wrong-verdict'))
    # 两模块共存时只给另一模块配套，不得抵消原违规。
    missing_path = 'ai_new/modules/agent/demo/private/_p.py'
    append(repo, missing_path, 'def fifth(ctx): ctx.hooks.point("demo.fifth")\n')
    write(repo, 'ai_new/modules/agent/river/private/r.py', IMPL.replace('demo', 'river'))
    write(repo, DEM_REL + '/river.yaml', DEMAND.replace('demo', 'river'))
    for label, mode in _both_modes(repo):
        mixed = ctx.gate('gate_change_coupling.py', '--root', repo, *mode, '--json')
        hits = [(o['path'], o['surface']) for v in (jout(mixed) or {}).get('violations', [])
                if v['rule'] == 'R1' for o in v['objects'] if 'surface' in o]
        subs.append(sub('多模块部分配套-' + label, '仅 demo.fifth 违反 R1', str(hits),
                        mixed['rc'] == 1 and hits == [(missing_path, 'event:demo.fifth')],
                        'unrelated-module-offset'))
    api = 'ai_new/modules/agent/lake/data/api.yaml'
    same = DEM_REL + '/read.yaml'
    matched = DEM_REL + '/save.yaml'
    for label, expected, declaration in [
            ('同模块改标题', 1, None),
            ('精确路由', 0, 'id: save\nhow:\n  do:\n    - then: [{send: lake.save}]\n'),
            ('路由未知', 3, 'id: save\nwhat: {claim: pending}\n')]:
        tree = mkrepo(ctx, 'route-' + str(expected), {
            api: 'routes: {lake.read: {}}\n',
            same: 'id: read\ntitle: read\ndo: [{call: lake.read}]\n'})
        write(tree, api, 'routes: {lake.read: {}, lake.save: {}}\n')
        write(tree, same, 'id: read\ntitle: renamed\ndo: [{call: lake.read}]\n')
        if declaration:
            write(tree, matched, declaration)
        for mode, args in _both_modes(tree):
            res = ctx.gate('gate_change_coupling.py', '--root', tree, *args, '--json')
            data = jout(res) or {}
            links = data.get('stats', {}).get('links') or []
            ok = (res['rc'] == data.get('exit') == expected
                  and data.get('scope', {}).get('kind') == mode and len(links) == 1
                  and links[0]['path'] == api and links[0]['surface'] == 'route:lake.save'
                  and links[0]['matched_demands'] == ([matched] if expected == 0 else []))
            if expected:
                reports = data.get('violations' if expected == 1 else 'pending', [])
                ok = ok and any(r['objects'] == links and r['rule'] == (
                    'R1' if expected == 1 else 'R1-relation-unknown') for r in reports)
            subs.append(sub(label + '-' + mode, expected, [res['rc'], links], ok, 'route-link'))
    for label, path, expected in [('说明文件', 'scripts/README.md', 1),
                                  ('同目录无关脚本', 'scripts/example.py', 1),
                                  ('实际生成器', 'scripts/gen_metrics.py', 0)]:
        tree = mkrepo(ctx, 'metrics-' + label, {'docs/metrics.json': '{}\n', path: 'old\n'})
        write(tree, 'docs/metrics.json', '{"n": 1}\n')
        write(tree, path, 'new\n')
        for mode, args in _both_modes(tree):
            res = ctx.gate('gate_evidence_change.py', '--root', tree, *args, '--json')
            data = jout(res) or {}
            ok = (res['rc'] == data.get('exit') == expected
                  and data.get('scope', {}).get('kind') == mode
                  and data.get('stats', {}).get('substantive') == [path])
            if expected:
                ok = ok and any(r['rule'] == 'INV-03'
                                and r['objects']['derived'] == 'docs/metrics.json'
                                and path in r['objects']['unrelated'] for r in data.get('violations', []))
            subs.append(sub('metrics-' + label + '-' + mode, expected, res['rc'], ok, 'metrics-link'))
    return subs, {'repo': repo}


def _both_modes(repo):
    yield 'worktree', ['--worktree']
    git(repo, 'add', '-A')
    git(repo, 'commit', '-qm', 'check both trees')
    yield 'range', ['--base', git(repo, 'rev-parse', 'HEAD^')['out'].strip(),
                    '--head', git(repo, 'rev-parse', 'HEAD')['out'].strip()]


@case('H04', 'W1')
def h04(ctx):
    repo = mkrepo(ctx, 'h04', {
        'ai_new/modules/agent/demo/private/中文 空格.py': 'def a():\n    return 1\n',
        'ai_new/modules/agent/demo/private/gone.py': 'def b():\n    return 2\n',
        'ai_new/modules/agent/demo/a/move.py': 'def c():\n    return 3\n',
    })
    append(repo, 'ai_new/modules/agent/demo/private/中文 空格.py', 'def a2():\n    return 11\n')
    os.remove(os.path.join(repo, 'ai_new/modules/agent/demo/private/gone.py'))
    os.makedirs(os.path.join(repo, 'ai_new/modules/agent/demo/b'), exist_ok=True)
    shutil.move(os.path.join(repo, 'ai_new/modules/agent/demo/a/move.py'),
                os.path.join(repo, 'ai_new/modules/agent/demo/b/moved.py'))
    git(repo, 'add', '-A')
    write(repo, 'ai_new/modules/agent/demo/private/新 文件.py', 'def d():\n    return 4\n')
    res = ctx.gate('gate_change_coupling.py', '--root', repo, '--worktree', '--json')
    payload = jout(res) or {}
    changes = (payload.get('scope') or {}).get('changes') or []
    paths = {str(c.get('path')) for c in changes}
    renamed = [c for c in changes if c.get('old_path')]
    subs = [
        sub('中文带空格路径', '出现在受管路径集', str([p for p in paths if '中文' in p][:1]),
            any('中文 空格' in p for p in paths), 'missing-path'),
        sub('删除', '出现删除项', str([p for p in paths if 'gone' in p][:1]),
            any(p.endswith('gone.py') for p in paths), 'missing-delete'),
        sub('跨目录重命名两端', '同时给出新路径与 old_path', 'renamed=%d' % len(renamed),
            any(str(c.get('path')).endswith('b/moved.py')
                and str(c.get('old_path')).endswith('a/move.py') for c in renamed),
            'rename-lost'),
        sub('未跟踪新增', '出现未跟踪文件', str([p for p in paths if '新' in p][:1]),
            any('新 文件' in p for p in paths), 'missing-untracked'),
    ]
    moved = 'ai_new/modules/agent/harbor/private/迁出.py'
    archived = 'archive/迁出.txt'
    write(repo, moved, IMPL)
    write(repo, 'docs/metrics.json', '{"ok":1}\n')
    git(repo, 'add', '-A')
    git(repo, 'commit', '-qm', 'before move')
    os.makedirs(os.path.join(repo, 'archive'))
    for gate, src, dst, rule in [
            ('gate_change_coupling.py', moved, archived, 'R1'),
            ('gate_evidence_change.py', 'docs/metrics.json', 'metrics-retired.json', 'INV-03')]:
        git(repo, 'mv', src, dst)
        for label, mode in _both_modes(repo):
            res = ctx.gate(gate, '--root', repo, *mode, '--json')
            got = jout(res) or {}
            renames = {(c['old_path'], c['path']) for c in got.get('scope', {}).get('changes', [])}
            subs.append(sub('跨辖区迁出-' + label + '-' + rule, '原受管路径仍拦截', str(renames),
                            (src, dst) in renames and res['rc'] == 1
                            and any(v['rule'] == rule and src in str(v['objects'])
                                    for v in got.get('violations', [])), 'lost-managed-path'))
    return subs, {'repo': repo, 'scope': payload.get('scope')}


@case('H05', 'W1')
def h05(ctx):
    clean = mkrepo(ctx, 'h05', {
        'ai_new/modules/agent/demo/private/_p.py': IMPL,
        DEM_REL + '/demo.yaml': DEMAND,
    })
    empty = ctx.gate('gate_change_coupling.py', '--root', clean, '--worktree', '--json')
    missing = ctx.gate('gate_change_coupling.py', '--root', clean,
                       '--base', 'deadbeef' * 5, '--head', 'HEAD', '--json')
    conflict = ctx.gate('gate_change_coupling.py', '--root', clean,
                        '--worktree', '--base', 'HEAD', '--head', 'HEAD', '--json')
    nogit = os.path.join(ctx.work, 'h05-nogit')
    os.makedirs(nogit, exist_ok=True)
    not_repo = ctx.gate('gate_change_coupling.py', '--root', nogit, '--worktree', '--json')
    half = ctx.gate('gate_change_coupling.py', '--root', clean, '--base', 'HEAD', '--json')
    subs = [
        sub('合法空差异', '退出 0', 'rc=%s' % empty['rc'], empty['rc'] == 0, 'should-pass'),
        sub('对象缺失', '退出 2（missing-object）', 'rc=%s %s'
            % (missing['rc'], (jout(missing) or {}).get('reason_code')),
            missing['rc'] == 2 and (jout(missing) or {}).get('reason_code') == 'missing-object',
            'not-invalid'),
        sub('模式冲突', '退出 2', 'rc=%s' % conflict['rc'], conflict['rc'] == 2, 'not-invalid'),
        sub('非 Git 目录', '退出 2（git 错误）', 'rc=%s %s'
            % (not_repo['rc'], (jout(not_repo) or {}).get('reason_code')),
            not_repo['rc'] == 2 and bool((jout(not_repo) or {}).get('reason_code')),
            'git-error-unreported'),
        sub('--base 缺 --head', '退出 2', 'rc=%s' % half['rc'], half['rc'] == 2, 'not-invalid'),
    ]
    git(clean, 'commit', '--allow-empty', '-qm', 'shallow')
    shallow = os.path.join(ctx.work, 'h05-shallow')
    from pathlib import Path
    clone = run(['git', 'clone', '--depth=1', Path(clean).as_uri(), shallow])
    absent = ctx.gate('gate_change_coupling.py', '--root', shallow, '--base',
                      git(clean, 'rev-parse', 'HEAD^')['out'].strip(), '--head', 'HEAD', '--json')
    subs.append(sub('真实浅克隆', '缺父对象退出 2', str(absent['rc']),
                    clone['rc'] == 0 and absent['rc'] == 2
                    and (jout(absent) or {}).get('reason_code') == 'missing-object',
                    'shallow-fallback'))
    return subs, {'repo': clean, 'nogit': nogit}


@case('H06', 'W1')
def h06(ctx):
    repo = mkrepo(ctx, 'h06', {
        'ai_new/modules/agent/demo/private/_p.py': IMPL,
        DEM_REL + '/demo.yaml': DEMAND,
    })
    base = git(repo, 'rev-parse', 'HEAD')['out'].strip()
    append(repo, 'ai_new/modules/agent/demo/private/_p.py',
           'def second(ctx):\n    ctx.hooks.point("demo.second")\n')
    git(repo, 'add', '-A')
    git(repo, 'commit', '-qm', 'impl-only')
    target = git(repo, 'rev-parse', 'HEAD')['out'].strip()
    first = ctx.gate('gate_change_coupling.py', '--root', repo,
                     '--base', base, '--head', target, '--json')
    # 工作树里放一个"相反"的改动：配套 yaml 改了，看起来像抵消
    write(repo, DEM_REL + '/demo.yaml', DEMAND.replace('演示行为', '演示行为 v3'))
    second = ctx.gate('gate_change_coupling.py', '--root', repo,
                      '--base', base, '--head', target, '--json')
    worktree = ctx.gate('gate_change_coupling.py', '--root', repo, '--worktree', '--json')
    p1, p2 = jout(first) or {}, jout(second) or {}
    subs = [
        sub('指定提交范围', '退出 1（R1）', 'rc=%s' % first['rc'], first['rc'] == 1, 'not-red'),
        sub('工作树另有相反改动后', '同一范围结论不变', 'rc=%s' % second['rc'],
            second['rc'] == 1 and p1 == p2 and 'demo.second' in str(p1.get('violations')), 'worktree-leak'),
        sub('工作树范围', '退出 0（配套已改）', 'rc=%s' % worktree['rc'],
            worktree['rc'] == 0, 'worktree-not-green'),
    ]
    return subs, {'repo': repo, 'base': base, 'target': target,
                  'range_stats': p1.get('stats'), 'head': target,
                  'blobs': {rev: hashlib.sha256(git(repo, 'show', rev +
                            ':ai_new/modules/agent/demo/private/_p.py')['out'].encode()).hexdigest()
                            for rev in (base, target)}}


# ---------------------------------------------------------------- W2

@case('M01', 'W2')
def m01(ctx):
    killed = mut_run(ctx, 'm01a', [item('"n": 1', '"n": 20')])
    survived = mut_run(ctx, 'm01b', [item('"n": 1', '"n": 1+0')])
    p1, p2 = jout(killed) or {}, jout(survived) or {}
    row1 = ((p1.get('demands') or {}).get('demo') or {}).get('rows') or [{}]
    row2 = ((p2.get('demands') or {}).get('demo') or {}).get('rows') or [{}]
    subs = [
        sub('改成 20', 'killed 且记录精确用例 id', '%s / %s'
            % (row1[0].get('verdict'), row1[0].get('test_id')),
            killed['rc'] == p1.get('exit') == 0
            and p1.get('summary', {}).get('valid_detections') == 1
            and row1[0].get('verdict') == 'killed'
            and row1[0].get('test_id') == 'test_mut.T.test_n', 'not-killed'),
        sub('改成 1+0', 'survived（等价变异体没被杀）', str(row2[0].get('verdict')),
            survived['rc'] == p2.get('exit') == 1
            and p2.get('summary', {}).get('valid_detections') == 0
            and row2[0].get('verdict') == 'survived', 'wrong-verdict'),
        sub('失败断言原文', '带断言内容', str((row1[0].get('failure') or {}).get('assertion'))[:60],
            '20 != 1' in str((row1[0].get('failure') or {}).get('assertion')), 'no-assertion'),
    ]
    return subs, {'killed': row1[0], 'survived': row2[0]}


@case('M02', 'W2')
def m02(ctx):
    specs = [
        ('syntax', [item('return {"n": 1}', 'if :')], ('syntax-error',)),
        ('import', [item('def answer():', 'import no_such_mod_abc\n\ndef answer():')],
         ('import-error', 'unexpected-exception')),
        ('unrelated', [item('return {"n": 1}', 'raise RuntimeError("boom")')],
         ('unexpected-exception',)),
        ('setup', [item('return {"n": 1}', 'return {"n": 1}',
                        test='test_setup.py::S::test_x')], ('setup-error',)),
        ('impl-assert', [item('return {"n": 1}', 'raise AssertionError("internal")')],
         ('non-target-assertion',)),
        ('helper-assert', [item('"n": 1', '"n": 9', test='test_helper.py::H::test_via_helper')],
         ('non-target-assertion',)),
        ('wrong-assert', [item('"n": 1', '"n": 9', expect='different assertion')],
         ('unexpected-assertion',)),
        ('sibling-decoy', [item('return {"n": 1}', 'return {"n": 20}')], ('killed-attributed',)),
    ]
    subs = []
    detail = {}
    for name, mutants, wants in specs:
        res = mut_run(ctx, 'm02-' + name, mutants)
        payload = jout(res) or {}
        rows = ((payload.get('demands') or {}).get('demo') or {}).get('rows') or [{}]
        row = rows[0]
        detail[name] = {'verdict': row.get('verdict'), 'reason': row.get('reason_code')}
        if name == 'sibling-decoy':
            # 同文件里还写了一条会失败的兄弟用例：失败必须归到目标用例，不能张冠李戴
            ok = (res['rc'] == payload.get('exit') == 0
                  and payload.get('summary', {}).get('valid_detections') == 1
                  and row.get('verdict') == 'killed'
                  and (row.get('failure') or {}).get('test_id') == 'test_mut.T.test_n')
            subs.append(sub(name, 'killed 且失败归属目标用例 test_mut.T.test_n',
                            '%s/%s' % (row.get('verdict'),
                                       (row.get('failure') or {}).get('test_id')), ok,
                            'mis-attributed'))
            continue
        ok = (row.get('verdict') == 'invalid' and row.get('reason_code') in wants
              and res['rc'] == payload.get('exit') == 2
              and payload.get('summary', {}).get('valid_detections') == 0
              and payload.get('summary', {}).get('invalid') == 1)
        subs.append(sub(name, 'invalid/%s（不得计 killed）' % '|'.join(wants),
                        '%s/%s' % (row.get('verdict'), row.get('reason_code')), ok,
                        'counted-as-killed' if row.get('verdict') == 'killed' else 'other-reason'))
    root = mut_repo(ctx)
    write(root, 'ai_new/modules/demo/private/_m.py', 'def answer():\n    return (1, 1)\n')
    write(root, TESTS_REL + '/test_pair.py',
          'import sys, unittest\nfrom pathlib import Path\n'
          'sys.path.insert(0, str(Path(__file__).resolve().parents[4]))\n'
          'from ai_new.modules.demo.private import _m\n'
          'class Pair(unittest.TestCase):\n'
          '    def test_pair(self):\n'
          '        green, blue = _m.answer()\n'
          '        self.assertEqual(green, 1)\n'
          '        self.assertEqual(blue, 1)\n')
    assertion = 'self.assertEqual(blue, 1)'
    for name, replacement, target, reason, line in [
            ('same-message-wrong', '(2, 1)', assertion, 'non-target-assertion', 8),
            ('same-message-target', '(1, 2)', assertion, '', 9),
            ('message-only', '(2, 1)', None, 'ambiguous-assertion', 8),
            ('stale-target', '(1, 2)', 'self.assertEqual(red, 1)', 'missing-assertion', 9)]:
        mutant = item('(1, 1)', replacement, test='test_pair.py::Pair::test_pair', expect='2 != 1')
        if target:
            mutant['assertion'] = target
        res = mut_run(ctx, name, [mutant])
        data = jout(res) or {}
        row = data['demands']['demo']['rows'][0]
        failure = row['execution']['failures'][0]
        expected = 'invalid' if reason else 'killed'
        ok = (row['baseline']['kind'] == 'passed' and row['verdict'] == expected
              and row['reason_code'] == reason and failure['frames'][-1]['line'] == line
              and failure['exception'] == 'AssertionError: 2 != 1'
              and res['rc'] == data['exit'] == (2 if reason else 0)
              and data['summary']['valid_detections'] == int(not reason))
        if target == assertion:
            identity = row.get('target_assertion') or {}
            ok = ok and identity.get('line') == 9 and identity.get('source') == target
        if not reason:
            ok = ok and 'test_pair.py:9 ' + assertion in row['failure']['assertion']
        subs.append(sub(name, [expected, reason, line],
                        [row['verdict'], row['reason_code'], failure['frames'][-1]['line']],
                        ok, 'assertion-identity'))
        detail[name] = row
    return subs, detail


@case('M03', 'W2')
def m03(ctx):
    specs = [
        ('缺测试', [item('"n": 1', '"n": 2', test='test_mut.py::T::test_absent')],
         'missing-test'),
        ('同名多匹配', [item('"n": 1', '"n": 2', test='test_mut.py::test_n')], 'ambiguous-test'),
        ('全跳过', [item('"n": 1', '"n": 2', test='test_skip.py::S::test_skipped')], 'skipped'),
        ('超时', [item('return {"n": 1}', 'import time; time.sleep(10)')], 'timeout'),
    ]
    subs = []
    detail = {}
    for name, mutants, want in specs:
        res = mut_run(ctx, 'm03-' + want, mutants, extra=['--timeout', '2'])
        payload = jout(res) or {}
        rows = ((payload.get('demands') or {}).get('demo') or {}).get('rows') or [{}]
        row = rows[0]
        detail[want] = {'verdict': row.get('verdict'), 'reason': row.get('reason_code')}
        subs.append(sub(name, 'invalid 或 baseline-red/%s（不得算有效检出）' % want,
                        '%s/%s' % (row.get('verdict'), row.get('reason_code')),
                        row.get('verdict') in ('invalid', 'baseline-red')
                        and row.get('reason_code') == want and res['rc'] == 2
                        and payload.get('summary', {}).get('valid_detections') == 0,
                        'wrong-reason'))
    crash = mut_run(ctx, 'm03-crash', [item('"n": 1', '"n": 2',
                                            test='test_crash.py::C::test_x')])
    payload = jout(crash) or {}
    rows = ((payload.get('demands') or {}).get('demo') or {}).get('rows') or [{}]
    detail['runner-crash'] = {'verdict': rows[0].get('verdict'),
                              'reason': rows[0].get('reason_code')}
    subs.append(sub('runner 崩溃', 'invalid/runner-crash（或 missing-test）',
                    '%s/%s' % (rows[0].get('verdict'), rows[0].get('reason_code')),
                    rows[0].get('verdict') in ('invalid', 'baseline-red')
                    and rows[0].get('reason_code') == 'runner-crash' and crash['rc'] == 2,
                    'wrong-reason'))
    return subs, detail


@case('M04', 'W2')
def m04(ctx):
    repo = mut_repo(ctx)
    write(repo, TESTS_REL + '/test_order.py',
          'import unittest\n\n'
          'import sys\nfrom pathlib import Path\nimport unittest\n'
          'sys.path.insert(0, str(Path(__file__).resolve().parents[4]))\n'
          'from ai_new.modules.demo.private import _m\n\n'
          'class A(unittest.TestCase):\n'
          '    def test_red(self):\n'
          '        self.assertEqual(1, 2)\n'
          '    def test_green(self):\n'
          '        self.assertEqual(_m.answer()["n"], 1)\n')
    git(repo, 'add', '-A')
    git(repo, 'commit', '-qm', 'two tests')
    first = mut_run(ctx, 'm04a', [item('"n": 1', '"n": 2', test='test_order.py::A::test_red'),
                                   item('"n": 1', '"n": 2', test='test_order.py::A::test_green')])
    second = mut_run(ctx, 'm04b', [
        item('"n": 1', '"n": 2', test='test_order.py::A::test_green'),
        item('"n": 1', '"n": 2', test='test_order.py::A::test_red'),
    ])
    p1 = ((jout(first) or {}).get('demands') or {}).get('demo') or {}
    p2 = ((jout(second) or {}).get('demands') or {}).get('demo') or {}
    r1 = (p1.get('rows') or [{}])[0]
    r2 = (p2.get('rows') or [{}, {}])
    subs = [
        sub('基线红者', 'baseline-red（不改写为 killed）', str(r1.get('verdict')),
            r1.get('verdict') == 'baseline-red' and p1['rows'][1]['verdict'] == 'killed', 'counted-as-killed'),
        sub('顺序反转后同一条', '仍是 baseline-red', str(r2[1].get('verdict')),
            r2[1].get('verdict') == 'baseline-red', 'order-dependent'),
        sub('绿者被杀', 'killed', str(r2[0].get('verdict')),
            r2[0].get('verdict') == 'killed', 'not-killed'),
    ]
    return subs, {'red': r1, 'reversed': r2}


@case('M05', 'W2')
def m05(ctx):
    repo = mut_repo(ctx)
    impl_path = os.path.join(repo, 'ai_new/modules/demo/private/_m.py')
    results = os.path.join(ctx.work, 'm05-results.json')
    subs, details = [], {}
    append(repo, 'ai_new/modules/demo/private/_m.py', '# already present: "n": 9\n')
    before = sha_file(impl_path)
    retry = item('return {"n": 1}', 'import os; os._exit(11) if os.getenv("HIVE_TEST_STOP") '
                 '== "1" else None; return {"n": 7}')
    for name, mutation, rc, verdict, reason in [
            ('匹配数不符', item('"n": 1', '"n": 8', count=2), 1, 'stale', 'stale'),
            ('替换文本原已存在', item('"n": 1', '"n": 9'), 0, 'killed', ''),
            ('执行中断', item('return {"n": 1}', 'import time; time.sleep(15)'), 2, 'invalid', 'timeout'),
            ('进程退出', retry, 2, 'invalid', 'runner-crash'),
            ('中断重试', retry, 0, 'killed', '')]:
        res = mut_run(ctx, 'm05', [mutation], extra=['--timeout', '2', '--write'],
                      env={'HIVE_MUT_RESULTS': results,
                           'HIVE_TEST_STOP': '1' if name == '进程退出' else '0'})
        row = (jout(res) or {}).get('demands', {}).get('demo', {}).get('rows', [{}])[0]
        with open(results, encoding='utf-8') as fp:
            saved = json.load(fp)
        after = sha_file(impl_path)
        details[name] = {'after': after, 'saved': saved}
        subs.append(sub(name, f'{verdict}/{reason} 原件不变，回执与本次一致', str(row),
                        after == before and res['rc'] == rc and row.get('verdict') == verdict
                        and row.get('reason_code') == reason
                        and saved['demands']['demo']['rows'] == [row], 'restore-or-receipt-failed'))
    return subs, {'before': before, 'runs': details}


@case('M06', 'W2')
def m06(ctx):
    repo = mut_repo(ctx)
    folder = os.path.join(ctx.work, 'm06-mut')
    results = os.path.join(ctx.work, 'm06-results.json')
    ids = ['ship%d' % i for i in range(7)]
    for idx, did in enumerate(ids):
        write(folder, 'manifest-%d.yaml' % idx, json.dumps(
            {'demand': did, 'mutants': [item('"n": 1', '"n": 2')]}))

    def sample(*mode):
        res = ctx.gate('gate_mutation_discrimination.py', '--root', repo, '--mut-dir',
                       folder, *mode, '--write', '--json', env={'HIVE_MUT_RESULTS': results})
        with open(results, encoding='utf-8') as fp:
            saved = json.load(fp)
        return res['rc'], saved

    first_rc, original = sample('--all')
    append(repo, TESTS_REL + '/test_mut.py', '# changed test\n')
    append(repo, 'ai_new/modules/demo/private/_m.py', '# changed implementation\n')
    os.remove(os.path.join(folder, 'manifest-6.yaml'))
    second_rc, saved = sample('--sample', '5')
    selection = saved['run']['selection']
    stale = {row['demand']: row['reason'] for row in saved.get('stale', [])}
    subs = [
        sub('抽样记录', '7 项删除 1，选 5，未跑 1，按 demand ID', str(selection),
            first_rc == second_rc == 0 and sorted(original['demands']) == ids
            and selection.get('sampled') == ids[:5] and selection.get('unrun_manifests') == ids[5:6]
            and selection.get('population') == 6, 'no-selection'),
        sub('删除的旧清单', '移除、未跑分列', str(stale),
            stale.get(ids[6]) == 'deleted' and stale.get(ids[5]) == 'unrun', 'stale-lost'),
        sub('本轮结果只含本次清单', 'demands 只有五个样本', str(sorted(saved['demands'])),
            sorted(saved['demands']) == ids[:5], 'stale-counted'),
        sub('实现及测试变化', '旧结果不复用', str(stale),
            all(stale.get(did) == 'input-changed' and
                original['demands'][did].get('input_digest') != saved['demands'][did].get('input_digest')
                for did in ids[:5]), 'old-input-retained'),
    ]
    return subs, {'before': original, 'after': saved}


@case('M07', 'W2')
def m07(ctx):
    repo = mkrepo(ctx, 'freeze', {
        'ai_new/modules/agent/demo/private/_f.py': 'def a():\n    return 1\n',
        TESTS_REL + '/test_freeze.py': 'def test_a():\n    assert 1\n',
        'demands/demo.yaml': ('id: demo\ndo:\n  - call: demo.a\nanswers:\n'
                             '  Q.x:\n    value: v\n'
                             '    verified_by: test:test_freeze.py::test_a\n'),
    })
    reg = os.path.join(ctx.work, 'freeze-reg.yaml')
    base = os.path.join(ctx.work, 'freeze-base.yaml')
    env = {'HIVE_FREEZE_REG': reg, 'HIVE_FREEZE_BASE': base}
    args = ['--root', repo, '--dem-dir', os.path.join(repo, 'demands'), '--strict']
    frozen = ctx.gate('gate_assertion_freeze.py', *args, '--freeze', env=env)
    unchanged = ctx.gate('gate_assertion_freeze.py', *args, '--json', env=env)
    os.remove(os.path.join(repo, TESTS_REL, 'test_freeze.py'))
    deleted = ctx.gate('gate_assertion_freeze.py', *args, '--json', env=env)
    write(repo, TESTS_REL + '/test_freeze.py', 'def test_a():\n    assert 2\n')
    edited = ctx.gate('gate_assertion_freeze.py', *args, '--json', env=env)
    append(repo, 'ai_new/modules/agent/demo/private/_f.py', 'def b():\n    return 2\n')
    drifted = ctx.gate('gate_assertion_freeze.py', *args, '--json', env=env)
    doc = None
    if os.path.isfile(reg):
        text = io.open(reg, encoding='utf-8').read()
        doc = text.replace('commit:', 'commit: deadbeefdeadbeef', 1)
        io.open(reg, 'w', encoding='utf-8', newline='\n').write(doc)
    unknown = ctx.gate('gate_assertion_freeze.py', *args, '--json', env=env)

    def summary_of(res):
        return (jout(res) or {}).get('summary') or {}

    subs = [
        sub('冻结入口', '干净树冻结应退出 0',
            'rc=%s' % frozen['rc'], frozen['rc'] == 0, 'freeze-illegal'),
        sub('未变沿用', 'ok=1', str(summary_of(unchanged).get('ok')),
            unchanged['rc'] == 0 and summary_of(unchanged).get('ok') == 1
            and not summary_of(unchanged).get('missing'), 'not-ok'),
        sub('删除用例文件', 'missing=1', str(summary_of(deleted).get('missing')),
            deleted['rc'] == 1 and summary_of(deleted).get('missing') == 1, 'not-missing'),
        sub('内容变化', 'edited=1', str(summary_of(edited).get('edited')),
            edited['rc'] == 1 and summary_of(edited).get('edited') == 1, 'not-edited'),
        sub('随实现一起改', 'drifted=1', str(summary_of(drifted).get('drifted')),
            drifted['rc'] == 1 and summary_of(drifted).get('drifted') == 1, 'not-drifted'),
        sub('来源取不到', 'unverifiable=1', str(summary_of(unknown).get('unverifiable')),
            unknown['rc'] == 2 and summary_of(unknown).get('unverifiable') == 1, 'provenance-unchecked'),
    ]
    import yaml
    git(repo, 'restore', '.')
    for label in ('无 commit', '伪造用例摘要', '伪造实现摘要'):
        bad = yaml.safe_load(text)
        if label == '无 commit':
            bad.pop('commit')
        elif label == '伪造用例摘要':
            bad['asserts'][0]['test_sha256'] = '0' * 64
        else:
            bad['asserts'][0]['impl']['ai_new/modules/agent/demo/private/_f.py'] = '0' * 64
        with open(reg, 'w', encoding='utf-8') as fp:
            json.dump(bad, fp)
        result = ctx.gate('gate_assertion_freeze.py', *args, '--json', env=env)
        summary = summary_of(result)
        subs.append(sub(label, '退出 2，来源不可验证', str(summary),
                        result['rc'] == 2 and summary.get('unverifiable') == 1
                        and not summary.get('provenance_ok'), 'unverified-blob'))
    return subs, {'repo': repo, 'reg': reg, 'original': yaml.safe_load(text)}


# ---------------------------------------------------------------- W3

def ws_mod():
    import write_back_safe
    return write_back_safe


W3_YAML = '''id: demo
title: 写回样例
tags:
  - a
what:
  claim: 原始承诺
how:
  do:
    - call: demo.wire
answers:
  Q.a:
    value: v1
    verified_by: test:test_demo.py::test_ok
  Q.b:
    value: v2
    verified_by: test:test_demo.py::test_ok
gaps: []
'''


@case('W01', 'W3')
def w01(ctx):
    ws = ws_mod()
    folder = os.path.join(ctx.work, 'w01')
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, 'demo.yaml')
    text = W3_YAML.replace('what:', '# 顶层注释保留\nwhat:')
    text = text.replace('tags:', 'claims:\n  - kind: route\n    ref: demo.wire\nnote: |\n  line one\n  line two\ntags:')
    text = text.replace('  Q.b:\n    value: v2\n    verified_by: test:test_demo.py::test_ok',
                        '  Q.b: {value: v2, verified_by: "test:test_demo.py::test_ok"}')
    io.open(path, 'w', encoding='utf-8', newline='\n').write(text)
    before = io.open(path, encoding='utf-8').read()
    planned = ws.plan(path, {'answers': {'Q.a': {'value': 'v1-new',
                                                'verified_by': 'test:test_demo.py::test_ok'},
                                        'Q.b': {'value': 'v2',
                                                'verified_by': 'test:test_demo.py::test_ok'}}},
                       authorized=('answers', 'gaps', 'what', 'how'))
    after = planned['text']
    doc_before = ws.load_strict(before)[0]
    doc_after = ws.load_strict(after)[0]
    noop = ws.plan(path, {'answers': doc_before['answers']},
                   authorized=('answers', 'gaps', 'what', 'how'))
    subs = [
        sub('未授权内容不变', 'what/how/tags 解析树一致',
            'equal=%s' % (doc_before['what'] == doc_after['what']
                          and doc_before['tags'] == doc_after['tags']),
            doc_before['what'] == doc_after['what'] and doc_before['tags'] == doc_after['tags'],
            'unauthorized-change'),
        sub('块外注释保留', '注释行仍在', 'comment=%s' % ('# 顶层注释保留' in after),
            '# 顶层注释保留' in after, 'comment-lost'),
        sub('原值重写', '空变更字节相同', 'same=%s' % (noop['text'] == before),
            noop['text'] == before, 'byte-diff'),
        sub('兄弟答案保留', 'Q.b 仍在', 'q.b=%s' % ('Q.b' in after), 'Q.b' in after,
            'sibling-lost'),
    ]
    subs.append(sub('claims 与多行文本', '原文和解析树均保留', after.split('answers:')[0],
                    before.split('answers:')[0] == after.split('answers:')[0]
                    and doc_before['claims'] == doc_after['claims']
                    and doc_before['note'] == doc_after['note']
                    and doc_before['answers']['Q.b'] == doc_after['answers']['Q.b'],
                    'sibling-or-claim-lost'))
    return subs, {'yaml': path, 'sha': sha_file(path), 'before': before, 'after': after}


@case('W02', 'W3')
def w02(ctx):
    ws = ws_mod()
    folder = os.path.join(ctx.work, 'w02')
    os.makedirs(folder, exist_ok=True)
    dup = os.path.join(folder, 'dup.yaml')
    io.open(dup, 'w', encoding='utf-8', newline='\n').write(
        'id: demo\nhow:\n  io:\n    - file: a\n  io:\n    - file: b\n')
    caught = None
    try:
        ws.plan(dup, {'answers': {}})
    except ws.Refused as exc:
        caught = exc
    locs = (getattr(caught, 'locations', None) or []) if caught else []
    lines = sorted({row.get(key) for row in locs if isinstance(row, dict)
                    for key in ('line', 'first_line', 'second_line') if row.get(key)})
    subs = [
        sub('原件重复键', '拒写并指出两处行号', 'code=%s lines=%s'
            % (getattr(caught, 'code', None), lines),
            bool(caught) and getattr(caught, 'code', '') == 'duplicate-key' and len(lines) >= 2,
            'duplicate-not-caught'),
    ]
    # 候选（新内容）自己引入重复键：load_strict 必须把两处都报出来
    _doc, cand_dups = ws.load_strict('id: demo\nanswers: {}\nid: second\n')
    subs.append(sub('候选引入重复键', '解析即报出重复键', 'dups=%d' % len(cand_dups),
                    len(cand_dups) == 1 and cand_dups[0].get('second_line')
                    and cand_dups[0].get('first_line'), 'candidate-not-checked'))
    from pathlib import Path
    root = Path(folder)
    target = root / DEM_REL / 'double.yaml'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(b'id: double\ndescription: old\ndescription: new\ndo: []\n')
    updates = root / 'double.json'
    updates.write_bytes(b'{\n"answers": {\n"Q.x": {},\n\n"Q.x": {"value":1}}}')
    evidence = []
    for script, args in (
            ('split_demand_yaml.py', ['double', '--root', str(root), '--ai-root', folder]),
            ('write_back_safe.py', ['--yaml', str(target), '--updates', str(updates), '--json'])):
        if script == 'write_back_safe.py':
            target.write_bytes(b'id: double\nanswers: {}\n')
        before = sha_file(target)
        result = run([PY, '-B', os.path.join(ctx.repo, 'tools', 'demand', script), *args, '--write'])
        after = sha_file(target)
        evidence.append(dict(result, before=before, after=after, candidate=sha_file(updates)))
        message = result['out'] + result['err']
        if script == 'write_back_safe.py':
            error = (jout(result) or {}).get('error') or {}
            locations = error.get('locations') or []
            expected = 'duplicate-key-in-candidate Q.x 第 3、5 行，合法原件保留'
            match = (result['rc'] == 2 and error.get('code') == 'duplicate-key-in-candidate'
                     and len(locations) == 1 and locations[0].get('key') == 'Q.x'
                     and locations[0].get('first_line') == 3 and locations[0].get('second_line') == 5)
        else:
            expected = 'duplicate-key description 第 2、3 行，原件保留'
            match = (result['rc'] == 1 and 'duplicate-key' in message and 'description' in message
                     and re.search(r'first_line\D+2\b', message)
                     and re.search(r'second_line\D+3\b', message))
        subs.append(sub(script + ' 重复键', expected, message, before == after and match,
                        'duplicate-not-caught'))
    return subs, {'dup': dup, 'runs': evidence}


@case('W03', 'W3')
def w03(ctx):
    ws = ws_mod()
    folder = os.path.join(ctx.work, 'w03')
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, 'demo.yaml')
    original = W3_YAML.replace('    value: v1', '    value: v1\n    claim: {kind: route, ref: demo.wire}')
    Path(path).write_bytes(original.replace('\n', '\r\n').encode())
    expected = ws.load_strict(original)[0]
    expected['answers']['Q.a']['value'] = 'v1-new'
    before = sha_file(path)
    updates = {'answers': {'Q.a': {'value': 'v1-new', 'verified_by': 'test:test_demo.py::test_ok'}}}
    dry = ws.write_one(path, updates, authorized=('answers',), write=False)
    dry_sha = sha_file(path)
    real = ws.write_one(path, updates, authorized=('answers',), write=True,
                        backup_dir=folder)
    real_sha = sha_file(path)
    again = ws.write_one(path, updates, authorized=('answers',), write=True,
                         backup_dir=folder)
    again_sha = sha_file(path)
    after = ws.load_strict(Path(path).read_bytes().decode())[0]
    subs = [
        sub('单题授权保留兄弟和 claim', expected, after,
            expected == after and b'\n' not in Path(path).read_bytes().replace(b'\r\n', b''),
            'single-answer-scope'),
        sub('默认预演', '不落盘', 'same=%s written=%s' % (before == dry_sha, dry.get('written')),
            before == dry_sha, 'dry-run-wrote'),
        sub('显式写入', '目标改变', 'changed=%s' % (real_sha != before),
            real_sha != before and real.get('written'), 'write-skipped'),
        sub('重复写入', '无差异', 'same=%s' % (again_sha == real_sha),
            again_sha == real_sha and not again.get('written'), 'not-idempotent'),
    ]
    return subs, {'yaml': path, 'sha': [before, dry_sha, real_sha, again_sha]}


@case('W04', 'W3')
def w04(ctx):
    ws = ws_mod()
    folder = os.path.join(ctx.work, 'w04')
    os.makedirs(folder, exist_ok=True)
    broken = os.path.join(folder, 'broken.yaml')
    io.open(broken, 'w', encoding='utf-8', newline='\n').write('id: [unclosed\n')
    parse_fail = None
    try:
        ws.plan(broken, {'answers': {}})
    except ws.Refused as exc:
        parse_fail = exc
    path = os.path.join(folder, 'demo.yaml')
    io.open(path, 'w', encoding='utf-8', newline='\n').write(W3_YAML)
    before = sha_file(path)
    planned = ws.plan(path, {'answers': {'Q.a': {'value': 'v9',
                                                 'verified_by': 'test:test_demo.py::test_ok'}}},
                      authorized=('answers',))
    io.open(path, 'a', encoding='utf-8', newline='\n').write('# concurrent edit\n')
    concurrent = sha_file(path)
    stale = None
    try:
        ws.apply_plan(planned, write=True, backup_dir=folder)
    except ws.Refused as exc:
        stale = exc
    after_stale = sha_file(path)
    # 中断：在原子替换处抛错，必须回滚
    planned2 = ws.plan(path, {'answers': {'Q.a': {'value': 'v10',
                                                  'verified_by': 'test:test_demo.py::test_ok'}}},
                       authorized=('answers',))
    real_replace = os.replace
    state = {'calls': 0}

    def boom(src, dst):
        state['calls'] += 1
        raise OSError('injected failure')

    os.replace = boom
    try:
        try:
            ws.apply_plan(planned2, write=True, backup_dir=folder)
            injected = None
        except Exception as exc:  # noqa: BLE001 —— 故障注入
            injected = exc
    finally:
        os.replace = real_replace
    after_inject = sha_file(path)
    subs = [
        sub('解析失败', '拒写', 'code=%s' % getattr(parse_fail, 'code', None),
            bool(parse_fail) and getattr(parse_fail, 'code', '') in (
                'parse-error', 'broken-result', 'duplicate-key', 'root-not-mapping',
                'not-utf8'),
            'parse-accepted'),
        sub('写前源变化', 'source-changed 且不覆盖并发编辑',
            'code=%s same=%s' % (getattr(stale, 'code', None), after_stale == concurrent),
            bool(stale) and getattr(stale, 'code', '') == 'source-changed'
            and after_stale == concurrent, 'overwrote-concurrent'),
        sub('替换中断', '回滚到写前字节', 'same=%s' % (after_inject == concurrent),
            state['calls'] == 1 and getattr(injected, 'code', '') == 'write-failed'
            and after_inject == concurrent, 'lost-data'),
    ]
    from pathlib import Path
    other = Path(folder) / 'later.yaml'
    source = Path(path)
    other.write_bytes(source.read_bytes())
    peer = b'id: demo\n# saved elsewhere\n'
    recovery = []
    for race in (False, True):
        calls = []
        def interrupt(src, dst):
            calls.append(str(dst))
            if str(dst) == str(other):
                if race:
                    source.write_bytes(peer)
                    other.write_bytes(peer)
                raise OSError('second install interrupted')
            real_replace(src, dst)

        os.replace = interrupt
        try:
            results, failures = ws.write_many(
                [(str(f), {'answers': {'Q.a': {'value': 'new'}}}) for f in (source, other)],
                write=True, backup_dir=folder)
        finally:
            os.replace = real_replace
        actual = [sha_file(x) for x in (source, other)]
        wanted = ws.sha_bytes(peer) if race else concurrent
        recovery.append({'calls': calls, 'failures': failures, 'before': [concurrent] * 2,
                         'after': actual, 'expected': wanted})
        code = 'rollback-conflict' if race else 'write-failed'
        subs.append(sub('回滚保护并发写入' if race else '多文件后项失败', code, recovery[-1],
                        len(calls) >= 2 and not results and len(failures) == 1
                        and failures[0]['error']['code'] == code and actual == [wanted] * 2,
                        'lost-data'))
    return subs, {'yaml': path, 'injected': str(injected), 'sha': after_inject, 'recovery': recovery}


@case('W05', 'W3')
def w05(ctx):
    from contextlib import redirect_stdout, redirect_stderr
    from pathlib import Path
    import merge_spec
    import split_demand_yaml
    import write_back_clarify
    import write_back_req
    import write_back_spec
    ws = ws_mod()
    entrypoints = {
        'write_back_safe': ws.main, 'write_back_clarify': write_back_clarify.cli,
        'write_back_req': write_back_req.cli, 'write_back_spec': write_back_spec.main,
        'split_demand_yaml': split_demand_yaml.main, 'merge_spec': merge_spec.main,
    }
    repo = Path(ctx.repo)
    original = repo / DEM_REL
    paths = sorted(original.glob('*.yaml'))
    before = {p.name: sha_file(p) for p in paths}
    work = Path(ctx.work) / 'w05'
    root, ai = work / 'repo', work / 'ai'
    dem, out = root / DEM_REL, ai / 'spec-out'
    fresh, drafts = out / '_fresh', ai / 'batches' / 'req-draft'
    for folder in (fresh, drafts, root / 'docs', root / 'tools' / 'demand'):
        folder.mkdir(parents=True, exist_ok=True)
    shutil.copytree(original, dem, dirs_exist_ok=True)
    for rel in ('scripts', 'ai_new/modules/agent_common/demand_engine/private'):
        shutil.copytree(repo / rel, root / rel, dirs_exist_ok=True, ignore=shutil.ignore_patterns('__pycache__'))
    for rel in ('docs/demand-question-bank.yaml', 'tools/demand/pairing.py'):
        shutil.copy2(repo / rel, root / rel)
    common = ['--root', str(root), '--ai-root', str(ai)]
    def args_for(name, did):
        if name == 'write_back_safe':
            return ['--yaml', str(dem / (did + '.yaml')), '--updates', str(work / 'updates.json'), '--json']
        return [did, *common]

    def put(path, obj):
        path.write_text(json.dumps(obj, ensure_ascii=False), encoding='utf-8')

    def seed(did, payload):
        for suffix in ('.clarify.json', '.json'):
            merged = dict(payload, demand=did, drift=[]) if suffix == '.json' else payload
            put(out / (did + suffix), merged)
        put(fresh / (did + '.clarify.json'), payload)
        put(out / (did + '.verify.json'), {'drift': []})
        shutil.copy2(dem / (did + '.yaml'), drafts / (did + '.yaml'))

    rows, disabled, invalid = [], [], []
    put(work / 'updates.json', {'gaps': [{'q': 'Q.dry', 'need': 'dry probe'}]})
    for path in paths:
        did = path.stem
        rec, dups = ws.load_strict(path.read_text(encoding='utf-8'))
        if rec.get('enabled', True) is False:
            disabled.append(did)
        if dups:
            invalid.append({'id': did, 'duplicates': dups})
        seed(did, {'gaps': {'Q.dry': 'dry probe'}})
        # Replay actual existing answers only. Incomplete outputs must not be published.
        put(out / (did + '.clarify.json'), {'answers': rec.get('answers') or {}})
        for name, fn in entrypoints.items():
            args = args_for(name, did)
            stdout, stderr = io.StringIO(), io.StringIO()
            target = out / (did + '.json') if name == 'merge_spec' else dem / path.name
            old = sha_file(target)
            with redirect_stdout(stdout), redirect_stderr(stderr):
                rc = fn(args)
            text = stdout.getvalue() + stderr.getvalue()
            ok = rc in (0, 1, 2) and bool(text.strip()) and old == sha_file(target)
            if dups:
                ok = ok and rc != 0 and ('重复键' in text or 'duplicate-key' in text)
            elif rc:
                ok = ok and any(token in text for token in (
                    '澄清缺题', '澄清多题', '缺 verified_by', '缺 value', '缺 what:/answers:',
                    '未授权子段', '不等价', '缺 na/by', 'comment-in-block', 'possible-comment-loss',
                    '是 unknown 但没写 gap'))
            rows.append({'id': did, 'entry': name, 'argv': [name + '.py', *args], 'rc': rc,
                         'out': stdout.getvalue(), 'err': stderr.getvalue(), 'ok': ok,
                         'input': before[path.name], 'before': old, 'after': sha_file(target)})

    after = {p.name: sha_file(p) for p in sorted(original.glob('*.yaml'))}
    missing = [r for r in rows if not r['ok']]
    subs = [
        sub('全部启用需求只读演练', '每条六入口均有结果',
            {'files': len(paths), 'enabled': len(paths)-len(disabled), 'disabled': disabled,
             'runs': len(rows), 'bad': len(missing), 'examples': missing[:2]},
            len(paths) > len(disabled) and len(rows) == len(paths) * 6 and not missing, 'rows-missing'),
        sub('非法输入单列', '歧义输入六入口拒绝', invalid,
            all(not r['ok'] is False and r['rc'] for r in rows
                if r['id'] in {i['id'] for i in invalid}), 'silent-refusal'),
        sub('原仓零写入', '前后摘要一致', before == after, before == after, 'wrote-during-drill'),
    ]
    # Real child processes for a positive isolated write and its default dry run at every entry.
    put(root / 'docs/demand-question-bank.yaml', {'questions': [{'id': 'Q.demo', 'base': True}]})
    (root / 'ai_new/demo.py').write_bytes(b'def observed(): return 1\n')
    payload = {'answers': {'Q.demo': {'value': 'observed returns one',
               'verified_by': 'state:ai_new/demo.py::observed',
               'evidence': [{'file': 'ai_new/demo.py', 'line': 1, 'quote': 'def observed(): return 1'}]}}}
    put(work / 'updates.json', payload)
    runs = []
    for name in entrypoints:
        did = 'drill'
        path = dem / 'drill.yaml'
        candidate = ('id: drill\ndescription: probe\ndo: []\n' if name == 'split_demand_yaml'
                     else 'id: drill\nwhat:\n  claim: probe\nhow:\n  do: []\nanswers: {}\n')
        path.write_bytes(candidate.encode())
        seed(did, payload)
        (drafts / path.name).write_bytes(candidate.replace('  do:', '  io: []\n  do:').encode())
        target = out / 'drill.json' if name == 'merge_spec' else path
        cmd = [PY, '-B', str(repo / 'tools/demand' / (name + '.py')), *args_for(name, did)]
        old = sha_file(target)
        dry = run(cmd, cwd=str(root))
        preview = sha_file(target)
        actual = run(cmd + ['--write'], cwd=str(root))
        new = sha_file(target)
        doc, dups = ws.load_strict(path.read_text(encoding='utf-8'))
        if name == 'merge_spec':
            correct = ws.checked_json(target.read_bytes()).get('answers') == payload['answers']
        elif name == 'write_back_req':
            correct = doc.get('how', {}).get('io') == [] and doc.get('what') == {'claim': 'probe'}
        elif name == 'split_demand_yaml':
            correct = doc.get('what', {}).get('claim') == 'probe' and 'description' not in doc
        else:
            correct = doc.get('answers', {}).get('Q.demo', {}).get('value') == 'observed returns one'
        runs.append({'entry': name, 'dry': dry, 'write': actual, 'sha': [old, preview, new]})
        subs.append(sub(name + ' 默认预演与显式写入', '预演保留，写入改变指定内容',
                        runs[-1], dry['rc'] == actual['rc'] == 0 and old == preview != new
                        and not dups and correct, 'entry-mismatch'))
    return subs, {'before': before, 'after': after, 'disabled': disabled, 'invalid': invalid,
                  'dry_runs': rows, 'isolated': runs}


# ---------------------------------------------------------------- W4

MINI_BANK = [
    {'id': 'Q.a', 'base': True, 'ask': '判据是什么？', 'layer': ['common']},
    {'id': 'Q.b', 'base': True, 'ask': '边界在哪？', 'layer': ['common']},
]

MINI_REC = {'id': 'demo', 'do': [{'call': 'alpha.beta'}], 'answers': {},
            'description': '仅读，不写'}


def qa_mod():
    import gate_demand_qa
    return gate_demand_qa


def pr_mod():
    import pairing
    return pairing


def bank_with(idx, **kw):
    bank = [dict(q) for q in MINI_BANK]
    bank[idx].update(kw)
    return bank


class QueueFixture:
    """独立文件树，所有状态迁移经 CLI。只用合成答案。"""

    def __init__(self, ctx):
        self.repo = Path(ctx.work) / 'repo'
        self.ai = Path(ctx.work) / 'jobs'
        self.ai.mkdir()
        for name in ['scripts/gate_demand_qa.py', 'scripts/gate_semantics.py',
                     'scripts/evidence.py', 'tools/demand/pairing.py',
                     'tools/demand/semantic_verdict.py']:
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(Path(ctx.repo) / name, path)
        self.tools = Path(ctx.repo) / 'tools/demand'
        self.dem = self.repo / DEM_REL
        self.queue = self.ai / 'fresh-queue.json'
        self.body = self.repo / 'docs/adr/0001-example.md'
        self.dispatch = self.ai / 'dispatch/demo.json'
        self.out = self.ai / 'spec-out/demo.json'
        self.src = self.repo / 'ai_new/example.py'
        self.quote = 'return 987654321'
        write(str(self.repo), 'ai_new/example.py', self.quote + '\n')
        self.bank(MINI_BANK)
        self.put(self.dem / 'demo.yaml', MINI_REC)

    def put(self, path, data):
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(json.dumps(data, ensure_ascii=False), encoding='utf8')

    def read(self, path):
        return json.loads(path.read_text(encoding='utf8'))

    def bank(self, bank):
        self.put(self.repo / 'docs/demand-question-bank.yaml', {'questions': bank})

    def cli(self, name, *args, rc=0):
        result = run([PY, '-B', self.tools / (name + '.py'), *args,
                      '--root', self.repo, '--ai-root', self.ai])
        if result['rc'] != rc:
            raise RuntimeError(result['cmd'] + str(result['rc']) + result['out'] + result['err'])
        return result

    def fresh(self, *args):
        self.cli('fresh_queue', *args)
        return self.row()

    def row(self):
        return next(r for r in self.read(self.queue) if r['demand'] == 'demo')

    def answer(self):
        return {'value': 'fixture', 'verified_by': 'quote:ai_new/example.py::' + self.quote,
                'evidence': [{'file': 'ai_new/example.py', 'line': 1, 'quote': self.quote}]}

    def issue(self):
        row = self.fresh('--issue', 'demo')
        self.put(self.out, {'demand': 'demo', 'inputs': row['inputs'],
                            'dispatch_id': row['dispatch_id'], 'gaps': {}, 'drift': [],
                            'answers': {p['qid']: self.answer() for p in row['pairs'] if p['included']}})
        return row

    def complete(self):
        self.issue()
        self.cli('mark_queue_done', 'demo')
        result = self.fresh()
        if result['status'] != 'done' or result['receipt_state'] != 'valid':
            raise RuntimeError('valid dispatch rejected: ' + str(result))
        return result

    def explain(self):
        res = run([PY, '-B', self.repo / 'scripts/gate_demand_qa.py', '--explain', 'demo'])
        if res['rc'] != 0:
            raise RuntimeError(str(res))
        return jout(res)


@case('Q01', 'W4')
def q01(ctx):
    f = QueueFixture(ctx)
    initial = f.complete()
    added = {'id': 'Q.new', 'ask': '新增题', 'base': True}
    f.bank(MINI_BANK + [added])
    active = f.fresh()
    f.bank(MINI_BANK + [dict(added, status='retired')])
    retired = f.fresh()
    checked = f.complete()
    f.bank(MINI_BANK + [added])
    restored = f.fresh()
    final = f.complete()
    subs = [
        sub('全部配对有记录', '两题都在 pairs 里', str(initial['pairs']),
            [p['qid'] for p in initial['pairs'] if p['included']] == ['Q.a', 'Q.b'], 'pair-missing'),
        sub('新增适用题使旧回执失效', '重开且指出 questions', str(active['receipt_changed']),
            active['status'] == 'reopened' and active['need'] == 3
            and active['receipt_changed'] == ['questions'], 'stale-missed'),
        sub('退休不欠答', '排除理由 status:retired', str(retired['pairs']),
            retired['pairs'][-1]['exclusion'] == 'status:retired' and checked['need'] == 2,
            'retired-still-needed'),
        sub('恢复后重新校验', '旧回执重开，新派单核验后有效', str(restored['status']),
            restored['status'] == 'reopened' and final['need'] == 3
            and final['dispatch_id'] != checked['dispatch_id'] and final['history'], 'not-restored')]
    return subs, [initial, active, retired, checked, restored, final]


@case('Q02', 'W4')
def q02(ctx):
    f = QueueFixture(ctx)
    f.body.parent.mkdir()
    f.body.write_text('# 先例\n状态：已采纳\n原规则', encoding='utf8')
    f.put(f.dem / 'demo.yaml', dict(MINI_REC, inherit=['parent'], decisions=['ADR-0001'], on=[]))
    f.put(f.dem / 'parent.yaml', {'id': 'parent', 'what': {'claim': '原契约'}})
    first = f.complete()
    f.put(f.dem / 'other.yaml', {'id': 'other', 'description': '无关需求'})
    unrelated = f.fresh()
    subs = [sub('无关项', '保持 done', unrelated['status'], unrelated['status'] == 'done'
                and first['receipt'] == unrelated['receipt'], 'unrelated-reopen')]
    log = [first, unrelated]
    for name, key, action in [
            ('改继承契约', 'inherit', lambda: f.put(f.dem / 'parent.yaml',
                                           {'id': 'parent', 'what': {'claim': '新契约'}})),
            ('改问题文本', 'questions', lambda: f.bank(bank_with(0, ask='新问题'))),
            ('同 ID 决定改正文', 'decisions', lambda: f.body.write_text(
                '# 先例\n状态：已采纳\n新规则', encoding='utf8')),
            ('上位决定撤销', 'decisions', lambda: f.body.write_text(
                '# 先例\n状态：已撤销\n新规则', encoding='utf8')),
            ('上位决定被取代', 'decisions', lambda: f.body.write_text(
                '# 先例\n状态：已弃用（被 0002 取代）', encoding='utf8'))]:
        if name == '上位决定被取代':
            f.body.write_text('# 先例\n状态：已采纳\n新规则', encoding='utf8')
        prior = f.complete()
        action()
        row = f.fresh()
        log.extend([prior, row])
        subs.append(sub(name, '仅因 ' + key + ' 重开', str(row['receipt_changed']),
                        row['status'] == 'reopened' and row['receipt_changed'] == [key]
                        and row['history'][-1]['receipt'] == prior['receipt'], 'dependency-blind'))
    return subs, log


@case('Q03', 'W4')
def q03(ctx):
    f = QueueFixture(ctx)
    f.bank([{'id': 'Q.n', 'applies_to': ['route_like:alpha.*']},
            {'id': 'Q.g', 'applies_to': ['route_like:gamma.*']},
            {'id': 'Q.x', 'applies_to': ['route_like:none*']},
            {'id': 'Q.l', 'base': True, 'layer': ['cloud']},
            {'id': 'Q.f', 'base': True, 'followup_if': 'Q.n == yes'}])
    (f.repo / 'ai_new/modules/agent/gamma').mkdir(parents=True)
    subs, log = [], []
    for value in ('yes', 'no'):
        rec = dict(MINI_REC, do=[{'call': 'alpha.beta'}, {'then': [{'send': 'gamma.delta'}]}],
                   answers={'Q.n': {'value': value}})
        f.put(f.dem / 'demo.yaml', rec)
        row = f.fresh()
        shown = jout(f.cli('demand_questions', 'demo', '--json'))
        qa = f.explain()
        needed = [p['qid'] for p in row['pairs'] if p['included']]
        expected = ['Q.n', 'Q.g'] + (['Q.f'] if value == 'yes' else [])
        log.append([row, shown, qa])
        subs.append(sub('嵌套路由及追问-' + value, '调度/展示/QA 一致', str(needed),
                        needed == shown['need'] == qa['need'] == expected
                        and row['inputs'] == shown['inputs'] == qa['inputs']
                        and row['caps'] == shown['routes'] == ['alpha.beta', 'gamma.delta']
                        and row['modules'] == ['ai_new/modules/agent/gamma'], 'divergent-need'))
        subs.append(sub('排除理由-' + value, '层级、谓词、追问分列', str(qa['excluded']),
                        qa['excluded'] == shown['excluded'] == {
                            'Q.x': 'applies:false', 'Q.l': 'layer:cloud',
                            **({'Q.f': 'followup:false'} if value == 'no' else {})}, 'layer-leak'))
    return subs, log


@case('Q04', 'W4')
def q04(ctx):
    f = QueueFixture(ctx)
    valid = f.complete()
    subs = [sub('有效完整回执', '校验通过且刷新后仍 done', valid['status'],
                valid['receipt']['dispatch_id'] == valid['dispatch_id']
                and valid['receipt']['output_sha256'] == sha_file(f.out), 'valid-reopened')]
    log = [valid]
    for label, state in [('缺回执', 'missing'), ('旧回执', 'stale'), ('伪造来源', 'unverifiable'),
                         ('超时', 'expired'), ('不存在的产出', 'unverifiable'),
                         ('伪造产出', 'unverifiable'), ('无派单', 'unverifiable')]:
        f.put(f.queue, [valid])
        row = f.row()
        dispatch = f.read(f.dispatch)
        output = f.out.read_bytes()
        if label == '缺回执':
            row['receipt'] = None
        elif label == '旧回执':
            row['receipt']['inputs']['questions'] = 'old'
        elif label == '伪造来源':
            row['receipt']['source'] = 'spec-out/never-issued.json'
        elif label == '超时':
            f.put(f.dispatch, dict(dispatch, expires=time.time() - 1))
        elif label == '不存在的产出':
            f.out.unlink()
        elif label == '伪造产出':
            f.put(f.out, dict(f.read(f.out), dispatch_id='forged'))
        else:
            f.dispatch.unlink()
        f.put(f.queue, [row])
        changed = f.fresh()
        log.append(changed)
        subs.append(sub(label, state + ' 且历史可查', str(changed.get('receipt_changed')),
                        changed['status'] == 'reopened' and changed['receipt_state'] == state
                        and changed['history'][-1]['receipt'] == row['receipt'], 'invalid-done'))
        if label in ('伪造产出', '不存在的产出', '无派单', '超时'):
            f.put(f.queue, [row])
            f.cli('mark_queue_done', 'demo', rc=1)
            subs.append(sub('标记失败落盘-' + label, '重开', f.row()['status'],
                            f.row()['status'] == 'reopened' and f.row()['history'], 'failed-not-saved'))
        f.put(f.dispatch, dispatch)
        f.out.write_bytes(output)
    return subs, log


@case('Q05', 'W4')
def q05(ctx):
    f = QueueFixture(ctx)
    f.bank([{'id': q, 'base': True} for q in ['Q.a', 'Q.b', 'Q.c', 'Q.d']])
    f.issue()
    answers = {'Q.a': {'na': '无写入', 'by': '仅读，不写'},
               'Q.b': {'na': '关键词', 'by': '写入权限'},
               'Q.c': dict(f.answer(), gap='仍缺上限'),
               'Q.d': dict(f.answer(), value='待定')}
    f.put(f.dem / 'demo.yaml', dict(MINI_REC, answers=answers))
    f.put(f.out, dict(f.read(f.out), answers=answers))
    ev = f.explain()
    f.cli('verify_spec_out', 'demo', rc=1)
    f.cli('mark_queue_done', 'demo', rc=1)
    result = ev['classification']
    subs = [sub('合法不适用', '仅 Q.a', str(result['na']), result['na'] == ['Q.a'], 'na-lost'),
            sub('关键词和待定', '均未闭合', str(result['unspecified']),
                [x['qid'] for x in result['unspecified']] == ['Q.b', 'Q.d'], 'weak-na-accepted'),
            sub('部分答复', '计入 partial，不能完成', str(result['partial']),
                [x['qid'] for x in result['partial']] == ['Q.c'] and f.row()['status'] != 'done',
                'partial-as-answered'),
            sub('分列不互相顶替', '4 题分列', str(ev['counts']),
                ev['counts'] == {'need': 4, 'answered': 0, 'partial': 1, 'na': 1, 'unspecified': 2},
                'double-count')]
    # Compare the actual candidate against the installed document using the QA CLI.
    import yaml
    f.bank([{'id': 'Q.a', 'base': True}])
    path = f.dem / 'demo.yaml'
    original = dict(MINI_REC, answers={
        'Q.a': {'claim': {'kind': 'route', 'ref': 'alpha.beta'}},
        'Q.other': {'value': 'unchanged', 'claim': {'kind': 'event', 'ref': 'beta.keep'}}})
    logs = []
    for label, answer in [('gap-only', dict(f.answer(), gap='重试次数尚待决定')),
                          ('complete', f.answer())]:
        data = dict(demand='demo', answers={'Q.a': answer}, drift=[], gaps={})
        f.put(path, dict(MINI_REC, answers=data['answers']))
        candidate = f.explain()['classification']
        partial = label == 'gap-only'
        wanted = [{'qid': 'Q.a', 'gap': answer['gap']}] if partial else []
        subs.append(sub('候选状态-' + label, wanted, candidate,
                        candidate['partial'] == wanted and candidate['answered'] == ([] if partial else ['Q.a']),
                        'candidate-state'))
        f.put(f.out.with_name('demo.clarify.json'), data)
        f.put(f.out.with_name('demo.verify.json'), {'demand': 'demo', 'drift': []})
        f.put(f.out.parent / '_fresh/demo.clarify.json', data)
        f.put(f.ai / 'updates.json', {'answers': data['answers']})
        path.write_text(yaml.safe_dump(original, allow_unicode=True, sort_keys=False), encoding='utf8')
        f.put(f.out, {})
        flags = ['demo', '--root', f.repo, '--ai-root', f.ai, '--write']
        merge = run([PY, '-B', f.tools / 'merge_spec.py', *flags])
        merged = f.read(f.out)
        subs.append(sub('合并保留状态-' + label, data['answers'], merged,
                        merge['rc'] == 0 and merged.get('answers') == data['answers']
                        and merged.get('gaps') == ({'Q.a': answer['gap']} if partial else {}),
                        'merge-state'))
        for entry in ('write_back_clarify', 'write_back_spec', 'write_back_safe'):
            path.write_text(yaml.safe_dump(original, allow_unicode=True, sort_keys=False), encoding='utf8')
            f.put(f.out, data)
            before = sha_file(path)
            prior = f.explain()['classification']
            args = (['--yaml', path, '--updates', f.ai / 'updates.json', '--write', '--json']
                    if entry == 'write_back_safe' else flags)
            res = run([PY, '-B', f.tools / (entry + '.py'), *args])
            after = sha_file(path)
            current = yaml.safe_load(path.read_text(encoding='utf8'))
            actual = f.explain()['classification']
            detail = dict(entry=entry, label=label, rc=res['rc'], candidate=candidate, prior=prior,
                          installed=actual, document=current, sha=[before, after])
            logs.append(detail)
            if partial:
                ok = (res['rc'] in (1, 2) and 'unresolved-answer' in res['out'] + res['err']
                      and before == after and prior == actual and original == current)
            else:
                ok = (res['rc'] == 0 and before != after and actual == candidate
                      and current['answers'].get('Q.other') == original['answers']['Q.other']
                      and current['answers']['Q.a'].get('claim') == original['answers']['Q.a']['claim']
                      and current['answers']['Q.a']['value'] == answer['value'])
            subs.append(sub(entry + '-' + label, '写前拒绝且原件未变' if partial else '单题写入完整，保留兄弟与 claim',
                            detail, ok, 'answer-state-drift'))
    return subs, {'qa': ev, 'writes': logs}


# ---------------------------------------------------------------- W5

def offline_review(inputs, role, fields, **overrides):
    """Ephemeral keys belong only to synthetic role fixtures."""
    import base64
    import review_proof as proof
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    issuer, reviewer = Ed25519PrivateKey.generate(), Ed25519PrivateKey.generate()
    def public(key):
        return base64.b64encode(key.public_key().public_bytes_raw()).decode()
    def signed(key, payload):
        return dict(payload=payload, signature=base64.b64encode(key.sign(proof.canonical(payload))).decode())
    now = time.time()
    task = dict(id=os.urandom(12).hex(), author='clarify-7', reviewer='review-9',
                role=role, issued=now - 1, expires=now + 120, public_key=public(reviewer), inputs=inputs)
    task.update(overrides)
    receipt = dict(fields, role=role, at=now, dispatch_sha=proof.digest(task))
    return public(issuer), dict(dispatch=signed(issuer, task), receipt=signed(reviewer, receipt))


def evidence_for(path, root, line):
    file = Path(root) / path
    return dict(file=path, line=line, quote=file.read_text(encoding='utf8').splitlines()[line-1],
                sha256=sha_file(file))


@case('S01', 'W5')
def s01(ctx):
    import semantic_verdict as sv
    import gen_demand_ledger as gl
    qa = qa_mod()
    if Path(qa.ROOT).resolve() != Path(ctx.repo).resolve():
        raise RuntimeError('QA was imported from another checkout')
    q = {'id': 'Q.a', 'base': True, 'ask': '同一请求是否复用？'}
    anchor = 'test:test_channel_routes.py::test_idem_done_reuses_result'
    yes, no = [dict(value=v, verified_by=anchor) for v in ('必须复用', '禁止复用')]
    rec = {'id': 'demo', 'description': '同一请求复用', 'do': []}
    decision = dict(id='ADR-9000', effective=True, body='同一请求复用')
    fields = dict(basis=decision['id'], scenario={'true': '同一标识只建一次', 'false': '同一标识第二次新建'},
                  outcome='accept', recheck_if='承诺改写', evidence=evidence_for(
                      'ai_new/modules/agent_test/private/test_channel_routes.py', ROOT, 211))
    key, envelope = offline_review(sv.proof.binding(rec, q, yes, decision), 'verify', fields)
    def evaluate(answer, receipt, d=decision):
        return sv.verdict(answer, receipt, rec, ROOT, [d], question=q, authority=key)['state']
    invalid = dict(fields, evidence=dict(fields['evidence'], line=210))
    bad_key, bad_proof = offline_review(sv.proof.binding(rec, q, yes, decision), 'verify', invalid)
    wrong = sv.verdict(yes, bad_proof, rec, ROOT, [decision], question=q, authority=bad_key)
    pairs = [qa.evaluate_demand(dict(rec, answers={'Q.a': a}), [q])['answered'] for a in (yes, no)]
    without = [evaluate(a, dict(fields, role='verify', basis='ADR-999999')) for a in (yes, no)]
    bound = [evaluate(a, envelope) for a in (yes, no)]
    stale = [evaluate(yes, envelope, d) for d in (dict(decision, body='修改'), dict(decision, revoked=True))]
    mixed = dict(rec, answers={'Q.a': yes, **{'Q.'+str(i): no for i in range(37)}})
    bank = [q] + [dict(q, id='Q.'+str(i)) for i in range(37)]
    counts = gl.answer_counts(mixed, bank, {'Q.a': envelope}, key, decisions=[decision])
    return [
        sub('同锚错行', 'rejected', wrong, wrong['state'] == 'rejected', 'bad-line'),
        sub('双结构对照', [['Q.a']]*2, pairs, pairs == [['Q.a']]*2, 'structure'),
        sub('自填 verify 无权', '双待裁', without, without == ['pending-adjudication']*2, 'self-issued'),
        sub('独立回执绑定答案', '一通过一待裁', bound, bound == ['semantic-pass', 'pending-adjudication'], 'reuse'),
        sub('依据同号修改或撤销', '双待裁', stale, stale == ['pending-adjudication']*2, 'old-basis'),
        sub('逐题汇总', '1 通过 37 待裁，整条未过', [counts['semantic'], counts['pending']],
            counts['semantic'] == 1 and counts['pending'] == 37 and not gl.complete(counts, 38), 'aggregate'),
    ], {'authority': key, 'envelope': envelope, 'counts': counts}


@case('S02', 'W5')
def s02(ctx):
    import semantic_verdict as sv
    path = 'ai_new/modules/agent/demo/private/_p.py'
    repo = mkrepo(ctx, 's02', {path: IMPL, 'docs/note.md': 'demo.changed\n'})
    rec = {'id': 'demo', 'do': [{'call': 'demo.wire'}]}
    question = dict(id='Q.hook', ask='修改发生时发出什么事件？')
    decision = dict(id='ADR-9100', effective=True, body='修改时发出 demo.changed')
    rows, evidence = [], []
    for name, source, line, expected in [('真实无关', 'docs/note.md', 1, 'pending-adjudication'),
                                         ('错误行号', path, 99, 'rejected'),
                                         ('独立采信', path, 2, 'semantic-pass')]:
        answer = dict(value='demo.changed', verified_by='quote:' + source + '::demo.changed')
        anchor = evidence_for(source, repo, 1 if source != path else 2)
        anchor['line'] = line
        fields = dict(basis=decision['id'], outcome='accept', evidence=anchor,
                      scenario={'true': '事件为 demo.changed', 'false': '事件缺失'}, recheck_if='事件改名')
        key, envelope = offline_review(sv.proof.binding(rec, question, answer, decision), 'verify', fields)
        result = sv.verdict(answer, envelope, rec, repo, [decision], question=question, authority=key)
        rows.append(sub(name, expected, result, result['state'] == expected, 'evidence'))
        evidence.append([key, envelope])
    return rows, {'signed': evidence}


@case('S03', 'W5')
def s03(ctx):
    import input_packet
    res = run([PY, '-B', str(Path(ROOT)/'tools/demand/input_packet.py'), '--demand', 'artifacts-read',
               '--same-round', 'timer-create', '--json'])
    packet = jout(res)
    leaked = dict(packet, promise={'answers': {'secret': 'same round'}})
    active = {d['id']: d for d in packet['decisions']['effective']}
    history = {d['id']: d for d in packet['decisions']['history']}
    fixture = [dict(id='ADR-9001', title='旧', status='已撤销', effective=False, body='旧文不得传递')]
    prior = input_packet.build(ROOT, 'artifacts-read', decisions=fixture)
    return [
        sub('同轮隔离', '无泄漏且注入被拒', input_packet.check(leaked),
            res['rc'] == 0 and not input_packet.check(packet, ['timer-create'])
            and any('答案段' in s for s in input_packet.check(leaked)), 'leak'),
        sub('有效正文', '含有效原文，不含提案', list(active),
            '## 背景' in active['ADR-0001']['body'] and 'ADR-0008' in history
            and 'ADR-0008' not in active, 'effective'),
        sub('撤销仅留史', '无有效依据', prior['decisions'], not prior['decisions']['effective']
            and prior['decisions']['history'][0]['use'] and '旧文不得传递' not in str(prior), 'revoked'),
        sub('输入版本', '拒收错误摘要', packet['packet_digest'],
            bool(input_packet.check_receipt({'role':'verify','packet_digest':'bad'}, packet, 'verify')),
            'digest')
    ], {'digest': packet['packet_digest']}


@case('S04', 'W5')
def s04(ctx):
    import adjudicate as ad
    proposal = dict(scope='demo/Q.a', basis='ADR-9101', claim='相同请求新建')
    decisions = [dict(id='ADR-9101', effective=True, body='相同请求复用')]
    support = [dict(verdict='support', voter=i) for i in range(3)]
    objection = dict(counterexample='同一请求第二次返回不同标识', verdict='reject')
    rows, evidence = [], []
    for name, votes, scope, expected in (
            ('三票不得覆盖裁决', support, proposal['scope'], 'rejected'),
            ('少数反例触发复议', support + [objection], proposal['scope'], 'pending-adjudication'),
            ('权限不足局部移交', support, 'other/Q.b', 'handoff')):
        fields = dict(scope=scope, basis='ADR-9101', outcome='rejected',
                      outcome_reason='新建违反复用决定', recheck_if='依据失效')
        key, receipt = offline_review(ad.inputs(proposal, votes, decisions), 'adjudicate', fields)
        result = ad.decide(proposal, votes, decisions, key, receipt)
        rows.append(sub(name, expected, result, result['outcome'] == expected
                        and result['scope'] == proposal['scope']
                        and (len(votes) == 3 or result['counterexamples'] == [objection['counterexample']]),
                        'decision'))
        evidence.append([key, receipt])
    return rows, {'votes': support, 'proofs': evidence}



@case('S05', 'W5')
def s05(ctx):
    # The immutable specimen is independent of the live ratchet and never written by the gate.
    root = Path(ctx.work) / 'spec'
    api = root / 'ai_new/modules/demo/data/api.yaml'
    promise = root / DEM_REL / 'retain.yaml'
    base = root / 'scripts/spec-conformance-baseline.yaml'
    for f in (api, promise, base):
        f.parent.mkdir(parents=True, exist_ok=True)
    promise.write_text('id: retain\nwhat:\n  claim: keep record\nhow:\n  do:\n    - call: demo.keep\n',
                       encoding='utf-8')
    base.write_text(json.dumps({'items': {'ghost_route': [], 'ghost_claim': [],
                                           'undeclared': [['route', 'demo.old']]},
                                'stats': {'ghost_route': 0, 'ghost_claim': 0, 'unstructured': 0,
                                          'undeclared': {'route': 1, 'event': 0,
                                                         'errcode': 0, 'idem': 0}}}), encoding='utf-8')
    ids = [sha_file(promise), sha_file(base)]
    runs, subs = {}, []

    def check(name, routes, expected, old, new, retired, missing=False):
        api.write_text(json.dumps({'routes': {key: {} for key in routes}}), encoding='utf-8')
        out = root / (name + '.json')
        res = ctx.gate('gate_spec_conformance.py', '--root', root, '--json', out)
        report = json.loads(out.read_text(encoding='utf-8')) if out.exists() else {}
        runs[name] = {'rc': res['rc'], 'report': report, 'routes': routes,
                      'api_sha256': sha_file(api), 'before': ids,
                      'after': [sha_file(promise), sha_file(base)]}
        split = report.get('split', {}).get('undeclared', {})
        wanted = {'old': old, 'new': new, 'retired': retired}
        measured = {k: split.get(k) for k in wanted}
        ok = (res['rc'] == report.get('exit') == expected and measured == wanted
              and runs[name]['after'] == ids and report.get('conformance') == 'drift'
              and (expected != 3 or (report.get('pending') and 'GATE PENDING' in res['out']
                                     and 'GATE PASS' not in res['out']))
              and (expected != 1 or bool(report.get('problems'))))
        gaps = report.get('drift', [])
        if missing:
            ok = ok and any(g.get('kind') == 'ghost_route' and g.get('demand') == 'retain'
                            and g.get('ref') == 'demo.keep' and g.get('demand_sha256') == ids[0]
                            for g in gaps)
        else:
            ok = ok and all(g.get('kind') != 'ghost_route' for g in gaps)
        ok = ok and all(any(g.get('kind') == 'undeclared' and g.get('ref') == ref
                            and g.get('surface') == kind for g in gaps) for kind, ref in old + new)
        subs.append(sub(name, {'rc': expected, 'undeclared': wanted, 'ghost': missing},
                        {'rc': res['rc'], 'undeclared': measured, 'drift': gaps},
                        ok, 'drift-or-identity-mismatch'))

    old, new = [['route', 'demo.old']], [['route', 'demo.new']]
    check('既有未声明项', ['demo.keep', 'demo.old'], 0, old, [], [])
    check('同类等量替换', ['demo.keep', 'demo.new'], 3, [], new, old)
    check('旧债与新增并存', ['demo.keep', 'demo.old', 'demo.new'], 1, old, new, [])
    check('实现偏离承诺', ['demo.old', 'demo.new'], 1, old, new, [], True)
    check('恢复实现后重新扫描', ['demo.keep', 'demo.old'], 0, old, [], [])
    out = root / 'live.json'
    res = ctx.gate('gate_spec_conformance.py', '--json', out)
    report = json.loads(out.read_text(encoding='utf-8')) if out.exists() else {}
    undecl = report.get('split', {}).get('undeclared', {})
    totals = report.get('stats', {}).get('undeclared', {})
    measured = {k: len(undecl.get(k, [])) for k in ('old', 'new', 'retired')}
    subs.append(sub('真实仓库分列', '分列与扫描数一致，有欠项不得声称完全符合', measured,
                    res['rc'] == report.get('exit') and res['rc'] in (0, 1, 3)
                    and set(measured).issubset(undecl) and totals
                    and measured['old'] + measured['new'] == sum(totals.values())
                    and (not sum(totals.values()) or report.get('conformance') == 'drift')
                    and (not measured['new'] or res['rc'] != 0), 'inconsistent-report'))
    return subs, {'runs': runs, 'live': report}


@case('S06', 'W5')
def s06(ctx):
    out = os.path.join(ctx.work, 's06-ledger.json')
    res = ctx.gate('gen_demand_ledger.py', '--out', os.path.join(ctx.work, 's06.md'),
                   '--json', out)
    doc = json.load(io.open(out, encoding='utf-8')) if os.path.isfile(out) else {}
    totals = doc.get('totals') or {}
    import gen_demand_ledger as gl
    import gate_demand_qa as qa
    anchor = 'test:test_channel_routes.py::test_idem_done_reuses_result'
    rec = dict(MINI_REC, answers={
        'Q.a': {'value': 'v', 'verified_by': anchor},
        'Q.b': {'value': 'v', 'verified_by': anchor},
        'Q.c': {'value': 'v', 'verified_by': anchor, 'gap': '尚缺边界'},
        'Q.d': {'na': True, 'by': '仅读，不写'}})
    bank = [dict(id=q, base=True, ask=q) for q in rec['answers']]
    counts = gl.answer_counts(rec, bank)
    partitions = [sum(r['counts'][k] for k in ('semantic','pending','rejected','exemption',
                                              'partial','unspecified')) == r['need']
                  for r in doc.get('rows', [])]
    subs = [
        sub('引用次数 vs 唯一引用', '3 次引用 = 1 个唯一锚点',
            'total=%d unique=%d' % (counts['total'], len(counts['unique'])),
            counts['total'] == 3 and len(counts['unique']) == 1, 'duplicates-inflate'),
        sub('有效性与欠答', [1,1,2], [counts['verified'], counts['partial'], counts['pending']],
            counts['verified'] == 1 and counts['partial'] == 1 and counts['pending'] == 2, 'partial'),
        sub('全部逐题可复算', 'rc0 且每条分项之和等于题量', len(partitions),
            res['rc'] == 0 and bool(partitions) and all(partitions), 'partition'),
        sub('na 单列', 'exemption=1', 'exemption=%d' % counts['exemption'],
            counts['exemption'] == 1, 'na-counted-as-answer'),
        sub('语义未裁不算通过', 'semantic=0 pending>0',
            'semantic=%d pending=%d' % (counts['semantic'], counts['pending']),
            counts['semantic'] == 0 and counts['pending'] > 0, 'quoted-as-semantic'),
        sub('全仓四列互不顶替', 'total>=unique>=verified，按需答分列',
            'refs=%s unique=%s verified=%s' % (totals.get('total'), totals.get('unique'),
                                               totals.get('verified')),
            totals.get('total', 0) >= totals.get('unique', 0) >= totals.get('verified', 0) > 0
            and totals['exemption'] <= totals['need']
            and sum(totals[k] for k in ('answered', 'partial', 'unspecified', 'exemption')) == totals['need']
            and all(totals[k] == sum(r['counts'][k] for r in doc['rows'])
                    for k in ('partial', 'unspecified', 'exemption', 'pending', 'semantic')),
            'columns-inconsistent'),
    ]
    return subs, {'counts': {k: v for k, v in counts.items() if k != 'unique'},
                  'totals': totals}


# ---------------------------------------------------------------- W6 / G

def registry():
    import yaml
    return yaml.safe_load(io.open(REG, encoding='utf-8').read()) or {}


def sandbox(ctx, name):
    folder = Path(ctx.work) / name
    shutil.copytree(Path(ROOT) / 'scripts', folder / 'scripts',
                    ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
    for src in (CASES_TSV, '.github/workflows/ci.yml', 'docs/ci-parity-exceptions.md', '.python-version'):
        path = Path(ROOT) / src
        dest = folder / path.relative_to(ROOT)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, dest)
    return folder


def check_damage(ctx, name, changes):
    folder = sandbox(ctx, name)
    for rel, old, new in changes:
        path = folder / rel
        text = path.read_text(encoding='utf8') if path.exists() else ''
        if old not in text:
            raise ValueError('fault not injected: ' + old)
        path.write_text(text.replace(old, new, 1), encoding='utf8', newline='\n')
    return run([PY, '-B', 'scripts/gen_governance_registry.py', '--check', '--first'], cwd=folder)


def static_fixture(ctx, mode, script):
    """Select by semantic job/step/gate identity, never by first matching YAML text."""
    import yaml
    from governance_contract import STATIC
    folder = sandbox(ctx, 'matrix-' + mode)
    path = folder / '.github/workflows/ci.yml'
    doc = yaml.safe_load(path.read_text(encoding='utf8'))
    if True in doc:
        doc['on'] = doc.pop(True)
    job = doc['jobs']['static']
    step, = [s for s in job['steps'] if s.get('run', '').strip() == STATIC]
    matrix = job['strategy']['matrix']
    row, = [g for g in matrix['gate'] if g['script'] == script]
    if mode == 'control':
        matrix['gate'].reverse()
    elif mode in ('exclude', 'exclude-range'):
        matrix['exclude'] = [{'gate': dict(row)}]
    elif mode == 'duplicate':
        matrix['gate'].append(dict(row))
    elif mode == 'step-skip':
        step['if'] = False
    elif mode == 'job-skip':
        job['if'] = False
    elif mode == 'ignored':
        step['continue-on-error'] = True
    elif mode == 'range':
        row['range'] = False
    elif mode == 'removed':
        matrix['gate'].remove(row)
    elif mode == 'include':
        matrix['include'] = [{'gate': dict(row)}]
    else:
        raise ValueError(mode)
    path.write_text(yaml.safe_dump(doc, allow_unicode=True, sort_keys=False), encoding='utf8')
    return folder


@case('G01', 'W6')
def g01(ctx):
    from governance_contract import STATIC
    base = ctx.gate('gen_governance_registry.py', '--check', '--first')
    subs = [sub('登记与实际执行契约', 'rc=0', base['out'], base['rc'] == 0, 'registry-drift')]
    faults = [
        ('disabled-command', '.github/workflows/ci.yml', STATIC, 'echo disabled'),
        ('expired-exception', 'docs/ci-parity-exceptions.md', '2026-12-31', '2001-01-01'),
        ('未登记门禁', 'scripts/gate_unregistered_demo.py', '', 'def main(): return 0'),
        ('disabled-command', '.github/workflows/ci.yml', '--suite all', '--suite first'),
    ]
    for i, (reason, *change) in enumerate(faults):
        res = check_damage(ctx, 'g01-' + str(i), [change])
        subs.append(sub(change[1] or change[0], reason, res['out'],
                        res['rc'] == 1 and reason in res['out'], reason))
    target = 'gate_assertion_freeze.py'
    for mode, error in [('control', None), ('exclude', 'excluded-job ' + target),
                        ('duplicate', 'duplicate-job ' + target), ('step-skip', 'disabled-command ' + STATIC),
                        ('job-skip', 'disabled-job static'), ('ignored', 'disabled-command ' + STATIC),
                        ('include', 'unsupported-static-matrix include'), ('range', 'range-drift')]:
        folder = static_fixture(ctx, mode, 'gate_evidence_change.py' if mode == 'range' else target)
        result = run([PY, '-B', 'scripts/gen_governance_registry.py', '--check'], cwd=folder)
        ok = (result['rc'] == 0 and 'CHECK PASS' in result['out'] if error is None else
              result['rc'] == 1 and error in result['out'] and 'CHECK FAIL' in result['out'])
        subs.append(sub(mode, error or 'CHECK PASS', result['out'], ok, 'matrix-' + mode))
        if mode == 'exclude':
            for args in (['--case', 'G03'], ['--case', 'G04'], ['--prove']):
                check = run([PY, '-B', 'scripts/verify_governance.py', *args, '--json'], cwd=folder)
                issues = (jout(check) or {}).get('issues', [])
                subs.append(sub('excluded ' + args[-1], error, issues,
                                check['rc'] == 1 and error in issues, 'excluded-job'))
    return subs, {'faults': faults, 'target': target}


@case('G02', 'W6')
def g02(ctx):
    from governance_contract import STATIC
    folder = sandbox(ctx, 'g02')
    target = folder / 'scripts/gate_change_coupling.py'
    original = target.read_text(encoding='utf8')
    subs = []
    for name, needle, replacement in (
            ('control', '', ''),
            ('constant', 'def main(argv=None):', 'def main(argv=None):\n    return 0'),
            ('deleted', 'stats, violations, pending = evaluate_scope(root, scope)',
             'stats, violations, pending = {"changed":0}, [], []')):
        edited = original.replace(needle, replacement)
        target.write_text(edited, encoding='utf8')
        res = run([PY, '-B', 'scripts/verify_governance.py', '--case', 'H01', '--json'], cwd=folder)
        data = jout(res) or {}
        ok = (res['rc'] == 0 and data.get('passed') == 1 if name == 'control'
              else edited != original and res['rc'] == 1 and data.get('failed') == ['H01'])
        subs.append(sub(name, 'H01 ' + ('pass' if name == 'control' else 'fail'), res['rc'], ok, name))
    empty = ('scripts/verify_governance.py', 'def w05(ctx):', 'def w05(ctx):\n    return [], {}')
    remove = ('scripts/verify_governance.py', 'def h02(ctx):', 'def h02(ctx):\n    return [sub("dummy",1,1,True)], {}')
    lower = (os.path.relpath(CASES_TSV, ROOT), '均报同一违规', '可以不报违规')
    combo = [empty, lower, ('.github/workflows/ci.yml', STATIC, 'echo disabled'),
             ('docs/ci-parity-exceptions.md', '2026-12-31', '2001-01-01')]
    for i, (changes, reasons) in enumerate((
            ([empty], ['unapproved-scenario W05']), ([remove], ['unapproved-scenario H02']),
            ([lower], ['unapproved-cases']),
            (combo, ['unapproved-scenario W05', 'unapproved-cases', 'disabled-command', 'expired-exception']))):
        res = check_damage(ctx, 'damage-' + str(i), changes)
        subs.append(sub('negative-' + str(i), reasons, res['out'],
                        res['rc'] == 1 and all(r in res['out'] for r in reasons), 'damage-missed'))
    return subs, {'combined': combo}


@case('G03', 'W6')
def g03(ctx):
    from governance_contract import STATIC, workflow_errors
    errors = workflow_errors()
    subs = [sub('workflow', [], errors, not errors, 'workflow-drift')]
    if errors:
        return subs, {'errors': errors}
    gate = 'gate_change_coupling.py'
    damaged = static_fixture(ctx, 'exclude-range', gate)
    res = run([PY, '-B', 'scripts/ci_static.py', gate], cwd=damaged)
    subs.append(sub('排除范围门禁', 'rc=2 且无子命令', res['err'],
                    res['rc'] == 2 and 'excluded-job ' + gate in res['err']
                    and '"argv"' not in res['err'], 'excluded-range'))
    root = Path(mkrepo(ctx, 'events', {'ai_new/modules/agent/demo/private/_p.py': IMPL,
                                        DEM_REL + '/demo.yaml': DEMAND}))
    base = git(root, 'rev-parse', 'HEAD')['out'].strip()
    git(root, 'checkout', '-qb', 'feature')
    append(root, 'ai_new/modules/agent/demo/private/_p.py', 'def added(ctx):\n    ctx.hooks.point("demo.more")\n')
    git(root, 'commit', '-qam', 'feature')
    head = git(root, 'rev-parse', 'HEAD')['out'].strip()
    git(root, 'checkout', '-qb', 'trunk', base)
    write(root, 'notes', 'side')
    git(root, 'add', 'notes')
    git(root, 'commit', '-qm', 'side')
    side = git(root, 'rev-parse', 'HEAD')['out'].strip()
    git(root, 'checkout', '-q', 'feature')
    shallow = root.parent / 'shallow'
    git(root, 'clone', '-q', '--depth=1', root.as_uri(), str(shallow))
    for path in [root, shallow]:
        for rel in ('scripts', '.github', '.python-version'):
            src = Path(ROOT) / rel
            if src.is_dir():
                shutil.copytree(src, path / rel)
            else:
                shutil.copy(src, path)
    script = 'gate_change_coupling.py'
    def replay(label, event, before, after, rc, reason='', cwd=root, gate=script):
        body = {'before': before, 'after': after, 'pull_request': {'base': {'sha': before}}}
        event_file = cwd / 'event.json'
        event_file.write_text(json.dumps(body))
        args = STATIC.replace('${{ matrix.gate.script }}', gate).split()[1:]
        result = run([PY, *args], cwd=cwd, env={'GITHUB_EVENT_PATH': str(event_file),
                     'GITHUB_EVENT_NAME': event, 'GITHUB_SHA': after})
        commands = [json.loads(line)['argv'] for line in result['err'].splitlines()
                    if line.startswith('{"argv":')]
        want = [] if rc == 2 else [[PY, '-B', 'scripts/' + gate, '--base', base if label == 'PR' else before,
                                   '--head', after]]
        subs.append(sub(label, [rc, want, reason], [result['rc'], commands],
                        result['rc'] == rc and commands == want and reason in result['err']
                        and (rc != 1 or 'R1' in result['out']), 'event-mismatch'))
    replay('PR', 'pull_request', side, head, 1)
    replay('push', 'push', base, head, 1)
    replay('evidence', 'push', base, head, 0, gate='gate_evidence_change.py')
    replay('first', 'push', '0'*40, head, 2, 'first-push')
    replay('missing', 'push', 'a'*40, head, 2, 'missing-object')
    replay('shallow', 'push', base, head, 2, 'shallow-clone', shallow)
    replay('unknown', 'other', base, head, 2, 'unknown-event')
    git(root, 'merge', '--no-ff', '-qm', 'merge', side)
    merged = git(root, 'rev-parse', 'HEAD')['out'].strip()
    replay('merge', 'push', side, merged, 1)
    write(root, '.python-version', '3.11')
    replay('runtime', 'push', side, merged, 2, 'version-drift')
    return subs, {'base': base, 'head': head, 'side': side, 'merge': merged}



@case('G04', 'W6')
def g04(ctx):
    reg = registry()
    gates = reg.get('gates') or []
    bad = []
    for gate in gates:
        entry = os.path.join(ROOT, gate.get('entry') or '')
        if not os.path.isfile(entry):
            continue
        text = io.open(entry, encoding='utf-8', errors='ignore').read()
        has_main = bool(re.search(r'(?m)^def main\(', text))
        if gate.get('kind') == 'helper' and has_main:
            bad.append('%s 登记为 helper 但有 main' % gate['id'])
        if gate.get('kind') == 'helper' and gate.get('block') == 'hard':
            bad.append('%s 是共享库却登记为硬阻断' % gate['id'])
        if gate.get('kind') == 'report' and gate.get('block') == 'hard':
            bad.append('%s 只产报告却登记为硬阻断' % gate['id'])
        if gate.get('block') == 'hard' and not has_main:
            bad.append('%s 登记为硬阻断但没有 CLI 入口' % gate['id'])
    cases_sha = hashlib.sha256(io.open(CASES_TSV, 'rb').read()).hexdigest()
    pinned = (reg.get('cases_source') or {}).get('sha256')
    suite = reg.get('suites') or {}
    subs = [
        sub('辅助库不当门禁', '无 helper 误登记', str(bad[:2]), not bad, 'misclassified'),
        sub('报告项不当硬拦截', 'report 一律 block=report',
            'hard-reports=%d' % sum(1 for g in gates
                                    if g.get('kind') == 'report' and g.get('block') == 'hard'),
            not any(g.get('kind') == 'report' and g.get('block') == 'hard' for g in gates),
            'report-hard'),
        sub('预期未被静默降低', 'cases.tsv 摘要与登记一致',
            'pinned=%s actual=%s' % (bool(pinned), pinned == cases_sha),
            pinned == cases_sha, 'expectations-drift'),
        sub('套件与清单一致', 'first=21 all=33',
            'first=%d all=%d' % (len(suite.get('first') or []), len(suite.get('all') or [])),
            len(suite.get('first') or []) == 21 and len(suite.get('all') or []) == 33,
            'suite-drift'),
        sub('验收器覆盖清单', '实现用例数 = all',
            'impl=%d' % len(ORDER), sorted(ORDER) == sorted(suite.get('all') or []),
            'case-missing'),
        sub('授权缺口可定位', '登记表写明 basis/scope/recheck',
            'authority=%s' % bool((reg.get('authority') or {}).get('basis')),
            all((reg.get('authority') or {}).get(k) for k in ('basis', 'scope', 'recheck')),
            'authority-missing'),
    ]
    for name, old, new in [('helper', 'kind: helper', 'kind: executable'),
                            ('report', 'kind: report\n  block: report', 'kind: report\n  block: hard')]:
        res = check_damage(ctx, name, [('scripts/governance-registry.yaml', old, new)])
        subs.append(sub(name, 'registry-drift', res['out'], res['rc'] == 1 and
                        'registry-drift' in res['out'], 'misclassified'))
    target = 'gate_assertion_freeze.py'
    folder = static_fixture(ctx, 'removed', target)
    generated = run([PY, '-B', 'scripts/gen_governance_registry.py'], cwd=folder)
    check = run([PY, '-B', 'scripts/gen_governance_registry.py', '--check'], cwd=folder)
    subs.append(sub('删除后同步重建登记', '缺少已审签对象 ' + target, check['out'],
                    generated['rc'] == 0 and check['rc'] == 1
                    and 'missing-job ' + target in check['out'], 'missing-job'))
    return subs, {'bad': bad, 'gates': len(gates)}


# ---------------------------------------------------------------- 运行器

def run_case(cid, repo, position=0):
    TRACE.clear()
    FIXTURES.clear()
    ctx = Ctx(repo, tempfile.mkdtemp(dir=WORK))
    package, fn = CASES[cid]
    entry = {'case_id': cid, 'package': package, 'state': 'fail', 'subs': [],
             'command': '', 'evidence': '', 'reason_code': '', 'exit': 2}
    try:
        # CLI modules loaded from a fixture may prepend its scripts directory.
        # Restore import resolution even when the scenario raises.
        paths = sys.path[:]
        modules = sys.modules.copy()
        try:
            subs, evidence = fn(ctx)
        finally:
            sys.path[:] = paths
            for name, module in list(sys.modules.items()):
                origin = getattr(module, '__file__', None)
                if origin and Path(origin).is_relative_to(WORK):
                    if name in modules:
                        sys.modules[name] = modules[name]
                    else:
                        sys.modules.pop(name, None)
        entry['subs'] = subs
        entry['ok'] = bool(subs) and all(row['ok'] for row in subs) and not any(r.get('timeout') for r in TRACE)
        entry['state'] = 'pass' if entry['ok'] else 'fail'
        entry['evidence'] = evidence
        if not TRACE:
            TRACE.append(dict(argv=['in-process', fn.__name__], cwd=repo,
                              input_digest=digest(inspect.getsource(fn)),
                              rc=0 if entry['ok'] else 1, out=evidence))
        entry['command'] = [r['argv'] for r in TRACE]
        entry['input_digest'] = digest([inspect.getsource(fn), [r['input_digest'] for r in TRACE]])
        for index, row in enumerate(subs):
            row.update(evidence_path=f"#/cases/{position}/subs/{index}",
                       command_ref=f"#/cases/{position}/trace", input_digest=entry['input_digest'],
                       exit=0 if row['ok'] else 1, state='pass' if row['ok'] else 'fail')
            row['raw_results'] = [dict(index=i, rc=r['rc'], input_digest=r['input_digest'])
                                  for i, r in enumerate(TRACE)]
        if not subs:
            entry['reason_code'] = 'empty-case'
        elif not entry['ok']:
            entry['reason_code'] = next((row['reason_code'] for row in subs if not row['ok']),
                                        'unspecified')
        entry['exit'] = 0 if entry['ok'] else 1
    except Exception as exc:  # noqa: BLE001 —— 验收环境异常必须显式暴露
        entry['state'] = 'error'
        entry['reason_code'] = 'harness-error'
        entry['detail'] = '%s: %s' % (type(exc).__name__, exc)
        entry['exception_trace'] = traceback.format_exc()[-1200:]
        entry['exit'] = 2
    entry["trace"] = list(TRACE)
    return entry


def prove(repo=ROOT):
    rows = [run_case(cid, repo, i) for i, cid in enumerate(('G01', 'G02', 'G03', 'G04'))]
    return {'detected': all(r['state'] == 'pass' for r in rows), 'cases': rows}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--suite', default='all', choices=('first', 'all', 'w1', 'w2', 'w3',
                                                       'w4', 'w5', 'w6'))
    ap.add_argument('--case', default=None)
    ap.add_argument('--repo', default=ROOT)
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--list', action='store_true')
    ap.add_argument('--prove', action='store_true')
    ap.add_argument('--out', default=None)
    args = ap.parse_args(argv)
    if Path(args.repo).resolve() != Path(ROOT).resolve():
        print(json.dumps(dict(error='run the verifier from the target checkout', planned=0,
                              passed=0, failed=[], errored=['repo'])))
        return 2
    reg = {}
    try:
        reg = registry()
    except Exception:  # noqa: BLE001 —— 缺登记表本身是 G04 的红，不该让整轮崩
        reg = {}
    suite = (reg.get('suites') or {})
    if args.list:
        print(json.dumps([{'case_id': cid, 'package': CASES[cid][0]} for cid in ORDER],
                         ensure_ascii=False, indent=1))
        return 0
    issues = []
    if args.prove or not args.case or args.case in CASES:
        import gen_governance_registry as gen
        import governance_contract as contract
        try:
            actual = gen.build()
            stage = 'all' if (not args.prove and (args.case.startswith(('S', 'Q')) if args.case else args.suite in ('all', 'w4', 'w5'))) else 'first'
            issues = gen.diff_registry(reg, actual) + contract.check(actual, stage)
        except Exception as exc:
            issues = [str(exc)]
        if issues:
            print(json.dumps(dict(planned=0, passed=0, executed=0, failed=['contract'],
                                  missing=[], errored=[], cases=[], issues=issues, detected=False),
                             ensure_ascii=False))
            return 1
    if args.prove:
        result = prove(args.repo)
        print(json.dumps(result, ensure_ascii=False, indent=1, default=str))
        return 0 if result['detected'] else 1
    if args.case:
        ids = [args.case]
    elif args.suite == 'first':
        ids = list(suite.get('first') or [])
    elif args.suite == 'all':
        ids = list(suite.get('all') or ORDER)
    else:
        want = 'W' + args.suite[1]
        ids = [cid for cid in ORDER if CASES[cid][0] == want]
    missing = [cid for cid in ids if cid not in CASES]
    results = []
    for cid in ids:
        if cid not in CASES:
            continue
        results.append(run_case(cid, args.repo, len(results)))
    planned = len(ids)
    passed = sum(1 for r in results if r['state'] == 'pass')
    failed = [r['case_id'] for r in results if r['state'] == 'fail']
    errored = [r['case_id'] for r in results if r['state'] == 'error']
    payload = {
        'verifier': 'verify_governance',
        'suite': args.case or args.suite,
        'repo': os.path.abspath(args.repo),
        'python': sys.version.split()[0],
        'planned': planned,
        'executed': len(results),
        'passed': passed,
        'failed': failed,
        'errored': errored,
        'missing': missing,
        'cases': results,
    }
    code = 0
    if not ids or missing or errored:
        code = 2
    elif failed:
        code = 1
    text = json.dumps(payload, ensure_ascii=False, indent=1, default=str)
    if args.out:
        io.open(args.out, 'w', encoding='utf-8', newline='\n').write(text)
    if args.json:
        print(text)
    else:
        for row in results:
            bad = [s for s in row['subs'] if not s['ok']]
            note = ''
            if bad:
                note = '%s：%s' % (bad[0]['sub'], bad[0]['actual'])
            print('%-4s %-4s %-5s %s' % (row['case_id'], row['package'], row['state'], note))
        print('计划 %d / 执行 %d / 通过 %d / 失败 %s / 异常 %s / 缺项 %s'
              % (planned, len(results), passed, failed, errored, missing))
    return code


if __name__ == '__main__':
    sys.exit(main())
