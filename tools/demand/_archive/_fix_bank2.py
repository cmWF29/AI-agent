# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_fix_bank2.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性排障/数据修补，仅供追溯，不再维护

import io
import re

p = r'E:\AI\hive-ai\docs\demand-question-bank.yaml'
lines = io.open(p, encoding='utf-8').read().split('\n')
KEYS = {'ask', 'why', 'bad', 'answer_shape', 'answer_at', 'raised_while'}
out = []
n = 0
for line in lines:
    m = re.match(r'^(\s*)([a-z_]+):\s(.*)$', line)
    if m and m.group(2) in KEYS:
        key, val = m.group(2), m.group(3).strip()
        val = val.replace('"', '')
        val = val.replace('\\', '')
        line = '%s%s: "%s"' % (m.group(1), key, val)
        n += 1
    out.append(line)
io.open(p, 'w', encoding='utf-8', newline='\n').write('\n'.join(out))
print('normalized', n)
