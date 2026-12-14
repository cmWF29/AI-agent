# -*- coding: utf-8 -*-
"""需求 yaml 的安全写回：默认只预演，显式 --write 才落盘；未授权字段一个字节都不许动。

为什么重写：旧 `write_back_clarify.render()` 把整个 answers 块按两个空格缩进后拼回，
顶层键被缩进吃进上一块（实测 160 份失去顶层 answers、41 份直接不是合法 YAML）；
写前也不查原件是否已有重复键，解析后覆盖等于替原件"选一个值"。审计把这条列为
W3 的系统性风险。

本模块的判据（W01–W05）：
  1. 先查重复键：原件里任何映射出现同名键 → 拒写，报出两处行号。原件已歧义时
     保留现场，不解析后覆盖、不自动取最后一个值。
  2. answers 按题号补丁合并，省略兄弟题或字段不能删除它们。带未决 gap 或 partial 的答案拒写。
     只替换被授权的顶层块（默认 answers / gaps），块外字节逐字不变；块内出现
     注释 → 拒写（注释是未授权内容，不能被静默丢弃）。
  3. 写后重新做一次严格解析，逐键比对：未授权顶层键必须与新文件深相等，否则拒写。
  4. 默认 dry-run：只输出计划与 diff。显式 --write 才落盘，且：
     - 落盘前重读源文件并比对 sha256（期间有人编辑 → 拒写，不覆盖并发编辑）；
     - 先备份原件到隔离目录（带 sha256 与时间戳），再原子替换（临时文件 + os.replace）；
     - 失败时仅恢复本事务已安装且版本未变的文件，保留第三方编辑。
  5. 重复运行同一输入：第二次渲染结果与现有块逐字相同 → no-op，不产生 diff。

用法：
  python tools/demand/write_back_safe.py --yaml <需求 yaml> --updates <json> [--write] [--json]
  python tools/demand/write_back_safe.py --selftest
退出码：0 通过（含 no-op / 预演）；1 拒写或失败；2 输入无效（解析失败、重复键、模式冲突）。
"""
from __future__ import annotations

import argparse
import difflib
import functools
import re
from contextvars import ContextVar
from pathlib import Path
import hashlib
import io
import json
import os
import shutil
import sys
import tempfile
import time

import yaml

DEFAULT_AUTHORIZED = ('answers', 'gaps')
TOP_KEY_RE = None


class Refused(Exception):
    """拒写：保留现场，指出原因码与位置。"""

    def __init__(self, code, detail, locations=None, exit_code=1):
        super().__init__('%s: %s' % (code, detail))
        self.code = code
        self.detail = detail
        self.locations = locations or []
        self.exit_code = exit_code

    def as_dict(self):
        return {'code': self.code, 'detail': self.detail, 'locations': self.locations}


class _StrictLoader(getattr(yaml, 'CSafeLoader', yaml.SafeLoader)):
    """记录重复键的两处行号；不抛异常，交给调用方决定拒写还是报告。"""

    def __init__(self, stream):
        super().__init__(stream)
        self.duplicates = []

    def construct_mapping(self, node, deep=False):
        seen = {}
        for key_node, _value_node in node.value:
            try:
                key = self.construct_object(key_node, deep=deep)
            except Exception:  # noqa: BLE001 —— 复杂键交给 SafeLoader 自己报错
                continue
            if not isinstance(key, (str, int, float, bool, type(None))):
                continue
            if key in seen:
                self.duplicates.append({
                    'key': str(key),
                    'first_line': seen[key].start_mark.line + 1,
                    'second_line': key_node.start_mark.line + 1,
                })
            else:
                seen[key] = key_node
        return super().construct_mapping(node, deep=deep)


def sha_bytes(data):
    return hashlib.sha256(data).hexdigest()


def load_strict(text):
    """解析 + 收集重复键。返回 (doc, duplicates)。"""
    loader = _StrictLoader(text)
    try:
        doc = loader.get_single_data()
    finally:
        loader.dispose()
    return doc, loader.duplicates


