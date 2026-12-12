# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_nf_diff.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性诊断/搬运/历史脚本，仅供追溯，不再维护

import json,os,glob
red=set()
for p in glob.glob(r"E:\AI\spec-out\_impl\*.verify.json"):
    d=json.load(open(p,encoding="utf-8"))
    if d.get("drift") or d.get("needs_fix"):
        red.add(os.path.basename(p)[:-len(".verify.json")])
md={os.path.basename(p)[:-3] for p in glob.glob(r"E:\AI\batches\needs-fix\*.md")}
print("red",len(red),"md",len(md))
print("stale_md",sorted(md-red))
print("missing_md",sorted(red-md))
