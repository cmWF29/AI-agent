#!/usr/bin/env bash
# CI 里逐个浏览器场景跑：每个场景前重启桩进程。
#
# 为什么必须重启：会话调度池只有 4 个 worker，前面的 UI/IM/E2E 场景即使删了项目，
# 在途会话仍可能占着 worker；下一个场景的 PM 会一直 queued，表现成“消息没落线程”。
# 每个场景一个干净进程，才是测试隔离；否则只能靠加等待时间赌，慢机必炸。
set -euo pipefail
scenario="${1:?scenario required}"
log="${2:?log path required}"

# 只杀 agent_start，不用 pkill 自匹配：正则里用 [a] 避开本脚本命令行。
pkill -f '[a]gent_start.py' 2>/dev/null || true
for _ in $(seq 1 20); do
  pgrep -f '[a]gent_start.py' >/dev/null || break
  sleep 0.5
done

AI_NEW_STUB=1 nohup python3 agent_start.py >> /tmp/stub.log 2>&1 &
for _ in $(seq 1 30); do
  curl -sf http://127.0.0.1:8787/api/health/live >/dev/null && break
  sleep 2
done
curl -sf http://127.0.0.1:8787/api/health/live >/dev/null

set -o pipefail
python3 scripts/verify_e2e.py --scenario "$scenario" 2>&1 | tee "$log"
