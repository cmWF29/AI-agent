# -*- coding: utf-8 -*-
"""变更耦合：行为面变更与需求 yaml 变更必须在同一次改动里；yaml 不许只改断言不改 what。

两条规则（对应"改 yaml 不红 / 改实现不红"两个漏洞）：
  R1 行为面变更（新增/删除 路由键、错误码、事件点、幂等键）但没有任何**相关**需求 yaml 变更
     → `undeclared_change`：实现偷偷长出了新行为，声明面没跟上。
  R2 需求 yaml 变更，但只动了 answers/expect/gaps（断言区），what/how 一字未动，
     且没有任何实现变更 → `assertion_only_edit`：这是"只改判据让它变绿"的形态。
  R3 派生文件旁放一个无关文件当"配套证据"：无关变更不得抵消（H03）。

判定坐标（W1 修复的核心）：不再问"工作树此刻与 HEAD 差什么"——干净签出里恒为空。
问的是 --base/--head 指定的两棵树，或（显式 --worktree / 默认 auto）工作树的
暂存+未暂存+未跟踪并集。范围取不到就判无效（退出 2），不判通过。

行为面比对用 AST/契约枚举（与 gate_spec_conformance 同一口径），不做字符串 grep：
  - `data/api.yaml` 的 routes 键：旧树 vs 新树
  - .py 里 `code="…"` / `.point("…")` / `idem="…"` 的字面量：旧树 vs 新树

用法：
  python scripts/gate_change_coupling.py                       # auto：脏树看工作树，干净看最后提交
  python scripts/gate_change_coupling.py --base B --head H     # CI：只看这两个提交
  python scripts/gate_change_coupling.py --worktree            # 只看工作树
  python scripts/gate_change_coupling.py --json                # 机读（stdout 只有 JSON）
  python scripts/gate_change_coupling.py --selftest
退出码：0 通过；1 违反；2 检查无效；3 待岗位裁决。
"""
from __future__ import annotations

import argparse
import ast
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile

import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import gitdiff  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEM_PREFIX = 'ai_new/modules/agent_common/demand_engine/data/demands/'
ASSERT_KEYS = {'answers', 'expect', 'gaps'}
SKIP_IMPL_PREFIXES = ('ai_new/modules/agent_test/', DEM_PREFIX,
                      'ai_new/modules/agent_common/api/')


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


def surface_of(path, text):
    if text is None:
        return set()
    if path.endswith('.py'):
        return _py_surface(text)
    if path.endswith('api.yaml'):
        return _api_surface(text)
    return set()


def surface_delta(root, change, base_rev, head_rev):
    """返回 (added, removed)：旧树 → 新树的行为面差集。重命名按两端内容比。"""
    old_path = change.old_path or change.path
    new_path = change.path
    old_text = gitdiff.text(root, base_rev, old_path) if change.status != 'A' else None
    new_text = gitdiff.text(root, head_rev, new_path) if change.status != 'D' else None
    old = surface_of(old_path, old_text)
    new = surface_of(new_path, new_text)
    return new - old, old - new


def yaml_changed_keys(root, rel, base_rev, head_rev):
    """改了哪些顶层键（what/how 与 answers 分开看）。解析失败 → (ASSERT_KEYS, True)。"""
    now_text = gitdiff.text(root, head_rev, rel)
    old_text = gitdiff.text(root, base_rev, rel) if base_rev else ''
    if now_text is None and old_text is None:
        return set(), False
    try:
        now = yaml.safe_load(now_text or '') or {}
        old = yaml.safe_load(old_text or '') or {}
    except Exception:
        return set(ASSERT_KEYS), True
    if not isinstance(now, dict) or not isinstance(old, dict):
        return set(ASSERT_KEYS), True
    keys = set(now) | set(old)
    return {k for k in keys if now.get(k) != old.get(k)}, False


def module_of_impl(path):
    """实现文件 → 模块名；不属于业务模块树返回 None。"""
    parts = path.split('/')
    if len(parts) > 3 and parts[0] == 'ai_new' and parts[1] == 'modules':
        return parts[3]
    return None


