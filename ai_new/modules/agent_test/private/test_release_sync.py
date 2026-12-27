"""Release updates reach an existing data root without replacing runtime state."""
from __future__ import annotations

import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import yaml

from ai_new.modules.agent_common import plat
from ai_new.modules.agent_common.boot.private import _boot, _preflight, _release
from ai_new.modules.agent_test.private import _fixtures
from hive_policy import policy
from scripts import local


def put(base: Path, relative: str, payload):
    path = base / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(payload, (dict, list)):
        payload = yaml.safe_dump(payload, sort_keys=False, allow_unicode=False).encode("utf-8")
    elif isinstance(payload, str):
        payload = payload.encode("utf-8")
    path.write_bytes(payload)
    return path


class ArtifactPreflightTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = _fixtures.stage(Path(directory.name) / "site")
        self.artifacts = self.root / "agent/artifacts"
        self.enterContext(patch.dict(os.environ, AI_NEW_DATA=str(self.root), AI_NEW_NODE_CONFIG="",
                                     AI_NEW_STORE_URL="", AI_NEW_LLM_BASE_URL="", AI_NEW_PORT=""))

    def snapshot(self):
        return {path: (path.stat().st_size, path.stat().st_mtime_ns) for path in self.root.rglob("*")}

    def inspect(self, *, privileged=False):
        output = io.StringIO()
        with patch.object(_preflight, "_identity", return_value=("fixture-service", privileged)), \
                patch.object(_boot, "sync_root", side_effect=AssertionError("Unexpected sync")), \
                patch.object(_boot, "_build", side_effect=AssertionError("Unexpected assembly")), \
                redirect_stdout(output), redirect_stderr(output):
            code = _boot.main(["--check-artifacts"])
        self.assertIn("fixture-service", output.getvalue())
        return code, output.getvalue()

    def test_publication_check_uses_the_effective_root_before_release_sync(self):
        _fixtures.write_config(self.root, dict(artifacts=dict(paths=dict(index="shared.yaml",
                               ticket="output/{project}/{ticket}"))))
        put(self.artifacts, "index.yaml", "invalid")
        put(self.artifacts, "shared.yaml", "invalid")
        node = put(self.root, "node.yaml", dict(artifacts=dict(paths=dict(index="local/files.yaml"))))
        os.environ["AI_NEW_NODE_CONFIG"] = str(node)
        before = self.snapshot()
        code, text = self.inspect()
        self.assertEqual(code, 0, text)
        self.assertIn("[first_use]", text)
        self.assertIn(str(self.artifacts / "local/files.yaml"), text)
        self.assertIn(str(self.artifacts / "output"), text)
        self.assertNotIn("shared.yaml", text)
        command = [sys.executable, "-B", str(_release.CHECKOUT / "agent_start.py"), "--check-artifacts"]
        result = subprocess.run(command, cwd=self.root, capture_output=True, text=True,
                                timeout=policy.acceptance.startup_seconds)
        self.assertIn("[identity]", result.stdout)
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            self.assertEqual(result.returncode, 1)
            self.assertIn("privileged_identity", result.stderr)
        else:
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(str(self.artifacts / "local/files.yaml"), result.stdout)
            if os.name == "nt":
                self.assertIn("Windows ACLs", result.stdout)
        self.assertEqual(self.snapshot(), before)

    def test_publication_check_reports_denied_index_lock_and_directory_access(self):
        index = put(self.artifacts, "index.yaml", dict(entries=[dict(path="private-marker")]))
        lock = put(self.artifacts, "index.yaml.cas.lock", b"")
        project = self.artifacts / "projects"
        project.mkdir()
        before = self.snapshot()
        access = _preflight._access
        for denied, code in ((index, "index_access"), (lock, "lock_access"),
                             (self.artifacts, "directory_access"), (project, "directory_access")):
            def deny(path, mode):
                self.assertNotIn("config", path.parts)
                return False if path == denied and mode & os.W_OK else access(path, mode)
            with self.subTest(denied=denied), patch.object(_preflight, "_access", deny):
                status, text = self.inspect()
                self.assertEqual(status, 1, text)
                self.assertIn(f"[{code}]", text)
                self.assertIn(str(denied), text)
                self.assertIn("storage administrator", text)
                self.assertNotIn("private-marker", text)
        self.assertEqual(self.snapshot(), before)

    def test_failed_reads_never_select_another_index_or_print_private_content(self):
        index = put(self.artifacts, "index.yaml", dict(entries=[]))
        config = _fixtures.write_config(self.root, {})
        read = Path.read_text
        for target, issue in ((index, "index_access"), (config, "configuration_unavailable")):
            def denied(path, *args, **kwargs):
                if path == target:
                    raise PermissionError("private-marker")
                return read(path, *args, **kwargs)
            with self.subTest(target=target), patch.object(Path, "read_text", denied):
                code, text = self.inspect()
                self.assertEqual(code, 1, text)
                self.assertIn(issue, text)
                self.assertNotIn("private-marker", text)
        for invalid in ("entries: [private-marker", "entries: private-marker"):
            index.write_text(invalid, encoding="utf-8")
            code, text = self.inspect()
            self.assertEqual(code, 1, text)
            self.assertIn("[index_invalid]", text)
            self.assertNotIn("private-marker", text)
        _fixtures.write_config(self.root, dict(artifacts=dict(paths=dict(index="../private-marker"))))
        code, text = self.inspect()
        self.assertEqual(code, 1, text)
        self.assertIn("[configuration_unavailable]", text)

    def test_root_and_remote_checks_cannot_certify_the_service(self):
        with patch.object(_preflight, "packages_in", side_effect=AssertionError("Unexpected local inspection")):
            code, text = self.inspect(privileged=True)
            self.assertEqual(code, 1)
            self.assertIn("[privileged_identity]", text)
            with patch.dict(os.environ, AI_NEW_STORE_URL="https://remote.invalid", AI_NEW_STORE_TOKEN="private-marker"):
                code, text = self.inspect()
            self.assertEqual(code, 1)
            self.assertIn("[remote_storage]", text)
            self.assertIn("storage host", text)
            self.assertNotIn("remote.invalid", text)
            self.assertNotIn("private-marker", text)

    def test_regular_startup_does_not_gate_on_publication_access(self):
        with patch.object(_preflight, "run", side_effect=AssertionError("Unexpected check")), \
                patch.object(_boot, "sync_root") as sync, patch.object(_boot, "_build") as build, \
                patch.object(_boot, "_await_serve") as serve:
            self.assertEqual(_boot.main([]), 0)
        sync.assert_called_once_with(self.root, _boot.ROOT_DIR)
        build.assert_called_once()
        serve.assert_called_once()