def json_strict(text):
    """解析 JSON 并收集重复键（候选答案自己引入重复键也要拒）。"""
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise Refused('invalid-json', str(exc), exit_code=2) from exc
    # Only scan validated JSON. Each object owns its own key map, including array members.
    dups, stack = [], []
    for token in re.finditer(r'"(?:\\.|[^"\\])*"|[{}]', text):
        raw = token.group()
        if raw == '{':
            stack.append({})
        elif raw == '}':
            stack.pop()
        elif re.compile(r'\s*:').match(text, token.end()):
            key = json.loads(raw)
            seen = stack[-1]
            if key in seen:
                first, second = seen[key], token.start()
                dups.append({'key': key, 'first_line': text.count('\n', 0, first) + 1,
                             'second_line': text.count('\n', 0, second) + 1,
                             'first_offset': first, 'second_offset': second})
            else:
                seen[key] = token.start()
    return data, dups


def checked_json(raw):
    doc, dups = json_strict(raw.decode('utf-8'))
    if dups:
        raise Refused('duplicate-key-in-candidate', str(dups), dups, 2)
    if not isinstance(doc, dict):
        raise Refused('invalid-json', '顶层不是对象', exit_code=2)
    return doc


def split_lines(text):
    """按 \\n 切行，保留行尾信息；混合行尾直接判无效（不做猜测）。"""
    crlf = text.count('\r\n')
    lf = text.count('\n') - crlf
    if crlf and lf:
        raise Refused('mixed-line-endings',
                      '文件里同时有 CRLF 与 LF（%d/%d）：改一行会连带重写整份，拒写'
                      % (crlf, lf), exit_code=2)
    newline = '\r\n' if crlf else '\n'
    body = text.replace('\r\n', '\n') if crlf else text
    return body, newline


def top_level_spans(body):
    """顶层块的字符区间：{key: (key_line_start, block_end)}，block_end 不含块尾空行。"""
    import re
    pattern = re.compile(r'^([A-Za-z_][A-Za-z0-9_.\-]*)\s*:(\s|$)')
    lines = body.splitlines(keepends=True)
    offsets, pos = [], 0
    for line in lines:
        offsets.append(pos)
        pos += len(line)
    starts = []
    for idx, line in enumerate(lines):
        m = pattern.match(line)
        if m and not line.startswith((' ', '\t', '#')):
            starts.append((m.group(1), idx))
    spans = {}
    for order, (key, idx) in enumerate(starts):
        begin = offsets[idx]
        end_line = (starts[order + 1][1] - 1) if order + 1 < len(starts) else len(lines) - 1
        end = offsets[end_line] + len(lines[end_line])
        # 块尾的空行不算块内容：它们属于分隔，替换时保留
        while end_line > idx and not lines[end_line].strip():
            end -= len(lines[end_line])
            end_line -= 1
        spans[key] = (begin, end, idx, end_line)
    return spans, lines, offsets


def _block_comments(lines, start_idx, end_idx):
    out = []
    for idx in range(start_idx, end_idx + 1):
        stripped = lines[idx].strip()
        if re.search(r'(^|\s)#', stripped):
            out.append(idx + 1)
    return out


def render_key(key, value):
    """把一个顶层键渲染成块。键顶格，嵌套由 PyYAML 自己缩进（不再手工加两格）。"""
    text = yaml.safe_dump({key: value}, allow_unicode=True, sort_keys=True,
                          width=1000, default_flow_style=False)
    return text


