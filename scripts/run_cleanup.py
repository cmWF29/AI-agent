"""跑测前的清场：把上一轮残留的分片/服务进程杀掉，写成脚本，不再在命令行里临时 kill。

只认自己的标记（test_demand_ / run_demand_cases.py / agent_start.py），
不动编辑器、豆包客户端等其它 python 进程。
"""
from __future__ import annotations

import os
import signal
import subprocess
import sys

MARKERS = ("test_demand_", "run_demand_cases.py", "agent_start.py")


def _own():
    return {os.getpid(), os.getppid()}


def stale_pids(patterns=MARKERS, exclude=()):
    """返回还活着的、命令行命中标记的 pid（排除自己和父进程）。"""
    excl = set(exclude) | _own()
    found = []
    if os.name == "nt":
        ps = (
            "Get-CimInstance Win32_Process "
            "| Where-Object { $_.Name -like 'python*' -or $_.Name -like 'agent_start*' } "
            "| ForEach-Object { \"$($_.ProcessId)`t$($_.CommandLine)\" }"
        )
        out = subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                             capture_output=True, text=True, timeout=60).stdout
        for line in out.splitlines():
            pid_s, _, cmd = line.partition("\t")
            try:
                pid = int(pid_s.strip())
            except ValueError:
                continue
            if pid in excl or not cmd:
                continue
            if any(m in cmd for m in patterns):
                found.append(pid)
    else:
        for name in os.listdir("/proc"):
            if not name.isdigit():
                continue
            pid = int(name)
            if pid in excl:
                continue
            try:
                with open("/proc/%d/cmdline" % pid, "rb") as fh:
                    cmd = fh.read().decode("utf-8", "ignore")
            except OSError:
                continue
            if any(m in cmd for m in patterns):
                found.append(pid)
    return found


def kill(pid):
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True, timeout=30)
    else:
        try:
            os.kill(pid, signal.SIGKILL)
        except OSError:
            pass


def cleanup(patterns=MARKERS, dry_run=False):
    """清掉残留，返回被杀掉的 pid 列表。"""
    pids = stale_pids(patterns)
    if not dry_run:
        for pid in pids:
            kill(pid)
    print("[cleanup] 残留 %d 个：%s" % (len(pids), pids), flush=True)
    return pids


if __name__ == "__main__":
    sys.exit(0 if cleanup(dry_run="--dry-run" in sys.argv) is not None else 1)
