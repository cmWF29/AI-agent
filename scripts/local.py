"""Provision a new local Hive data root from the release and start it outside the checkout."""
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

@contextmanager
def local_environment():
    """Keep local commands independent of inherited worker deployments."""
    names = ("AI_NEW_STORE_URL", "AI_NEW_STORE_TOKEN", "AI_NEW_STORE_TLS_SHA256",
             "AI_NEW_NODE_CONFIG", "AI_NEW_NODE_TOKEN", "AI_NEW_NODE_ID", "AI_NEW_NODE_NAME",
             "AI_NEW_NODE_ENDPOINT", "AI_NEW_PORT", "AI_NEW_WEB_RELAY", "AI_NEW_LLM_BASE_URL")
    saved = {key: os.environ.pop(key, None) for key in (*names, "AI_NEW_DATA")}
    try:
        yield
    finally:
        for key, value in saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


with local_environment():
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


@local_environment()
def install_skills(root, names):
    """Provision selected release methods without replacing a deployment's library."""
    if not (root / "agent_common/config/config.yaml").is_file():
        raise ValueError(f"Missing Hive configuration in {root}")
    source = ROOT / "ai_new/modules/agent/todos/data/label-tree.yaml"
    release = yaml.safe_load(source.read_bytes())
    from ai_new.modules.agent.todos.private import _label_tree
    from hive_policy import skill_sources

    def normalized(row):
        return dict(row, tree=_label_tree.ordered_tree(row.get("tree", [])))

    def locate(state, method):
        matches = [(i, row) for i, row in enumerate(state["methods"], 1) if row["path"] == method["path"]]
        if not matches:
            return None
        position, row = matches[0]
        if len(matches) != 1 or normalized(row) != method:
            raise ValueError(f"Existing method differs: {method['path']}")
        return position

    requested = []
    for name in dict.fromkeys(names):
        matches = [v for v in release["checklists"].values() if v["path"][-1] == name]
        if len(matches) != 1:
            raise ValueError(f"Expected one built-in Skill named {name}")
        row = normalized(matches[0])
        method = {k: row[k] for k in ("path", "overview", "focus", "step", "tree")}
        method["provenance"] = row.get("provenance", {})
        method.update({k: row[k] for k in ("source_sha256", "additional_sources") if k in row})
        originals = {entry["source_sha256"]: _codec.unpack_text(release["originals"][entry["source_sha256"]])
                     for entry in skill_sources(method) if entry.get("source_sha256")}
        requested.append((method, originals))
    os.environ["AI_NEW_DATA"] = str(root)
    from ai_new.modules.agent_common.boot.private._boot import Context, _build

    ctx = Context(ROOT)
    _build(ctx, start_phase=False)
    try:
        def library(section, **kwargs):
            response = ctx.demand_engine.run_callable("library-control", dict(section=section, **kwargs))
            if not response["ok"]:
                failure = response.get("failed") or response
                detail = failure.get("result") or failure
                raise RuntimeError(detail.get("error") or failure.get("error") or failure.get("code"))
            return response["result"]

        for method, originals in requested:
            state = library("methods")
            existing = locate(state, method)
            if not existing:
                payload = dict(method)
                if extra := method.get("additional_sources"):
                    payload["additional_sources"] = [dict(entry) for entry in extra]
                for entry in skill_sources(payload):
                    if digest := entry.get("source_sha256"):
                        entry["markdown"] = originals[digest]
                library("methods", change=dict(action="install", confirm=True,
                                               revision=state["revision"], method=payload))
                state = library("methods")
            position = existing or locate(state, method)
            if not position:
                raise RuntimeError(f"Method could not be verified: {method['path']}")
            for digest, markdown in originals.items():
                original = library("methods", change=dict(action="source", confirm=True,
                                   revision=state["revision"], position=position, source_sha256=digest))["result"]
                if original != dict(sha256=digest, markdown=markdown):
                    raise RuntimeError(f"Original could not be verified: {method['path']}")
            result = library("indexes", change=dict(action="sync", name="checklists", confirm=True,
                             revision=library("indexes")["revision"], query=method["overview"]))["result"]
            print(method["path"], "existing" if existing else "installed", "indexed", result["indexed"],
                  "reused", result["reused"], "first match", result["ranking"][0]["label"])
    finally:
        ctx.http.server_close()


def refresh_seed(collection):
    """Build release data through the console's Library operation, without live user data."""
    if os.environ.get("AI_NEW_DATA"):
        raise ValueError("Run the release build outside a live data root.")
    with local_environment():
        return _refresh_seed(collection)


