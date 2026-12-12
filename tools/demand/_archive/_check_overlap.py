# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_check_overlap.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性测试/死代码清理，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""核对：checks.yaml 点名的用例是否落在待删集合里。"""
import io
import json

import yaml

rows = json.loads(io.open(r'E:\AI\_test_classify.json', encoding='utf-8').read())
dead = {(r['file'][:-3], r['func']) for r in rows if r['kind'] == 'private_only'}
print('dead funcs=%d' % len(dead))

checks = (yaml.safe_load(io.open(r'E:\AI\hive-ai\ai_new\modules\agent_test\data\checks.yaml', encoding='utf-8')) or {}).get('checks') or []
bad = []
for c in checks:
    mod = str(c.get('module') or '')
    for case in c.get('cases') or []:
        t = case.get('test')
        if not t:
            continue
        hit = [k for k in dead if k[1] == t and (not mod or k[0] == mod)]
        if hit:
            bad.append((c.get('id'), t, hit[0][0]))
print('checks 里点名到待删用例：%d' % len(bad))
for x in bad[:20]:
    print('  ', x)
