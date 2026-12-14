# -*- coding: utf-8 -*-
"""Assess semantic validity using independent evidence and counterexamples.

gate_demand_qa checks answer values and anchor resolution. Audit A found that requiring
and forbidding reuse for the same promise both scored answered 75/75. Structural checks
alone cannot establish whether the criterion reflects the promise.

Check four requirements for semantic acceptance.
  1. Require a verify/adjudicate receipt independent of the implementer.
  2. Cite the decision or original promise.
  3. Supply concrete positive and negative cases that distinguish opposite behaviors.
  4. Give invalidation conditions in recheck_if.
Handle two additional cases.
  - Reject a revoked basis. Revoked decisions have historical value only.
  - Leave a resolvable quote outside the requirement scope pending until a reviewer
    determines whether the quoted text has the same meaning.

States are semantic-pass / pending-adjudication / rejected / exempt.
"""
from __future__ import annotations

import glob
import os

from pathlib import Path
import review_proof as proof

ROLE_OK = ('verify', 'adjudicate')


def scope_files(rec, root):
    """Scope covers the facade and private/*.py of first-level modules called by the do tree."""
    mods = set()

    def walk(node):
        if isinstance(node, dict):
            for key in ('call', 'send'):
                val = node.get(key)
                if isinstance(val, str) and val.strip():
                    mods.add(val.split('.')[0].strip())
            for val in node.values():
                walk(val)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(rec.get('do'))
    out = set()
    for mod in sorted(mods):
        for group in ('agent', 'agent_common'):
            folder = os.path.join(str(root), 'ai_new', 'modules', group, mod)
            if not os.path.isdir(folder):
                continue
            init = os.path.join(folder, '__init__.py')
            if os.path.isfile(init):
                out.add(os.path.relpath(init, str(root)).replace('\\', '/'))
            for name in sorted(os.listdir(os.path.join(folder, 'private'))
                               if os.path.isdir(os.path.join(folder, 'private')) else []):
                if name.endswith('.py'):
                    out.add(('ai_new/modules/%s/%s/private/%s' % (group, mod, name)))
    return out


def load_decisions(root):
    """Read status from the sole index in docs/adr/README.md and impact from the body.
    Mark withdrawn or superseded decisions as revoked."""
    index = {}
    readme = os.path.join(str(root), 'docs', 'adr', 'README.md')
    if os.path.isfile(readme):
        with open(readme, encoding='utf-8', errors='ignore') as fh:
            for line in fh:
                cells = [c.strip() for c in line.strip().strip('|').split('|')]
                if len(cells) >= 3 and cells[0].isdigit():
                    index[cells[0]] = (cells[1], cells[2])
    out = []
    for path in sorted(glob.glob(os.path.join(str(root), 'docs', 'adr', '[0-9]*.md'))):
        name = os.path.basename(path)
        number = name.split('-', 1)[0]
        scope = ''
        title = ''
        body_status = ''
        with open(path, encoding='utf-8', errors='ignore') as fh:
            for _ in range(30):
                line = fh.readline()
                if not line:
                    break
                text = line.replace("**", "").strip().lstrip("-*").strip()
                if text.startswith('#') and not title:
                    title = text.lstrip('#').strip()
                if text.startswith(('状态：', '状态:')):
                    body_status = text.split('：', 1)[-1].split(':', 1)[-1].strip()
                if text.startswith(('影响面：', '影响面:')):
                    scope = text.split('：', 1)[-1].split(':', 1)[-1].strip()
        idx_title, idx_status = index.get(number, ('', ''))
        status = idx_status or body_status or '未标注'
        revoked = any(word in status + body_status for word in ('撤销', '废止', '被取代', '弃用', 'superseded', 'revoked'))
        revoked |= '被' in body_status and '取代' in body_status
        out.append({'body': Path(path).read_text(encoding='utf8'), 'id': 'ADR-%s'  % number, 'file': path,
                    'title': idx_title or title, 'status': status,
                    'body_status': body_status, 'scope': scope, 'revoked': revoked,
                    'effective': (not revoked) and any(
                        status.startswith(word) for word in ('已采纳', 'accepted', '生效', '已生效'))})
    return out


