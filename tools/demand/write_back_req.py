# -*- coding: utf-8 -*-
"""需求正文写回：草案 what/how 两段 -> 主 yaml，其余逐字节保留。

用法：
    python tools/demand/write_back_req.py <id> [<id> ...] [--dry]

铁律：
- 写前备份主 yaml 到 <ai-root>/spec-out/_yaml-before-reqwrite/（按版本另存）。
- 只做文本拼接：把主文件里 `what:` 行到 `answers:` 行之前的整段，换成草案同名区段；
  `answers:` 起（含 gaps）逐字节保留。
- 写后自检：新文件与备份 deep-diff，差异只允许出现在 what / how 两个顶层键；
  claim 与 promise 必须与备份逐字相同；what 下只允许 claim/promise/observable/forbidden/
  inputs/errors/nfr/unspecified；how 下只允许 do/expect/io/errors/storage/view/route 等原有键 ∪ io/errors/storage。
- 任一自检失败即回滚备份并非零退出。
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
    """把 raw 的 what 段（what: 行 → answers: 行前）换成 other 的同名段。"""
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
        raise ValueError('缺 what:/answers: 段边界')
    return ''.join(la[:a1]) + ''.join(lb[a2:b2]) + ''.join(la[b1:])


def diff_keys(old, new, path=''):
    """返回差异路径列表（只报顶层/二级键名）。"""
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
            print('[FAIL] %s 缺文件' % did)
            bad += 1
            continue
        source = Path(ypath).read_bytes()
        raw = safe.split_lines(source.decode())[0]
        draft_text = io.open(dpath, encoding='utf-8').read()
        _doc, dups = safe.load_strict(raw)
        _draft_doc, draft_dups = safe.load_strict(draft_text)
        if dups or draft_dups:
            print('[FAIL] %s 重复键：原件 %s / 草案 %s'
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
            problems.append('越界键 ' + ', '.join(illegal))
        for k in ('claim', 'promise'):
            if (old_doc.get('what') or {}).get(k) != (new_doc.get('what') or {}).get(k):
                problems.append('what.%s 被改动' % k)
        for k in (new_doc.get('what') or {}):
            if k not in WHAT_OK:
                problems.append('what 出现未授权子段 %s' % k)
        for k in new_doc.get('how') or {}:
            if k not in (old_doc.get('how') or {}) and k not in ('io', 'errors', 'storage'):
                problems.append('how 出现未授权子段 %s' % k)
        if problems:
            print('[FAIL]', did, problems)
            bad += 1
            continue
        try:
            result = safe.apply_text_change(ypath, new, ('what', 'how'), write=write,
                                            backup_dir=bak, expected_sha=safe.sha_bytes(source))
        except safe.Refused as exc:
            print('[FAIL] %s 写回被拒（%s）：%s' % (did, exc.code, exc.detail))
            bad += 1
            continue
        if not result['written']:
            print('[DRY] %s %s' % (did, result['edits']))
            continue
        print('[PASS] %s 已写回，改动键：%s' % (did, ', '.join(result['edits']) or '（无）'))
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
    return selftest_ok("write_back_req", "what 段拼接与差异路径；默认预演、显式写入")


def cli(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    argv, root, ai_root = prepare(argv, USAGE, selftest)
    return main(argv, root, ai_root)


if __name__ == '__main__':
    sys.exit(cli())
