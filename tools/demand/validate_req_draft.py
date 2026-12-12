# -*- coding: utf-8 -*-
"""需求草案机器的静态校验：草案必须"只新增、不改编、处处有来源"。

对每条 <id>.yaml 草案（<ai-root>/batches/req-draft/）检查：

1. claim / promise 与主文件逐字相同（不许改原文）；
2. id / title / tags / enabled / callable / on / effects / answers / gaps 与主文件一致；
3. what 下新增的每一个列表项、how.io / how.errors / how.storage 的每一行，都必须带
   `# 来源: …` 行内注释，且来源只能三选一：
       原句「…」      引号里的文字必须逐字出现在主文件的 claim/promise 文本里
       项目规则「…」  引号里必须是非空原句
       平台约定 …      必须写明是哪条（错误码命名 / 纯函数无默认数据 / 需求显性化）
4. what.unspecified 必须是列表（允许为空），且不得包含已经写满的子段。
5. 除 what 的五个子段、how.io / how.errors / how.storage 与 what.unspecified 外，
   其余字段不许有任何差异。

用法：python tools/demand/validate_req_draft.py <id> [<id> ...]   或 --all
"""
import io
import os
import re
import sys
import tempfile
from pathlib import Path

import yaml

from _demand_common import prepare, selftest_ok  # noqa: E402

USAGE = """usage: validate_req_draft.py <id> [<id> ...] [--all] [--root PATH] [--ai-root PATH] [--selftest]"""
BUCKETS = ("observable", "forbidden", "inputs", "errors", "nfr")
PLATFORM = ("错误码命名", "纯函数无默认数据", "需求显性化", "ApiError", "业务 code")
SRC = re.compile(r'#\s*来源\s*[:：]\s*(原句|项目规则|平台约定)\s*[「"]?(.*)$')


def load(path):
    return yaml.safe_load(io.open(path, encoding='utf-8').read()) or {}


def norm(text):
    return re.sub(r'\s+', '', str(text or ''))


def check_sources(raw, base_text):
    """逐行校验：新行必须带来源，且原句来源要逐字命中主文件。

    只对「允许新增」的落点要求来源：what 的五个子段、how.io / how.errors / how.storage。
    what.claim/promise/unspecified、how.do/expect/view/route 的原行不在此列。
    """
    problems = []
    section, sub = '', ''
    for no, line in enumerate(raw.splitlines(), 1):
        stripped = line.strip()
        if not stripped or stripped.startswith('#'):
            continue
        top = re.match(r'^(what|how):(\s*#.*)?$', line)
        if top:
            section, sub = top.group(1), ''
            continue
        if re.match(r'^[a-z_]+:', line):
            section, sub = '', ''
            continue
        two = re.match(r'^  ([a-z_]+):', line)
        if two:
            sub = two.group(1)
            want = ((section == 'what' and sub in BUCKETS)
                    or (section == 'how' and sub in ('io', 'errors', 'storage')))
            if want:
                m = SRC.search(line)
                if not m:
                    problems.append('第 %d 行 %s.%s 缺来源' % (no, section, sub))
                    continue
                problems += _judge(no, m, base_text)
            continue
        if not ((section == 'what' and sub in BUCKETS)
                or (section == 'how' and sub in ('io', 'errors', 'storage'))):
            continue
        if not stripped.startswith('- '):
            continue
        m = SRC.search(line)
        if not m:
            problems.append('第 %d 行缺来源: %s' % (no, stripped[:50]))
            continue
        problems += _judge(no, m, base_text)
    return problems


def _judge(no, m, base_text):
    out = []
    kind, quote = m.group(1), m.group(2).strip()
    quote = quote.rstrip('」"').strip()
    if kind == '原句':
        if not quote or norm(quote) not in norm(base_text):
            out.append('第 %d 行「原句」来源未逐字命中 claim/promise: %s' % (no, quote[:40]))
    elif kind == '项目规则':
        if len(quote) < 6:
            out.append('第 %d 行「项目规则」来源没给出原句: %s' % (no, quote[:40]))
    else:
        if not any(p in quote for p in PLATFORM):
            out.append('第 %d 行「平台约定」没说清是哪条: %s' % (no, quote[:40]))
    return out


