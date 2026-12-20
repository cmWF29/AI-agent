"""Start Hive with python agent_start.py.

The entry point delegates assembly to the composition root and returns its exit code.
See ai_new/modules/agent_common/boot/private/_boot.py for ordering and startup.

"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

MIN_PYTHON = (3, 13)
_VERSION_HINT = "Python %d.%d or later is required. Upgrade from %s and retry."


def _require_python(version_info=None, minimum=MIN_PYTHON):
    """Reject unsupported interpreters at startup.

    Tests may supply version_info. Production reads sys.version_info.
    """
    info = sys.version_info if version_info is None else version_info
    if tuple(info)[:2] < minimum:
        sys.stderr.write(_VERSION_HINT % (minimum[0], minimum[1],
                                          "%d.%d" % tuple(info)[:2]) + "\n")
        return False
    return True


def main():
    if not _require_python():
        return 2
    from ai_new.modules.agent_common.boot import main as boot_main
    return boot_main(sys.argv[1:])


if __name__ == "__main__":
    raise SystemExit(main())
