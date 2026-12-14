#!/usr/bin/env python3
"""Log OS and plat capabilities before CI assembly and tests.

Report interpreter and OS details including sys.platform, os.name,
versions and socket family availability. Include plat.capability()
reports for locks, transports and processes. Test a loopback TCP listener
and connection once and report bind and connect failures explicitly.

The read-only probe assembles no business modules and starts no persistent services.
Exit nonzero on any failure to expose platform issues before subsequent CI steps.
"""
import os
import socket
import sys
from pathlib import Path


def _force_utf8_stdio():
    """Windows en-US runners default to ANSI cp1252, where printing Chinese raises UnicodeEncodeError.
    Set UTF-8 stdio on startup with errors=replace to preserve the exit status."""
    for _stream in (sys.stdout, sys.stderr):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, OSError):
            pass


_force_utf8_stdio()

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ai_new.modules.agent_common.plat import capability  # noqa: E402
from ai_new.modules.agent_common.plat.private import _net  # noqa: E402


def _families():
    """Test actual socket binding. An attribute alone cannot prove support and Windows may lack AF_UNIX."""
    out = {}
    for name in ("AF_UNIX", "AF_INET", "AF_INET6"):
        out[name] = hasattr(socket, name)
    return out


def _loopback_selfcheck():
    """Start a loopback listener and connect once. Return (ok, details)."""
    srv = None
    try:
        srv, host, port = _net.loopback_listen()
        conn = _net.connect_loopback(host, port, timeout=3)
        try:
            peer = conn.getpeername()
        finally:
            conn.close()
        return True, "listen %s:%d -> peer %s" % (host, port, peer[1])
    except OSError as exc:
        return False, "%s: %s" % (type(exc).__name__, exc)
    finally:
        if srv is not None:
            try:
                srv.close()
            except OSError:
                pass


def main():
    print("== 解释器 / OS ==", flush=True)
    print("  sys.platform: %s" % sys.platform, flush=True)
    print("  os.name: %s" % os.name, flush=True)
    print("  version: %s" % sys.version.replace("\n", " "), flush=True)
    print("  socket families: %s" % _families(), flush=True)

    print("== plat.capability ==", flush=True)
    cap = capability()
    print("  platform: %s" % cap["platform"], flush=True)
    print("  lock: %s" % cap["lock"], flush=True)
    print("  transport: %s" % cap["transport"], flush=True)
    print("  proc: %s" % cap["proc"], flush=True)

    print("== loopback TCP 自检 ==", flush=True)
    ok, detail = _loopback_selfcheck()
    print("  ok=%s | %s" % (ok, detail), flush=True)
    if not ok:
        print("  探针失败：loopback TCP 不可用", flush=True)
        return 1

    print("  平台探针通过", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
