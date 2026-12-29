"""Launch processes, supply input, collect output and stop on timeout or interruption.

Coroutines pump stdout and stderr while waiting for the child to exit.
"""
from __future__ import annotations

from hive_policy import module_text, policy

import asyncio
import math
import os
import re
import signal
import posixpath
import shutil
import sys
import time
from pathlib import Path

from ai_new.modules.agent_common import plat

# Limit retained characters separately for stdout and stderr. Report truncation.
DEFAULT_OUT_CHARS = policy.command.output_chars


async def _read_text(stream, chunk=policy.command.read_bytes):
    """Read output in chunks and split lines without relying on the stream line limit."""
    pending = b""
    while True:
        raw = await stream.read(chunk)
        if not raw:
            if pending:
                yield _norm_text(pending)
            return
        data = pending + raw
        start = 0
        while True:
            idx = data.find(b"\n", start)
            if idx < 0:
                break
            yield _norm_text(data[start:idx + 1])
            start = idx + 1
        pending = data[start:]
        if len(pending) >= chunk:
            deliver, pending = _holdback(pending)
            if deliver:
                yield _norm_text(deliver)


def _holdback(buf):
    """Carry incomplete UTF-8 sequences and a trailing CR into the next chunk."""
    for back, byte in enumerate(reversed(buf[-3:]), start=1):
        if byte < 0x80:
            break
        if byte >= 0xC0:
            need = 2 if byte < 0xE0 else 3 if byte < 0xF0 else 4
            if back < need:
                return buf[:-back], buf[-back:]  # Incomplete sequence.
            break
    cut = len(buf)
    if cut > 0 and buf[cut - 1:cut] == b"\r":
        cut -= 1  # The next chunk may begin with LF.
    return buf[:cut], buf[cut:]


def _norm_text(raw):
    """Prefer UTF-8, then try the Windows console encoding for native output."""
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        text = raw.decode("oem" if os.name == "nt" else "utf-8", "replace")
    return text.replace("\r\n", "\n")


def _virtual_path(raw, label):
    """Validate and normalize an absolute path inside the bwrap namespace."""
    value = str(raw or "")
    if "\x00" in value:
        return "", module_text("agent_common/exec", "path_null", label=label)
    if not value.startswith("/"):
        return "", module_text("agent_common/exec", "path_relative", label=label)
    parts = [p for p in value.split("/") if p not in ("", ".")]
    if any(p == ".." for p in parts):
        return "", module_text("agent_common/exec", "path_escape", label=label)
    norm = posixpath.normpath(value)
    if norm == "/" or not norm.startswith("/"):
        return "", module_text("agent_common/exec", "path_normalization", label=label)
    return norm, None


def _resolver_mount(private, resolver=Path("/etc/resolv.conf")):
    if private or not resolver.is_symlink():
        return []
    try:
        target = resolver.resolve(strict=True)
        if target.is_relative_to("/run") and target.is_file():
            return ["--ro-bind", str(target), str(target)]
    except (OSError, RuntimeError):
        pass
    return []


