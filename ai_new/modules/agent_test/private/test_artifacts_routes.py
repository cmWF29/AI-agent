"""Test artifact route setup, scope ownership resolution, write paths and index merging."""
import sys
import unittest
from types import SimpleNamespace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from ai_new.modules.agent.artifacts import (_cfg, _cfg_paths, _msg_tpl,
                                          _route_purge, _route_resolve, _route_save, setup)
from ai_new.modules.agent.artifacts.private import _pure
from ai_new.modules.agent_common.codec.private import _codec
from ai_new.modules.agent_common.scope.private import _pure as scope_pure

from ai_new.modules.agent_test.private._prompt_fixture import MODULES, load

TPL = load(MODULES / "agent/artifacts/data/messages.yaml")


class FakeApi:
    def __init__(self, ticket_rec=None, index=None, cfg=None):
        self.ticket_rec = ticket_rec
        self.index = index
        self.cfg = {"artifacts.paths": {"public": "pub", "project": "projects/{project}/item",
                                        "ticket": "projects/{project}/tickets/{ticket}/item",
                                        "index": "products/index.yaml"},
                    "taxonomy": {"doc_kinds": ["artifact", "docs"], "sources": ["llm", "system"]}}
        self.cfg.update(cfg or {})
        self.registered = []
        self.demands = []

    def register(self, name, fn, desc=None, module=None):
        self.registered.append(name)

    def call(self, name, payload=None, caller=None):
        p = payload or {}
        if name.startswith("artifacts."):
            return getattr(_pure, name.split(".", 1)[1])(p)
        if name.startswith("scope."):
            fn = name.split(".", 1)[1]
            if fn == "resolve":
                cleaned = scope_pure.clean(p)
                if not cleaned.get("ok"):
                    return cleaned
                rid = self.call("store.id", {"value": cleaned.get("value")})
                return {"ok": True, "kind": cleaned.get("kind"),
                        "id": rid.get("id") or ""}
            return getattr(scope_pure, fn)(p)
        if name == "config.get":
            return {"value": self.cfg.get(p.get("key"))}
        if name == "tickets.record_path":
            return {"path": "tickets/%s.yaml" % (p.get("id") or "")}
        if name == "store.read":
            if p.get("module") == "agent/artifacts" and p.get("path") == "messages.yaml":
                return {"value": TPL}
            if p.get("module") == "agent/tickets":
                return {"value": self.ticket_rec}
            if p.get("module") == "agent/artifacts":
                return {"value": {"entries": self.index or []}}
            raise AssertionError(p)
        if name == "store.id":
            value = p.get("value")
            return {"id": value or ""}
        if name == "codec.hex_from_base64":
            return _codec.hex_from_base64(p["text"])
        if name == "clock.now":
            return {"iso": "2026-01-01T00:00:00Z"}
        if name == "projects.workspace":
            return {"ok": False}
        raise AssertionError(name)


class FakeTools:
    def __init__(self):
        self.demands = []

    def install(self, owner, **handlers):
        from ai_new.modules.agent_test.private._prompt_fixture import registered_tools
        for t in registered_tools(owner, handlers):
            self.demands.append((t["name"], t["demand"], [(p["name"], p.get("required", False)) for p in t["params"]]))


def make_ctx(**kw):
    api = FakeApi(**kw)
    return SimpleNamespace(api=api, tools=FakeTools()), api


