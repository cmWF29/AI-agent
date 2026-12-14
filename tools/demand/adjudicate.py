# -*- coding: utf-8 -*-
"""Adjudicate disputes using authority, evidence, counterexamples and decision status.

Audit A found that three parties repeating the same mistake could prevent a challenge.
Apply the following verifiable rules to adjudication.
  - Require an authorized role or hand off and identify the missing role.
  - Any valid counterexample forces pending-adjudication regardless of the majority.
  - Reject violations of an effective ADR before counting votes.
  - Reject reliance solely on a revoked decision and identify it in the reason.
  - Require both scope (requirements or gate) and invalidation conditions.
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
        return result('pending-adjudication', 'No unique effective basis. Reassess revoked or superseded decisions.')
    receipt = proof.authenticate(envelope, authority, inputs(proposal, votes, decisions), 'adjudicate')
    if not receipt or not scope or receipt.get('scope') != scope:
        return result('handoff', 'Missing authorization or receipt. Refer to the adjudicator.')
    if not receipt.get('outcome_reason') or not receipt.get('recheck_if') or receipt.get('basis') != basis:
        return result('pending-adjudication', 'Missing evidence, rationale or conditions for reconsideration')
    if any(v.get('counterexample') for v in votes):
        return result('pending-adjudication', 'Retain the counterexample and reissue for reconsideration')
    outcome = receipt.get('outcome')
    if outcome not in ('upheld', 'rejected', 'handoff'):
        return result('pending-adjudication', 'No explicit decision received')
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
