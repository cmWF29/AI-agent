"""Translate a requirement document into the interpreter's execution record."""

from hive_policy import module_text


def flatten(rec):
    if not isinstance(rec, dict):
        return rec
    out = dict(rec)
    if "exclusive" in out:
        claim = out["exclusive"]
        if (not isinstance(claim, dict) or set(claim) - {"module", "field", "wait_for_same"}
                or not isinstance(claim.get("module"), str) or not claim["module"].strip()
                or not isinstance(claim.get("field"), str)
                or not isinstance(out.get("input"), dict) or out["input"].get(claim["field"]) != "str"
                or type(claim.get("wait_for_same", False)) is not bool):
            raise ValueError(module_text("agent_common/demand_engine", "invalid_exclusive", name=out.get("id")))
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