def plan(yaml_path, updates, authorized=DEFAULT_AUTHORIZED):
    """生成写回计划。不动任何文件。返回 dict，失败抛 Refused。"""
    if not os.path.isfile(yaml_path):
        raise Refused('missing-yaml', '需求 yaml 不存在：%s' % yaml_path, exit_code=2)
    with open(yaml_path, 'rb') as fh:
        raw = fh.read()
    digest = sha_bytes(raw)
    try:
        text = raw.decode('utf-8')
    except UnicodeDecodeError as exc:
        raise Refused('not-utf8', '%s 不是 UTF-8：%s' % (yaml_path, exc), exit_code=2)
    body, newline = split_lines(text)
    try:
        doc, duplicates = load_strict(body)
    except yaml.YAMLError as exc:
        raise Refused('parse-error', '原件解析失败（不是合法 YAML）：%s' % exc, exit_code=2)
    if duplicates:
        raise Refused('duplicate-key', '原件已有重复键：解析后覆盖等于替原件选一个值',
                      locations=duplicates, exit_code=2)
    if not isinstance(doc, dict):
        raise Refused('root-not-mapping', '顶层不是映射：%s' % yaml_path, exit_code=2)
    spans, lines, _offsets = top_level_spans(body)
    unknown = [key for key in updates if key not in authorized]
    if unknown:
        raise Refused('unauthorized-key', '只允许写 %s，拒绝 %s'
                      % (', '.join(authorized), ', '.join(unknown)), exit_code=2)
    if 'answers' in updates:
        # Apply the patch to the exact version read for this plan, including direct CLI writes.
        updates = dict(updates, answers=merge_answers(doc.get('answers'), updates['answers']))
    edits, skipped = [], []
    appended = []
    for key in sorted(updates):
        if key in doc and doc[key] == updates[key] and render_key(key, doc[key]) == render_key(key, updates[key]):
            skipped.append({'key': key, 'reason': 'no-op'})
            continue
        rendered = render_key(key, updates[key])
        if key not in spans:
            # 授权块缺省时可以补：追加到文件末尾，块外字节仍逐字不变
            appended.append({'key': key, 'rendered': rendered})
            continue
        begin, end, start_idx, end_idx = spans[key]
        comments = _block_comments(lines, start_idx, end_idx)
        if comments:
            raise Refused('comment-in-block',
                          '%s: 块内第 %s 行是注释：注释属未授权内容，替换会静默丢弃它'
                          % (key, ','.join(str(c) for c in comments)),
                          locations=[{'key': key, 'line': c} for c in comments], exit_code=2)
        original = body[begin:end]
        if rendered.rstrip('\n') == original.rstrip('\n'):
            skipped.append({'key': key, 'reason': 'no-op'})
            continue
        edits.append({'key': key, 'begin': begin, 'end': end,
                      'original': original, 'rendered': rendered})
    new_body = body
    for edit in sorted(edits, key=lambda e: e['begin'], reverse=True):
        new_body = new_body[:edit['begin']] + edit['rendered'] + new_body[edit['end']:]
    if appended:
        chunk = ('' if new_body.endswith('\n') else '\n') \
            + ''.join('\n' + item['rendered'] for item in appended)
        new_body = new_body + chunk
        edits.append({'key': '+'.join(item['key'] for item in appended),
                      'begin': len(body), 'end': len(body), 'original': '',
                      'rendered': chunk, 'appended': True})
    new_doc, new_dups = load_strict(new_body)
    if new_dups:
        raise Refused('duplicate-key-after-write',
                      '新内容会产生重复键：%s' % json.dumps(new_dups[:3], ensure_ascii=False),
                      locations=new_dups, exit_code=2)
    if not isinstance(new_doc, dict):
        raise Refused('broken-result', '写后顶层不是映射，拒写', exit_code=2)
    for key, val in doc.items():
        if key in updates:
            continue
        if key not in new_doc or new_doc[key] != val:
            raise Refused('unauthorized-change',
                          '未授权顶层键 %s 的内容会变：拒写' % key, exit_code=2)
    for key in updates:
        if new_doc.get(key) != updates[key]:
            raise Refused('render-mismatch',
                          '%s 写后解析结果与计划不一致：拒写' % key, exit_code=2)
    # 块外字节：替换区间之外必须逐字相等（新串里区间长度已变，按增量推进游标）
    if not _outside_equal(body, new_body, edits):
        raise Refused('outside-block-changed', '替换区间之外的字节会变：拒写', exit_code=2)
    new_text = new_body.replace('\n', newline) if newline != '\n' else new_body
    return {
        'yaml': yaml_path, 'sha256': digest, 'new_sha256': sha_bytes(new_text.encode('utf-8')),
        'edits': edits, 'skipped': skipped, 'text': new_text,
        'diff': ''.join(difflib.unified_diff(
            body.splitlines(True), new_body.splitlines(True),
            fromfile='before/%s' % os.path.basename(yaml_path),
            tofile='after/%s' % os.path.basename(yaml_path))),
    }


