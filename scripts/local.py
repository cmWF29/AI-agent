"""Provision a new local Hive data root from Git and start it without editing the checkout."""
import argparse
import hashlib
from contextlib import contextmanager
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tempfile

import yaml

ROOT = Path(__file__).resolve().parents[1]
if __package__ in (None, ""):
    sys.path.insert(0, str(ROOT))

from hive_policy import policy
from scripts.local_image import server_command
from ai_new.modules.agent_common.codec.private import _codec


def write_yaml(path, data):
    path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")


def sync_mcp(root):
    import asyncio
    from ai_new.modules.agent_common.config.private._loader import _deep_merge
    from ai_new.modules.agent_common.net.private._mcp import discover

    common = root / "agent_common"
    defaults = yaml.safe_load((common / "config/config.default.yaml").read_bytes())
    override = common / "config/config.yaml"
    cfg = _deep_merge(defaults, yaml.safe_load(override.read_bytes()) if override.exists() else {})["mcp"]
    catalog = asyncio.run(discover(cfg["servers"], policy.net.timeout_seconds))
    target = common / "tools/mcp-catalog.yaml"
    with tempfile.TemporaryDirectory(dir=target.parent) as stage:
        pending = Path(stage) / target.name
        write_yaml(pending, catalog)
        pending.replace(target)
    for name, entry in catalog.items():
        print(name, *entry["tools"])


def install_skills(root, names):
    """Provision selected release methods without replacing a deployment's library."""
    if not (root / "agent_common/config/config.yaml").is_file():
        raise ValueError(f"Missing Hive configuration in {root}")
    source = ROOT / "ai_new/modules/agent/todos/data/label-tree.yaml"
    rows = yaml.safe_load(source.read_bytes())["checklists"]
    requested = []
    for name in dict.fromkeys(names):
        matches = [v for v in rows.values() if v["path"][-1] == name]
        if len(matches) != 1:
            raise ValueError(f"Expected one built-in Skill named {name}")
        requested.append({k: matches[0].get(k, []) for k in ("path", "overview", "step", "tree", "tools")})
        requested[-1]["provenance"] = matches[0].get("provenance", {})
    os.environ["AI_NEW_DATA"] = str(root)
    from ai_new.modules.agent_common.boot.private._boot import Context, _build

    ctx = Context(ROOT)
    _build(ctx, start_phase=False)
    try:
        def library(section, **kwargs):
            response = ctx.demand_engine.run_callable("library-control", dict(section=section, **kwargs))
            if not response["ok"]:
                raise RuntimeError(response.get("error") or response.get("code"))
            return response["result"]

        for method in requested:
            state = library("methods")
            existing = [m for m in state["methods"] if m["path"] == method["path"]]
            if existing and existing != [method]:
                raise ValueError(f"Existing method differs: {method['path']}")
            if not existing:
                library("methods", change=dict(action="install", confirm=True,
                                               revision=state["revision"], method=method))
            if method not in library("methods")["methods"]:
                raise RuntimeError(f"Method could not be verified: {method['path']}")
            result = library("indexes", change=dict(action="sync", name="checklists", confirm=True,
                             revision=library("indexes")["revision"], query=method["overview"]))["result"]
            print(method["path"], "existing" if existing else "installed", "indexed", result["indexed"],
                  "reused", result["reused"], "first match", result["ranking"][0]["label"])
    finally:
        ctx.http.server_close()


def refresh_seed(collection):
    """Build release data through the console's Library operation, without live user data."""
    from ai_new.modules.agent_common.boot.private._boot import Context, _build

    if os.environ.get("AI_NEW_DATA"):
        raise ValueError("Run the release build outside a live data root.")
    with tempfile.TemporaryDirectory() as work:
        root = Path(work) / "release"
        provision(root)
        common = root / "agent_common"
        build = yaml.safe_load((common / "demand_engine/demands/ticket-models.yaml").read_bytes())
        config = common / "config/config.yaml"
        write_yaml(config, {**yaml.safe_load(config.read_bytes()), **build["installation"]["index_build"]})
        os.environ["AI_NEW_DATA"] = str(root)
        try:
            ctx = Context(ROOT)
            _build(ctx, start_phase=False)
            try:
                def indexes(**kwargs):
                    result = ctx.demand_engine.run_callable("library-control", dict(section="indexes", **kwargs))
                    if not result["ok"]:
                        raise RuntimeError(result)
                    return result["result"]

                change = dict(action="sync", confirm=True, revision=indexes()["revision"],
                              name=collection, query=collection)
                stats = indexes(change=change)["result"]
            finally:
                ctx.http.server_close()
        finally:
            del os.environ["AI_NEW_DATA"]
        source, = (root / "agent/logs/vectors" / collection).glob("*.sqlite3")
        target = ROOT / "ai_new/modules/agent/logs/data/vectors" / collection / source.name
        if not target.is_file() or target.is_symlink() or not target.resolve().is_relative_to(ROOT):
            raise ValueError("Embedding identity differs from the release seed.")
        with tempfile.TemporaryDirectory(dir=target.parent) as stage:
            shutil.copyfile(source, Path(stage) / source.name)
            (Path(stage) / source.name).replace(target)
        print(collection, "indexed", stats["indexed"], "reused", stats["reused"])