def _bwrap_command(payload, cwd):
    """Wrap the invocation in a bwrap mount namespace using the explicit sandbox settings."""
    sandbox = payload.get("sandbox") or {}
    if sandbox.get("engine") != "bwrap":
        return [], None
    bwrap = shutil.which("bwrap")
    if not bwrap:
        return [], module_text("agent_common/exec", "bwrap_missing")
    root = str(sandbox.get("root") or "")
    mount_raw = str(sandbox.get("mount") or "")
    inner_raw = str(sandbox.get("cwd") or "")
    if not root or not mount_raw or not inner_raw:
        return [], module_text("agent_common/exec", "missing_paths")
    if not os.path.isabs(root) or root == "/":
        return [], module_text("agent_common/exec", "unsafe_root")
    mount, err = _virtual_path(mount_raw, "mount")
    if err:
        return [], module_text("agent_common/exec", "sandbox_error", detail=err)
    inner, err = _virtual_path(inner_raw, "cwd")
    if err:
        return [], module_text("agent_common/exec", "sandbox_error", detail=err)
    if inner != mount and not inner.startswith(mount.rstrip("/") + "/"):
        return [], module_text("agent_common/exec", "cwd_scope")
    try:
        Path(root).mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        return [], module_text("agent_common/exec", "mkdir_error", error=exc)
    binds = sandbox.get("binds") or [{"src": root, "dst": mount}]
    prepared = []
    root_real = Path(root).resolve(strict=False)
    for bind in binds:
        src = str(bind.get("src") or "")
        dst_raw = str(bind.get("dst") or "")
        if not src or not dst_raw or not os.path.isabs(src):
            return [], module_text("agent_common/exec", "incomplete_bind")
        dst, err = _virtual_path(dst_raw, module_text("agent_common/exec", "bind_destination"))
        if err:
            return [], module_text("agent_common/exec", "sandbox_error", detail=err)
        if dst != mount and not dst.startswith(mount.rstrip("/") + "/"):
            return [], module_text("agent_common/exec", "bind_scope")
        try:
            src_real = Path(src).resolve(strict=False)
        except OSError as exc:
            return [], module_text("agent_common/exec", "bind_unavailable", error=exc)
        try:
            src_real.relative_to(root_real)
        except ValueError:
            return [], module_text("agent_common/exec", "bind_root")
        try:
            Path(src).mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            return [], module_text("agent_common/exec", "bind_unavailable", error=exc)
        prepared.append((str(src_real), dst))
    args = [bwrap, "--unshare-all", "--die-with-parent", "--new-session"]
    if not sandbox.get("private"):
        args.append("--share-net")
    parents = {mount}
    for _, dst in prepared:
        parts = dst.strip("/").split("/")
        for i in range(1, len(parts)):
            parents.add("/" + "/".join(parts[:i]))
    for parent in sorted(parents, key=len):
        args += ["--dir", parent]
    for src, dst in prepared:
        args += ["--bind", src, dst]
    args += ["--chdir", inner, "--tmpfs", "/tmp", "--dev", "/dev"]
    for path in ("/usr", "/bin", "/sbin", "/lib", "/lib64", "/etc"):
        if Path(path).exists():
            args += ["--ro-bind", path, path]
    args += _resolver_mount(sandbox.get("private"))
    args += ["--", "/usr/bin/env", "-i",
             "PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
             "HOME=" + mount, "TMPDIR=/tmp"]
    for key in ("LANG", "LC_ALL", "TZ"):
        value = os.environ.get(key)
        if value:
            args += ["%s=%s" % (key, value)]
    return args, None


_PRIVATE_ENV = re.compile(
    r"^AI_NEW_|(?:^|_)(?:TOKEN|KEY|APIKEY|SECRET|PASSWORD|PGPASSWORD|PASSWD|CREDENTIALS?|AUTH|COOKIES?|"
    r"CONNECTION_STRING|DATABASE_URL|DB_URL|DSN)(?:_|$)", re.IGNORECASE)


def _child_environment():
    return {k: v for k, v in os.environ.items() if not _PRIVATE_ENV.search(k)}


def _valid_limits(payload):
    timeout = payload.get("timeout")
    cap = payload.get("max_out_chars")
    if cap is not None and (type(cap) is not int or cap < 0):
        return False
    try:
        return timeout is None or (type(timeout) in (float, int) and timeout >= 0 and math.isfinite(timeout))
    except OverflowError:
        return False


async def run(ctx, payload):
    sandbox = (payload or {}).get("sandbox") or {}
    if not _valid_limits(payload or {}):
        result = dict(ok=False, code="bad_request", error=module_text("agent_common/exec", "invalid_limits"))
    elif sandbox.get("engine") == "checkpoint":
        try:
            result = await _checkpoint(ctx, payload, sandbox)
        except (OSError, ValueError, RuntimeError) as exc:
            result = dict(ok=False, code="private_execution_failed", error=str(exc))
    else:
        result = await _run_process(ctx, payload)
    if not result.get("ok") and (payload or {}).get("argv"):
        result["executable"] = payload["argv"][0]
    return result


