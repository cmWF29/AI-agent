# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\probe_crewai2.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：仅供追溯，不再维护

import os, re

ROOT = r"E:\AI\crewai"
SRC = os.path.join(ROOT, "lib", "crewai", "src", "crewai")
out = []
def w(*a): out.append(" ".join(str(x) for x in a))

def head(rel, n=40):
    p = os.path.join(SRC, rel)
    w("\n### " + rel)
    if not os.path.isfile(p):
        w("missing"); return
    t = open(p, encoding="utf-8", errors="ignore").read().splitlines()
    for line in t[:n]:
        w(line.rstrip()[:150])

def grep(rel, pat, limit=25):
    p = os.path.join(SRC, rel)
    w("\n### grep " + rel + " / " + pat)
    if not os.path.isfile(p):
        w("missing"); return
    c = 0
    for i, line in enumerate(open(p, encoding="utf-8", errors="ignore").read().splitlines(), 1):
        if re.search(pat, line):
            w(i, ":", line.strip()[:150]); c += 1
            if c >= limit: break

head("skills/loader.py", 45)
grep("skills/registry.py", r"class |def ")
grep("skills/tool.py", r"class |def |SKILL")
head("mcp/client.py", 40)
grep("mcp/config.py", r"class |def |transport")
head("state/runtime.py", 40)
grep("state/checkpoint_config.py", r"class |def ")
head("memory/unified_memory.py", 45)
grep("memory/memory_scope.py", r"class |def ")
head("execution.py", 45)

w("\n### pyproject deps (lib/crewai)")
pp = os.path.join(ROOT, "lib", "crewai", "pyproject.toml")
for line in open(pp, encoding="utf-8", errors="ignore").read().splitlines():
    if re.match(r'^\s*"[a-zA-Z0-9_\-\[\]<>=\.]+', line) or "dependencies" in line:
        w(line.strip()[:140])

w("\n### tests count")
tn = 0
for base, _d, files in os.walk(os.path.join(ROOT, "lib")):
    if "tests" in base:
        tn += len([f for f in files if f.startswith("test_") and f.endswith(".py")])
w("test files:", tn)

w("\n### README headline")
for line in open(os.path.join(ROOT, "README.md"), encoding="utf-8", errors="ignore").read().splitlines()[:40]:
    w(line.rstrip()[:120])

open(r"E:\AI\_crewai_probe2.txt", "w", encoding="utf-8").write("\n".join(out))
print("ok")
