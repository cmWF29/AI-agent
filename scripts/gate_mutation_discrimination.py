# -*- coding: utf-8 -*-
"""变异判据（主判据）：断言必须能杀死变异体，否则这条断言没有语义。

为什么需要它：任何写法式禁令（禁 `expect:1`、禁空 `state`、禁只写状态码）都能被
换一种写法绕过——今天禁的是这个形状，明天绕成另一个形状。唯一不可绕过的判据是
**区分力**：把该 do 步骤对应的实现做一次定点变异（改返回字段 / 改落库字段 /
改错误码 / 去掉幂等键 / 去掉并发锁），如果用例仍然绿，那这条断言就没在断言任何东西。

做法：
  1. 把工作树复制一份影子树（忽略 .git / node_modules / __pycache__），全程只在影子里改；
     真树一个字节都不动，因此可以与其他 agent 并发跑。
  2. 按单条记录的变异体清单，逐条：先在影子里跑基线（必须绿）→ 应用变异 → 再跑同一用例
     （必须红）。绿→红 = killed；仍是绿 = survived（该断言无语义，判红）。
  3. find 片段在文件里找不到 = stale（变异点失效，清单过期，判红）；基线就红 = baseline-red。

清单：`docs/demand-mutants/<demand>.yaml`
  demand: <id>
  mutants:
    - step: "do[3] runtime.apply 收口"        # 对应哪一步
      kind: field|code|idem|lock|return     # 变异类型（报告用）
      file: ai_new/modules/agent/timer/private/_store.py
      find: "slot"                          # 必须逐字出现（默认要求唯一）
      replace: "slot_x"
      test: test_demand_closure_engine.py::test_timer_tick_records_slot
      count: 1                              # 可选：允许出现几次（默认 1）

用法：
  python scripts/gate_mutation_discrimination.py --demand timer-tick
  python scripts/gate_mutation_discrimination.py --sample 3        # 抽样（关键判定点优先，按清单有无排序）
  python scripts/gate_mutation_discrimination.py --all --write     # 全量（慢），写 results.json
  python scripts/gate_mutation_discrimination.py --selftest        # 正反例自测（必含反例判红）
退出码：全部 killed 且有至少一个变异体 → 0；survived/stale/baseline-red/无清单 → 1；参数错误 → 2。
"""
from __future__ import annotations

import argparse
import glob
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MUT_DIR = os.path.join(ROOT, 'docs', 'demand-mutants')
RESULTS = os.path.join(MUT_DIR, 'results.json')
DEM = os.path.join(ROOT, 'ai_new', 'modules', 'agent_common', 'demand_engine', 'data', 'demands')
TESTS_DIR = os.path.join('ai_new', 'modules', 'agent_test', 'private')
IGNORE = shutil.ignore_patterns('.git', 'node_modules', '__pycache__', '*.pyc', '*.log')


def shadow_copy(src_root):
    """把工作树复制成影子树，返回影子根。真树只读。"""
    base = tempfile.mkdtemp(prefix='hive-mut-')
    dst = os.path.join(base, 'repo')
    shutil.copytree(src_root, dst, ignore=IGNORE)
    return dst


def run_test(root, test_ref, timeout=240):
    """test:<file>::<func> → 在影子里用 unittest -k <func> 跑该文件。返回 (rc, tail)。"""
    if '::' not in test_ref:
        return 2, 'test 引用要写成 <文件>::<函数>'
    fname, func = test_ref.split('::', 1)
    stem = fname[:-3] if fname.endswith('.py') else fname
    cwd = os.path.join(root, TESTS_DIR)
    if not os.path.isdir(cwd):
        return 2, '影子树里没有 %s' % TESTS_DIR
    cmd = [sys.executable, '-m', 'unittest', '-k', func, stem]
    try:
        proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 3, 'timed out'
    tail = (proc.stderr or proc.stdout or '').strip().splitlines()[-3:]
    return proc.returncode, ' | '.join(tail)


