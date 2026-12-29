"""Project a synchronized, project-scoped MCP catalog into Hive's ordinary tool menu."""
import logging

from hive_policy import module_text


def contracts(ctx, project):
    servers = getattr(ctx, "cfg", {}).get("mcp", {}).get("servers", {})
    active = {name: cfg for name, cfg in servers.items() if project and isinstance(cfg.get("projects"), list)
              and project in cfg["projects"]}
    if not active:
        return
    row = ctx.api.call("store.read", dict(module="agent_common/tools", path="mcp-catalog.yaml"), caller=None)
    catalog = row.get("value") or {}
    for server, cfg in active.items():
        snapshot = catalog.get(server) if isinstance(catalog, dict) else None
        if snapshot is None or isinstance(snapshot, dict) and snapshot.get("url") != cfg["url"]:
            continue
        if not isinstance(snapshot, dict) or not isinstance(snapshot.get("tools"), dict):
            logging.getLogger(__name__).warning("Invalid MCP catalog for %s. Refresh the snapshot.", server)
            continue
        for remote, spec in snapshot["tools"].items():
            if (not isinstance(remote, str) or not isinstance(spec, dict)
                    or not isinstance(spec.get("description"), str)
                    or not isinstance(spec.get("schema"), dict) or spec["schema"].get("type") != "object"):
                logging.getLogger(__name__).warning("Invalid MCP tool in %s. Refresh the snapshot.", server)
                continue
            name = f"mcp_{server}_{remote}"
            text = ctx.codec.dumps([cfg["url"], remote, spec], sort_keys=True, ensure_ascii=False)
            revision = ctx.api.call("codec.digest", dict(text=text), caller=None)["hex"]
            binding = dict(server=server, tool=remote, revision=revision)
            yield name, binding, spec, cfg["url"]


def expose(ctx, project, catalog, reserved):
    excluded = reserved | {tool["name"] for tool in catalog}
    for name, binding, spec, _ in contracts(ctx, project):
        if name in excluded or ctx.tools.has(name):
            continue
        schema = spec["schema"]
        params = []
        for key, value in schema.get("properties", {}).items():
            if isinstance(value, bool):
                kind = (module_text("agent_common/tools", "mcp_any") if value
                        else module_text("agent_common/tools", "mcp_forbidden"))
                value = dict(type=kind)
            params.append(dict(name=key, type=value.get("type", "string"), desc=value.get("description", ""),
                               required=key in schema.get("required", ())))
        desc = module_text("agent_common/tools", "mcp_origin", server=binding["server"], detail=spec["description"])
        catalog.append(dict(name=name, module="mcp", mcp=binding, desc=desc,
                            params=params, input_schema=schema,
                            returns=dict(summary=module_text("agent_common/tools", "mcp_return"))))


async def execute(ctx, project, selected, args):
    for name, binding, spec, url in contracts(ctx, project):
        if name == selected["name"] and binding == selected["mcp"]:
            return await ctx.api.acall("net.mcp_call", dict(project=project, binding=binding,
                                       description=spec["description"],
                                       schema=spec["schema"], url=url, arguments=args), caller=None)
    return dict(ok=False, code="stale_tool", error=module_text("agent_common/tools", "mcp_stale"))
