"""Test node route assembly, CAS loops, push authorization, read-only views, snapshots and migration workflows."""
from __future__ import annotations

import copy
import sys
import unittest
from unittest import mock
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from ai_new.modules.agent.nodes import (  # noqa: E402
    _auth_node, _iso_value, _mutate, _read_state, _register_tools,
    _shape_result, _shape_time_fields, _route_acquire,
    _route_assignments, _route_backup_record, _route_backups, _route_fence_check,
    _route_heartbeat, _route_migrations, _route_nodes_view, _route_overview,
    _route_pick_node, _route_project_node, _route_push_heartbeat,
    _route_push_register, _route_reassign, _route_register, _route_release,
    _route_renew, _route_snapshot_plan, _route_status, _route_verify_snapshot,
    setup, _node_secret, _tool_fn)
from ai_new.modules.agent_common.clock.private import _clock as _clock_impl  # noqa: E402
from ai_new.modules.agent_common.react.private._pure import schema  # noqa: E402
from ai_new.modules.agent_common.tools.private._registry import ToolRegistry  # noqa: E402
from ai_new.modules.agent.nodes import _CAS_RETRIES  # noqa: E402
from ai_new.modules.agent import nodes as _nodes  # noqa: E402


_MESSAGES = Path(_nodes.__file__).parent / "data" / "messages.yaml"


class Api:
    def __init__(self, ctx):
        self.ctx = ctx
        self.routes = {}
        self.registered = []

    def call(self, route, payload=None, caller=None):
        if route in self.routes:
            return self.routes[route](payload or {})
        if route == "clock.now":
            return {"ts": self.ctx.now}
        if route == "store.read":
            if payload == {"module": "agent/nodes", "path": "messages.yaml"}:
                return {"value": yaml.safe_load(_MESSAGES.read_text(encoding="utf-8"))}
            return {"value": copy.deepcopy(self.ctx.state)}
        if route == "config.get":
            return {"value": self.ctx.secret}
        raise AssertionError(route)

    def register(self, name, fn, doc="", module=None, stream=False, internal=False,
                 one_way=False):
        if name in self.routes:
            raise ValueError("route already registered: " + name)
        self.registered.append((name, module, bool(internal)))
        self.routes[name] = lambda p: fn(self.ctx, p)
        return name


class Tools:
    def __init__(self):
        self.rows = []
        self.present = {"nodes_view"}

    def has(self, name):
        return name in self.present

    def register(self, *args, **kwargs):
        self.rows.append((args, kwargs))


class Ctx:
    def __init__(self, state=None, now=100.0, secret=""):
        self.state = state or {"nodes": {}, "leases": {}, "backups": {},
                               "migrations": []}
        self.now = now
        self.secret = secret
        self.clock = _clock_impl
        self.cas_outcomes = []
        self.cas_rows = []
        self.api = Api(self)
        self.api.routes["store.cas"] = self._cas

    def _cas(self, payload):
        self.cas_rows.append(copy.deepcopy(payload))
        if self.cas_outcomes:
            out = self.cas_outcomes.pop(0)
            if out.get("ok"):
                self.state = copy.deepcopy(payload["value"])
            return out
        if payload.get("expected") == self.state:
            self.state = copy.deepcopy(payload["value"])
            return {"ok": True}
        return {"ok": False, "conflict": True}


