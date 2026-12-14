# -*- coding: utf-8 -*-
"""需求 yaml 格式搬运：把平面记录拆成 what（语义）/ how（编排）两段。

这是**格式搬运**：不改任何语义、不改任何实现、不改 answers/gaps 一个字。
每一条都做深比较：`flatten(split(x)) == x` 不成立就拒写（不落盘、不动原文件）。

搬迁映射（与 docs/demand-yaml-split.md 一致）：
    description        -> what.claim
    expect.promise     -> what.promise
    route              -> how.route
    do                 -> how.do
    expect.{given,calls,payload} -> how.expect.{given,calls,payload}
    view（含 data）    -> how.view
    answers / gaps / effects / touch / id/title/tags/enabled/callable/on 留在根

用法：
    python tools/demand/split_demand_yaml.py                  # 默认只算不写（dry-run）
    python tools/demand/split_demand_yaml.py <id> [<id> ...] --write   # 迁指定需求
    python tools/demand/split_demand_yaml.py --all --write     # 全量（需先拍板）
"""
import hashlib
import importlib.util
import io
import json
import os
import sys
from pathlib import Path

import yaml

from _demand_common import default_root, prepare, selftest_ok  # noqa: E402
import write_back_safe as safe  # noqa: E402

USAGE = """usage: split_demand_yaml.py [--write] [--all] [<id> ...] [--root PATH] [--ai-root PATH] [--selftest]"""

PILOT = ['click-machine', 'code-docs-group', 'code-docs-read', 'code-docs',
         'console-chrome', 'console-shell', 'cloud-audit-list', 'cloud-configure',
         'cloud-connection-test', 'cloud-probe-roundtrip', 'cloud-profile-delete',
         'cloud-profile-get', 'cloud-profile-list', 'cloud-profile-save',
         'cloud-profile-switch', 'cloud-project-status', 'cloud-provider-list',
         'cloud-status']


