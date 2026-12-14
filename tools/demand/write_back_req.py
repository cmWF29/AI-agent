# -*- coding: utf-8 -*-
"""Copy draft what/how into the main YAML while preserving all other bytes.

Usage
    python tools/demand/write_back_req.py <id> [<id> ...] [--dry]

Required checks
- Back up each version under <ai-root>/spec-out/_yaml-before-reqwrite/ before writing.
- Splice the draft from what: up to but excluding answers: into the main file.
  Preserve all bytes from answers: onward, including gaps.
- Compare deeply with the backup. Only what and how may differ.
  Preserve claim and promise verbatim. Limit what to claim/promise/observable/forbidden/
  inputs/errors/nfr/unspecified. Allow existing how keys (do/expect/view/route etc.) plus io/errors/storage.
- Restore the backup and exit nonzero on any failed check.
"""
import io
import os
import sys
import tempfile
from pathlib import Path

import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _demand_common import prepare, selftest_ok  # noqa: E402
import write_back_safe as safe  # noqa: E402

USAGE = """usage: write_back_req.py <id> [<id> ...] [--write] [--dry] [--root PATH] [--ai-root PATH] [--selftest]"""
WHAT_OK = ('claim', 'promise', 'observable', 'forbidden', 'inputs', 'errors', 'nfr',
           'unspecified')


def splice(raw, other):
    """Replace raw from what: to just before answers: with the same range from other."""
    def span(text):
        lines = text.splitlines(True)
        a = b = None
        for i, ln in enumerate(lines):
            if a is None and ln.startswith('what:'):
                a = i
            elif a is not None and ln.startswith('answers:'):
                b = i
                break
        return lines, a, b
    la, a1, b1 = span(raw)
    lb, a2, b2 = span(other)
    if None in (a1, b1, a2, b2):
        raise ValueError('Missing what:/answers: boundaries')
    return ''.join(la[:a1]) + ''.join(lb[a2:b2]) + ''.join(la[b1:])


def diff_keys(old, new, path=''):
    """Return difference paths for top-level and second-level keys only."""
    out = []
    if type(old) is not type(new) and not (isinstance(old, (int, float))
                                           and isinstance(new, (int, float))):
        return [path or '<root>']
    if isinstance(old, dict):
        for k in set(old) | set(new):
            if k not in old or k not in new:
                out.append('%s.%s' % (path, k) if path else str(k))
            else:
                out += diff_keys(old[k], new[k], '%s.%s' % (path, k) if path else str(k))
    elif isinstance(old, list):
        if old != new:
            out.append(path or '<list>')
    else:
        if old != new:
            out.append(path or '<scalar>')
    return out


@safe.transactional
def main(argv, root, ai_root):
    safe.validate_cli(argv)
    ids = [a for a in argv if not a.startswith('--')]
    if not ids:
        print(USAGE)
        return 2
    write = '--write' in argv
    dem = os.path.join(str(root), 'ai_new/modules/agent_common/demand_engine/data/demands')
    draft = os.path.join(str(ai_root), 'batches', 'req-draft')
    bak = os.path.join(str(ai_root), 'spec-out', '_yaml-before-reqwrite')
    bad = 0
    for did in ids:
        ypath = os.path.join(dem, did + '.yaml')
        dpath = os.path.join(draft, did + '.yaml')
        if not (os.path.isfile(ypath) and os.path.isfile(dpath)):
            print('[FAIL] %s missing file' % did)
            bad += 1
            continue
        source = Path(ypath).read_bytes()
        raw = safe.split_lines(source.decode())[0]
        draft_text = io.open(dpath, encoding='utf-8').read()
        _doc, dups = safe.load_strict(raw)
        _draft_doc, draft_dups = safe.load_strict(draft_text)
        if dups or draft_dups:
            print('[FAIL] %s duplicate keys (重复键) in original %s / draft %s'
                  % (did, json_snippet(dups), json_snippet(draft_dups)))
            bad += 1
            continue
        try:
            new = splice(raw, draft_text)
        except ValueError as exc:
            print('[FAIL] %s %s' % (did, exc))
            bad += 1
            continue
        old_doc = _doc or {}
        new_doc, new_dups = safe.load_strict(new)
        if new_dups:
            raise safe.Refused('duplicate-key-after-write', str(new_dups), new_dups, 2)
        keys = sorted(set(diff_keys(old_doc, new_doc)))
        illegal = [k for k in keys if k.split('.')[0] not in ('what', 'how')]
        problems = []
        if illegal:
            problems.append('Unauthorized keys ' + ', '.join(illegal))
        for k in ('claim', 'promise'):
            if (old_doc.get('what') or {}).get(k) != (new_doc.get('what') or {}).get(k):
                problems.append('what.%s changed' % k)
        for k in (new_doc.get('what') or {}):
            if k not in WHAT_OK:
                problems.append('Unauthorized subsection under what: %s' % k)
        for k in new_doc.get('how') or {}:
            if k not in (old_doc.get('how') or {}) and k not in ('io', 'errors', 'storage'):
                problems.append('Unauthorized subsection under how: %s' % k)
        if problems:
            print('[FAIL]', did, problems)
            bad += 1
            continue
        try:
            result = safe.apply_text_change(ypath, new, ('what', 'how'), write=write,
                                            backup_dir=bak, expected_sha=safe.sha_bytes(source))
        except safe.Refused as exc:
            print('[FAIL] %s write refused (%s): %s' % (did, exc.code, exc.detail))
            bad += 1
            continue
        if not result['written']:
            print('[DRY] %s %s' % (did, result['edits']))
            continue
        print('[PASS] %s written, changed keys: %s' % (did, ', '.join(result['edits']) or '(none)'))
    return 1 if bad else 0


def json_snippet(rows):
    return ','.join('%s@%s-%s' % (r.get('key'), r.get('first_line'), r.get('second_line'))
                    for r in (rows or [])[:3]) or '-'


def selftest(root: Path, ai_root: Path) -> int:
    raw = "id: demo\nwhat:\n  claim: old\nanswers:\n  Q: {}\n"
    other = "what:\n  claim: new\nanswers:\n  Q: {}\n"
    spliced = splice(raw, other)
    assert "claim: new" in spliced and "answers:" in spliced
    assert diff_keys({"a": 1}, {"a": 2}) == ["a"]
    with tempfile.TemporaryDirectory(prefix='d10-write-back-req-') as td:
        path = Path(td) / 'demo.yaml'
        path.write_text(raw, encoding='utf-8', newline='\n')
        before = path.read_text(encoding='utf-8')
        saved = safe.apply_text_change(str(path), spliced, ('what', 'how'), write=False)
        assert saved['edits'] == ['what'] and not saved['written']
        assert path.read_text(encoding='utf-8') == before
        done = safe.apply_text_change(str(path), spliced, ('what', 'how'), write=True,
                                     backup_dir=str(Path(td) / 'bak'))
        assert done['written']
        assert 'claim: new' in path.read_text(encoding='utf-8')
    return selftest_ok("write_back_req", "what section replacement, difference paths, default preview and explicit write")


def cli(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    argv, root, ai_root = prepare(argv, USAGE, selftest)
    return main(argv, root, ai_root)


if __name__ == '__main__':
    sys.exit(cli())
