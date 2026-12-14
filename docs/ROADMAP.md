# Roadmap for tracing and database migration

Use this document for plans and [docs/metrics.json](metrics.json) for measured counts. For the reasoning behind the design and the limits on module behavior, see the [design philosophy](DESIGN-PHILOSOPHY.md) and [architecture contract](ARCHITECTURE.md).

The requirement language is fixed for this iteration. `LEGAL_STATEMENTS` in [`_lang.py`](../ai_new/modules/agent_common/demand_engine/private/_lang.py) is authoritative. It includes `call`, `send`, `when`, `foreach` and `append`. Production requirements already express control flow as data with `when` and `foreach`. Use `append` to assemble a list. `FORBIDDEN_STATEMENTS` excludes `until`, `wait`, `retry`, `parallel`, `compensate` and `branch`. [The language tests](../ai_new/modules/agent_test/private/test_demands.py) use the engine's definitions. For future extensions, change the constants and interpreter dispatch first, then derive the test allowlist. Keep documentation, tests and the engine in sync without maintaining separate vocabularies.

## 1. Order and dependencies

```text
P0 Tracing             -> P1 Database                -> P2 Security, evaluation,
   Observability             Storage and concurrency       integrations and deployment
       |                           |
       +-- Measure slow and failing paths before choosing indexes and batches.
```

Keep this order. Real traces should show which writes belong in one transaction and which reads need indexes. Choosing those boundaries before measuring the workload would be guesswork.

## 2. P0 — Tracing

The initial estimate was two to three weeks for the minimum useful production scope. For any user-visible action, an operator should be able to follow one `trace_id` from an HTTP request, hook dispatch, session turn or tool invocation to its entire call tree. Show elapsed time at each step, token usage, cost, errors and retries.

### Minimum design and current implementation

- **Identity.** Assign a `trace_id` to each external request or originating event, a `span_id` to each call and a `parent_span_id` to identify its parent. Establish context at HTTP middleware, `demand_engine.run`, hook dispatch and scheduled `runtime` scans. Propagate it with `contextvars` as for `_SCOPE`. The [wire format](../ai_new/modules/agent_common/api/private/_wire.py) already supports an optional `trace` alongside `v`. The [trace implementation](../ai_new/modules/agent_common/trace/private/_trace.py) uses `trace`, `span` and `parent`. The [API registry](../ai_new/modules/agent_common/api/private/_registry.py) also tracks call context in thread-local storage.
- **Instrumentation.** Concentrate instrumentation at the seven points below. The registry already hooks route calls, and the snapshot lists seven `trace.*` routes in `trace.route_names`. The original review found no explicit business instrumentation in `react`, `llm`, `net`, `sessions` or `tickets`. A generic route span alone cannot answer every question below.
- **Storage.** The proposal assigned storage to `ops` alongside logs, with one span per line at `data/logs/trace/<date>/<trace_id>.jsonl` and fields `{span, parent, name, start, dur_ms, attrs, err}`. Keep audit data in `app.jsonl` separate from performance data. The implementation writes hourly `trace/<date>/<hour>.jsonl` files under the trace module's own data root and records `status` and `code`.
- **Sampling and cost.** Start with full sampling at the anticipated volume and reduce the fraction with `trace.sample`. Limit span attributes to scalars. For large objects, store a digest using `codec.digest`, the registered equivalent of the proposed `codec.sha`.
- **Queries and display.** Use `trace.list`, `trace.get`, `trace.recent` and `trace.slow`. Consult the snapshot's `trace` section for the inventory. The console should show a timeline, waterfall and list of slow operations. [`view-trace`](../ai_new/modules/agent_common/demand_engine/data/demands/view-trace.yaml) and [`view-traces`](../ai_new/modules/agent_common/demand_engine/data/demands/view-traces.yaml) already exist. Keep trace terminology in the view specifications and let the frontend render them.

| Instrumentation point | What to record |
| --- | --- |
| `api` — `call` and `acall` | Route, elapsed time, payload summary and error code |
| `demand_engine` | Requirement ID and statement index |
| `react` | Turn and tool round |
| `llm` | Model, tokens, time to first byte and total streaming duration |
| `net` | Outbound requests |
| `sessions` | Spawn and finish |
| `tickets` | Stage transitions |

### Acceptance criteria

- `trace.get` reconstructs HTTP → requirement → session → tool → LLM with consistent nesting and timing. On this sequential path, the sum of child durations must fit inside the parent duration.
- Calls over `unix`, `tcp` and `shm` retain the `trace_id`.
- Disabling tracing produces no additional file writes. Verify the switch directly. With tracing enabled, p99 latency increases by less than 5%.
- Rank the slowest N routes and requirements and let operators inspect the underlying spans. Use the hotspots measured by `trace.slow` to choose P1 indexes.

## 3. P1 — Start with SQLite