def schema(root):
    schema_path = os.path.join(str(root), 'ai_new', 'modules', 'agent_common',
                               'demand_engine', 'private', '_schema.py')
    spec = importlib.util.spec_from_file_location('demand_schema_for_split', schema_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def canon(obj):
    """结构归一：键统一成字符串并按字符串排序（YAML 里未加引号的 on 会变成布尔键）。"""
    if isinstance(obj, dict):
        items = sorted(((str(k), canon(v)) for k, v in obj.items()), key=lambda kv: kv[0])
        return '{' + ','.join('%s:%s' % (k, v) for k, v in items) + '}'
    if isinstance(obj, (list, tuple)):
        return '[' + ','.join(canon(x) for x in obj) + ']'
    return json.dumps(obj, ensure_ascii=False)


class _FlowList(list):
    """短标量列表：保持 [a, b] 的行内写法（tags / calls 这类），只改排版不改值。"""


def _flowify(node, budget=60):
    if isinstance(node, list):
        items = [_flowify(x, budget) for x in node]
        flat = all(not isinstance(x, (list, dict)) for x in items)
        if flat and len(u', '.join(str(x) for x in items)) <= budget:
            return _FlowList(items)
        return items
    if isinstance(node, dict):
        return {k: _flowify(v, budget) for k, v in node.items()}
    return node


def _represent_flow_list(dumper, data):
    return dumper.represent_sequence(u'tag:yaml.org,2002:seq', data, flow_style=True)


class _Dumper(yaml.SafeDumper):
    pass


_Dumper.add_representer(_FlowList, _represent_flow_list)


def dump(rec):
    return yaml.dump(_flowify(rec), Dumper=_Dumper, allow_unicode=True, sort_keys=False,
                    width=1000, default_flow_style=False)


def migrate(did, dry, root, ai_root):
    dem = os.path.join(str(root), 'ai_new', 'modules', 'agent_common', 'demand_engine',
                       'data', 'demands')
    bak = os.path.join(str(ai_root), 'spec-out', '_yaml-before-split')
    path = os.path.join(dem, did + '.yaml')
    if not os.path.isfile(path):
        return None, 'MISSING %s' % path
    raw = Path(path).read_bytes()
    raw_text = raw.decode('utf-8')
    rec, dups = safe.load_strict(raw_text)
    if dups:
        return None, 'REJECT %s duplicate-key %s' % (did, dups)
    if not isinstance(rec, dict):
        return None, 'REJECT %s root-not-mapping' % did
    S = schema(root)
    rec = S._drop_bool_on(rec)
    if S.is_split(rec):
        return None, 'SKIP 已是两段：%s' % did
    if any('#' in line for line in raw_text.splitlines()):
        return None, 'REJECT %s possible-comment-loss' % did
    new = S.split(rec)
    back = S.flatten(new)
    if canon(back) != canon(rec):
        diff = [k for k in set(rec) | set(back)
                if canon(rec.get(k)) != canon(back.get(k))]
        return None, 'REJECT %s 合回后不等价，差异键=%s' % (did, sorted(diff))
    text = dump(new)
    reloaded = yaml.safe_load(text) or {}
    if canon(S.flatten(reloaded)) != canon(rec):
        return None, 'REJECT %s 落盘文本再解析后不等价' % did
    info = {
        'id': did,
        'before_lines': len(raw_text.splitlines()),
        'after_lines': len(text.splitlines()),
        'before_sha': hashlib.sha256(canon(rec).encode('utf-8')).hexdigest()[:16],
        'after_sha': hashlib.sha256(canon(back).encode('utf-8')).hexdigest()[:16],
        'moved': {
            'what.claim': 1 if 'description' in rec else 0,
            'what.promise': 1 if 'promise' in (rec.get('expect') or {}) else 0,
            'how.do': len(rec.get('do') or []),
            'how.expect': len([k for k in ('given', 'calls', 'payload')
                               if k in (rec.get('expect') or {})]),
            'how.view': 1 if 'view' in rec else 0,
            'root.answers': len(rec.get('answers') or {}),
            'root.gaps': len(rec.get('gaps') or []),
            'root.keep': [k for k in ('effects', 'touch') if k in rec],
        },
    }
    safe.apply_text_change(path, text, (), write=not dry, backup_dir=bak,
                           mode='reformat', expected_sha=safe.sha_bytes(raw))
    return info, 'OK %s（%d 行 -> %d 行，等价）' % (
        did, info['before_lines'], info['after_lines'])


def selftest(root: Path, ai_root: Path) -> int:
    assert canon({'b': 1, 'a': [1, 2]}) == canon({'a': [1, 2], 'b': 1})
    info, msg = migrate('__d10_selftest_missing__', True, root, ai_root)
    assert info is None and msg.startswith('MISSING'), msg
    return selftest_ok('split_demand_yaml', 'canon 归一与缺失文件 fail-closed')


@safe.transactional
def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    argv, root, ai_root = prepare(argv, USAGE, selftest)
    safe.validate_cli(argv, '--all')
    args = [a for a in argv if not a.startswith('--')]
    dry = '--write' not in argv
    ids = PILOT if (not args or '--all' in argv) else args
    if '--all' in argv and not args:
        dem = os.path.join(str(root), 'ai_new', 'modules', 'agent_common', 'demand_engine',
                           'data', 'demands')
        ids = sorted(n[:-5] for n in os.listdir(dem) if n.endswith('.yaml'))
    infos, bad = [], 0
    for did in ids:
        info, msg = migrate(did, dry, root, ai_root)
        print(msg)
        if info:
            infos.append(info)
        elif not msg.startswith("SKIP"):
            bad += 1
    if bad:
        return 1
    if infos and not dry:
        report = os.path.join(str(ai_root), 'batches', 'yaml-split-diff.md')
        lines = [u'# 需求 yaml what/how 拆分（试点 %d 条）' % len(infos), u'',
                 u'判据：逐条 `flatten(split(x)) == x`（YAML 归一化后深比较）成立才落盘；'
                 u'before_sha 与 after_sha 是等价性指纹（两者必然相同，不同则拒写）。', u'',
                 u'| id | 行数 before→after | what.claim | what.promise | how.do 步 | how.expect 键 | how.view | 根 answers/gaps | 根保留 | 等价指纹 |',
                 u'|---|---|---|---|---|---|---|---|---|---|']
        for i in infos:
            m = i['moved']
            lines.append(u'| %s | %d→%d | %d | %d | %d | %d | %d | %d/%d | %s | %s |'
                         % (i['id'], i['before_lines'], i['after_lines'],
                            m['what.claim'], m['what.promise'], m['how.do'],
                            m['how.expect'], m['how.view'], m['root.answers'],
                            m['root.gaps'], ','.join(m['root.keep']) or '—',
                            i['before_sha']))
        lines += [u'', u'备份：`<ai-root>/spec-out/_yaml-before-split/<id>.yaml.*`（首次迁移前的原件，之后再跑不覆盖）。']
        os.makedirs(os.path.dirname(report), exist_ok=True)
        safe._commit(report, safe._hash(safe._snapshot(report)), ('\n'.join(lines) + '\n').encode())
        print('report: %s' % report)
    print('%s %d 条' % ('DRY' if dry else 'DONE', len(infos)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
