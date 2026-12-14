# -*- coding: utf-8 -*-
"""共享差异读取器：一次改动 = 明确的树范围，或工作树；两者互斥，绝不混用。

为什么单独一层：变更类门禁（变更耦合、派生账本单改、CI 范围、断言冻结）必须
先回答同一个问题——"这次要判的到底是哪两棵树"。旧实现各自调用 `git status`，
量到的是"工作树此刻与 HEAD 的差"：干净签出里恒为空，等于什么都没判。审计
H01/H02 的两个观察（暂存 1 错、干净 0 错）就是这个口径的直接后果。

口径（docs/reports/2026-12-13-meta/README.md · W1）：
- 范围模式 `--base B --head H`：只读这两个对象，工作树另有相反改动也不影响。
- 工作树模式 `--worktree`：HEAD → 工作树，含暂存、未暂存、未跟踪路径。
- 默认 `auto`：工作树脏就用工作树；干净时退回 `HEAD^..HEAD`（干净签出里"本次
  改动"只能是最后一个提交）；两者都取不到时**判无效**，不判通过。

退出码约定（本仓门禁统一）：0 通过 / 1 违反既定规则 / 2 检查无效 / 3 待岗位裁决。
"""
from __future__ import annotations

import os
import subprocess
import sys
from dataclasses import dataclass, field

UNBORN = '0' * 40


class ScopeError(Exception):
    """检查无效（不是"通过"，也不是"违反"）。code 用于机读，detail 给人看。"""

    def __init__(self, code, detail):
        super().__init__('%s: %s' % (code, detail))
        self.code = code
        self.detail = detail


@dataclass
class Change:
    """一条路径变更。status 取 git 的 A/M/D/R/C/T；R/C 保留两端。"""

    status: str
    path: str
    old_path: str | None = None

    def as_dict(self):
        return {'status': self.status, 'path': self.path, 'old_path': self.old_path}


@dataclass
class Scope:
    """一次判定的范围：kind=range|worktree，changes 是这次改动的路径集。"""

    kind: str
    base: str | None
    head: str | None
    changes: list = field(default_factory=list)
    note: str = ''

    @property
    def paths(self):
        out = []
        for c in self.changes:
            for p in (c.old_path, c.path):
                if p and p not in out:
                    out.append(p)
        return out

    def as_dict(self):
        return {'kind': self.kind, 'base': self.base, 'head': self.head,
                'note': self.note, 'changes': [c.as_dict() for c in self.changes]}


def _git(root, *args, timeout=60):
    env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
    env.update(GIT_CONFIG_NOSYSTEM='1', GIT_TERMINAL_PROMPT='0')
    try:
        p = subprocess.run(['git', *args], cwd=str(root), capture_output=True,
                           timeout=timeout, env=env)
    except FileNotFoundError:
        raise ScopeError('git-missing', '环境里没有 git，无法判定改动范围')
    except subprocess.TimeoutExpired:
        raise ScopeError('git-timeout', 'git %s 超时' % ' '.join(args))
    return p.returncode, p.stdout, p.stderr


def _err_text(raw):
    return (raw or b'').decode('utf-8', 'replace').strip().replace('\n', ' | ')[:400]


def is_repo(root):
    rc, _, _ = _git(root, 'rev-parse', '--git-dir')
    return rc == 0


def head(root):
    rc, out, _ = _git(root, 'rev-parse', '--verify', '-q', 'HEAD')
    return out.decode().strip() if rc == 0 and out.strip() else None


def has_object(root, rev):
    if not rev or rev == UNBORN:
        return False
    rc, _, _ = _git(root, 'cat-file', '-e', '%s^{commit}' % rev)
    return rc == 0


def _require_object(root, rev, label):
    if not has_object(root, rev):
        raise ScopeError('missing-object',
                         '%s=%s 在本仓库取不到（浅克隆或缺对象）；范围无法确定，'
                         '不得退回干净工作树冒充"没有改动"' % (label, (rev or '')[:12]))


