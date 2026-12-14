# -*- coding: utf-8 -*-
"""Independently verify written requirements against the backup.

Check three invariants.
1. Preserve all bytes from answers: to the end of the file. Only what/how may change.
2. Require deep equality outside what/how after loading YAML.
3. Match what.claim and what.promise verbatim. Allow flattened differences only on what/how paths.

Usage: python tools/demand/verify_req_writeback.py <id> [<id> ...]
"""
import importlib.util
import io
import os
import re
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path

import yaml

from _demand_common import prepare, selftest_ok  # noqa: E402

USAGE = """usage: verify_req_writeback.py <id> [<id> ...] [--root PATH] [--ai-root PATH] [--selftest]"""


def tail(raw):
    """Keep the leading line separator when present, as in the original text helper."""
    if isinstance(raw, str):
        return tail(raw.encode('utf-8')).decode('utf-8')
    raw = raw.removeprefix(b'\xef\xbb\xbf')
    match = re.search(rb'(?:\A|[\r\n])answers:', raw)
    return raw[match.start():] if match else b''


def diff(old, new, path=''):
    out = []
    if isinstance(old, dict) and isinstance(new, dict):
        for k in set(old) | set(new):
            if k not in old or k not in new:
                out.append('%s.%s' % (path, k) if path else str(k))
            else:
                out += diff(old[k], new[k], '%s.%s' % (path, k) if path else str(k))
    elif isinstance(old, list) and isinstance(new, list):
        if old != new:
            out.append(path)
    elif old != new:
        out.append(path)
    return out


def _flatten(root):
    p = os.path.join(str(root), 'ai_new/modules/agent_common/demand_engine/private/_schema.py')
    spec = importlib.util.spec_from_file_location('_demand_schema', p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return getattr(mod, 'flatten', None)


def main(argv, root, ai_root):
    flat = _flatten(root)
    dem = os.path.join(str(root), 'ai_new/modules/agent_common/demand_engine/data/demands')
    bak = os.path.join(str(ai_root), 'spec-out', '_yaml-before-reqwrite')
    bad = 0
    for did in argv:
        yp = os.path.join(dem, did + '.yaml')
        bp = os.path.join(bak, did + '.yaml')
        if not (os.path.isfile(yp) and os.path.isfile(bp)):
            print('[FAIL] %s missing file' % did)
            bad += 1
            continue
        raw, braw = (Path(x).read_bytes() for x in (yp, bp))
        probs = []
        # The separator before the key belongs to the editable prefix.
        if tail(raw).lstrip(b'\r\n') != tail(braw).lstrip(b'\r\n'):
            probs.append('Content differs from answers onward')
        cur, old = (yaml.safe_load(data.decode('utf-8')) or {} for data in (raw, braw))
        keys = sorted(set(diff(old, cur)))
        ill = [k for k in keys if k.split('.')[0] not in ('what', 'how')]
        if ill:
            probs.append('Unauthorized keys ' + ','.join(ill))
        for k in ('claim', 'promise'):
            if (old.get('what') or {}).get(k) != (cur.get('what') or {}).get(k):
                probs.append('what.%s changed' % k)
        if callable(flat):
            fc = dict(flat(cur) or {})
            fo = dict(flat(old) or {})
            for k in ('what', 'how'):
                fc.pop(k, None)
                fo.pop(k, None)
            fk = sorted(set(diff(fo, fc)))
            if fk:
                probs.append('Unauthorized flattened differences ' + ','.join(fk[:5]))
        print(('[PASS] ' if not probs else '[FAIL] ') + did +
              ('' if not probs else '  ' + '; '.join(probs)) +
              '  changed keys=%d' % len(keys))
        bad += bool(probs)
    print('Total %d, failures %d' % (len(argv), bad))
    return 1 if bad else 0


def selftest(root: Path, ai_root: Path) -> int:
    assert tail("what:\nanswers:\n  Q: {}\n") == "\nanswers:\n  Q: {}\n"
    assert diff({"a": 1}, {"a": 2}) == ["a"]
    suffix = b"answers:\n  Q: {} # original\ngaps: []\n"
    assert tail(suffix) == suffix
    assert tail(b"what:\n  answers: {}\n") == b""
    with tempfile.TemporaryDirectory() as tmp:
        fixture = Path(tmp)
        engine = Path('ai_new/modules/agent_common/demand_engine')
        schema = engine / 'private/_schema.py'
        (fixture / schema).parent.mkdir(parents=True)
        (fixture / schema).write_bytes((Path(__file__).resolve().parents[2] / schema).read_bytes())
        dem = fixture / engine / 'data/demands'
        bak = fixture / 'spec-out/_yaml-before-reqwrite'
        dem.mkdir(parents=True)
        bak.mkdir(parents=True)
        before = b"what: {}\n"
        after = b"what:\n  observable: [x]\r\n"
        for old, new, expected in (
            (before + suffix, after + suffix, 0),
            (before, after, 0),
            (before + suffix, before + suffix.replace(b"answers:\n", b"answers:\r\n"), 1),
            (suffix, suffix.replace(b"original", b"edited"), 1),
        ):
            (bak / 'sample.yaml').write_bytes(old)
            (dem / 'sample.yaml').write_bytes(new)
            with redirect_stdout(io.StringIO()) as output:
                result = main(['sample'], fixture, fixture)
            assert result == expected, output.getvalue()
            assert ('Content differs from answers onward' in output.getvalue()) == bool(expected)
    return selftest_ok("verify_req_writeback", "answers suffix and difference paths")


def cli(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    argv, root, ai_root = prepare(argv, USAGE, selftest)
    return main(argv, root, ai_root)


if __name__ == '__main__':
    sys.exit(cli())
