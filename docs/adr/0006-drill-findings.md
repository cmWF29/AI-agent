# ADR 0006 — Five implementation decisions from two-host deployment and three drill suites

Examples of interface text, error messages and requirement wording are translated. Consult the linked sources for literal matches.

**Adopted** on 2026-12-12.

Related records include [ADR 0004](0004-cross-node-drill.md) on cross-host placement, [ADR 0005](0005-console-defect-fixes.md) on four console defects and [`docs/demand-counts.md`](../demand-counts.md).

## Context

In phases D and E, the control plane ran continuously on VPS port 8788 and the executor on Windows port 8790. The 15 drill scenarios exposed problems that single-host tests had missed. Registered nodes stayed `lost`, the Windows node crashed on its first heartbeat, concurrent heartbeats produced widespread HTTP 502 responses, and restored directories differed from their snapshots.

These five failures traced to the implementation's handling of cross-host communication, concurrency and recovery. The measurements below come from that drill.

## 1. Decode the actual control plane response

**Criterion.** After registration, `last_seen` in the registry must keep advancing. A successful `push_register` followed by persistent `push_heartbeat` failures is unacceptable.

**Evidence.** The control plane's [HTTP server](../../ai_new/modules/agent_common/http/private/_server.py) used one RPC response format, `Content-Type: application/yaml`. The original [push_node_client.py](../../scripts/push_node_client.py) used only `json.loads`. Each registration or heartbeat response failed with `bad_payload` and `except PushError: sleep` hid the error. Both systemd units showed `active` while the registry showed `lost`. The timestamp for `vps-entry` stalled at `2026-12-13T01:16:43` and `last_seen` for `win-01` stopped advancing.

**Decision.** Support the server's YAML and retain JSON compatibility. `_decode()` tries JSON first, falls back to `yaml.safe_load` and raises `bad_payload` on decoding failure. Empty bodies and non-mapping YAML yield `{}`. The heartbeat loop writes one `push_error` event to `stderr` when the error code changes and one `push_recovered` event on recovery.

**Rejected.** Switching the control plane to JSON would change every RPC contract and the frontend parser without benefit. Sending an `Accept` header alone could not work because the server lacked content negotiation. Supporting it would require changes at both ends.

## 2. Keep the Windows node alive without `os.getloadavg`

**Criterion.** `host_load()` must return a complete load dictionary on Windows.

**Evidence.** Windows lacks `os.getloadavg`. Access raised `AttributeError`, which escaped `except OSError` and killed the node before its first heartbeat. The task appeared to be running with no process. The file `node-agent-*-err.log` recorded `AttributeError: module 'os' has no attribute 'getloadavg'`.

**Decision.** [node_agent.py](../../scripts/node_agent.py) checks `getattr(os, "getloadavg", None)`. When unavailable, it returns `0.0` for load averages and relies on `jobs` and capacity fields to convey load. Tests cover a working function, an absent function and an `OSError`. Capacity fields must always be integers.

## 3. Serialize registry writes within each process

**Criterion.** All 200 heartbeats must succeed at concurrency 32. Each project must have only one lease holder.

**Evidence.** In the single-process, multithreaded control plane, all writers competed for the same `registry.json`. With `_CAS_RETRIES=8`, only 65/200 heartbeats succeeded. The rest returned HTTP 502 with `conflict_exhausted`. Raising the budget to 16 and adding jitter improved the result to just 90/200. Writers in the same process were competing unnecessarily.

**Decision.** In the [nodes module](../../ai_new/modules/agent/nodes/__init__.py), hold a module-level `_WRITE_LOCK` (`threading.RLock`) across the entire read, modify and write sequence. Retain compare-and-swap (CAS) to guard against conflicts between service processes sharing one data root. After the change, 200/200 heartbeats succeeded and all 10 contested projects retained a single lease holder.

**Rejected.** Separate heartbeat files per node could reduce contention further but would require a new registry layout, data migration and rewritten read/write tests. The risks outweighed the gain. More retries alone raised the success count from 65 to 90 and increased latency.

## 4. Exercise user-facing routes through requirement orchestration

**Criterion.** Each scenario must follow the same call path as a real user. Authentication must stay in force throughout the drill.

