# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_ref_check.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性诊断/搬运/历史脚本，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""检查是否还有对已删除测试模块的引用。"""
import io
import os
import re
import subprocess

T = r'E:\AI\hive-ai\ai_new\modules\agent_test\private'
out = subprocess.run(['git', 'status', '--porcelain', 'ai_new/modules/agent_test/private'],
                     cwd=r'E:\AI\hive-ai', capture_output=True, text=True).stdout
deleted = [l.split()[-1].split('/')[-1][:-3] for l in out.splitlines() if l.startswith(' D')]
print('deleted modules=%d' % len(deleted))
alive = [f[:-3] for f in os.listdir(T) if f.endswith('.py')]
hits = []
for f in alive:
    src = io.open(os.path.join(T, f + '.py'), encoding='utf-8', errors='ignore').read()
    for d in deleted:
        if re.search(r'\b%s\b' % re.escape(d), src):
            hits.append((f, d))
print('残留引用=%d %s' % (len(hits), hits[:10]))