Defer PostgreSQL. Move concurrency control and full scans out of business code. Start with four tables.

| Table | Purpose | Migration source |
| --- | --- | --- |
| `idem` | Claim work and reuse results. The file implementation was recorded on 2026-11-21 in the [recovery design](IDEMPOTENCY.md). | `idem/` files |
| `seq` | Provide a single allocator across processes for channels and sessions. Sessions already request numbers. | Process-local `store.next_seq` and channel row counts |
| `messages` | Index channel messages by `(ticket, seq)` to avoid reading all rows for `since`. | Channel files, originally described as YAML. [Posting](../ai_new/modules/agent/channel/__init__.py) now returns a JSON line append effect. |
| `sessions` | Index by `(ticket, role, state)` to remove the pre-spawn glob. | Session records on disk |

### Implementation constraints

- Enable WAL and set `busy_timeout`. Queue writes through one connection and allow multiple readers to minimize lock contention.
- Keep the database behind `store.db_*` or a dedicated `sqlite` capability. The standard library gate keeps `import sqlite3` out of business modules.
- Keep files authoritative during migration. Write to both stores, switch reads to tables behind a flag, verify consistency, then stop file writes. The flag permits rollback while both copies are current.
- Preserve the requirement DSL. `call store.xxx` remains a sequential statement. Encapsulate transactions in the capability. A proposed `store.tx` would make multiple writes atomic within one call only.

### Acceptance criteria

- Two processes each submit 1,000 messages with no duplicate or missing `seq` values and no lost messages.
- Move the spawn decision from O(n) to the O(1) target. At 1,000 sessions, reduce p99 latency by an order of magnitude.
- During dual writes, compare files and table rows once by sampling and once in full. Require both comparisons to match.
- Pass `PRAGMA integrity_check` and read the data after a `kill -9` and restart.

## 4. P2 — Priorities after migration

1. **Security.** Rate-limit HTTP requests by token and IP, protect write routes against CSRF, include the P0 `trace_id` in audit records and support configurable `tcp` binding beyond the loopback deployment. Distinguish general request limits from the [login guard](deploy-topology.md).
2. **Evaluation.** Extend `expect` checks for called routes and arguments with a golden set mapping inputs to expected artifact structures. Add a quality judge with a fixed prompt and model. Store scores for comparison and run evaluations in CI to prevent drift.
3. **Scale.** The planning review identified 12 full `store.glob` scans. Recheck them after P1 and replace each hotspot with an indexed query. Start `knowledge` and `logs` search with an inverted index and assess the need for vectors afterward.
4. **Integrations.** Once traces measure external call latency, add an MCP client as a source for `tools.register` and expose existing routes through an MCP server.
5. **Deployment.** The original plan called for CI across the six acceptance groups, a narrow lint and type-checking pass using `ruff` and `mypy --ignore-missing-imports`, a Dockerfile with a health check and a canary running two ports side by side. Compare error rates by trace. Check the [existing CI workflow](../.github/workflows/ci.yml) and [local exceptions](ci-parity-exceptions.md) before scheduling remaining work.

## 5. Cleanup alongside the main work

- **Reduce direct calls between modules.** See `internal_calls` in the metrics snapshot for caller and edge counts from [`internal-calls.yaml`](../ai_new/modules/agent_common/api/data/internal-calls.yaml). Registration permits a call but leaves the dependency in place. Migrate each call so the capability returns an effect and the requirement applies it. Only shrink the register and verify each removal with `enforce`.
- **Identify platform callers.** `platform:anonymous` has been retired. Register new `agent_common` platform components by name in `platform_callers` in [`platform-routes.yaml`](../ai_new/modules/agent_common/api/data/platform-routes.yaml). The registry rejects unregistered components.
- **Check documentation with code.** [`test_architecture.TestDocsMatchImplementation`](../ai_new/modules/agent_test/private/test_architecture.py) checks for retired concepts in the README and architecture contract, compares README module lists with the tree and verifies core requirement, test, module and question counts against the snapshot. Run [`scripts/gen_metrics.py`](../scripts/gen_metrics.py) to refresh counts and update documentation alongside architecture changes.

## 6. Milestones

| Stage | Completion signal | Evidence |
| --- | --- | --- |
| P0 complete | One end-to-end trace, slow-operation rankings and identity across transports | A consistent `trace.get` tree and a p99 increase below 5% |
| P1 complete | `idem`, `seq`, `messages` and `sessions` take over, glob hotspots disappear and concurrent IDs stay unique | Two-process load test, consistency comparison and `integrity_check` |
| P2 underway | Rate limiting and CSRF protection deployed, golden set running in CI and first scans replaced by indexes | Security cases and a failing CI check that blocks a regression |

Next, verify identity propagation and complete instrumentation at the seven points. Use that evidence before designing the tables.
