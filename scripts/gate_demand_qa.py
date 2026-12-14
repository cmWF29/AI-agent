# -*- coding: utf-8 -*-
"""需求语义门禁 v3：题库 × 需求 yaml（PROCESS-RULES.md §8 缺口即不合规）。

覆盖率：题目是否适用（applies_to + layer + followup），适用就必须答。
每条活跃题四分类（answered / partial / na / unspecified）：
  answered    有非空 value、不是 unknown（忽略大小写/首尾空白）、verified_by 可解析，且无剩余缺口；
  partial     答出了可推出的部分（value 具体、锚点可解析），但 gap 仍写明「仍缺什么」——
             带剩余缺口就未闭合，与 unspecified 同样判红（§8.4：partial 不是答案）；
  na          有 {na, by} 且 by 是需求正文（yaml 去掉 answers/gaps 后的 safe_dump）的逐字子串；
  unspecified  其余全部：未答、value="unknown"、na 但 by 不在正文逐字命中、答了但锚点不可解析（bare）。
partial>0 或 unspecified>0 或 bare>0 即 GATE FAIL、退出码 1；
每个 partial 题打一行 PARTIAL <demand> <qid> 仍缺: …，每个 unspecified 题打一行 UNSPEC。

锚点类型（answered 必须可解析）：
       expect:<n>            该需求 expect 的第 n 组（1 起）；单锚 expect:1 视同未答（DESIGN §8.5）
       test:<文件名>::<函数>  agent_test/private 下的真实用例
       state:<路径>::<符号>   仓库内状态机/符号
单锚 expect:1（只锚整条需求、未落到一真一假的具体用例）判 unspecified/red，UNSPEC 行带 demand id/题号/锚点原文；
expect:<n> 越界校验保留。本闸是本地工作台，未接入 CI/L0（运行时入口横幅如实声明），红=退出码 1。

用法：
  python scripts/gate_demand_qa.py [--limit N] [--only ID] [--show-answered] [--dem-dir DIR]
  python scripts/gate_demand_qa.py --quality [--list | --only ID | --explain ID]
默认合并业务、测试与门禁需求；--dem-dir / --only / --explain 默认只看业务需求。
质量定义与补答步骤见 tools/demand/quality/README.md。
  python scripts/gate_demand_qa.py --clarify [--only ID] [--clarify-dir DIR] [--dem-dir DIR]
        # 不带 --clarify-dir 时默认读 spec-out/_mech（真实全量产物），入口打印实际目录
澄清阶段（--clarify）：直接读 E:/AI/spec-out/<id>.clarify.json 的 answers 对需求 yaml 正文
四分类（answered / partial / na / unspecified），不写回 yaml、不需要先 write_back；
partial>0 或 unspecified>0 即 FAIL（§8.4：带剩余缺口不算答完）。
退出码：无红 0，有红 1；参数/文件缺失 2。
"""
import argparse
import copy
import fnmatch
import io
import json
import os
import re
import sys

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
from gate_semantics import problem  # noqa: E402
import evidence  # noqa: E402  证据身份=内容（scripts/evidence.py）
DEM = os.path.join(ROOT, 'ai_new', 'modules', 'agent_common', 'demand_engine', 'data', 'demands')
BANK = os.path.join(ROOT, 'docs', 'demand-question-bank.yaml')
TESTS = os.path.join(ROOT, 'ai_new', 'modules', 'agent_test', 'private')
# 澄清产物目录在仓库外（E:/AI/spec-out），与需求 yaml 目录分离；--clarify-dir 可覆盖（自测用）。
CLARIFY_DIR = os.path.join(os.path.dirname(ROOT), 'spec-out')


