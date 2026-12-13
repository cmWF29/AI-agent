# -*- coding: utf-8 -*-
"""提示词语义闸：进入上下文的通道必须是可证伪的，否则就是噪音。

判红形状（对应 docs/prompt-contract.md 第二~六节）：
  PS-01 运行时错误码没有 hint          —— 调用方拿到 code 也不知道下一步做什么
  PS-02 需求 what 空 / 纯计数           —— 任务输入没有可证伪的语义
  PS-03 门禁输出只有哈希/计数、没有 fix —— AI 唯一能做的动作是猜或改哈希
  PS-04 压缩模板缺"决策/否决"字段       —— 压缩只留结论不留决策，下一轮重复劳动

棘轮：scripts/prompt-semantics-baseline.yaml 记三项存量，只许降；`--strict` 要求全 0。
每条红都带六字段诊断（scripts/lib/diagnostics.py）。

用法：python scripts/gate_prompt_semantics.py [--root DIR] [--strict] [--write-baseline] [--selftest]
"""
from __future__ import annotations

import argparse
import ast
import glob
import io
import json
import os
import re
import shutil
import sys
import tempfile

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib.diagnostics import Diagnostic, emit, where  # noqa: E402

BASE = os.path.join(ROOT, 'scripts', 'prompt-semantics-baseline.yaml')
DEM = os.path.join('ai_new', 'modules', 'agent_common', 'demand_engine', 'data', 'demands')
NUM_ONLY = re.compile(r'^\s*[0-9]+\s*$')


def scan_errcodes(root):
    """PS-01：`code="x"` 必须同时给 `hint="..."`（可执行的下一步）。"""
    hits = []
    for path in glob.glob(os.path.join(root, 'ai_new', 'modules', '**', '*.py'), recursive=True):
        if '__pycache__' in path or os.sep + 'data' + os.sep in path:
            continue
        try:
            tree = ast.parse(io.open(path, encoding='utf-8', errors='ignore').read())
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            kws = {kw.arg for kw in node.keywords or []}
            code = None
            for kw in node.keywords or []:
                if kw.arg == 'code' and isinstance(kw.value, ast.Constant):
                    code = kw.value.value
            if code and 'hint' not in kws:
                hits.append((os.path.relpath(path, root).replace('\\', '/'), node.lineno, str(code)))
    return hits


def scan_what(root):
    """PS-02：需求 what 必须有 claim 且不是纯数字/纯计数。"""
    hits = []
    for path in glob.glob(os.path.join(root, DEM, '*.yaml')):
        rec = yaml.safe_load(io.open(path, encoding='utf-8').read()) or {}
        if rec.get('enabled', True) is False:
            continue
        what = rec.get('what') if isinstance(rec.get('what'), dict) else {}
        claim = str(what.get('claim') or '').strip()
        did = os.path.basename(path)[:-5]
        if not claim:
            hits.append((os.path.relpath(path, root).replace('\\', '/'), did, 'what.claim 为空'))
        elif NUM_ONLY.match(claim):
            hits.append((os.path.relpath(path, root).replace('\\', '/'), did, 'what.claim 只有计数'))
    return hits


def scan_gate_output(root):
    """PS-03：门禁脚本的红态不许只有哈希/计数（打印里出现 sig/hash 而无 fix/修/forbid）。"""
    hits = []
    for path in glob.glob(os.path.join(root, 'scripts', 'gate_*.py')):
        src = io.open(path, encoding='utf-8', errors='ignore').read()
        if not re.search(r'sig=|现算|sha256|哈希', src):
            continue
        if re.search(r'fix|修|forbid|禁止', src):
            continue
        name = os.path.basename(path)
        hits.append((os.path.relpath(path, root).replace('\\', '/'), name))
    return hits


def scan_compress(root):
    """PS-04：压缩/摘要模板必须写清"保留决策与被否决方案"。"""
    hits = []
    for path in glob.glob(os.path.join(root, 'ai_new', 'modules', '**', 'data', '*.yaml'),
                          recursive=True):
        try:
            text = io.open(path, encoding='utf-8', errors='ignore').read()
        except OSError:
            continue
        if '压缩' not in text and 'compact' not in text.lower():
            continue
        if '决策' in text and '否决' in text:
            continue
        hits.append(os.path.relpath(path, root).replace('\\', '/'))
    return hits