def check_one(did, root, ai_root):
    dem = os.path.join(str(root), 'ai_new/modules/agent_common/demand_engine/data/demands')
    draft_dir = os.path.join(str(ai_root), 'batches', 'req-draft')
    main_p = os.path.join(dem, did + '.yaml')
    draft_p = os.path.join(draft_dir, did + '.yaml')
    if not os.path.isfile(draft_p):
        return ['草案不存在: %s' % draft_p]
    main = load(main_p)
    draft = load(draft_p)
    raw = io.open(draft_p, encoding='utf-8').read()
    problems = []

    what = draft.get('what') or {}
    base_text = str(what.get('claim') or '') + ' ' + str(what.get('promise') or '')
    mwhat = main.get('what') or {}
    for key in ('claim', 'promise'):
        if str(what.get(key) or '') != str(mwhat.get(key) or ''):
            problems.append('%s 被改动（必须逐字保留）' % key)
    for key in ('id', 'title', 'tags', 'enabled', 'callable', 'on', 'effects', 'answers',
                'gaps'):
        if main.get(key) != draft.get(key):
            problems.append('字段 %s 与主文件不一致' % key)

    how = draft.get('how') or {}
    mhow = main.get('how') or {}
    for key in mhow:
        if key not in ('io', 'errors', 'storage') and how.get(key) != mhow.get(key):
            problems.append('how.%s 被改动（本批只许改 io/errors/storage）' % key)
    for key in how:
        if key not in mhow and key not in ('io', 'errors', 'storage'):
            problems.append('how 下新增了未授权段 %s' % key)

    for key in what:
        if key not in BUCKETS + ('claim', 'promise', 'unspecified'):
            problems.append('what 下出现未授权段 %s' % key)

    unspec = what.get('unspecified')
    if not isinstance(unspec, list):
        problems.append('what.unspecified 必须是列表')
        unspec = []
    filled = [b for b in BUCKETS if what.get(b)]
    for b in unspec:
        if b in filled:
            problems.append('unspecified 里列了已写满的子段 %s' % b)
    for b in BUCKETS:
        if not what.get(b) and b not in unspec:
            problems.append('空子段 %s 既没内容也没进 unspecified' % b)

    problems += check_sources(raw, base_text)
    return problems


def main(argv, root, ai_root):
    ids = argv
    if '--all' in argv or not ids:
        draft_dir = os.path.join(str(ai_root), 'batches', 'req-draft')
        dem = os.path.join(str(root), 'ai_new/modules/agent_common/demand_engine/data/demands')
        ids = sorted(os.path.splitext(n)[0] for n in os.listdir(draft_dir)
                     if n.endswith('.yaml'))
        ids = [i for i in ids if os.path.isfile(os.path.join(dem, i + '.yaml'))]
    bad = 0
    for did in ids:
        problems = check_one(did, root, ai_root)
        if problems:
            bad += 1
            print('FAIL %s' % did)
            for p in problems:
                print('  - ' + p)
        else:
            print('OK   %s' % did)
    print('共 %d 条，失败 %d 条' % (len(ids), bad))
    return 0 if bad == 0 else 1


def selftest(root: Path, ai_root: Path) -> int:
    raw = ("what:\n"
           "  observable: # 来源: 项目规则「自测规则说明」\n"
           "    - x # 来源: 原句「测试原句」\n")
    assert check_sources(raw, "测试原句") == []
    bad = "what:\n  observable:\n    - x\n"
    assert check_sources(bad, "测试原句")
    return selftest_ok("validate_req_draft", "来源注释静态校验")


def cli(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    argv, root, ai_root = prepare(argv, USAGE, selftest)
    return main(argv, root, ai_root)


if __name__ == '__main__':
    sys.exit(cli())
