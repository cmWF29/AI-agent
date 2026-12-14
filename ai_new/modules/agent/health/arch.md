# Health

## Responsibilities and entry points

Health formats a process liveness response and a diagnostic snapshot. A successful response says that the formatter ran. It does not establish readiness, compare expected and loaded modules, or probe other services.

`setup(ctx)` resets the module-level mount and registers both synchronous routes under `health`. `start(ctx)` records wall-clock epoch seconds and a sorted snapshot of `ctx.loaded`. Each call copies the mount, reads `ctx.clock.now()["ts"]`, then overlays the payload. Explicit values, including nulls, win (`__init__.py:9–35`, `agent_common/clock/private/_clock.py:26–28`).

| Route | Direct HTTP access | Callable demand | Result |
| --- | --- | --- | --- |
| `health.live` | Public GET `/api/health/live` | `health-live` reads `clock.now` and forwards `input.started`. | `ok`, name `ai_new`, and integer seconds since the effective start. |
| `health.assemble` | Authenticated GET `/api/health/assemble` | `health-self` calls `session-list`, `ticket-list`, `knowledge-overview`, `artifacts-stats`, `library-summary`, `host.info` and `clock.now` before assembly. | Uptime, modules, sessions, ticket totals by status, knowledge, artifacts, library counts and disk capacity in MB. |

HTTP dispatches locally. Direct assembly receives only the mount, clock and request data. Callers that want the collected snapshots can use `/api/rpc/demand_engine/run` with `health-self`. Both demands are enabled and callable with empty event lists. No scheduled or view trigger was found. The deployment script and CI poll the live URL, and the smoke script calls the route directly.

Evidence includes `agent_common/http/private/_server.py:15–24,209–266`, `agent_common/demand_engine/data/demands/health-live.yaml:5–31` and `health-self.yaml:3–71`. Both demands inherit `platform-contract.yaml` (line 9 of each demand). The module paths here are relative to `ai_new/modules` or this folder.

## Side effects and failure boundaries

- The formatters have no business writes, counters, audit calls or notifications. The mount is process-local and shallow. An in-process consumer can mutate the shared module list through a returned snapshot. Another setup resets it. The `health-self` write tag reaches `notify_write`, which returns without invalidating views because no `touch` is declared (`agent_common/demand_engine/private/_engine.py:147–151,777–780`).
- Both handlers need the local clock even when callers supply `now`. Clock errors propagate. Neither handler calls a remote service, database, object store or queue. For calls routed across processes, the platform transport owns timeouts and errors. Its timeout defaults to 10 seconds, and socket failures can surface as `remote_error` or shared-memory timeouts as `remote_timeout`. Health adds no retry or fallback (`agent_common/api/private/_transport.py:76–95,167–179,227–253`). For a new remote dependency, follow `platform-contract.yaml:27,45–46` and declare connect and read timeouts, retries, backoff, degradation and idempotency key generation.
- Assembly accepts ticket `items` directly or under `result`. Missing or non-dictionary ticket snapshots count as zero. Missing host data yields an empty disk object and missing library data yields null counts. Malformed ticket rows, incompatible time values and invalid host or library shapes can raise exceptions. Inputs are optional and typed `any` (`data/api.yaml:6–34,54–61`, `private/_pure.py:5–37`).
- In these demands, an exception in a step stops subsequent normal calls. A returned `ok: false` can still reach assembly because the steps are not marked required. The outer demand reports the first failure in `failed` and sets `ok` false even when the final formatter returns success (`agent_common/demand_engine/private/_lang.py:213–231`, `_engine.py:761–776`).

## Trace persistence failure

Scoped calls such as the direct HTTP probes open and close API spans. By default tracing is enabled with full sampling. Sampled spans enter a background queue and a full queue increments a drop counter (`agent_common/api/private/_registry.py:406–421,470–471`, `agent_common/config/data/config.default.yaml:215–217`, `agent_common/trace/private/_trace.py:75–82,139–142`).

The writer can create a day directory under the trace module's storage root. Its intended file is `trace/YYYYMMDD/HH.jsonl`, relative to `ai_new/modules/agent_common/trace/data` or `$AI_NEW_DATA/agent_common/trace`. The writer calls `st.append_text` and catches all exceptions. The production `ModuleData` returned by `storage.own` exposes `append_text_locked` only. Consequently this path silently loses the batch, even when span close reports `written: true`. The test double supplies the missing method. Use the real locked append method, surface failed flushes and verify a probe span can be read back using real module storage. See `agent_common/trace/private/_trace.py:40–64,299`, `agent_common/store/private/_panel.py:89–97,119–125,331–336,440–444` and `agent_test/private/test_trace.py:26`.

## Retirement and renames

Under `platform-contract.yaml:19–20,31`, inventory affected views, frontend entry points and demand IDs. A rename requires a caller list and identical behavior under the old name until the next minor release. Retirement requires no active references, a full passing gate suite and a closed compatibility window. These are conditions for a future change. This offline review does not certify that they hold.

The two demands reference their respective routes. No additional named demand or view references were found in the demand catalog. Check external callers separately. Removing a demand alone leaves direct callers active. Before removing a route, migrate deployment checks (`scripts/deploy.sh:22`), CI (`.github/workflows/e2e.yml:77`), smoke checks (`scripts/smoke_boot.py:87`) and the corresponding demand. Recheck HTTP access and aggregate tests (`agent_test/private/test_core.py:2124–2159`), contracts and route ledgers.

## Conflicts and decisions to revisit

1. **Uptime origin.** The live demand promises the mounted start. With empty input, its `get: input.started` evaluates to null and overwrites that start. The formatter subtracts zero and returns epoch seconds (`health-live.yaml:14,29–30`, `_lang.py:85–97,305–307`, `private/_pure.py:7`). Preserve the mount when the override is absent or null. Compare the direct and demand results with a fixed clock and decide which explicit overrides to support. Recheck pre-start calls, clock rollback and restart behavior.
2. **Time representation.** The inherited contract specifies UTC+8 ISO strings for cross-module time points (`platform-contract.yaml:15–16`). Both demands pass numeric `clock.now` timestamps (`health-live.yaml:28`, `health-self.yaml:70`). Clarify the boundary for internal arithmetic or convert time points at the module interface. Keep elapsed seconds distinct from time points.
3. **Snapshot compatibility.** The route ledger mentions missing modules (`agent_common/api/data/platform-routes.yaml:40–42`), but assembly has no expected-module list. Clarify whether to narrow that description or supply such a list. The inherited rename window and dependency pinning rules (`platform-contract.yaml:20,25`) leave major-version snapshot compatibility unspecified. Before changing providers, specify accepted envelopes and failure behavior, then extend `agent_test/private/test_p3_common_missing.py:9–35` with malformed rows and failed upstream responses.
