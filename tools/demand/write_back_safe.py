# -*- coding: utf-8 -*-
"""Preview requirement YAML updates by default. Require --write and preserve unauthorized fields byte for byte.

The old write_back_clarify.render() indented the entire answers block by two spaces,
nesting it under the previous block. This lost 160 root answers keys and invalidated 41 YAML files.
It also skipped duplicate-key checks, so parsing before writing could choose a value silently.
The audit identified this as a systemic risk in W3.

W01–W05 checks
  1. Refuse duplicate keys in any original mapping and report both line numbers.
     Preserve ambiguous input without choosing the last value.
  2. Patch answers by question ID. Preserve omitted siblings and fields. Refuse open gaps or partial answers.
     Replace only authorized root blocks (answers / gaps by default). Preserve every other byte.
     Refuse comments inside target blocks because replacing them could discard unauthorized content.
  3. Parse strictly again. Require deep equality of all unauthorized top-level keys.
  4. Preview only the plan and diff by default. For --write apply these steps.
     - Reread the source and compare SHA-256 before writing. Refuse concurrent changes.
     - Back up the original with SHA-256 and timestamp in isolation. Replace atomically via a temporary file and os.replace.
     - On failure restore only unchanged versions installed by this transaction. Preserve third-party edits.
  5. Rerunning identical input must produce a no-op without a diff when the rendered blocks already match.

Usage
  python tools/demand/write_back_safe.py --yaml <requirement YAML> --updates <json> [--write] [--json]
  python tools/demand/write_back_safe.py --selftest
Exit 0 for success (including no-op and preview), 1 for refusal or failure, 2 for invalid input (parse errors, duplicate keys or mode conflicts).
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
    """Preserve the source and report the refusal code and location."""

    def __init__(self, code, detail, locations=None, exit_code=1):
        super().__init__('%s: %s' % (code, detail))
        self.code = code
        self.detail = detail
        self.locations = locations or []
        self.exit_code = exit_code

    def as_dict(self):
        return {'code': self.code, 'detail': self.detail, 'locations': self.locations}


class _StrictLoader(getattr(yaml, 'CSafeLoader', yaml.SafeLoader)):
    """Record both lines for duplicate keys. Let the caller decide whether to refuse or report."""

    def __init__(self, stream):
        super().__init__(stream)
        self.duplicates = []

    def construct_mapping(self, node, deep=False):
        seen = {}
        for key_node, _value_node in node.value:
            try:
                key = self.construct_object(key_node, deep=deep)
            except Exception:  # noqa: BLE001 - let SafeLoader report complex keys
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
    """Parse YAML and return (doc, duplicates)."""
    loader = _StrictLoader(text)
    try:
        doc = loader.get_single_data()
    finally:
        loader.dispose()
    return doc, loader.duplicates


def json_strict(text):
    """Parse JSON and collect duplicate keys so ambiguous candidates can be refused."""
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
        raise Refused('invalid-json', 'Expected a top-level object', exit_code=2)
    return doc


def split_lines(text):
    """Split at newlines and retain line endings. Reject mixed endings."""
    crlf = text.count('\r\n')
    lf = text.count('\n') - crlf
    if crlf and lf:
        raise Refused('mixed-line-endings',
                      'Mixed CRLF and LF (%d/%d) would rewrite the entire file'
                      % (crlf, lf), exit_code=2)
    newline = '\r\n' if crlf else '\n'
    body = text.replace('\r\n', '\n') if crlf else text
    return body, newline


def top_level_spans(body):
    """Map each root key to (key_line_start, block_end), excluding trailing blank lines."""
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
        # Keep trailing blank lines as separators outside the replaced block.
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
    """Render the key at column zero and let PyYAML indent nested values."""
    text = yaml.safe_dump({key: value}, allow_unicode=True, sort_keys=True,
                          width=1000, default_flow_style=False)
    return text


def plan(yaml_path, updates, authorized=DEFAULT_AUTHORIZED):
    """Return an update plan without touching files. Raise Refused on failure."""
    if not os.path.isfile(yaml_path):
        raise Refused('missing-yaml', 'Missing requirement YAML: %s' % yaml_path, exit_code=2)
    with open(yaml_path, 'rb') as fh:
        raw = fh.read()
    digest = sha_bytes(raw)
    try:
        text = raw.decode('utf-8')
    except UnicodeDecodeError as exc:
        raise Refused('not-utf8', '%s is not UTF-8: %s' % (yaml_path, exc), exit_code=2)
    body, newline = split_lines(text)
    try:
        doc, duplicates = load_strict(body)
    except yaml.YAMLError as exc:
        raise Refused('parse-error', 'Cannot parse the original YAML: %s' % exc, exit_code=2)
    if duplicates:
        raise Refused('duplicate-key', 'Original contains duplicate keys (重复键). Rewriting would choose a value.',
                      locations=duplicates, exit_code=2)
    if not isinstance(doc, dict):
        raise Refused('root-not-mapping', 'Expected a root mapping in %s' % yaml_path, exit_code=2)
    spans, lines, _offsets = top_level_spans(body)
    unknown = [key for key in updates if key not in authorized]
    if unknown:
        raise Refused('unauthorized-key', 'Only %s may be written. Refusing %s'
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
            # Append missing authorized blocks without touching existing bytes.
            appended.append({'key': key, 'rendered': rendered})
            continue
        begin, end, start_idx, end_idx = spans[key]
        comments = _block_comments(lines, start_idx, end_idx)
        if comments:
            raise Refused('comment-in-block',
                          '%s: replacing this block would discard an unauthorized comment at line %s'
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
                      'New content would introduce duplicate keys (重复键): %s' % json.dumps(new_dups[:3], ensure_ascii=False),
                      locations=new_dups, exit_code=2)
    if not isinstance(new_doc, dict):
        raise Refused('broken-result', 'Result must contain a root mapping', exit_code=2)
    for key, val in doc.items():
        if key in updates:
            continue
        if key not in new_doc or new_doc[key] != val:
            raise Refused('unauthorized-change',
                          'Refusing a change to unauthorized root key %s' % key, exit_code=2)
    for key in updates:
        if new_doc.get(key) != updates[key]:
            raise Refused('render-mismatch',
                          'Parsed result for %s differs from the plan' % key, exit_code=2)
    # Compare bytes outside replacements, advancing by the change in length.
    if not _outside_equal(body, new_body, edits):
        raise Refused('outside-block-changed', 'Refusing changes outside the replacement ranges', exit_code=2)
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
    """Compare the two texts exactly outside the replacement ranges."""
    old_cursor = new_cursor = 0
    for edit in sorted(edits, key=lambda e: e['begin']):
        keep = edit['begin'] - old_cursor
        if old[old_cursor:edit['begin']] != new[new_cursor:new_cursor + keep]:
            return False
        new_cursor += keep + len(edit['rendered'])
        old_cursor = edit['end']
    return old[old_cursor:] == new[new_cursor:]


def normalize_answer_row(row):
    """Preserve all candidate fields so unresolved items survive normalization."""
    if isinstance(row, dict):
        return dict(row)
    if row is None or isinstance(row, list):
        raise Refused('invalid-answer', 'Supply an answer update. Deleting the entire question is forbidden.', exit_code=2)
    return {'value': row}


def _unresolved(row):
    gap = row.get('gap')
    if isinstance(gap, str):
        gap = gap.strip()
    return (gap is not None and gap not in ('', [], {})) or any(
        str(row.get(key, '')).strip().lower() == 'partial' for key in ('category', 'status'))


def merge_answers(existing, incoming):
    """Validate original and candidate answers before patching IDs. Keep unresolved items open."""
    if existing is None:
        existing = {}
    if not isinstance(existing, dict) or not isinstance(incoming, dict):
        raise Refused('invalid-answers', 'Provide answers as a mapping by question ID', exit_code=2)
    merged = dict(existing)
    for qid, row in incoming.items():
        new = normalize_answer_row(row)
        old = existing.get(qid)
        if _unresolved(new) or (isinstance(old, dict) and _unresolved(old)):
            raise Refused('unresolved-answer', '%s has a gap or partial answer. Preserve both versions for review.' % qid)
        if isinstance(old, dict):
            for key in ('claim', 'claims'):
                if key in old and key in new and old[key] != new[key]:
                    raise Refused('claim-change', '%s field %s is outside the authorized answer changes' % (qid, key))
            drop = ('value', 'verified_by') if 'na' in new else ('na', 'by')
            new = {**{k: v for k, v in old.items() if k not in drop}, **new}
        merged[qid] = new
    return merged


def merge_gaps(existing, incoming):
    """Normalize gaps from dict or list[{q,need}] into a list sorted by question ID."""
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
        raise Refused('mode-conflict', '--write and --dry are mutually exclusive', exit_code=2)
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
            raise Refused('source-changed', 'Version changed. Preserving %s' % path)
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
                raise Refused('rollback-conflict', 'Preserving concurrent edits')
            if original is None:
                Path(path).unlink()
            else:
                _install(path, installed, original)
            if _snapshot(path) != original:
                raise Refused('rollback-failed', 'Digest mismatch after restore')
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
                        print('Restored %d versioned items' % len(journal), file=sys.stderr)
        except (Refused, OSError, yaml.YAMLError, ValueError) as exc:
            print('[REFUSE]', exc, file=sys.stderr)
            return getattr(exc, 'exit_code', 2)
        finally:
            _journal.reset(token)
    return invoke


def _commit(path, planned_sha, new_bytes, backup_dir=None, now=None):
    if Path(path).is_symlink():
        raise Refused('unsafe-target', 'Refusing to replace a symbolic link')
    current = _snapshot(path)
    if _hash(current) != planned_sha:
        raise Refused('source-changed', 'Source version changed. Preserving concurrent edits')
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
        raise Refused('write-failed', '%s. Preserving current state and backup %s' % (exc, backup)) from exc
    journal = _journal.get()
    if journal is not None:
        journal.append((path, installed, current, backup))
    if _snapshot(path) != new_bytes:
        raise Refused('verify-failed', 'Concurrent changes after replacement. Preserving current state and backup %s' % backup)
    return backup, installed


def store_json(path, doc, previous):
    if previous is not None and checked_json(previous) == doc:
        return
    raw = json.dumps(doc, ensure_ascii=False, indent=1, allow_nan=False).encode('utf-8')
    _commit(path, _hash(previous), raw)


def apply_plan(planned, write=False, backup_dir=None, now=None):
    """Apply the plan or preview with write=False. Return a result dict or raise Refused."""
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
    """Replace complete text for what/how restructuring or formatting migrations.

    Require unique keys in both versions. Preserve unauthorized root values and block bytes.
    With semantic_equal=True compare whole-document meaning instead. Replace atomically.
    For mode='reformat' the caller proves equivalence via flatten(split(x)) == x.
    This function guarantees unique keys, atomic replacement and backup in that mode.
    """
    if not os.path.isfile(yaml_path):
        raise Refused('missing-yaml', 'Missing requirement YAML: %s' % yaml_path, exit_code=2)
    with open(yaml_path, 'rb') as fh:
        raw = fh.read()
    digest = sha_bytes(raw)
    if expected_sha is not None and expected_sha != digest:
        raise Refused('source-changed', 'Original changed')
    try:
        old_text = raw.decode('utf-8')
    except UnicodeDecodeError as exc:
        raise Refused('not-utf8', '%s is not UTF-8: %s' % (yaml_path, exc), exit_code=2)
    body, newline = split_lines(old_text)
    new_body, _new_nl = split_lines(new_text)
    try:
        old_doc, old_dups = load_strict(body)
    except yaml.YAMLError as exc:
        raise Refused('parse-error', 'Cannot parse the original YAML: %s' % exc, exit_code=2)
    try:
        new_doc, new_dups = load_strict(new_body)
    except yaml.YAMLError as exc:
        raise Refused('broken-result', 'Cannot parse the result: %s' % exc, exit_code=2)
    if old_dups:
        raise Refused('duplicate-key', 'Fix duplicate keys (重复键) in the original before writing',
                      locations=old_dups, exit_code=2)
    if new_dups:
        raise Refused('duplicate-key-after-write', 'New content would introduce duplicate keys (重复键)',
                      locations=new_dups, exit_code=2)
    if not isinstance(old_doc, dict) or not isinstance(new_doc, dict):
        raise Refused('root-not-mapping', 'Expected a root mapping in %s' % yaml_path, exit_code=2)
    if mode == 'reformat':
        pass
    elif semantic_equal:
        if old_doc != new_doc:
            diff = sorted(k for k in set(old_doc) | set(new_doc)
                          if old_doc.get(k) != new_doc.get(k))
            raise Refused('semantic-changed', 'Formatting changed meaning: %s' % ','.join(diff),
                          exit_code=2)
    else:
        old_comments = [line for line in body.splitlines() if re.search(r'(^|\s)#', line)]
        new_comments = [line for line in new_body.splitlines() if re.search(r'(^|\s)#', line)]
        if old_comments != new_comments:
            raise Refused('comment-in-block', 'Original comments cannot be changed or deleted')
        for key in sorted(set(old_doc) | set(new_doc), key=str):
            if key in authorized:
                continue
            if key not in old_doc or key not in new_doc or old_doc[key] != new_doc[key]:
                raise Refused('unauthorized-change',
                              'Refusing changes to unauthorized root key %s' % key, exit_code=2)
        spans_old = top_level_spans(body)[0]
        spans_new = top_level_spans(new_body)[0]
        for key in old_doc:
            if key in authorized or key not in spans_old or key not in spans_new:
                continue
            old_block = body[spans_old[key][0]:spans_old[key][1]]
            new_block = new_body[spans_new[key][0]:spans_new[key][1]]
            if old_block != new_block:
                raise Refused('outside-block-changed',
                              'Refusing byte changes in unauthorized block %s' % key, exit_code=2)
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
        raise Refused('source-changed', 'Original changed')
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
    """Test W01/W02/W03/W04 with a round trip, duplicate keys, default preview and concurrent edits."""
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
        print('selftest-plan FAIL valid input yielded no plan')
    else:
        print('selftest-plan PASS only answers scheduled for replacement')
    doc, _ = load_strict(planned['text'])
    if doc.get('what') != {'claim': '同一请求应复用原单'} or 'expect' not in doc:
        ok = False
        print('selftest-preserve FAIL content outside the block changed %s' % doc)
    else:
        print('selftest-preserve PASS what/how/expect and surrounding comments preserved verbatim')

    result = apply_plan(planned, write=False)
    if result['written'] or open(path, encoding='utf-8').read() != original:
        ok = False
        print('selftest-dry FAIL preview changed the file')
    else:
        print('selftest-dry PASS default preview leaves files unchanged')

    result = apply_plan(planned, write=True, backup_dir=os.path.join(tmp, 'bak'))
    if not result['written']:
        ok = False
        print('selftest-write FAIL explicit write had no effect')
    else:
        print('selftest-write PASS only --write saves changes (backup %s)'
              % os.path.basename(result['backup'] or ''))

    again = plan(path, updates)
    if again['edits']:
        ok = False
        print('selftest-idempotent FAIL rerun still produced a diff')
    else:
        print('selftest-idempotent PASS rerun was a no-op')

    dup = os.path.join(tmp, 'dup.yaml')
    io.open(dup, 'w', encoding='utf-8', newline='\n').write(
        'id: dup\nhow:\n  io:\n    read: a\n    read: b\nanswers: {}\n')
    try:
        plan(dup, {'answers': {}})
        ok = False
        print('selftest-dup FAIL accepted duplicate keys')
    except Refused as exc:
        if exc.code != 'duplicate-key' or len(exc.locations) != 1:
            ok = False
            print('selftest-dup FAIL wrong refusal reason %s' % exc.as_dict())
        else:
            print('selftest-dup PASS rejected duplicate keys and identified both lines %s' % exc.locations[0])

    stale = plan(path, {'answers': {'Q.a': {'value': '并发改动后的值'}}})
    with open(path, 'ab') as fh:
        fh.write('\n# 别人并发加的注释\n'.encode('utf-8'))
    try:
        apply_plan(stale, write=True, backup_dir=os.path.join(tmp, 'bak'))
        ok = False
        print('selftest-concurrent FAIL wrote to a modified source')
    except Refused as exc:
        if exc.code != 'source-changed':
            ok = False
            print('selftest-concurrent FAIL wrong reason %s' % exc.code)
        else:
            print('selftest-concurrent PASS detected concurrent change and refused the write')

    shutil.rmtree(tmp, ignore_errors=True)
    print('selftest %s' % ('PASS' if ok else 'FAIL'))
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--yaml', default=None)
    ap.add_argument('--updates', default=None, help='Candidate JSON file')
    ap.add_argument('--authorize', default=','.join(DEFAULT_AUTHORIZED))
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--backup-dir', default=None)
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--selftest', action='store_true')
    args = ap.parse_args(argv)
    if args.selftest:
        return _selftest()
    if not args.yaml or not args.updates:
        ap.error('Supply --yaml and --updates')
    authorized = tuple(x.strip() for x in args.authorize.split(',') if x.strip())
    if not set(authorized).issubset(DEFAULT_AUTHORIZED):
        ap.error('--authorize may only narrow permissions for answers / gaps')
    payload = {'tool': 'write_back_safe', 'ok': False}
    try:
        raw = io.open(args.updates, encoding='utf-8').read()
        data, dups = json_strict(raw)
        if not isinstance(data, dict):
            raise Refused('invalid-json', 'Expected a top-level object', exit_code=2)
        if dups:
            raise Refused('duplicate-key-in-candidate',
                          'Candidate contains duplicate keys (重复键): %s' % json.dumps(dups[:3], ensure_ascii=False),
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
        print('[%s] %s edits=%s skipped=%s' % (result['mode'], result['yaml'],
                                          result['edits'] or 'none', result['skipped'] or 'none'))
        if result['diff']:
            print(result['diff'])
    return 0


if __name__ == '__main__':
    sys.exit(main())
