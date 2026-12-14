# -*- coding: utf-8 -*-
"""生成 scripts/governance-registry.yaml：门禁登记表（机器可核的那一半）。

为什么要有登记表：门禁本身也是代码，也会被删调用、被改成恒绿、被过期例外豁免。
没有登记表，"新增了一道没登记的检查"和"某道检查悄悄不跑了"都无从对比。登记表把
对象（脚本）、入口（命令）、参数、阻断级别（hard/report）、前置依赖、正反例、
责任岗、例外到期日、归属用例写死，再由 verify_governance 逐项核对实际执行。

分级口径（G04）：
  executable  有独立 CLI 入口、能给出 0/1/2/3 判决的脚本
  helper      只被 import 的共享库（无 main/无 --selftest 判决）
  report      只产报告、退出码恒 0（不得登记为 hard）
  block=hard  违反即阻断合入；block=report 只报事实

用法：python scripts/gen_governance_registry.py [--check]
  --check 只比对现有登记表与实况，不一致退出 1（不写文件）。
"""
from __future__ import annotations

import argparse
import ast
import glob
import hashlib
import io
import json
import os
import re
import sys

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REG = os.path.join(ROOT, 'scripts', 'governance-registry.yaml')
CI = os.path.join(ROOT, '.github', 'workflows', 'ci.yml')
EXC = os.path.join(ROOT, 'docs', 'ci-parity-exceptions.md')
CASES = os.path.join(ROOT, 'docs', 'reports', '2026-12-13-meta', 'cases.tsv')

# 责任岗与正反例：只登记能说清"谁负责、用什么反例证明它在工作"的项。
# 其余门禁沿用最小事实（有 selftest 就以 selftest 为反例），不臆造岗位。
OWNER = {
    'gate_change_coupling': ('git-engineering', '相关需求 yaml 与实现成对改动 → 0',
                             '干净签出里只改实现 → 1（R1）；无关 yaml / 派生旁文件不能抵消 → 仍 1；读不出 do → 3'),
    'gate_evidence_change': ('git-engineering', '派生文件与生成器/输入同批改动 → 0',
                             '只改派生文件 → 1（INV-02）；派生旁放无关 README → 1（INV-03）'),
    'gate_mutation_discrimination': ('test-engineering', '区分力足够的断言杀死变异体 → killed',
                                     '语法错/无关异常/非目标断言 → invalid，不得计 killed；还原失败 → 不写结果'),
    'gate_assertion_freeze': ('test-engineering', '断言未动、实现变更 → ok',
                              '用例删除 → missing；事后加工 → edited；随实现改 → drifted；来源取不到 → unverifiable；脏树 --freeze → 3'),
    'gate_demand_qa': ('rule-engineering', '题集与需求正文一致 → 0',
                       '退休题仍计欠答 / 仅凭 ID 恢复 done → 判红（见 Q01/Q04）'),
    'gate_spec_conformance': ('semantic-acceptance', '差集全 0 → 0',
                              '新增未声明项 → 1；退休一条又新增一条（总数不变）→ 3'),
}
# Witnesses are review criteria, not claims that every CLI has a --selftest.
EXAMPLES = {
    'audit_flow_contract': ('岗位状态迁移有契约', '遗漏状态迁移契约'),
    'gate_architecture': ('架构约束及 HTTP 测试通过', '引入被禁止的模块依赖'),
    'gate_assertion_diversity': ('锚点分布满足阈值', '新增超阈值的同锚集中'),
    'gate_card_size': ('使用统一高度变量', '卡片写死像素高度'),
    'gate_ci_parity': ('本地项都有 CI 调用或有效例外', '新增无例外且未接入的 gate'),
    'gate_controls': ('控件与状态机双向对应', '新增未登记按钮'),
    'gate_copy': ('文案满足长度与用语规范', '引入禁用句式'),
    'gate_coverage': ('合并数据达到已登记线', '任一强制项低于线'),
    'gate_deadcode': ('函数有可达引用', '增加孤立私有函数'),
    'gate_demand_answer_shape': ('可改动答案有值、覆盖链、影响面', '缺覆盖链'),
    'gate_demand_assertion': ('具体用例锚点', '新增退化整条断言'),
    'gate_demand_dedupe': ('公共契约单一权威', '多处重复声明公共契约'),
    'gate_demand_lifecycle': ('异步交接有消费者', '新增无接收方的交接'),
    'gate_demand_tests': ('需求关联现存测试', '引用已删除的用例'),
    'gate_diff_coverage': ('新增可执行行均覆盖', '新增一行产品代码未覆盖'),
    'gate_frontend': ('卡片满足信息预算', '卡片正文超过预算'),
    'gate_implicit_defaults': ('业务默认值已有声明', '新增未登记业务默认值'),
    'gate_internal_calls': ('未增加跨模块直调', '增加未登记直调'),
    'gate_inventory': ('可点实例有去向', '实例缺失状态机'),
    'gate_levels': ('能力分层满足声明', '分层与实现落点冲突'),
    'gate_ops': ('指标与取数源一一对应', '指标引用不存在的取数源'),
    'gate_prompt_semantics': ('运行时错误有提示', '新增无提示的错误码'),
    'gate_screens': ('页面可达且浮层可关', '新增不可达页面'),
    'gate_semantics': ('由调用方渲染诊断', '直接执行无判决，不得计入门禁'),
    'gate_skips': ('跳过理由已登记', '非清单内平台跳过'),
    'gate_test_gap': ('输出缺口报告', '缺口存在仍仅报告，禁止提升为阻断'),
    'gate_views': ('条件表达式可被真实引擎解析', '条件语法错误'),
    'gate_wiring': ('表单字段可追到 API', '入参链路断开'),
    'scan_deps': ('声明、依赖清单与导入一致', '新增未声明的第三方导入'),
}



