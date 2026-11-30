#!/usr/bin/env bash
# 重启浏览器/HTTP E2E 用的桩服务：每个场景前隔离进程，避免前面的会话占满调度池。
#
# 只杀 agent_start，不用 pkill 自匹配：正则里用 [a] 避开本脚本命令行。
set -euo pipefail

pkill -f '[a]gent_start.py' 2>/dev/null || true
for _ in $(seq 1 20); do
  pgrep -f '[a]gent_start.py' >/dev/null || break
  sleep 0.5
done

# 外部数据根：每次重启都从模块 data 重新 stage，测试只写临时根，不污染源码树。
DATA_ROOT="${HIVE_E2E_DATA:-/tmp/hive-e2e-data}"
rm -rf "$DATA_ROOT"
python3 scripts/e2e_stage_data.py "$DATA_ROOT" >/dev/null
AI_NEW_DATA="$DATA_ROOT" AI_NEW_STUB=1 nohup python3 agent_start.py >> /tmp/stub.log 2>&1 &
for _ in $(seq 1 30); do
  curl -sf http://127.0.0.1:8787/api/health/live >/dev/null && break
  sleep 2
done
curl -sf http://127.0.0.1:8787/api/health/live >/dev/null
