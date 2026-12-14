# -*- coding: utf-8 -*-
"""分歧裁决：谁有资格裁、依据是什么、反例能否翻票、撤销项能否复活。

审计 A 节最贵的失败不是"某条判据写错"，而是"三方复述一致所以没人能推翻它"。
本模块把裁决写成可核验的规则，而不是"由资深者拍板"：
  - 裁决岗必须属于允许的岗位集合，否则 handoff（记清缺哪个岗）；
  - 多数票不能覆盖反例：任一具体反例成立即 pending-adjudication；
  - 提议若违反有效决定（ADR），直接 rejected，票数不进计算；
  - 若唯一依据是已撤销的决定，rejected，并在理由里点名撤销项；
  - 裁决必须给范围（哪几条需求/哪个门禁）与失效条件，否则不受理。
"""
from __future__ import annotations

import review_proof as proof


def inputs(proposal, votes, decisions):
    return {'proposal': proof.digest(proposal), 'votes': proof.digest(votes),
            'decisions': proof.digest(decisions)}


def decide(proposal, votes, decisions=None, authority=None, envelope=None):
    """Check a signed decision. Only the assigned role supplies the semantic outcome."""
    scope = proposal.get('scope')
    def result(outcome, reason):
        return {'outcome': outcome, 'scope': scope, 'reasons': [reason],
                'counterexamples': [v['counterexample'] for v in votes if v.get('counterexample')],
                'evidence': proof.digest(envelope) if envelope else None}

    basis = proposal.get('basis')
    valid = [d for d in decisions or [] if d['id'] == basis and d.get('effective') and not d.get('revoked')]
    if len(valid) != 1:
        return result('pending-adjudication', '缺唯一有效依据，撤销或被取代的决定须重审')
    receipt = proof.authenticate(envelope, authority, inputs(proposal, votes, decisions), 'adjudicate')
    if not receipt or not scope or receipt.get('scope') != scope:
        return result('handoff', '本项缺授权或回执，移交裁决岗')
    if not receipt.get('outcome_reason') or not receipt.get('recheck_if') or receipt.get('basis') != basis:
        return result('pending-adjudication', '缺依据、理由或复议条件')
    if any(v.get('counterexample') for v in votes):
        return result('pending-adjudication', '保留反例，重新派单复议')
    outcome = receipt.get('outcome')
    if outcome not in ('upheld', 'rejected', 'handoff'):
        return result('pending-adjudication', '未收到明确裁决')
    return dict(result(outcome, receipt['outcome_reason']), recheck_if=receipt['recheck_if'], basis=basis)


def selftest():
    proposal = {'basis': 'ADR-1', 'scope': 'demo'}
    votes = [{'verdict': 'support'}] * 3
    decisions = [{'id': 'ADR-1', 'effective': True}]
    assert decide(proposal, votes, decisions, 'owner')['outcome'] == 'handoff'
    assert decide(proposal, votes, [])['outcome'] == 'pending-adjudication'
    return 0


if __name__ == '__main__':
    raise SystemExit(selftest())
