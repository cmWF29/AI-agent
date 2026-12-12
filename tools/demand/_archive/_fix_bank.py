# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_fix_bank.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性排障/数据修补，仅供追溯，不再维护

import io
import re

p = r'E:\AI\hive-ai\docs\demand-question-bank.yaml'
s = io.open(p, encoding='utf-8').read()
pat = re.compile(r'^(\s*(?:bad|ask|why|answer_shape): )"([^"\n]*)""([^"\n]*)"$', re.M)
n = 0


def fix(m):
    global n
    n += 1
    return '%s"%s、%s"' % (m.group(1), m.group(2), m.group(3))


s2 = pat.sub(fix, s)
io.open(p, 'w', encoding='utf-8', newline='\n').write(s2)
print('fixed', n)
for line in s2.splitlines():
    if line.strip().startswith('bad:'):
        print(line)
