# -*- coding: utf-8 -*-
"""变异判据（主判据）：断言必须能杀死变异体，否则这条断言没有语义。

为什么需要它：任何写法式禁令（禁 `expect:1`、禁空 `state`、禁只写状态码）都能被
换一种写法绕过。唯一不可绕过的判据是**区分力**：把该 do 步骤对应的实现做一次定点
变异，如果用例仍然绿，那这条断言就没在断言任何东西。

W2 修复的四处混判（审计 M01–M06）：
  1. 按精确测试身份运行（`模块.类.用例`），不再用 `unittest -k 片段`——片段会命中
     同文件里的兄弟用例，红的是谁说不清。
  2. 只有"预期断言被击穿"才计 killed。语法错误、导入错误、无关异常、setup 报错、
     非目标用例失败、超时、runner 崩溃一律 `invalid`（说清阶段与异常来源），
     不再"非零退出就算杀死"。
  3. 还原不靠逆向替换：变异前快照原始字节与 sha256，落盘前再核一次，还原后逐字
     比对；不一致即 `restore-mismatch` 并停止写结果。替换文本原本就存在也不会污染原件。
  4. 清单与结果绑定摘要：结果记录 manifest_digest / 选样 / 未跑 / 过期项。抽样或
     删清单后，旧结果不能算本轮，删除项单列 stale。

清单：`docs/demand-mutants/<demand>.yaml`
  demand: <id>
  mutants:
    - step: "do[3] runtime.apply 收口"
      kind: field|code|idem|lock|return
      file: ai_new/modules/agent/timer/private/_store.py
      find: "slot"                 # 必须逐字出现，默认要求唯一
      replace: "slot_x"
      test: test_x.py::test_case   # 可写 类::用例 消歧
      count: 1                     # 可选：允许出现几次（默认 1）
      assertion: "self.assertEqual(value, 1)"  # 同一函数多条断言时须指明唯一完整断言源码
      expect: "20 != 1"            # 可选：附加核对异常文本，不用于定位断言

用法：
  python scripts/gate_mutation_discrimination.py --demand timer-tick --json
  python scripts/gate_mutation_discrimination.py --sample 5 --json
  python scripts/gate_mutation_discrimination.py --all --write
  python scripts/gate_mutation_discrimination.py --selftest
退出码：0 全部 killed；1 有 survived/baseline-red/stale；2 无清单或有 invalid；3 待裁决。
"""
from __future__ import annotations

import argparse
import ast
import glob
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MUT_DIR = os.path.join(ROOT, 'docs', 'demand-mutants')
RESULTS = os.environ.get('HIVE_MUT_RESULTS') or os.path.join(MUT_DIR, 'results.json')
DEM = os.path.join(ROOT, 'ai_new', 'modules', 'agent_common', 'demand_engine', 'data', 'demands')
TESTS_REL = os.path.join('ai_new', 'modules', 'agent_test', 'private')
IGNORE = shutil.ignore_patterns('.git', 'node_modules', '__pycache__', '*.pyc', '*.log',
                                '.coverage*')

class InvalidTest(Exception):
    def __init__(self, code, detail):
        super().__init__('%s: %s' % (code, detail))
        self.code = code
        self.detail = detail


def sha_bytes(data):
    return hashlib.sha256(data).hexdigest()


def canonical_digest(obj):
    raw = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    return sha256_text(raw)


