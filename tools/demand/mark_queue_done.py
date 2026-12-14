# -*- coding: utf-8 -*-
"""把 spec-out 里已回查通过的需求标进台账（fresh-queue.json），回执绑定输入摘要。

W4 修复（Q04）：旧实现靠一份写死的 6 个 ID 列表置 done——"仅凭 ID 恢复 done"。
现在只有同时满足三条才置 done：
  1. 该需求有本轮有效派单，在 spec-out 有产出，且 verify_spec_out.check 逐条通过（证据可回查）；
  2. 回执里带本轮输入摘要（题目版本 / 需求正文 / 继承契约 / 有效决定）；
  3. 摘要与当前工作树算出来的一致（不一致 = 旧回执失效，留给 fresh_queue 重开）。

用法：python tools/demand/mark_queue_done.py [<id> ...] [--root PATH] [--ai-root PATH]
退出码：0 全部处理完（含无可标项）；1 有回查不过或摘要不符；2 台账缺失。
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
        print('缺台账', qjson)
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
        # 缺 spec-out 时 verify 必失败，脚本必须跳过而不是误标 done。
        mark_queue(root, work, ['artifacts-read'])
        rows = json.loads(qjson.read_text(encoding='utf-8'))
        assert rows[0]['status'] == 'pending', rows
        # 台账缺失 → 2
        assert mark_queue(root, work / 'none', ['x']) == 2
    return selftest_ok('mark_queue_done', '回查失败不误标 done；仅凭 ID 不再能置 done')


def cli(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    args, root, ai_root = prepare(argv, USAGE, selftest)
    ids = [a for a in args if not a.startswith('--')]
    return mark_queue(root, ai_root, ids or None)


USAGE = """usage: mark_queue_done.py [<id> ...] [--root PATH] [--ai-root PATH] [--selftest]"""


if __name__ == '__main__':
    sys.exit(cli())
