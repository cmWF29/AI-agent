# -*- coding: utf-8 -*-
"""规格符合性（对称双向差集）：代码行为面 ↔ 需求声明，两个方向都要能红。

为什么现有闸抓不住：`gate_demand_qa` 是有向的（yaml→答案），所以"yaml 声明了没实现的
东西"（幽灵需求）与"实现新增了 yaml 不认的行为"（漏声明）在结构上都不可能被它发现。

本闸做两件事：
  1. 代码侧穷举行为面（不是 grep 文案，是注册表/契约/字面量枚举）：
     route  = 每个模块 `data/api.yaml` 的 `routes` 键（注册表装载的就是这份契约）
     event  = 源码里 `.point("<名>")` 的实参（hooks 注册表）
     errcode= 源码里 `code="<码>"` 的实参（ApiError 抛出的错误码）
     idem   = 源码里 `idem=`/`idempotency=` 关键字实参
     field  = `data/api.yaml` 每条路由 in/out 下的字段名
     facade = 每个模块 `__init__.py` 的公开符号
  2. 双向 diff：
     undeclared_behavior = 行为面存在、没有任何需求声明它（平台路由按 platform-routes.yaml 豁免）
     ghost_demand        = 需求声明了、行为面里没有（幽灵需求）
  3. 锚点结构化：答案可以用 `claim: {kind: route|event|field|errcode|idem|state, ref: "..."}`；
     ref 必须能在行为面里解析到实体，解析不到即红。没有 claim 的答案计入 unstructured
     （棘轮基线记录存量，--strict 要求 0）。

可枚举性（本闸的诚实边界，输出里逐项打印）：
  route / event / errcode / idem / field(契约层) / facade 可枚举；
  落库 schema 的物理字段没有中央声明（散在各模块写盘代码里），所以 field 只到"契约字段"层，
  物理表结构这一层本闸不冒充能枚举，报告里标 unenumerable。

用法：
  python scripts/gate_spec_conformance.py [--root DIR] [--dem-dir DIR] [--strict]
  python scripts/gate_spec_conformance.py --write-baseline
  python scripts/gate_spec_conformance.py --selftest      # 反例：两个方向都必须红
退出码：棘轮未新增或严格检查无缺口 0；违反规则 1；输入无效 2；等量替换待裁决 3。
JSON 的 conformance 与 drift 独立于退出码，仅描述可枚举差异，不替岗位裁决。
"""
from __future__ import annotations

import argparse
import ast
import glob
import hashlib
from pathlib import Path
import io
import json
import os
import shutil
import sys
import tempfile

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEM = os.path.join(ROOT, 'ai_new', 'modules', 'agent_common', 'demand_engine', 'data', 'demands')
MOD = os.path.join(ROOT, 'ai_new', 'modules')
BASE = os.path.join(ROOT, 'scripts', 'spec-conformance-baseline.yaml')
PLATFORM = os.path.join(ROOT, 'ai_new', 'modules', 'agent_common', 'api', 'data', 'platform-routes.yaml')
CLAIM_KINDS = ('route', 'event', 'field', 'errcode', 'idem', 'state')


def _iter_py(root):
    for path in glob.glob(os.path.join(root, 'ai_new', 'modules', '**', '*.py'), recursive=True):
        if '__pycache__' in path or os.sep + 'data' + os.sep in path:
            continue
        yield path


def _rel(root, path):
    return os.path.relpath(path, root).replace('\\', '/')


def enumerate_routes(root):
    routes, fields = set(), set()
    for path in glob.glob(os.path.join(root, 'ai_new', 'modules', '**', 'data', 'api.yaml'),
                          recursive=True):
        try:
            doc = yaml.safe_load(io.open(path, encoding='utf-8').read()) or {}
        except Exception:
            continue
        for name, spec in (doc.get('routes') or {}).items():
            routes.add(str(name))
            spec = spec if isinstance(spec, dict) else {}
            for side in ('in', 'out'):
                for fname in (spec.get(side) or {}):
                    fields.add('%s.%s' % (name, fname))
    return routes, fields