class NodesRoutesTest(unittest.TestCase):
    def ctx(self, **kw):
        ctx = Ctx(**kw)
        setup(ctx)
        return ctx

    def test_setup_and_tools(self):
        ctx = self.ctx()
        public = {
            "nodes.register", "nodes.heartbeat", "nodes.push_patrol",
            "nodes.push_register", "nodes.push_heartbeat", "nodes.acquire",
            "nodes.renew", "nodes.release", "nodes.fence_check", "nodes.nodes_view",
            "nodes.assignments", "nodes.overview", "nodes.status", "nodes.project_node",
            "nodes.backups", "nodes.backup_record", "nodes.snapshot_plan",
            "nodes.verify_snapshot", "nodes.pick_node", "nodes.reassign", "nodes.migrations",
        }
        internal = {"nodes.patrol_open", "nodes.patrol_control"}
        self.assertCountEqual(ctx.api.registered,
                              [(name, "nodes", False) for name in public] +
                              [(name, "nodes", True) for name in internal])
        plain = Ctx()
        _register_tools(plain)
        self.assertEqual(plain.api.routes.get("nodes.nodes_view") is None, True)

        names = {"nodes_register", "nodes_heartbeat", "nodes_view", "nodes_project_node",
                 "nodes_acquire", "nodes_backups", "nodes_migrations"}
        with_tools = Ctx()
        with_tools.tools = ToolRegistry(with_tools)
        setup(with_tools)
        tools = with_tools.tools.pick(None, "role")
        self.assertCountEqual([tool["name"] for tool in tools], names)
        messages = yaml.safe_load(_MESSAGES.read_text(encoding="utf-8"))
        for tool in tools:
            with self.subTest(tool=tool["name"]):
                rendered = schema({"name": tool["name"], "desc": tool["desc"],
                                   "tool": tool["params"]})["function"]
                expected = messages[f"tool_{tool['name']}_desc"]
                self.assertTrue(expected.strip())
                self.assertEqual(rendered["description"], expected)
                for prop in rendered["parameters"]["properties"].values():
                    self.assertTrue(prop["description"].strip())

        ctx2 = self.ctx()
        ctx2.tools = Tools()
        _register_tools(ctx2)
        self.assertCountEqual([args[0] for args, _ in ctx2.tools.rows], names - {"nodes_view"})
        args, options = next(row for row in ctx2.tools.rows if row[0][0] == "nodes_register")
        self.assertEqual(options["module"], "nodes")
        fn = args[3]
        self.assertTrue(fn(ctx2, {"id": "z", "endpoint": "e"})["ok"])
        ctx2.api.routes["store.read"] = lambda p: {"value": []}
        self.assertEqual(_read_state(ctx2)["nodes"], {})

    def test_read_state_and_secret(self):
        ctx = self.ctx()
        ctx.state = {"nodes": {"x": {}}, "extra": 1}
        state = _read_state(ctx)
        self.assertEqual(state["nodes"], {"x": {}})
        self.assertNotIn("extra", state)
        self.assertEqual(_node_secret(ctx), "")
        ctx.secret = "s"
        self.assertEqual(_node_secret(ctx), "s")
        denied = _auth_node(ctx, {"node_token": "bad"})
        self.assertEqual(denied["code"], "unauthorized")
        self.assertIsNone(_auth_node(ctx, {"node_token": "s"}))
        self.assertIsNone(_auth_node(Ctx(), {}))

    def test_mutate_serializes_on_process_write_lock(self):
        """Queue concurrent writes in one process before CAS to prevent local contention."""
        entered = []

        class _Lock:
            def __enter__(self):
                entered.append("in")

            def __exit__(self, *exc):
                entered.append("out")
                return False

        ctx = self.ctx()
        with mock.patch.object(_nodes, "_WRITE_LOCK", _Lock()):
            out = _mutate(ctx, lambda s: {"ok": True, "kept": True})
        self.assertEqual(entered, ["in", "out"])
        self.assertTrue(out["ok"])

    def test_mutate_success_conflict_error(self):
        ctx = self.ctx()
        ctx.state["nodes"] = {"n": {"status": "alive", "last_seen": 100,
                                    "endpoint": "e"}}
        out = _mutate(ctx, lambda s: __import__(
            "ai_new.modules.agent.nodes.private._pure",
            fromlist=["x"]).heartbeat(s, "n", {"running": 2}, 110))
        self.assertTrue(out["ok"])
        self.assertEqual(out["effects"], [])

        ctx = self.ctx()
        ctx.cas_outcomes = [{"ok": False, "conflict": True}, {"ok": True}]
        out = _mutate(ctx, lambda s: __import__(
            "ai_new.modules.agent.nodes.private._pure",
            fromlist=["x"]).register(s, {"id": "n", "endpoint": "e"}, 110))
        self.assertTrue(out["ok"])

        ctx = self.ctx()
        ctx.cas_outcomes = [{"ok": False, "conflict": False, "code": "boom"}]
        out = _mutate(ctx, lambda s: __import__(
            "ai_new.modules.agent.nodes.private._pure",
            fromlist=["x"]).register(s, {"id": "n", "endpoint": "e"}, 110))
        self.assertEqual(out["code"], "boom")

        ctx = self.ctx()
        ctx.cas_outcomes = [{"ok": False, "conflict": True}] * _CAS_RETRIES
        out = _mutate(ctx, lambda s: __import__(
            "ai_new.modules.agent.nodes.private._pure",
            fromlist=["x"]).register(s, {"id": "n", "endpoint": "e"}, 110))
        self.assertEqual(out["code"], "conflict_exhausted")

    def test_register_heartbeat_push(self):
        ctx = self.ctx()
        self.assertTrue(_route_register(ctx, {"id": "n1", "endpoint": "e",
                                              "capacity": {"cpu": 2}})["ok"])
        self.assertTrue(_route_heartbeat(ctx, {"node": "n1",
                                              "load": {"running": 1}})["ok"])
        ctx.secret = "s"
        self.assertEqual(_route_push_register(ctx, {"id": "n1"})["code"],
                         "unauthorized")
        self.assertEqual(_route_push_heartbeat(ctx, {"node": "n1"})["code"],
                         "unauthorized")
        ctx.secret = ""
        self.assertTrue(_route_push_register(ctx, {"id": "n2",
                                                  "endpoint": "e2"})["ok"])
        self.assertEqual(_route_push_register(ctx, {"id": "n2",
                                                    "endpoint": "e2"})["channel"],
                         "push")
        self.assertTrue(_route_push_heartbeat(ctx, {"node": "n2"})["ok"])

    def test_lease_routes(self):
        ctx = self.ctx()
        acquired = _route_acquire(ctx, {"project": "p", "node": "n1"})
        self.assertEqual(acquired["code"], "unknown_node")
        _route_register(ctx, {"id": "n1", "endpoint": "e"})
        acquired = _route_acquire(ctx, {"project": "p", "node": "n1", "ttl": 30})
        token = acquired["lease"]["token"]
        self.assertTrue(_route_renew(ctx, {"project": "p", "token": token})["ok"])
        self.assertTrue(_route_fence_check(ctx, {"project": "p", "token": token,
                                                 "epoch": 1})["ok"])
        self.assertTrue(_route_release(ctx, {"project": "p", "token": token})["ok"])
        self.assertEqual(_route_release(ctx, {"project": "p",
                                              "token": "bad"})["code"],
                         "token_mismatch")

    def test_views(self):
        ctx = self.ctx()
        _route_register(ctx, {"id": "n1", "endpoint": "e", "capacity": {"cpu": 2},
                              "region": "r", "public_exposed": True})
        _route_acquire(ctx, {"project": "p", "node": "n1", "ttl": 30})
        self.assertTrue(_route_nodes_view(ctx, {})["ok"])
        brief = _route_nodes_view(ctx, {"brief": True})
        self.assertEqual(len(brief["nodes"]), 1)
        self.assertNotIn("registered", brief["nodes"][0])
        seen = {}
        ctx.api.routes["nodes.nodes_view"] = lambda p: seen.update(p) or {"ok": True}
        self.assertTrue(_tool_fn("nodes.nodes_view", brief=True)(ctx, {"x": 1})["ok"])
        self.assertEqual(seen["brief"], True)
        self.assertTrue(_route_assignments(ctx, {})["ok"])
        self.assertTrue(_route_overview(ctx, {})["ok"])
        self.assertIn("nodes", _route_status(ctx, {}))
        self.assertTrue(_route_project_node(ctx, {"project": "p"})["ok"])
        self.assertTrue(_route_backups(ctx, {})["ok"])
        self.assertTrue(_route_migrations(ctx, {})["ok"])
        picked = _route_pick_node(ctx, {"project": "p"})
        self.assertEqual(picked["node"], "n1")

    def test_snapshot_backup_and_reassign(self):
        ctx = self.ctx()
        _route_register(ctx, {"id": "n1", "endpoint": "e", "capacity": {"cpu": 2}})
        _route_acquire(ctx, {"project": "p", "node": "n1", "ttl": 30})
        rec = _route_backup_record(ctx, {"project": "p",
                                         "snapshot": {"id": "s1"}})
        self.assertTrue(rec["ok"])
        self.assertEqual(len(_route_backups(ctx, {})["backups"]), 1)
        plan = _route_snapshot_plan(ctx, {"project": "p",
                                          "entries": [{"rel": "a", "digest": "d"}, "../b"]})
        self.assertFalse(plan["ok"])
        self.assertEqual(plan["rejected"], ["../b"])
        verified = _route_verify_snapshot(ctx, {
            "manifest": plan["manifest"], "digests": {"a": "x"}})
        self.assertFalse(verified["ok"])
        self.assertEqual(verified["mismatch"], ["a"])
        self._reassign_flow(ctx)

    def test_p2_time_fields_are_iso_at_route_boundary(self):
        ctx = self.ctx(now=100.0)
        registered = _route_register(ctx, {"id": "n1", "endpoint": "unix:///n1",
                                           "capacity": {"cpu": 2}})
        self.assertRegex(registered["node"]["registered_at"],
                        r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+08:00$")
        self.assertRegex(registered["node"]["last_seen"],
                        r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+08:00$")

        acquired = _route_acquire(ctx, {"project": "p", "node": "n1", "ttl": 30})
        for field in ("acquired_at", "expires_at", "renewed_at"):
            self.assertRegex(acquired["lease"][field],
                             r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+08:00$")

        heartbeat = _route_heartbeat(ctx, {"node": "n1", "load": {"running": 1}})
        self.assertRegex(heartbeat["node"]["last_seen"],
                         r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+08:00$")

        released = _route_release(ctx, {"project": "p",
                                        "token": acquired["lease"]["token"]})
        self.assertRegex(released["lease"]["released_at"],
                         r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+08:00$")

        _route_register(ctx, {"id": "n2", "endpoint": "unix:///n2"})
        moved = _route_reassign(ctx, {"project": "p", "candidate": "n2", "ttl": 123})
        self.assertTrue(moved["ok"], moved)
        self.assertEqual(moved["lease"]["ttl"], 123)
        self.assertRegex(moved["lease"]["expires_at"],
                         r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+08:00$")
        self.assertRegex(moved["migration"]["migrated_at"],
                         r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+08:00$")

    def test_p2_push_routes_shape_time_fields(self):
        ctx = self.ctx(now=100.0)
        pushed = _route_push_register(ctx, {"id": "pn", "endpoint": "http://10.0.0.1:9"})
        self.assertTrue(pushed["ok"], pushed)
        self.assertRegex(pushed["node"]["registered_at"],
                         r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+08:00$")
        beat = _route_push_heartbeat(ctx, {"node": "pn", "load": {"running": 2}})
        self.assertTrue(beat["ok"], beat)
        self.assertRegex(beat["node"]["last_seen"],
                         r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+08:00$")

    def test_p2_register_and_acquire_validation(self):
        ctx = self.ctx()
        bad = _route_register(ctx, {"id": "", "endpoint": ""})
        self.assertFalse(bad["ok"])
        self.assertIn("missing_id", bad["errors"])
        self.assertIn("missing_endpoint", bad["errors"])

        _route_register(ctx, {"id": "n1", "endpoint": "unix:///n1"})
        missing = _route_acquire(ctx, {"project": "", "node": "n1"})
        self.assertEqual(missing["code"], "missing_project_or_node")
        unknown = _route_acquire(ctx, {"project": "p", "node": "missing"})
        self.assertEqual(unknown["code"], "unknown_node")

    def test_p2_iso_shape_helpers_cover_boundary_branches(self):
        ctx = self.ctx(now=100.0)
        self.assertIsNone(_iso_value(ctx, None))
        self.assertEqual(_iso_value(ctx, ""), "")
        self.assertEqual(_iso_value(ctx, "2026-12-12T10:00:00+08:00"),
                         "2026-12-12T10:00:00+08:00")
        self.assertRegex(_iso_value(ctx, "100.0"), r"\+08:00$")
        self.assertRegex(_iso_value(ctx, 100.0), r"\+08:00$")

        self.assertIsNone(_shape_time_fields(ctx, None, ("registered_at",)))
        shaped = _shape_time_fields(ctx, {"registered_at": 100.0},
                                    ("registered_at", "last_seen"))
        self.assertIn("registered_at", shaped)
        self.assertNotIn("last_seen", shaped)
        self.assertEqual(_shape_result(ctx, []), [])
        self.assertEqual(_shape_result(ctx, {"ok": True})["ok"], True)

    def test_p2_renew_checkpoint_ttl_expiry_and_no_renewed_at_write(self):
        ctx = self.ctx(now=100.0)
        _route_register(ctx, {"id": "n1", "endpoint": "unix:///n1", "lease_ttl": 45})
        acquired = _route_acquire(ctx, {"project": "p", "node": "n1", "ttl": 10})
        token = acquired["lease"]["token"]

        renewed = _route_renew(ctx, {
            "project": "p", "token": token,
            "checkpoint": {"step": 3, "cursor": "c3"}, "ttl": 20})
        self.assertTrue(renewed["ok"], renewed)
        self.assertEqual(renewed["lease"]["ttl"], 20)
        self.assertEqual(renewed["lease"]["checkpoint"], {"step": 3, "cursor": "c3"})
        self.assertEqual(renewed["lease"]["token"], token)
        self.assertEqual(renewed["lease"]["epoch"], 1)
        self.assertEqual(ctx.state["leases"]["p"]["expires_at"], 120.0)
        # renew extends only expires_at. The renewed_at value from acquire remains unchanged.
        self.assertEqual(ctx.state["leases"]["p"]["renewed_at"], 100.0)
        self.assertRegex(renewed["lease"]["expires_at"],
                         r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+08:00$")

        ctx.state["nodes"]["n1"]["lease_ttl"] = 60.0
        ctx.now = 120.0
        default_ttl = _route_renew(ctx, {"project": "p", "token": token})
        self.assertTrue(default_ttl["ok"], default_ttl)
        self.assertEqual(ctx.state["leases"]["p"]["ttl"], 60.0)
        self.assertEqual(ctx.state["leases"]["p"]["expires_at"], 180.0)

        self.assertEqual(_route_renew(ctx, {"project": "p", "token": "bad"})["code"],
                         "token_mismatch")
        self.assertEqual(_route_renew(ctx, {"project": "missing", "token": token})["code"],
                         "unknown_project")
        self.assertEqual(_route_renew(ctx, {"project": "p", "token": token, "ttl": 0})["code"],
                         "bad_ttl")

        ctx.now = 200.0
        expired = _route_renew(ctx, {"project": "p", "token": token})
        self.assertEqual(expired["code"], "lease_expired")
        self.assertEqual(ctx.state["leases"]["p"]["state"], "held")
        self.assertEqual(ctx.state["leases"]["p"]["expires_at"], 180.0)

        _route_register(ctx, {"id": "n2", "endpoint": "unix:///n2"})
        takeover = _route_acquire(ctx, {"project": "p", "node": "n2", "ttl": 30})
        self.assertTrue(takeover["ok"], takeover)
        self.assertEqual(takeover["lease"]["epoch"], 2)
        self.assertNotEqual(takeover["lease"]["token"], token)
        self.assertEqual(_route_renew(ctx, {"project": "p", "token": token})["code"],
                         "token_mismatch")

    def test_p2_reassign_ttl_and_failed_ledger_time(self):
        ctx = self.ctx(now=100.0)
        _route_register(ctx, {"id": "n1", "endpoint": "unix:///n1"})
        _route_register(ctx, {"id": "n2", "endpoint": "unix:///n2"})
        _route_acquire(ctx, {"project": "p", "node": "n1", "ttl": 10})
        ctx.state["nodes"]["n1"]["status"] = "lost"
        ctx.state["leases"]["p"]["expires_at"] = 0

        moved = _route_reassign(ctx, {"project": "p", "candidate": "n2", "ttl": 123})
        self.assertTrue(moved["ok"], moved)
        self.assertEqual(moved["lease"]["ttl"], 123)
        self.assertEqual(moved["lease"]["node"], "n2")
        self.assertRegex(moved["migration"]["migrated_at"],
                         r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+08:00$")

        failed_ctx = self.ctx(now=100.0)
        _route_register(failed_ctx, {"id": "n1", "endpoint": "unix:///n1"})
        _route_acquire(failed_ctx, {"project": "q", "node": "n1", "ttl": 10})
        failed_ctx.state["nodes"]["n1"]["status"] = "lost"
        failed_ctx.state["leases"]["q"]["expires_at"] = 0
        failed = _route_reassign(failed_ctx, {"project": "q"})
        self.assertEqual(failed["code"], "no_candidate")
        self.assertEqual(failed["migration"]["state"], "failed")
        self.assertRegex(failed["migration"]["migrated_at"],
                         r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+08:00$")

    def test_p2_heartbeat_unknown_node_is_rejected(self):
        ctx = self.ctx()
        out = _route_heartbeat(ctx, {"node": "missing", "load": {}})
        self.assertFalse(out["ok"])
        self.assertEqual(out["code"], "unknown_node")

    def _reassign_flow(self, ctx):
        ctx.state["nodes"]["n1"]["status"] = "lost"
        out = _route_reassign(ctx, {"project": "p", "candidate": "n1",
                                    "reason": "lost"})
        self.assertEqual(out["code"], "node_lost")
        self.assertEqual(len(_route_migrations(ctx, {})["migrations"]), 1)


if __name__ == "__main__":
    unittest.main()
