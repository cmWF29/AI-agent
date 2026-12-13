# -*- coding: utf-8 -*-
"""变更耦合：行为面变更与需求 yaml 变更必须在同一次改动里；yaml 不许只改断言不改 what。

两条规则（对应"改 yaml 不红 / 改实现不红"两个漏洞）：
  R1 行为面变更（新增/删除 路由键、错误码、事件点、幂等键）但没有任何需求 yaml 变更
     → `undeclared_change`：实现偷偷长出了新行为，声明面没跟上。
  R2 需求 yaml 变更，但只动了 answers/expect/gaps（断言区），what/how 一字未动，
     且没有任何实现变更 → `assertion_only_edit`：这是"只改判据让它变绿"的形态。

行为面比对用 AST/契约枚举（与 gate_spec_conformance 同一口径），不做字符串 grep：
  - `data/api.yaml` 的 routes 键：HEAD 版 vs 工作树版
  - .py 里 `code="…"` / `.point("…")` / `idem="…"` 的字面量：HEAD 版 vs 工作树版

用法：
  python scripts/gate_change_coupling.py [--root DIR] [--selftest]
退出码：无红 0；有红 1；不是 git 仓库 2。
"""
from __future__ import annotations

import argparse
import ast
import io
import os
import shutil
import subprocess
import sys
import tempfile

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEM_PREFIX = 'ai_new/modules/agent_common/demand_engine/data/demands/'
ASSERT_KEYS = {'answers', 'expect', 'gaps'}


def _git(root, *args):
    p = subprocess.run(['git', *args], cwd=root, capture_output=True, text=True, timeout=60)
    return p.returncode, p.stdout, p.stderr


def changed_paths(root):
    rc, out, _ = _git(root, 'status', '--porcelain', '-uall')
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


def head_text(root, rel):
    rc, out, _ = _git(root, 'show', 'HEAD:%s' % rel)
    return out if rc == 0 else None


def _py_surface(text):
    out = set()
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return out
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            attr = getattr(node.func, 'attr', None) or getattr(node.func, 'id', None)
            if attr == 'point' and node.args and isinstance(node.args[0], ast.Constant) \
                    and isinstance(node.args[0].value, str):
                out.add('event:' + node.args[0].value)
            for kw in node.keywords or []:
                if kw.arg in ('code', 'idem', 'idempotency') and isinstance(kw.value, ast.Constant) \
                        and isinstance(kw.value.value, str):
                    out.add('%s:%s' % (kw.arg, kw.value.value))
    return out


def _api_surface(text):
    out = set()
    try:
        doc = yaml.safe_load(text) or {}
    except Exception:
        return out
    for name in (doc.get('routes') or {}):
        out.add('route:' + str(name))
    return out


def surface_delta(root, path, head=None):
    """返回 (added, removed) 两个集合；path 是仓库相对路径。"""
    wt = None
    if os.path.isfile(os.path.join(root, path)):
        wt = io.open(os.path.join(root, path), encoding='utf-8', errors='ignore').read()
    head = head_text(root, path) if head is None else head
    if path.endswith('.py'):
        now, old = _py_surface(wt or ''), _py_surface(head or '')
    elif path.endswith('api.yaml'):
        now, old = _api_surface(wt or ''), _api_surface(head or '')
    else:
        return set(), set()
    return now - old, old - now


def yaml_changed_keys(root, rel):
    """改了哪些顶层键（what/how 与 answers 分开看）。"""
    wt = io.open(os.path.join(root, rel), encoding='utf-8', errors='ignore').read()
    head = head_text(root, rel) or ''
    try:
        now = yaml.safe_load(wt) or {}
        old = yaml.safe_load(head) or {}
    except Exception:
        return set(ASSERT_KEYS), True
    keys = set(now) | set(old)
    return {k for k in keys if now.get(k) != old.get(k)}, False


def evaluate(root):
    paths = changed_paths(root)
    if paths is None:
        return None, ['不是 git 仓库：%s' % root]
    demand_paths = [p for p in paths if p.startswith(DEM_PREFIX) and p.endswith('.yaml')]
    impl_paths = [p for p in paths
                  if p.startswith('ai_new/modules/') and not p.startswith(
                      'ai_new/modules/agent_test/') and not p.startswith(DEM_PREFIX)
                  and (p.endswith('.py') or p.endswith('api.yaml') or p.endswith('.yaml'))]
    added, removed = set(), set()
    for p in paths:
        if p.startswith('ai_new/modules/agent_common/api/'):
            continue  # 平台执行面（注册表自己的准入/鉴权错误码）不属于业务行为面
        if p.endswith('.py') or p.endswith('api.yaml'):
            a, r = surface_delta(root, p)
            added |= {(p, x) for x in a}
            removed |= {(p, x) for x in r}
    problems = []
    if (added or removed) and not demand_paths:
        sample = sorted(added)[:3] + sorted(removed)[:3]
        problems.append('R1 行为面变更但需求 yaml 没跟上（%s）' % sample)
    impl_changed = bool(impl_paths)
    for p in demand_paths:
        keys, parse_fail = yaml_changed_keys(root, p)
        if parse_fail:
            problems.append('R2 %s 解析失败，无法判定改动范围' % p)
            continue
        if keys and keys <= ASSERT_KEYS and not impl_changed:
            problems.append('R2 %s 只改了断言区（%s），what/how 没动、实现也没动'
                            % (os.path.basename(p), ','.join(sorted(keys))))
    return {'changed': len(paths), 'demand_changed': len(demand_paths),
            'impl_changed': len(impl_paths),
            'surface_added': len(added), 'surface_removed': len(removed)}, problems


