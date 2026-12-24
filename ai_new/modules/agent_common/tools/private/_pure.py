def pickp(p):
    """运行名单全量放行：不按名单、不按会话类型裁剪，只按显式禁用收口。

    名单/类型裁剪就是“声明可用、实际被拒”的根源（拿得到声明却跑不了工具、
    名单漏工具）——工具可用性不再做权限收口，显式禁用照单执行。
    成形归模块，注册表与外部候选由路由给齐。
    """
    items = p.get("items") or []
    disabled = set(p.get("disabled") or [])
    base = [t for t in items if t.get("name") not in disabled]
    return {"items": [{"name": t.get("name"), "desc": t.get("desc"),
                       "params": t.get("params"), "module": t.get("module"),
                       **({"process": True} if t.get("process") else {}),
                       **({"returns": t["returns"]} if t.get("returns") else {}),
                       **({"result_reader": t["result_reader"]} if isinstance(t.get("result_reader"), str) else {})}
                      for t in base]}
