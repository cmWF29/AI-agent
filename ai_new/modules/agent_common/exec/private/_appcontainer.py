"""Launch one Windows fork command in a capability-free AppContainer inside the runner's job."""
import ctypes as c
from ctypes import wintypes as w
import errno
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
import shutil
from contextlib import contextmanager
from string import Template

if __name__ != "__main__":
    from hive_policy import module_text


class Security(c.Structure):
    _fields_ = [("sid", c.c_void_p), ("caps", c.c_void_p), ("count", w.DWORD), ("reserved", w.DWORD)]


class Startup(c.Structure):
    _fields_ = ([("cb", w.DWORD)] + [(k, w.LPWSTR) for k in ("reserved", "desktop", "title")]
                + [(k, w.DWORD) for k in ("x", "y", "cx", "cy", "xc", "yc", "fill", "flags")]
                + [("show", w.WORD), ("size", w.WORD), ("data", c.c_void_p)]
                + [(k, w.HANDLE) for k in ("stdin", "stdout", "stderr", "attributes")])


class Process(c.Structure):
    _fields_ = [("process", w.HANDLE), ("thread", w.HANDLE), ("pid", w.DWORD), ("tid", w.DWORD)]


def check(result):
    if not result:
        raise c.WinError(c.get_last_error())


def grant(path, sid, rights):
    string = w.LPWSTR()
    check(c.WinDLL("advapi32", use_last_error=True).ConvertSidToStringSidW(sid, c.byref(string)))
    acl = Path(os.environ["SystemRoot"]) / "System32/icacls.exe"
    try:
        subprocess.run([str(acl), str(path), "/grant:r", "*" + string.value + ":(OI)(CI)" + rights],
                       check=True, stdout=subprocess.DEVNULL)
    finally:
        c.WinDLL("kernel32").LocalFree(string)


def _publish_directory(staged, destination):
    try:
        staged.rename(destination)
    except OSError as exc:
        if exc.errno not in (errno.EEXIST, errno.ENOTEMPTY):
            raise
        # Another fork can finish its complete directory first.
        if not destination.is_dir() or destination.is_symlink() or destination.is_junction():
            raise ValueError(module_text("agent_common/exec", "staging_failed")) from None


def runtime(root, executable, sid):
    """Keep local Python libraries readable without granting access to the host installation."""
    source = Path(executable)
    if source.stem.lower() not in ("python", "python3") or not (source.parent / "Lib").is_dir():
        return source
    directory = root.parent / ("runtime-" + source.parent.name)
    if not directory.exists():
        import tempfile
        with tempfile.TemporaryDirectory(dir=root.parent) as tmp:
            target = Path(tmp) / "runtime"
            target.mkdir()
            for part in source.parent.iterdir():
                if part.is_symlink() or part.is_junction():
                    continue
                if part.name in ("Lib", "DLLs"):
                    shutil.copytree(part, target / part.name, ignore=ignore_links)
                elif part.suffix.lower() in (".exe", ".dll", ".zip"):
                    shutil.copyfile(part, target / part.name)
            _publish_directory(target, directory)
    grant(directory, sid, "RX")
    return directory / source.name


def ignore_links(directory, names):
    return [s for s in names if s == "__pycache__" or (Path(directory) / s).is_symlink()
            or (Path(directory) / s).is_junction()]


def checkpoint_program(root, name, settings):
    if not settings or os.path.dirname(name):
        return None
    commands = settings.get("commands") if isinstance(settings, dict) else None
    reserved = getattr(os.path, "isreserved", lambda s: Path(s).is_reserved())
    if not isinstance(commands, list) or not commands or any(
            not isinstance(cmd, str) or not re.fullmatch("[a-z0-9][a-z0-9_-]*", cmd)
            or reserved(cmd + ".exe") for cmd in commands):
        raise ValueError(module_text("agent_common/exec", "invalid_program"))
    key = name.lower().removesuffix(".exe")
    if key not in commands:
        return None
    filename = settings.get("path")
    source = Path(filename if isinstance(filename, str) else "")
    digest = settings.get("sha256")
    if not source.is_absolute() or not isinstance(digest, str) or not re.fullmatch("[0-9a-f]{64}", digest):
        raise ValueError(module_text("agent_common/exec", "invalid_checkpoint_runtime"))
    target = root.parent / "checkpoint-bin"
    if not target.exists():
        import tempfile
        with tempfile.TemporaryDirectory(dir=root.parent) as tmp:
            staged = Path(tmp) / "bin"
            staged.mkdir()
            payload = source.read_bytes()
            if hashlib.sha256(payload).hexdigest() != digest:
                raise ValueError(module_text("agent_common/exec", "hash_mismatch"))
            for cmd in set(commands):
                (staged / (cmd + ".exe")).write_bytes(payload)
            _publish_directory(staged, target)
    executable = target / (key + ".exe")
    if hashlib.sha256(executable.read_bytes()).hexdigest() != digest:
        raise ValueError(module_text("agent_common/exec", "staged_hash_mismatch"))
    return executable


