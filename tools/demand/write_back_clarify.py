# -*- coding: utf-8 -*-
"""把 <ai-root>/spec-out/_fresh/<id>.clarify.json 的答案写回需求 yaml 的 answers/gaps 块。

只替换 `answers:` 起到文件尾；`what:` / `how:` 逐字节保留。
写前备份到 <ai-root>/spec-out/_yaml-before-answers/<id>.yaml（不覆盖已有备份）。

用法：python tools/demand/write_back_clarify.py <id> [<id> ...] [--dry]
"""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

from _demand_common import prepare, selftest_ok  # noqa: E402

USAGE = """usage: write_back_clarify.py <id> [<id> ...] [--dry] [--root PATH] [--ai-root PATH] [--selftest]"""


def render(data):
    ans = {}
    for qid, row in (data.get('answers') or {}).items():
        if not isinstance(row, dict):
            continue
        if 'na' in row:
            ans[qid] = {'na': str(row.get('na') or '').strip(),
                        'by': str(row.get('by') or '').strip()}
        else:
            item = {'value': str(row.get('value') or '').strip()}
            vb = str(row.get('verified_by') or '').strip()
            if vb:
                item['verified_by'] = vb
            ans[qid] = item
    gaps = data.get('gaps') or {}
    block = 'answers:\n' + yaml.safe_dump(ans, allow_unicode=True, sort_keys=True,
                                         width=1000, default_flow_style=False)
    if gaps:
        gl = [{'q': k, 'need': str(v)} for k, v in sorted(gaps.items())]
        block += 'gaps:\n' + yaml.safe_dump(gl, allow_unicode=True, sort_keys=False,
                                            width=1000)
    return ''.join(('  ' + ln if ln.strip() else ln) for ln in block.splitlines(True))


def main(argv, root, ai_root):
    ids = [a for a in argv if not a.startswith('--')]
    dry = '--dry' in argv
    dem = os.path.join(str(root), 'ai_new/modules/agent_common/demand_engine/data/demands')
    fresh = os.path.join(str(ai_root), 'spec-out', '_fresh')
    bak = os.path.join(str(ai_root), 'spec-out', '_yaml-before-answers')
    bad = 0
    for did in ids:
        fp = os.path.join(fresh, did + '.clarify.json')
        yp = os.path.join(dem, did + '.yaml')
        if not (os.path.isfile(fp) and os.path.isfile(yp)):
            print('[FAIL] %s 缺文件' % did)
            bad += 1
            continue
        data = json.load(io.open(fp, encoding='utf-8'))
        raw = io.open(yp, encoding='utf-8').read()
        i = raw.find('\nanswers:')
        if i < 0:
            print('[FAIL] %s 找不到 answers: 块' % did)
            bad += 1
            continue
        new = raw[:i + 1] + render(data)
        if dry:
            print('[DRY ] %s 将写入 %d 答 + %d 缺口' % (
                did, len(data.get('answers') or {}), len(data.get('gaps') or {})))
            continue
        os.makedirs(bak, exist_ok=True)
        bp = os.path.join(bak, did + '.yaml')
        if not os.path.isfile(bp):
            shutil.copy2(yp, bp)
        io.open(yp, 'w', encoding='utf-8', newline='\n').write(new)
        p = subprocess.run([sys.executable, os.path.join(str(root), 'scripts', 'gate_demand_qa.py'),
                            '--only', did], capture_output=True, text=True,
                           encoding='utf-8', errors='replace')
        tail = [ln for ln in (p.stdout or '').splitlines()
                if ln.startswith(('answered=', 'PARTIAL', 'UNSPEC', 'GATE'))][:6]
        print(('[PASS] ' if p.returncode == 0 else '[RED ] ') + did + '  ' + ' | '.join(tail))
        bad += p.returncode != 0
    return 1 if bad else 0


def selftest(root: Path, ai_root: Path) -> int:
    text = render({'answers': {'Q.a': {'value': 'v'}, 'Q.b': {'na': 'n', 'by': 'b'}},
                   'gaps': {'Q.c': 'g'}})
    assert 'answers:' in text and 'Q.a' in text and 'Q.c' in text
    return selftest_ok('write_back_clarify', 'answers/gaps 块渲染')


def cli(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    argv, root, ai_root = prepare(argv, USAGE, selftest)
    return main(argv, root, ai_root)


if __name__ == '__main__':
    sys.exit(cli())
