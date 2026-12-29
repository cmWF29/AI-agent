"""Expose the signed-in Windows console to a loopback-only VPS TLS proxy."""
import argparse
from contextlib import closing, contextmanager
from http.client import HTTPConnection, HTTPException
import logging
import os
from pathlib import Path
import subprocess
import sys
import time

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@contextmanager
def single_instance(name):
    import ctypes
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateMutexW.argtypes = (wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR)
    kernel.CreateMutexW.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    ctypes.set_last_error(0)
    handle = kernel.CreateMutexW(None, False, name)
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        if ctypes.get_last_error():
            raise RuntimeError("Hive already manages a web relay on this PC.")
        yield
    finally:
        kernel.CloseHandle(handle)


def local_port():
    from ai_new.modules.agent_common.config.private import _loader, _settings

    cfg = _settings.startup(None, strict=True).cfg
    return _loader.web_relay_port(cfg)


def check_login(port, timeout):
    """Require both the page gate and the console session gate without signing in."""
    with closing(HTTPConnection("127.0.0.1", port, timeout=timeout)) as client:
        client.request("GET", "/manage.html")
        with client.getresponse() as page:
            page.read()
            if page.status != 302 or page.getheader("Location") != "/login.html":
                raise ValueError("Refusing to forward a console without the login redirect.")
        client.request("POST", "/api/rpc/demand_engine/run", b'{"id":"auth-status","input":{}}',
                       {"Content-Type": "application/json", "Connection": "close"})
        with client.getresponse() as reply:
            reply.read()
            if reply.status != 401:
                raise ValueError("Refusing to forward a console without session enforcement.")


def tcp_port(port):
    if not 1 <= port <= 65535:
        raise ValueError("Use a valid TCP port.")
    return str(port)


def command(args, port, settings):
    if not args.destination or args.destination.startswith("-") or any(c.isspace() for c in args.destination):
        raise ValueError("Use an SSH destination of the form user@host.")
    ssh = Path(os.environ["SystemRoot"]) / "System32/OpenSSH/ssh.exe"
    relay = settings.pc.relay
    remote_port = tcp_port(settings.web_relay.forwarded)
    result = [str(ssh), "-NT", "-F", "none", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes",
              "-o", "UpdateHostKeys=no", "-o", "ExitOnForwardFailure=yes", "-o", f"ConnectTimeout={relay.ssh_timeout}",
              "-o", f"ServerAliveInterval={relay.alive_interval}", "-o", f"ServerAliveCountMax={relay.alive_count}"]
    if args.identity:
        result.extend(["-o", "IdentitiesOnly=yes", "-i", str(args.identity.resolve(strict=True))])
    if args.ssh_port is not None:
        result.extend(["-p", tcp_port(args.ssh_port)])
    return result + ["-R", f"127.0.0.1:{remote_port}:127.0.0.1:{port}", args.destination]


def connect(argv, port, settings):
    """Assign the suspended client to a kill-on-close Windows job before it can forward."""
    from ai_new.modules.agent_common import plat

    timeout = settings.pc.relay.connect_timeout
    check_login(port, timeout)
    with plat.Job() as job:
        flags = job.launch_options()["creationflags"] | subprocess.CREATE_NO_WINDOW
        with subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                              stderr=None if sys.stderr else subprocess.DEVNULL, creationflags=flags) as link:
            try:
                if not job.start(link.pid):
                    raise RuntimeError("Unable to supervise the SSH process.")
                while True:
                    try:
                        return link.wait(timeout=settings.web_relay.probe_seconds)
                    except subprocess.TimeoutExpired:
                        check_login(port, timeout)
            finally:
                if link.poll() is None:
                    link.terminate()


def reconnect(argv, port, settings):
    relay = settings.pc.relay
    delay = relay.retry_initial
    while True:
        opened = time.monotonic()
        try:
            status = connect(argv, port, settings)
            logging.warning("Web link closed with status %s.", status)
        except (HTTPException, OSError) as exc:
            logging.warning("Web link unavailable (%s).", type(exc).__name__)
        if time.monotonic() - opened >= relay.retry_reset:
            delay = relay.retry_initial
        time.sleep(delay)
        delay = min(delay * 2, relay.retry_max)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("destination", metavar="user@host")
    parser.add_argument("--local-data", required=True, type=Path)
    parser.add_argument("--config", type=Path)
    parser.add_argument("-i", "--identity", type=Path)
    parser.add_argument("--ssh-port", type=int)
    args = parser.parse_args()
    if sys.platform != "win32":
        parser.error("Use the Windows host running Hive.")
    # Resolve the deployment before importing the process-wide policy snapshot.
    os.environ["AI_NEW_DATA"] = str(args.local_data.resolve(strict=True))
    for key in ("AI_NEW_STORE_URL", "AI_NEW_STORE_TOKEN", "AI_NEW_STORE_TLS_SHA256",
                "AI_NEW_NODE_CONFIG", "AI_NEW_PORT"):
        os.environ.pop(key, None)
    if args.config:
        os.environ["AI_NEW_NODE_CONFIG"] = str(args.config.resolve(strict=True))
    with single_instance(r"Global\HiveWebRelay"):
        from hive_policy import policy
        port = local_port()
        reconnect(command(args, port, policy), port, policy)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
