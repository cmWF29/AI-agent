# -*- coding: utf-8 -*-
"""分岗输入包：给答题岗的只能是"承诺 + 题面 + 有效决定 + 事实"，不能带答案。

审计 A 节：澄清 agent 的回答被原样当作实现与判据依据，于是一条错判据自我复述三遍
就成了"三方一致"。本模块把输入包的内容写死成白名单，并把"同轮答案/其他需求答案/
已撤销决定"显式列进 forbidden——只在文档里写隔离不算隔离，得能被机器核对。

回执校验同样落在这里：回执必须携带输入包摘要 packet_digest，摘要对不上即 unverifiable。
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import yaml
import pairing  # noqa: E402
import semantic_verdict  # noqa: E402

VISIBLE = ('demand', 'promise', 'questions', 'decisions', 'facts', 'forbidden', 'packet_digest')
HIDDEN = ('answers', 'gaps', 'spec-out', 'same_round_answers', 'other_demands_answers')


def _gate(root):
    import importlib.util
    path = os.path.join(str(root), 'scripts', 'gate_demand_qa.py')
    spec = importlib.util.spec_from_file_location('gate_demand_qa', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _digest(obj):
    raw = json.dumps(obj, ensure_ascii=False, sort_keys=True).encode('utf-8')
    return hashlib.sha256(raw).hexdigest()[:16]


def build(root, did, same_round=(), bank=None, decisions=None):
    """构造一条需求的答题输入包。same_round 是本轮刚被写回答案的需求 id 列表。"""
    gate = _gate(root)
    bank = bank if bank is not None else pairing.load_bank(root)
    descisions = decisions if decisions is not None else semantic_verdict.load_decisions(root)
    path = os.path.join(str(root), 'ai_new/modules/agent_common/demand_engine',
                        'data', 'demands', did + '.yaml')
    rec = gate.load_record(path)
    rows = pairing.pairs(rec, bank, gate)
    by_id = {str(q.get('id')): q for q in bank}
    questions = []
    for row in rows:
        if not row['included']:
            continue
        q = by_id[row['qid']]
        questions.append({'id': row['qid'], 'ask': q.get('ask'),
                          'answer_shape': q.get('answer_shape') or q.get('shape'),
                          'version': row['version'], 'layer': row['layer']})
    original = yaml.safe_load(io.open(path, encoding='utf8'))
    promise = {k: original[k] for k in ('id', 'title', 'what', 'inherit') if k in original}
    if 'what' not in original:
        promise['description'] = original.get('description')
        promise['promise'] = (original.get('expect') or {}).get('promise')
    promise['inherited'] = [{'id': d['id'], 'what': d.get('what')} for d in rec.get('inherited', [])]
    effective = [{'id': d['id'], 'title': d['title'], 'status': d['status'], 'body': d['body']}
                 for d in descisions if d.get('effective')]
    history = [{'id': d['id'], 'title': d['title'], 'status': d['status'],
                'use': '仅作历史，不得作为判据依据'}
               for d in descisions if not d.get('effective')]
    packet = {
        'demand': did,
        'promise': promise,
        'questions': questions,
        'decisions': {'effective': effective, 'history': history},
        'facts': {'scope_files': sorted(semantic_verdict.scope_files(rec, root)),
                  'need': len(questions)},
        'forbidden': {
            'other_demands_answers': '禁止读取其他需求的 answers/gaps',
            'same_round_answers': list(same_round),
            'revoked_decisions': [d['id'] for d in history],
        },
    }
    packet['packet_digest'] = _digest({k: v for k, v in packet.items()})
    return packet


def check(packet, same_round=()):
    """核对包内没有答案泄漏。返回违规描述列表，空列表=干净。"""
    bad = []

    def scan(node, path):
        if isinstance(node, dict):
            for key, val in node.items():
                if key in ('answers', 'gaps'):
                    bad.append('%s.%s：输入包含答案段' % (path, key))
                scan(val, path + '.' + str(key))
        elif isinstance(node, list):
            for i, item in enumerate(node):
                scan(item, '%s[%d]' % (path, i))

    scan(packet, 'packet')
    # 只查正文，forbidden 里列出"禁止读哪几条"是元信息，不算泄漏
    body = {k: v for k, v in packet.items() if k != 'forbidden'}
    text = json.dumps(body, ensure_ascii=False)
    for did in same_round:
        if did in text:
            bad.append('同轮需求 %s 出现在输入包里' % did)
    if packet.get('packet_digest') != _digest({k: v for k, v in packet.items() if k != 'packet_digest'}):
        bad.append('输入包内容已变化')
    for key in packet:
        if key not in VISIBLE:
            bad.append('未列入白名单的键 %s' % key)
    return bad


def check_receipt(receipt, packet, role):
    """独立回执校验：摘要必须与发出去的包一致，且不是实现岗自证。"""
    problems = []
    if not isinstance(receipt, dict):
        return ['回执不是对象']
    if receipt.get('packet_digest') != packet.get('packet_digest'):
        problems.append('回执摘要 %s 与输入包 %s 不一致（unverifiable）'
                        % (receipt.get('packet_digest'), packet.get('packet_digest')))
    if str(receipt.get('role') or '') == 'implement':
        problems.append('实现岗自证不算独立验收')
    if role and receipt.get('role') != role:
        problems.append('回执岗位 %s 与要求 %s 不符' % (receipt.get('role'), role))
    return problems


def render_md(packet):
    lines = ['# 输入包：%s' % packet['demand'],
             '', '包摘要：`%s`（回执必须带同一个摘要）' % packet['packet_digest'],
             '', '## 对外承诺（不含答案）', '```yaml']
    import yaml
    lines.append(yaml.safe_dump(packet['promise'], allow_unicode=True, sort_keys=False).rstrip())
    lines += ['```', '', '## 要答的题（%d 道，均带题面版本）' % len(packet['questions'])]
    for q in packet['questions']:
        lines.append('- `%s`（v%s）%s' % (q['id'], q['version'], q['ask']))
    lines += ['', '## 有效决定（可作依据）']
    for d in packet['decisions']['effective']:
        lines.append('- %s %s（%s）' % (d['id'], d['title'], d['status']))
        lines.append(d['body'])
    if packet['decisions']['history']:
        lines += ['', '## 历史决定（只读，不得作为依据）']
        for d in packet['decisions']['history']:
            lines.append('- %s %s（%s）' % (d['id'], d['title'], d['status']))
    lines += ['', '## 禁止输入']
    for key, val in packet['forbidden'].items():
        lines.append('- %s：%s' % (key, val))
    return '\n'.join(lines) + '\n'


def selftest():
    ok = True
    with tempfile.TemporaryDirectory(prefix='d10-packet-') as td:
        root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
        real = os.path.join(root, 'ai_new/modules/agent_common/demand_engine/data/demands')
        did = 'artifacts-read'
        if not os.path.isfile(os.path.join(real, did + '.yaml')):
            print('selftest-skip 找不到样例需求')
            return 0
        import shutil
        tmp = os.path.join(td, 'repo')
        shutil.copytree(os.path.join(root, 'scripts'), os.path.join(tmp, 'scripts'))
        os.makedirs(os.path.join(tmp, 'docs'))
        shutil.copytree(os.path.join(root, 'docs', 'adr'), os.path.join(tmp, 'docs', 'adr'))
        shutil.copy(os.path.join(root, 'docs', 'demand-question-bank.yaml'),
                    os.path.join(tmp, 'docs', 'demand-question-bank.yaml'))
        shutil.copytree(os.path.join(root, 'ai_new', 'modules'),
                        os.path.join(tmp, 'ai_new', 'modules'),
                        ignore=shutil.ignore_patterns('*.pyc', '__pycache__'))
        packet = build(tmp, did, same_round=['other-demand'])
        leaks = check(packet, ['other-demand'])
        ok &= not leaks
        print('selftest-clean %s：%d 道题、无答案泄漏 %s'
              % ('PASS' if not leaks else 'FAIL', len(packet['questions']), leaks))
        bad = check(dict(packet, answers={'x': 1}))
        ok &= bool(bad)
        print('selftest-leak %s：塞进 answers 会被抓 %s'
              % ('PASS' if bad else 'FAIL', bad[:1]))
        good = {'role': 'verify', 'packet_digest': packet['packet_digest']}
        ok &= not check_receipt(good, packet, 'verify')
        print('selftest-receipt %s：摘要一致通过' % ('PASS' if not check_receipt(
            good, packet, 'verify') else 'FAIL'))
        stale = {'role': 'verify', 'packet_digest': 'deadbeef'}
        ok &= bool(check_receipt(stale, packet, 'verify'))
        print('selftest-stale %s：摘要不符拒收' % ('PASS' if check_receipt(
            stale, packet, 'verify') else 'FAIL'))
        md = render_md(packet)
        ok &= '包摘要' in md
        print('selftest-render %s：md 渲染 %d 字节' % ('PASS' if '包摘要' in md else 'FAIL', len(md)))
    return 0 if ok else 1


def main(argv):
    argv = list(argv)
    did = None
    out = None
    md = False
    same = []
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg == '--selftest':
            return selftest()
        if arg == '--json':
            pass
        elif arg == '--md':
            md = True
        elif arg == '--demand':
            i += 1
            did = argv[i]
        elif arg == '--out':
            i += 1
            out = argv[i]
        elif arg == '--same-round':
            i += 1
            same.append(argv[i])
        i += 1
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
    if not did:
        print(__doc__)
        return 2
    packet = build(root, did, same)
    leaks = check(packet, same)
    if leaks:
        print('输入包泄漏：%s' % leaks, file=sys.stderr)
        return 1
    text = render_md(packet) if md else json.dumps(packet, ensure_ascii=False, indent=1)
    if out:
        io.open(out, 'w', encoding='utf-8', newline='\n').write(text + '\n')
        print('写入 %s' % out)
    else:
        print(text)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