def seed_files():
    paths = subprocess.check_output(
        ["git", "-C", str(ROOT), "ls-files", "-z", "--", "ai_new/modules"],
        timeout=policy.acceptance.git_seconds).decode("utf-8")
    for name in paths.split("\0"):
        if "/data/" not in name:
            continue
        source = ROOT / name
        group, module, data, *parts = source.relative_to(ROOT / "ai_new/modules").parts
        if group not in ("agent", "agent_common") or data != "data":
            continue
        if module == "logs" and Path(*parts).parent.as_posix() not in ("vectors/tools", "vectors/checklists"):
            continue
        if source.is_symlink() or not source.resolve().is_relative_to(ROOT) or source.name == "config.yaml":
            raise ValueError(f"Unexpected seed file {name}")
        yield source, Path(group, module, *parts)


def bind_renderer(stage, destination, images, spec):
    images = images.resolve()
    server = images / spec["server"]
    weights = {flag: images / name for flag, name in spec["weights"].items()}
    for dependency in (server, *weights.values()):
        if not dependency.is_file():
            raise FileNotFoundError(dependency)
    private = stage / "renderer"
    private.mkdir()
    settings = policy.renderer.values()
    settings["render"]["sampler_name"] = spec["sampler"]
    arguments = [item for flag, path in weights.items() for item in (flag, str(path))]
    arguments.extend(["--max-vram", str(settings.pop("max_vram")), *spec["arguments"]])
    write_yaml(private / "service.yaml", dict(settings, server=str(server), arguments=arguments))
    (private / "service.key").write_text(secrets.token_hex(policy.session.nonce_bytes), encoding="ascii")
    argv = [sys.executable, "-I", "-B", str(ROOT / "scripts/local_image.py"), "render",
            str(destination / "renderer/service.yaml")]
    command = dict(project="*", name=spec["name"], desc=spec["description"], argv=argv, workspace_files=True)
    command["revision"] = _codec.digest(_codec.json_encode(command)["text"])["hex"]
    path = stage / "agent_common/tools/project-commands.yaml"
    commands = yaml.safe_load(path.read_bytes()) or {}
    commands.setdefault("*", {})[command["name"]] = command
    write_yaml(path, commands)


def bind_checkpoint(stage, destination, source, spec):
    payload = Path(source).read_bytes()
    if hashlib.sha256(payload).hexdigest() != spec["sha256"]:
        raise ValueError("Checkpoint runtime does not match the approved SHA-256 in ticket-models.yaml.")
    relative = Path("agent_common/exec/private-runtime") / spec["executable"]
    target = stage / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(payload)
    return dict(path=str(destination / relative), sha256=spec["sha256"], commands=spec["commands"])


def provision(destination, images=None, checkpoint=None):
    destination = destination.resolve()
    if destination.is_relative_to(ROOT):
        raise ValueError("Keep private Hive data outside the checkout.")
    if destination.exists():
        raise FileExistsError(f"Refusing to replace existing data at {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as work:
        stage = Path(tempfile.mkdtemp(dir=work))
        for source, relative in seed_files():
            target = stage / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
        demand = stage / "agent_common/demand_engine/demands/ticket-models.yaml"
        install = yaml.safe_load(demand.read_bytes())["installation"]
        config = install["config"]
        spec = install["checkpoint"]
        if os.name == "nt" and not checkpoint:
            candidate = shutil.which(spec["executable"])
            if candidate and hashlib.sha256(Path(candidate).read_bytes()).hexdigest() == spec["sha256"]:
                checkpoint = candidate
        if checkpoint:
            config.setdefault("exec", {})["windows_checkpoint_runtime"] = bind_checkpoint(
                stage, destination, checkpoint, spec)
        write_yaml(stage / "agent_common/config/config.yaml", config)
        if images:
            bind_renderer(stage, destination, images, install["image"])
        stage.rename(destination)
    from ai_new.modules.agent_common.boot.private._release import sync_root
    sync_root(destination, ROOT)


@contextmanager
def renderer(root):
    private = root / "renderer"
    config = private / "service.yaml"
    if not config.exists():
        yield
        return
    command = server_command(private, yaml.safe_load(config.read_bytes()))
    with (private / "service.log").open("wb") as log:
        process = subprocess.Popen(command, cwd=private, stdout=log, stderr=log,
                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        try:
            yield
        finally:
            if process.poll() is None:
                process.terminate()
            process.wait()


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--data", type=Path, default=Path.home() / ".hive-local")
    args.add_argument("--images", type=Path, help="Local renderer and weights directory, only on first setup")
    args.add_argument("--checkpoint-runtime", type=Path, help="Verified Windows BusyBox executable for first setup")
    args.add_argument("--init-only", action="store_true")
    args.add_argument("--sync-mcp", action="store_true", help="Refresh configured MCP contracts in an existing data root")
    args.add_argument("--install-skill", action="append", help="Install a named built-in Skill in an existing data root")
    args.add_argument("--refresh-seed", choices=("tools", "checklists"), help="Refresh one release index from Git inputs")
    options = args.parse_args()
    if options.refresh_seed:
        return refresh_seed(options.refresh_seed)
    root = options.data.resolve()
    if options.install_skill:
        return install_skills(root, options.install_skill)
    if options.sync_mcp:
        return sync_mcp(root)
    if options.init_only or options.images or options.checkpoint_runtime or not root.exists():
        provision(root, options.images, options.checkpoint_runtime)
        print(f"Initialized {root}")
    if options.init_only:
        return
    if not (root / "agent_common/config/config.yaml").is_file():
        raise ValueError(f"Missing Hive configuration in {root}")
    with renderer(root):
        return subprocess.call([sys.executable, "-B", str(ROOT / "agent_start.py")],
                               cwd=ROOT, env=dict(os.environ, AI_NEW_DATA=str(root)))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        sys.exit(f"Hive startup failed: {exc}")