def collect(root):
    err = scan_errcodes(root)
    what = scan_what(root)
    gates = scan_gate_output(root)
    comp = scan_compress(root)
    return {'errcode_no_hint': err, 'what_vague': what, 'gate_hash_only': gates,
            'compress_no_decision': comp}


def to_diags(data, root):
    diags = []
    if data['errcode_no_hint']:
        sample = data['errcode_no_hint']
        diags.append(Diagnostic(
            'PS-01 错误码缺 hint：code 只是标识，调用方需要"下一步做什么"',
            '%s:%d:1 %s' % (sample[0][0], sample[0][1], sample[0][2]),
            {'code': sample[0][2], 'hint': '可执行的下一步（改哪个文件/登记哪段/跑哪条命令）'},
            {'items': [{'file': f, 'line': l, 'code': c} for f, l, c in sample],
             'counts': {'codes_without_hint': len(sample)}},
            fix='raise ApiError("…", code="%s", hint="把 X 登记到 Y，或跑 Z 命令")；'
                'hint 写清改哪个文件哪一段' % sample[0][2],
            forbidden_fix='把 hint 写成"请检查参数"这类空话；删掉 code 只留文案',
            why='没有 hint 的错误码在上下文里等于"出错了，自己猜"，模型只能读源码或乱改'))
    if data['what_vague']:
        f, did, why = data['what_vague'][0]
        diags.append(Diagnostic(
            'PS-02 需求 what 无可证伪语义：任务输入说不清"什么算做到"',
            '%s:1:1 %s' % (f, did),
            {'what.claim': '一句话说明做什么、什么算做到、什么算没做到'},
            {'items': [{'demand': d, 'reason': r} for _, d, r in data['what_vague']],
             'counts': {'vague': len(data['what_vague'])}},
            fix='在需求 yaml 的 what.claim 写清承诺与边界（做不到时的表现），再补 expect',
            forbidden_fix='把数字当 claim；把实现细节（函数名/字段名）当 what；'
                          '删掉需求或答案让它不计入；放宽判据',
            why='what 无语义时，后面的 do/expect 只能靠猜，断言也会退化成"跑通就行"'))
    if data['gate_hash_only']:
        f, name = data['gate_hash_only'][0]
        diags.append(Diagnostic(
            'PS-03 门禁红态只有哈希/计数、没有 fix：AI 只能猜或改哈希',
            '%s:1:1 %s' % (f, name),
            {'output': 'rule/where/expected/actual/fix/forbidden/why 六字段'},
            {'files': [n for _, n in data['gate_hash_only']],
             'counts': {'hash_only_gates': len(data['gate_hash_only'])}},
            fix='改用 scripts/lib/diagnostics.py 的 Diagnostic 输出六字段；'
                'actual 必须是结构化集合差（missing/unexpected），不是两个哈希',
            forbidden_fix='只补一句"请重新生成"；保留哈希并加一行 fix 文字；'
                          '把哈希包一层"更高精度"的哈希；放宽判据',
            why='红态不可执行时，唯一可行的动作是改哈希骗过去，闸等于没有'))
    if data['compress_no_decision']:
        f = data['compress_no_decision'][0]
        diags.append(Diagnostic(
            'PS-04 压缩模板缺"决策/被否决方案"：压缩会把判断力压没',
            '%s:1:1 compact' % f,
            {'keys': ['决策', '否决']},
            {'files': data['compress_no_decision'],
             'counts': {'templates': len(data['compress_no_decision'])}},
            fix='在模板里加"已做出的决策（含理由）"与"被否决的方案（含否决理由）"两段',
            forbidden_fix='压缩只保留结论；把否决方案当噪音删掉',
            why='丢决策=下一轮重新讨论；丢否决方案=反复走死路；'
                '这正是"压缩省了 token、却让 agent 变笨"的根源'))
    return diags