def sha256_text(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def shadow_copy(src_root):
    """把工作树复制成影子树，返回影子根。真树只读。"""
    base = tempfile.mkdtemp(prefix='hive-mut-')
    dst = os.path.join(base, 'repo')
    shutil.copytree(src_root, dst, ignore=IGNORE)
    return dst


def resolve_test(root, test_ref):
    """`file.py::func` 或 `file.py::Class::func` → (精确测试 id, 用例体行区间)。

    解析不到或多义都算 invalid：没有入口不能冒充"发现失败"。
    """
    if '::' not in test_ref:
        raise InvalidTest('bad-ref', 'test 引用要写成 <文件>::<用例>（可带 <文件>::<类>::<用例>）')
    parts = [p.strip() for p in test_ref.split('::')]
    fname, tail = parts[0], parts[1:]
    if os.path.basename(fname) != fname or not fname.endswith('.py') or len(tail) not in (1, 2):
        raise InvalidTest('bad-ref', '测试身份必须是测试目录内的单一模块与用例')
    path = os.path.join(root, TESTS_REL, fname)
    if not os.path.isfile(path):
        raise InvalidTest('missing-test-file', '用例文件不存在：%s' % fname)
    raw = io.open(path, encoding='utf-8', errors='ignore').read()
    try:
        tree = ast.parse(raw)
    except SyntaxError as exc:
        raise InvalidTest('syntax-error', '%s 语法错误：%s' % (fname, exc))
    want_cls = tail[0] if len(tail) == 2 else None
    want_func = tail[-1]
    hits = []
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and (want_cls is None or node.name == want_cls):
            for sub in node.body:
                if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)) \
                        and sub.name == want_func:
                    hits.append(('%s.%s.%s' % (fname[:-3], node.name, sub.name),
                                 sub.lineno, getattr(sub, 'end_lineno', sub.lineno),
                                 fname))
    if not hits:
        raise InvalidTest('missing-test',
                          '%s 里没有用例 %s%s（没有入口≠发现了失败）'
                          % (fname, want_cls + '::' if want_cls else '', want_func))
    if len(hits) > 1:
        raise InvalidTest('ambiguous-test',
                          '%s 里 %s 命中 %d 处：请写成 <文件>::<类>::<用例> 消歧'
                          % (fname, want_func, len(hits)))
    return hits[0]


def classify_run(proc_rc, facts, test_id, target_file, span):
    """取真实 TestResult 与最后一个非 unittest 栈帧，不从终端摘要猜测断言。"""
    if facts.get('error'):
        return 'invalid', facts['error'], facts['detail']
    if facts.get('ids') != [test_id] or facts.get('ran') != 1:
        return 'invalid', 'not-executed', str(facts.get('ids'))
    if facts['skips']:
        return 'invalid', 'skipped', '用例未执行或标记为预期失败'
    if proc_rc == 0 and facts['passed'] == [test_id]:
        return 'passed', '', ''
    if proc_rc != 1 or len(facts['failures']) != 1:
        return 'invalid', 'runner-crash', str(facts)
    failure = facts['failures'][0]
    frames = failure['frames']
    if any(f['func'].startswith(('setUp', 'tearDown')) for f in frames):
        return 'invalid', 'setup-error', failure['exception']
    if not failure['assertion']:
        return 'invalid', 'unexpected-exception', failure['exception']
    origin = frames[-1] if frames else {}
    if (failure['id'] != test_id or origin.get('file') != target_file
            or origin.get('func') != test_id.split('.')[-1]
            or not span[0] <= origin['line'] <= span[1]
            or not any(a['line'] <= origin['line'] <= a['end'] for a in facts['assertions'])):
        return 'invalid', 'non-target-assertion', str(failure)
    return 'assertion-failure', '', '%s:%d %s — %s' % (
        origin['file'], origin['line'], origin['source'], failure['exception'])


def assertion_target(facts, span, selector):
    """Select from the green test, never infer intent from the first failing line."""
    candidates = [a for a in facts.get('assertions', [])
                  if span[0] <= a['line'] <= a['end'] <= span[1]]
    matches = candidates if selector is None else [
        a for a in candidates if a['source'] == str(selector).strip()]
    if not matches:
        return None, 'missing-assertion'
    if len(matches) != 1:
        return None, 'ambiguous-assertion'
    target = matches[0]
    # A line-only traceback cannot distinguish two calls on the same line.
    if any(a is not target and a['line'] <= target['end'] and a['end'] >= target['line']
           for a in candidates):
        return None, 'ambiguous-assertion'
    return target, ''


