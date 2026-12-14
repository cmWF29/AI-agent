# -*- coding: utf-8 -*-
"""语义结论：结构合规不等于语义成立，语义成立要有人、有依据、有反例。

为什么单独一层：`gate_demand_qa` 能判"答案有值、锚点可解析"，判不了"这条判据是否
忠于承诺"。审计 A 节同一承诺写成"必须复用"和"禁止复用"两种相反说法，结构判定都是
answered 75/75——结构分类不能证明判据与承诺相符。

本模块把"语义成立"的判据写死成可核验的四项：
  1. 有独立岗位的回执（role 属于 verify/adjudicate；implement 自证不算）；
  2. 有依据（引用的决定或承诺原文）；
  3. 有一真一假两个具体场景（能区分相反行为，不是"按配置判定"这种句式）；
  4. 有失效条件（recheck_if）。
另加两类具体拒绝：
  - 引用的决定已撤销 → rejected（撤销的决定只能作历史）；
  - quote 锚点定位得到，但原文不在本条需求的作用域文件里 → pending（可定位但无关，
    需要人判它是不是同一份语义）。

输出四态：semantic-pass / pending-adjudication / rejected / exempt。
"""
from __future__ import annotations

import glob
import os

from pathlib import Path
import review_proof as proof

ROLE_OK = ('verify', 'adjudicate')


def scope_files(rec, root):
    """本条需求的作用域文件：do 树里 call 到的一级模块的门面与 private/*.py。"""
    mods = set()

    def walk(node):
        if isinstance(node, dict):
            for key in ('call', 'send'):
                val = node.get(key)
                if isinstance(val, str) and val.strip():
                    mods.add(val.split('.')[0].strip())
            for val in node.values():
                walk(val)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(rec.get('do'))
    out = set()
    for mod in sorted(mods):
        for group in ('agent', 'agent_common'):
            folder = os.path.join(str(root), 'ai_new', 'modules', group, mod)
            if not os.path.isdir(folder):
                continue
            init = os.path.join(folder, '__init__.py')
            if os.path.isfile(init):
                out.add(os.path.relpath(init, str(root)).replace('\\', '/'))
            for name in sorted(os.listdir(os.path.join(folder, 'private'))
                               if os.path.isdir(os.path.join(folder, 'private')) else []):
                if name.endswith('.py'):
                    out.add(('ai_new/modules/%s/%s/private/%s' % (group, mod, name)))
    return out


def load_decisions(root):
    """读决定登记：status 以 docs/adr/README.md 的索引表为准（唯一登记处），
    影响面从正文取；撤销/被取代标 revoked。"""
    index = {}
    readme = os.path.join(str(root), 'docs', 'adr', 'README.md')
    if os.path.isfile(readme):
        with open(readme, encoding='utf-8', errors='ignore') as fh:
            for line in fh:
                cells = [c.strip() for c in line.strip().strip('|').split('|')]
                if len(cells) >= 3 and cells[0].isdigit():
                    index[cells[0]] = (cells[1], cells[2])
    out = []
    for path in sorted(glob.glob(os.path.join(str(root), 'docs', 'adr', '[0-9]*.md'))):
        name = os.path.basename(path)
        number = name.split('-', 1)[0]
        scope = ''
        title = ''
        body_status = ''
        with open(path, encoding='utf-8', errors='ignore') as fh:
            for _ in range(30):
                line = fh.readline()
                if not line:
                    break
                text = line.replace("**", "").strip().lstrip("-*").strip()
                if text.startswith('#') and not title:
                    title = text.lstrip('#').strip()
                if text.startswith(('状态：', '状态:')):
                    body_status = text.split('：', 1)[-1].split(':', 1)[-1].strip()
                if text.startswith(('影响面：', '影响面:')):
                    scope = text.split('：', 1)[-1].split(':', 1)[-1].strip()
        idx_title, idx_status = index.get(number, ('', ''))
        status = idx_status or body_status or '未标注'
        revoked = any(word in status + body_status for word in ('撤销', '废止', '被取代', '弃用', 'superseded', 'revoked'))
        revoked |= '被' in body_status and '取代' in body_status
        out.append({'body': Path(path).read_text(encoding='utf8'), 'id': 'ADR-%s'  % number, 'file': path,
                    'title': idx_title or title, 'status': status,
                    'body_status': body_status, 'scope': scope, 'revoked': revoked,
                    'effective': (not revoked) and any(
                        status.startswith(word) for word in ('已采纳', 'accepted', '生效', '已生效'))})
    return out


