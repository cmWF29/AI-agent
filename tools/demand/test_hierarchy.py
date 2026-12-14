"""Local manifest and navigation tests, without a running Hive service."""
import json
import re
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import unquote

import yaml

from ai_new.modules.agent_common import demand_engine
from ai_new.modules.agent_common.demand_engine.private import _engine, _hierarchy, _schema
from tools.demand import hierarchy, write_back_safe


class ApiError(Exception):
    def __init__(self, text, code, status):
        super().__init__(text)
        self.code, self.status = code, status


def engine(root):
    def read(path, default):
        file = root / path
        if not file.is_file():
            return default
        return yaml.load(file.read_bytes(), Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))

    store = SimpleNamespace(root=root, list_dir=lambda path: sorted(
        (p.name for p in (root / path).iterdir()), reverse=True),
        stat_size=lambda path: (root / path).stat().st_size,
        stat_mtime=lambda path: (root / path).stat().st_mtime_ns, yaml_read=read)
    return _engine.Engine(SimpleNamespace(storage=SimpleNamespace(own=lambda _: store), ApiError=ApiError))


class TestHierarchy(unittest.TestCase):
    def test_real_manifest_and_all_links(self):
        tree, files = hierarchy.load(hierarchy.DATA)
        ctx, routes = engine(hierarchy.DATA).ctx, {}
        ctx.api = SimpleNamespace(register=lambda name, fn, *args, **kwargs: routes.update({name: fn}))
        runtime = demand_engine.setup(ctx)
        manifest = routes["demand_engine.manifest"](ctx, {})
        self.assertEqual(manifest["hierarchy"], tree)
        self.assertEqual(manifest["count"], len(files))
        self.assertEqual([row["id"] for row in manifest["items"]], [row["id"] for row in runtime.items()])
        self.assertEqual([row["routes"] for row in manifest["items"]], [row["do"] for row in runtime.items()])
        self.assertEqual(len(manifest["nodes"]), len(files))

        # The CLI and runtime share a builder. Check both against the declarations.
        parents, children, roots = {}, {}, {}
        for path in (hierarchy.DATA / "demands").iterdir():
            if path.suffix != ".yaml":
                continue
            record = yaml.load(path.read_bytes(), Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader)) or {}
            key = record.get("id", path.stem)
            self.assertEqual(files.get(key), path)
            parent = record.get("parent_id")
            parents[key] = parent
            if parent is None:
                tag = (record.get("tags") or ["core"])[0]
                roots.setdefault(tag, []).append(key)
            else:
                children.setdefault(parent, []).append(key)

        nodes = tree["nodes"]
        self.assertEqual(nodes.keys(), parents.keys())
        for key, parent in parents.items():
            self.assertEqual(nodes[key]["parent_id"], parent, key)
            self.assertEqual(nodes[key]["children"], sorted(children.get(key, [])), key)
        self.assertEqual([(g["id"], g["children"]) for g in tree["groups"]],
                         [(tag, sorted(roots[tag])) for tag in sorted(roots)])
        edges = [key for n in [*tree["groups"], *nodes.values()] for key in n["children"]]
        self.assertCountEqual(edges, files.keys())
        self.assertEqual(hierarchy.sync(tree, files, hierarchy.TREE, False), [])
        self.assertEqual(hierarchy.TREE, hierarchy.ROOT / "requirements/product")
        self.check_navigation(files, roots, nodes)

        with self.subTest("three levels with sorted siblings"):
            sample = _hierarchy.build([
                {"id": "view-ops"},
                {"id": "view-traces", "parent_id": "view-ops"},
                {"id": "view-trace", "parent_id": "view-traces"},
                {"id": "view-logs", "parent_id": "view-ops"},
                {"id": "view-span", "parent_id": "view-traces"},
            ], {})["nodes"]
            self.assertEqual(sample["view-ops"]["children"], ["view-logs", "view-traces"])
            self.assertEqual(sample["view-traces"]["children"], ["view-span", "view-trace"])
            self.assertEqual(sample["view-traces"]["parent_id"], "view-ops")
            self.assertEqual(sample["view-trace"]["parent_id"], "view-traces")

    def check_navigation(self, files, roots, nodes):
        def links(page, line):
            for label, url in re.findall(r"\[([^\]]+)\]\(([^)]+)\)", line):
                target = (page.parent / unquote(url)).resolve()
                self.assertTrue(target.is_file(), target)
                yield label, target

        root = hierarchy.TREE / "README.md"
        groups = dict(links(root, root.read_text(encoding="utf-8")))
        self.assertEqual(groups.pop("All requirements"), hierarchy.TREE.parent / "README.md")
        self.assertEqual(groups.keys(), roots.keys())
        pending = [(page, root, group, roots[group]) for group, page in groups.items()]
        seen, listed = {root}, []
        while pending:
            page, up, key, ids = pending.pop()
            self.assertNotIn(page, seen)
            seen.add(page)
            text = page.read_text(encoding="utf-8")
            self.assertIn(f"\n# {key}\n", text)
            nav = [("Up", up)]
            if up != root:
                nav.append(("Declaration", files[key]))
            self.assertEqual(list(links(page, text.split("## ")[0])), nav)
            rows = [line for line in text.splitlines() if line.startswith("- ")]
            self.assertEqual(len(rows), len(ids))
            for row, child in zip(rows, sorted(ids)):
                declaration, *branches = links(page, row)
                self.assertEqual(declaration, (child, files[child]))
                listed.append(child)
                node = nodes[child]
                if node["status"] != "active":
                    self.assertIn(f" · {node['status']}", row)
                self.assertEqual(len(branches), int(bool(node["children"])))
                if branches:
                    pending.append((branches[0][1], page, child, node["children"]))
        self.assertCountEqual(listed, files.keys())
        self.assertEqual(seen, set(hierarchy.TREE.rglob("README.md")))

    def test_invalid_edges(self):
        for code, rows in [
            ("duplicate_demand_id", [{"id": "a"}, {"id": "a"}]),
            ("missing_demand_parent", [{"id": "a", "parent_id": "unknown"}]),
            ("demand_parent_cycle", [{"id": "a", "parent_id": "a"}]),
            ("demand_parent_cycle", [{"id": "ok"}, {"id": "a", "parent_id": "b"},
                                     {"id": "b", "parent_id": "a"}]),
            ("invalid_demand_id", [{"id": "a", "parent_id": []}]),
            ("invalid_demand_id", [{"id": " "}]),
        ]:
            with self.subTest(code=code), self.assertRaisesRegex(_hierarchy.HierarchyError, code):
                _hierarchy.build(rows, {})

    def test_deep_and_stable(self):
        rows = [{"id": str(i), "parent_id": str(i + 1)} for i in range(1500)] + [{"id": "1500"}]
        rows.extend([{"id": "z", "parent_id": "1"}, {"id": "a", "parent_id": "1"}])
        tree = _hierarchy.build(rows, {})
        self.assertEqual(tree, _hierarchy.build(reversed(rows), {}))
        self.assertEqual(tree["nodes"]["1"]["children"], ["0", "a", "z"])
        self.assertEqual(json.loads(json.dumps(tree)), tree)
        paths = {key: hierarchy.DATA / f"{key}.yaml" for key in tree["nodes"]}
        pages = dict(hierarchy.pages(tree, paths, hierarchy.TREE))
        self.assertEqual(len(pages), 1502)
        self.assertLess(max(len(str(path)) for path in pages), 260)
        page = hierarchy.TREE / "g-core/README.md"
        for key in range(1500, 0, -1):
            url = re.search(r"\[Children \(\d+\)\]\(([^)]+)\)", pages[page])[1]
            child = (page.parent / unquote(url)).resolve()
            self.assertIn(f"\n# {key}\n", pages[child])
            self.assertIn(f"[Up]({hierarchy.link(child.parent, page)})", pages[child])
            page = child
        self.assertEqual(_hierarchy.build([], {}), {"nodes": {}, "groups": []})

    def test_live_edit_and_incremental_index(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp)
            folder, index = data / "demands", data / "tree"
            folder.mkdir()
            (folder / "root.yaml").write_text("inherit: [unrelated]\nview: {parent: menu}\n"
                                               "do: [{call: clock.now}]\n", encoding="utf8")
            runtime = engine(data)
            self.assertIsNone(runtime.manifest()["hierarchy"]["nodes"]["root"]["parent_id"])
            child = folder / "file.yaml"
            child.write_text("id: child\ntitle: Display title\nparent_id: root\nenabled: false\n", encoding="utf8")
            tree, files = hierarchy.load(data)
            self.assertEqual(tree, runtime.manifest()["hierarchy"])
            self.assertEqual(hierarchy.branch(tree, "root")["children"][0]["status"], "disabled")
            hierarchy.sync(tree, files, index, True)
            self.assertEqual(hierarchy.sync(tree, files, index, True), [])
            page = (index / "g-core/d-root/README.md").read_text(encoding="utf8")
            self.assertIn("[child](../../../demands/file.yaml) · disabled", page)
            self.assertNotIn("Display title", page)
            self.assertEqual(tree["nodes"]["child"]["title"], "Display title")
            child.write_text("id: child\nretired: true\n", encoding="utf8")
            tree, files = hierarchy.load(data)
            self.assertEqual(tree, runtime.manifest()["hierarchy"])
            self.assertTrue(hierarchy.sync(tree, files, index, False))
            hierarchy.sync(tree, files, index, True)
            self.assertFalse((index / "g-core/d-root").exists())
            self.assertEqual(tree["nodes"]["child"]["status"], "retired")
            page = (index / "g-core/README.md").read_text(encoding="utf8")
            self.assertIn("[child](../../demands/file.yaml) · retired", page)
            child.write_text("id: child\nparent_id: gone\n", encoding="utf8")
            with self.assertRaisesRegex(ApiError, "missing_demand_parent"):
                runtime.manifest()
            self.assertEqual(runtime.items()[0]["do"], ["clock.now"])

    def test_writeback_and_split_keep_parent(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "child.yaml"
            raw = "id: child\nparent_id: root\nwhat:\n  claim: demo\nhow:\n  do: []\n"
            path.write_text(raw, encoding="utf8")
            write_back_safe.apply_text_change(path, raw.replace("demo", "updated"), ("what", "how"), write=True)
            write_back_safe.write_one(path, {"answers": {"Q.a": {"value": "yes", "verified_by": "test:t.py::f"}}},
                                      write=True)
            record = yaml.safe_load(path.read_bytes())
            self.assertEqual(record["what"]["claim"], "updated")
            self.assertIn("Q.a", record["answers"])
            self.assertEqual(_schema.flatten(_schema.split(record))["parent_id"], "root")
