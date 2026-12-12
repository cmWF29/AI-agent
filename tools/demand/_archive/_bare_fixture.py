# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_bare_fixture.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性诊断/搬运/历史脚本，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""端到端验证 BARE：答了但没锚点，门禁必须红。"""
import io
import os
import shutil
import tempfile

import yaml

SRC = r'E:\AI\hive-ai\ai_new\modules\agent_common\demand_engine\data\demands\archive-gc.yaml'
tmp = tempfile.mkdtemp(prefix='demqa_')
rec = yaml.safe_load(io.open(SRC, encoding='utf-8'))

rec['answers'] = {
    'Q.put.encoding': 'utf-8',                                  # 裸值 → BARE
    'Q.put.format': {'value': 'json', 'verified_by': 'expect:1'},   # 有锚 → ok
    'Q.bound.input': {'value': 'x', 'verified_by': 'expect:99'},    # 越界 → BARE
    'Q.term.judge': {'na': '无判断词', 'by': '只调用一条路由'},        # na → ok
}
io.open(os.path.join(tmp, 'archive-gc.yaml'), 'w', encoding='utf-8').write(
    yaml.safe_dump(rec, allow_unicode=True, sort_keys=False))
print('fixture:', tmp)
print(tmp)