def _outside_equal(old, new, edits):
    """比较两次文本在"被替换区间之外"的部分是否逐字相同。"""
    old_cursor = new_cursor = 0
    for edit in sorted(edits, key=lambda e: e['begin']):
        keep = edit['begin'] - old_cursor
        if old[old_cursor:edit['begin']] != new[new_cursor:new_cursor + keep]:
            return False
        new_cursor += keep + len(edit['rendered'])
        old_cursor = edit['end']
    return old[old_cursor:] == new[new_cursor:]


def normalize_answer_row(row):
    """保留所有候选字段，未决内容不能在规范化时消失。"""
    if isinstance(row, dict):
        return dict(row)
    if row is None or isinstance(row, list):
        raise Refused('invalid-answer', '题目更新必须是答案，不能删除整题', exit_code=2)
    return {'value': row}


def _unresolved(row):
    gap = row.get('gap')
    if isinstance(gap, str):
        gap = gap.strip()
    return (gap is not None and gap not in ('', [], {})) or any(
        str(row.get(key, '')).strip().lower() == 'partial' for key in ('category', 'status'))


def merge_answers(existing, incoming):
    """只覆盖候选题号。先核对原行和候选，再允许写入，拒绝把未决项改成已答。"""
    if existing is None:
        existing = {}
    if not isinstance(existing, dict) or not isinstance(incoming, dict):
        raise Refused('invalid-answers', 'answers 必须按题号提供映射', exit_code=2)
    merged = dict(existing)
    for qid, row in incoming.items():
        new = normalize_answer_row(row)
        old = existing.get(qid)
        if _unresolved(new) or (isinstance(old, dict) and _unresolved(old)):
            raise Refused('unresolved-answer', '%s 有未决 gap 或 partial，保留原件与候选，须先复核' % qid)
        if isinstance(old, dict):
            for key in ('claim', 'claims'):
                if key in old and key in new and old[key] != new[key]:
                    raise Refused('claim-change', '%s 的 %s 不在答案改写授权中' % (qid, key))
            drop = ('value', 'verified_by') if 'na' in new else ('na', 'by')
            new = {**{k: v for k, v in old.items() if k not in drop}, **new}
        merged[qid] = new
    return merged


def merge_gaps(existing, incoming):
    """gaps 两种形态（dict / list[{q,need}]）统一成按题号排序的列表。"""
    table = {}
    if isinstance(existing, dict):
        table.update({str(k): str(v) for k, v in existing.items()})
    elif isinstance(existing, list):
        for item in existing:
            if isinstance(item, dict) and item.get('q'):
                table[str(item['q'])] = str(item.get('need') or '')
    for key, val in (incoming or {}).items():
        table[str(key)] = str(val)
    return [{'q': key, 'need': table[key]} for key in sorted(table)]


_journal = ContextVar('writeback-journal', default=None)


def validate_cli(argv, *options):
    allowed = {'--write', '--dry', *options}
    if '--write' in argv and '--dry' in argv:
        raise Refused('mode-conflict', '--write 与 --dry 互斥', exit_code=2)
    for arg in argv:
        if arg not in allowed and not re.fullmatch(r'[\w][\w.-]*', arg):
            raise Refused('invalid-id-or-option', arg, exit_code=2)


def _snapshot(path):
    try:
        return Path(path).read_bytes()
    except FileNotFoundError:
        return None


def _hash(data):
    return None if data is None else sha_bytes(data)


