#!/usr/bin/env bash
# CI 里逐个浏览器场景跑：每个场景前重启桩进程。
#
# 为什么必须重启：会话调度池只有 4 个 worker，前面的 UI/IM/E2E 场景即使删了项目，
# 在途会话仍可能占着 worker；下一个场景的 PM 会一直 queued，表现成“消息没落线程”。
# 每个场景一个干净进程，才是测试隔离；否则只能靠加等待时间赌，慢机必炸。
set -euo pipefail
scenario="${1:?scenario required}"
log="${2:?log path required}"

bash scripts/e2e_ci_restart_stub.sh

set -o pipefail
python3 scripts/verify_e2e.py --scenario "$scenario" 2>&1 | tee "$log"
