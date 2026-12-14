# Idempotency keys and durable execution

This design fits AI_NEW's file-backed storage, sequential requirements, hook dispatch, threads and coroutine pool. The goal is to apply each logical effect once without introducing an external workflow engine such as Temporal. Sections 1–8 explain the proposal and its original baseline. [Section 9](#9-file-implementation-and-current-limits) describes the file implementation and its limits. See the [design philosophy](DESIGN-PHILOSOPHY.md) for how to define intent and the [architecture contract](ARCHITECTURE.md) for capability boundaries.

## 1. The decision

Give each side effect a stable identity and persist a recoverable record of who owns the work. This addresses duplicate delivery, crash replay and concurrent submissions. After an interruption, the system needs enough evidence to resume work, abandon it or raise an alert before trying again.

## 2. Failure modes and guarantees

1. **Redelivery.** An HTTP client retries after a timeout, an SSE client reconnects or someone runs a requirement again. The same intent arrives twice.
2. **Crash replay.** `channel.posted` triggers requirement A, which creates a ticket. The ticket reaches disk, then the process dies before marking the hook consumed. Restarting and redispatching the event can create a second ticket.
3. **Concurrent submission.** Two threads or processes handle the same role on the same ticket. The duplicate-trigger check in `tickets` is specific to that workflow. Other effects need protection too.

| Semantics | Guarantee | Fit for Hive |
| --- | --- | --- |
| At most once | Attempt once and never retry, even on failure. | Possible, but risks losing business work. |
| At least once | Retry or replay until delivered, with possible duplicates. | The delivery model assumed by the original design. |
| Effectively once | Combine at-least-once delivery, deduplication and result reuse so the business effect occurs once. | The target for operations protected by idempotency keys. |

## 3. Five mechanisms

### 3.1 Use stable keys

Support two sources where possible.

- An external caller can supply an explicit `idempotency_key` in an HTTP header or RPC field for retries.
- Derive a key from business facts when a caller cannot supply one. If the process dies before forwarding a key, recovery must be able to reconstruct the identity from durable facts.

The proposed hashes use stable anchors.

```text
key = sha256(route | scope | business_anchor)
channel.posted dispatch -> sha256("channel.posted|tickets|<ticket_id>|<posted_seq>")
session spawn           -> sha256("sessions.spawn|<ticket_id>|<role>|<stage>|<attempt_no>")
ticket creation         -> sha256("tickets.create|<project>|<demand_id>|<input_digest>")
```

A random value or a fresh timestamp changes on replay and defeats deduplication. Include the logical `attempt_no` where it distinguishes intentional attempts. Preserve it across retransmission of the same intent. When the user really wants another run, change the anchor, for example by advancing `round_no`. A pure business function must decide what counts as a new intent. The ledger's retry counter can advance while the key stays fixed.

### 3.2 Claim work atomically and exclusively

A competing insert must be able to fail.

- The proposed file approach uses `os.open(path, O_CREAT | O_EXCL)` to create `<key>.claim`. Success grants ownership. If the file exists, read its state.
- With SQLite, use `INSERT ... ON CONFLICT DO NOTHING` and `PRAGMA journal_mode=WAL`. The unique constraint decides who wins.
- `store.write` uses `mkstemp` and `os.replace` for atomic replacement. Replacement can overwrite another claimant's record, so it cannot establish exclusive ownership by itself. Expose an exclusive `store.claim` primitive or protect the operation with a file lock such as `flock`. Keeping this behavior in the capability makes it reusable.

### 3.3 Track five states

```text
claimed --start--> running --success--> done(result_digest, result)
   |                  |
   |                  +--retryable failure--> failed(attempt, error)
   |                                           -> claim again at attempt + 1
   +--lease expires without recovery--> abandoned
                                        -> alert and review manually
```

- **`done`** returns the saved result for the same key. The operation does no further work.
- **`failed`** allows a bounded retry with `attempt + 1` for a retryable error, such as a network timeout, upstream 5xx response or temporary lock conflict.
- **`running` with a valid lease** makes a later caller wait or receive `in_flight`. Only the owner may execute.
- **`running` with an expired lease** needs recovery. Determine whether the effect already happened. Concentrate externally visible writes in one atomic operation or leave evidence such as a ticket record for the stage. When the outcome is uncertain, mark it `abandoned` and alert an operator before another run.

