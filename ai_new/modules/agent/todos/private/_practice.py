"""Select executable tools for the current ticket."""
from hive_policy import tool_parameters

from . import _contract, _journal


async def available(rec, policy, demand, ctx):
    caller = {k: rec[k] for k in ("id", "project", "kind", "ticket") if k in rec}
    items = (await demand(ctx, "todo-tools", dict(project=rec["project"], session=caller)))["items"]
    if _journal.is_private():
        items = [item for item in items if item.get("module") != "mcp"]
    return eligible(items, rec["meta"].get("tool_access"), policy)


def eligible(items, access, policy):
    def active(item):
        # Keep the registered form aligned with this ticket's editable prompt snapshot.
        if item.get("module") == "todos" and any("from_control" in p for p in item.get("params", ())):
            return dict(item, params=tool_parameters(item["params"], controls=_contract.section("controls")))
        return item

    modes = [mode["catalog"] for mode in policy["tool_access"] if mode["value"] == access]
    if modes == ["all"]:
        return {item["name"]: active(item) for item in items}
    if modes == ["read"]:
        return {item["name"]: active(item) for item in items if item["name"] in policy["read_tools"]}
    if modes == ["none"]:
        return {}
    raise ValueError(_contract.text("requirements", "unknown_access", value=repr(access)))
