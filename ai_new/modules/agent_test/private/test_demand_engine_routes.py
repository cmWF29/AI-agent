"""Only one demand entry is available."""
import asyncio
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from ai_new.modules.agent_common import demand_engine as de  # noqa: E402


class ApiError(Exception):
    def __init__(self, msg, code="", status=400):
        super().__init__(msg)
        self.code = code
        self.status = status


class StubEngine:
    def __init__(self, responses):
        self.responses = responses
        self.calls = []

    async def arun_callable(self, name, payload):
        self.calls.append((name, payload))
        val = self.responses.get(name, {})
        if callable(val):
            return val(payload)
        if isinstance(val, Exception):
            raise val
        return val


class Ctx:
    ApiError = ApiError

    def __init__(self, responses=None):
        self.demand_engine = StubEngine(responses or {})


def run(coro):
    return asyncio.run(coro)


class RouteRunTest(unittest.TestCase):
    def test_run_accepts_valid_payload_and_defaults_input(self):
        ctx = Ctx({"probe": {"ok": True}})
        for fields in ({}, {"input": None}, {"input": {"project": "sample"}}):
            with self.subTest(fields=fields):
                self.assertEqual(run(de._route_run(ctx, {"id": "probe", **fields})), {"ok": True})
        self.assertEqual(ctx.demand_engine.calls, [("probe", {}), ("probe", {}), ("probe", {"project": "sample"})])

    def test_invalid_requests_stop_before_dispatch(self):
        requests = (
            ("bad_id", [{}, {"id": ""}, {"id": "  "}, {"id": 1}]),
            ("bad_input", [{"id": "probe", "input": value} for value in ([], "", 0, False)]),
        )
        for code, payloads in requests:
            for payload in payloads:
                with self.subTest(payload=payload):
                    ctx = Ctx()
                    with self.assertRaises(ApiError) as caught:
                        run(de._route_run(ctx, payload))
                    self.assertEqual((caught.exception.code, caught.exception.status), (code, 400))
                    self.assertEqual(ctx.demand_engine.calls, [])
