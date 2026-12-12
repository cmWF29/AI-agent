# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\probe3.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：仅供追溯，不再维护

import os, re
ROOT = r"E:\AI\crewai"
SRC = os.path.join(ROOT, "lib", "crewai", "src", "crewai")
n=0; b=0
for base,_d,files in os.walk(SRC):
    for f in files:
        if f.endswith(".py"):
            n+=1; b+=os.path.getsize(os.path.join(base,f))
print("crewai pkg py:", n, "bytes:", b, "MB:", round(b/1024/1024,2))

HIVE = r"E:\AI\hive-ai-run\ai_new\modules\agent_common\memory"
for base,_d,files in os.walk(HIVE):
    for f in files:
        print("mem:", os.path.relpath(os.path.join(base,f), HIVE))
p=os.path.join(HIVE,"__init__.py")
if os.path.isfile(p):
    t=open(p,encoding="utf-8",errors="ignore").read()
    print("--- memory routes ---")
    for m in re.findall(r'ctx\.api\.register\("([^"]+)"', t): print(m)
    print("--- head ---")
    print("\n".join(t.splitlines()[:25]))

# 我们的工具清单（tools.yaml 里的 name）
ty=os.path.join(r"E:\AI\hive-ai-run\ai_new\modules\agent_common\tools\data\tools.yaml")
if os.path.isfile(ty):
    t=open(ty,encoding="utf-8",errors="ignore").read()
    names=re.findall(r"- name:\s*(\S+)", t) or re.findall(r"name:\s*(\S+)", t)
    print("tools:", len(names), ",", ", ".join(names[:30]))