def _not_found(cwd):
    return dict(ok=False, code="command_not_found", cwd=str(cwd),
                error=module_text("agent_common/exec", "command_not_found"))


async def _checkpoint(ctx, payload, sandbox):
    root = Path(sandbox["root"])
    cwd = Path(payload["cwd"])
    if root.resolve(strict=True) != root or cwd.resolve(strict=True) != cwd or not cwd.is_relative_to(root):
        raise ValueError(module_text("agent_common/exec", "fork_cwd"))
    if os.name != "nt":
        inner = (Path("/workspace") / cwd.relative_to(root)).as_posix()
        isolation = dict(engine="bwrap", root=str(root), mount="/workspace", cwd=inner, private=True)
        return await _run_process(ctx, dict(payload, sandbox=isolation))
    from . import _appcontainer
    argv = list(payload.get("argv") or [])
    if not argv or not argv[0]:
        raise ValueError(module_text("agent_common/exec", "missing_executable"))
    name = argv[0]
    runtime = ctx.api.call("config.get", {"key": "exec.windows_checkpoint_runtime"}, caller=None)["value"]
    selected = await asyncio.to_thread(_appcontainer.checkpoint_program, root, name, runtime)
    program = str(selected) if selected else (
        str((cwd / name).resolve()) if os.path.dirname(name) else shutil.which(name))
    if name.lower() in ("python3", "python3.exe") and (not program or "windowsapps" in program.lower()):
        program = shutil.which("python") or sys.executable
    if not program or not Path(program).is_file():
        return _not_found(cwd)
    if os.path.dirname(name) and not Path(program).is_relative_to(root):
        installed = {sys.executable, shutil.which(Path(program).name)}
        if Path(program) not in {Path(p) for p in installed if p}:
            raise ValueError(module_text("agent_common/exec", "fork_program"))
    manager = _appcontainer.private_command(root, [program, *argv[1:]], cwd)
    try:
        command = await asyncio.to_thread(manager.__enter__)
    except _appcontainer.subprocess.SubprocessError as exc:
        raise RuntimeError(module_text("agent_common/exec", "prepare_failed")) from exc
    try:
        result = await _run_process(ctx, dict(payload, argv=command, cwd=str(root.parent),
                                              sandbox=dict(engine="winjob")))
        result["cwd"] = str(cwd)
        if "process_scope" in result:
            result["process_scope"] = "appcontainer_job"
        # The outer process is the private launcher. Its host alias is not the chosen program.
        result.pop("hint", None)
        if result.get("code") in ("command_not_found", "spawn_failed"):
            result["error"] = module_text("agent_common/exec", "prepare_failed")
        if result.get("code") == 0xC0000135:
            result["error"] = (module_text("agent_common/exec", "loader_missing"))
        elif result.get("code") == 0xC0000142:
            result["error"] = (module_text("agent_common/exec", "loader_init"))
        if "path_lookup" in result:
            result["path_lookup"] = program
        return result
    finally:
        await asyncio.to_thread(manager.__exit__, None, None, None)


async def _finish(proc, tasks):
    """Reap the process without depending on EOF from every inherited pipe."""
    _, pending = await asyncio.wait(tasks, timeout=policy.command.cleanup_seconds)
    if pending:
        for task in pending:
            task.cancel()
        # Process has no public close method for stdout and stderr transports.
        transport = getattr(proc, "_transport", None)
        if transport is not None:
            transport.close()
    await asyncio.gather(*tasks, return_exceptions=True)


