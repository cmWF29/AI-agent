# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_fix_chrome.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性排障/数据修补，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""把硬编码的 /usr/local/bin/chromium 换成跨平台解析（CHROME 环境变量优先，否则用 playwright 自带浏览器）。"""

import io
import os

SCRIPTS = r"E:/AI/hive-ai/scripts"

OLD = 'CHROME = os.environ.get("CHROME", "/usr/local/bin/chromium")'
NEW = ('# 浏览器可执行文件：CHROME 环境变量优先（CI/容器里指到装好的 chromium），\n'
       '# 没给就交给 playwright 自带浏览器。写死 /usr/local/bin/chromium 只在\n'
       '# Linux 镜像里成立，Windows 上必然报 executable doesn\'t exist。\n'
       '_CHROME = os.environ.get("CHROME", "").strip()\n'
       'CHROME = _CHROME or None')

for name in sorted(os.listdir(SCRIPTS)):
    if not name.endswith(".py"):
        continue
    path = os.path.join(SCRIPTS, name)
    src = io.open(path, encoding="utf-8").read()
    new = src
    if OLD in new:
        new = new.replace(OLD, NEW)
        if "\nimport os" not in new:
            new = new.replace("import sys", "import os\nimport sys", 1)
    new = new.replace('executable_path="/usr/local/bin/chromium"',
                      'executable_path=os.environ.get("CHROME") or None')
    if new != src:
        io.open(path, "w", encoding="utf-8", newline="\n").write(new)
        print("patched", name)