def enumerate_ast(root):
    events, errcodes, idems, facades = set(), set(), set(), set()
    for path in _iter_py(root):
        try:
            tree = ast.parse(io.open(path, encoding='utf-8', errors='ignore').read())
        except SyntaxError:
            continue
        rel = _rel(root, path)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                fn = node.func
                attr = getattr(fn, 'attr', None) or getattr(fn, 'id', None)
                if attr == 'point' and node.args and isinstance(node.args[0], ast.Constant) \
                        and isinstance(node.args[0].value, str):
                    events.add(node.args[0].value)
                for kw in node.keywords or []:
                    if kw.arg == 'code' and isinstance(kw.value, ast.Constant) \
                            and isinstance(kw.value.value, str):
                        errcodes.add(kw.value.value)
                    if kw.arg in ('idem', 'idempotency') and isinstance(kw.value, ast.Constant) \
                            and isinstance(kw.value.value, str):
                        idems.add(kw.value.value)
            if isinstance(node, ast.FunctionDef) and rel.endswith('/__init__.py') \
                    and not node.name.startswith('_'):
                mod = rel.split('/')[-2]
                facades.add('%s.%s' % (mod, node.name))
    return events, errcodes, idems, facades


def platform_routes(path=PLATFORM):
    if not os.path.isfile(path):
        return set()
    doc = yaml.safe_load(io.open(path, encoding='utf-8').read()) or {}
    return set((doc.get('routes') or {}).keys())


def flatten_do(rec):
    do = rec.get('do')
    if do is None and isinstance(rec.get('how'), dict):
        do = rec['how'].get('do') or rec['how'].get('steps')
    return do or []


def walk_routes(do, out):
    for st in do:
        if not isinstance(st, dict):
            continue
        for k in ('call', 'send'):
            if k in st:
                out.append(str(st[k]))
        if isinstance(st.get('do'), list):
            walk_routes(st['do'], out)
        app = st.get('append')
        if isinstance(app, dict) and isinstance(app.get('do'), list):
            walk_routes(app['do'], out)


def demand_side(dem_dir):
    """返回 per-demand: {id, routes, claims, unstructured}。"""
    out = {}
    for path in sorted(glob.glob(os.path.join(dem_dir, '*.yaml'))):
        rec = yaml.safe_load(io.open(path, encoding='utf-8').read()) or {}
        if rec.get('enabled', True) is False:
            continue
        did = os.path.basename(path)[:-5]
        rs = []
        walk_routes(flatten_do(rec), rs)
        claims, unstructured = [], 0
        for qid, val in (rec.get('answers') or {}).items():
            if not isinstance(val, dict) or 'na' in val:
                continue
            claim = val.get('claim')
            if isinstance(claim, dict) and claim.get('kind') in CLAIM_KINDS and claim.get('ref'):
                claims.append((qid, str(claim['kind']), str(claim['ref'])))
            else:
                unstructured += 1
        out[did] = {'routes': rs, 'claims': claims, 'unstructured': unstructured}
    return out


def diff(surfaces, demands, exempt_routes):
    ghost_route, ghost_claim, undeclared = [], [], []
    for did, rec in demands.items():
        for r in rec['routes']:
            if r not in surfaces['route']:
                ghost_route.append((did, r))
        for qid, kind, ref in rec['claims']:
            pool = surfaces.get(kind if kind != 'state' else 'facade')
            if kind == 'state':
                continue  # state 由 gate_demand_qa 的 state: 锚点判
            if pool is None or ref not in pool:
                ghost_claim.append((did, qid, kind, ref))
    declared_routes = set()
    declared_events, declared_err, declared_idem, declared_field = set(), set(), set(), set()
    for rec in demands.values():
        declared_routes.update(rec['routes'])
        for _qid, kind, ref in rec['claims']:
            {'event': declared_events, 'errcode': declared_err,
             'idem': declared_idem, 'field': declared_field}.get(kind, set()).add(ref)
    for r in sorted(surfaces['route']):
        if r in declared_routes or r in exempt_routes:
            continue
        undeclared.append(('route', r))
    for kind, pool in (('event', surfaces['event']), ('errcode', surfaces['errcode']),
                       ('idem', surfaces['idem'])):
        declared = {'event': declared_events, 'errcode': declared_err,
                    'idem': declared_idem}[kind]
        for ref in sorted(pool - declared):
            undeclared.append((kind, ref))
    return ghost_route, ghost_claim, undeclared


def _key(row):
    return tuple(str(x) for x in row) if isinstance(row, (list, tuple)) else (str(row),)