async def _run_process(ctx, payload):
    payload = payload or {}
    argv = [str(a) for a in (payload.get("argv") or [])]
    if not argv or not argv[0]:
        return {"ok": False, "code": "no_argv", "error": module_text("agent_common/exec", "missing_executable")}
    sandbox = payload.get("sandbox") or {}
    if sandbox.get("engine") == "bwrap" and os.name == "nt":
        return {"ok": False, "code": "sandbox_unavailable",
                "error": module_text("agent_common/exec", "windows_isolation")}
    cwd = str(payload.get("cwd") or "")
    visible = (sandbox.get("cwd") or "") if sandbox.get("engine") == "bwrap" else os.path.abspath(cwd or ".")
    if cwd and not payload.get("ensure_cwd") and not os.path.isdir(cwd):
        return dict(ok=False, code="cwd_unavailable", cwd=visible,
                    error=module_text("agent_common/exec", "cwd_unavailable"))
    candidate = None
    if sandbox.get("engine") != "bwrap":
        if cwd and os.path.dirname(argv[0]) and not os.path.isabs(argv[0]):
            argv[0] = os.path.join(os.path.abspath(cwd), argv[0])
        candidate = shutil.which(argv[0])
        if candidate is None:
            return _not_found(visible)
        if os.name == "nt":
            candidate = os.path.abspath(candidate)
            argv[0] = candidate

    limit = float(payload.get("timeout") or policy.command.timeout_seconds)
    cancel = payload.get("cancel") or {}
    runtime = getattr(ctx, "runtime", None)
    if cancel and runtime is not None and runtime.cancelled(cancel.get("key") or cancel.get("id"), cancel.get("since")):
        return dict(ok=False, code="cancelled", error=module_text("agent_common/exec", "cancelled_before_launch"))
    stdin_text = str(payload.get("stdin") or "")
    if cwd and payload.get("ensure_cwd"):
        # The caller validates workspace boundaries before directory creation.
        try:
            Path(cwd).mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            return dict(ok=False, code="cwd_unavailable", cwd=visible,
                        error=module_text("agent_common/exec", "cwd_setup", reason=exc.strerror or type(exc).__name__))

    prefix, sandbox_error = _bwrap_command(payload, cwd)
    if sandbox_error:
        return {"ok": False, "code": "sandbox_unavailable", "error": sandbox_error}
    command = prefix + argv

    job = None
    limits = {}
    scope = "bwrap" if prefix else "process_group"
    explicit_job = sandbox.get("engine") == "winjob"
    if os.name == "nt" or explicit_job:
        available = plat.job_ready()
        if not available and explicit_job:
            return {"ok": False, "code": "sandbox_unavailable",
                    "error": module_text("agent_common/exec", "probe_failed")}
        scope = "windows_job" if available else "host_process"
    if scope == "windows_job":
        limits = (sandbox.get("limits") or {}) if explicit_job else {}
        try:
            job = plat.Job(
                memory_mb=limits.get("memory_mb"),
                active_processes=limits.get("active_processes"))
        except plat.JobError as exc:
            return {"ok": False, "code": "sandbox_unavailable", "error": str(exc)}

    options = job.launch_options() if job is not None else {"start_new_session": os.name != "nt"}
    try:
        proc = await asyncio.create_subprocess_exec(
            *command,
            env=_child_environment(),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=(cwd or None),
            **options,
        )
    except BaseException as exc:
        if job is not None:
            job.close()
        if not isinstance(exc, (OSError, ValueError)):
            raise
        return {"ok": False, "code": "spawn_failed", "error": str(exc)}

    if job is not None:
        try:
            started = job.start(proc.pid)
        except Exception:
            started = False
        if not started:
            try:
                if proc.returncode is None:
                    proc.kill()
            except ProcessLookupError:
                pass
            finally:
                job.close()
            await _finish(proc, {asyncio.create_task(proc.wait())})
            return {"ok": False, "code": "sandbox_assign_failed",
                    "error": module_text("agent_common/exec", "launch_failed")}

    async def feed():
        try:
            if stdin_text:
                proc.stdin.write(stdin_text.encode("utf-8", "replace"))
                await proc.stdin.drain()
        except (BrokenPipeError, ConnectionResetError):
            pass
        except OSError as exc:
            io_errors.append(module_text("agent_common/exec", "stdin_error", error=exc))
        finally:
            proc.stdin.close()

    # Keep draining the pipe after the retention limit. Nonpositive limits mean unlimited.
    cap_raw = payload.get("max_out_chars")
    cap = int(DEFAULT_OUT_CHARS if cap_raw is None else cap_raw)
    buf = {"out": [], "err": []}
    kept = {"out": 0, "err": 0}
    dropped = {"out": 0, "err": 0}

    def keep(key, line):
        """Retain one line up to the limit. Return whether the full line fit."""
        if cap <= 0:
            room = len(line)
        elif kept[key] < cap:
            room = cap - kept[key]
        else:
            dropped[key] += len(line)
            return False
        buf[key].append(line[:room])
        kept[key] += min(len(line), room)
        dropped[key] += max(0, len(line) - room)
        return len(line) <= room

    io_errors = []

    async def pump(stream, key):
        try:
            async for line in _read_text(stream):
                keep(key, line)
        except Exception as exc:
            io_errors.append(f"std{key}: {exc}")

    start = time.monotonic()
    streams = asyncio.gather(feed(), pump(proc.stdout, "out"), pump(proc.stderr, "err"))
    killed = None
    pending = {streams, asyncio.create_task(proc.wait())}
    try:
        while pending:
            remaining = limit - (time.monotonic() - start)
            if remaining <= 0:
                killed = "timeout"
                break
            if cancel and runtime is not None and runtime.cancelled(cancel.get("key") or cancel.get("id"), cancel.get("since")):
                killed = "cancelled"
                break
            done, pending = await asyncio.wait(pending, timeout=min(remaining, policy.command.poll_seconds),
                                               return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                task.result()
    finally:
        if job is not None:
            job.close()
        if pending:
            try:
                if os.name == "posix":
                    os.killpg(proc.pid, signal.SIGKILL)
                elif proc.returncode is None:
                    proc.kill()
            except ProcessLookupError:
                pass
            finally:
                await _finish(proc, pending)

    out = "".join(buf["out"])
    err = "".join(buf["err"])
    code = proc.returncode if proc.returncode is not None else "cleanup_pending"
    ok = (code == 0 and killed is None and not io_errors)
    result = {"ok": ok, "code": code, "out": out, "err": err,
              "seconds": round(time.monotonic() - start, 2)}
    result["cwd"] = visible
    result["process_scope"] = scope
    if dropped["out"] or dropped["err"]:
        # Expose incomplete output so callers can narrow their query.
        result["truncated"] = True
        result["dropped_chars"] = {"out": dropped["out"], "err": dropped["err"]}
    if killed:
        result["killed"] = killed
    if not ok:
        if limits:
            result["job_limits"] = limits
        if candidate is not None:
            result["path_lookup"] = candidate
        cap = int(ctx.api.call("config.get", {"key": "exec.error_chars"},
                               caller=None).get("value") or policy.defaults.exec.error_chars)
        reason = (err or out or module_text("agent_common/exec", "exit", code=code)).strip()
        if io_errors:
            reason = "\n".join(io_errors)
        if killed:
            reason = (module_text("agent_common/exec", "timeout", seconds=format(limit, "g"))
                      if killed == "timeout" else module_text("agent_common/exec", "cancelled"))
            if io_errors:
                reason += "\n" + "\n".join(io_errors)
        result["error"] = reason[-cap:] if cap > 0 else reason
        if code == 9009 and os.name == "nt":
            result["hint"] = (module_text("agent_common/exec", "alias", candidate=repr(candidate)))
            if Path(candidate or "").stem.lower() in {"python", "python3"}:
                result["hint"] += module_text("agent_common/exec", "interpreter", interpreter=sys.executable)
    return result
