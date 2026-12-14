"""Start Hive with python agent_start.py.

The entry point delegates assembly to the composition root and returns its exit code.
See ai_new/modules/agent_common/boot/private/_boot.py for ordering and startup.

Set AI_NEW_STUB=1 to start a local test server and override llm.base_url
in this process for demos and self-tests without contacting the upstream model.
The stub belongs to agent_test. Production modules do not implement stub policy.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

# O11 requires an explicit startup failure below the supported Python floor.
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


def _maybe_start_stub():
    """Start and retain the local server when stub mode is enabled.

    Otherwise return None. Keep demo policy at the process boundary.
    """
    if os.environ.get("AI_NEW_STUB") != "1":
        return None
    from ai_new.modules.agent_test.private import stub_llm

    policy = stub_llm.StubPolicy(tool_rate=1.0, spawn_rate=1.0, delay_base=0.01,
                                 role_rounds=1, filler_words=120)
    server, _thread, url = stub_llm.start_stub(policy)
    os.environ["AI_NEW_LLM_BASE_URL"] = url
    return server


def main():
    if not _require_python():
        return 2
    stub = _maybe_start_stub()
    from ai_new.modules.agent_common.boot import main as boot_main
    return boot_main(sys.argv[1:])


if __name__ == "__main__":
    raise SystemExit(main())
