# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_check_bank.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性测试/死代码清理，仅供追溯，不再维护

import io
import yaml

p = r'E:\AI\hive-ai\docs\demand-question-bank.yaml'
d = yaml.safe_load(io.open(p, encoding='utf-8').read())
qs = d['questions']
ids = [q['id'] for q in qs]
assert len(ids) == len(set(ids)), 'duplicate id'
for q in qs:
    for k in ('id', 'ask', 'why', 'applies_to', 'answer_at', 'answer_shape', 'bad', 'status'):
        assert q.get(k), (q['id'], k)
    assert 'base' in q, (q['id'], 'base')
base = [q['id'] for q in qs if q['base']]
cats = {}
for q in qs:
    c = q['id'].split('.')[1]
    cats[c] = cats.get(c, 0) + 1
print('total=%d base=%d' % (len(qs), len(base)))
print('base:', base)
print('cats:', cats)
