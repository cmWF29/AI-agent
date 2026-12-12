# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_checks_vs_deleted.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性测试/死代码清理，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""检查 checks.yaml 指向的测试模块是否还存在；并数一下公共 API 面规模。"""
import io
import os
import subprocess

import yaml

ROOT = r'E:\AI\hive-ai'
T = os.path.join(ROOT, 'ai_new', 'modules', 'agent_test', 'private')
out = subprocess.run(['git', 'status', '--porcelain', 'ai_new/modules/agent_test/private'],
                     cwd=ROOT, capture_output=True, text=True).stdout
deleted = {l.split()[-1].split('/')[-1][:-3] for l in out.splitlines() if l.startswith(' D')}
checks = (yaml.safe_load(io.open(os.path.join(ROOT, 'ai_new/modules/agent_test/data/checks.yaml'), encoding='utf-8')) or {}).get('checks') or []
bad = [c.get('id') for c in checks if str(c.get('module') or '').startswith('test_') and c['module'] not in
       {f[:-3] for f in os.listdir(T) if f.endswith('.py')}]
print('checks=%d  指向已删模块的 check=%d %s' % (len(checks), len(bad), bad))

apis = []
for grp in os.listdir(os.path.join(ROOT, 'ai_new/modules')):
    p = os.path.join(ROOT, 'ai_new/modules', grp)
    if not os.path.isdir(p):
        continue
    for mod in os.listdir(p):
        f = os.path.join(p, mod, '__init__.py')
        if os.path.isfile(f):
            apis.append(f)
print('公共 API 面文件数=%d' % len(apis))
