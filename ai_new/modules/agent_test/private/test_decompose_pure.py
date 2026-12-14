"""D16 rewrite. Check decomposition task status and summary views.

Assert only public routes and functions exported by the module's __init__.py. Avoid private implementation imports.
"""
from __future__ import annotations

import asyncio
import unittest
from unittest.mock import patch

from _public_contract import PublicApiCase


class TestDecomposePureTest(PublicApiCase):
    def test_run_sends_typed_shell_arguments(self):
        with patch.object(self.ctx.runtime, "acall", return_value={"content": "{}"}) as chat:
            asyncio.run(self.ctx.api.acall("decompose.run", {"skill_md": "Example skill"}, caller=None))
        chat.assert_awaited_once()
        route, request = chat.await_args.args
        self.assertEqual(route, "llm-chat")
        tools = {t["function"]["name"]: t["function"] for t in request["tools"]}
        shell = tools["shell"]["parameters"]
        self.assertEqual(shell["required"], ["argv"])
        props = shell["properties"]
        self.assertEqual(props["argv"]["type"], "array")
        self.assertEqual(props["argv"]["items"], {"type": "string"})
        self.assertIn('["git", "status", "--short"]', props["argv"]["description"])
        self.assertEqual(props["cwd"]["type"], "string")
        self.assertEqual(props["timeout"]["type"], "number")
        self.assertIn("300", props["timeout"]["description"])
        self.assertEqual(tools["pip_install"]["parameters"]["required"], ["pkg"])
        self.assertEqual(tools["fetch_url"]["parameters"]["required"], ["url"])

    def test_extension_item_schemas_survive_install_and_rendering(self):
        record = {"type": "object", "properties": {"id": {"type": "integer"}}}
        params = [
            {"name": "argv", "type": "list", "items": {"type": "string"}, "required": True},
            {"name": "rows", "type": "array", "items": record},
            {"name": "unknown", "type": "list"},
            {"name": "bad", "type": "array", "items": "string"},
            {"name": "label", "type": "string", "items": record},
        ]
        draft = {"new_tools": [{"name": "example", "params": params}]}
        parsed = self.call("decompose.parse", {"draft": draft, "meta": {"id": "sample"}})
        parts = self.call("decompose.install_parts", parsed)
        stored = {p["name"]: p for p in parts["tools"][0]["params"]}
        self.assertEqual(stored["rows"]["items"], record)
        self.assertNotIn("items", stored["label"])
        schema = self.call("react.schemas", {"tools": parts["tools"]})[0]["function"]
        self.assertEqual(schema["parameters"]["required"], ["argv"])
        props = schema["parameters"]["properties"]
        self.assertEqual(props["argv"]["items"], {"type": "string"})
        self.assertEqual(props["rows"]["items"], record)
        self.assertEqual(props["unknown"]["items"], {})
        self.assertEqual(props["bad"]["items"], {})
        self.assertNotIn("items", props["label"])

    def test_public_route_contract(self):
        self.assertSteps([('decompose.status', {}, [('keys', ['tasks', 'counts', 'summary', 'audit_tree']), ('eq', 'summary.blocked', 0)])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('decompose.status', {}, workers=4, rounds=4)


if __name__ == "__main__":
    unittest.main()
