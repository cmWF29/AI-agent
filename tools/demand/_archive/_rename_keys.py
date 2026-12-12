# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_rename_keys.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性诊断/搬运/历史脚本，仅供追溯，不再维护

import io

p = r'E:\AI\hive-ai\ai_new\modules\agent_common\demand_engine\data\demands\archive-gc.yaml'
s = io.open(p, encoding='utf-8').read()
s = s.replace('  note: "现状只有手工调 API', '  reality: "现状只有手工调 API')
s = s.replace('  ok: "<原路径>.gz', '  done: "<原路径>.gz')
io.open(p, 'w', encoding='utf-8', newline='\n').write(s)

p2 = r'E:\AI\hive-ai\docs\demand-yaml.md'
s2 = io.open(p2, encoding='utf-8').read()
s2 = s2.replace('  note: <现状的实话：能不能自己跑，开关谁在读>', '  reality: <现状的实话：能不能自己跑，开关谁在读>')
s2 = s2.replace('  ok: <终态断言：用什么可观测物证明成了>', '  done: <终态断言：用什么可观测物证明成了>')
s2 = s2.replace('`outcomes.ok`', '`outcomes.done`')
io.open(p2, 'w', encoding='utf-8', newline='\n').write(s2)

print('patched')
print([l for l in s.splitlines() if l.strip().startswith(('reality', 'done'))])
