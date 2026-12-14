# -*- coding: utf-8 -*-
"""Record verified spec-out results in fresh-queue.json with receipts bound to input digests.

W4 (Q04) replaces a hard-coded list of six IDs that alone restored done status.
Mark done only when all three conditions hold.
  1. A current dispatch has spec-out results that pass verify_spec_out.check item by item.
  2. The receipt includes digests for question versions, body, inheritance and active decisions.
  3. The working tree matches these digests. Otherwise fresh_queue reopens stale receipts.

Usage: python tools/demand/mark_queue_done.py [<id> ...] [--root PATH] [--ai-root PATH]
Exit 0 on completion (including no work), 1 on verification or digest failure, 2 for a missing ledger.
"""
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _demand_common import prepare, selftest_ok  # noqa: E402
import pairing  # noqa: E402


def mark_queue(root, ai_root, ids=None):
    import fresh_queue
    qjson = Path(ai_root) / 'fresh-queue.json'
    if not qjson.is_file():
        print('Missing ledger', qjson)
        return 2
    rows = json.loads(qjson.read_text(encoding='utf8'))
    current = {r['demand']: r for r in fresh_queue.load(root)}
    wanted = set(ids or [])
    bad = bool(wanted - {r['demand'] for r in rows})
    for row in rows:
        did = row['demand']
        if wanted and did not in wanted:
            continue
        if not wanted and row.get('status') == 'pending' and not row.get('dispatch_id'):
            continue
        row['inputs'] = current.get(did, {}).get('inputs') or {}
        valid = pairing.reconcile(row, root, ai_root, accepting=True)
        bad |= not valid
        print(did, row['status'], row['receipt_state'], row['receipt_changed'])
    pairing.save(qjson, rows)
    return int(bad)


def selftest(root: Path, ai_root: Path) -> int:
    with tempfile.TemporaryDirectory(prefix='d10-mark-queue-') as td:
        work = Path(td)
        qjson = work / 'fresh-queue.json'
        qjson.write_text(json.dumps([{'demand': 'artifacts-read', 'status': 'pending'}]),
                         encoding='utf-8', newline='\n')
        # Missing spec-out must fail verification and prevent done status.
        mark_queue(root, work, ['artifacts-read'])
        rows = json.loads(qjson.read_text(encoding='utf-8'))
        assert rows[0]['status'] == 'pending', rows
        # A missing ledger returns 2.
        assert mark_queue(root, work / 'none', ['x']) == 2
    return selftest_ok('mark_queue_done', 'failed verification and IDs alone cannot establish completion')


def cli(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    args, root, ai_root = prepare(argv, USAGE, selftest)
    ids = [a for a in args if not a.startswith('--')]
    return mark_queue(root, ai_root, ids or None)


USAGE = """usage: mark_queue_done.py [<id> ...] [--root PATH] [--ai-root PATH] [--selftest]"""


if __name__ == '__main__':
    sys.exit(cli())