def _missing_receipt_fields(receipt):
    need = []
    if str(receipt.get('role') or '') not in ROLE_OK:
        need.append('Require verify/adjudicate independently of the implementer')
    if not str(receipt.get('basis') or '').strip():
        need.append('Missing decision ID or original promise')
    scenario = receipt.get('scenario') or {}
    true_case = str(scenario.get('true') or '').strip() if isinstance(scenario, dict) else ''
    false_case = str(scenario.get('false') or '').strip() if isinstance(scenario, dict) else ''
    if not true_case or not false_case:
        need.append('Provide concrete positive and negative scenarios')
    elif true_case == false_case:
        need.append('Identical scenarios cannot distinguish opposite behaviors')
    if not str(receipt.get('recheck_if') or '').strip():
        need.append('Missing recheck_if conditions')
    return need


def verdict(answer, receipt, rec=None, root=None, decisions=None, *, question=None, authority=None):
    """Return dict(state, reasons, anchor_in_scope) for one answer."""
    reasons = []
    if not isinstance(answer, dict):
        return {'state': 'pending-adjudication', 'reasons': ['Answer must be an object'], 'anchor_in_scope': None}
    anchor = str(answer.get('verified_by') or '').strip()
    in_scope = None
    if anchor.startswith('quote:') and rec is not None and root is not None:
        body = anchor.split(':', 1)[1]
        path = body.split('::', 1)[0].replace('\\', '/')
        allowed = scope_files(rec, root)
        in_scope = path in allowed
        if not in_scope:
            reasons.append('Resolved %s outside the requirement scope (%s)'
                           % (path, ','.join(sorted(allowed)[:3]) or 'no declared modules'))
    def result(state, reason):
        return dict(state=state, reasons=reasons + [reason], anchor_in_scope=in_scope)

    if not question or not authority or not receipt:
        return result('pending-adjudication', 'Missing independent dispatch or receipt')
    matches = []
    for decision in decisions or []:
        if not decision.get('effective') or decision.get('revoked'):
            continue
        expected = proof.binding(rec, question, answer, decision)
        item = proof.authenticate(receipt, authority, expected, 'verify')
        if item:
            matches.append(item)
    if len(matches) != 1:
        return result('pending-adjudication', 'Invalid dispatch, identity, version or basis')
    item = matches[0]
    reasons.extend(_missing_receipt_fields(item))
    if item.get('basis') != receipt['dispatch']['payload']['inputs']['basis']:
        reasons.append('Basis differs from dispatch')
    if not proof.check_evidence(root, item):
        return result('rejected', 'Evidence file, version, line or text mismatch')
    if item.get('outcome') == 'reject':
        return result('rejected', 'Independent reviewer rejected the answer')
    if item.get('counterexample'):
        reasons.append(str(item['counterexample']))
    if reasons or item.get('outcome') != 'accept':
        return result('pending-adjudication', 'Pending reconsideration or missing an explicit acceptance decision')
    return result('semantic-pass', 'Independent receipt verified')


def summarize(rows):
    out = {'semantic-pass': 0, 'pending-adjudication': 0, 'rejected': 0, 'exempt': 0}
    for row in rows:
        state = row.get('state') or 'pending-adjudication'
        out[state] = out.get(state, 0) + 1
    return out


def selftest():
    rec = {'do': [{'call': 'timer.tick'}]}
    base = {'value': 'v', 'verified_by': 'test:t.py::f'}
    ok = True
    state = verdict(base, None, rec)['state']
    ok &= state == 'pending-adjudication'
    print('selftest-noreceipt %s missing receipt -> %s' % ('PASS' if state == 'pending-adjudication'
                                                 else 'FAIL', state))
    state = verdict(base, {'role': 'implement', 'basis': 'ADR-0001',
                           'scenario': {'true': 'a', 'false': 'b'},
                           'recheck_if': 'c'}, rec)['state']
    ok &= state == 'pending-adjudication'
    print('selftest-self %s implementer self-certification -> %s' % ('PASS' if state == 'pending-adjudication'
                                                else 'FAIL', state))
    state = verdict(base, {'role': 'verify', 'basis': 'ADR-0001',
                           'scenario': {'true': 'a', 'false': 'b'},
                           'recheck_if': 'c'}, rec)['state']
    ok &= state == 'pending-adjudication'
    print('selftest-pass %s four self-reported fields without dispatch -> %s' % ('PASS' if state == 'pending-adjudication' else 'FAIL',
                                              state))
    state = verdict(base, {'role': 'verify', 'basis': 'ADR-0009',
                           'scenario': {'true': 'a', 'false': 'b'},
                           'recheck_if': 'c'}, rec,
                    decisions=[{'id': 'ADR-0009', 'revoked': True}])['state']
    ok &= state == 'pending-adjudication'
    print('selftest-revoked %s revoked basis -> %s' % ('PASS' if state == 'pending-adjudication' else 'FAIL',
                                                   state))
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(selftest())