def _install(path, expected, data):
    path = Path(path)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as fh:
        tmp = Path(fh.name)
        try:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        except BaseException:
            fh.close()
            tmp.unlink(missing_ok=True)
            raise
    try:
        if _hash(_snapshot(path)) != expected:
            raise Refused('source-changed', '版本变化，保留现场 %s' % path)
        if expected is None:
            os.link(tmp, path)  # atomic create without overwriting a concurrent creator
        else:
            os.replace(str(tmp), str(path))
    finally:
        tmp.unlink(missing_ok=True)


def _rollback(journal):
    conflicts = []
    for path, installed, original, backup in reversed(journal):
        try:
            if _hash(_snapshot(path)) != installed:
                raise Refused('rollback-conflict', '保留并发编辑')
            if original is None:
                Path(path).unlink()
            else:
                _install(path, installed, original)
            if _snapshot(path) != original:
                raise Refused('rollback-failed', '还原后摘要不符')
        except (OSError, Refused) as exc:
            conflicts.append((str(path), backup, str(exc)))
    if conflicts:
        raise Refused('rollback-conflict', str(conflicts))


def transactional(fn):
    """One CLI invocation owns one journal. Non-zero rc and interrupts unwind in reverse."""
    @functools.wraps(fn)
    def invoke(*args, **kwargs):
        if _journal.get() is not None:
            return fn(*args, **kwargs)
        journal = []
        token = _journal.set(journal)
        ok = False
        try:
            try:
                rc = fn(*args, **kwargs)
                ok = rc == 0
                return rc
            finally:
                if not ok:
                    _rollback(journal)
                    if journal:
                        print('已按版本恢复 %d 项' % len(journal), file=sys.stderr)
        except (Refused, OSError, yaml.YAMLError, ValueError) as exc:
            print('[REFUSE]', exc, file=sys.stderr)
            return getattr(exc, 'exit_code', 2)
        finally:
            _journal.reset(token)
    return invoke


def _commit(path, planned_sha, new_bytes, backup_dir=None, now=None):
    if Path(path).is_symlink():
        raise Refused('unsafe-target', '拒绝替换符号链接')
    current = _snapshot(path)
    if _hash(current) != planned_sha:
        raise Refused('source-changed', '源版本改变，保留并发编辑')
    folder = Path(backup_dir or Path(path).parent / '_hive-writeback-backup')
    backup = None
    installed = sha_bytes(new_bytes)
    try:
        if current is not None:
            folder.mkdir(parents=True, exist_ok=True)
            prefix = '%s.%s.%s.' % (Path(path).name, now or time.strftime('%Y%m%dT%H%M%S'), planned_sha[:12])
            with tempfile.NamedTemporaryFile(dir=folder, prefix=prefix, delete=False) as fh:
                fh.write(current)
                fh.flush()
                os.fsync(fh.fileno())
                backup = fh.name
        _install(path, planned_sha, new_bytes)
    except OSError as exc:
        raise Refused('write-failed', '%s，保留现场，备份 %s' % (exc, backup)) from exc
    journal = _journal.get()
    if journal is not None:
        journal.append((path, installed, current, backup))
    if _snapshot(path) != new_bytes:
        raise Refused('verify-failed', '替换后出现第三方改动，保留现场，备份 %s' % backup)
    return backup, installed


def store_json(path, doc, previous):
    if previous is not None and checked_json(previous) == doc:
        return
    raw = json.dumps(doc, ensure_ascii=False, indent=1, allow_nan=False).encode('utf-8')
    _commit(path, _hash(previous), raw)


def apply_plan(planned, write=False, backup_dir=None, now=None):
    """执行计划。write=False 只预演。返回结果 dict；失败抛 Refused。"""
    result = {'yaml': planned['yaml'], 'mode': 'write' if write else 'dry-run',
              'sha256_before': planned['sha256'], 'edits': [e['key'] for e in planned['edits']],
              'skipped': planned['skipped'], 'diff': planned['diff'],
              'backup': None, 'written': False}
    if not planned['edits']:
        result['reason'] = 'no-op'
        return result
    if not write:
        return result
    backup, after = _commit(planned['yaml'], planned['sha256'],
                            planned['text'].encode('utf-8'), backup_dir, now)
    result.update({'written': True, 'backup': backup, 'sha256_after': after})
    return result