def demand_routes(root, rel, head_rev):
    """返回声明中可定位的完整 call / send，缺失或停用的文件没有生效路由。"""
    raw = gitdiff.text(root, head_rev, rel)
    if raw is None:
        return set()
    try:
        rec = yaml.safe_load(raw) or {}
    except Exception:
        return None
    routes = set()

    def walk(node):
        if isinstance(node, dict):
            for key in ('call', 'send'):
                val = node.get(key)
                if isinstance(val, str) and val.strip():
                    routes.add(val.strip())
            for val in node.values():
                walk(val)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    if not isinstance(rec, dict):
        return None
    if rec.get('enabled') is False:
        return set()
    walk(rec.get('do'))
    if isinstance(rec.get('how'), dict):
        walk(rec['how'].get('do'))
    return routes or None


def demand_modules(root, rel, head_rev):
    return {name.split('.')[0] for name in demand_routes(root, rel, head_rev) or ()} or None


def evaluate_scope(root, scope):
    """对已解析的范围判 R1/R2。返回 (stats, violations, pending)。"""
    # 迁出按删除、迁入按新增核对，避免只看目标路径导致越界移动漏判。
    changes = list(gitdiff.endpoints(scope.changes))
    demand_paths = [c.path for c in changes
                    if c.path.startswith(DEM_PREFIX) and c.path.endswith('.yaml')
                    and c.status != 'D']
    impl_changes = [c for c in changes
                    if c.path.startswith('ai_new/modules/')
                    and not c.path.startswith(SKIP_IMPL_PREFIXES)
                    and c.path.endswith(('.py', '.yaml'))]
    impl_modules = {module_of_impl(c.path) for c in impl_changes} - {None}
    added, removed = set(), set()
    for c in impl_changes:
        if not c.path.endswith(('.py', 'api.yaml')):
            continue
        a, r = surface_delta(root, c, scope.base, scope.head)
        added.update((c.path, x) for x in a)
        removed.update((c.path, x) for x in r)
    violations, pending = [], []
    base_rev = scope.base
    head_rev = scope.head
    all_demands = {c.path for c in changes
                   if c.path.startswith(DEM_PREFIX) and c.path.endswith('.yaml')}
    current = {p: demand_routes(root, p, head_rev) for p in all_demands}
    previous = {p: demand_routes(root, p, base_rev) for p in all_demands} if any(
        surface.startswith('route:') for _, surface in added | removed) else {}
    declarations = {p: {name.split('.')[0] for name in current[p] or ()} for p in demand_paths}
    unknown = sorted(p for p in demand_paths if current[p] is None)
    links = []
    for direction, objects in [('added', added), ('removed', removed)]:
        for path, surface in sorted(objects):
            module = module_of_impl(path)
            unresolved = unknown
            if surface.startswith('route:'):
                route = surface.partition(':')[2]
                source, dest = (previous, current) if direction == 'added' else (current, previous)
                matches = sorted(p for p in all_demands if route in (dest[p] or ())
                                 and route not in (source[p] or ()))
                unresolved = sorted(p for p in all_demands if dest[p] is None)
            else:
                matches = sorted(p for p, mods in declarations.items() if module in mods)
            obj = {'path': path, 'surface': surface, 'direction': direction,
                   'module': module, 'matched_demands': matches}
            links.append(obj)
            if matches:
                continue
            if unresolved or not module:
                pending.append({'rule': 'R1-relation-unknown',
                                'reason': '缺少可解析模块或路由，需移交核对',
                                'objects': [obj], 'unknown_demands': unresolved})
            else:
                violations.append({'rule': 'R1',
                                   'reason': '行为面变更缺少配套需求变更，路由须精确匹配 call 或 send',
                                   'objects': [obj], 'unrelated_demands': demand_paths})

    for rel in demand_paths:
        keys, parse_fail = yaml_changed_keys(root, rel, base_rev, head_rev)
        if parse_fail:
            violations.append({'rule': 'R2', 'reason': '%s 解析失败，无法判定改动范围' % rel,
                               'objects': [{'path': rel}]})
            continue
        if keys and keys <= ASSERT_KEYS and not (impl_modules & (declarations[rel] or set())):
            violations.append({
                'rule': 'R2',
                'reason': '%s 只改了断言区（%s），what/how 没动、实现也没动'
                          % (os.path.basename(rel), ','.join(sorted(keys))),
                'objects': [{'path': rel, 'keys': sorted(keys)}]})
    stats = {'changed': len(scope.paths), 'demand_changed': len(demand_paths),
             'impl_changed': len(impl_changes), 'links': links,
             'surface_added': len(added), 'surface_removed': len(removed)}
    return stats, violations, pending