def old_new_split(ghost_route, ghost_claim, undeclared, base_doc):
    """把差集拆成"旧债"与"新增"：旧债按身份（不是只按条数）从基线里认。

    只比条数会漏掉"退休一条、同时新增一条"的替换——总数没涨，符合性其实变差。
    拆开后：新增 >0 且总数没涨 → 判待裁决（有人得说清新增那条为什么可以接受），
    不再静默通过。
    """
    items = (base_doc or {}).get('items') or {}

    def as_set(rows):
        return {_key(row) for row in rows or []}

    split = {}
    for name, rows in (('ghost_route', ghost_route), ('ghost_claim', ghost_claim),
                       ('undeclared', undeclared)):
        now = as_set(rows)
        old = as_set(items.get(name) or [])
        split[name] = {'old': sorted(now & old), 'new': sorted(now - old),
                       'retired': sorted(old - now),
                       'has_baseline_items': bool(items.get(name))}
    return split


def drift_rows(split, dem_dir):
    """Keep specific mismatches and their observation inputs. Never edit the promise."""
    rows, hashes = [], {}
    for kind, changes in split.items():
        for age in ('old', 'new'):
            for item in changes[age]:
                row = {'kind': kind, 'age': age, 'ref': item[-1]}
                if kind == 'undeclared':
                    row['surface'] = item[0]
                else:
                    did = item[0]
                    if did not in hashes:
                        source = Path(dem_dir, did + '.yaml')
                        hashes[did] = hashlib.sha256(source.read_bytes()).hexdigest()
                    row.update(demand=did, demand_sha256=hashes[did],
                               surface='route' if kind == 'ghost_route' else item[2])
                    if kind == 'ghost_claim':
                        row['qid'] = item[1]
                rows.append(row)
    return rows


def summarize(surfaces, demands, ghost_route, ghost_claim, undeclared):
    return {
        'surfaces': {k: len(v) for k, v in surfaces.items()},
        'demands': len(demands),
        'ghost_route': len(ghost_route),
        'ghost_claim': len(ghost_claim),
        'undeclared': {k: sum(1 for kk, _ in undeclared if kk == k)
                       for k in ('route', 'event', 'errcode', 'idem')},
        'unstructured': sum(r['unstructured'] for r in demands.values()),
    }


def baseline_doc(stats):
    return {'note': '双向差集存量：只许降。ghost_demand / undeclared_behavior / unstructured '
                    '三项都是本次交付的核心证据列；--strict 要求全 0。',
            'stats': stats}