def apply_text_change(yaml_path, new_text, authorized, write=False, backup_dir=None,
                      semantic_equal=False, mode='guarded', expected_sha=None):
    """整份文本替换的受控通道（what/how 重排、格式迁移走这里）。

    仍守三条：原件/新件都必须无重复键；非授权顶层键的语义与块内字节都不许变
    （semantic_equal=True 时只要求整份语义相等）；落盘走原子替换。
    mode='reformat' 用于纯格式迁移：等价性由调用方证明（flatten(split(x))==x），
    本函数只保证"无重复键 + 原子落盘 + 备份"。
    """
    if not os.path.isfile(yaml_path):
        raise Refused('missing-yaml', '需求 yaml 不存在：%s' % yaml_path, exit_code=2)
    with open(yaml_path, 'rb') as fh:
        raw = fh.read()
    digest = sha_bytes(raw)
    if expected_sha is not None and expected_sha != digest:
        raise Refused('source-changed', '原件已变更')
    try:
        old_text = raw.decode('utf-8')
    except UnicodeDecodeError as exc:
        raise Refused('not-utf8', '%s 不是 UTF-8：%s' % (yaml_path, exc), exit_code=2)
    body, newline = split_lines(old_text)
    new_body, _new_nl = split_lines(new_text)
    try:
        old_doc, old_dups = load_strict(body)
    except yaml.YAMLError as exc:
        raise Refused('parse-error', '原件解析失败（不是合法 YAML）：%s' % exc, exit_code=2)
    try:
        new_doc, new_dups = load_strict(new_body)
    except yaml.YAMLError as exc:
        raise Refused('broken-result', '写后内容解析失败：%s' % exc, exit_code=2)
    if old_dups:
        raise Refused('duplicate-key', '原件已有重复键，先修原件再写回',
                      locations=old_dups, exit_code=2)
    if new_dups:
        raise Refused('duplicate-key-after-write', '新内容会产生重复键',
                      locations=new_dups, exit_code=2)
    if not isinstance(old_doc, dict) or not isinstance(new_doc, dict):
        raise Refused('root-not-mapping', '顶层不是映射：%s' % yaml_path, exit_code=2)
    if mode == 'reformat':
        pass
    elif semantic_equal:
        if old_doc != new_doc:
            diff = sorted(k for k in set(old_doc) | set(new_doc)
                          if old_doc.get(k) != new_doc.get(k))
            raise Refused('semantic-changed', '纯排版迁移改动了语义：%s' % ','.join(diff),
                          exit_code=2)
    else:
        old_comments = [line for line in body.splitlines() if re.search(r'(^|\s)#', line)]
        new_comments = [line for line in new_body.splitlines() if re.search(r'(^|\s)#', line)]
        if old_comments != new_comments:
            raise Refused('comment-in-block', '不可删除或更改原件注释')
        for key in sorted(set(old_doc) | set(new_doc), key=str):
            if key in authorized:
                continue
            if key not in old_doc or key not in new_doc or old_doc[key] != new_doc[key]:
                raise Refused('unauthorized-change',
                              '未授权顶层键 %s 会变：拒写' % key, exit_code=2)
        spans_old = top_level_spans(body)[0]
        spans_new = top_level_spans(new_body)[0]
        for key in old_doc:
            if key in authorized or key not in spans_old or key not in spans_new:
                continue
            old_block = body[spans_old[key][0]:spans_old[key][1]]
            new_block = new_body[spans_new[key][0]:spans_new[key][1]]
            if old_block != new_block:
                raise Refused('outside-block-changed',
                              '未授权块 %s 的字节会变：拒写' % key, exit_code=2)
    rendered = new_body.replace('\n', newline) if newline != '\n' else new_body
    diff = ''.join(difflib.unified_diff(
        body.splitlines(True), new_body.splitlines(True),
        fromfile='before/%s' % os.path.basename(yaml_path),
        tofile='after/%s' % os.path.basename(yaml_path)))
    result = {'yaml': yaml_path, 'mode': 'write' if write else 'dry-run',
              'sha256_before': digest, 'diff': diff, 'backup': None, 'written': False,
              'edits': sorted((k for k in set(old_doc) | set(new_doc)
                               if k not in new_doc or k not in old_doc or old_doc[k] != new_doc[k]),
                              key=str), 'skipped': []}
    if not result['edits']:
        result['reason'] = 'no-op'
        return result
    if not write:
        return result
    backup, after = _commit(yaml_path, digest, rendered.encode('utf-8'), backup_dir)
    result.update({'written': True, 'backup': backup, 'sha256_after': after})
    return result