@contextmanager
def private_command(root, argv, cwd):
    profile = c.WinDLL("userenv")
    sid = c.c_void_p()
    name = "Hive.Fork." + root.name
    code = profile.CreateAppContainerProfile(name, name, name, None, 0, c.byref(sid))
    if code:
        raise OSError(module_text("agent_common/exec", "profile_failure", code=format(code,'x')))
    try:
        grant(root, sid, "M")
        if Path(argv[0]).parent == root.parent / "checkpoint-bin":
            grant(root.parent / "checkpoint-bin", sid, "RX")
            program = argv[0]
        else:
            program = runtime(root, argv[0], sid)
        # The isolated launcher has no package path or YAML dependencies. It receives
        # the two launch diagnostics from this fork, never the outer environment.
        yield [sys.executable, "-I", "-S", "-B", str(Path(__file__).resolve()),
               module_text("agent_common/exec", "identity_failure", code="$code"),
               module_text("agent_common/exec", "start_failure", error="$error"),
               str(root), str(cwd), str(program), *argv[1:]]
    finally:
        c.WinDLL("advapi32").FreeSid(sid)
        profile.DeleteAppContainerProfile(name)


def launch(root, cwd, argv, identity_failure):
    import msvcrt
    kernel = c.WinDLL("kernel32", use_last_error=True)
    sid = c.c_void_p()
    code = c.WinDLL("userenv").DeriveAppContainerSidFromAppContainerName("Hive.Fork." + root.name, c.byref(sid))
    if code:
        raise OSError(Template(identity_failure).substitute(code=format(code, "x")))
    caps = Security(sid)
    size = c.c_size_t()
    kernel.InitializeProcThreadAttributeList(None, 1, 0, c.byref(size))
    buf = c.create_string_buffer(size.value)
    check(kernel.InitializeProcThreadAttributeList(buf, 1, 0, c.byref(size)))
    check(kernel.UpdateProcThreadAttribute(buf, 0, 0x20009, c.byref(caps), c.sizeof(caps), None, None))
    start = Startup(cb=c.sizeof(Startup), attributes=c.addressof(buf), flags=0x100)
    for i, key in enumerate(("stdin", "stdout", "stderr")):
        handle = msvcrt.get_osfhandle(i)
        os.set_handle_inheritable(handle, True)
        setattr(start, key, handle)
    proc = Process()
    env = {k: v for k, v in os.environ.items() if k.upper() in (
        "PATH", "SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT", "LOCALAPPDATA", "APPDATA")}
    if Path(argv[0]).parent == root.parent / "checkpoint-bin":
        env["PATH"] = str(root.parent / "checkpoint-bin") + os.pathsep + env.get("PATH", "")
    env.update(TEMP=str(root), TMP=str(root), USERPROFILE=str(root), HOME=str(root),
               PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
    block = c.create_unicode_buffer("".join(f"{k}={v}\0" for k, v in sorted(env.items(), key=lambda v: v[0].upper())))
    command = c.create_unicode_buffer(subprocess.list2cmdline(argv))
    check(kernel.CreateProcessW(argv[0], command, None, None, True, 0x08080400,
                                block, cwd, c.byref(start), c.byref(proc)))
    kernel.CloseHandle(w.HANDLE(proc.thread))
    handle = w.HANDLE(proc.process)
    kernel.WaitForSingleObject(handle, -1)
    result = w.DWORD()
    check(kernel.GetExitCodeProcess(handle, c.byref(result)))
    kernel.CloseHandle(handle)
    return result.value


if __name__ == "__main__":
    try:
        sys.exit(launch(Path(sys.argv[3]), sys.argv[4], sys.argv[5:], sys.argv[1]))
    except (OSError, subprocess.SubprocessError) as exc:
        sys.exit(Template(sys.argv[2]).substitute(error=exc))