### 3.4 Give ownership a time limit

Persist `lease_until = now + lease_seconds` and refresh it with a heartbeat while work runs. When a process dies, renewals stop and the recovery scan can identify expired work. A local `flock` is released when the process dies and the descriptor closes. This protects a concurrent operation on one host. The persistent record tells a restarted process how far the previous attempt got.

### 3.5 Save a verifiable result

Keep a stable `result_digest` in a `done` record, for example the created `ticket_id` or message `seq`. A replay can report success and identify the artifact. Retrieve a large result from its original store by ID to avoid duplicating the database.

## 4. Baseline before implementation

The original review identified these gaps. The file implementation below supersedes parts of this inventory.

| Component | Original behavior | Consequence |
| --- | --- | --- |
| `store.write` | Atomic per-file replacement using `mkstemp` and `os.replace` | No exclusive create for a claim |
| `store.next_seq` | Process-local `itertools.count` seeded with the maximum number the caller read from disk | Processes can start at the same baseline and allocate duplicate numbers |
| `channel._route_post` | Read every message, calculate `seq` and append | Concurrent posts can collide or leave gaps without a single allocator |
| `sessions._route_spawn` | Glob every session to find an existing role | An O(n) check allows two threads to see no match |
| `demand_engine` | Execute immediately on dispatch without recording an attempt | A replay reruns everything without evidence of completion |
| Hook dispatch | In-memory queue plus a persisted event queue in `channel` in the original review | A durable queue can protect delivery while still allowing duplicate effects |

The proposal adds exclusive claims, state, leases and reusable results to the at-least-once baseline.

## 5. Proposed design

### 5.1 File records first

The `store` capability partitions records by module. Each file lives at `<module>/data/idem/<bucket>/<first two key characters>/<key>.json`.

```json
{
  "key": "...", "route": "tickets.create", "scope": "ticket:<id>",
  "status": "claimed|running|done|failed|abandoned",
  "attempt": 1, "lease_until": 1750000000.0,
  "result_digest": "ticket:20261121-0007", "error_code": "",
  "created_at": "...", "updated_at": "..."
}
```

### 5.2 SQLite after tracing

```sql
CREATE TABLE idem (
  key TEXT PRIMARY KEY,
  route TEXT NOT NULL, scope TEXT NOT NULL,
  status TEXT NOT NULL, attempt INTEGER NOT NULL DEFAULT 1,
  lease_until REAL, result_digest TEXT, error_code TEXT,
  created_at REAL NOT NULL, updated_at REAL NOT NULL
);
CREATE INDEX idem_status ON idem(status, lease_until);
```

Files remain authoritative during migration. SQLite implements the same lookup more efficiently. Use observations from tracing to decide which indexes are worth maintaining, as described in the [roadmap](ROADMAP.md).

### 5.3 Capability interface

The original proposal placed four operations in `store`. The implemented renewal route is `store.renew`. The sketch below retains the proposed name `store.lease` and proposed `now` input for comparison.

```text
store.claim   {module, bucket, key, route, scope, lease_seconds}
              -> {claimed: bool, status, attempt, lease_until, result_digest}
store.lease   {module, bucket, key, lease_seconds}      -> {renewed: bool}
store.settle  {module, bucket, key, status, result_digest, error_code}
              -> {settled: bool}
store.sweep   {module, bucket, now}                     -> {expired: [key...]}
```

Keep business decisions in pure module functions and sequence calls in requirements.

- `_pure.key_for(...)` computes the key without I/O so a unit test can check it.
- `_pure.retryable(code)` classifies failures.
- A module requirement such as `idem-sweep` selects records to reclaim. It could subscribe to `clock.tick` or run on a `runtime` schedule.

