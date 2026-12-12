# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_patch_example.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性诊断/搬运/历史脚本，仅供追溯，不再维护

import pathlib
p = pathlib.Path(r"E:\AI\hive-ai\docs\demand-spec.example.yaml")
s = p.read_text(encoding="utf-8")
pairs = [
    ("    - when: 索引文件损坏（JSON 解不开）\n", "    - when: 索引文件损坏（JSON 解不开）\n      step: scan\n"),
    ("    - when: 索引有记录但 .gz 不存在\n", "    - when: 索引有记录但 .gz 不存在\n      step: compress\n"),
    ("    - when: .gz 在但索引无记录（索引被删或 upsert 前崩溃）\n",
     "    - when: .gz 在但索引无记录（索引被删或 upsert 前崩溃）\n      step: compress\n"),
    ("    - when: 压缩回读不一致或校验和不匹配\n", "    - when: 压缩回读不一致或校验和不匹配\n      step: compress\n"),
    ("    - when: 写盘 OSError（磁盘满/权限/占用）\n", "    - when: 写盘 OSError（磁盘满/权限/占用）\n      step: compress\n"),
    ("    - when: 同一文件被两个请求同时压缩\n", "    - when: 同一文件被两个请求同时压缩\n      step: compress\n"),
    ("    - when: 进程在 rename 与 upsert 之间被 kill\n", "    - when: 进程在 rename 与 upsert 之间被 kill\n      step: compress\n"),
]
for old, new in pairs:
    assert old in s, old
    s = s.replace(old, new, 1)
p.write_text(s, encoding="utf-8")
print("ok")