def apply_mutation(root, item):
    """在影子里应用一次变异；返回 (ok, why)。"""
    rel = str(item.get('file') or '').strip()
    find = item.get('find')
    replace = item.get('replace')
    if not rel or find in (None, '') or replace is None:
        return False, '变异体缺 file/find/replace'
    path = os.path.join(root, rel)
    if not os.path.isfile(path):
        return False, '文件不存在：%s' % rel
    text = io.open(path, encoding='utf-8', errors='ignore').read()
    want = int(item.get('count') or 1)
    got = text.count(str(find))
    if got != want:
        return False, 'stale：%s 里 find 片段出现 %d 次（期望 %d），变异点已失效' % (rel, got, want)
    mutated = text.replace(str(find), str(replace))
    io.open(path, 'w', encoding='utf-8', newline='\n').write(mutated)
    return True, 'applied'


def check_manifest(root, manifest):
    """跑一份清单：返回 (demand, killed, points, problems, detail_rows)。"""
    demand = str(manifest.get('demand') or '').strip()
    mutants = manifest.get('mutants') or []
    problems, rows, killed = [], [], []
    if not mutants:
        return demand, [], [], ['%s：清单里没有变异体（无证据=判红）' % demand], rows
    seen = {}
    for idx, item in enumerate(mutants):
        item = item if isinstance(item, dict) else {}
        test_ref = str(item.get('test') or '').strip()
        rel = str(item.get('file') or '').strip()
        if rel not in seen:
            base_rc, base_tail = run_test(root, test_ref)
            seen[rel] = (base_rc, base_tail)
        base_rc, base_tail = seen[rel]
        if base_rc != 0:
            problems.append('%s#%d 基线用例就是红的：%s' % (demand, idx, base_tail))
            rows.append({'step': item.get('step'), 'kind': item.get('kind'), 'file': rel,
                         'test': test_ref, 'verdict': 'baseline-red'})
            continue
        ok, why = apply_mutation(root, item)
        if not ok:
            problems.append('%s#%d %s' % (demand, idx, why))
            rows.append({'step': item.get('step'), 'kind': item.get('kind'), 'file': rel,
                         'test': test_ref, 'verdict': 'stale'})
            continue
        mut_rc, mut_tail = run_test(root, test_ref)
        # 还原：把变异后的文本换回去（replace→find，唯一时安全）
        path = os.path.join(root, rel)
        text = io.open(path, encoding='utf-8', errors='ignore').read()
        io.open(path, 'w', encoding='utf-8', newline='\n').write(
            text.replace(str(item['replace']), str(item['find']), 1))
        if mut_rc == 0:
            problems.append('%s#%d 断言没杀死变异体（%s 改了 %s，用例仍绿）：%s'
                            % (demand, idx, rel, item.get('kind') or 'mutation', test_ref))
            rows.append({'step': item.get('step'), 'kind': item.get('kind'), 'file': rel,
                         'test': test_ref, 'verdict': 'survived'})
        else:
            killed.append({'step': item.get('step'), 'kind': item.get('kind'),
                           'file': rel, 'test': test_ref})
            rows.append({'step': item.get('step'), 'kind': item.get('kind'), 'file': rel,
                         'test': test_ref, 'verdict': 'killed'})
    return demand, killed, problems, problems, rows


def load_manifests(dem_dir=MUT_DIR, only=None, sample=None):
    paths = sorted(glob.glob(os.path.join(dem_dir, '*.yaml')))
    docs = []
    for p in paths:
        doc = yaml.safe_load(io.open(p, encoding='utf-8').read()) or {}
        doc.setdefault('demand', os.path.basename(p)[:-5])
        docs.append(doc)
    if only:
        docs = [d for d in docs if d.get('demand') == only]
    if sample is not None:
        docs = docs[:sample]
    return docs