def evaluate(root, base=None, head_rev=None, worktree=False):
    """兼容旧签名：evaluate(root) = auto。范围无效时抛 gitdiff.ScopeError。"""
    scope = gitdiff.resolve(root, base, head_rev, worktree)
    stats, violations, pending = evaluate_scope(root, scope)
    problems = ['%s %s' % (v['rule'], v['reason']) for v in violations]
    problems += ['%s %s' % (p['rule'], p['reason']) for p in pending]
    return stats, problems


def _selftest():
    tmp = tempfile.mkdtemp(prefix='hive-couple-selftest-')
    root = os.path.join(tmp, 'repo')
    os.makedirs(os.path.join(root, 'ai_new', 'modules', 'agent', 'demo', 'private'))
    dem = os.path.join(root, DEM_PREFIX)
    os.makedirs(dem)
    gitdiff._git(root, 'init', '-q')
    for key, val in (('user.email', 'selftest@example.com'), ('user.name', 'selftest'),
                     ('core.autocrlf', 'false'), ('core.safecrlf', 'false')):
        gitdiff._git(root, 'config', key, val)
    impl = os.path.join(root, 'ai_new', 'modules', 'agent', 'demo', 'private', '_p.py')
    io.open(impl, 'w', encoding='utf-8', newline='\n').write(
        'def wire(ctx):\n    raise ctx.ApiError("x", code="demo_old")\n')
    io.open(os.path.join(dem, 'demo.yaml'), 'w', encoding='utf-8', newline='\n').write(
        yaml.safe_dump({'id': 'demo', 'do': [{'call': 'demo.wire'}], 'what': {'claim': 'c'},
                        'answers': {'Q.a': {'value': 'v', 'verified_by': 'test:t.py::f'}}},
                       allow_unicode=True))
    gitdiff._git(root, 'add', '-A')
    gitdiff._git(root, 'commit', '-qm', 'base')
    base = gitdiff.head(root)
    ok = True

    def run(*extra):
        return subprocess.run([sys.executable, '-B',
                               os.path.join(ROOT, 'scripts', 'gate_change_coupling.py'),
                               '--root', root, '--json', *extra],
                              capture_output=True, text=True,
                              env={**os.environ, 'PYTHONUTF8': '1'})

    # R1：只改实现错误码（提交后干净签出，仍必须红）
    io.open(impl, 'a', encoding='utf-8').write(
        'def other(ctx):\n    raise ctx.ApiError("y", code="demo_new")\n')
    gitdiff._git(root, 'add', '-A')
    gitdiff._git(root, 'commit', '-qm', 'impl-only')
    p = run()
    if p.returncode != 1 or 'R1' not in p.stdout:
        ok = False
        print('selftest-R1 FAIL：干净签出里提交范围没被判红 rc=%d %s'
              % (p.returncode, p.stdout[:200]))
    else:
        print('selftest-R1 PASS：干净签出 + 提交范围 → R1 判红')

    # 无关 yaml 不能抵消：同一批里改了实现，又加了一条别的模块的需求 yaml
    io.open(impl, 'a', encoding='utf-8').write(
        'def another(ctx):\n    raise ctx.ApiError("z", code="demo_third")\n')
    io.open(os.path.join(dem, 'other.yaml'), 'w', encoding='utf-8', newline='\n').write(
        yaml.safe_dump({'id': 'other', 'do': [{'call': 'timer.tick'}], 'what': {'claim': 'c'}},
                       allow_unicode=True))
    gitdiff._git(root, 'add', '-A')
    gitdiff._git(root, 'commit', '-qm', 'impl + unrelated yaml')
    p = run()
    if p.returncode != 1 or 'R1' not in p.stdout:
        ok = False
        print('selftest-unrelated FAIL：无关 yaml 抵消了违规 rc=%d %s'
              % (p.returncode, p.stdout[:400]))
    else:
        print('selftest-unrelated PASS：无关需求 yaml 不能抵消 → 仍 R1')

    # 成对改动 + 相关 yaml → 绿
    io.open(impl, 'a', encoding='utf-8').write(
        'def paired(ctx):\n    raise ctx.ApiError("w", code="demo_paired")\n')
    io.open(os.path.join(dem, 'demo.yaml'), 'w', encoding='utf-8', newline='\n').write(
        yaml.safe_dump({'id': 'demo', 'do': [{'call': 'demo.wire'}], 'what': {'claim': 'c2'},
                        'answers': {'Q.a': {'value': 'v', 'verified_by': 'test:t.py::f'}}},
                       allow_unicode=True))
    gitdiff._git(root, 'add', '-A')
    gitdiff._git(root, 'commit', '-qm', 'paired')
    p = run()
    if p.returncode != 0:
        ok = False
        print('selftest-good FAIL：相关 yaml 成对改动仍红 rc=%d %s'
              % (p.returncode, p.stdout[:300]))
    else:
        print('selftest-good PASS：相关 yaml 成对改动 → 绿')

    # 范围取不到 → 无效（2），不是通过
    p = run('--base', 'deadbeef' * 5, '--head', 'HEAD')
    if p.returncode != 2:
        ok = False
        print('selftest-missing FAIL：缺对象没判无效 rc=%d' % p.returncode)
    else:
        print('selftest-missing PASS：缺对象 → 退出 2')

    shutil.rmtree(tmp, ignore_errors=True)
    print('selftest %s' % ('PASS' if ok else 'FAIL'))
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser()
    gitdiff.add_scope_args(ap)
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--selftest', action='store_true')
    args = ap.parse_args(argv)
    if args.selftest:
        return _selftest()
    root = args.root or ROOT
    payload = {'gate': 'change_coupling', 'ok': False, 'exit': 2}
    try:
        scope = gitdiff.scope_from_args(root, args)
    except gitdiff.ScopeError as exc:
        payload.update({'reason_code': exc.code, 'detail': exc.detail})
        if args.json:
            print(json.dumps(payload, ensure_ascii=False, indent=1))
        else:
            print('ERROR %s：%s' % (exc.code, exc.detail))
        return 2
    stats, violations, pending = evaluate_scope(root, scope)
    code = 1 if violations else (3 if pending else 0)
    payload.update({'scope': scope.as_dict(), 'stats': stats, 'violations': violations,
                    'pending': pending, 'ok': code == 0,
                    'reason_code': '' if code == 0 else
                    ('violation' if code == 1 else 'pending-adjudication'), 'exit': code})
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=1))
    else:
        print('范围：%s（%s）' % (scope.kind, scope.note))
        print('变更面：paths=%d 需求 yaml=%d 实现=%d 行为面新增=%d 删除=%d'
              % (stats['changed'], stats['demand_changed'], stats['impl_changed'],
                 stats['surface_added'], stats['surface_removed']))
        for v in violations:
            print('RED %s %s' % (v['rule'], v['reason']))
        for p in pending:
            print('PENDING %s %s' % (p['rule'], p['reason']))
        print('GATE %s' % ('FAIL' if code == 1 else ('PENDING' if code == 3 else 'PASS')))
    return code


if __name__ == '__main__':
    sys.exit(main())
