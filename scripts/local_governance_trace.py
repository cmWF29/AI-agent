"""Trace local orchestration up to the subprocess boundary, without running product tests."""
import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

import precheck

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
from layers import l0_static


def collect():
    with patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 0, "", "")) as spy:
        result = l0_static.run()
        l0 = [call.args[0] for call in spy.call_args_list]
    with patch.object(precheck, "_run", return_value=0) as spy, \
            patch.object(precheck, "_dirty_data_check", return_value=True), \
            contextlib.redirect_stdout(io.StringIO()):
        rc = precheck.main(["--fast"])
        local = [call.args[0] for call in spy.call_args_list]
    expected = {g["script"]: (["--worktree"] if g.get("range") else g.get("args", "").split())
                for g in precheck._load_static_gates() if not g.get("cov")}
    def matches(commands, want):
        return len(commands) == len(want) and all(
            cmd[0] == sys.executable and cmd[2:] == want.get(Path(cmd[1]).name)
            for cmd in commands) and {Path(c[1]).name for c in commands} == set(want)
    return {"l0": l0, "precheck": local, "ok": result.ok and rc == 0 and matches(l0, expected)
            and matches(local, dict(expected, **{"gate_skips.py": []}))}


if __name__ == "__main__":
    trace = collect()
    print(json.dumps(trace, ensure_ascii=False))
    sys.exit(0 if trace["ok"] else 1)