KIND_REPORT = {'gate_test_gap.py'}
KIND_HELPER = {'gate_semantics.py'}
LEVEL = {'gate_change_coupling.py': 'L0', 'gate_evidence_change.py': 'L0',
         'gate_assertion_freeze.py': 'L0', 'gate_mutation_discrimination.py': 'L0',
         'gate_spec_conformance.py': 'L0', 'gate_demand_qa.py': 'L3'}
RANGE_GATES = {'gate_change_coupling.py', 'gate_evidence_change.py'}
CASE_OF = {
    'gate_change_coupling.py': ['H01', 'H03', 'H04', 'H05', 'H06'],
    'gate_evidence_change.py': ['H02', 'H03'],
    'gate_mutation_discrimination.py': ['M01', 'M02', 'M03', 'M04', 'M05', 'M06'],
    'gate_assertion_freeze.py': ['M07'],
    'gate_demand_qa.py': ['Q01', 'Q02', 'Q03', 'Q04', 'Q05'],
    'gate_spec_conformance.py': ['S05'],
}


def ci_matrix():
    from ci_static import inspect_matrix, workflow
    # Inventory declared entries even on a rejected workflow, to report combined faults.
    rows, _ = inspect_matrix(workflow())
    return {row["script"]: row for row in rows}


def ci_other_scripts():
    import shlex
    jobs = yaml.safe_load(io.open(CI, encoding="utf8"))["jobs"]
    other = {}
    for name, job in jobs.items():
        for step in job["steps"]:
            for line in step.get("run", "").splitlines():
                if line.startswith(("python scripts/gate_", "python3 scripts/gate_")):
                    cmd = shlex.split(line.partition(" 2>&1")[0])
                    other[os.path.basename(cmd[1])] = (name, cmd[2:])
    return other


