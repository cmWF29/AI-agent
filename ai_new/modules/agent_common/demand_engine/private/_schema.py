"""Translate a requirement document into the interpreter's execution record."""


def flatten(rec):
    if not isinstance(rec, dict):
        return rec
    out = dict(rec)
    if True in out and "on" not in out:
        out["on"] = out.pop(True)
    what = out.pop("what", {})
    how = out.pop("how", {})
    if "claim" in what:
        out["description"] = what["claim"]
    if "do" in how:
        out["do"] = how["do"]
    if "expect" in how or "promise" in what:
        out["expect"] = dict(how.get("expect") or {})
        if "promise" in what:
            out["expect"]["promise"] = what["promise"]
    return out