def run_exact(root, test_id, timeout):
    """独立进程留下结构化执行事实，测试自身的 stdout/stderr 不参与判定。"""
    cwd = os.path.join(root, TESTS_REL)
    runner = Path(__file__).resolve().parent / 'lib' / 'mutation_runner.py'
    with tempfile.TemporaryDirectory(prefix='hive-result-') as tmp:
        evidence = Path(tmp) / 'result.json'
        cmd = [sys.executable, '-B', str(runner), test_id, str(evidence)]
        try:
            proc = subprocess.run(cmd, cwd=cwd, capture_output=True, timeout=timeout,
                                  env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'})
        except subprocess.TimeoutExpired:
            return None, {'error': 'timeout', 'detail': '超过 %s 秒' % timeout}
        if not evidence.is_file():
            return proc.returncode, {'error': 'runner-crash',
                                     'detail': proc.stderr.decode('utf8', 'replace')[-1000:]}
        return proc.returncode, json.loads(evidence.read_text(encoding='utf8'))


def _snapshot(path):
    with open(path, 'rb') as fh:
        data = fh.read()
    return data, sha_bytes(data)


def apply_mutation(root, item):
    """应用一次变异。返回 (ok, why, snapshot)。snapshot=(原始字节, sha256)。"""
    rel = str(item.get('file') or '').strip()
    find = item.get('find')
    replace = item.get('replace')
    if not rel or find in (None, '') or replace is None:
        return False, '变异体缺 file/find/replace', None
    path = os.path.join(root, rel)
    if (not Path(path).resolve().is_relative_to(Path(root).resolve())
            or os.path.isabs(rel) or '..' in Path(rel).parts):
        return False, '变异点必须位于影子树内', None
    if not os.path.isfile(path):
        return False, '文件不存在：%s' % rel, None
    original, digest = _snapshot(path)
    text = original.decode('utf-8', 'surrogateescape')
    want = int(item.get('count') or 1)
    got = text.count(str(find))
    if got != want:
        return False, 'stale：%s 里 find 片段出现 %d 次（期望 %d），变异点已失效' \
            % (rel, got, want), (original, digest)
    if str(find) == str(replace):
        return False, 'no-op：find 与 replace 相同，变异体不改变行为', (original, digest)
    mutated = text.replace(str(find), str(replace))
    if mutated == text:
        return False, 'no-op：替换后文件字节没变', (original, digest)
    with open(path, 'wb') as fh:
        fh.write(mutated.encode('utf-8', 'surrogateescape'))
    return True, 'applied', (original, digest)


def restore(path, snapshot):
    """按快照还原并回查；失败返回 False，调用方必须停写结果。"""
    original, digest = snapshot
    with open(path, 'wb') as fh:
        fh.write(original)
    raw = io.open(path, 'rb').read()
    return sha_bytes(raw) == digest


def check_manifest(root, manifest, timeout=240, baseline_cache=None):
    """跑一份清单。返回 dict：demand / rows / counts / problems。"""
    demand = str(manifest.get('demand') or '').strip()
    mutants = manifest.get('mutants') or []
    rows, problems = [], []
    counts = {'killed': 0, 'survived': 0, 'invalid': 0, 'baseline_red': 0, 'stale': 0}
    if not mutants:
        counts['invalid'] = 1
        return {'demand': demand, 'rows': [], 'counts': counts,
                'problems': ['%s：清单里没有变异体（无证据=判红）' % demand],
                'manifest_digest': canonical_digest({k: v for k, v in manifest.items() if k != '_path'})}
    baseline_cache = {} if baseline_cache is None else baseline_cache
    restore_failed = False
    for idx, raw_item in enumerate(mutants):
        item = raw_item if isinstance(raw_item, dict) else {}
        test_ref = str(item.get('test') or '').strip()
        rel = str(item.get('file') or '').strip()
        row = {'index': idx, 'step': item.get('step'), 'kind': item.get('kind'),
               'file': rel, 'test': test_ref, 'test_id': '', 'verdict': 'invalid',
               'reason_code': '', 'detail': '', 'failure': None, 'baseline': None}
        rows.append(row)
        try:
            test_id, start, end, target_file = resolve_test(root, test_ref)
        except InvalidTest as exc:
            row.update({'reason_code': exc.code, 'detail': exc.detail})
            counts['invalid'] += 1
            problems.append('%s#%d %s：%s' % (demand, idx, exc.code, exc.detail))
            continue
        row['test_id'] = test_id
        span = (start, end)
        # 基线：在未变异的影子上跑，按精确身份缓存；顺序不影响结果
        key = (test_id, _file_digest(root, os.path.join(TESTS_REL, target_file)),
               rel, _file_digest(root, rel))
        row['cache_key'] = key
        if key not in baseline_cache:
            rc, out = run_exact(root, test_id, timeout)
            if rc is None:
                result = ('invalid', 'timeout', '基线超时')
            else:
                result = classify_run(rc, out, test_id, target_file, span)
            baseline_cache[key] = (result, out)
        (b_kind, b_code, b_detail), baseline = baseline_cache[key]
        row['baseline'] = {'kind': b_kind, 'reason_code': b_code, 'detail': b_detail,
                           'facts': baseline}
        if b_kind != 'passed':
            row.update({'verdict': 'invalid' if b_kind == 'invalid' else 'baseline-red', 'reason_code': b_code or 'baseline-red',
                        'detail': '基线用例本就不绿：%s' % b_detail})
            counts['invalid' if b_kind == 'invalid' else 'baseline_red'] += 1
            problems.append('%s#%d 基线用例就是红的：%s' % (demand, idx, b_detail))
            continue
        target, target_error = assertion_target(baseline, span, item.get('assertion'))
        row['target_assertion'] = target
        ok, why, snapshot = apply_mutation(root, item)
        if not ok:
            row.update({'verdict': 'stale', 'reason_code': 'stale', 'detail': why})
            counts['stale'] += 1
            problems.append('%s#%d %s' % (demand, idx, why))
            continue
        try:
            rc, out = run_exact(root, test_id, timeout)
            row['execution'] = out
            if rc is None:
                kind, code, detail = 'invalid', 'timeout', '变异后用例超时'
            else:
                kind, code, detail = classify_run(rc, out, test_id, target_file, span)
                if kind in ('assertion-failure', 'passed'):
                    if target_error:
                        kind, code, detail = ('invalid', target_error,
                                              '清单须以 assertion 指明唯一的测试断言源码')
                    elif out['assertions'] != baseline['assertions']:
                        kind, code, detail = 'invalid', 'test-changed', '测试断言与基准不一致'
                    elif kind == 'assertion-failure':
                        line = out['failures'][0]['frames'][-1]['line']
                        if not target['line'] <= line <= target['end']:
                            kind, code = 'invalid', 'non-target-assertion'
                expect = str(item.get('expect') or '').strip()
                if kind == 'assertion-failure' and expect and expect not in out['failures'][0]['exception']:
                    kind, code, detail = ('invalid', 'unexpected-assertion',
                                          '失败断言与清单期望不符：期望含「%s」，实际「%s」'
                                          % (expect, detail))
            if kind == 'assertion-failure':
                row.update({'verdict': 'killed', 'reason_code': '',
                            'failure': {'stage': 'assert', 'assertion': detail,
                                        'test_id': test_id}})
                counts['killed'] += 1
            elif kind == 'passed':
                row.update({'verdict': 'survived', 'reason_code': 'not-discriminating',
                            'detail': '改了 %s（%s），用例仍绿：该断言没在断言任何东西'
                                      % (rel, item.get('kind') or 'mutation')})
                counts['survived'] += 1
                problems.append('%s#%d 断言没杀死变异体：%s' % (demand, idx, row['detail']))
            else:
                row.update({'verdict': 'invalid', 'reason_code': code, 'detail': detail})
                counts['invalid'] += 1
                problems.append('%s#%d 变异后判无效（%s）：%s' % (demand, idx, code, detail))
        finally:
            if not restore(os.path.join(root, rel), snapshot):
                restore_failed = True
                row.update({'verdict': 'invalid', 'reason_code': 'restore-mismatch',
                            'detail': '还原后字节与快照不一致：原件可能已被污染，结果不可采信'})
                problems.append('%s#%d restore-mismatch：还原失败，停止写结果' % (demand, idx))
                break
    if restore_failed:
        counts['invalid'] += 1
        return {'demand': demand, 'rows': rows, 'counts': counts, 'problems': problems,
                'manifest_digest': canonical_digest({k: v for k, v in manifest.items() if k != '_path'}), 'tainted': True}
    return {'demand': demand, 'rows': rows, 'counts': counts, 'problems': problems,
            'manifest_digest': canonical_digest({k: v for k, v in manifest.items() if k != '_path'}), 'tainted': False}


def _file_digest(root, rel):
    path = os.path.join(root, rel)
    if not os.path.isfile(path):
        return 'missing'
    with open(path, 'rb') as fh:
        return sha_bytes(fh.read())


def load_manifests(mut_dir=MUT_DIR, only=None, sample=None):
    paths = sorted(glob.glob(os.path.join(mut_dir, '*.yaml')))
    docs = []
    for path in paths:
        doc = yaml.safe_load(io.open(path, encoding='utf-8').read()) or {}
        doc.setdefault('demand', os.path.basename(path)[:-5])
        doc['_path'] = path
        docs.append(doc)
    if only:
        docs = [d for d in docs if d.get('demand') == only]
    if sample is not None:
        docs = docs[:sample]
    return docs


def write_results(out, selection, stale, unrun):
    prev = {}
    if os.path.isfile(RESULTS):
        try:
            prev = json.load(io.open(RESULTS, encoding='utf-8')) or {}
        except ValueError:
            prev = {}
    old_demands = (prev.get('demands') or {}) if isinstance(prev, dict) else {}
    for name, row in old_demands.items():
        if name in out:
            if row.get('input_digest') == out[name]['input_digest']:
                continue
            reason = 'input-changed'
        else:
            reason = 'unrun' if name in unrun else 'deleted'
        stale.append({'demand': name, 'reason': reason,
                      'previous_digest': row.get('manifest_digest'),
                      'note': '输入变化或本轮未跑，不可沿用旧结论'})
    merged = {
        'schema': 2,
        'run': {'at': time.strftime('%Y-%m-%dT%H:%M:%S%z'), 'python': sys.version.split()[0],
                'selection': selection},
        'demands': out,
        'stale': stale,
        'unrun': unrun,
    }
    os.makedirs(os.path.dirname(RESULTS), exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf8', dir=os.path.dirname(RESULTS),
                                     delete=False) as tmp:
        json.dump(merged, tmp, ensure_ascii=False, indent=1)
    os.replace(tmp.name, RESULTS)
    return merged


def _selftest():
    """正反例自测：区分力足够杀、无关异常/语法错/非目标断言必须判无效。"""
    tmp = tempfile.mkdtemp(prefix='hive-mut-selftest-')
    root = os.path.join(tmp, 'repo')
    os.makedirs(os.path.join(root, 'ai_new', 'modules', 'demo', 'private'))
    os.makedirs(os.path.join(root, TESTS_REL))
    impl_rel = 'ai_new/modules/demo/private/_m.py'
    io.open(os.path.join(root, impl_rel), 'w', encoding='utf-8', newline='\n').write(
        'def answer():\n    return {"status": "ok", "extra": 1}\n')
    io.open(os.path.join(root, TESTS_REL, 'test_demo_selftest.py'), 'w', encoding='utf-8',
            newline='\n').write(
        'import sys\nfrom pathlib import Path\nimport unittest\n'
        'sys.path.insert(0, str(Path(__file__).resolve().parents[4]))\n'
        'from ai_new.modules.demo.private import _m\n\n'
        'class T(unittest.TestCase):\n'
        '    def test_status(self):\n'
        '        self.assertEqual(_m.answer()["status"], "ok")\n'
        '    def test_extra(self):\n'
        '        self.assertEqual(_m.answer()["extra"], 1)\n')
    ok = True

    def manifest(find, replace, test='test_demo_selftest.py::T::test_status', **kw):
        item = {'step': 'do[0]', 'kind': 'field', 'file': impl_rel, 'find': find,
                'replace': replace, 'test': test}
        item.update(kw)
        return {'demand': 'demo', 'mutants': [item]}

    good = check_manifest(root, manifest('"status": "ok"', '"status": "bad"'))
    if good['counts']['killed'] != 1:
        ok = False
        print('selftest-good FAIL：区分力足够的断言没计 killed %s' % good['problems'])
    else:
        print('selftest-good PASS：变异体被杀，记下失败断言与精确用例 id')

    bad = check_manifest(root, manifest('"extra": 1', '"extra": 2'))
    if bad['counts']['survived'] != 1:
        ok = False
        print('selftest-bad FAIL：无语义断言没判 survived %s' % bad['problems'])
    else:
        print('selftest-bad PASS：断言不区分变异体 → survived')

    non_target = check_manifest(root, manifest('"extra": 1', '"extra": 2',
                                               test='test_demo_selftest.py::T::test_status',
                                               expect='1 != 2'))
    if non_target['counts']['survived'] != 1:
        ok = False
        print('selftest-nontarget FAIL %s' % non_target['problems'])
    else:
        print('selftest-nontarget PASS：只动兄弟用例的字段 → 目标用例 survived（不被误计 killed）')

    err = check_manifest(root, manifest('return {"status": "ok", "extra": 1}',
                                        'raise RuntimeError("boom")'))
    if err['counts']['invalid'] != 1 or err['rows'][0]['reason_code'] != 'unexpected-exception':
        ok = False
        print('selftest-error FAIL：无关异常没判 invalid %s %s'
              % (err['counts'], err['rows'][0]['reason_code']))
    else:
        print('selftest-error PASS：无关 RuntimeError → invalid/unexpected-exception')

    syn = check_manifest(root, manifest('return {"status": "ok", "extra": 1}',
                                        'if :'))
    if syn['counts']['invalid'] != 1 or syn['rows'][0]['reason_code'] != 'syntax-error':
        ok = False
        print('selftest-syntax FAIL：语法错误没判 invalid %s' % syn['rows'][0]['reason_code'])
    else:
        print('selftest-syntax PASS：语法错误 → invalid/syntax-error')

    dup = check_manifest(root, manifest('test_status', 'test_extra'))
    if dup['rows'][0]['verdict'] != 'stale' or dup['counts']['invalid'] or dup['counts']['killed']:
        ok = False
        print('selftest-stale FAIL：匹配数不符没判 stale %s' % dup['rows'][0])
    else:
        print('selftest-stale PASS：匹配数不符 → stale（不猜替换哪一处）')

    # 还原：replace 文本原本就在文件里，也不许污染原件
    before = _file_digest(root, impl_rel)
    close = check_manifest(root, manifest('"extra": 1', '"status"'))
    after = _file_digest(root, impl_rel)
    if before != after:
        ok = False
        print('selftest-restore FAIL：还原后原件字节变了')
    else:
        print('selftest-restore PASS：替换文本原已存在，原件逐字不变（verdict=%s）'
              % close['rows'][0]['verdict'])

    shutil.rmtree(tmp, ignore_errors=True)
    print('selftest %s' % ('PASS' if ok else 'FAIL'))
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--demand', default=None)
    ap.add_argument('--sample', type=int, default=None)
    ap.add_argument('--all', action='store_true')
    ap.add_argument('--mut-dir', default=MUT_DIR)
    ap.add_argument('--root', default=None)
    ap.add_argument('--timeout', type=int, default=240)
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--selftest', action='store_true')
    args = ap.parse_args(argv)
    if args.selftest:
        return _selftest()

    src = args.root or ROOT
    manifests = load_manifests(args.mut_dir)
    ids = [d['demand'] for d in manifests]
    if len(set(ids)) != len(ids) or any(not x for x in ids):
        ap.error('清单 demand ID 重复或缺失')
    if args.sample is not None and args.sample <= 0:
        ap.error('--sample 必须是正数')
    docs = [d for d in manifests if not args.demand or d['demand'] == args.demand]
    if not args.all:
        docs = docs[:args.sample]
    payload = {'gate': 'mutation_discrimination', 'ok': False, 'exit': 2,
               'demands': {}, 'problems': [], 'stale': [], 'unrun': []}
    if not docs:
        payload['detail'] = '没有可跑的变异清单（%s）——无清单=无证据，判红' % args.mut_dir
        if args.json:
            print(json.dumps(payload, ensure_ascii=False, indent=1))
        else:
            print(payload['detail'])
        return 2
    root = shadow_copy(src)
    cache = {}
    total = {'killed': 0, 'survived': 0, 'invalid': 0, 'baseline_red': 0, 'stale': 0}
    out, tainted = {}, False
    try:
        for doc in docs:
            res = check_manifest(root, doc, args.timeout, cache)
            out[res['demand']] = {
                'manifest_digest': res['manifest_digest'], 'counts': res['counts'],
                'input_digest': canonical_digest([res['manifest_digest'],
                                                   [r.get('cache_key') for r in res['rows']]]),
                'rows': res['rows'], 'tainted': res.get('tainted', False),
            }
            for key in total:
                total[key] += res['counts'].get(key, 0)
            payload['problems'].extend(res['problems'])
            tainted = tainted or res.get('tainted', False)
            if not args.json:
                print('%-30s killed=%d survived=%d invalid=%d'
                      % (res['demand'], res['counts']['killed'],
                         res['counts']['survived'], res['counts']['invalid']))
                for item in res['problems']:
                    print('  RED %s' % item)
    finally:
        shutil.rmtree(os.path.dirname(root), ignore_errors=True)

    selection = {'mode': 'all' if args.all else ('sample' if args.sample else 'demand'),
                 'sampled': [d['demand'] for d in docs],
                 'population': len(ids),
                 'unrun_manifests': sorted(set(ids) - set(out))}
    payload['unrun'] = selection['unrun_manifests']
    if args.write and not tainted:
        merged = write_results(out, selection, payload['stale'], selection['unrun_manifests'])
        payload['stale'] = merged['stale']
    elif args.write and tainted:
        payload['detail'] = '还原失败：本轮结果不可采信，拒绝写入 results.json'

    valid = total['killed']
    if total['survived'] or total['baseline_red'] or total['stale']:
        code = 1
    elif total['invalid'] or not valid:
        code = 2
    else:
        code = 0
    payload.update({'demands': out, 'summary': dict(total, valid_detections=valid),
                    'selection': selection, 'ok': code == 0,
                    'reason_code': '' if code == 0 else ('violation' if code == 1
                                                         else 'invalid-check'),
                    'exit': code})
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=1))
    else:
        print('')
        print('变异判据：demands=%d killed=%d survived=%d invalid=%d' %
              (len(docs), total['killed'], total['survived'], total['invalid']))
        print('GATE %s' % ('FAIL' if code == 1 else ('INVALID' if code == 2 else 'PASS')))
    return code


if __name__ == '__main__':
    sys.exit(main())