def exceptions():
    out = {}
    if not os.path.isfile(EXC):
        return out
    for line in io.open(EXC, encoding='utf-8'):
        m = re.match(r'^[-*]\s+`scripts/([A-Za-z0-9_]+\.py)`', line)
        if not m:
            continue
        exp = re.search(r'(?:Expires:|到期：)\s*(\d{4}-\d{2}-\d{2})', line)
        out[m.group(1)] = {'reason': line.strip(), 'expires': exp.group(1) if exp else None}
    return out


def has_main(path):
    text = io.open(path, encoding='utf-8', errors='ignore').read()
    return bool(re.search(r'(?m)^def main\(', text))


def has_selftest(path):
    with io.open(path, encoding='utf-8-sig') as source:
        tree = ast.parse(source.read(), filename=path)
    return any(isinstance(call, ast.Call) and getattr(call.func, 'attr', '') == 'add_argument'
               and call.args and getattr(call.args[0], 'value', None) in ('--selftest', '--self-test')
               for call in ast.walk(tree))


def classify(name, path):
    if name in KIND_HELPER:
        return 'helper'
    if name in KIND_REPORT:
        return 'report'
    if not has_main(path):
        return 'helper'
    return 'executable'


def build():
    matrix = ci_matrix()
    others = ci_other_scripts()
    exc = exceptions()
    gates = []
    paths = set(glob.glob(os.path.join(ROOT, 'scripts', 'gate_*.py')))
    paths.update(os.path.join(ROOT, 'scripts', n) for n in ('audit_flow_contract.py', 'scan_deps.py'))
    for path in sorted(paths):
        name = os.path.basename(path)
        kind = classify(name, path)
        in_ci = name in matrix or name in others
        if kind in ('report', 'helper'):
            block = 'report'
        elif name in exc:
            block = 'report'
        else:
            block = 'hard' if in_ci else 'report'
        owner, positive, negative = OWNER.get(
            name[:-3], ('PM/integration', *EXAMPLES.get(name[:-3], ('未登记', '未登记'))))
        local_args = (['--worktree'] if name in RANGE_GATES else
                      ['--coverage-dir', '<temp>/archcov'] if matrix.get(name, {}).get('cov')
                      else matrix.get(name, {}).get('args', '').split())
        gates.append({
            'id': name[:-3],
            'entry': 'scripts/' + name,
            'kind': kind,
            'block': block,
            'level': LEVEL.get(name, 'L0'),
            'ci': ('static' if name in matrix else others[name][0] if name in others
                   else 'exception' if name in exc else 'none'),
            'args': (matrix[name].get('args', '').split() if name in matrix else
                     others.get(name, (None, []))[1]) + (
                         ['--base', '<base>', '--head', '<head>'] if matrix.get(name, {}).get('range') else []),
            'precheck_static': local_args if name in matrix else None,
            'l0_default': local_args if name in matrix and not matrix[name].get('cov') else None,
            'consumers': (['gate_deadcode', 'gate_coverage', 'gate_demand_qa', 'gate_internal_calls']
                          if name in KIND_HELPER else []),
            'requires': ('完整 Git 历史和事件' if name in RANGE_GATES else
                         '本地例外见理由' if name in exc else 'Python 3.13 + scripts/requirements.txt'),
            'failure': 'nonzero blocks' if block == 'hard' else 'local/report only',
            'exception_reason': exc.get(name, {}).get('reason'),
            'range': name in RANGE_GATES,
            'selftest': has_selftest(path),
            'owner': owner,
            'positive': positive,
            'negative': negative,
            'exception': ('docs/ci-parity-exceptions.md' if name in exc else None),
            'exception_expires': exc.get(name, {}).get('expires'),
            'cases': CASE_OF.get(name, []),
        })
    cases_sha = ''
    suite = {'first': [], 'all': []}
    if os.path.isfile(CASES):
        raw = io.open(CASES, 'rb').read().replace(b'\r\n', b'\n')
        cases_sha = hashlib.sha256(raw).hexdigest()
        for line in raw.decode('utf-8').splitlines()[1:]:
            cells = line.split('\t')
            if len(cells) < 2 or not cells[0]:
                continue
            suite['all'].append(cells[0])
            if cells[0].startswith(('H', 'M', 'W')) or cells[0] in ('G01', 'G02', 'G03'):
                suite['first'].append(cells[0])
    return {
        'version': 3,
        'note': '门禁登记表：对象 / 入口 / 参数 / 阻断级别 / 前置 / 正反例 / 责任岗 / '
                '例外到期日 / 归属用例。verify_governance.py 逐项核对实况。',
        'authority': {
            'role': 'PM（元治理工程经理）',
            'basis': 'scripts/governance-review.json and scripts/governance_contract.py',
            'scope': 'scripts/gate_*.py、scripts/lib/**、.github/workflows/ci.yml、'
                     'scripts/precheck.py、scripts/verify_governance.py',
            'recheck': '新增/删除门禁、改变阻断级别、例外到期、新增或放宽用例预期时',
            'refuses': '不修改历史基线、不放宽判据、不删测试消红；语义裁决权不在本岗',
        },
        'suites': suite,
        'cases_source': {'path': 'docs/reports/2026-12-13-meta/cases.tsv',
                         'sha256': cases_sha, 'rows': len(suite['all'])},
        'gates': gates,
    }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--first', action='store_true')
    args = ap.parse_args(argv)
    try:
        if not args.check:
            from ci_static import matrix
            matrix()
        doc = build()
    except (ValueError, KeyError, TypeError, yaml.YAMLError) as exc:
        print("CHECK FAIL invalid workflow", exc)
        return 1
    text = yaml.safe_dump(doc, allow_unicode=True, sort_keys=False, width=1000)
    if args.check:
        if not os.path.isfile(REG):
            print('缺登记表 %s' % REG)
            return 1
        old = yaml.safe_load(io.open(REG, encoding='utf-8').read()) or {}
        problems = diff_registry(old, doc)
        from governance_contract import check
        try:
            problems.extend(check(doc, 'first' if args.first else 'all'))
        except Exception as exc:
            problems.append("invalid evidence: %s" % exc)
        for p in problems:
            print('DIFF %s' % p)
        print('CHECK %s' % ('PASS' if not problems else 'FAIL'))
        return 0 if not problems else 1
    io.open(REG, 'w', encoding='utf-8', newline='\n').write(text)
    print('wrote %s gates=%d first=%d all=%d' % (REG, len(doc['gates']),
                                                 len(doc['suites']['first']),
                                                 len(doc['suites']['all'])))
    return 0


