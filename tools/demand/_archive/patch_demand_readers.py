# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\patch_demand_readers.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性源码改造，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""把所有"读需求 yaml"的入口统一过 _schema.flatten。

背景：yaml 拆成 what/how 两段后，任何仍用 yaml.safe_load 直接读原始文件的地方
看到的都是两段形状（没有 do/expect/view）。遍历式改造，不手改：
每处插入同一个 `_demand_flat(rec)` 小函数，再把它套到读需求文件的 safe_load 外面。
非字典、没有 what/how 的记录原样返回（口令：flatten 对旧平面记录恒等）。

用法：python E:\\AI\\patch_demand_readers.py [--dry]
"""
import io
import os
import sys

HELPER = '''
def _demand_flat(rec):
    """需求 yaml 的 what/how 两段式合回平面记录：所有读取入口都从这里过。"""
    if not isinstance(rec, dict) or not ("what" in rec or "how" in rec):
        return rec
    cached = globals().get("_DEMAND_SCHEMA_MOD")
    if cached is None:
        import importlib.util as _ilu
        import os as _os
        _d = _os.path.dirname(_os.path.abspath(__file__))
        while _d and not _os.path.isdir(_os.path.join(_d, "ai_new")):
            _n = _os.path.dirname(_d)
            if _n == _d:
                break
            _d = _n
        _p = _os.path.join(_d, "ai_new", "modules", "agent_common",
                           "demand_engine", "private", "_schema.py")
        _spec = _ilu.spec_from_file_location("_demand_schema_flat", _p)
        cached = _ilu.module_from_spec(_spec)
        _spec.loader.exec_module(cached)
        globals()["_DEMAND_SCHEMA_MOD"] = cached
    return cached.flatten(rec)

'''

# (文件, [(旧串, 新串, 期望次数)])
EDITS = [
    ('scripts/lib/scan/demand.py', [
        ('    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}',
         '    return _demand_flat(yaml.safe_load(path.read_text(encoding="utf-8")) or {})', 1)]),
    ('scripts/lib/dom_sig.py', [
        ('    d = yaml.safe_load(io.open(path, encoding="utf-8")) or {}',
         '    d = _demand_flat(yaml.safe_load(io.open(path, encoding="utf-8")) or {})', 1)]),
    ('scripts/gate_screens.py', [
        ('        doc = yaml.safe_load(open(path, encoding="utf-8")) or {}',
         '        doc = _demand_flat(yaml.safe_load(open(path, encoding="utf-8")) or {})', 1)]),
    ('scripts/gate_views.py', [
        ('        spec = yaml.safe_load(open(f, encoding="utf-8")) or {}',
         '        spec = _demand_flat(yaml.safe_load(open(f, encoding="utf-8")) or {})', None)]),
    ('scripts/gate_ops.py', [
        ('    doc = yaml.safe_load(open(DEM + "/view-ops.yaml", encoding="utf-8")) or {}',
         '    doc = _demand_flat(yaml.safe_load(open(DEM + "/view-ops.yaml", encoding="utf-8")) or {})', 1),
        ('    doc = yaml.safe_load(open(DEM + "/ops-overview.yaml", encoding="utf-8")) or {}',
         '    doc = _demand_flat(yaml.safe_load(open(DEM + "/ops-overview.yaml", encoding="utf-8")) or {})', 1),
        ('        d = yaml.safe_load(open(f, encoding="utf-8")) or {}',
         '        d = _demand_flat(yaml.safe_load(open(f, encoding="utf-8")) or {})', 1)]),
    ('scripts/gate_demand_tests.py', [
        ('        rec = yaml.safe_load(p.read_text(encoding="utf-8")) or {}',
         '        rec = _demand_flat(yaml.safe_load(p.read_text(encoding="utf-8")) or {})', 1)]),
    ('scripts/gate_demand_lifecycle.py', [
        ('    return yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}',
         '    return _demand_flat(yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {})', 1)]),
    ('scripts/gate_controls.py', [
        ('        doc = yaml.safe_load(open(path, encoding="utf-8")) or {}',
         '        doc = _demand_flat(yaml.safe_load(open(path, encoding="utf-8")) or {})', 1)]),
    ('scripts/gen_module_contracts.py', [
        ('        rec = yaml.safe_load(path.read_text(encoding="utf-8")) or {}',
         '        rec = _demand_flat(yaml.safe_load(path.read_text(encoding="utf-8")) or {})', 1)]),
    ('scripts/ui_inventory.py', [
        ('        doc = yaml.safe_load(open(path, encoding="utf-8")) or {}',
         '        doc = _demand_flat(yaml.safe_load(open(path, encoding="utf-8")) or {})', 1)]),
    ('ai_new/modules/agent_test/private/test_architecture.py', [
        ('            rec = yaml.safe_load(path.read_text(encoding="utf-8")) or {}',
         '            rec = _demand_flat(yaml.safe_load(path.read_text(encoding="utf-8")) or {})', None)]),
    ('ai_new/modules/agent_test/private/test_console_pure.py', [
        ('    return (yaml.safe_load((DEMANDS / ("view-%s.yaml" % name)).read_text(encoding="utf-8")) or {}).get("view") or {}',
         '    return (_demand_flat(yaml.safe_load((DEMANDS / ("view-%s.yaml" % name)).read_text(encoding="utf-8")) or {})).get("view") or {}', 1),
        ('            view = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("view") or {}',
         '            view = _demand_flat(yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("view") or {}', 1)]),
    ('ai_new/modules/agent_test/private/test_ticket_role_reuse.py', [
        ('        self.rec = _yaml.safe_load(path.read_text(encoding="utf-8"))',
         '        self.rec = _demand_flat(_yaml.safe_load(path.read_text(encoding="utf-8")))', 1)]),
    ('ai_new/modules/agent_test/private/test_flow_contract_all_roles.py', [
        ('    data = yaml.safe_load(SESSION_RUN.read_text(encoding="utf-8"))',
         '    data = _demand_flat(yaml.safe_load(SESSION_RUN.read_text(encoding="utf-8")))', 1)]),
    ('ai_new/modules/agent_test/private/test_core.py', [
        ('            rec = yaml.safe_load(path.read_text(encoding="utf-8")) or {}\n            menu = ((rec.get("view") or {}).get("menu") or {})',
         '            rec = _demand_flat(yaml.safe_load(path.read_text(encoding="utf-8")) or {})\n            menu = ((rec.get("view") or {}).get("menu") or {})', 1)]),
]


def main():
    dry = '--dry' in sys.argv
    root = r'E:\AI\hive-ai'
    bad = []
    for rel, edits in EDITS:
        path = os.path.join(root, rel.replace('/', os.sep))
        text = io.open(path, encoding='utf-8').read()
        if '_demand_flat' not in text:
            # 插在 import 段之后：找最后一个顶层 import/from 行
            lines = text.split('\n')
            at = 0
            for i, ln in enumerate(lines[:80]):
                if ln.startswith('import ') or ln.startswith('from '):
                    at = i + 1
            lines.insert(at, HELPER.rstrip('\n'))
            text = '\n'.join(lines)
        for old, new, times in edits:
            n = text.count(old)
            if n == 0:
                bad.append('%s: 找不到 %r' % (rel, old[:60]))
                continue
            if times is not None and n != times:
                bad.append('%s: %r 出现 %d 次（期望 %d）' % (rel, old[:60], n, times))
                continue
            text = text.replace(old, new)
        if not dry:
            io.open(path, 'w', encoding='utf-8', newline='\n').write(text)
        print('PATCH %s' % rel)
    if bad:
        print('PROBLEMS:')
        for b in bad:
            print('  - ' + b)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
