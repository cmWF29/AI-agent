# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\normalize_platform_src.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性注释归一化，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""把草案里的平台约定来源注释统一成一种写法。

把所有含 "ApiError" 的来源注释统一成：
  平台约定 平台既有约定：ApiError + 业务 code + 4xx
只在该行是 `# 来源:` 注释时改，不动正文。
"""
import io
import os
import re
import sys

DRAFT = r'E:\AI\batches\req-draft'
CANON = '平台约定 平台既有约定：ApiError + 业务 code + 4xx'
PAT = re.compile(r'平台约定[^\n#」]*ApiError[^\n#」]*(?:）)?')


def main(argv):
    ids = [a for a in argv if not a.startswith('--')]
    if not ids:
        ids = sorted(os.path.splitext(n)[0] for n in os.listdir(DRAFT)
                     if n.endswith('.yaml'))
    changed = 0
    for did in ids:
        p = os.path.join(DRAFT, did + '.yaml')
        if not os.path.isfile(p):
            continue
        raw = io.open(p, encoding='utf-8').read()
        out, n = [], 0
        for line in raw.splitlines(True):
            if 'ApiError' in line and '# 来源' in line:
                new = PAT.sub(CANON, line)
                if new != line:
                    n += 1
                line = new
            out.append(line)
        if n:
            io.open(p, 'w', encoding='utf-8', newline='\n').write(''.join(out))
            changed += 1
            print('%s: 改写 %d 行' % (did, n))
    print('共 %d 个文件被改写' % changed)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
