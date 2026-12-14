# -*- coding: utf-8 -*-
"""Write answers from <ai-root>/spec-out/_fresh/<id>.clarify.json to requirement YAML.

Use tools/demand/write_back_safe.py since W3.
- Preview by default and write only with --write.
- Replace only answers / gaps, preserving every byte outside those blocks.
- Refuse duplicate original keys, comments inside blocks or concurrent source changes.
- Update only candidate question IDs and preserve other claims, categories and evidence.

Usage: python tools/demand/write_back_clarify.py <id> [<id> ...] [--write] [--json]
"""
import io
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _demand_common import prepare, selftest_ok  # noqa: E402
import write_back_safe as safe  # noqa: E402

USAGE = """usage: write_back_clarify.py <id> [<id> ...] [--write] [--dry] [--json]
       [--root PATH] [--ai-root PATH] [--selftest]"""


def build_updates(existing, data):
    """Build authorized block updates for candidate question IDs only."""
    updates = {}
    answers = data.get('answers') or {}
    if answers:
        updates['answers'] = answers  # The shared plan merges by question against the original version.
    gaps = data.get('gaps') or {}
    if gaps:
        updates['gaps'] = safe.merge_gaps(existing.get('gaps'), gaps)
    return updates


@safe.transactional
def main(argv, root, ai_root):
    safe.validate_cli(argv, '--json')
    ids = [a for a in argv if not a.startswith('--')]
    if not ids:
        print(USAGE)
        return 2
    write = '--write' in argv
    as_json = '--json' in argv
    dem = os.path.join(str(root), 'ai_new/modules/agent_common/demand_engine/data/demands')
    fresh = os.path.join(str(ai_root), 'spec-out', '_fresh')
    bak = os.path.join(str(ai_root), 'spec-out', '_yaml-before-answers')
    bad, payload = 0, {'tool': 'write_back_clarify', 'mode': 'write' if write else 'dry-run',
                       'items': []}
    for did in ids:
        fp = os.path.join(fresh, did + '.clarify.json')
        yp = os.path.join(dem, did + '.yaml')
        item = {'demand': did, 'yaml': yp, 'ok': False}
        payload['items'].append(item)
        if not (os.path.isfile(fp) and os.path.isfile(yp)):
            item.update({'reason': 'missing-file', 'detail': 'Missing %s or %s' % (fp, yp)})
            print('[FAIL] %s missing file' % did)
            bad += 1
            continue
        try:
            data, dups = safe.json_strict(io.open(fp, encoding='utf-8').read())
            if dups:
                raise safe.Refused('duplicate-key-in-candidate',
                                   'Candidate has duplicate keys (重复键): %s' % json.dumps(dups[:3],
                                                                     ensure_ascii=False),
                                   locations=dups, exit_code=2)
            if not isinstance(data, dict) or data.get('demand', did) != did:
                raise safe.Refused('wrong-demand', did, exit_code=2)
            raw = Path(yp).read_bytes()
            doc, old_dups = safe.load_strict(raw.decode())
            if old_dups:
                raise safe.Refused('duplicate-key', 'Original contains duplicate keys (重复键). Rewriting would choose a value.',
                                   locations=old_dups, exit_code=2)
            updates = build_updates(doc or {}, data)
            if not updates:
                item.update({'ok': True, 'reason': 'no-op'})
                print('[SKIP] %s candidate contains no answers or gaps' % did)
                continue
            result = safe.write_one(yp, updates, ('answers', 'gaps'), write, bak, safe.sha_bytes(raw))
        except safe.Refused as exc:
            item.update({'reason': exc.code, 'detail': exc.detail,
                         'locations': exc.locations})
            print('[REFUSE] %s %s：%s' % (did, exc.code, exc.detail))
            for loc in exc.locations[:4]:
                print('   at %s' % json.dumps(loc, ensure_ascii=False))
            bad += 1
            continue
        item.update({'ok': True, 'reason': result.get('reason', 'planned'),
                     'edits': result['edits'], 'written': result['written'],
                     'backup': result['backup'], 'diff': result['diff']})
        if not result['written']:
            print('[DRY ] %s would update %s (use --write to apply)' % (did, result['edits']))
            continue
        proc = subprocess.run([sys.executable, os.path.join(str(root), 'scripts',
                                                            'gate_demand_qa.py'),
                               '--only', did], capture_output=True, text=True,
                              encoding='utf-8', errors='replace')
        tail = [ln for ln in (proc.stdout or '').splitlines()
                if ln.startswith(('answered=', 'PARTIAL', 'UNSPEC', 'GATE'))][:6]
        item.update({'gate_returncode': proc.returncode, 'gate_tail': tail})
        print(('[PASS] ' if proc.returncode == 0 else '[RED ] ') + did + '  ' + ' | '.join(tail))
        bad += proc.returncode != 0
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=1))
    return 1 if bad else 0


def selftest(root: Path, ai_root: Path) -> int:
    with tempfile.TemporaryDirectory(prefix='d10-write-back-clarify-') as td:
        tmp = Path(td)
        path = tmp / 'demo.yaml'
        path.write_text(
            'id: demo\nwhat:\n  claim: c\nhow:\n  do:\n  - call: demo.x\n'
            'answers:\n  Q.a:\n    value: old\n    verified_by: test:t.py::f\n'
            '    claim: {kind: route, ref: demo.x}\n  Q.b:\n    na: 不适用\n'
            '    by: 不写盘\n',
            encoding='utf-8', newline='\n')
        before = path.read_text(encoding='utf-8')
        doc, _ = safe.load_strict(before)
        updates = build_updates(doc, {'answers': {'Q.a': {'value': 'new',
                                                          'verified_by': 'test:t.py::f2'}},
                                      'gaps': {'Q.c': '缺阈值'}})
        result = safe.write_one(str(path), updates, ('answers', 'gaps'), write=False)
        assert not result['written'], result
        assert path.read_text(encoding='utf-8') == before
        after = safe.write_one(str(path), updates, ('answers', 'gaps'), write=True,
                              backup_dir=str(tmp / 'bak'))
        assert after['written']
        doc2, dups = safe.load_strict(path.read_text(encoding='utf-8'))
        assert not dups
        assert doc2['answers']['Q.a']['value'] == 'new'
        assert doc2['answers']['Q.a']['claim'] == {'kind': 'route', 'ref': 'demo.x'}
        assert doc2['answers']['Q.b']['na'] == '不适用'
        assert doc2['gaps'] == [{'q': 'Q.c', 'need': '缺阈值'}]
        assert doc2['what'] == doc['what'] and doc2['how'] == doc['how']
    return selftest_ok('write_back_clarify', 'preview by default, explicit write and sibling preservation')


def cli(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    argv, root, ai_root = prepare(argv, USAGE, selftest)
    return main(argv, root, ai_root)


if __name__ == '__main__':
    sys.exit(cli())