def _selftest():
    tmp = tempfile.mkdtemp(prefix='hive-prompt-selftest-')
    root = os.path.join(tmp, 'repo')
    os.makedirs(os.path.join(root, 'ai_new', 'modules', 'agent', 'demo', 'private'))
    os.makedirs(os.path.join(root, DEM))
    os.makedirs(os.path.join(root, 'scripts'))
    io.open(os.path.join(root, 'ai_new/modules/agent/demo/private/_p.py'), 'w',
            encoding='utf-8').write(
        'def f(ctx):\n    raise ctx.ApiError("x", code="demo_bad")\n')
    io.open(os.path.join(root, DEM, 'demo.yaml'), 'w', encoding='utf-8').write(
        yaml.safe_dump({'id': 'demo', 'what': {'claim': '204'}}, allow_unicode=True))
    io.open(os.path.join(root, 'scripts', 'gate_bad.py'), 'w', encoding='utf-8').write(
        'print("sig=%s 现算=%s" % (1, 2))\n')
    data = collect(root)
    ok = True
    if not data['errcode_no_hint']:
        ok = False
        print('selftest-PS01 FAIL：缺 hint 没被判红')
    if not data['what_vague']:
        ok = False
        print('selftest-PS02 FAIL：纯计数 claim 没被判红')
    if not data['gate_hash_only']:
        ok = False
        print('selftest-PS03 FAIL：纯哈希输出没被判红')
    diags = to_diags(data, root)
    if any(d.missing_fields() for d in diags):
        ok = False
        print('selftest-schema FAIL：%s' % [d.missing_fields() for d in diags])
    if ok:
        print('selftest PASS：PS-01/02/03 反例判红，且六字段齐全')
    shutil.rmtree(tmp, ignore_errors=True)
    print('selftest %s' % ('PASS' if ok else 'FAIL'))
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default=ROOT)
    ap.add_argument('--strict', action='store_true')
    ap.add_argument('--write-baseline', action='store_true')
    ap.add_argument('--selftest', action='store_true')
    args = ap.parse_args(argv)
    if args.selftest:
        return _selftest()
    data = collect(args.root)
    counts = {'errcode_no_hint': len(data['errcode_no_hint']),
              'what_vague': len(data['what_vague']),
              'gate_hash_only': len(data['gate_hash_only']),
              'compress_no_decision': len(data['compress_no_decision'])}
    print('提示词通道：errcode缺hint=%d what无语义=%d 门禁纯哈希=%d 压缩缺决策=%d'
          % (counts['errcode_no_hint'], counts['what_vague'],
             counts['gate_hash_only'], counts['compress_no_decision']))
    if args.write_baseline:
        io.open(BASE, 'w', encoding='utf-8', newline='\n').write(yaml.safe_dump(
            {'note': '提示词语义存量：只许降；--strict 要求全 0。', 'counts': counts},
            allow_unicode=True, sort_keys=False))
        print('wrote %s' % BASE)
        return 0
    diags = to_diags(data, args.root)
    if not args.strict and diags:
        base = {}
        if os.path.isfile(BASE):
            base = (yaml.safe_load(io.open(BASE, encoding='utf-8').read()) or {}).get('counts') or {}
        grew = [k for k in counts if counts[k] > int(base.get(k) or 0)]
        if not grew and base:
            print('棘轮：存量未上涨（基线 %s）' % base)
            return emit([])
        diags.append(Diagnostic(
            'PS-05 提示词语义存量回涨：棘轮只许降',
            'scripts/prompt-semantics-baseline.yaml:1:1 baseline',
            {'counts': base or '存在'},
            {'counts': counts, 'grew': grew},
            fix='按上面每条 fix 改；改完 --write-baseline 下移基线',
            forbidden_fix='抬高基线；把 --strict 关掉',
            why='回涨说明新代码又在往上下文里塞哈希/空话，治理会前功尽弃'))
    return emit(diags)


if __name__ == '__main__':
    sys.exit(main())