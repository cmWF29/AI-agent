# -*- coding: utf-8 -*-
"""答案与观测分离：断言只能按 what 语义写，写完冻结；实现改了断言不许跟着改。

为什么：如果实现改了、断言也跟着改，断言就永远绿——它证明的是"实现和自己一致"，
不是"实现符合需求"。所以断言（test 文件里的用例体）必须在实现变更之前冻结，
并留下可核对的冻结身份：commit + 用例 blob sha256 + 被断言实现的 blob sha256。

W2 修复（审计 M07）：把"没冻过"与"来源查不到"分开，四类观察各自有结论：
  ok            冻结记录在，用例体与实现都未变（唯一可沿用的情形）
  unfrozen      没有冻结记录（棘轮只许降；未冻结不等于伪造）
  missing       冻结过，但用例文件已被删除（不能用"文件没了"冒充通过）
  edited        用例体变了、被断言实现没变（断言被事后加工）
  drifted       用例体与被断言实现一起变（断言随实现改）
  unverifiable  记录里有 commit，但在本仓库取不到该对象（来源不明）

OD-001（脏工作树下的冻结口径）尚未授权：`--freeze` 遇到脏树必须退出 3 待裁决，
不许自行选一种口径落盘。判绿时脏树只做标注，不改变既有判据。

用法：
  python scripts/gate_assertion_freeze.py --freeze        # 记录冻结（要求干净树）
  python scripts/gate_assertion_freeze.py [--json]        # 判绿/判红（棘轮）
  python scripts/gate_assertion_freeze.py --strict        # 要求 unfrozen=0
  python scripts/gate_assertion_freeze.py --selftest
退出码：0 通过；1 违反；2 检查无效；3 待岗位裁决。
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import io
import json
import os
import shutil
import re
from pathlib import Path
import subprocess
import sys
import tempfile

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEM = os.path.join(ROOT, 'ai_new', 'modules', 'agent_common', 'demand_engine', 'data', 'demands')
REG = os.environ.get('HIVE_FREEZE_REG') or os.path.join(ROOT, 'docs', 'assertion-freeze.yaml')
BASE = os.environ.get('HIVE_FREEZE_BASE') or os.path.join(
    ROOT, 'scripts', 'assertion-freeze-baseline.yaml')
TESTS_REL = 'ai_new/modules/agent_test/private'


def sha_text(text):
    return hashlib.sha256(text.replace('\r\n', '\n').encode('utf-8')).hexdigest()


def read_text(path):
    return io.open(path, encoding='utf-8', errors='ignore').read()


def collect_anchors(dem_dir):
    """返回 [(demand, test_file, func, qid)]，只取 test: 锚点。"""
    out = []
    for path in sorted(glob.glob(os.path.join(dem_dir, '*.yaml'))):
        rec = yaml.safe_load(io.open(path, encoding='utf-8').read()) or {}
        if rec.get('enabled', True) is False:
            continue
        did = os.path.basename(path)[:-5]
        for qid, val in (rec.get('answers') or {}).items():
            if not isinstance(val, dict):
                continue
            vb = str(val.get('verified_by') or '').strip()
            if vb.startswith('test:') and '::' in vb:
                fname, func = vb.split(':', 1)[1].split('::', 1)
                out.append((did, fname.strip(), func.strip(), qid))
    return out


def impl_files_for(root, dem_dir, did):
    """该需求 do 树里 call 到的一级模块实现文件（用于判"实现变了"）。"""
    path = os.path.join(dem_dir, did + '.yaml')
    rec = yaml.safe_load(io.open(path, encoding='utf-8').read()) or {}
    mods = set()

    def walk(node):
        if isinstance(node, dict):
            for key in ('call', 'send'):
                if key in node:
                    mods.add(str(node[key]).split('.')[0])
            for key2 in ('when', 'foreach'):
                if isinstance(node.get('do'), (list, dict)):
                    walk(node.get('do'))
            if isinstance(node.get('append'), dict) and 'do' in node['append']:
                walk(node['append']['do'])
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(rec.get('do'))
    files = []
    for mod in sorted(mods):
        for grp in ('agent_common', 'agent'):
            folder = os.path.join(str(root), 'ai_new', 'modules', grp, mod, 'private')
            if os.path.isdir(folder):
                for name in sorted(os.listdir(folder)):
                    if name.endswith('.py'):
                        files.append('ai_new/modules/%s/%s/private/%s' % (grp, mod, name))
    return files


def git_commit(root):
    try:
        proc = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=root, capture_output=True,
                              text=True, timeout=20)
        return proc.stdout.strip() if proc.returncode == 0 else None
    except Exception:  # noqa: BLE001
        return None


def git_dirty(root):
    try:
        proc = subprocess.run(['git', 'status', '--porcelain'], cwd=root, capture_output=True,
                              text=True, timeout=30)
        return bool(proc.stdout.strip()) if proc.returncode == 0 else None
    except Exception:  # noqa: BLE001
        return None


def has_commit(root, sha):
    if not isinstance(sha, str) or not re.fullmatch(r'[0-9a-f]{40}(?:[0-9a-f]{24})?', sha):
        return False
    proc = subprocess.run(['git', 'cat-file', '-e', '%s^{commit}' % sha], cwd=root,
                          capture_output=True, text=True)
    return proc.returncode == 0


def blob_digest(root, commit, rel):
    if Path(rel).is_absolute() or '..' in Path(rel).parts:
        return None
    proc = subprocess.run(['git', 'cat-file', 'blob', f'{commit}:{rel}'], cwd=root,
                          capture_output=True, timeout=20)
    if proc.returncode:
        return None
    return sha_text(proc.stdout.decode('utf-8'))


def load_reg():
    if not os.path.isfile(REG):
        return {'commit': None, 'asserts': []}
    return yaml.safe_load(io.open(REG, encoding='utf-8').read()) or {'commit': None, 'asserts': []}


def freeze(root, dem_dir):
    commit = git_commit(root)
    dirty = git_dirty(root)
    if not commit:
        print('ERROR 不是 git 仓库，无法冻结')
        return 2
    if dirty is not False:
        print('PENDING 工作树是脏的：冻结身份要求 commit + blob 三元组，脏树上的冻结会'
              '把未提交内容记成已提交。OD-001 尚未授权任何替代口径，按待裁决退出。')
        print('        可选做法（择一，需有权岗位留痕）：提交后重跑 --freeze；'
              '或先对 OD-001 作出决定并登记 ADR。')
        return 3
    rows = []
    for did, fname, func, qid in collect_anchors(dem_dir):
        tpath = os.path.join(root, TESTS_REL, fname)
        if not os.path.isfile(tpath):
            print('SKIP %s %s：用例文件不存在' % (did, fname))
            continue
        rows.append({'demand': did, 'qid': qid, 'test': fname, 'func': func,
                     'test_sha256': sha_text(read_text(tpath)),
                     'impl': {rel: sha_text(read_text(os.path.join(root, rel)))
                              for rel in impl_files_for(root, dem_dir, did)}})
    doc = {'commit': commit, 'dirty': bool(dirty),
           'note': '断言冻结身份：commit + 用例 blob + 被断言实现 blob。实现变更后断言不得跟改。',
           'asserts': rows}
    os.makedirs(os.path.dirname(REG), exist_ok=True)
    io.open(REG, 'w', encoding='utf-8', newline='\n').write(
        yaml.safe_dump(doc, allow_unicode=True, sort_keys=False, width=1000))
    print('wrote %s commit=%s asserts=%d dirty=%s' % (REG, commit[:8], len(rows), bool(dirty)))
    return 0


def evaluate(root, dem_dir):
    """返回 (anchors, rows, summary)。rows 每项 {demand, test, func, verdict, detail}。"""
    reg = load_reg()
    commit = reg.get('commit')
    provenance_ok = has_commit(root, commit) and not reg.get('dirty')
    blobs = {}
    frozen = {}
    for row in reg.get('asserts') or []:
        if isinstance(row, dict):
            frozen[(row.get('demand'), row.get('test'), row.get('func'), row.get('qid'))] = row
    anchors = collect_anchors(dem_dir)
    rows, impl_changed = [], []
    for did, fname, func, _qid in anchors:
        row = {'demand': did, 'test': fname, 'func': func, 'verdict': '', 'detail': ''}
        rows.append(row)
        rec = frozen.get((did, fname, func, _qid)) or frozen.get((did, fname, func, None))
        if not rec:
            row.update({'verdict': 'unfrozen', 'detail': '没有冻结记录'})
            continue
        if not provenance_ok:
            row.update({'verdict': 'unverifiable',
                        'detail': '冻结记录的 commit %s 在本仓库取不到（来源不明）' % str(commit)[:12]})
            continue
        test_rel = TESTS_REL + '/' + fname
        expected = dict(rec.get('impl') or {})
        expected[test_rel] = rec.get('test_sha256')
        for rel in expected:
            if rel not in blobs:
                blobs[rel] = blob_digest(root, commit, rel)
        mismatch = [rel for rel, digest in expected.items() if not digest or blobs[rel] != digest]
        row.update({'commit': commit, 'test_sha256': blobs[test_rel]})
        if mismatch:
            row.update({'verdict': 'unverifiable', 'detail': '冻结摘要与提交对象不符',
                        'mismatched_blobs': mismatch})
            continue
        tpath = os.path.join(root, TESTS_REL, fname)
        if not os.path.isfile(tpath):
            row.update({'verdict': 'missing', 'detail': '冻结的用例文件已删除：%s' % fname})
            continue
        cur = sha_text(read_text(tpath))
        impl_now = {rel: (sha_text(read_text(os.path.join(root, rel)))
                          if os.path.isfile(os.path.join(root, rel)) else None)
                    for rel in (rec.get('impl') or {})}
        impl_diff = {k: v for k, v in impl_now.items()
                     if (rec.get('impl') or {}).get(k) != v}
        if cur != rec.get('test_sha256'):
            if impl_diff:
                row.update({'verdict': 'drifted',
                            'detail': '断言随实现一起改（%s 与用例都变了）'
                                      % ','.join(sorted(impl_diff)[:2])})
            else:
                row.update({'verdict': 'edited',
                            'detail': '断言被事后加工（用例体变了，实现没变）'})
        elif impl_diff:
            row.update({'verdict': 'ok',
                        'detail': '实现变更、断言未动（合法）：%s'
                                  % ','.join(sorted(impl_diff)[:2])})
            impl_changed.append(did)
        else:
            row.update({'verdict': 'ok', 'detail': ''})
    summary = {'anchors': len(anchors)}
    for name in ('ok', 'unfrozen', 'missing', 'edited', 'drifted', 'unverifiable'):
        summary[name] = sum(1 for r in rows if r['verdict'] == name)
    summary['impl_changed_ok'] = len(impl_changed)
    summary['provenance_ok'] = provenance_ok and not summary['unverifiable']
    return anchors, rows, summary


def judge(rows, summary, strict, base_path=None):
    """把行判决折成红项。红 = 检查得出来且不合规；unverifiable 单列无效。"""
    reds = [r for r in rows if r['verdict'] in ('missing', 'edited', 'drifted')]
    unverifiable = [r for r in rows if r['verdict'] == 'unverifiable']
    unfrozen = [r for r in rows if r['verdict'] == 'unfrozen']
    ratchet = None
    base = base_path or BASE
    if os.path.isfile(base):
        ratchet = (yaml.safe_load(io.open(base, encoding='utf-8').read()) or {}).get('unfrozen')
    red_messages = ['%s：%s（%s）' % (r['demand'], r['verdict'], r['detail']) for r in reds]
    if strict:
        red_messages.extend('%s：test 锚点未冻结（%s）' % (r['demand'], r['test'])
                            for r in unfrozen)
        ratchet_state = 'strict'
    elif ratchet is None:
        try:
            shown = os.path.relpath(base, ROOT)
        except ValueError:  # 跨盘符（隔离夹具在别的盘）时 relpath 会抛，退回绝对路径
            shown = base
        red_messages.append('缺未冻结棘轮基线 %s' % shown)
        ratchet_state = 'missing-baseline'
    elif len(unfrozen) > int(ratchet):
        red_messages.append('未冻结 test 锚点从 %s 涨到 %d（棘轮只许降）'
                            % (ratchet, len(unfrozen)))
        ratchet_state = 'over-baseline'
    else:
        ratchet_state = 'within-baseline(%s)' % ratchet
    return red_messages, unverifiable, ratchet_state


def _selftest():
    """四类观察：未变沿用 / 删除 / 内容变化 / 来源不明。"""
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
                        'answers': {'Q.x': {'value': 'v',
                                            'verified_by': 'test:test_demo.py::test_a'}}},
                       allow_unicode=True))
    global REG, BASE
    old_reg, old_base = REG, BASE
    REG = os.path.join(tmp, 'freeze.yaml')
    BASE = os.path.join(tmp, 'none.yaml')
    row = {'demand': 'demo', 'qid': 'Q.x', 'test': 'test_demo.py', 'func': 'test_a',
           'test_sha256': sha_text(read_text(test)),
           'impl': {'ai_new/modules/agent/demo/private/_s.py': sha_text(read_text(impl))}}
    io.open(REG, 'w', encoding='utf-8', newline='\n').write(
        yaml.safe_dump({'commit': 'deadbeef' * 5, 'asserts': [row]}, allow_unicode=True))
    ok = True

    _, rows, summary = evaluate(root, os.path.join(root, 'demands'))
    if summary['unverifiable'] != 1:
        ok = False
        print('selftest-provenance FAIL：取不到的 commit 没判 unverifiable %s' % summary)
    else:
        print('selftest-provenance PASS：来源不明（commit 取不到）→ unverifiable')

    row['test_sha256'] = sha_text(read_text(test))
    io.open(REG, 'w', encoding='utf-8', newline='\n').write(
        yaml.safe_dump({'commit': None, 'asserts': [row]}, allow_unicode=True))
    _, rows, summary = evaluate(root, os.path.join(root, 'demands'))
    if summary['unverifiable'] != 1:
        ok = False
        print('selftest-no-commit FAIL：无 commit 仍沿用')
    for args in [('init', '-q'), ('config', 'core.autocrlf', 'false'), ('add', '-A'),
                 ('-c', 'user.name=fixture', '-c', 'user.email=fixture@example.org',
                  '-c', 'commit.gpgsign=false', 'commit', '-qm', 'fixture')]:
        subprocess.run(['git', *args], cwd=root, check=True)
    Path(REG).write_text(yaml.safe_dump({'commit': git_commit(root), 'asserts': [row]}),
                         encoding='utf-8')
    _, rows, summary = evaluate(root, os.path.join(root, 'demands'))
    if summary['ok'] != 1:
        ok = False
        print('selftest-clean FAIL：未改动时没判 ok %s' % summary)
    else:
        print('selftest-clean PASS：未改动 → ok（唯一可沿用的情形）')

    os.unlink(test)
    _, rows, summary = evaluate(root, os.path.join(root, 'demands'))
    if summary['missing'] != 1:
        ok = False
        print('selftest-missing FAIL：删除用例没判 missing %s' % summary)
    else:
        print('selftest-missing PASS：用例被删 → missing')

    io.open(test, 'w', encoding='utf-8', newline='\n').write('def test_a():\n    assert 2\n')
    _, rows, summary = evaluate(root, os.path.join(root, 'demands'))
    if summary['edited'] != 1:
        ok = False
        print('selftest-edited FAIL：用例体变化没判 edited %s' % summary)
    else:
        print('selftest-edited PASS：用例体变化（实现没变）→ edited')

    io.open(impl, 'a', encoding='utf-8').write('# impl 改了\n')
    _, rows, summary = evaluate(root, os.path.join(root, 'demands'))
    if summary['drifted'] != 1:
        ok = False
        print('selftest-drift FAIL：断言随实现改没判 drifted %s' % summary)
    else:
        print('selftest-drift PASS：断言随实现一起改 → drifted')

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
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--selftest', action='store_true')
    args = ap.parse_args(argv)
    if args.selftest:
        return _selftest()
    if args.freeze:
        return freeze(args.root, args.dem_dir)
    anchors, rows, summary = evaluate(args.root, args.dem_dir)
    if args.write_baseline:
        io.open(BASE, 'w', encoding='utf-8', newline='\n').write(yaml.safe_dump(
            {'note': '未冻结 test 锚点存量：只许降；用户提交后 --freeze 清零。',
             'unfrozen': summary['unfrozen']}, allow_unicode=True, sort_keys=False))
        print('wrote %s unfrozen=%d' % (BASE, summary['unfrozen']))
        return 0
    reds, unverifiable, ratchet_state = judge(rows, summary, args.strict)
    dirty = git_dirty(args.root)
    if reds:
        code = 1
    elif unverifiable:
        code = 2
    else:
        code = 0
    payload = {
        'gate': 'assertion_freeze', 'summary': summary,
        'ratchet': ratchet_state, 'dirty_tree': dirty,
        'red': reds, 'unverifiable': [r for r in unverifiable],
        'non_ok_rows': [r for r in rows if r['verdict'] != 'ok'][:200],
        'ok': code == 0, 'exit': code,
        'reason_code': '' if code == 0 else ('violation' if code == 1 else 'invalid-check'),
    }
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=1))
    else:
        print('test 锚点=%d 已冻结=%d 未冻结=%d 实现变了断言没动=%d'
              % (summary['anchors'], summary['ok'], summary['unfrozen'],
                 summary['impl_changed_ok']))
        print('棘轮：%s' % ratchet_state)
        if dirty:
            print('NOTE 工作树是脏的：本闸只标注，不据此改判（OD-001 未授权）')
        for msg in reds[:20]:
            print('RED %s' % msg)
        for row in unverifiable[:5]:
            print('INVALID %s（%s）' % (row['demand'], row['detail']))
        print('GATE %s' % ('FAIL' if code == 1 else ('INVALID' if code == 2 else 'PASS')))
    return code


if __name__ == '__main__':
    sys.exit(main())
