# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_drop_checks.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性测试/死代码清理，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""移除指向已删（纯私有）测试模块的 check，并记录待重写清单。"""
import io

import yaml

P = r'E:\AI\hive-ai\ai_new\modules\agent_test\data\checks.yaml'
DROP = {'language', 'transport', 'react-mechanisms', 'sandbox'}

raw = io.open(P, encoding='utf-8').read()
data = yaml.safe_load(raw) or {}
checks = data.get('checks') or []
keep = [c for c in checks if c.get('id') not in DROP]
print('checks %d -> %d  移除: %s' % (len(checks), len(keep), [c.get('id') for c in checks if c.get('id') in DROP]))

data['checks'] = keep
io.open(P, 'w', encoding='utf-8').write(
    yaml.safe_dump(data, allow_unicode=True, sort_keys=False, width=200))
print('written')