class SetupTest(unittest.TestCase):
    def test_setup_registers_routes_and_demands(self):
        import yaml

        ctx, api = make_ctx()
        self.assertEqual(_cfg_paths(ctx)["public"], "pub")
        self.assertEqual(_msg_tpl(ctx), TPL)
        self.assertEqual(_cfg(ctx, "taxonomy")["doc_kinds"], ["artifact", "docs"])
        self.assertTrue(setup(ctx))
        for name in ("artifacts.base", "artifacts.rel",
                     "artifacts.viewed", "artifacts.screen",
                      "artifacts.resolve", "artifacts.save",
                     "artifacts.purge", "artifacts.index_change"):
            self.assertIn(name, api.registered)
        self.assertEqual(ctx.tools.demands, [])
        demands = MODULES / "agent_common/demand_engine/data/demands"
        for name in ("artifacts-write", "artifacts-read"):
            demand = yaml.safe_load((demands / f"{name}.yaml").read_text(encoding="utf-8"))
            self.assertEqual(demand["id"], name)
            calls = {step["call"]: step["with"] for step in demand["how"]["do"]}
            if name == "artifacts-write":
                self.assertEqual(calls["artifacts.save"], {key: {"get": f"input.{key}"} for key in demand["input"]})
            else:
                for call, keys in (("artifacts.resolve", ("layer", "project", "ticket")),
                                   ("artifacts.rel", ("path",)), ("store.read_page", ("offset", "limit"))):
                    for key in keys:
                        self.assertEqual(calls[call][key], {"get": f"input.{key}"})


class ResolveTest(unittest.TestCase):
    def test_layer_and_project_resolution(self):
        for request, record, expected in (
            (dict(layer="ticket", project="p1", ticket="t1"), None,
             dict(layer="ticket", project="p1", ticket="t1")),
            (dict(layer="project", project="p2"), {"project": "wrong"},
             dict(layer="project", project="p2", ticket="")),
            (dict(layer="project", project="p2", ticket="ignored"), {"project": "wrong"},
             dict(layer="project", project="p2", ticket="")),
            (dict(ticket="t3"), {"project": "p3"}, dict(layer="ticket", project="p3", ticket="t3")),
        ):
            with self.subTest(request=request):
                ctx, _ = make_ctx(ticket_rec=record)
                self.assertEqual(_route_resolve(ctx, request), expected)

    def test_missing_project_returns_404(self):
        for ticket, record in (("t4", {}), ("t5", None)):
            with self.subTest(ticket=ticket):
                ctx, api = make_ctx(ticket_rec=record)
                if record is None:
                    api.cfg["artifacts.paths"] = {"public": "pub"}
                    ctx.api.call = _no_tpl(api.call)
                self.assertEqual(_route_resolve(ctx, {"ticket": ticket}), {
                    "ok": False, "code": "missing_project", "status": 404,
                    "error": TPL["missing_project"].format(ticket=ticket)})


def _no_tpl(orig):
    def call(name, payload=None, caller=None):
        if name == "store.read" and (payload or {}).get("module") == "agent/artifacts":
            return {"value": {}}
        return orig(name, payload, caller)
    return call