def _schema():
    """两段视图（what/how）的合并入口。缺失时退回恒等，旧平面 yaml 照旧可判。"""
    import importlib.util
    path = os.path.join(ROOT, 'ai_new', 'modules', 'agent_common', 'demand_engine',
                        'private', '_schema.py')
    if not os.path.isfile(path):
        return None
    spec = importlib.util.spec_from_file_location('demand_schema_for_gate', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


SCHEMA = _schema()


def load_record(path, dem_dir=None):
    """读一条需求 yaml，并把 what/how 合回 do/expect/view（判定逻辑不变）。

    有 `inherit:` 时把父需求的 what 段一并合进合并视图：门禁与题单看到的正文
    = 本条 what + 继承列表里各条 what。继承只搬已经显式登记的原文，不代写、不去重。
    """
    rec = yaml.safe_load(io.open(path, encoding='utf-8').read()) or {}
    if SCHEMA is not None:
        rec = SCHEMA.flatten(rec)
    rec, missing = merge_inherit(rec, dem_dir or os.path.dirname(path))
    if missing:
        rec['missing_inherit'] = missing
    return rec


INHERIT_KEY = 'inherit'


def inherit_ids(rec):
    """`inherit: [id]` / `inherit: id` 两种写法都读；空值当没有继承。"""
    got = rec.get(INHERIT_KEY)
    if not got:
        return []
    if isinstance(got, str):
        return [got.strip()] if got.strip() else []
    return [str(x).strip() for x in got if str(x).strip()]


def merge_inherit(rec, dem_dir, seen=None):
    """把 inherit 列的父需求 what 合进本条记录的合并视图。

    返回 (rec, missing)。missing 是找不到 yaml 的父需求 id —— 调用方必须 fail-closed，
    不许把「继承落空」当成「没有这条契约」放过。
    合并结果挂在 `inherited` 下：每条一项 {id, file, what}，正文文本与 na 引用一起可见。
    """
    ids = inherit_ids(rec)
    if not ids:
        return rec, []
    seen = list(seen or []) + [str(rec.get('id') or '')]
    out = copy.deepcopy(rec)
    merged, missing = [], []
    for pid in ids:
        if pid in seen:  # 自指或环：算缺失，避免无限递归
            missing.append(pid + '（循环继承）')
            continue
        p = os.path.join(dem_dir, pid + '.yaml')
        if not os.path.isfile(p):
            missing.append(pid)
            continue
        base = yaml.safe_load(io.open(p, encoding='utf-8').read()) or {}
        # what 要在 flatten 之前取：flatten 会把 what 段摊回平面字段
        raw_what = base.get('what') if isinstance(base.get('what'), dict) else {}
        if not raw_what and base.get('description'):
            raw_what = {'claim': base.get('description'),
                        'promise': (base.get('expect') or {}).get('promise')}
        if SCHEMA is not None:
            base = SCHEMA.flatten(base)
        base, base_missing = merge_inherit(base, dem_dir, seen)
        missing.extend(base_missing)
        merged.extend(base.get('inherited') or [])
        merged.append({'id': pid, 'file': 'demands/%s.yaml' % pid, 'what': raw_what})
    if merged:
        out['inherited'] = merged
    return out, missing


WRITE_HINTS = ('write', 'apply', 'append', 'save', 'delete', 'purge', 'create',
               'split', 'compress', 'archive', 'flush', 'record', 'upload', 'send')


def routes(do):
    """do 树里所有 call/send 路由，含 if/then/else/foreach/append 等嵌套层。

    Q03 修复：旧实现只看顶层 do 列表，嵌套分支里的 call 不算路由——按路由激活的
    题因此被静默排除（"调度/展示/QA 题集一致"就假成立了）。与
    gate_change_coupling.demand_modules / gate_assertion_freeze.impl_files_for 同一
    递归口径，避免三处各读一遍。
    """
    out = []

    def walk(node):
        if isinstance(node, dict):
            for key in ('call', 'send'):
                val = node.get(key)
                if isinstance(val, str) and val.strip():
                    out.append(val.strip())
            for val in node.values():
                walk(val)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(do)
    seen = set()
    ordered = []
    for item in out:
        if item not in seen:
            seen.add(item)
            ordered.append(item)
    return ordered


def has_write(rec, rs):
    if rec.get('effects'):
        return True
    if any(r == 'runtime.apply' for r in rs):
        return True
    # 按路由名的最后一段判定：record_path 是读路径拼接，不是写；logs.record 才是写
    return any(r.rsplit('.', 1)[-1].lower() in WRITE_HINTS for r in rs)


def applies(q, rec, rs, text):
    for pred in q.get('applies_to') or []:
        if pred == 'all':
            return True
        if pred == 'has_write' and has_write(rec, rs):
            return True
        if pred == 'has_view' and rec.get('view'):
            return True
        if pred == 'has_event' and rec.get('on'):
            return True
        if pred == 'has_read' and rs:
            return True
        if pred.startswith('route_like:') and any(
                fnmatch.fnmatch(r, pred.split(':', 1)[1]) for r in rs):
            return True
        if pred.startswith('mentions:') and pred.split(':', 1)[1] in text:
            return True
        if pred.startswith('param:'):
            key = pred.split(':', 1)[1]
            for st in rec.get('do') or []:
                if isinstance(st, dict) and isinstance(st.get('with'), dict) and key in st['with']:
                    return True
    return False


def demand_layers(rec, rs):
    """层级是标签，不是问题：显式声明优先，否则按需求形状推断。"""
    got = rec.get('layer')
    if isinstance(got, str):
        got = [got]
    if got:
        return set(got) | {'common'}
    s = {'common'}
    if rec.get('view'):
        s.add('frontend')
    if rs:
        s.add('backend')
    return s


def in_layer(q, layers):
    return bool(set(q.get('layer') or ['common']) & layers)


def followup_active(q, ans):
    cond = q.get('followup_if')
    if not cond or '==' not in cond:
        return True
    left, right = [x.strip() for x in cond.split('==', 1)]
    got = ans.get(left)
    if not filled(got):
        return True
    return str(value_of(got)).strip() == right


def value_of(val):
    return val.get('value') if isinstance(val, dict) else val


def filled(val):
    if val is None:
        return False
    if isinstance(val, str):
        return bool(val.strip())
    if isinstance(val, (list, tuple, dict)):
        return bool(val)
    return True


def is_na(val):
    return isinstance(val, dict) and 'na' in val and 'by' in val \
        and filled(val.get('na')) and filled(val.get('by'))


def expect_cases(rec):
    exp = rec.get('expect') or {}
    cases = exp.get('cases')
    if isinstance(cases, list) and cases:
        return len(cases)
    return 1 if (exp.get('given') or exp.get('calls')) else 0


def _anchor_hit(sym, text):
    """锚片段是否落在某段文本里：先按原样，再按「去空白与引号」的语义同一性。

    yaml 重排版（what/how 两段）只改缩进与引号风格，不改字句；锚点判定不该因为
    `description: "x"` 变成 `claim: x` 就判成"找不到"。
    """
    if not sym or not text:
        return False
    if sym in text:
        return True
    norm = lambda s: re.sub(r'[\s\'"]+', '', s)  # noqa: E731
    return norm(sym) in norm(text)


DEGRADED_EXPECT_ONE = '答案锚点退化为单锚 expect:1'


def resolve_anchor(anchor, rec, evidence_list=None):
    """返回 None 表示可解析，否则返回原因。

    证据身份是内容不是行号：`quote:<路径>::<逐字片段>` 与
    `quote:<路径>::sha256:<哈希>` 走 scripts/evidence.py；只有 file:line 的锚点判红。
    """
    anchor = str(anchor or '').strip()
    if not anchor:
        return '没有 verified_by'
    if evidence.is_legacy_line_anchor(anchor):
        return ('行号不是证据：%s 只说明那一刻在那儿，改挂 quote:<路径>::<逐字片段> '
                '或 state:<路径>::<符号>' % anchor)
    if anchor.startswith('quote:'):
        return evidence.resolve_quote_anchor(anchor, evidence_list, ROOT)
    if anchor.startswith('expect:'):
        n = anchor.split(':', 1)[1].strip()
        if not n.isdigit():
            return 'expect 序号必须是数字'
        total = expect_cases(rec)
        if total == 0:
            return '本条没有 expect 断言'
        if int(n) < 1 or int(n) > total:
            return 'expect:%s 越界（共 %d 组）' % (n, total)
        # DESIGN-PHILOSOPHY §8.5 第 2 条：只锚 expect:1（整条需求）视同未答，
        # 必须落到一真一假的具体用例。越界校验已在上面保留；这里只拦「格式合法但退化」
        # 的单锚 expect:1。判红后由 classify_answer 归入 unspecified，UNSPEC 行带锚点原文。
        if int(n) == 1:
            return ('%s（只锚整条需求的第 1 组，未落到一真一假的具体用例）；'
                    '必须改用可回查的具体锚点：expect.cases 具体组 / test:<文件>::<函数> / '
                    'state:<路径>::<符号> / quote:<路径>::<逐字片段>；锚点原文：%s'
                    % (DEGRADED_EXPECT_ONE, anchor))
        return None
    if anchor.startswith('test:'):
        body = anchor.split(':', 1)[1]
        if '::' not in body:
            return 'test 锚点要写成 test:<文件>::<函数>'
        fname, func = body.split('::', 1)
        path = os.path.join(TESTS, fname)
        if not os.path.isfile(path):
            return '找不到用例文件 %s' % fname
        src = io.open(path, encoding='utf-8', errors='ignore').read()
        if not re.search(r'def\s+%s\s*\(' % re.escape(func), src):
            return '%s 里没有函数 %s' % (fname, func)
        return None
    if anchor.startswith('state:'):
        body = anchor.split(':', 1)[1]
        if '::' not in body:
            return 'state 锚点要写成 state:<仓库相对路径>::<符号>'
        rel, sym = body.split('::', 1)
        path = os.path.join(ROOT, rel)
        if not os.path.isfile(path):
            return '找不到状态机文件 %s' % rel
        src = io.open(path, encoding='utf-8', errors='ignore').read()
        if _anchor_hit(sym, src):
            return None
        # 两段视图（what/how）把字段搬了位置：锚点按合并后的视图再判一次，
        # 否则同一句原文会因为缩进/所属段落/引号风格变化而"找不到"。
        if _anchor_hit(sym, yaml.safe_dump(rec, allow_unicode=True, width=1000, sort_keys=False)):
            return None
        # 再按流式（单行）写法判一次：`tags: [cloud, read]` 这种片段在块式排版下
        # 会变成多行，字面不在文本里但语义完全同一。
        if _anchor_hit(sym, yaml.safe_dump(rec, allow_unicode=True, width=10 ** 6,
                                           default_flow_style=True, sort_keys=False)):
            return None
        return '%s 里没有 %s' % (rel, sym)
    return '未知锚点类型（只认 expect: / test: / state: / quote:）'


UNKNOWN_VALUES = {'unknown', 'pending', '待定', 'tbd'}


def is_unknown_value(val):
    """value 为 "unknown"（忽略大小写与首尾空白）即缺口，§8 不许过门。"""
    raw = value_of(val)
    return isinstance(raw, str) and raw.strip().lower() in UNKNOWN_VALUES


def demand_body_text(rec):
    """需求正文：yaml 去掉 answers/gaps 后的 safe_dump。

    mentions: 激活与 na.by 逐字判定都只看正文，不看答案块，
    否则答案里出现的词会反过来激活新题 / 给 na 凑判据。
    """
    body = {k: v for k, v in rec.items() if k not in ('answers', 'gaps')}
    return yaml.safe_dump(body, allow_unicode=True)


def gap_text(rec, qid):
    """gaps 块兼容两种形态：spec-out json 的 dict{qid: need}，写回 yaml 的 list[{q,need}]。"""
    gaps = rec.get('gaps')
    if isinstance(gaps, dict):
        v = gaps.get(qid)
        return str(v).strip() if v not in (None, '') else ''
    if isinstance(gaps, list):
        for item in gaps:
            if isinstance(item, dict) and item.get('q') == qid:
                v = item.get('need')
                return str(v).strip() if v not in (None, '') else ''
    return ''


def classify_answer(qid, val, rec, body_text):
    """单题三分类。返回 (cls, reason, bare)。

    cls ∈ answered / na / unspecified；bare=True 表示非 na 答案有非空非 unknown
    value 但 verified_by 不可解析（unspecified 的子类，保留旧 bare 红分支）。
    判定口径逐条对应 PROCESS-RULES.md §8.1/§8.2/§8.5。
    """
    if not filled(val):
        return 'unspecified', '未答或空值', False
    if is_na(val):
        by = str(val.get('by') or '').strip()
        if by and by in body_text and not val.get('gap') and str(val.get('na')).strip().lower() not in ('false', 'unknown', '待定'):
            return 'na', None, False
        # §8.5：by 必须是需求正文逐字片段，泛泛理由不算 na 判据
        return 'unspecified', 'na 的 by 未逐字命中需求正文', False
    raw = value_of(val)
    if not filled(raw):
        return 'unspecified', '答案值为空', False
    if is_unknown_value(val):
        # §8.2：unknown + gap 是暴露缺口的写法，不是通行证
        return 'unspecified', 'value=unknown（§8：缺口即不合规）', False
    anchor = val.get('verified_by') if isinstance(val, dict) else None
    ev_list = val.get('evidence') if isinstance(val, dict) else None
    why = resolve_anchor(anchor, rec, ev_list)
    if why:
        # 退化锚点（单锚 expect:1）是「有锚但不满足答案判据」，不算 bare（锚点不可解析），
        # 避免汇总把它误标成「无锚」；它仍在 unspecified 里判红。
        is_degraded = why.startswith(DEGRADED_EXPECT_ONE)
        return 'unspecified', why, not is_degraded
    return 'answered', None, False


def partial_gap(val):
    """已答出可推出部分、但仍写明剩余缺口的题返回缺口文案；不是 partial 返回 None。

    §8.4：partial 与 answered 的区别只在 gap——value 具体、锚点可解析，但 gap 写着
    「已能推出 A；仍缺 B」，说明这一维还没闭合。category 显式写 partial 的一律算 partial；
    历史产物没写 category 但带非空 gap（且 value 不是 unknown，那是 unspecified 的形态）同样算。
    """
    if not isinstance(val, dict):
        return None
    cat = str(val.get('category') or '').strip().lower()
    g = val.get('gap')
    if cat == 'partial':
        return str(g).strip() if filled(g) else '（partial 未写仍缺什么）'
    if filled(g) and not is_unknown_value(val):
        return str(g).strip()
    return None


def parse_summary(stdout):
    """从门禁输出解析四计数行；缺失（旧输出/异常）返回 None。"""
    m = re.search(r'answered=(\d+)\s+(?:partial=(\d+)\s+)?na=(\d+)\s+unspecified=(\d+)',
                  stdout or '')
    if not m:
        return None
    return {'answered': int(m.group(1)),
            'partial': int(m.group(2)) if m.group(2) is not None else 0,
            'na': int(m.group(3)),
            'unspecified': int(m.group(4))}


def _rules():
    # CLI 及 importlib.spec_from_file_location 的模块都使用当前加载的函数。
    from types import SimpleNamespace
    return SimpleNamespace(ROOT=ROOT, routes=routes, demand_body_text=demand_body_text,
                           demand_layers=demand_layers, in_layer=in_layer, applies=applies,
                           followup_active=followup_active)


def evaluate_demand(rec, bank):
    """单条需求的活跃题三分类，main 与导出/回退脚本共用，避免判定逻辑分叉。

    题集不再在这里另行展开：`pairing.pairs()` 是唯一计算处（调度/展示/门禁共用），
    每对题去留都带可追的排除理由（status/applies/layer/followup）。退休题由此
    不再进入欠答；新增题会让旧回执失效（见 pairing.reconcile）。
    """
    rs = routes(rec.get('do'))
    body_text = demand_body_text(rec)
    layers = demand_layers(rec, rs)
    ans = rec.get('answers') or {}
    need, answered, partial, na, unspecified, bare = [], [], [], [], [], []
    layer_counts = {'common': 0, 'backend': 0, 'frontend': 0}
    pair_rows = _pairing().pairs(rec, bank, _rules())
    for row in pair_rows:
        if not row['included']:
            continue
        qid = row['qid']
        need.append(qid)
        for lay in set(row['layer']) & layers:
            layer_counts[lay] = layer_counts.get(lay, 0) + 1
        cls, why, is_bare = classify_answer(qid, ans.get(qid), rec, body_text)
        if cls == 'answered':
            pgap = partial_gap(ans.get(qid))
            if pgap is not None:
                partial.append({'qid': qid, 'gap': pgap})
            else:
                answered.append(qid)
        elif cls == 'na':
            na.append(qid)
        else:
            unspecified.append({'qid': qid, 'gap': gap_text(rec, qid), 'why': why or ''})
            if is_bare:
                bare.append(qid)
    return {
        'need': need, 'answered': answered, 'partial': partial, 'na': na,
        'unspecified': unspecified, 'bare': bare,
        'layers': layers, 'layer_counts': layer_counts,
        'pairs': pair_rows,
        'excluded': {r['qid']: r['exclusion'] for r in pair_rows if not r['included']},
    }


_PAIRING = None


def _pairing():
    """按需加载 tools/demand/pairing.py（门禁装在外面时也能跑）。"""
    global _PAIRING
    if _PAIRING is None:
        import importlib.util
        path = os.path.join(ROOT, 'tools', 'demand', 'pairing.py')
        spec = importlib.util.spec_from_file_location('demand_pairing', path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _PAIRING = mod
    return _PAIRING


def evaluate_clarify(did, clarify, rec, bank=None):
    """澄清阶段评估：题集＝该需求的活跃题（题单全集），不只看 clarify.json 写了哪些键。

    直接与需求 yaml 正文对照；不读 yaml 的 answers 块、不写回任何文件。

    为什么题集是题单而不是 answers 的键：只看 answers 的键会让「漏答」变成绿灯
    （不写这一题就等于不用答），§8.4 的「缺口即不合规」就失效。所以没写进 answers
    的活跃题一律按 unspecified 计红，缺口文案取 clarify.gaps。

    分类口径复用 classify_answer（PROCESS-RULES.md §8.1/§8.2/§8.5）：
      answered    非空非 unknown 且 verified_by 可解析；
      na          {na, by} 且 by 是需求正文（去 answers/gaps 的 safe_dump）逐字子串；
      unspecified 其余：未答、value=unknown、na 的 by 不命中、答了但锚点不可解析（bare）。
    缺口文案优先取 clarify.json 顶层 gaps 字典，其次答案内联 gap 字段。
    返回结构与 evaluate_demand 同形，报告层复用同一套打印口径。
    """
    body_text = demand_body_text(rec)
    ans = clarify.get('answers') if isinstance(clarify, dict) else None
    ans = ans if isinstance(ans, dict) else {}
    gaps = clarify.get('gaps') if isinstance(clarify, dict) else None
    gaps = gaps if isinstance(gaps, dict) else {}
    if bank:
        todo = _pairing().need_ids(dict(rec, answers=ans), bank, _rules())
    else:
        todo = sorted(ans)
    need, answered, partial, na, unspecified, bare = [], [], [], [], [], []
    for qid in todo:
        need.append(qid)
        val = ans.get(qid)
        if val is None:
            # 题单里有、clarify.json 没写：未答，按 unspecified 计红（不许靠漏题过门）
            gap = ''
            g = gaps.get(qid)
            if g not in (None, ''):
                gap = str(g).strip()
            unspecified.append({'qid': qid, 'gap': gap or 'clarify.json 未作答', 'why': ''})
            continue
        cls, why, is_bare = classify_answer(qid, val, rec, body_text)
        if cls == 'answered':
            pgap = partial_gap(val)
            if pgap is not None:
                g = gaps.get(qid)
                if g not in (None, ''):
                    pgap = str(g).strip()
                partial.append({'qid': qid, 'gap': pgap})
            else:
                answered.append(qid)
        elif cls == 'na':
            na.append(qid)
        else:
            gap = ''
            g = gaps.get(qid)
            if g not in (None, ''):
                gap = str(g).strip()
            if not gap and isinstance(val, dict) and filled(val.get('gap')):
                gap = str(val['gap']).strip()
            unspecified.append({'qid': qid, 'gap': gap, 'why': why or ''})
            if is_bare:
                bare.append(qid)
    return {
        'need': need, 'answered': answered, 'partial': partial, 'na': na,
        'unspecified': unspecified, 'bare': bare,
        'layers': set(), 'layer_counts': {'common': 0, 'backend': 0, 'frontend': 0},
    }


def _demand_disabled(ypath):
    """enabled:false 的退役需求不参与澄清/实现/完备评估；yaml 损坏时 fail-open 交主流程报错。"""
    try:
        with io.open(ypath, encoding="utf-8") as f:
            rec = yaml.safe_load(f) or {}
        return rec.get("enabled", True) is False
    except Exception:
        return False


def resolve_clarify_dir(explicit):
    """澄清产物目录口径：显式 > spec-out/_mech（真实全量产物） > spec-out。

    真实澄清产物落在 spec-out/_mech（199 份）；spec-out 根只剩少量旧产物，
    直接读根会把评估面缩成 15 条，账面出现"假红/假绿"。此函数让不带参的
    ``--clarify`` 与台账、CI 走同一口径，并在入口打印实际目录供核对。
    """
    if explicit:
        return explicit
    mech = os.path.join(CLARIFY_DIR, '_mech')
    try:
        if os.path.isdir(mech) and any(n.endswith('.clarify.json') for n in os.listdir(mech)):
            return mech
    except OSError:
        pass
    return CLARIFY_DIR


def run_clarify(args):
    """澄清阶段门禁：spec-out/<id>.clarify.json × 需求 yaml 正文。

    与旧 yaml 路径（main 旧模式）完全独立：不读 yaml answers 块、不写任何文件、
    不依赖 write_back_spec.py 先写回（§9：unspecified>0 时 yaml 一个字节都不写）。
    --only/--limit/--show-answered/--dem-dir 语义沿用旧模式；--clarify-dir 覆盖产物目录。
    """
    clarify_dir = resolve_clarify_dir(args.clarify_dir)
    dem_dir = args.dem_dir or DEM
    if not os.path.isdir(dem_dir):
        print('ERROR 需求目录不存在：%s' % dem_dir)
        return 2
    print('clarify dir: %s' % clarify_dir)
    bank = yaml.safe_load(io.open(BANK, encoding='utf-8').read())['questions']
    if args.only:
        did = args.only
        ypath = os.path.join(dem_dir, did + '.yaml')
        if os.path.isfile(ypath) and _demand_disabled(ypath):
            print('SKIP %s（enabled:false，退役需求不要求 clarify 产物）' % did)
            return 0
        fname = did + '.clarify.json'
        cpath = os.path.join(clarify_dir, fname)
        if not os.path.isfile(cpath):
            print('no such clarify: %s' % cpath)
            return 2
        names = [fname]
    else:
        if not os.path.isdir(clarify_dir):
            print('no clarify dir: %s' % clarify_dir)
            return 2
        names = sorted(n for n in os.listdir(clarify_dir) if n.endswith('.clarify.json'))
        names = [n for n in names
                 if not _demand_disabled(os.path.join(dem_dir, n[:-len('.clarify.json')] + '.yaml'))]

    n_need = n_answered = n_partial = n_na = n_unspecified = n_bare = 0
    reds = []
    errors = []
    for fname in names:
        did = fname[:-len('.clarify.json')]
        cpath = os.path.join(clarify_dir, fname)
        try:
            with io.open(cpath, encoding='utf-8') as f:
                clarify = json.load(f)
        except Exception as e:  # 产物解析失败 fail-closed，不许跳过
            errors.append((did, 'clarify.json 解析失败：%s' % e))
            continue
        if not isinstance(clarify, dict):
            errors.append((did, 'clarify.json 顶层必须是对象'))
            continue
        if clarify.get('demand') and str(clarify['demand']) != did:
            errors.append((did, 'clarify.demand=%r 与文件名 id=%r 不一致'
                           % (clarify.get('demand'), did)))
            continue
        ypath = os.path.join(dem_dir, did + '.yaml')
        if not os.path.isfile(ypath):
            errors.append((did, '找不到需求 yaml：%s' % ypath))
            continue
        raw = yaml.safe_load(io.open(ypath, encoding='utf-8').read()) or {}
        if SCHEMA is not None:
            raw = SCHEMA.flatten(raw)
        rec, missing = merge_inherit(raw, dem_dir)
        if missing:
            # 继承落空 = 这条需求承诺的契约不存在，必须红，不许当「没有这条契约」放过
            errors.append((did, 'inherit 找不到父需求：%s' % ','.join(missing)))
            continue
        ev = evaluate_clarify(did, clarify, rec, bank)
        n_need += len(ev['need'])
        n_answered += len(ev['answered'])
        n_partial += len(ev['partial'])
        n_na += len(ev['na'])
        n_unspecified += len(ev['unspecified'])
        n_bare += len(ev['bare'])
        if ev['partial'] or ev['unspecified'] or ev['bare']:
            reds.append((did, ev))
        elif args.show_answered:
            print('GREEN %-30s %d/%d' % (did, len(ev['need']), len(ev['need'])))

    print('')
    print('澄清阶段（spec-out/*.clarify.json 对需求正文，不写回 yaml）')
    print('questions=%d  demands=%d  need=%d' % (n_need, len(names), n_need))
    print('answered=%d partial=%d na=%d unspecified=%d'
          % (n_answered, n_partial, n_na, n_unspecified))
    print('red demands=%d / %d  pass=%d' % (
        len(reds) + len(errors), len(names), len(names) - len(reds) - len(errors)))
    print('')
    # §8.3：partial / unspecified 逐题一行，不受 --limit 截断
    for did, ev in reds:
        for p in ev['partial']:
            print('PARTIAL %s  %s  仍缺: %s' % (
                did, p['qid'], p['gap'] or '（partial 未写仍缺什么）'))
        for u in ev['unspecified']:
            why = u.get('why') or ''
            print('UNSPEC  %s  %s  缺: %s%s' % (
                did, u['qid'], u['gap'] or '需求未声明该维度',
                ('  锚点/原因: %s' % why) if why else ''))
    for did, ev in reds[:args.limit]:
        tag = []
        if ev['partial']:
            tag.append('未闭合(partial) %d 例:%s' % (
                len(ev['partial']), ','.join(p['qid'] for p in ev['partial'][:2])))
        if ev['unspecified']:
            tag.append('未闭合 %d 例:%s' % (
                len(ev['unspecified']), ','.join(u['qid'] for u in ev['unspecified'][:2])))
        if ev['bare']:
            tag.append('无锚 %d 例:%s' % (len(ev['bare']), ','.join(ev['bare'][:2])))
        print('RED  %-30s %3d问  %s' % (did, len(ev['need']), ' | '.join(tag)))
    if len(reds) > args.limit:
        print('... 另有 %d 条（--limit 调整）' % (len(reds) - args.limit))
    for did, msg in errors:
        print('ERROR  %-28s %s' % (did, msg))
    if reds or errors:
        print('')
        print(problem(
            '澄清阶段未闭合：%d 条需求红（partial %d 例 / unspecified %d 例 / 无锚 %d 例 / 数据错误 %d 条）'
            % (len(reds) + len(errors), n_partial, n_unspecified, n_bare, len(errors)),
            '澄清阶段直接评估 spec-out/<id>.clarify.json：写 partial 并留 gap（已能推出 A；仍缺 B）、'
            'unknown+gap、na 的 by 非正文逐字引用、或答了但锚点不可解析，都算未闭合；'
            '缺口是需求缺陷，必须回需求侧补写，不许留在 clarify.json 里过门，也不许先写回 yaml 掩盖',
            evidence=['%s 仍缺 %d 例（%s）' % (
                d, len(ev['partial']), ','.join(p['qid'] for p in ev['partial'][:2]))
                for d, ev in reds[:3] if ev['partial']]
            + ['%s 缺 %d 例（%s）' % (
                d, len(ev['unspecified']), ','.join(u['qid'] for u in ev['unspecified'][:2]))
                for d, ev in reds[:3] if ev['unspecified']]
            + ['%s 无锚 %d 例（%s）' % (d, len(ev['bare']), ','.join(ev['bare'][:2]))
               for d, ev in reds[:3] if ev['bare']]
            + ['%s %s' % (d, m) for d, m in errors[:3]],
            do='按 PROCESS-RULES.md §8/§9 回需求 yaml 补 description/do/expect 或修正 clarify.json：'
               '需求写了→给具体值并标 verified_by（expect:<序号> / test:<文件>::<函数> / state:<路径>::<符号>）；'
               '确不适用→给 na 与 by，by 必须逐字引用需求正文里排除该维度的那句话；'
               'partial/unspecified 都为 0 后才允许走 write_back_spec.py 写回并 --mark',
            forbid='把 partial 当 answered 充数、把 unknown 改写成 na 混过门禁、用泛泛理由充当 na.by、'
                   '先写回 yaml 再补澄清、用 yaml 历史 answers 块冒充澄清结果、'
                   '手改需求 yaml 消灭缺口、只改 clarify.json 措辞凑归零。'))
    print('')
    print('GATE %s' % ('FAIL' if (reds or errors) else 'PASS'))
    return 1 if (reds or errors) else 0


DRIFT_KINDS = ('conflict', 'undeclared', 'missing')


def resolve_verify_dir(explicit):
    """实现核对产物目录口径：显式 > spec-out/_impl（真实全量产物） > spec-out。

    与 resolve_clarify_dir 同一类问题：根目录只剩少量旧产物，直接读根会把
    未核对条数虚高、把真实 drift 判成"没核对"。
    """
    if explicit:
        return explicit
    impl = os.path.join(CLARIFY_DIR, '_impl')
    try:
        if os.path.isdir(impl) and any(n.endswith('.verify.json') for n in os.listdir(impl)):
            return impl
    except OSError:
        pass
    return CLARIFY_DIR


def run_impl(args):
    """实现符合门禁（--impl）：只看 drift（conflict / undeclared / missing），要求 0。

    与需求完备门禁（--clarify）分开：这里判「实现有没有违背需求已写明的部分」，
    需求没写的缺口不进这门（那是 --clarify 的事）。没做过核对的（无 verify.json）
    按 UNVERIFIED 红——没核对过不算通过。
    """
    vdir = resolve_verify_dir(args.verify_dir)
    print('verify dir: %s' % vdir)
    dem_dir = args.dem_dir or DEM
    if not os.path.isdir(dem_dir):
        print('ERROR 需求目录不存在：%s' % dem_dir)
        return 2
    if args.only:
        did = args.only
        if _demand_disabled(os.path.join(dem_dir, did + '.yaml')):
            print('SKIP %s（enabled:false，退役需求不要求 verify 产物）' % did)
            return 0
        names = [did]
    else:
        names = sorted(n[:-5] for n in os.listdir(dem_dir) if n.endswith('.yaml'))
        names = [n for n in names if not _demand_disabled(os.path.join(dem_dir, n + '.yaml'))]
    reds, unverified, errors = [], [], []
    total = {k: 0 for k in DRIFT_KINDS}
    n_items = 0
    for did in names:
        vpath = os.path.join(vdir, did + '.verify.json')
        if not os.path.isfile(vpath):
            unverified.append(did)
            continue
        try:
            v = json.load(io.open(vpath, encoding='utf-8'))
        except Exception as e:
            errors.append((did, 'verify.json 解析失败：%s' % e))
            continue
        drift = v.get('drift')
        drift = drift if isinstance(drift, list) else []
        n_items += len(drift)
        # 证据身份是内容不是行号：drift 必须挂 quote+quote_sha256（或 symbol+body_sha256），
        # 只有 line 的结论一律判红——行号不证明任何事，也经不起上方插一行。
        for line_problem in evidence.audit_line_keys(v):
            errors.append((did, line_problem))
        for section, bad_items in evidence.check_sections(v, ROOT, strict_sections=('drift',)).items():
            for idx, probs in bad_items:
                tagged = (v.get(section) or [{}])[idx]
                errors.append((did, '%s[%d] 证据不可判定：%s' % (section, idx, '；'.join(probs))))
        bad = []
        for item in drift:
            kind = str((item or {}).get('kind') or '').strip()
            if kind in DRIFT_KINDS:
                total[kind] += 1
                bad.append(item)
            else:
                errors.append((did, 'drift.kind 不认识：%r' % kind))
        if bad:
            reds.append((did, bad))

    print('')
    print('实现符合阶段（spec-out/*.verify.json 的 drift，不看需求缺口）')
    print('demands=%d  verdicts=%d  drift=%d（missing %d / undeclared %d / conflict %d）'
          % (len(names), len(names) - len(unverified), n_items,
             total['missing'], total['undeclared'], total['conflict']))
    print('red demands=%d / %d  unverified=%d  pass=%d'
          % (len(reds) + len(unverified) + len(errors), len(names), len(unverified),
             len(names) - len(reds) - len(unverified) - len(errors)))
    print('')
    for did, bad in reds:
        for item in bad:
            loc = evidence.locate(str(item.get('file') or ''), item.get('quote') or '', ROOT)
            where = '%s:%s' % (item.get('file'), loc.get('line') or '-')
            print('DRIFT   %s  %s  %s  %s' % (
                did, item.get('kind'), where,
                str(item.get('why') or item.get('impl') or '')[:80]))
    for did in unverified:
        print('UNVERIFIED %s  没有 verify.json（没核对过不算通过）' % did)
    for did, msg in errors:
        print('ERROR   %s  %s' % (did, msg))
    if reds or unverified or errors:
        print('')
        print(problem(
            '实现未对齐需求：%d 条需求有 drift（missing %d / undeclared %d / conflict %d 条），'
            '未核对 %d 条' % (len(reds), total['missing'], total['undeclared'],
                              total['conflict'], len(unverified)),
            '这门只判「实现有没有违背需求已写明的部分」：drift 为 0 才绿；'
            '需求自己没写的缺口不在这门（走 --clarify 的需求完备门禁）',
            evidence=['%s %d 条（%s）' % (
                d, len(bad), ','.join(str(i.get('kind')) for i in bad[:3]))
                for d, bad in reds[:3]] + ['%s 无 verify.json' % d for d in unverified[:3]],
            do='改实现让行为回到需求已写明的范围，或按 §9 回需求侧把该维度补写后再核对；'
               '两种都不能靠改 verify.json 措辞过门',
            forbid='把 drift 的 kind 改成不认识的值、删 drift 条目、把 need-fix 标成 noise 不写依据、'
                   '拿 --clarify 的红当成实现不用修的借口。'))
    print('')
    print('GATE %s' % ('FAIL' if (reds or unverified or errors) else 'PASS'))
    return 1 if (reds or unverified or errors) else 0


def _quality_records(bank):
    import importlib.util
    from types import SimpleNamespace
    path = os.path.join(ROOT, 'tools', 'demand', 'quality.py')
    spec = importlib.util.spec_from_file_location('demand_quality', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    gate = SimpleNamespace(resolve_anchor=resolve_anchor, is_unknown_value=is_unknown_value)
    return mod.load(ROOT, gate, bank)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--limit', type=int, default=12)
    ap.add_argument('--only', default=None)
    ap.add_argument('--explain', default=None,
                    help='打印单条需求的配对去留与排除理由（JSON），用于追溯题集')
    ap.add_argument('--show-answered', action='store_true')
    ap.add_argument('--quality', action='store_true', help='只看质量需求（测试与门禁）')
    ap.add_argument('--list', action='store_true', help='配合 --quality 浏览 ID 与判据摘要，不作通过判定')
    ap.add_argument('--dem-dir', default=None, help='只扫指定目录（自测用）')
    ap.add_argument('--clarify', action='store_true',
                    help='澄清阶段：直接评估 spec-out/<id>.clarify.json，不写回 yaml')
    ap.add_argument('--clarify-dir', default=None,
                    help='澄清产物目录（默认 E:/AI/spec-out，自测用）')
    ap.add_argument('--impl', action='store_true',
                    help='实现符合门禁：只看 verify.json 的 drift，不看需求缺口')
    ap.add_argument('--verify-dir', default=None,
                    help='核对产物目录（默认 E:/AI/spec-out，自测用）')
    args = ap.parse_args()
    if args.quality and (args.dem_dir or args.clarify or args.impl):
        ap.error('--quality 与 --dem-dir / --clarify / --impl 不能同时使用')
    if args.list and (not args.quality or args.only or args.explain):
        ap.error('--list 仅用于 --quality 全目录导航')

    # P0-2 已定口径：本闸保持「本地工作台」，不接入 CI/L0；入口必须诚实声明，
    # 红绿统计与退出码保持真实（红=1），不许为变绿放宽判据或加白名单。
    if not args.explain:
        print('=' * 72)
        print('本地工作台工具：gate_demand_qa 未接入 CI / L0 合入闸（仅本地人工运行，')
        print('背景见 docs/ci-parity-exceptions.md）。下列为本次真实红绿统计：红=退出码 1、')
        print('绿=0；判据不放宽、不加白名单。')
        print('=' * 72)

    if args.clarify:
        return run_clarify(args)
    if args.impl:
        return run_impl(args)

    dem_dir = args.dem_dir or DEM
    # 缺输入目录/题库必须非 0 退出（参数/文件缺失=2），不许「打印不存在却 exit 0 空过」。
    if not args.quality and not os.path.isdir(dem_dir):
        print('ERROR 需求目录不存在：%s' % dem_dir)
        return 2
    if not os.path.isfile(BANK):
        print('ERROR 题库文件不存在：%s' % BANK)
        return 2
    bank = yaml.safe_load(io.open(BANK, encoding='utf-8').read())['questions']
    quality, errors = {}, []
    if args.quality or not (args.only or args.explain or args.dem_dir):
        try:
            quality, errors = _quality_records(bank)
        except (ImportError, OSError, ValueError, TypeError, KeyError, AttributeError, yaml.YAMLError) as exc:
            print('ERROR 质量需求输入损坏：%s' % exc)
            return 2
    if args.list:
        print('质量目录（仅导航，未判定问答）%d 条，--limit 调整，--quality --explain ID 查看详情' % len(quality))
        for did in sorted(quality)[:args.limit]:
            rec = quality[did]
            title = rec.get('check') or rec['expect']['promise'] or rec['description'] or rec['title']
            print('%s  %s' % (did, ' '.join(title.split())[:90]))
        for error in errors:
            print('ERROR  %s' % error)
        return 1 if errors else 0
    if args.explain:
        path = os.path.join(dem_dir, args.explain + '.yaml')
        if (args.explain not in quality if args.quality else not os.path.isfile(path)):
            print('no such demand: %s' % args.explain)
            return 2
        rec = quality[args.explain] if args.quality else load_record(path, dem_dir)
        definition_errors = rec.pop('definition_errors', []) if args.quality else []
        ev = evaluate_demand(rec, bank)
        payload = {
            'demand': args.explain,
            'layers': sorted(ev['layers']),
            'need': ev['need'],
            'excluded': ev['excluded'],
            'pairs': ev['pairs'],
            'classification': {k: ev[k] for k in ('answered', 'partial', 'na', 'unspecified')},
            'inputs': _pairing().inputs_digest(rec, bank, _rules()),
            'counts': {'need': len(ev['need']), 'answered': len(ev['answered']),
                       'partial': len(ev['partial']), 'na': len(ev['na']),
                       'unspecified': len(ev['unspecified'])},
        }
        if args.quality:
            payload.update(record=rec, discovery_errors=errors, definition_errors=definition_errors,
                           questions=[q for q in bank if q['id'] in ev['need']])
        print(json.dumps(payload, ensure_ascii=False, indent=1))
        return 0
    names = [] if args.quality else sorted(n for n in os.listdir(dem_dir) if n.endswith('.yaml'))
    if args.quality and args.only:
        if args.only not in quality:
            print('no such demand: %s' % args.only)
            return 2
        quality = {args.only: quality[args.only]}
    elif args.only:
        if _demand_disabled(os.path.join(dem_dir, args.only + '.yaml')):
            print('SKIP %s（enabled:false，退役需求跳过需求完备评估）' % args.only)
            return 0
        names = [n for n in names if n[:-5] == args.only]
        if not names:
            print('no such demand: %s' % args.only)
            return 2
    names = [n for n in names if not _demand_disabled(os.path.join(dem_dir, n))]

    n_need = n_answered = n_partial = n_na = n_unspecified = n_bare = 0
    reds = []
    per_layer = {'common': 0, 'backend': 0, 'frontend': 0}
    counts = {kind: dict(total=0, red=0, partial=0, unspecified=0, definitions=0)
              for kind in ('business', 'test', 'gate')}
    for did in [n[:-5] for n in names] + sorted(quality):
        rec = quality[did] if did in quality else load_record(os.path.join(dem_dir, did + '.yaml'))
        stats = counts[rec['tags'][1] if did in quality else 'business']
        stats['total'] += 1
        definition_errors = rec.pop('definition_errors', []) if did in quality else []
        ev = evaluate_demand(rec, bank)
        stats['partial'] += len(ev['partial'])
        stats['unspecified'] += len(ev['unspecified'])
        ev['definition_errors'] = definition_errors
        stats['definitions'] += int(bool(ev['definition_errors']))
        n_need += len(ev['need'])
        n_answered += len(ev['answered'])
        n_partial += len(ev['partial'])
        n_na += len(ev['na'])
        n_unspecified += len(ev['unspecified'])
        n_bare += len(ev['bare'])
        for lay, cnt in ev['layer_counts'].items():
            per_layer[lay] = per_layer.get(lay, 0) + cnt
        if ev['partial'] or ev['unspecified'] or ev['bare'] or ev['definition_errors']:
            stats['red'] += 1
            # The default audit can have thousands of records. Keep only diagnostics.
            reds.append((did, {k: ev[k] for k in ('need', 'partial', 'unspecified', 'bare', 'definition_errors')}))
        elif args.show_answered:
            print('GREEN %-30s %d/%d' % (did, len(ev['need']), len(ev['need'])))

    print('')
    total = len(names) + len(quality)
    print('questions=%d  demands=%d  need=%d' % (len(bank), total, n_need))
    print('answered=%d partial=%d na=%d unspecified=%d'
          % (n_answered, n_partial, n_na, n_unspecified))
    print('按层：common=%d backend=%d frontend=%d' % (
        per_layer['common'], per_layer['backend'], per_layer['frontend']))
    print('red demands=%d / %d  pass=%d' % (len(reds), total, total - len(reds)))
    if quality or errors:
        for kind, stats in counts.items():
            if stats['total']:
                print(kind + ' total={total} red={red} partial={partial} unspecified={unspecified} '
                      'definition_gaps={definitions}'.format(**stats))
        print('质量需求扫描错误 %d 条。按 tools/demand/quality/README.md 复核，--quality --explain ID 查看正文与题单。' % len(errors))
        for error in errors:
            print('ERROR  %s' % error)
    print('')
    # §8.3：partial / unspecified 逐题一行，不受 --limit 截断
    for did, ev in reds:
        for reason in ev['definition_errors']:
            print('DEFINITION %s  %s' % (did, reason))
        for p in ev['partial']:
            print('PARTIAL %s  %s  仍缺: %s' % (
                did, p['qid'], p['gap'] or '（partial 未写仍缺什么）'))
        for u in ev['unspecified']:
            why = u.get('why') or ''
            print('UNSPEC  %s  %s  缺: %s%s' % (
                did, u['qid'], u['gap'] or '需求未声明该维度',
                ('  锚点/原因: %s' % why) if why else ''))
    for did, ev in reds[:args.limit]:
        tag = []
        if ev['definition_errors']:
            tag.append('质量定义不完整')
        if ev['partial']:
            tag.append('未闭合(partial) %d 例:%s' % (
                len(ev['partial']), ','.join(p['qid'] for p in ev['partial'][:2])))
        if ev['unspecified']:
            tag.append('未闭合 %d 例:%s' % (
                len(ev['unspecified']), ','.join(u['qid'] for u in ev['unspecified'][:2])))
        if ev['bare']:
            tag.append('无锚 %d 例:%s' % (len(ev['bare']), ','.join(ev['bare'][:2])))
        print('RED  %-30s %3d问  %s' % (did, len(ev['need']), ' | '.join(tag)))
    if len(reds) > args.limit:
        print('... 另有 %d 条（--limit 调整）' % (len(reds) - args.limit))
    if reds:
        print('')
        print(problem(
            '需求问答未闭合：%d 条需求红（partial %d 例 / unspecified %d 例 / 无锚 %d 例）'
            % (len(reds), n_partial, n_unspecified, n_bare),
            'partial＝只答出可推出的一半并留 gap；unspecified＝需求没写完或答案不合规：未答、'
            'value=unknown、na 的 by 不是正文逐字引用、或答了但锚点不可解析。'
            '两者都是缺口，必须回需求侧补写，不许留在答案里过门',
            evidence=['%s 仍缺 %d 例（%s）' % (
                d, len(ev['partial']), ','.join(p['qid'] for p in ev['partial'][:2]))
                for d, ev in reds[:3] if ev['partial']]
            + ['%s 缺 %d 例（%s）' % (
                d, len(ev['unspecified']), ','.join(u['qid'] for u in ev['unspecified'][:2]))
                for d, ev in reds[:3] if ev['unspecified']]
            + ['%s 无锚 %d 例（%s）' % (d, len(ev['bare']), ','.join(ev['bare'][:2]))
               for d, ev in reds[:3] if ev['bare']],
            do='按 docs/demand-questions.md 逐题回答：需求写了→给具体值并标 verified_by'
               '（expect:<序号> / test:<文件>::<函数> / state:<路径>::<符号>）；'
               '确不适用→给 na 与 by，by 必须逐字引用需求正文里排除该维度的那句话；'
               '需求没写→回需求 yaml 补 description/do/expect，不许用 unknown+gap 过门',
            forbid='留空、写 TBD、value 写 unknown、把不涉及写成空字符串、na 的 by 用泛泛理由充当逐字判据、'
                   '把 verified_by 指向不存在的用例/序号、用“通用行为”一句话糊弄多条题、只改 demand-tests.md 映射表不改 yaml。'))
    print('')
    print('GATE %s' % ('FAIL' if reds or errors else 'PASS'))
    return 1 if reds or errors else 0


if __name__ == '__main__':
    sys.exit(main())
