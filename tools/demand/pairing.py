# -*- coding: utf-8 -*-
"""配对与回执的唯一计算处：题×需求这一对为什么进/不进本轮，以及旧回执还能不能算数。

为什么单独一层：旧实现里调度（fresh_queue）、展示（demand_questions）、门禁
（gate_demand_qa）各自展开题库，三处对"这道题要不要答"的判断并不一致；更糟的是
`need` 只看 applies/layer/followup，**不看题目状态**——退休题照样欠答（审计 A 节
"active 和 retired 均进入 need"）。

本模块只做机械计算（§8.5：脚本只做无语义的事）：
- `pairs()` 给出每一对的去留与排除理由（status / applies / layer / followup）；
- inputs_digest() 绑定题目、正文、继承、有效决定、规则与模板；
- reconcile() 同时检查调度端独立派单、回执、时间、真实产物、证据与输入版本。
调度端掌管 dispatch 目录，答复岗仅写 spec-out。done 只表示结构回查完成。

适用性谓词本身仍由门禁（scripts/gate_demand_qa.py）提供：本模块不复制语义判断，
只统一"哪些对被纳入"和"旧结果何时失效"。
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
import tempfile
import uuid
from pathlib import Path

import yaml

DEFAULT_STATUS = 'active'


def _norm(obj):
    """把键统一成字符串：YAML 会把 `on:` 解析成布尔 True，混进键里就无法排序。"""
    if isinstance(obj, dict):
        return {str(key): _norm(val) for key, val in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_norm(item) for item in obj]
    return obj


def canon(obj):
    return json.dumps(_norm(obj), ensure_ascii=False, sort_keys=True,
                      separators=(',', ':'), default=str)


def sha(obj):
    return hashlib.sha256(canon(obj).encode('utf-8')).hexdigest()[:16]


def load_bank(root):
    path = os.path.join(str(root), 'docs', 'demand-question-bank.yaml')
    doc = yaml.safe_load(open(path, encoding='utf-8').read()) or {}
    return doc.get('questions') or doc.get('bank') or []


def question_version(q):
    """题目版本：题面、要答成、适用条件、层级、状态。改一个字就算新版本。"""
    return sha(q)


def pairs(rec, bank, rules):
    """展开一对一的配对记录。返回 [{qid, included, exclusion, layer, version}]。

    exclusion 取值：'' / 'status:retired' / 'status:其他' / 'applies:false' /
    'layer:<层>' / 'followup:false'。每个排除都能被单独追到，不允许静默剪枝。
    """
    rs = rules.routes(rec.get('do'))
    body = rules.demand_body_text(rec)
    layers = rules.demand_layers(rec, rs)
    answers = rec.get('answers') or {}
    rows = []
    for q in bank:
        qid = str(q.get('id') or '').strip()
        if not qid:
            continue
        status = str(q.get('status') or DEFAULT_STATUS)
        exclusion = ''
        if status != DEFAULT_STATUS:
            exclusion = 'status:%s' % status
        elif not (q.get('base') or rules.applies(q, rec, rs, body)):
            exclusion = 'applies:false'
        elif not rules.in_layer(q, layers):
            exclusion = 'layer:%s' % ','.join(sorted(set(q.get('layer') or ['common'])
                                                     - layers))
        elif not rules.followup_active(q, answers):
            exclusion = 'followup:false'
        rows.append({
            'qid': qid,
            'included': not exclusion,
            'exclusion': exclusion,
            'layer': sorted(q.get('layer') or ['common']),
            'version': question_version(q),
        })
    return rows


def need_ids(rec, bank, rules):
    return [row['qid'] for row in pairs(rec, bank, rules) if row['included']]


def excluded(rec, bank, rules):
    return {row['qid']: row['exclusion'] for row in pairs(rec, bank, rules)
            if not row['included']}


def _inherit_digest(rec):
    items = []
    for row in rec.get('inherited') or []:
        if isinstance(row, dict):
            items.append({'id': row.get('id'), 'what': row.get('what')})
    return sha(items)


def decision_inputs(rec, root):
    refs = set()
    for key in ('decisions', 'applies_decisions'):
        rows = rec.get(key) or []
        for item in rows if isinstance(rows, list) else [rows]:
            refs.add(str(item.get('id') if isinstance(item, dict) else item))
    if not refs:
        return {}
    import semantic_verdict
    index = {d['id']: d for d in semantic_verdict.load_decisions(root)}
    return {ref: {k: index[ref].get(k) for k in ('title', 'body', 'status', 'effective', 'revoked')}
            if ref in index else None for ref in sorted(refs)}


def inputs_digest(rec, bank, rules):
    """只追踪适用题、正文、继承、引用决定及本轮规则与岗位模板。"""
    rows = pairs(rec, bank, rules)
    root = Path(rules.ROOT)
    contract = {}
    for path in [root / 'scripts/gate_demand_qa.py', root / 'tools/demand/pairing.py',
                 *sorted((root / 'tools/demand/templates/clarify').glob('*.md'))]:
        if path.is_file():
            contract[path.relative_to(root).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return {'questions': sha([(r['qid'], r['version']) for r in rows if r['included']]),
            'demand': sha({k: v for k, v in rec.items()
                           if k not in ('answers', 'gaps', 'inherited', 'decisions', 'applies_decisions')}),
            'inherit': _inherit_digest(rec), 'decisions': sha(decision_inputs(rec, root)),
            'rules': sha(contract)}


def dispatch_path(ai_root, did):
    if not re.fullmatch(r'[A-Za-z0-9_-]+', did):
        raise ValueError('无效需求 ID')
    return Path(ai_root) / 'dispatch' / (did + '.json')


def save(path, data):
    """调度端单写，临时文件与目标同目录，避免中断产生半份 JSON。"""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False, mode='w', encoding='utf8') as tmp:
        json.dump(data, tmp, ensure_ascii=False, indent=1)
    os.replace(tmp.name, path)


def issue(row, ai_root):
    did = row['demand']
    now = time.time()
    dispatch = {'id': uuid.uuid4().hex, 'demand': did, 'inputs': row['inputs'],
                'issued': now, 'expires': now + 86400, 'source': 'spec-out/%s.json' % did}
    path = dispatch_path(ai_root, did)
    if path.exists():
        old = json.loads(path.read_text(encoding='utf8'))
        if not re.fullmatch(r'[0-9a-f]{32}', old.get('id', '')):
            raise ValueError('旧派单 ID 格式无效，保留原件')
        save(path.parent / 'history' / (old['id'] + '.json'), old)
    save(path, dispatch)
    if row.get('receipt'):
        row.setdefault('history', []).append({'from': row['status'], 'to': 'running',
                                              'why': 'reissued', 'receipt': row['receipt']})
    row.update(status='running', receipt=None, provenance='', receipt_state='missing',
               dispatch_id=dispatch['id'], receipt_changed=[])
    row.pop('reopen_reason', None)
    return dispatch


def validate(row, root, ai_root, accepting=False):
    """派单目录独立于答复和队列。只有派单端可登记通过回查的产物摘要。"""
    import verify_spec_out
    did = row['demand']
    current = row['inputs']
    receipt = row.get('receipt')
    if not accepting:
        if not receipt:
            return 'missing', ['receipt']
        if not isinstance(receipt, dict) or not isinstance(receipt.get('inputs'), dict):
            return 'unverifiable', ['inputs']
        changed = sorted(k for k in current if receipt['inputs'].get(k) != current[k])
        if changed:
            return 'stale', changed
    path = dispatch_path(ai_root, did)
    if not path.is_file() or path.resolve() != path.absolute():
        return 'unverifiable', ['unissued']
    dispatch = json.loads(path.read_text(encoding='utf8'))
    expected = 'spec-out/%s.json' % did
    source = Path(ai_root) / expected
    if (not dispatch.get('id') or dispatch['id'] != row.get('dispatch_id')
            or dispatch['demand'] != did or dispatch['source'] != expected):
        return 'unverifiable', ['dispatch']
    if dispatch['inputs'] != current:
        return 'stale', ['inputs']
    now = time.time()
    if not dispatch['issued'] <= now < dispatch['expires'] <= dispatch['issued'] + 86400:
        return 'expired', ['time']
    if not source.is_file() or source.resolve() != source.absolute():
        return 'unverifiable', ['source']
    raw = source.read_bytes()
    data = json.loads(raw)
    if (data.get('demand') != did or data.get('dispatch_id') != dispatch['id']
            or data.get('inputs') != current):
        return 'unverifiable', ['output-binding']
    digest = hashlib.sha256(raw).hexdigest()
    previous = dispatch.get('receipt')
    if not accepting or previous:
        if (not previous or previous != receipt or previous.get('source') != expected
                or previous.get('output_sha256') != digest or previous.get('dispatch_id') != dispatch['id']
                or not dispatch['issued'] <= previous['at'] <= now):
            return 'unverifiable', ['receipt-binding']
    issues, _, stat = verify_spec_out.check(did, Path(root), Path(ai_root))
    if issues or source.read_bytes() != raw or json.loads(path.read_text(encoding='utf8')) != dispatch:
        return 'unverifiable', ['verify-failed', *issues[:3]]
    if accepting and not previous:
        receipt = {'dispatch_id': dispatch['id'], 'source': expected, 'inputs': current,
                   'output_sha256': digest, 'at': now, 'stat': stat}
        dispatch['receipt'] = receipt
        save(path, dispatch)
        row.update(receipt=receipt, provenance=expected)
    return 'valid', []


def reconcile(row, root, ai_root, accepting=False):
    try:
        state, changed = validate(row, root, ai_root, accepting)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, yaml.YAMLError) as exc:
        state, changed = 'unverifiable', ['invalid-data', str(exc)]
    row.update(receipt_state=state, receipt_changed=changed)
    if state == 'valid':
        row.update(status='done')
        row.pop('reopen_reason', None)
    elif row.get('status') in ('done', 'running') or accepting:
        target = 'reopened' if row.get('status') in ('done', 'reopened') else 'pending'
        row.setdefault('history', []).append({'from': row['status'], 'to': target,
                                              'why': state, 'changed': changed,
                                              'receipt': row.get('receipt')})
        row.update(status=target, reopen_reason='%s:%s' % (state, ','.join(changed)))
    return state == 'valid'