Keep `idem:`, `retry:` and `on_error:` out of the requirement DSL. The requirement still calls `{"call": "tickets.create", "with": {...}}`. The capability handles the claim and settlement internally. For the full set of legal statements, including the `call` and `send` operations, see [`LEGAL_STATEMENTS`](../ai_new/modules/agent_common/demand_engine/private/_lang.py).

### 5.4 Execution pattern

The following pseudocode distinguishes a successful claim from a duplicate whose owner is still working.

```python
claim = store.claim(...)
if not claim.claimed:
    if claim.status == "done":
        return {"reused": True, "digest": claim.result_digest}
    if claim.status in ("running", "claimed") and not expired:
        return {"in_flight": True}
    return escalate_for_review(claim)

try:
    out = perform_effect()  # One atomic write, spawn or post
    store.settle(status="done", result_digest=digest_of(out))
    return out
except Retryable as e:
    store.settle(status="failed", error_code=code(e))
    raise  # The caller backs off and retries with the same key and a higher attempt.
except Fatal as e:
    store.settle(status="abandoned", error_code=code(e))
    raise  # Alert an operator and stop automatic retries.
```

Claim before execution to exclude competitors. Persist the result before reporting success so a restart can reuse it. Record failures too, or a key may stay `running` indefinitely.

### 5.5 Proposed rollout

1. **Hook dispatch in `demand_engine`.** Start with one key per event so replays can reuse the result. The proposal uses `sha256(hook|source_seq)` with the monotonically increasing sequence from the persisted event queue.
2. **Session creation in `sessions`.** Use `ticket|role|stage|attempt_no` to replace the full glob with a claim and remove the O(n) scan.
3. **Ticket creation and stage advancement in `tickets`.** Use `ticket|stage|action` so a repeated reminder cannot create two tickets.
4. **Messages in `channel.post`.** Use `ticket|role|turn_no|content_digest`. Move `seq` to the proposed cross-process `store.next_seq` allocator in P1.

For each batch, inject a crash with `os._exit` after claiming and before settling. Replay once and verify that the side-effect count does not increase.

### 5.6 Related designs

The proposal draws parallels with Temporal's Workflow ID, Run ID and activity idempotency, Kafka's producer idempotence and consumer offsets, and Stripe's `Idempotency-Key` header. Hive needs stable identity, durable deduplication, result reuse and leases. It can implement those locally. After tracing and database migration, the proposed `idem` table would provide a small part of the visibility associated with Temporal's `visibility` table.

## 6. Limits

- **External effects.** A third-party order placed by `POST` or a customer SMS may already have arrived when a local process fails to record success. Persist intent in an outbox before calling the provider, use its idempotency key, or reconcile and compensate afterward.
- **Nondeterministic work.** Two LLM calls with the same key can produce different results. Put the call inside the idempotent operation and reuse the original `done` result on retry.
- **Multiple resources.** Files provide no multi-file transaction. Recording intent first, making one write atomic and inspecting the resulting state do not provide ACID guarantees. P1 can bring critical tables into one SQLite transaction.
- **Incorrect business identity.** A timestamp prevents deduplication. A key shared across all stages of a ticket can silently discard legitimate work. Test that identical facts yield identical keys and different stages yield distinct keys.

## 7. Acceptance and observability

Each test must be able to expose a failure.

- Race two claims for one key. Exactly one gets `claimed=true`. The other sees `in_flight` or `done`.
- Call `os._exit(1)` after claiming and scan after restart. If the lease expired without evidence, verify `abandoned` and require review. Where replay is demonstrably safe, recover and verify one effect in total.
- Retry a `failed` operation. Verify that `attempt` increases, one successful attempt reaches `done` and replay returns `reused=true`.
- Replay `done` and assert zero further calls to the underlying effect with a counter.
- Run `key_for` twice on the same facts. Change the stage or round and verify the key changes.
- Have two Python processes each submit the same key 100 times. Require exactly one completion.

Track the duplicate hit rate, time waiting on `in_flight`, number of `abandoned` records, distribution of retries after `failed`, size of the `idem` directory and volume reclaimed by TTL. These are proposed trace metrics.

Keep `done` records through the full business replay window, including queue retention and a safety margin. Archive records by bucket TTL to bound growth.