def _parse_name_status(raw, note=''):
    """解析 `git diff --name-status -z` 的 NUL 序列；重命名/复制保留两端。"""
    tokens = [t for t in raw.split(b'\x00')]
    out, i = [], 0
    while i < len(tokens):
        tok = tokens[i]
        if not tok.strip():
            i += 1
            continue
        status = tok.decode('utf-8', 'replace').strip()
        code = status[0]
        if code in ('R', 'C'):
            old = tokens[i + 1].decode('utf-8', 'surrogateescape')
            new = tokens[i + 2].decode('utf-8', 'surrogateescape')
            out.append(Change(code, new, old))
            i += 3
            continue
        path = tokens[i + 1].decode('utf-8', 'surrogateescape') if i + 1 < len(tokens) else ''
        if path:
            out.append(Change(code, path, None))
        i += 2
    return out


def endpoints(changes):
    """完整的移动记录保留在 Scope，分辖区检查时分别追踪两端。"""
    for c in changes:
        if c.old_path:
            if c.status == 'R':
                yield Change('D', c.old_path)
            yield Change('A', c.path)
        else:
            yield c


def _diff(root, *revs):
    rc, out, err = _git(root, 'diff', '--name-status', '-z', '-M', '--no-ext-diff', *revs)
    if rc != 0:
        raise ScopeError('git-diff-failed', _err_text(err) or 'git diff 返回 %d' % rc)
    return _parse_name_status(out)


def worktree_changes(root):
    """HEAD → 工作树：暂存 + 未暂存 + 未跟踪。"""
    if not is_repo(root):
        raise ScopeError('not-a-git-repo', '不是 git 仓库：%s' % root)
    rev = head(root)
    if rev is None:
        rc, out, err = _git(root, 'ls-files', '-z', '-c', '--others', '--exclude-standard')
        if rc != 0:
            raise ScopeError('git-ls-files-failed', _err_text(err))
        paths = [p for p in out.split(b'\x00') if p.strip()]
        return [Change('A', p.decode('utf-8', 'surrogateescape')) for p in sorted(paths)]
    if not has_object(root, rev):
        raise ScopeError('missing-object', 'HEAD 对象取不到：%s' % rev[:12])
    changes = _diff(root, rev)
    rc, out, err = _git(root, 'ls-files', '-z', '--others', '--exclude-standard')
    if rc != 0:
        raise ScopeError('git-ls-files-failed', _err_text(err))
    seen = {c.path for c in changes}
    for p in out.split(b'\x00'):
        if not p.strip():
            continue
        rel = p.decode('utf-8', 'surrogateescape')
        if rel not in seen:
            changes.append(Change('A', rel))
    return changes


def range_changes(root, base, head_rev):
    """base..head 两个提交之间的改动；只读这两个对象。"""
    if not is_repo(root):
        raise ScopeError('not-a-git-repo', '不是 git 仓库：%s' % root)
    if not base or not head_rev:
        raise ScopeError('incomplete-range', '--base 与 --head 必须同时给出')
    _require_object(root, base, 'base')
    _require_object(root, head_rev, 'head')
    if base == head_rev:
        return []
    return _diff(root, base, head_rev)


def parent_of(root, rev):
    rc, out, _ = _git(root, 'rev-parse', '--verify', '-q', '%s^1' % rev)
    return out.decode().strip() if rc == 0 and out.strip() else None


def merge_base(root, a, b):
    _require_object(root, a, 'base')
    _require_object(root, b, 'head')
    rc, out, _ = _git(root, 'merge-base', a, b)
    if rc != 0 or not out.strip():
        raise ScopeError('no-merge-base', '%s 与 %s 没有共同祖先' % (a[:12], b[:12]))
    return out.decode().strip()