class ChecklistReleaseTest(unittest.TestCase):
    source = "ai_new/modules/agent/todos/data/label-tree.yaml"
    catalog = "agent/todos/label-tree.yaml"
    seed = dict(path=["Shared"], overview="when needed", step="original")

    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.checkout = Path(work.name) / "checkout"
        self.root = Path(work.name) / "data"
        self.target = self.root / self.catalog

    def sync(self, rows):
        put(self.checkout, self.source, dict(checklists=rows))
        _release.sync_root(self.root, self.checkout)
        return yaml.safe_load(self.target.read_bytes())["checklists"]

    def test_deleted_seed_stays_deleted_across_restart_upgrade_and_reintroduction(self):
        self.sync({"shared": self.seed})
        put(self.root, self.catalog, dict(checklists={}, metadata={"keep": True}))
        self.assertEqual(self.sync({"shared": self.seed}), {})
        self.assertEqual(self.sync({"shared": self.seed}), {})
        updated = dict(self.seed, step="release edit")
        self.assertEqual(self.sync({"shared": updated, "other": self.seed}), {"other": self.seed})
        self.assertEqual(self.sync({}), {})
        self.assertEqual(self.sync({"shared": updated}), {})
        self.assertEqual(yaml.safe_load(self.target.read_bytes())["metadata"], {"keep": True})

    def test_updates_and_retires_only_matching_seeds(self):
        before = {"old": self.seed, "edited": self.seed}
        self.assertEqual(self.sync(before), before)
        updated = dict(self.seed, step="release edit")
        edited = dict(self.seed, ticket=None)
        local = {"edited": edited, "runtime": dict(self.seed, step="learned")}
        put(self.root, self.catalog, dict(checklists=dict(local, old=self.seed)))
        self.assertEqual(self.sync(dict(old=updated, edited=updated)), dict(local, old=updated))
        self.assertEqual(self.sync({}), local)
        self.assertEqual(self.sync(dict(old=self.seed, edited=updated)), dict(local, old=self.seed))

    def test_incomplete_manifest_leaves_the_installed_library_untouched(self):
        self.sync(dict(shared=self.seed))
        prior = self.target.read_bytes()
        put(self.root, _release.STATE, json.dumps(dict(files={})))
        with self.assertRaisesRegex(ValueError, "Invalid entries"):
            self.sync({})
        self.assertEqual(prior, self.target.read_bytes())

    def test_edited_seed_removed_while_retired_stays_deleted(self):
        rows = dict(deleted=self.seed, edited=self.seed)
        self.sync(rows)
        local = dict(edited=dict(self.seed, step="owner edit"))
        put(self.root, self.catalog, dict(checklists=local))
        self.assertEqual(self.sync(rows), local)
        self.assertEqual(self.sync({}), local)
        put(self.root, self.catalog, dict(checklists={}))
        self.assertEqual(self.sync(rows), {})

    def test_untracked_library_and_explicit_reinstall(self):
        local = dict(self.seed, step="local")
        put(self.root, self.catalog, dict(checklists={"same": local}))
        release = {"same": self.seed, "new": self.seed}
        self.assertEqual(self.sync(release), dict(same=local, new=self.seed))
        put(self.root, self.catalog, dict(checklists={}))
        self.assertEqual(self.sync(release), {})
        put(self.root, self.catalog, dict(checklists={"new": self.seed}))
        self.assertEqual(self.sync(release), {"new": self.seed})
        updated = dict(self.seed, step="release edit")
        self.assertEqual(self.sync({"new": updated}), {"new": updated})

    def fail_replace(self, target):
        replace = os.replace

        def reject_write(source, destination):
            if destination == target:
                self.assertTrue(plat.lock_held(str(self.target) + ".cas.lock"))
                self.assertTrue(plat.lock_held(str(self.root / _release.STATE) + ".cas.lock"))
                raise OSError("interrupted release")
            replace(source, destination)

        return patch.object(os, "replace", reject_write)

    def test_failed_catalog_replace_preserves_baseline_and_uses_runtime_lock(self):
        self.sync({"shared": self.seed})
        manifest = self.root / _release.STATE
        previous = manifest.read_bytes()
        with self.fail_replace(self.target):
            with self.assertRaisesRegex(OSError, "interrupted release"):
                self.sync({})
        self.assertEqual(manifest.read_bytes(), previous)
        self.assertEqual(yaml.safe_load(self.target.read_bytes())["checklists"], {"shared": self.seed})
        self.assertEqual(self.sync({}), {})

    def test_interrupted_manifest_replace_recovers_release_and_subsequent_owner_removal(self):
        self.sync({"retired": self.seed})
        with self.fail_replace(self.root / _release.STATE):
            with self.assertRaisesRegex(OSError, "interrupted release"):
                self.sync({"added": self.seed})
        self.assertEqual(yaml.safe_load(self.target.read_bytes())["checklists"], {"added": self.seed})
        put(self.root, self.catalog, dict(checklists={}))
        self.assertEqual(self.sync({"added": self.seed}), {})
        self.assertEqual(self.sync(dict(added=self.seed, retired=self.seed)), {"retired": self.seed})


