# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_to_lf.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性诊断/搬运/历史脚本，仅供追溯，不再维护

"""把指定文本文件的 CRLF 统一成 LF（UTF-8 不动 BOM，二进制跳过）。重跑幂等。"""
import sys, pathlib

changed = 0
for p in sys.argv[1:]:
    f = pathlib.Path(p)
    if not f.is_file():
        continue
    raw = f.read_bytes()
    if b"\x00" in raw[:4096]:
        continue
    if b"\r\n" not in raw:
        continue
    f.write_bytes(raw.replace(b"\r\n", b"\n"))
    changed += 1
print("converted", changed)