def _selftest():
    """反例两个方向都必须红：幽灵需求（声明了没实现）+ 漏声明（实现了没声明）。"""
    tmp = tempfile.mkdtemp(prefix='hive-spec-selftest-')
    root = os.path.join(tmp, 'repo')
    mod = os.path.join(root, 'ai_new', 'modules', 'agent', 'demo')
    os.makedirs(os.path.join(mod, 'data'))
    os.makedirs(os.path.join(mod, 'private'))
    dem = os.path.join(root, 'demands')
    os.makedirs(dem)
    io.open(os.path.join(mod, 'data', 'api.yaml'), 'w', encoding='utf-8', newline='\n').write(
        yaml.safe_dump({'module': 'demo',
                        'routes': {'demo.real': {'in': {'pm': {'type': 'any'}}, 'out': {}},
                                   'demo.orphan': {'in': {}, 'out': {}}}}, allow_unicode=True))
    io.open(os.path.join(mod, '__init__.py'), 'w', encoding='utf-8', newline='\n').write(
        'def setup(ctx):\n    pass\n')
    io.open(os.path.join(mod, 'private', '_p.py'), 'w', encoding='utf-8', newline='\n').write(
        'def wire(ctx, name, code=None, idem=None):\n    ctx.hooks.point("demo.happened")\n'
        '    raise ctx.ApiError("x", code="demo_bad")\n')
    io.open(os.path.join(dem, 'ok.yaml'), 'w', encoding='utf-8', newline='\n').write(
        yaml.safe_dump({'id': 'ok', 'do': [{'call': 'demo.real'}],
                        'answers': {'Q.a': {'value': 'v', 'verified_by': 'test:t.py::f',
                                            'claim': {'kind': 'route', 'ref': 'demo.real'},
                                            'na': None}}}, allow_unicode=True))
    io.open(os.path.join(dem, 'ghost.yaml'), 'w', encoding='utf-8', newline='\n').write(
        yaml.safe_dump({'id': 'ghost', 'do': [{'call': 'demo.imaginary'}],
                        'answers': {}}, allow_unicode=True))
    global DEM, MOD
    old = (DEM, MOD)
    DEM, MOD = dem, os.path.join(root, 'ai_new', 'modules')
    surfaces = {'route': set(), 'field': set(), 'event': set(), 'errcode': set(),
                'idem': set(), 'facade': set()}
    routes, fields = enumerate_routes(root)
    events, errcodes, idems, facades = enumerate_ast(root)
    surfaces.update({'route': routes, 'field': fields, 'event': events,
                     'errcode': errcodes, 'idem': idems, 'facade': facades})
    demands = demand_side(dem)
    gr, gc, und = diff(surfaces, demands, set())
    ok = True
    if not any(r == 'demo.imaginary' for _, r in gr):
        ok = False
        print('selftest-ghost FAIL：幽灵需求没被判红 %s' % gr)
    else:
        print('selftest-ghost PASS：声明了没实现 → ghost_demand 判红')
    if not any(k == 'route' and ref == 'demo.orphan' for k, ref in und):
        ok = False
        print('selftest-undeclared FAIL：漏声明没被判红 %s' % und)
    else:
        print('selftest-undeclared PASS：实现了没声明 → undeclared_behavior 判红')
    if any(ref == 'demo.real' for k, ref in und):
        ok = False
        print('selftest-good FAIL：已声明的路由被误判为漏声明')
    else:
        print('selftest-good PASS：已声明路由不误报')
    DEM, MOD = old
    shutil.rmtree(tmp, ignore_errors=True)
    print('selftest %s' % ('PASS' if ok else 'FAIL'))
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default=ROOT)
    ap.add_argument('--dem-dir', default=None)
    ap.add_argument('--strict', action='store_true')
    ap.add_argument('--write-baseline', action='store_true')
    ap.add_argument('--json', default=None)
    ap.add_argument('--selftest', action='store_true')
    args = ap.parse_args(argv)
    if args.selftest:
        return _selftest()
    root = os.path.abspath(args.root)
    baseline = os.path.join(root, os.path.relpath(BASE, ROOT))
    platform = os.path.join(root, os.path.relpath(PLATFORM, ROOT))
    if not os.path.isdir(os.path.join(root, 'ai_new', 'modules')):
        print('ERROR 缺少模块树：%s' % root)
        return 2
    if not (args.strict or args.write_baseline or os.path.isfile(baseline)):
        print('ERROR 缺少指定根目录的棘轮基线：%s' % baseline)
        return 2
    dem = args.dem_dir or os.path.join(root, 'ai_new', 'modules', 'agent_common',
                                       'demand_engine', 'data', 'demands')
    if not os.path.isdir(dem):
        print('ERROR 需求目录不存在：%s' % dem)
        return 2
    routes, fields = enumerate_routes(root)
    events, errcodes, idems, facades = enumerate_ast(root)
    surfaces = {'route': routes, 'field': fields, 'event': events,
                'errcode': errcodes, 'idem': idems, 'facade': facades}
    demands = demand_side(dem)
    exempt = platform_routes(platform)
    gr, gc, und = diff(surfaces, demands, exempt)
    stats = summarize(surfaces, demands, gr, gc, und)
    print('行为面（可枚举）：route=%d event=%d errcode=%d idem=%d field(契约层)=%d facade=%d'
          % (stats['surfaces']['route'], stats['surfaces']['event'],
             stats['surfaces']['errcode'], stats['surfaces']['idem'],
             stats['surfaces']['field'], stats['surfaces']['facade']))
    print('不可枚举（如实声明）：落库物理 schema 字段（散在各模块写盘代码，无中央声明）')
    print('需求侧：demands=%d do 路由=%d 结构化 claim=%d 未结构化答案=%d'
          % (stats['demands'], len(set(r for d in demands.values() for r in d['routes'])),
             sum(len(d['claims']) for d in demands.values()), stats['unstructured']))
    print('双向差集：ghost_demand=%d ghost_claim=%d undeclared_behavior=%d（route %d / event %d'
          ' / errcode %d / idem %d）'
          % (stats['ghost_route'], stats['ghost_claim'], len(und),
             stats['undeclared']['route'], stats['undeclared']['event'],
             stats['undeclared']['errcode'], stats['undeclared']['idem']))
    if args.write_baseline:
        data = baseline_doc(stats)
        data['items'] = {'ghost_route': gr, 'ghost_claim': gc, 'undeclared': und}
        io.open(baseline, 'w', encoding='utf-8', newline='\n').write(
            yaml.safe_dump(data, allow_unicode=True, sort_keys=False, width=1000))
        print('wrote %s' % baseline)
        return 0
    problems = []
    pending = []
    base_doc = {}
    if os.path.isfile(baseline):
        base_doc = yaml.safe_load(Path(baseline).read_text(encoding='utf-8')) or {}
    split = old_new_split(gr, gc, und, base_doc)
    if args.strict:
        if gr:
            problems.append('ghost_demand %d 条（yaml 声明了、代码没实现）' % len(gr))
        if gc:
            problems.append('ghost_claim %d 条（claim.ref 在行为面里解析不到）' % len(gc))
        if und:
            problems.append('undeclared_behavior %d 条（代码有、需求没声明）' % len(und))
        if stats['unstructured']:
            problems.append('未结构化答案 %d 条（缺 claim:{kind,ref}）' % stats['unstructured'])
    else:
        base = base_doc.get('stats')
        if not isinstance(base, dict):
            print('ERROR 棘轮基线缺少 stats：%s' % baseline)
            return 2
        # Without item identities, an equal-count substitution cannot be verified.
        items = base_doc.get('items') or {}
        for key in ('ghost_route', 'ghost_claim', 'undeclared'):
            expected = (sum((base.get(key) or {}).values()) if key == 'undeclared'
                        else int(base.get(key) or 0))
            if len(items.get(key) or []) != expected:
                print('ERROR 基线身份不完整：%s' % key)
                return 2
        for key in ('ghost_route', 'ghost_claim', 'unstructured'):
            if stats[key] > int(base.get(key) or 0):
                problems.append('%s 从 %s 涨到 %d（棘轮只许降）' % (key, base.get(key), stats[key]))
        for kind, n in stats['undeclared'].items():
            old = int((base.get('undeclared') or {}).get(kind) or 0)
            if n > old:
                problems.append('undeclared.%s 从 %s 涨到 %d（棘轮只许降）' % (kind, old, n))
    base_stats = (base_doc or {}).get('stats') or {}
    for name, row in split.items():
        if not row['has_baseline_items'] or not row['new']:
            continue
        if name == 'undeclared':
            rose = False
            for kind, n in stats['undeclared'].items():
                if n > int((base_stats.get('undeclared') or {}).get(kind) or 0):
                    rose = True
            new_items = list(row['new'])
        else:
            rose = stats[name] > int(base_stats.get(name) or 0)
            new_items = list(row['new'])
        if rose:
            continue  # 已由棘轮判红，这里只负责把新旧分列说清
        pending.append('替换疑点 %s：新增 %d 条（旧债 %d 条已退休），总数未涨但身份变了：%s'
                       % (name, len(row['new']), len(row['retired']),
                          '；'.join(' '.join(x) for x in new_items[:3])))
    for name, row in split.items():
        if row['has_baseline_items']:
            print('新旧分列 %-12s 旧债 %d / 新增 %d / 已退休 %d'
                  % (name, len(row['old']), len(row['new']), len(row['retired'])))
    for did, r in gr[:8]:
        print('GHOST  %-28s %s（代码里没有这条路由）' % (did, r))
    for did, qid, kind, ref in gc[:8]:
        print('GHOST-CLAIM %-22s %s %s:%s 解析不到' % (did, qid, kind, ref))
    for kind, ref in und[:10]:
        print('UNDECL %-8s %s（没有需求声明它）' % (kind, ref))
    for p in problems:
        print('RED %s' % p)
    for p in pending:
        print('PENDING %s' % p)
    exit_code = 1 if problems else (3 if pending else 0)
    drift = drift_rows(split, dem)
    conformance = 'drift' if drift else ('incomplete' if stats['unstructured'] else 'no-enumerated-drift')
    print('GATE %s 模式=%s 可枚举差异=%d 未结构化=%d' % (
        {0: 'PASS', 1: 'FAIL', 3: 'PENDING'}[exit_code],
        'strict' if args.strict else 'ratchet', len(drift), stats['unstructured']))
    if args.json:
        io.open(args.json, 'w', encoding='utf-8', newline='\n').write(json.dumps(
            {'stats': stats, 'split': split, 'problems': problems, 'pending': pending,
             'drift': drift, 'conformance': conformance,
             'mode': 'strict' if args.strict else 'ratchet',
             'exit': exit_code}, ensure_ascii=False, indent=1))
    return exit_code


if __name__ == '__main__':
    sys.exit(main())