def resolve(root, base=None, head_rev=None, worktree=False):
    """把命令行意图解析成唯一范围。冲突或取不到 → ScopeError（判无效）。"""
    if worktree and (base or head_rev):
        raise ScopeError('mode-conflict',
                         '--worktree 与 --base/--head 互斥：一次判定只能有一棵树范围')
    if bool(base) != bool(head_rev):
        raise ScopeError('incomplete-range', '--base 与 --head 必须成对给出')
    if worktree:
        changes = worktree_changes(root)
        return Scope('worktree', head(root), None, changes,
                     note='工作树范围（暂存+未暂存+未跟踪）')
    if base and head_rev:
        changes = range_changes(root, base, head_rev)
        return Scope('range', base, head_rev, changes,
                     note='提交范围 %s..%s' % (base[:12], head_rev[:12]))
    # auto：脏树看工作树，干净树看最后一个提交
    if not is_repo(root):
        raise ScopeError('not-a-git-repo', '不是 git 仓库：%s' % root)
    rev = head(root)
    dirty = worktree_changes(root)
    if dirty:
        return Scope('worktree', rev, None, dirty, note='auto：工作树有改动，按工作树判')
    prev = parent_of(root, rev) if rev else None
    if not prev:
        return Scope('range', None, rev, [], note='auto：没有父提交可比较，范围为初始提交')
    return Scope('range', prev, rev, range_changes(root, prev, rev),
                 note='auto：工作树干净，按最后一个提交 %s..%s 判' % (prev[:12], rev[:12]))


def read(root, rev, path):
    """读某棵树上的一条路径；不存在返回 None，存在返回 bytes。"""
    if not path:
        return None
    if rev is None:
        full = os.path.join(str(root), path)
        if not os.path.isfile(full):
            return None
        with open(full, 'rb') as fh:
            return fh.read()
    rc, out, _ = _git(root, 'cat-file', '-p', '%s:%s' % (rev, path))
    return out if rc == 0 else None


def text(root, rev, path):
    raw = read(root, rev, path)
    if raw is None:
        return None
    return raw.decode('utf-8', 'ignore')


def plan_ci_range(root, event, shallow=False):
    """CI 事件 → 判定范围。G03 的可执行判据，拒绝一切"猜"的范围。

    返回 {'ok': bool, 'kind': 'pr'|'push', 'base': sha, 'head': sha,
          'reason': code, 'detail': str}。ok=False 时退出码应为 2（检查无效）。
    """
    name = str((event or {}).get('event_name') or '')
    payload = (event or {}).get('payload') or {}
    head_sha = str(payload.get('head_sha') or payload.get('after') or '').strip()
    if shallow:
        return {'ok': False, 'reason': 'shallow-clone',
                'detail': '浅克隆取不到共同祖先：checkout 必须 fetch-depth: 0'}
    if name == 'pull_request':
        base_sha = str(((payload.get('pull_request') or {}).get('base') or {}).get('sha')
                       or payload.get('base_sha') or '').strip()
        if not base_sha or not head_sha:
            return {'ok': False, 'reason': 'unknown-range',
                    'detail': 'PR 事件缺 base.sha / head.sha'}
        try:
            common = merge_base(root, base_sha, head_sha)
        except ScopeError as exc:
            return {'ok': False, 'reason': exc.code, 'detail': exc.detail}
        return {'ok': True, 'kind': 'pr', 'base': common, 'head': head_sha,
                'reason': '', 'detail': 'PR：共同祖先..被测提交'}
    if name == 'push':
        before = str(payload.get('before') or '').strip()
        if before == UNBORN or not before:
            return {'ok': False, 'reason': 'first-push',
                    'detail': '首次推送没有 before 提交：范围无法确定，需人工指定基线'}
        if not head_sha:
            return {'ok': False, 'reason': 'unknown-range', 'detail': 'push 事件缺 after'}
        if not has_object(root, before) or not has_object(root, head_sha):
            return {'ok': False, 'reason': 'missing-object',
                    'detail': 'push 事件前后提交在本机取不到'}
        return {'ok': True, 'kind': 'push', 'base': before, 'head': head_sha,
                'reason': '', 'detail': 'push：事件前后提交'}
    return {'ok': False, 'reason': 'unknown-event',
            'detail': '不认识的事件 %r：不得默认成工作树' % name}


def add_scope_args(ap):
    """给门禁加统一的三个参数；返回 ap。"""
    ap.add_argument('--base', default=None, help='范围起点（与 --head 成对）')
    ap.add_argument('--head', dest='head_rev', default=None, help='范围终点')
    ap.add_argument('--worktree', action='store_true', help='只看工作树（暂存+未暂存+未跟踪）')
    ap.add_argument('--root', default=None)
    return ap


def scope_from_args(root, args):
    return resolve(root, getattr(args, 'base', None), getattr(args, 'head_rev', None),
                   getattr(args, 'worktree', False))