def write_one(yaml_path, updates, authorized=DEFAULT_AUTHORIZED, write=False, backup_dir=None, expected_sha=None):
    planned = plan(yaml_path, updates, authorized)
    if expected_sha is not None and expected_sha != planned['sha256']:
        raise Refused('source-changed', '原件已变更')
    return apply_plan(planned, write=write, backup_dir=backup_dir)


def write_many(items, authorized=DEFAULT_AUTHORIZED, write=False, backup_dir=None):
    """Preflight every member before installing the first. Never report rolled-back success."""
    journal, plans = [], []
    token = _journal.set(journal)
    try:
        for path, updates in items:
            plans.append(plan(path, updates, authorized))
        results = []
        for item in plans:
            path = item['yaml']
            results.append(apply_plan(item, write, backup_dir))
        return results, []
    except Refused as exc:
        try:
            _rollback(journal)
        except Refused as conflict:
            return [], [{'yaml': path, 'error': conflict.as_dict()}]
        return [], [{'yaml': path, 'error': exc.as_dict(), 'restored': len(journal)}]
    except BaseException:
        _rollback(journal)
        raise
    finally:
        _journal.reset(token)


def _selftest():
    """W01/W02/W03/W04 的最小反例：合法往返、重复键拒写、默认预演、并发改动拒写。"""
    tmp = tempfile.mkdtemp(prefix='hive-writeback-selftest-')
    ok = True
    path = os.path.join(tmp, 'demo.yaml')
    original = (
        '# 头注释，属于块外\n'
        'id: demo\n'
        'what:\n'
        '  claim: 同一请求应复用原单\n'
        'how:\n'
        '  io:\n'
        '    read: tickets\n'
        '    write: tickets\n'
        '\n'
        '# 块外注释\n'
        'answers:\n'
        '  Q.a:\n'
        '    value: |\n'
        '      多行答案\n'
        '      第二行\n'
        '    verified_by: test:t.py::f\n'
        '    claim: {kind: route, ref: demo.x}\n'
        '  Q.b:\n'
        '    na: 本条不写盘\n'
        '    by: 不写盘\n'
        'expect:\n'
        '  cases:\n'
        '  - given: g\n'
        '')
    io.open(path, 'w', encoding='utf-8', newline='\n').write(original)
    updates = {'answers': {'Q.a': {'value': '改后的值', 'verified_by': 'test:t.py::f',
                                   'claim': {'kind': 'route', 'ref': 'demo.x'}},
                           'Q.b': {'na': '本条不写盘', 'by': '不写盘'}}}
    planned = plan(path, updates)
    if not planned['edits']:
        ok = False
        print('selftest-plan FAIL：合法输入没有产生编辑计划')
    else:
        print('selftest-plan PASS：只计划替换 answers 块')
    doc, _ = load_strict(planned['text'])
    if doc.get('what') != {'claim': '同一请求应复用原单'} or 'expect' not in doc:
        ok = False
        print('selftest-preserve FAIL：块外内容变了 %s' % doc)
    else:
        print('selftest-preserve PASS：what/how/expect 与块外注释逐字保留')

    result = apply_plan(planned, write=False)
    if result['written'] or open(path, encoding='utf-8').read() != original:
        ok = False
        print('selftest-dry FAIL：预演改动了文件')
    else:
        print('selftest-dry PASS：默认预演不落盘')

    result = apply_plan(planned, write=True, backup_dir=os.path.join(tmp, 'bak'))
    if not result['written']:
        ok = False
        print('selftest-write FAIL：显式写入没落盘')
    else:
        print('selftest-write PASS：显式 --write 才落盘（备份 %s）'
              % os.path.basename(result['backup'] or ''))

    again = plan(path, updates)
    if again['edits']:
        ok = False
        print('selftest-idempotent FAIL：重复运行仍产生 diff')
    else:
        print('selftest-idempotent PASS：重复运行 no-op')

    dup = os.path.join(tmp, 'dup.yaml')
    io.open(dup, 'w', encoding='utf-8', newline='\n').write(
        'id: dup\nhow:\n  io:\n    read: a\n    read: b\nanswers: {}\n')
    try:
        plan(dup, {'answers': {}})
        ok = False
        print('selftest-dup FAIL：重复键没拒写')
    except Refused as exc:
        if exc.code != 'duplicate-key' or len(exc.locations) != 1:
            ok = False
            print('selftest-dup FAIL：拒写原因不对 %s' % exc.as_dict())
        else:
            print('selftest-dup PASS：重复键拒写并指出两处行号 %s' % exc.locations[0])

    stale = plan(path, {'answers': {'Q.a': {'value': '并发改动后的值'}}})
    with open(path, 'ab') as fh:
        fh.write('\n# 别人并发加的注释\n'.encode('utf-8'))
    try:
        apply_plan(stale, write=True, backup_dir=os.path.join(tmp, 'bak'))
        ok = False
        print('selftest-concurrent FAIL：源文件已被改动仍然写入')
    except Refused as exc:
        if exc.code != 'source-changed':
            ok = False
            print('selftest-concurrent FAIL：原因不对 %s' % exc.code)
        else:
            print('selftest-concurrent PASS：落盘前发现并发改动 → 拒写')

    shutil.rmtree(tmp, ignore_errors=True)
    print('selftest %s' % ('PASS' if ok else 'FAIL'))
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--yaml', default=None)
    ap.add_argument('--updates', default=None, help='候选 JSON 文件')
    ap.add_argument('--authorize', default=','.join(DEFAULT_AUTHORIZED))
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--backup-dir', default=None)
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--selftest', action='store_true')
    args = ap.parse_args(argv)
    if args.selftest:
        return _selftest()
    if not args.yaml or not args.updates:
        ap.error('需要 --yaml 与 --updates')
    authorized = tuple(x.strip() for x in args.authorize.split(',') if x.strip())
    if not set(authorized).issubset(DEFAULT_AUTHORIZED):
        ap.error('--authorize 只能缩小 answers / gaps 的权限范围')
    payload = {'tool': 'write_back_safe', 'ok': False}
    try:
        raw = io.open(args.updates, encoding='utf-8').read()
        data, dups = json_strict(raw)
        if not isinstance(data, dict):
            raise Refused('invalid-json', '顶层不是对象', exit_code=2)
        if dups:
            raise Refused('duplicate-key-in-candidate',
                          '候选答案自己就有重复键：%s' % json.dumps(dups[:3], ensure_ascii=False),
                          locations=dups, exit_code=2)
        result = write_one(args.yaml, data, authorized, args.write, args.backup_dir)
        payload.update(result, ok=True)
    except Refused as exc:
        payload.update({'error': exc.as_dict(), 'exit': exc.exit_code})
        if args.json:
            print(json.dumps(payload, ensure_ascii=False, indent=1))
        else:
            print('REFUSED %s：%s' % (exc.code, exc.detail))
            for loc in exc.locations:
                print('  at %s' % json.dumps(loc, ensure_ascii=False))
        return exc.exit_code
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=1))
    else:
        print('[%s] %s 编辑=%s 跳过=%s' % (result['mode'], result['yaml'],
                                          result['edits'] or '无', result['skipped'] or '无'))
        if result['diff']:
            print(result['diff'])
    return 0


if __name__ == '__main__':
    sys.exit(main())