def _selftest():
    """正反例自测：反例（断言不区分）必须被判红，正例必须通过。"""
    tmp = tempfile.mkdtemp(prefix='hive-mut-selftest-')
    root = os.path.join(tmp, 'repo')
    os.makedirs(os.path.join(root, 'ai_new', 'modules', 'demo', 'private'))
    os.makedirs(os.path.join(root, TESTS_DIR))
    io.open(os.path.join(root, 'ai_new', 'modules', 'demo', 'private', '_m.py'),
            'w', encoding='utf-8', newline='\n').write(
        'def answer():\n    return {"status": "ok", "extra": 1}\n')
    io.open(os.path.join(root, TESTS_DIR, 'test_demo_selftest.py'),
            'w', encoding='utf-8', newline='\n').write(
        'import sys\nfrom pathlib import Path\nimport unittest\n'
        'sys.path.insert(0, str(Path(__file__).resolve().parents[4]))\n'
        'from ai_new.modules.demo.private import _m\n\n'
        'class T(unittest.TestCase):\n'
        '    def test_status(self):\n'
        '        self.assertEqual(_m.answer()["status"], "ok")\n')
    good = {'demand': 'demo-good', 'mutants': [{
        'step': 'do[0]', 'kind': 'return',
        'file': 'ai_new/modules/demo/private/_m.py',
        'find': '"status": "ok"', 'replace': '"status": "bad"',
        'test': 'test_demo_selftest.py::test_status'}]}
    bad = {'demand': 'demo-bad', 'mutants': [{
        'step': 'do[0]', 'kind': 'field',
        'file': 'ai_new/modules/demo/private/_m.py',
        'find': '"extra": 1', 'replace': '"extra": 2',
        'test': 'test_demo_selftest.py::test_status'}]}
    ok = True
    _, killed, probs, _, _ = check_manifest(root, good)
    if probs or len(killed) != 1:
        ok = False
        print('selftest-good FAIL：区分力足够的断言被判红 %s' % probs)
    else:
        print('selftest-good PASS：变异体被杀，用例绿→红')
    _, _, probs2, _, _ = check_manifest(root, bad)
    if not any('没杀死变异体' in p for p in probs2):
        ok = False
        print('selftest-bad FAIL：无语义断言没有被判红 %s' % probs2)
    else:
        print('selftest-bad PASS：断言不区分变异体 → 判红')
    shutil.rmtree(tmp, ignore_errors=True)
    print('selftest %s' % ('PASS' if ok else 'FAIL'))
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--demand', default=None)
    ap.add_argument('--sample', type=int, default=None)
    ap.add_argument('--all', action='store_true')
    ap.add_argument('--mut-dir', default=MUT_DIR)
    ap.add_argument('--root', default=None, help='被检查的仓库根（自测用）')
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--selftest', action='store_true')
    args = ap.parse_args(argv)
    if args.selftest:
        return _selftest()

    src = args.root or ROOT
    docs = load_manifests(args.mut_dir, args.demand, None if args.all else args.sample)
    if not docs:
        print('没有可跑的变异清单（%s）——无清单=无证据，判红' % args.mut_dir)
        return 1
    root = shadow_copy(src)
    out, bad, total_killed = {}, [], 0
    try:
        for doc in docs:
            demand, killed, problems, _, rows = check_manifest(root, doc)
            total_killed += len(killed)
            out[demand] = {'killed': len(killed), 'total': len(rows),
                           'points': [k.get('file') for k in killed], 'rows': rows}
            status = 'OK' if not problems else 'RED'
            print('%-30s killed=%d/%d  %s' % (demand, len(killed), len(rows), status))
            for p in problems:
                print('  RED %s' % p)
            if problems:
                bad.append(demand)
    finally:
        shutil.rmtree(os.path.dirname(root), ignore_errors=True)

    print('')
    print('变异判据：demands=%d killed=%d 红=%d' % (len(docs), total_killed, len(bad)))
    if args.write:
        os.makedirs(os.path.dirname(RESULTS), exist_ok=True)
        prev = {}
        if os.path.isfile(RESULTS):
            try:
                prev = json.load(io.open(RESULTS, encoding='utf-8'))
            except Exception:
                prev = {}
        prev.update(out)
        io.open(RESULTS, 'w', encoding='utf-8', newline='\n').write(
            json.dumps(prev, ensure_ascii=False, indent=1))
        print('wrote %s' % RESULTS)
    print('GATE %s' % ('FAIL' if bad else 'PASS'))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())