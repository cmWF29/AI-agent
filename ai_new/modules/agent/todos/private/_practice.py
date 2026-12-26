"""Select executable tools for the current ticket."""
from . import _journal


async def available(rec, policy, demand, ctx):
    caller = {k: rec[k] for k in ("id", "project", "kind", "ticket") if k in rec}
    items = (await demand(ctx, "todo-tools", dict(project=rec["project"], session=caller)))["items"]
    if _journal.is_private():
        items = [item for item in items if item.get("module") != "mcp"]
    return eligible(items, rec["meta"].get("tool_access"), policy)


def eligible(items, access, policy):
    return {item["name"]: item for item in items if access is None
            or (access == "read" and (item["name"] == "context" or item["name"] in policy["read_tools"]))}