## 8. Cost and risk

The file design adds two or three small writes per effect for claim, settlement and optional renewal. The planning estimate considered this negligible at the expected request rate. The SQLite plan would combine writes within a transaction where possible.

Defining the key anchor and failure classes for each operation is the main engineering cost. A bad key can suppress work silently. Pair every integration with tests for both conditions. Two submissions of one key must produce one effect, and distinct business facts must produce distinct keys.

## 9. File implementation and current limits

The development report dated **2026-11-21** recorded all four integrations together. The following distinctions matter for recovery today.

### Storage

[`store/private/_idem.py`](../ai_new/modules/agent_common/store/private/_idem.py) implements `store.claim`, `store.renew`, `store.settle` and `store.sweep`, all registered in [`platform-routes.yaml`](../ai_new/modules/agent_common/api/data/platform-routes.yaml). The file layout follows section 5.1. The implementation strips characters outside `[0-9a-zA-Z_-]` and truncates the filename key at 96 characters. Distinct raw keys can therefore collide. A platform-specific exclusive lock on a neighboring `.lock` file serializes updates across processes on one host. Writes use atomic replacement.

A new record starts at `claimed`. A competing live claim reports `running` and `in_flight`. A failed or expired live record permits takeover with `attempt + 1`. A `done` claim returns the digest, and `abandoned` blocks takeover. The code does not require evidence of a safe replay before taking over an expired claim. Renewal and settlement do not check the holder or attempt. `store.sweep` uses the current clock, lists expired keys and optionally marks them `abandoned` with `mark: true`. The marking path checks live status again under the lock but does not recheck expiry. Verify the actual business effect before recovering uncertain work.

### Integrations

1. [Hook dispatch](../ai_new/modules/agent_common/demand_engine/private/_engine.py) uses `hook|demand_id|event_digest`. It applies `codec.digest` to a canonical representation of the hook and event with recursively ordered keys. An unclaimed replay returns `skipped` with a status. A failed result records `failed` for a later retry. The synchronous claim path can proceed in degraded mode when the ledger fails. Both dispatch paths can suppress settlement errors.
2. [`sessions.spawn`](../ai_new/modules/agent/sessions/__init__.py) hashes `ticket|role|kind`. The intended use is mutual exclusion while letting session reuse decide whether another round should run. In the current code only `abandoned` stops an unsuccessful claimant before `_spawn`. Even a competing caller can reach the scan and `sessions.reuse_target`. The claim alone therefore gives no strict exclusion guarantee.
3. [`tickets.create`](../ai_new/modules/agent/tickets/__init__.py) hashes project, title and goal joined with newlines. A completed replay reads the original ticket by ID and returns `reused: true` without creating or dispatching again. A missing original yields `idem_ghost` for review. A different title or goal represents a different request.
4. [`channel.post`](../ai_new/modules/agent/channel/__init__.py) claims and settles only when supplied with `idem_key`. A completed replay returns the channel plus `{reused: true, digest}`. Without the key, each submission posts so identical text from the same role can still represent distinct messages. `channel.posted` includes `seq` and `id` to distinguish them. The route returns an append effect and settles before its caller applies that effect. The digest alone cannot prove the message reached disk.

### Evidence and outstanding work

The 2026-11-21 report counted 11 cases in `agent_test/private/test_idem.py`, including renewal and sweep. The current [idempotency test file](../ai_new/modules/agent_test/private/test_idem.py) defines nine tests covering first claim, `done` reuse, `failed` takeover with a higher attempt, rejection of `abandoned`, lease expiry, path safety, a single winner among eight threads, one run for a repeated event and separate runs for different events. [Storage closure tests](../ai_new/modules/agent_test/private/test_demand_closure_store.py) also cover sweep marking and two processes competing for a claim. The historical count does not establish current renewal coverage.

The original rollout deferred an automated subprocess crash and replay with `os._exit` until after P0 tracing. Winning a cross-process claim alone cannot establish crash recovery. The rollout also left scheduled `sweep` invocation to operations or a later `runtime` task.