class ReleaseSyncTest(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.base = Path(work.name)
        self.checkout = self.base / "package"
        self.root = self.base / "site"

    def test_checkout_runtime_data_cannot_enter_a_new_or_existing_data_root(self):
        files = dict((relative, source) for source, relative in _release.release_files())
        for relative, source in files.items():
            put(self.checkout, source.relative_to(_release.CHECKOUT), source.read_bytes())
        dirty = ("agent/projects/private-project.yaml", "agent_common/config/console-overrides.yaml",
                 "agent_common/config/config.yaml", "agent_common/config/config.json", "agent/web/console/extra.js",
                 "agent/tickets/tickets/T-local/runtime.json", "agent/todos/reviews/private.yaml",
                 "agent/logs/vectors/tools/run.sqlite3", "agent/logs/vectors/memory/local.sqlite3",
                 "agent/logs/sessions/run.yaml", "agent/logs/wire/call.jsonl", "agent/auth/sessions/private.yaml",
                 "agent/nodes/registry.json", "agent/artifacts/projects/P/private.txt")
        for name in dirty:
            group, module, tail = name.split("/", 2)
            put(self.checkout, f"ai_new/modules/{group}/{module}/data/{tail}", "source runtime")
            put(self.root, name, "destination runtime")
        site = "agent/web/console/practice.js"
        put(self.root, site, "earlier release")
        _release.sync_root(self.root, self.checkout)
        self.assertEqual((self.root / site).read_bytes(), files[site].read_bytes())
        changed = [name for name in dirty if (self.root / name).read_bytes() != b"destination runtime"]
        self.assertEqual(changed, [], "Startup overwrote destination runtime data")
        self.assertEqual(set(json.loads((self.root / _release.STATE).read_bytes())["files"]), set(files))
        fresh = self.base / "fresh"
        with patch.object(local, "ROOT", self.checkout), patch.object(subprocess, "check_output", side_effect=AssertionError):
            local.provision(fresh)
        self.assertFalse(any((fresh / name).exists() for name in dirty if not name.endswith("/config.yaml")))
        self.assertNotIn("source runtime", (fresh / "agent_common/config/config.yaml").read_text("utf8"))
        self.assertEqual(set(json.loads((fresh / _release.STATE).read_bytes())["files"]), set(files))
        modules = self.checkout / "ai_new/modules"
        put(modules, "agent_test/data/checks.yaml", "checks: []")
        put(modules, "agent_test/data/private.yaml", "private")
        with patch.object(_fixtures, "ROOT", self.checkout), patch.object(_fixtures, "MODULES", modules):
            staged = _fixtures.stage(self.base / "tests")
            self.assertEqual((staged / "agent_test/checks.yaml").read_bytes(), b"checks: []")
            self.assertEqual({p.relative_to(staged).as_posix() for p in staged.rglob("*") if p.is_file()},
                             set(files) | {"agent_test/checks.yaml"})
            (modules / "agent_test/data/checks.yaml").unlink()
            (modules / "agent_test/data/checks.yaml").hardlink_to(modules / "agent_test/data/private.yaml")
            with self.assertRaisesRegex(ValueError, "link"):
                _fixtures.stage(self.base / "linked")

    def test_release_list_matches_tracked_module_data(self):
        paths = list(_release.release_files())
        declared = set(_release.RELEASE_FILES)
        self.assertEqual(declared, {name for _, name in paths}, "Missing packaged release files")
        for source, name in paths:
            if name in _release.SEEDS:
                _release.release_bytes(source, name)
        checkout = _release.CHECKOUT
        if not (checkout / ".git").exists():
            return
        env = os.environ.copy()
        # Windows drops empty environment values when a test restores os.environ.
        for index in range(int(env.get("GIT_CONFIG_COUNT", 0))):
            env.setdefault(f"GIT_CONFIG_VALUE_{index}", "")
        tracked = subprocess.check_output(
            ["git", "-C", str(checkout), "ls-files", "-z", "--", "ai_new/modules/agent", "ai_new/modules/agent_common"],
            timeout=policy.acceptance.git_seconds, env=env).decode("utf8").split("\0")
        expected = {path for path in tracked if "/data/" in path}
        self.assertEqual(expected, {path.relative_to(checkout).as_posix() for path, _ in paths},
                         "Update the release list in boot/data/profiles.yaml after reviewing each path")

    def test_links_and_path_escapes_cannot_redirect_release_reads_or_writes(self):
        source = "ai_new/modules/agent/web/data/console/practice.js"
        outside = put(self.base, "outside/practice.js", "private")
        file = self.checkout / source
        file.parent.mkdir(parents=True)
        file.hardlink_to(outside)
        with self.assertRaisesRegex(ValueError, "link"):
            _release.sync_root(self.root, self.checkout)
        file.unlink()
        put(self.checkout, source, "release")
        for parent in (self.checkout / "ai_new/modules/agent", self.root / "agent"):
            with self.subTest(parent=parent):
                link = parent / "todos"
                parent.mkdir(parents=True, exist_ok=True)
                if os.name == "nt":
                    import _winapi
                    _winapi.CreateJunction(str(outside.parent), str(link))
                else:
                    link.symlink_to(outside.parent, target_is_directory=True)
                with self.assertRaisesRegex(ValueError, "link"):
                    _release.sync_root(self.root, self.checkout)
                with self.assertRaisesRegex(ValueError, "link"):
                    local.provision(link / "new")
                self.assertFalse((outside.parent / "new").exists())
                if os.name == "nt":
                    link.rmdir()
                else:
                    link.unlink()
        (self.root / _release.STATE).hardlink_to(outside)
        with self.assertRaisesRegex(ValueError, "link"):
            _release.sync_root(self.root, self.checkout)
        self.assertEqual(outside.read_bytes(), b"private")
        for path in ("agent/web/../../escape", "C:/outside/data", "agent/web/..\\escape", "/agent/web/a"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                _release.source_path(self.checkout, path)

    def test_verified_seeds_never_import_runtime_bytes(self):
        for name in _release.SEEDS:
            with self.subTest(seed=name):
                source = _release.source_path(self.checkout, name)
                source.parent.mkdir(parents=True, exist_ok=True)
                source.write_bytes(b"private host data")
                with self.assertRaisesRegex(ValueError, "seed"):
                    _release.sync_root(self.root, self.checkout)
                self.assertFalse((self.root / name).exists())
                put(self.root, name, b"existing site data")
                shutil.copyfile(_release.source_path(_release.CHECKOUT, name), source)
                _release.sync_root(self.root, self.checkout)
                self.assertEqual((self.root / name).read_bytes(), b"existing site data")

    def test_offline_seed_refresh_binds_only_the_selected_embedding_identity(self):
        name, = [n for n in _release.SEEDS if "/vectors/tools/" in n]
        profile = put(self.checkout, _release.PROFILE.relative_to(_release.CHECKOUT), _release.PROFILE.read_bytes())
        original = _release.source_path(_release.CHECKOUT, name)
        target = put(self.checkout, original.relative_to(_release.CHECKOUT), original.read_bytes())
        with self.assertRaisesRegex(ValueError, "identity"):
            _release.update_seed(self.checkout, "agent/logs/vectors/tools/new.sqlite3", b"new build")
        self.assertEqual(target.read_bytes(), original.read_bytes())
        self.assertEqual(profile.read_bytes(), _release.PROFILE.read_bytes())
        _release.update_seed(self.checkout, name, b"new build")
        updated = yaml.safe_load(profile.read_bytes())["release"]["seeds"]
        self.assertEqual(updated, {**_release.SEEDS, name: _release._digest(b"new build")})
        with patch.dict(_release.SEEDS, updated):
            _release.sync_root(self.root, self.checkout)
        self.assertEqual((self.root / name).read_bytes(), b"new build")

    def test_sync_updates_release_assets_and_preserves_runtime_state(self):
        with tempfile.TemporaryDirectory() as work:
            base = Path(work)
            checkout = base / "checkout"
            root = base / "data"
            put(checkout, "ai_new/modules/agent/web/data/console/practice.js", "release-2")
            put(checkout, "ai_new/modules/agent/todos/data/prompts.yaml", "prompt: new\n")
            put(checkout, "ai_new/modules/agent_common/config/data/config.default.yaml", "x: 1\n")
            put(root, "agent/web/console/practice.js", "release-1")
            put(root, "agent/todos/prompts.yaml", "prompt: new\n")
            put(root, "agent_common/config/config.yaml", "secret: keep\n")
            put(root, "agent/tickets/tickets.json", "{\"ticket\": 1}\n")
            put(root, "agent/artifacts/projects/p/out.txt", "user file\n")

            counts = _release.sync_root(root, checkout)

            self.assertEqual((root / "agent/web/console/practice.js").read_text("utf-8"), "release-2")
            self.assertEqual((root / "agent_common/config/config.yaml").read_text("utf-8"), "secret: keep\n")
            self.assertEqual((root / "agent/tickets/tickets.json").read_text("utf-8"), "{\"ticket\": 1}\n")
            self.assertEqual((root / "agent/artifacts/projects/p/out.txt").read_text("utf-8"), "user file\n")
            self.assertGreaterEqual(counts["written"], 1)
            self.assertTrue(json.loads((root / _release.STATE).read_text("utf-8"))["files"])

    def test_mutable_yaml_follows_release_only_when_unmodified_and_preserves_edits(self):
        with tempfile.TemporaryDirectory() as work:
            base = Path(work)
            checkout = base / "checkout"
            root = base / "data"
            rel = "ai_new/modules/agent/todos/data/prompts.yaml"
            target = "agent/todos/prompts.yaml"
            put(checkout, rel, "a: 1\n")
            put(root, target, "a: 1\n")
            _release.sync_root(root, checkout)

            put(checkout, rel, "a: 2\n")
            _release.sync_root(root, checkout)
            self.assertEqual((root / target).read_text("utf-8"), "a: 2\n")

            put(root, target, "a: 99\n")
            put(checkout, rel, "a: 3\n")
            _release.sync_root(root, checkout)
            self.assertEqual((root / target).read_text("utf-8"), "a: 99\n")

            put(checkout, rel, "a: 4\n")
            _release.sync_root(root, checkout)
            self.assertEqual((root / target).read_text("utf-8"), "a: 99\n")

    def test_label_tree_merge_keeps_runtime_methods_and_adds_release_methods(self):
        with tempfile.TemporaryDirectory() as work:
            base = Path(work)
            checkout = base / "checkout"
            root = base / "data"
            rel = "ai_new/modules/agent/todos/data/label-tree.yaml"
            target = "agent/todos/label-tree.yaml"
            shared = dict(path=["Shared"], overview="old", step="old step")
            runtime = dict(path=["Runtime"], overview="learned", step="local step")
            released = dict(path=["Release"], overview="new", step="new step")
            put(checkout, rel, dict(checklists={"shared": shared}))
            put(root, target, dict(checklists={"shared": shared}))
            _release.sync_root(root, checkout)

            local = yaml.safe_load((root / target).read_text("utf-8"))
            local["checklists"]["runtime"] = runtime
            local["checklists"]["shared"]["step"] = "runtime edit"
            put(root, target, local)
            updated = dict(shared, step="release step")
            put(checkout, rel, dict(checklists={"shared": updated, "released": released}))
            _release.sync_root(root, checkout)

            merged = yaml.safe_load((root / target).read_text("utf-8"))["checklists"]
            self.assertEqual(set(merged), {"shared", "runtime", "released"})
            self.assertEqual(merged["runtime"], runtime)
            self.assertEqual(merged["released"], released)
            self.assertEqual(merged["shared"]["step"], "runtime edit")

    def test_vector_seed_restores_missing_index_but_preserves_existing(self):
        with tempfile.TemporaryDirectory() as work:
            base = Path(work)
            checkout = base / "checkout"
            root = base / "data"
            relative, = [name for name in _release.SEEDS if "/vectors/checklists/" in name]
            origin = _release.source_path(_release.CHECKOUT, relative)
            put(checkout, origin.relative_to(_release.CHECKOUT), origin.read_bytes())
            target = put(root, relative, b"runtime")
            _release.sync_root(root, checkout)
            self.assertEqual(target.read_bytes(), b"runtime")

            target.unlink()
            put(checkout, origin.with_name("b.sqlite3").relative_to(_release.CHECKOUT), b"seed-b")
            _release.sync_root(root, checkout)
            self.assertEqual(target.read_bytes(), origin.read_bytes())
            self.assertFalse(target.with_name("b.sqlite3").exists())


if __name__ == "__main__":
    unittest.main()
