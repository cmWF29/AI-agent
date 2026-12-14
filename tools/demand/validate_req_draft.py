# -*- coding: utf-8 -*-
"""Validate that drafts add only sourced material and preserve existing content.

For each <id>.yaml in <ai-root>/batches/req-draft/ check these conditions.

1. Preserve claim and promise verbatim.
2. Keep id / title / tags / enabled / callable / on / effects / answers / gaps unchanged.
3. Each new what list item and every how.io / how.errors / how.storage line needs
   an inline source comment. The existing source vocabulary remains supported.
       # Source: original "Exact phrase from the claim or promise"
       # Source: rule "Original project rule"
       # Source: platform ApiError
4. Require a list in what.unspecified, possibly empty, excluding completed subsections.
5. Permit changes only in the five what subsections, how.io / how.errors / how.storage
   and what.unspecified.

Usage: python tools/demand/validate_req_draft.py <id> [<id> ...] or --all
"""
import io
import os
import re
import sys
from pathlib import Path

import yaml

from _demand_common import prepare, selftest_ok  # noqa: E402

USAGE = """usage: validate_req_draft.py <id> [<id> ...] [--all] [--root PATH] [--ai-root PATH] [--selftest]"""
BUCKETS = ("observable", "forbidden", "inputs", "errors", "nfr")
PLATFORM = ("错误码命名", "纯函数无默认数据", "需求显性化", "ApiError", "业务 code")
PLATFORM += ("error code naming", "pure functions", "explicit requirements")
ENGLISH = re.compile(r'#\s*Source\s*:\s*(original|rule|platform)\b\s*([「"]?)(.*)$')
SRC = re.compile(r'#\s*来源\s*[:：]\s*(原句|项目规则|平台约定)\s*([「"]?)(.*)$')


def load(path):
    return yaml.safe_load(io.open(path, encoding='utf-8').read()) or {}


def check_sources(raw, base_text, promise=''):
    """Check each new line for a source. Match quoted original text verbatim.

    Check the five extensible what subsections and how.io / how.errors / how.storage.
    Exclude existing what.claim/promise/unspecified and how.do/expect/view/route lines.
    """
    problems = []
    lines = raw.splitlines()
    try:
        document = yaml.compose(raw, Loader=yaml.SafeLoader)
        scalars = [t for t in yaml.scan(raw, Loader=yaml.SafeLoader)
                   if isinstance(t, yaml.tokens.ScalarToken)]
    except yaml.YAMLError:
        return ["Invalid YAML in draft source"]
    if not isinstance(document, yaml.MappingNode):
        return ["Expected a draft mapping"]

    def check(mark, name):
        line = lines[mark.line]
        for marker in re.finditer(r'(?<!\S)#', line):
            pos = mark.index - mark.column + marker.start()
            if any(t.start_mark.index <= pos < t.end_mark.index for t in scalars):
                continue
            fragment = line[marker.start():]
            match = ENGLISH.match(fragment) or SRC.match(fragment)
            if match:
                problems.extend(_judge(mark.line + 1, match, (base_text, promise)))
                return
            break
        problems.append(f"Line {mark.line + 1} lacks a source for {name}")

    def descendants(node, name):
        if isinstance(node, yaml.SequenceNode):
            children = [(v, v) for v in node.value]
        elif isinstance(node, yaml.MappingNode):
            children = node.value
        else:
            return
        if node.flow_style and children:
            problems.append(f"Line {node.start_mark.line + 1} needs a separate source line per item in {name}")
            return
        for key, child in children:
            if key.start_mark.index < node.start_mark.index or child.start_mark.index < node.start_mark.index:
                problems.append(f"Use a local source for each item in {name}")
                continue
            check(key.start_mark, name)
            if child is node:
                problems.append(f"Recursive source in {name}")
                continue
            descendants(child, name)

    for section, mapping in document.value:
        if section.value not in ("what", "how"):
            continue
        if not isinstance(mapping, yaml.MappingNode):
            problems.append(f"Expected a mapping in {section.value}")
            continue
        selected = BUCKETS if section.value == "what" else ("io", "errors", "storage")
        for key, value in mapping.value:
            if key.value not in selected:
                continue
            name = f"{section.value}.{key.value}"
            if value.start_mark.index < key.start_mark.index:
                problems.append(f"Use local source lines for {name}")
                continue
            check(key.start_mark, name)
            descendants(value, name)
    return problems


