"""Install the supported shutdown handlers for the current platform."""
from __future__ import annotations

import os

PLATFORM = "nt" if os.name == "nt" else "posix"


def install_stop_handler(handler):
    """注册优雅关停处理器；返回 ``{ok, installed, unsupported}``。

    处理器签名固定为 ``handler(signum, frame)``。装不上的信号进 unsupported，
    不抛异常掀翻装配。
    """
    import signal
    installed, unsupported = [], []
    if PLATFORM == "nt":
        # Windows 只对 SIGINT 跑 Python 处理器；SIGTERM 走 TerminateProcess。
        try:
            signal.signal(signal.SIGINT, handler)
            installed.append("SIGINT")
        except (OSError, ValueError):
            unsupported.append("SIGINT")
        unsupported.append("SIGTERM")
    else:
        for name, signum in (("SIGINT", signal.SIGINT),
                              ("SIGTERM", signal.SIGTERM)):
            try:
                signal.signal(signum, handler)
                installed.append(name)
            except (OSError, ValueError):
                unsupported.append(name)
    return {"ok": bool(installed), "installed": installed,
            "unsupported": unsupported}