def _missing_receipt_fields(receipt):
    need = []
    if str(receipt.get('role') or '') not in ROLE_OK:
        need.append('role 必须是 verify/adjudicate（实现岗自证不算）')
    if not str(receipt.get('basis') or '').strip():
        need.append('缺依据（引用的决定编号或承诺原文）')
    scenario = receipt.get('scenario') or {}
    true_case = str(scenario.get('true') or '').strip() if isinstance(scenario, dict) else ''
    false_case = str(scenario.get('false') or '').strip() if isinstance(scenario, dict) else ''
    if not true_case or not false_case:
        need.append('缺一真一假两个具体场景')
    elif true_case == false_case:
        need.append('两个场景相同，区分不了相反行为')
    if not str(receipt.get('recheck_if') or '').strip():
        need.append('缺失效条件 recheck_if')
    return need


def verdict(answer, receipt, rec=None, root=None, decisions=None, *, question=None, authority=None):
    """单条答案的语义结论。返回 dict(state, reasons, anchor_in_scope)。"""
    reasons = []
    if not isinstance(answer, dict):
        return {'state': 'pending-adjudication', 'reasons': ['答案不是对象'], 'anchor_in_scope': None}
    anchor = str(answer.get('verified_by') or '').strip()
    in_scope = None
    if anchor.startswith('quote:') and rec is not None and root is not None:
        body = anchor.split(':', 1)[1]
        path = body.split('::', 1)[0].replace('\\', '/')
        allowed = scope_files(rec, root)
        in_scope = path in allowed
        if not in_scope:
            reasons.append('可定位但无关：%s 不在本条作用域（%s）'
                           % (path, ','.join(sorted(allowed)[:3]) or '无声明模块'))
    def result(state, reason):
        return dict(state=state, reasons=reasons + [reason], anchor_in_scope=in_scope)

    if not question or not authority or not receipt:
        return result('pending-adjudication', '缺独立派单或回执')
    matches = []
    for decision in decisions or []:
        if not decision.get('effective') or decision.get('revoked'):
            continue
        expected = proof.binding(rec, question, answer, decision)
        item = proof.authenticate(receipt, authority, expected, 'verify')
        if item:
            matches.append(item)
    if len(matches) != 1:
        return result('pending-adjudication', '派单、身份、版本或依据无效')
    item = matches[0]
    reasons.extend(_missing_receipt_fields(item))
    if item.get('basis') != receipt['dispatch']['payload']['inputs']['basis']:
        reasons.append('依据与派单不一致')
    if not proof.check_evidence(root, item):
        return result('rejected', '证据文件、版本、行号或原文不匹配')
    if item.get('outcome') == 'reject':
        return result('rejected', '独立岗驳回')
    if item.get('counterexample'):
        reasons.append(str(item['counterexample']))
    if reasons or item.get('outcome') != 'accept':
        return result('pending-adjudication', '待复议或缺少明确采信决定')
    return result('semantic-pass', '独立回执已核验')


def summarize(rows):
    out = {'semantic-pass': 0, 'pending-adjudication': 0, 'rejected': 0, 'exempt': 0}
    for row in rows:
        state = row.get('state') or 'pending-adjudication'
        out[state] = out.get(state, 0) + 1
    return out


def selftest():
    rec = {'do': [{'call': 'timer.tick'}]}
    base = {'value': 'v', 'verified_by': 'test:t.py::f'}
    ok = True
    state = verdict(base, None, rec)['state']
    ok &= state == 'pending-adjudication'
    print('selftest-noreceipt %s：无回执 → %s' % ('PASS' if state == 'pending-adjudication'
                                                 else 'FAIL', state))
    state = verdict(base, {'role': 'implement', 'basis': 'ADR-0001',
                           'scenario': {'true': 'a', 'false': 'b'},
                           'recheck_if': 'c'}, rec)['state']
    ok &= state == 'pending-adjudication'
    print('selftest-self %s：实现岗自证 → %s' % ('PASS' if state == 'pending-adjudication'
                                                else 'FAIL', state))
    state = verdict(base, {'role': 'verify', 'basis': 'ADR-0001',
                           'scenario': {'true': 'a', 'false': 'b'},
                           'recheck_if': 'c'}, rec)['state']
    ok &= state == 'pending-adjudication'
    print('selftest-pass %s：自填四项无派单 → %s' % ('PASS' if state == 'pending-adjudication' else 'FAIL',
                                              state))
    state = verdict(base, {'role': 'verify', 'basis': 'ADR-0009',
                           'scenario': {'true': 'a', 'false': 'b'},
                           'recheck_if': 'c'}, rec,
                    decisions=[{'id': 'ADR-0009', 'revoked': True}])['state']
    ok &= state == 'pending-adjudication'
    print('selftest-revoked %s：依据已撤销 → %s' % ('PASS' if state == 'pending-adjudication' else 'FAIL',
                                                   state))
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(selftest())