def _judge(no, m, sources):
    out = []
    kind, opener, quote = m.groups()
    if kind in ('原句', 'original'):
        quote = quote.rstrip()
        if opener:
            quote = quote.removesuffix('」' if opener == '「' else '"')
        if not quote.strip() or not any(quote in text for text in sources):
            out.append('Line %d %s does not match claim/promise verbatim: %s' % (no, kind, quote[:40]))
        return out
    quote = quote.strip().rstrip('」"').strip()
    if kind in ('项目规则', 'rule'):
        if len(quote) < 6:
            out.append('Line %d %s lacks the original rule: %s' % (no, kind, quote[:40]))
    else:
        if not any(p in quote for p in PLATFORM):
            out.append('Line %d %s must identify the convention: %s' % (no, kind, quote[:40]))
    return out


def check_one(did, root, ai_root):
    dem = os.path.join(str(root), 'ai_new/modules/agent_common/demand_engine/data/demands')
    draft_dir = os.path.join(str(ai_root), 'batches', 'req-draft')
    main_p = os.path.join(dem, did + '.yaml')
    draft_p = os.path.join(draft_dir, did + '.yaml')
    if not os.path.isfile(draft_p):
        return ['Draft missing: %s' % draft_p]
    main = load(main_p)
    draft = load(draft_p)
    raw = io.open(draft_p, encoding='utf-8').read()
    problems = []

    what = draft.get('what') or {}
    mwhat = main.get('what') or {}
    for key in ('claim', 'promise'):
        if str(what.get(key) or '') != str(mwhat.get(key) or ''):
            problems.append('%s changed. Preserve it verbatim.' % key)
    for key in ('id', 'title', 'tags', 'enabled', 'callable', 'on', 'effects', 'answers',
                'gaps'):
        if main.get(key) != draft.get(key):
            problems.append('Field %s differs from the original' % key)

    how = draft.get('how') or {}
    mhow = main.get('how') or {}
    for key in mhow:
        if key not in ('io', 'errors', 'storage') and how.get(key) != mhow.get(key):
            problems.append('how.%s changed outside io/errors/storage' % key)
    for key in how:
        if key not in mhow and key not in ('io', 'errors', 'storage'):
            problems.append('Unauthorized addition to how: %s' % key)

    for key in what:
        if key not in BUCKETS + ('claim', 'promise', 'unspecified'):
            problems.append('Unauthorized section under what: %s' % key)

    unspec = what.get('unspecified')
    if not isinstance(unspec, list):
        problems.append('what.unspecified must be a list')
        unspec = []
    filled = [b for b in BUCKETS if what.get(b)]
    for b in unspec:
        if b in filled:
            problems.append('unspecified lists completed subsection %s' % b)
    for b in BUCKETS:
        if not what.get(b) and b not in unspec:
            problems.append('Empty subsection %s missing from unspecified' % b)

    problems += check_sources(raw, str(mwhat.get('claim') or ''), str(mwhat.get('promise') or ''))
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
    print('Total %d, failures %d' % (len(ids), bad))
    return 0 if bad == 0 else 1


def selftest(root: Path, ai_root: Path) -> int:
    raw = ("what:\n"
           "  observable: # 来源: 项目规则「自测规则说明」\n"
           "    - x # 来源: 原句「测试原句」\n")
    assert check_sources(raw, "测试原句") == []
    bad = "what:\n  observable:\n    - x\n"
    assert check_sources(bad, "测试原句")
    claim, promise = "We are not able", "two  words here"
    prefix = "what:\n  observable: # 来源：平台约定 ApiError\n    - x # 来源: 原句"
    for phrase in ('「not able」', '"two  words"', 'words here'):
        assert check_sources(prefix + phrase, claim, promise) == []
    for phrase in ('notable', 'not  able', 'two words', 'able two', ' not able ', ''):
        problems = check_sources(prefix + '「' + phrase + '」', claim, promise)
        assert len(problems) == 1 and 'Line 3 原句 does not match' in problems[0]
    assert check_sources(raw.replace('测试原句', '测试 原句'), "测试原句")
    for width in (2, 4, 6):
        pad = ' ' * width
        header = f'what:\n{pad}"observable": # Source: platform ApiError\n'
        task = f'{pad}  - ok # Source: original "not able"'
        assert not check_sources(header + task, claim)
        assert check_sources(header + task.split('#')[0], claim)
        assert check_sources(header + task.replace("not able", "notable"), claim)
        assert check_sources(header + pad + '  - "ok # Source: original not able"', claim)
    assert check_sources('how:\n    storage:\n      - missing', claim)
    assert check_sources('what: {observable: [no, evidence]}', claim)
    return selftest_ok("validate_req_draft", "static checks for source comments")


def cli(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    argv, root, ai_root = prepare(argv, USAGE, selftest)
    return main(argv, root, ai_root)


if __name__ == '__main__':
    sys.exit(cli())
