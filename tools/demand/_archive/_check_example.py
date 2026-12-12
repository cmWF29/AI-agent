# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_check_example.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性测试/死代码清理，仅供追溯，不再维护

import importlib.util, pathlib, yaml
spec = importlib.util.spec_from_file_location("g", r"E:\AI\hive-ai\scripts\gate_demand_spec.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
root = pathlib.Path(r"E:\AI\hive-ai")
demo = yaml.safe_load(open(r"E:\AI\hive-ai\docs\demand-spec.example.yaml", encoding="utf-8"))
real = yaml.safe_load(open(str(root / "ai_new/modules/agent_common/demand_engine/data/demands/archive-gc.yaml"), encoding="utf-8"))
merged = dict(real)
merged["spec"] = demo["spec"]
print("spec gaps:")
for g in m.check_spec(merged, root):
    print("  -", g)