**Evidence.** The drill notes used `view*` as shorthand. Once the route table is loaded, the [registry](../../ai_new/modules/agent_common/api/private/_registry.py) admits `platform:http` calls only for entries in `platform-routes.yaml` with caller tiers `http-*`, `view` or `view/*`. Direct calls to `nodes.acquire`, `nodes.reassign` and `nodes.fence_check` returned HTTP 400 with `no_effect_context`. The drill recorded `nodes.acquire failed: status=400 ... no_effect_context`.

**Decision.** [drill_matrix.py](../../scripts/drill_matrix.py) maps operations through `DEMANDS`, sends writes through `POST /api/rpc/demand_engine/run {id, input}` and unwraps the nested `result`. For expected denials, `biz_soft()` returns the business failure for inspection. An old token yielding `token_mismatch` passes that check.

At the time, `nodes.verify_snapshot` had neither an HTTP admission entry nor an orchestration requirement. The drill used SSH to run the pure verification function in a Python process on the VPS. The current [platform registry](../../ai_new/modules/agent_common/api/data/platform-routes.yaml) lists `nodes.verify_snapshot` with `caller: internal`. It remains unavailable over public HTTP. The drill probes `_pure.verify_manifest` directly.

**Rejected.** Admitting node writes for direct HTTP calls in `platform-routes.yaml` would bypass orchestration and violate the [architecture contract](../ARCHITECTURE.md). Adding a requirement solely for `verify_snapshot` would change the product for a drill, affecting requirement counts, evidence gates, pages and forms.

## 5. Restore the exact snapshot state

**Criterion.** The restored project directory must have the same files and per-file `sha256` digests as the snapshot. Repeating the restore must be idempotent.

**Evidence.** [restore_node_snapshot.py](../../scripts/restore_node_snapshot.py) originally copied files without removing later additions. Restoring, writing a probe file and restoring again made the file-by-file equality check return `False`.

**Decision.** By default, remove files outside the snapshot and prune empty directories. The explicit `--keep-extra` option preserves extras. Five cases cover restoration, cleanup, preservation, a missing directory and idempotency.

**Rejected.** Checking only that all snapshot files were present would let stale data survive indefinitely after disaster recovery.

## Deployment notes

### Match the node base URL to the certificate SAN

The VPS certificate listed only `IP:104.168.148.112` in its subject alternative names. It omitted `127.0.0.1`. Connecting to `https://127.0.0.1:8788` failed TLS verification and surfaced as a `network` error. The deployment fixed the base URL of `hive-node.service` to the public address and used `SSL_CERT_FILE` for trust without `--insecure`. Adding a `127.0.0.1` SAN would have required reissuing and distributing the certificate to both hosts just to avoid one trip through the public address.

### Refresh external contract files alongside the code

**Criterion.** The runtime reads the `AI_NEW_DATA` root first. Platform entry points must remain available after a code update.

**Evidence.** The data root mirrors module `data` directories, including contracts such as `platform-routes.yaml`. A stale local snapshot omitted `demand_engine.run` from the admission table. Every console data fetch failed with HTTP 400 and `no_effect_context`. The first smoke step, `run('views-list')`, raised `Business APIs cannot be called directly from outside…:demand_engine.run`. Restaging the repository versions with [e2e_stage_data.py](../../scripts/e2e_stage_data.py) immediately restored the console and requirements page.

**Decision.** After pulling code, refresh the data root's contract files and restart the service. The staging script uses `dirs_exist_ok` to merge entire module data directories. It overwrites matching paths and leaves destination-only files intact. The drill's runtime projects, tickets and ledgers survived because they had no matching source files. The script has no separate protection for runtime files at matching paths.

## Test coverage and drill corrections

The original review recorded six cases in `test_push_node_client_decode.py`, four in `test_node_agent_host.py`, write-lock and retry checks in `test_nodes_routes.py`, and five cases in `test_restore_node_snapshot.py`. The [current decoder tests](../../ai_new/modules/agent_test/private/test_push_node_client_decode.py) also check error logging and recovery.

The `test_architecture` rule against business modules providing their own clocks or codecs blocked imports of `time` and `random` (recorded as `import time/random`). Replacing jittered backoff with the process-local write lock removed the need for either source in `nodes`.

The drill scripts also needed four corrections.

1. Put the node channel token in the request body.
2. Clear nodes left by the previous run by port.
3. Include timestamps in project names to avoid `lease_held`.
4. Use the actual exit code in the occupied-port scenario. Piping through `| tail` had replaced it with 0.