def diff_registry(old, new):
    problems = []
    for gate in new['gates']:
        if '未登记' in (gate['positive'], gate['negative']):
            problems.append('未登记正反例 ' + gate['id'])
    if old != new:
        problems.append("registry-drift")
    old_map = {g['id']: g for g in old.get('gates') or []}
    new_map = {g['id']: g for g in new['gates']}
    for gid in sorted(set(new_map) - set(old_map)):
        problems.append('未登记门禁 %s（实况新增，登记表没有）' % gid)
    for gid in sorted(set(old_map) - set(new_map)):
        problems.append('登记了不存在的门禁 %s（脚本已删，登记表没删）' % gid)
    for gid in sorted(set(old_map) & set(new_map)):
        for key in ('entry', 'kind', 'block', 'ci', 'range', 'selftest', 'cases'):
            if old_map[gid].get(key) != new_map[gid].get(key):
                problems.append('%s.%s 登记=%s 实况=%s'
                                % (gid, key, old_map[gid].get(key), new_map[gid].get(key)))
    for key in ('first', 'all'):
        if sorted(old.get('suites', {}).get(key) or []) != sorted(new['suites'][key]):
            problems.append('suites.%s 与 cases.tsv 不一致' % key)
    if (old.get('cases_source') or {}).get('sha256') != new['cases_source']['sha256']:
        problems.append('cases.tsv 摘要变了：预期清单被改动过，须由有权岗位复核')
    return problems


if __name__ == '__main__':
    sys.exit(main())
