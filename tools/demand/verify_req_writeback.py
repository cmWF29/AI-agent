# -*- coding: utf-8 -*-
"""写回后的独立回查：备份 vs 现值。

判三件事：
1. `answers:` 起到文件尾的两段文本逐字节相同（写回只许动 what/how）；
2. yaml 载入后除 what / how 外深度相等；
3. what.claim / what.promise 与备份逐字相同，且 flatten(现值) 与 flatten(备份) 只在 what/how 相关路径上不同。

用法：python tools/demand/verify_req_writeback.py <id> [<id> ...]
"""
import importlib.util
import io
import os
import sys
import tempfile
from pathlib import Path

import yaml

from _demand_common import prepare, selftest_ok  # noqa: E402

USAGE = """usage: verify_req_writeback.py <id> [<id> ...] [--root PATH] [--ai-root PATH] [--selftest]"""


def tail(raw):
    i = raw.index('\nanswers:') if '\nanswers:' in raw else len(raw)
    return raw[i:]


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
            print('[FAIL] %s 缺文件' % did)
            bad += 1
            continue
        raw, braw = (io.open(x, encoding='utf-8').read() for x in (yp, bp))
        probs = []
        if tail(raw) != tail(braw):
            probs.append('answers 起文本不一致')
        cur, old = yaml.safe_load(raw) or {}, yaml.safe_load(braw) or {}
        keys = sorted(set(diff(old, cur)))
        ill = [k for k in keys if k.split('.')[0] not in ('what', 'how')]
        if ill:
            probs.append('越界键 ' + ','.join(ill))
        for k in ('claim', 'promise'):
            if (old.get('what') or {}).get(k) != (cur.get('what') or {}).get(k):
                probs.append('what.%s 变了' % k)
        if callable(flat):
            fc = dict(flat(cur) or {})
            fo = dict(flat(old) or {})
            for k in ('what', 'how'):
                fc.pop(k, None)
                fo.pop(k, None)
            fk = sorted(set(diff(fo, fc)))
            if fk:
                probs.append('flatten 越界差异 ' + ','.join(fk[:5]))
        print(('[PASS] ' if not probs else '[FAIL] ') + did +
              ('' if not probs else '  ' + '; '.join(probs)) +
              '  改动键=%d' % len(keys))
        bad += bool(probs)
    print('共 %d 条，失败 %d 条' % (len(argv), bad))
    return 1 if bad else 0


def selftest(root: Path, ai_root: Path) -> int:
    assert tail("what:\nanswers:\n  Q: {}\n") == "\nanswers:\n  Q: {}\n"
    assert diff({"a": 1}, {"a": 2}) == ["a"]
    return selftest_ok("verify_req_writeback", "answers 尾段与差异路径")


def cli(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    argv, root, ai_root = prepare(argv, USAGE, selftest)
    return main(argv, root, ai_root)


if __name__ == '__main__':
    sys.exit(cli())