class PurgeTest(unittest.TestCase):
    def assert_purge(self, ctx, request, kept):
        from copy import deepcopy
        before = deepcopy(ctx.api.index)
        plan = _route_purge(ctx, request)
        self.assertEqual(ctx.api.index, before)
        removing = ["projects/p/tickets/t1/item"]
        if request["project_purge"]:
            removing.append("projects/p/item")
        expected = dict(kind="update", module="agent/artifacts", path="products/index.yaml",
                        fn="artifacts.index_change", create=True, return_value=False, args=dict(request, removing=removing))
        self.assertEqual(plan, dict(effects=[expected]))
        effect, = plan["effects"]
        updated = ctx.api.call(effect["fn"], dict(effect["args"], rec=dict(entries=ctx.api.index)))
        self.assertEqual(updated, dict(entries=[before[i] for i in kept]))
        self.assertEqual(ctx.api.index, before)

    def test_project_purge_matches_recorded_owners(self):
        ctx, _ = make_ctx(index=[
            {"path": "projects/p/items/a.md"},
            {"path": "projects/p/tickets/t1/items/b.md", "ticket": "t1"},
            {"path": "shared/a.md", "project": "p", "ticket": "", "layer": "project"},
            {"path": "items/b.md", "project": "P", "ticket": "T1", "layer": "ticket"},
            {"path": "public/c.md", "project": "p", "ticket": "t1", "layer": "public"},
            {"path": "projects/other/item/d.md", "project": "other", "ticket": "t1"},
            {"path": "projects/p/items/e.md", "project": "", "ticket": ""},
        ])
        self.assert_purge(ctx, dict(project="p", project_purge=True, tickets=["t1"]), [0, 1, 4, 5, 6])

    def test_ticket_purge_requires_the_owner_pair(self):
        ctx, _ = make_ctx(index=[
            {"path": "outbox/report.md", "project": "p", "ticket": "T1"},
            {"path": "projects/p/tickets/t1/items/name"},
            {"path": "projects/other/tickets/t1/item/b.md", "project": "other", "ticket": "t1"},
            {"path": "projects/p/tickets/t1/items/c.md", "ticket": "t1"},
            {"path": "projects/p/item/d.md", "project": "p"},
            {"path": "projects/p/tickets/t10/item/keep.md", "project": "p", "ticket": "t10"},
            {"path": "public/e.md", "project": "p", "ticket": "t1", "layer": "public"},
            {"path": "shared/keep.md", "project": "p", "ticket": "t1", "layer": "project"},
            {"path": "projects/p/tickets/t2/item/f.md", "project": "p", "ticket": "t2"},
        ])
        self.assert_purge(ctx, dict(project="p", project_purge=False, tickets=["t1"]), list(range(1, 9)))

    def test_retained_entries_block_conflicting_directory_removal(self):
        ctx, _ = make_ctx()
        for project_purge, path in ((True, "projects/p/ITEM/unsafe"), (False, "projects/p/tickets/T1/item/unsafe")):
            request = dict(project="p", tickets=["t1"], project_purge=project_purge)
            effect, = _route_purge(ctx, request)["effects"]
            for owner in ({}, dict(project="other", ticket="t1"), dict(layer="public", project="p")):
                with self.subTest(path=path, owner=owner):
                    index = dict(entries=[dict(owner, path=path)])
                    result = ctx.api.call(effect["fn"], dict(effect["args"], rec=index))
                    self.assertEqual(result["code"], "artifact_owner_conflict")
                    self.assertIn(path, result["error"])
                    self.assertNotIn("entries", result)


