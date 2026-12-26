"""One explicit MCP discovery or invocation per bounded Streamable HTTP session."""
import asyncio
import re
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

from hive_policy import module_text, policy


def endpoint(url):
    parsed = urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username is not None or parsed.query or parsed.fragment:
        raise ValueError(module_text("agent_common/net", "mcp_endpoint"))
    return url


@asynccontextmanager
async def session(url, timeout):
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client

    async with asyncio.timeout(timeout):
        async with streamable_http_client(endpoint(url)) as (rx, tx, _):
            async with ClientSession(rx, tx) as client:
                await client.initialize()
                yield client


def check_schema(value):
    if isinstance(value, list):
        for item in value:
            check_schema(item)
    elif isinstance(value, dict):
        if value.keys() & {"$ref", "$dynamicRef", "$recursiveRef"}:
            raise ValueError(module_text("agent_common/net", "mcp_inline"))
        for item in value.values():
            check_schema(item)


async def listed(client):
    cursor = None
    seen = set()
    while True:
        page = await client.list_tools(cursor=cursor)
        for item in page.tools:
            yield item
        cursor = page.nextCursor
        if not cursor:
            break
        if cursor in seen:
            raise ValueError(module_text("agent_common/net", "mcp_cursor"))
        seen.add(cursor)


async def discover(servers, timeout):
    from jsonschema import Draft202012Validator

    catalog = {}
    for server, cfg in servers.items():
        if not re.fullmatch("[a-zA-Z0-9-]+", server):
            raise ValueError(module_text("agent_common/net", "mcp_alias"))
        tools = {}
        async with session(cfg["url"], timeout) as client:
            async for item in listed(client):
                if item.name in tools or not re.fullmatch("[a-zA-Z0-9_-]+", item.name):
                    raise ValueError(module_text("agent_common/net", "mcp_name", name=item.name))
                schema = item.inputSchema
                if schema.get("type") != "object" or schema.keys() & {"anyOf", "oneOf", "allOf"}:
                    raise ValueError(module_text("agent_common/net", "mcp_shape", name=item.name))
                check_schema(schema)
                Draft202012Validator.check_schema(schema)
                tools[item.name] = dict(description=item.description or item.name, schema=schema)
        catalog[server] = dict(url=cfg["url"], tools=tools)
    return catalog


async def call(ctx, payload):
    from jsonschema import Draft202012Validator

    binding = payload["binding"]
    cfg = ctx.cfg["mcp"]
    server = cfg["servers"].get(binding["server"], {})
    if payload["project"] not in server.get("projects", ()) or server.get("url") != payload["url"]:
        return dict(ok=False, code="stale_tool", error=module_text("agent_common/net", "mcp_stale"))
    args = payload["arguments"]
    error = next(Draft202012Validator(payload["schema"]).iter_errors(args), None)
    if error is not None:
        return dict(ok=False, code="bad_request",
                    error=module_text("agent_common/net", "mcp_arguments", path=error.json_path))
    try:
        async with session(server["url"], policy.net.timeout_seconds) as client:
            current = [row async for row in listed(client) if row.name == binding["tool"]]
            if (len(current) != 1 or current[0].inputSchema != payload["schema"]
                    or (current[0].description or current[0].name) != payload["description"]):
                return dict(ok=False, code="stale_tool", error=module_text("agent_common/net", "mcp_stale"))
            check_schema(getattr(current[0], "outputSchema", None))
            response = await client.call_tool(binding["tool"], arguments=args)
        result = dict(ok=not response.isError, content=[v.model_dump(mode="json", by_alias=True, exclude_none=True)
                                                        for v in response.content])
        if response.structuredContent is not None:
            result["structuredContent"] = response.structuredContent
        if response.isError:
            result["code"] = "mcp_tool_error"
        return result
    except Exception as exc:
        while isinstance(exc, BaseExceptionGroup):
            exc = exc.exceptions[0]
        return dict(ok=False, code="mcp_transport",
                    error=module_text("agent_common/net", "mcp_failure", kind=type(exc).__name__))
