# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\fix_errors_src.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性数据修补，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""把指定文件 what.errors 段内「项目规则」来源统一改成平台既有约定来源。

用法：python E:\\AI\\fix_errors_src.py <id> [<id> ...]
"""
import io
import os
import re
import sys

DRAFT = r'E:\AI\batches\req-draft'
CANON = '平台约定 平台既有约定：ApiError + 业务 code + 4xx'
SRC = re.compile(r'#\s*来源\s*[:：]\s*.*$')


def main(argv):
    for did in argv:
        p = os.path.join(DRAFT, did + '.yaml')
        if not os.path.isfile(p):
            print('缺文件 %s' % did)
            continue
        lines = io.open(p, encoding='utf-8').read().splitlines(True)
        sec, sub, n = '', '', 0
        for i, ln in enumerate(lines):
            s = ln.rstrip('\n')
            m = re.match(r'^(what|how):', s)
            if m:
                sec, sub = m.group(1), ''
                continue
            m = re.match(r'^  ([a-z_]+):', s)
            if m:
                sub = m.group(1)
                continue
            if re.match(r'^[a-z_]+:', s):
                sec, sub = '', ''
                continue
            if sec == 'what' and sub == 'errors' and s.strip().startswith('- '):
                if '项目规则' in s:
                    lines[i] = SRC.sub('# 来源: ' + CANON, ln)
                    n += 1
        if n:
            io.open(p, 'w', encoding='utf-8', newline='\n').write(''.join(lines))
        print('%s: 改 %d 行' % (did, n))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
