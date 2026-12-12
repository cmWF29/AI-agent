# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\probe_ours.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：仅供追溯，不再维护

import os, re, json

ROOT = r"E:\AI\hive-ai-run"
AI = os.path.join(ROOT, "ai_new", "modules")
out = []
def w(*a): out.append(" ".join(str(x) for x in a))

# 1) 代码规模
py = []
for base, _d, files in os.walk(AI):
    for f in files:
        if f.endswith(".py"):
            py.append(os.path.join(base, f))
prod = [p for p in py if "agent_test" not in p]
test = [p for p in py if "agent_test" in p]
w("prod py:", len(prod), "bytes:", sum(os.path.getsize(p) for p in prod))
w("test py:", len(test), "bytes:", sum(os.path.getsize(p) for p in test))
w("modules:", len([d for d in os.listdir(AI) if os.path.isdir(os.path.join(AI, d))]))
mods = sorted(os.listdir(os.path.join(AI, "agent"))) + sorted(os.listdir(os.path.join(AI, "agent_common")))
w("module dirs:", len(mods))

# 2) 路由注册总数
reg = 0; regs = {}
for p in prod:
    t = open(p, encoding="utf-8", errors="ignore").read()
    n = len(re.findall(r"\.api\.register\(", t)) + len(re.findall(r"ctx\.tools\.register", t))
    if n:
        regs[os.path.relpath(p, AI)] = n
        reg += n
w("route registrations:", reg, "in", len(regs), "files")

# 3) 需求 / 用例
dem = os.path.join(AI, "agent_common", "demand_engine", "data", "demands")
w("demands:", len([f for f in os.listdir(dem) if f.endswith(".yaml")]))
tdc = open(os.path.join(AI, "agent_test", "private", "test_demand_cases.py"), encoding="utf-8").read()
w("single-point demand methods:", len(re.findall(r"def test_", tdc)))
tr = open(os.path.join(AI, "agent_test", "private", "test_demand_restart.py"), encoding="utf-8").read()
w("restart methods:", len(re.findall(r"def test_", tr)))
w("test files:", len([p for p in test if os.path.basename(p).startswith("test_")]))

# 4) 可观测：trace 路由与字段
tp = open(os.path.join(AI, "agent_common", "trace", "private", "_trace.py"), encoding="utf-8").read()
w("trace routes:", ", ".join(re.findall(r'ctx\.api\.register\("([^"]+)"', tp)))
w("trace span fields:", ", ".join(sorted(set(re.findall(r'"(\w+)":', tp)))[:20]))

# 5) store 原语
sp = os.path.join(AI, "agent_common", "store", "private", "_panel.py")
st = open(sp, encoding="utf-8").read()
w("store routes:", ", ".join(re.findall(r'"store\.(\w+)"', st)))

# 6) 前端
web = os.path.join(AI, "agent", "web", "data")
w("web data dirs:", ", ".join(sorted(os.listdir(web))[:10]) if os.path.isdir(web) else "none")
con = os.path.join(web, "console")
if os.path.isdir(con):
    w("console top:", ", ".join(sorted(os.listdir(con))[:10]))
    sh = os.path.join(con, "assets", "shoelace")
    w("shoelace chunks:", len(os.listdir(os.path.join(sh, "chunks"))) if os.path.isdir(os.path.join(sh, "chunks")) else 0)

# 7) 关键词覆盖
KW = ["mcp", "opentelemetry", "otel", "prometheus", "span", "trace", "checkpoint", "event_bus", "skill"]
for k in KW:
    cnt = 0; where = []
    for p in prod:
        t = open(p, encoding="utf-8", errors="ignore").read().lower()
        if k in t:
            cnt += 1
            if len(where) < 5: where.append(os.path.relpath(p, AI))
    w("kw", k, ":", cnt, "files |", ", ".join(where))

# 8) 文档体量
docs = os.path.join(ROOT, "docs")
dn = 0; dc = 0
for base, _d, files in os.walk(docs):
    for f in files:
        if f.endswith(".md"):
            dn += 1; dc += os.path.getsize(os.path.join(base, f))
w("docs md:", dn, "bytes:", dc)

open(r"E:\AI\_ours_probe.txt", "w", encoding="utf-8").write("\n".join(out))
print("ok")
