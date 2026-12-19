"""Select executable tools for the current ticket."""


async def available(rec, policy, demand, ctx):
    access = rec["meta"].get("tool_access")
    caller = {k: rec[k] for k in ("id", "project", "kind", "role", "ticket") if k in rec}
    items = (await demand(ctx, "position-tools", dict(project=rec["project"], session=caller)))["items"]
    return {item["name"]: item for item in items if access is None
            or (access == "read" and (item["name"] == "context" or item["name"] in policy["read_tools"]))}