def _refresh_seed(collection):
    from ai_new.modules.agent_common.boot.private._boot import Context, _build
    from ai_new.modules.agent_common.boot.private import _release
    from ai_new.modules.agent_common.tools.private import _commands

    with tempfile.TemporaryDirectory() as work:
        root = Path(work) / "release"
        provision(root)
        # Library sync adds missing vectors. Start without the staged copy of the
        # previous release so renamed and retired documents leave no stale rows.
        seed, = (path for path in _release.SEEDS if path.startswith(f"agent/logs/vectors/{collection}/"))
        (root / seed).unlink()
        common = root / "agent_common"
        build = yaml.safe_load((common / "demand_engine/demands/ticket-models.yaml").read_bytes())
        config = common / "config/config.yaml"
        write_yaml(config, {**yaml.safe_load(config.read_bytes()), **build["installation"]["index_build"]})
        os.environ["AI_NEW_DATA"] = str(root)
        try:
            ctx = Context(ROOT)
            _build(ctx, start_phase=False)
            try:
                def library(section, **kwargs):
                    result = ctx.demand_engine.run_callable("library-control", dict(section=section, **kwargs))
                    if not result["ok"]:
                        raise RuntimeError(result)
                    return result["result"]

                if collection == "tools":
                    # Index the optional public contract in this offline registry only.
                    # No handler, executable binding or renderer files are installed.
                    image = build["installation"]["image"]
                    runner = next(tool for tool in ctx.tools.list_tools() if tool["name"] == "exec")
                    ctx.tools.register(image["name"], image["description"], _commands.parameters(runner), fn=None)
                    library("tools", change=dict(action="labels", name=image["name"], paths=image["paths"],
                                                 confirm=True, revision=library("tools")["revision"]))
                change = dict(action="sync", confirm=True, revision=library("indexes")["revision"],
                              name=collection, query=collection)
                stats = library("indexes", change=change)["result"]
            finally:
                ctx.http.server_close()
        finally:
            del os.environ["AI_NEW_DATA"]
        source, = (root / "agent/logs/vectors" / collection).glob("*.sqlite3")
        relative = f"agent/logs/vectors/{collection}/{source.name}"
        _release.update_seed(ROOT, relative, source.read_bytes())
        print(collection, "indexed", stats["indexed"], "reused", stats["reused"])


def bind_renderer(stage, destination, images, spec):
    from hive_policy import tool_parameters
    from ai_new.modules.agent_common.tools.private import _commands
    from ai_new.modules.agent.todos.private import _tool_labels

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
    runner = yaml.safe_load((stage / "agent_common/tools/builtins.yaml").read_bytes())["exec"]
    runner["params"] = tool_parameters(runner["params"])
    tool = _commands.public_tool(spec["name"], command, runner)
    signature = _codec.digest(_codec.json_encode(_tool_labels.signature_data(tool))["text"])["hex"]
    command["route"] = dict(signature=signature, paths=spec["paths"], labels=[], path=[])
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
    from ai_new.modules.agent_common.boot.private._release import checked_path, sync_root

    destination = checked_path(destination).resolve()
    if destination.is_relative_to(ROOT):
        raise ValueError("Keep private Hive data outside the checkout.")
    if destination.exists():
        raise FileExistsError(f"Refusing to replace existing data at {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as work:
        stage = Path(tempfile.mkdtemp(dir=work))
        sync_root(stage, ROOT)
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
            try:
                process.wait(timeout=policy.renderer.shutdown_seconds)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=policy.renderer.shutdown_seconds)


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--data", type=Path, default=Path.home() / ".hive-local")
    args.add_argument("--images", type=Path, help="Local renderer and weights directory, only on first setup")
    args.add_argument("--checkpoint-runtime", type=Path, help="Verified Windows BusyBox executable for first setup")
    args.add_argument("--init-only", action="store_true")
    args.add_argument("--sync-mcp", action="store_true", help="Refresh configured MCP contracts in an existing data root")
    args.add_argument("--install-skill", action="append", help="Install a named built-in Skill in an existing data root")
    args.add_argument("--refresh-seed", choices=("tools", "checklists"), help="Refresh one listed release index and digest")
    options = args.parse_args()
    if options.refresh_seed:
        return refresh_seed(options.refresh_seed)
    with local_environment():
        return _local(options)


def _local(options):
    from ai_new.modules.agent_common.boot.private._release import checked_path
    root = checked_path(options.data).resolve()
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
