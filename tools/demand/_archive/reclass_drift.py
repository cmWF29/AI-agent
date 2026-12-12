# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\reclass_drift.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：write_back_spec.py；drift 口径归并为一次性历史处理，仅供追溯

# -*- coding: utf-8 -*-
"""drift 口径统一：只保留 code↔promise 真冲突。

"旧 answers 与实现/承诺不符"不算 drift——旧答案会被写回替换，污染自然消失，不该进漂移账。
被剔除的条目原文留存到 E:/AI/spec-out/_drift-dropped.json，便于回溯。
"""
import io
import json

OUT = r"E:/AI/spec-out"
# 保留哪些（按题号）；未列出的需求原样不动
KEEP = {
    # 承诺"只读内存注册表、无 IO、路由未注册才抛异常"，代码会惰性读 api.yaml /
    # gen/bindings.yaml，并把契约加载异常 except continue 掉
    "api-snapshot": ["Q.act.hidden", "Q.act.hidden", "Q.fail.silent"],
    "archive-observability": [],   # 12 条全是旧口径 vs 代码，清零
    "artifacts-list": [],          # 8 条全是旧口径 vs 承诺/代码，清零
}


def main():
    dropped = {}
    for did, keep in KEEP.items():
        path = "%s/%s.json" % (OUT, did)
        data = json.load(io.open(path, encoding="utf-8"))
        old = data.get("drift") or []
        pool = list(keep)
        kept = []
        gone = []
        for d in old:
            q = (d or {}).get("question")
            if q in pool:
                pool.remove(q)
                kept.append(d)
            else:
                gone.append(d)
        if pool:
            print("!! %s 保留清单里有 %r 没匹配到，未改动此文件" % (did, pool))
            continue
        data["drift"] = kept
        dropped[did] = gone
        json.dump(data, io.open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("%-26s drift %d -> %d（剔除 %d）" % (did, len(old), len(kept), len(gone)))
    json.dump(dropped, io.open("%s/_drift-dropped.json" % OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    total = 0
    for did in KEEP:
        d = json.load(io.open("%s/%s.json" % (OUT, did), encoding="utf-8"))
        total += len(d.get("drift") or [])
    print("三条合计 drift=%d；剔除留存 %s/_drift-dropped.json" % (total, OUT))


if __name__ == "__main__":
    main()