def _selftest():
    """三条反例：行为面单改（R1）、只改断言（R2）、正常成对改动（应绿）。"""
    tmp = tempfile.mkdtemp(prefix='hive-couple-selftest-')
    root = os.path.join(tmp, 'repo')
    os.makedirs(os.path.join(root, 'ai_new', 'modules', 'agent', 'demo', 'private'))
    dem = os.path.join(root, DEM_PREFIX)
    os.makedirs(dem)
    _git(root, 'init')
    _git(root, 'config', 'user.email', 'selftest@example.com')
    _git(root, 'config', 'user.name', 'selftest')
    _git(root, 'config', 'core.autocrlf', 'false')
    _git(root, 'config', 'core.safecrlf', 'false')
    impl = os.path.join(root, 'ai_new', 'modules', 'agent', 'demo', 'private', '_p.py')
    io.open(impl, 'w', encoding='utf-8', newline='\n').write(
        'def wire(ctx):\n    raise ctx.ApiError("x", code="demo_old")\n')
    io.open(os.path.join(dem, 'demo.yaml'), 'w', encoding='utf-8', newline='\n').write(
        yaml.safe_dump({'id': 'demo', 'what': {'claim': 'c'},
                        'answers': {'Q.a': {'value': 'v', 'verified_by': 'test:t.py::f'}}},
                       allow_unicode=True))
    _git(root, 'add', '-A')
    _git(root, 'commit', '-m', 'base')
    ok = True

    # R1：只改实现错误码
    io.open(impl, 'a', encoding='utf-8').write('def other(ctx):\n    raise ctx.ApiError("y", code="demo_new")\n')
    _, probs = evaluate(root)
    if not any('R1' in p for p in probs):
        ok = False
        print('selftest-R1 FAIL：行为面单改没被判红 %s' % probs)
    else:
        print('selftest-R1 PASS：行为面变更无 yaml 变更 → red')
    _git(root, 'checkout', '--', '.')

    # R2：只改 answers
    io.open(os.path.join(dem, 'demo.yaml'), 'w', encoding='utf-8', newline='\n').write(
        yaml.safe_dump({'id': 'demo', 'what': {'claim': 'c'},
                        'answers': {'Q.a': {'value': 'v2', 'verified_by': 'test:t.py::f'}}},
                       allow_unicode=True))
    _, probs = evaluate(root)
    if not any('R2' in p for p in probs):
        ok = False
        print('selftest-R2 FAIL：只改断言没被判红 %s' % probs)
    else:
        print('selftest-R2 PASS：只改 answers、what/实现未动 → red')
    _git(root, 'checkout', '--', '.')

    # 正常：实现与 yaml 成对改
    io.open(impl, 'a', encoding='utf-8').write('def other(ctx):\n    raise ctx.ApiError("y", code="demo_new")\n')
    io.open(os.path.join(dem, 'demo.yaml'), 'w', encoding='utf-8', newline='\n').write(
        yaml.safe_dump({'id': 'demo', 'what': {'claim': 'c2'},
                        'answers': {'Q.a': {'value': 'v2', 'verified_by': 'test:t.py::f'}}},
                       allow_unicode=True))
    _, probs = evaluate(root)
    if probs:
        ok = False
        print('selftest-good FAIL：成对改动被判红 %s' % probs)
    else:
        print('selftest-good PASS：行为面与 yaml 成对改动 → 绿')
    shutil.rmtree(tmp, ignore_errors=True)
    print('selftest %s' % ('PASS' if ok else 'FAIL'))
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default=ROOT)
    ap.add_argument('--selftest', action='store_true')
    args = ap.parse_args(argv)
    if args.selftest:
        return _selftest()
    stats, problems = evaluate(args.root)
    if stats is None:
        for p in problems:
            print('ERROR %s' % p)
        return 2
    print('变更面：paths=%d 需求 yaml=%d 实现=%d 行为面新增=%d 删除=%d'
          % (stats['changed'], stats['demand_changed'], stats['impl_changed'],
             stats['surface_added'], stats['surface_removed']))
    for p in problems:
        print('RED %s' % p)
    print('GATE %s' % ('FAIL' if problems else 'PASS'))
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())