class SaveTest(unittest.TestCase):
    def test_project_path_reservation_follows_the_ticket_template(self):
        ctx, api = make_ctx()
        api.cfg["artifacts.paths"].update(project="shelf/{project}", ticket="shelf/{project}/cases/job-{ticket}/files")
        for path in ("cases/job-A/files/report", "CASES./JOB-A/Files/report", "cases/job-A/files"):
            result = _route_save(ctx, dict(layer="project", project="p", path=path))
            self.assertEqual(result["code"], "reserved_ticket_directory")
            self.assertNotIn("effects", result)
        for path in ("tickets/A/report", "cases/job-A/files-other/report", "cases/project/files/report"):
            self.assertIn("effects", _route_save(ctx, dict(layer="project", project="p", path=path)))

    def test_base_failure_passthrough(self):
        ctx, api = make_ctx()
        from unittest import mock
        with mock.patch.object(_pure, "base",
                               return_value={"ok": False, "code": "base_fail"}):
            got = _route_save(ctx, {"path": "a.md", "layer": "public"})
        self.assertEqual(got, {"ok": False, "code": "base_fail"})

    def test_invalid_metadata_has_no_write_effects(self):
        ctx, _ = make_ctx()
        for field, value, error in (("doc_kind", "bogus", "bad_doc_kind"), ("source", "robot", "bad_source")):
            for scope in ({}, {"layer": "public"}):
                with self.subTest(field=field, scope=scope):
                    got = _route_save(ctx, {"path": "a.md", field: value, **scope})
                    self.assertEqual(got["code"], error)
                    self.assertNotIn("effects", got)

    def test_save_root_workspace_mirror(self):
        ctx, api = make_ctx(ticket_rec={"project": "p9"})
        ctx.calls = getattr(ctx, "calls", {})

        orig = api.call

        def call(name, payload=None, caller=None):
            if name == "projects.workspace":
                return {"ok": True, "mode": "root", "root": "/w"}
            return orig(name, payload, caller)

        api.call = call
        got = _route_save(ctx, {"path": "docs/a.md", "content": "文",
                                "doc_kind": "docs", "source": "system",
                                "layer": "ticket", "ticket": "t1"})
        self.assertEqual((got["doc_kind"], got["source"]), ("docs", "system"))
        entry = got["effects"][0]["args"]["entry"]
        self.assertEqual((entry["doc_kind"], entry["source"]), ("docs", "system"))
        self.assertEqual(got["workspace_path"], "tickets/t1/docs/a.md")
        self.assertEqual(got["effects"][1:], [dict(kind="write_workspace_text", module="agent/artifacts",
                                                   project="p9", ticket="t1", path="docs/a.md",
                                                   module_path="projects/p9/tickets/t1/item/docs/a.md", text="文")])

    def test_ticket_layer_text_with_index_merge(self):
        ctx, api = make_ctx(ticket_rec={"project": "p9"}, index=[{"path": "old.md"}])
        got = _route_save(ctx, {"path": "docs/a.md", "content": "文",
                                "layer": "ticket", "ticket": "t1"})
        self.assertEqual(got["path"], "projects/p9/tickets/t1/item/docs/a.md")
        self.assertEqual(got["size"], 3)
        self.assertEqual(got["doc_kind"], "artifact")
        self.assertEqual(got["source"], "llm")
        kinds = [e["kind"] for e in got["effects"]]
        self.assertEqual(kinds, ["update"])
        effect = got["effects"][0]
        self.assertEqual((effect["module_path"], effect["text"]), (got["path"], "\u6587"))
        entries = _pure.index_change(dict(effect["args"], rec=dict(entries=api.index)))["entries"]
        self.assertEqual(entries, [{"path": "old.md"}, effect["args"]["entry"]])
        self.assertEqual(entries[1]["path"], "projects/p9/tickets/t1/item/docs/a.md")

    def test_base64_content(self):
        ctx, api = make_ctx()
        original = api.call

        def no_workspace(name, payload=None, caller=None):
            self.assertNotEqual(name, "projects.workspace")
            return original(name, payload, caller)

        api.call = no_workspace
        for text, expected in (("QUJDRA==", b"ABCD"), ("AP8=", b"\x00\xff")):
            with self.subTest(text=text):
                got = _route_save(ctx, dict(path="a.bin", content=text, encoding="base64", layer="public"))
                self.assertEqual(got["size"], len(expected))
                effect, = got["effects"]
                self.assertEqual((effect["kind"], effect["module_path"]), ("update", "pub/a.bin"))
                self.assertEqual(bytes.fromhex(effect["hex"]), expected)

    def test_missing_write_owner_has_no_effects(self):
        for request, record, error in (
            (dict(layer="project", project=""), None, "project_identity_missing"),
            (dict(layer="ticket", ticket=""), {"project": "p"}, "ticket_identity_missing"),
            (dict(layer="ticket", ticket="t1"), {}, "ticket_project_unresolved"),
            (dict(layer="ticket", ticket="t1", project="claimed"), {}, "ticket_project_unresolved"),
        ):
            with self.subTest(request=request, error=error):
                ctx, _ = make_ctx(ticket_rec=record)
                got = _route_save(ctx, dict(request, path="a.md"))
                self.assertIs(got["ok"], False)
                self.assertEqual(got["code"], error)
                self.assertEqual(got["error"], TPL[error].format(ticket=request.get("ticket")))
                if error == "ticket_project_unresolved":
                    self.assertIn(request["ticket"], got["error"])
                self.assertNotIn("effects", got)

    def test_invalid_paths_do_not_write(self):
        ctx, _ = make_ctx()
        for path, code in (("../x", "path_escape"), ("", "bad_path")):
            with self.subTest(path=path):
                got = _route_save(ctx, {"path": path, "layer": "public"})
                self.assertEqual(got["code"], code)
                if code == "path_escape":
                    self.assertEqual(got["status"], 403)
                self.assertNotIn("effects", got)

    def test_default_index_path_without_config(self):
        ctx, api = make_ctx()
        api.cfg["artifacts.paths"] = {"public": "pub"}
        got = _route_save(ctx, {"path": "a.md", "layer": "public"})
        self.assertEqual(got["effects"][0]["path"], "index.yaml")


if __name__ == "__main__":
    unittest.main()
