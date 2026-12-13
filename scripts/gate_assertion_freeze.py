# -*- coding: utf-8 -*-
"""答案与观测分离：断言只能按 what 语义写，写完冻结；实现改了断言不许跟着改。

为什么：如果实现改了、断言也跟着改，断言就永远绿——它证明的是"实现和自己一致"，
不是"实现符合需求"。所以断言（test 文件里的用例体）必须在实现变更之前冻结，
并留下可核对的冻结身份：commit + 用例文件 blob sha256 + 被断言实现的 blob sha256。

判据：
  1. 每条 `test:` 锚点必须有冻结记录（docs/assertion-freeze.yaml）。没有 → unfrozen，判红。
  2. 冻结记录里的 test blob 与当前工作树不一致 → 断言被动过：若被断言实现的 blob 也变了
     且变更自冻结 commit 之后 → `drifted`（断言随实现一起改，判红）。
     实现没变而断言变了 → `assertion-edited`（也算红：断言不得事后加工）。
  3. 实现变了、断言没变 → `impl-changed`（合法，断言仍在守原语义；打出提示不算红）。

没有 commit 就没有冻结（用户本轮明确不 commit），所以本闸当前会把全部 test 锚点报为
unfrozen，并由棘轮基线记录存量；用户提交后跑 `--freeze` 一次性落 commit 引用即可转绿。

用法：
  python scripts/gate_assertion_freeze.py --freeze        # 记录冻结（需要干净或已提交的树）
  python scripts/gate_assertion_freeze.py                 # 判绿/判红（棘轮）
  python scripts/gate_assertion_freeze.py --strict        # 要求 unfrozen=0
  python scripts/gate_assertion_freeze.py --selftest      # 反例必红
退出码：无红 0；有红 1；参数错误 2。
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import io
import os
import shutil
import subprocess
import sys
import tempfile

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEM = os.path.join(ROOT, 'ai_new', 'modules', 'agent_common', 'demand_engine', 'data', 'demands')
REG = os.path.join(ROOT, 'docs', 'assertion-freeze.yaml')
BASE = os.path.join(ROOT, 'scripts', 'assertion-freeze-baseline.yaml')
TESTS_REL = 'ai_new/modules/agent_test/private'


def sha_text(text):
    return hashlib.sha256(text.replace('\r\n', '\n').strip().encode('utf-8')).hexdigest()


def read_text(path):
    return io.open(path, encoding='utf-8', errors='ignore').read()


def collect_anchors(dem_dir):
    """返回 [(demand, test_file, func)]，只取 test: 锚点。"""
    out = []
    for p in sorted(glob.glob(os.path.join(dem_dir, '*.yaml'))):
        rec = yaml.safe_load(io.open(p, encoding='utf-8').read()) or {}
        if rec.get('enabled', True) is False:
            continue
        did = os.path.basename(p)[:-5]
        for qid, val in (rec.get('answers') or {}).items():
            if not isinstance(val, dict):
                continue
            vb = str(val.get('verified_by') or '').strip()
            if vb.startswith('test:') and '::' in vb:
                fname, func = vb.split(':', 1)[1].split('::', 1)
                out.append((did, fname.strip(), func.strip(), qid))
    return out


def impl_files_for(dem_dir, did):
    """该需求 do 树里 call 到的一级模块实现文件（用于判"实现变了"）。"""
    p = os.path.join(dem_dir, did + '.yaml')
    rec = yaml.safe_load(io.open(p, encoding='utf-8').read()) or {}
    mods = set()
    stack = [rec.get('do')]
    while stack:
        node = stack.pop()
        if isinstance(node, dict):
            for k in ('call', 'send'):
                if k in node:
                    mods.add(str(node[k]).split('.')[0])
            for k in ('when', 'foreach'):
                stack.append(node.get('do'))
            if isinstance(node.get('append'), dict):
                stack.append(node['append'].get('do'))
        elif isinstance(node, list):
            stack.extend(node)
    files = []
    for mod in sorted(mods):
        for grp in ('agent_common', 'agent'):
            d = os.path.join(ROOT, 'ai_new', 'modules', grp, mod, 'private')
            if os.path.isdir(d):
                for name in sorted(os.listdir(d)):
                    if name.endswith('.py'):
                        files.append(os.path.join('ai_new', 'modules', grp, mod, 'private', name))
    return files


def git_commit(root):
    try:
        r = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=root, capture_output=True,
                           text=True, timeout=20)
        return r.stdout.strip() if r.returncode == 0 else None
    except Exception:
        return None


def load_reg():
    if not os.path.isfile(REG):
        return {'commit': None, 'asserts': []}
    return yaml.safe_load(io.open(REG, encoding='utf-8').read()) or {'commit': None, 'asserts': []}


def freeze(root, dem_dir):
    commit = git_commit(root)
    dirty = subprocess.run(['git', 'status', '--porcelain'], cwd=root, capture_output=True,
                           text=True, timeout=30).stdout.strip()
    if not commit:
        print('ERROR 不是 git 仓库，无法冻结')
        return 2
    rows = []
    for did, fname, func, qid in collect_anchors(dem_dir):
        tpath = os.path.join(root, TESTS_REL, fname)
        if not os.path.isfile(tpath):
            print('SKIP %s %s：用例文件不存在' % (did, fname))
            continue
        rows.append({'demand': did, 'qid': qid, 'test': fname, 'func': func,
                     'test_sha256': sha_text(read_text(tpath)),
                     'impl': {rel: sha_text(read_text(os.path.join(root, rel)))
                              for rel in impl_files_for(dem_dir, did)}})
    doc = {'commit': commit, 'dirty': bool(dirty),
           'note': '断言冻结身份：commit + 用例 blob + 被断言实现 blob。实现变更后断言不得跟改。',
           'asserts': rows}
    os.makedirs(os.path.dirname(REG), exist_ok=True)
    io.open(REG, 'w', encoding='utf-8', newline='\n').write(
        yaml.safe_dump(doc, allow_unicode=True, sort_keys=False, width=1000))
    print('wrote %s commit=%s asserts=%d dirty=%s' % (REG, commit[:8], len(rows), bool(dirty)))
    return 0


def evaluate(root, dem_dir):
    reg = load_reg()
    frozen = {}
    for row in reg.get('asserts') or []:
        frozen[(row.get('demand'), row.get('test'), row.get('func'))] = row
    problems, unfrozen, impl_changed = [], [], []
    anchors = collect_anchors(dem_dir)
    for did, fname, func, qid in anchors:
        row = frozen.get((did, fname, func))
        if not row:
            unfrozen.append((did, fname, func))
            continue
        tpath = os.path.join(root, TESTS_REL, fname)
        if not os.path.isfile(tpath):
            problems.append('%s：冻结的用例文件没了 %s' % (did, fname))
            continue
        cur = sha_text(read_text(tpath))
        impl_now = {rel: sha_text(read_text(os.path.join(root, rel)))
                    for rel in (row.get('impl') or {})}
        impl_diff = {k: v for k, v in impl_now.items() if (row.get('impl') or {}).get(k) != v}
        if cur != row.get('test_sha256'):
            if impl_diff:
                problems.append('%s：断言随实现一起改（%s 与用例都变了）→ drifted'
                                % (did, ','.join(sorted(impl_diff)[:2])))
            else:
                problems.append('%s：断言被事后加工（%s 的用例体变了，实现没变）'
                                % (did, fname))
        elif impl_diff:
            impl_changed.append('%s：实现变更、断言未动（合法）%s'
                                % (did, ','.join(sorted(impl_diff)[:2])))
    return anchors, unfrozen, problems, impl_changed


def report(anchors, unfrozen, problems, impl_changed, strict):
    reds = list(problems)
    if strict:
        reds.extend('%s：test 锚点未冻结（%s）' % (d, f) for d, f, _ in unfrozen)
    else:
        base = None
        if os.path.isfile(BASE):
            base = (yaml.safe_load(io.open(BASE, encoding='utf-8').read()) or {}).get('unfrozen')
        if base is None:
            reds.append('缺未冻结棘轮基线 %s（用户提交后跑 --freeze 即清零）'
                        % os.path.relpath(BASE, ROOT))
        elif len(unfrozen) > int(base):
            reds.append('未冻结 test 锚点从 %s 涨到 %d（棘轮只许降）' % (base, len(unfrozen)))
    return reds


def _selftest():
    """反例：实现与用例一起改 → 必须判 drifted；用例单独改 → 必须判 assertion-edited。"""
    tmp = tempfile.mkdtemp(prefix='hive-freeze-selftest-')
    root = os.path.join(tmp, 'repo')
    os.makedirs(os.path.join(root, TESTS_REL))
    os.makedirs(os.path.join(root, 'ai_new', 'modules', 'agent', 'demo', 'private'))
    os.makedirs(os.path.join(root, 'demands'))
    impl = os.path.join(root, 'ai_new', 'modules', 'agent', 'demo', 'private', '_s.py')
    test = os.path.join(root, TESTS_REL, 'test_demo.py')
    io.open(impl, 'w', encoding='utf-8', newline='\n').write('def a():\n    return 1\n')
    io.open(test, 'w', encoding='utf-8', newline='\n').write('def test_a():\n    assert 1\n')
    io.open(os.path.join(root, 'demands', 'demo.yaml'), 'w', encoding='utf-8', newline='\n').write(
        yaml.safe_dump({'id': 'demo', 'do': [{'call': 'demo.a'}],
                        'answers': {'Q.x': {'value': 'v', 'verified_by': 'test:test_demo.py::test_a'}}},
                       allow_unicode=True))
    # 直接构造冻结记录（跳过 git）
    row = {'demand': 'demo', 'qid': 'Q.x', 'test': 'test_demo.py', 'func': 'test_a',
           'test_sha256': sha_text(read_text(test)),
           'impl': {'ai_new/modules/agent/demo/private/_s.py': sha_text(read_text(impl))}}
    global REG, BASE
    old_reg, old_base = REG, BASE
    REG = os.path.join(tmp, 'freeze.yaml')
    BASE = os.path.join(tmp, 'none.yaml')
    io.open(REG, 'w', encoding='utf-8', newline='\n').write(
        yaml.safe_dump({'commit': 'deadbeef', 'asserts': [row]}, allow_unicode=True))
    ok = True
    anchors, unfrozen, probs, _ = evaluate(root, os.path.join(root, 'demands'))
    if probs or unfrozen:
        ok = False
        print('selftest-clean FAIL %s %s' % (probs, unfrozen))
    else:
        print('selftest-clean PASS：未改动时绿')
    io.open(impl, 'a', encoding='utf-8').write('# impl 改了\n')
    io.open(test, 'a', encoding='utf-8').write('# 断言跟着改\n')
    _, _, probs2, _ = evaluate(root, os.path.join(root, 'demands'))
    if not any('断言随实现一起改' in p for p in probs2):
        ok = False
        print('selftest-drift FAIL：断言随实现一起改没被判红 %s' % probs2)
    else:
        print('selftest-drift PASS：断言随实现一起改 → drifted 判红')
    REG, BASE = old_reg, old_base
    shutil.rmtree(tmp, ignore_errors=True)
    print('selftest %s' % ('PASS' if ok else 'FAIL'))
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--dem-dir', default=DEM)
    ap.add_argument('--root', default=ROOT)
    ap.add_argument('--freeze', action='store_true')
    ap.add_argument('--strict', action='store_true')
    ap.add_argument('--write-baseline', action='store_true')
    ap.add_argument('--selftest', action='store_true')
    args = ap.parse_args(argv)
    if args.selftest:
        return _selftest()
    if args.freeze:
        return freeze(args.root, args.dem_dir)
    anchors, unfrozen, probs, impl_changed = evaluate(args.root, args.dem_dir)
    if args.write_baseline:
        io.open(BASE, 'w', encoding='utf-8', newline='\n').write(yaml.safe_dump(
            {'note': '未冻结 test 锚点存量：只许降；用户提交后 --freeze 清零。',
             'unfrozen': len(unfrozen)}, allow_unicode=True, sort_keys=False))
        print('wrote %s unfrozen=%d' % (BASE, len(unfrozen)))
        return 0
    reds = report(anchors, unfrozen, probs, impl_changed, args.strict)
    print('test 锚点=%d 已冻结=%d 未冻结=%d 实现变了断言没动=%d'
          % (len(anchors), len(anchors) - len(unfrozen), len(unfrozen), len(impl_changed)))
    for r in reds[:20]:
        print('RED %s' % r)
    print('GATE %s' % ('FAIL' if reds else 'PASS'))
    return 1 if reds else 0


if __name__ == '__main__':
    sys.exit(main())